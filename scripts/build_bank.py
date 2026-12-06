#!/usr/bin/env python3
"""Builds the bank of mutants of specs/bank.md, in two passes.

    python3 scripts/build_bank.py --measure [--root <folder>] [--cosmic-ray <bin>] [--workers N]
    python3 scripts/build_bank.py --freeze [--root <folder>] [--cosmic-ray <bin>]

`--root` is the study's repository (default): it holds `case/`, `reference/`, `FIXED.md`,
`versions.txt` and the hand-written inputs `bank/rules.csv`, `bank/cosmic-ray.toml` and
`bank/pytest.ini`; the author writes `bank/review.csv` between the passes. Stops with `SystemExit`
and a non-zero code, writing nothing, on any failure of section 3. Standard library only, besides
the cosmic-ray executable (generating and applying mutants) and pytest (running the suites).

Interface (Engineering):
- a mutant's id is `<line>:<operator>:<occurrence>`, as cosmic-ray names and numbers them;
- `bank/mutants.csv` columns: `id,line,rule,operator,occurrence,kept,reference,calling,kept_calling,
  killers,fate,reason,class`. Each suite's outcome is `killed`, `survived` or `timeout`; `killers` is
  the SHA-256 of the sorted node ids of the reference suite that fail, one per line (empty when
  none); `fate`, `reason` and `class` are empty after `--measure` and filled by `--freeze`. Fates:
  `bank`, `timeout`, `equivalent`, `calling`. `class` is the id of the class's first mutant, for
  every mutant whose fate is `bank` and that the reference kills;
- `bank/kills.csv` columns: `id,test`, one line per mutant and failing node id of the reference suite;
- `bank/review.csv` columns: `id,fate,reason`, fate `equivalent` or `timeout`.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import platform
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import tomllib
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = Path(__file__).resolve().parent
SUITES = ("kept", "reference", "calling", "kept_calling")
SUITE_PATHS = {"kept": ("tests",), "reference": ("tests", "reference"), "calling": ("calling",),
               "kept_calling": ("tests", "calling")}
RULES = ("General rule", "Adverbs in -mente", "Classification", "Hyphenated compounds", "Contract")
TIMEOUT = 30.0
MODULE = "silabas/syllables.py"
COLUMNS = ("id", "line", "rule", "operator", "occurrence", *SUITES, "killers", "fate", "reason", "class")
PYTEST = Path(sys.executable).parent / "pytest"
COSMIC_RAY = os.environ.get("LEX_COSMIC_RAY", "~/.venvs/lex-mutation/bin/cosmic-ray")
FIXED_ROW = re.compile(r"`((?:case|reference)/[^`]*|versions\.txt)`[^|]*\|\s*`([0-9a-f]{64})`")


@dataclass(frozen=True)
class Mutant:
    id: str
    line: int
    rule: str
    operator: str
    occurrence: int


def stop(message: str) -> None:
    sys.stderr.write(f"build_bank: {message}\n")
    raise SystemExit(1)


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def folder_hash(folder: Path) -> str:
    """FIXED.md's hash of a folder: its manifest, paths relative to it, sorted by UTF-8 bytes, LF lines."""
    paths = sorted((p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()),
                   key=lambda p: p.encode("utf-8"))
    return sha("".join(f"{sha((folder / p).read_bytes())}  {p}\n" for p in paths).encode("utf-8"))


def path_hash(root: Path, path: str) -> str | None:
    target = root / path
    if path.endswith("/"):
        return folder_hash(target) if target.is_dir() else None
    return sha(target.read_bytes()) if target.is_file() else None


def read_rules(path: Path) -> list[tuple[int, int, str]]:
    """`bank/rules.csv` as (first, last, rule) rows."""
    with Path(path).open(encoding="utf-8", newline="") as handle:
        rows = [(int(r["first"]), int(r["last"]), r["rule"]) for r in csv.DictReader(handle)]
    unknown = {rule for _, _, rule in rows} - set(RULES)
    if unknown:
        stop(f"bank/rules.csv names unknown rules: {sorted(unknown)}")
    return rows


def rule_of(line: int, rules: list[tuple[int, int, str]]) -> str | None:
    return next((rule for first, last, rule in rules if first <= line <= last), None)


def git(folder: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(folder), *args], capture_output=True, text=True)


def scripts_commit() -> str | None:
    done = git(SCRIPTS, "rev-parse", "HEAD")
    return done.stdout.strip() if done.returncode == 0 else None


def pytest_version() -> str | None:
    done = subprocess.run([str(PYTEST), "--version"], capture_output=True, text=True)
    m = re.search(r"pytest (\S+)", done.stdout + done.stderr)
    return m.group(1) if m else None


def check_inputs(root: Path, *, check_committed: bool = True) -> dict[str, str]:
    """R2: stops unless `case/` and `reference/` have their FIXED.md hashes, Python and pytest are
    those of `versions.txt`, cosmic-ray is 8.9.0, and `scripts/` has no uncommitted change. Returns
    the hashes of the inputs."""
    root = Path(root)
    fixed = dict(FIXED_ROW.findall((root / "FIXED.md").read_text(encoding="utf-8")))
    hashes = {}
    for path, expected in sorted(fixed.items()):
        found = path_hash(root, path)
        if found != expected:
            stop(f"{path} differs from its hash in FIXED.md")
        hashes[path] = found
    covered = [p for p in fixed if p != "versions.txt"]
    for folder in ("case", "reference"):
        for file in sorted((root / folder).rglob("*")):
            rel = file.relative_to(root).as_posix()
            if file.is_file() and not any(rel == p or (p.endswith("/") and rel.startswith(p)) for p in covered):
                stop(f"{rel} is in no row of FIXED.md")
    versions = dict(line.split("==") for line in (root / "versions.txt").read_text(encoding="utf-8").split())
    if versions.get("python") != platform.python_version():
        stop(f"python is {platform.python_version()}; versions.txt fixes {versions.get('python')}")
    if versions.get("pytest") != pytest_version():
        stop(f"pytest is {pytest_version()}; versions.txt fixes {versions.get('pytest')}")
    if check_committed:
        status = git(SCRIPTS, "status", "--porcelain", "--", ".")
        if status.returncode != 0 or status.stdout.strip():
            stop(f"scripts/ has uncommitted changes or is not in git: {status.stdout.strip() or status.stderr.strip()}")
    return hashes


def cosmic_ray_config(root: Path) -> dict:
    return tomllib.loads((Path(root) / "bank" / "cosmic-ray.toml").read_text(encoding="utf-8"))


def check_cosmic_ray(root: Path, cosmic_ray: str) -> dict[str, str]:
    """R1: cosmic-ray is the version `bank/cosmic-ray.toml` names, with exactly its operators."""
    pinned = cosmic_ray_config(root)["lex-imperfecta"]
    done = subprocess.run([cosmic_ray, "--version"], capture_output=True, text=True)
    m = re.search(r"version (\S+)", done.stdout)
    version = m.group(1) if m else None
    if version != pinned["cosmic-ray-version"]:
        stop(f"cosmic-ray is {version}; bank/cosmic-ray.toml fixes {pinned['cosmic-ray-version']}")
    operators = sorted(subprocess.run([cosmic_ray, "operators"], capture_output=True, text=True).stdout.split())
    if operators != sorted(pinned["operators"]):
        stop("the operators of cosmic-ray differ from those bank/cosmic-ray.toml names")
    python = Path(cosmic_ray).with_name("python")
    parso = subprocess.run([str(python), "-c", "import parso; print(parso.__version__)"], capture_output=True, text=True)
    return {"cosmic-ray": version, "parso": parso.stdout.strip() or None}


def enumerate_mutants(root: Path, cosmic_ray: str) -> list[Mutant]:
    """R1: the mutants cosmic-ray makes with `bank/cosmic-ray.toml` on the lines of `bank/rules.csv`,
    sorted by id."""
    root, cosmic_ray = Path(root), str(Path(cosmic_ray).expanduser())
    rules = read_rules(root / "bank" / "rules.csv")
    with tempfile.TemporaryDirectory(prefix="bank-init-") as scratch:
        work = Path(scratch)
        shutil.copytree(root / "case" / "silabas", work / "silabas")
        shutil.copy2(root / "bank" / "cosmic-ray.toml", work / "cosmic-ray.toml")
        done = subprocess.run([cosmic_ray, "init", "cosmic-ray.toml", "session.sqlite"], cwd=work,
                              capture_output=True, text=True)
        if done.returncode != 0:
            stop(f"cosmic-ray init failed: {done.stderr.strip()}")
        dump = subprocess.run([cosmic_ray, "dump", "session.sqlite"], cwd=work, capture_output=True, text=True)
    found = []
    for line in dump.stdout.splitlines():
        for m in json.loads(line)[0]["mutations"]:
            number = m["start_pos"][0]
            rule = rule_of(number, rules)
            if rule is not None:
                found.append(Mutant(f"{number}:{m['operator_name']}:{m['occurrence']}", number, rule,
                                    m["operator_name"], m["occurrence"]))
    return sorted(found, key=lambda m: m.id)


def layout(root: Path, dest: Path) -> Path:
    """R4: a fresh copy at `dest` laid out as `silabas/`, `tests/`, `reference/`, `calling/`, each test
    folder with its own `data/`, and `pytest.ini` from `bank/`. Returns `dest`."""
    root, dest = Path(root), Path(dest)
    ignore = shutil.ignore_patterns("__pycache__", ".pytest_cache", ".DS_Store")
    for source, name in (("case/silabas", "silabas"), ("case/tests", "tests"), ("reference", "reference"),
                         ("bank/calling", "calling")):
        shutil.copytree(root / source, dest / name, ignore=ignore)
    shutil.copy2(root / "bank" / "pytest.ini", dest / "pytest.ini")
    return dest


def run_suite(tree: Path, suite: str, timeout: float = TIMEOUT) -> tuple[str, list[str]]:
    """R3, R4: runs one suite of `SUITES` in a laid-out copy; returns its outcome and the node ids
    that fail."""
    tree = Path(tree).resolve()  # a symlinked temp folder (/var on macOS) would put its path in the node ids
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTEST_ADDOPTS")}
    env |= {"PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1", "PYTHONDONTWRITEBYTECODE": "1"}
    argv = [str(PYTEST), "-c", "pytest.ini", "--rootdir", str(tree), "-q", "-rfE", "--tb=no", *SUITE_PATHS[suite]]
    proc = subprocess.Popen(argv, cwd=tree, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                            start_new_session=True)
    try:
        out, _ = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        proc.communicate()
        return "timeout", []
    if proc.returncode == 0:
        return "survived", []
    failing = sorted({line.split(" ", 1)[1].split(" - ")[0].strip() for line in out.splitlines()
                      if line.startswith(("FAILED ", "ERROR "))})
    if any(i.startswith(("/", "..")) for i in failing):
        stop(f"node ids outside the copy: {failing[:3]}")
    return "killed", failing


def killers_digest(ids: list[str]) -> str:
    return sha("".join(f"{i}\n" for i in sorted(ids)).encode("utf-8")) if ids else ""


def clean(rows: list[dict], review: dict[str, tuple[str, str]]) -> list[dict]:
    """R6: fills `fate`, `reason` and `class` of the measured rows, given `bank/review.csv` as
    {id: (fate, reason)}. Stops if a timed-out mutant is not confirmed, or if the review names a
    mutant that does not exist, or names as equivalent a mutant the reference kills."""
    by_id = {r["id"]: r for r in rows}
    for mid, (fate, _) in sorted(review.items()):
        row = by_id.get(mid)
        if row is None:
            stop(f"bank/review.csv names {mid}, which is not a mutant")
        if fate == "equivalent" and row["reference"] == "killed":
            stop(f"bank/review.csv names {mid} equivalent, but the reference kills it")
        if fate == "timeout" and "timeout" not in (row[s] for s in SUITES):
            stop(f"bank/review.csv names {mid} timeout, but no suite timed out on it")
        if fate not in ("equivalent", "timeout"):
            stop(f"bank/review.csv gives {mid} the fate {fate!r}")
    unconfirmed = [r["id"] for r in rows if "timeout" in (r[s] for s in SUITES) and review.get(r["id"], ("",))[0] != "timeout"]
    if unconfirmed:
        stop(f"timed out and not confirmed in bank/review.csv: {', '.join(sorted(unconfirmed))}")
    for r in rows:
        r["fate"], r["reason"], r["class"] = "bank", "", ""
        if "timeout" in (r[s] for s in SUITES):
            r["fate"], r["reason"] = "timeout", review[r["id"]][1]
        elif r["reference"] != "killed" and review.get(r["id"], ("",))[0] == "equivalent":
            r["fate"], r["reason"] = "equivalent", review[r["id"]][1]
        elif r["calling"] == "killed" and r["kept"] != "killed":
            r["fate"], r["reason"] = "calling", "killed by the calling suite and not by the kept tests"
    first: dict[str, str] = {}
    for r in sorted(rows, key=lambda r: r["id"]):
        if r["fate"] == "bank" and r["reference"] == "killed":
            r["class"] = first.setdefault(r["killers"], r["id"])
    return rows


def counts(rows: list[dict]) -> dict:
    """R7, R8: on the cleaned rows, per rule and overall: mutants, floor, reference, calling, the same
    with one mutant per class, and whether each rule enters the breadth count. Stops if the
    separation fails overall, or if kept+calling kills other than the floor."""
    bank = [r for r in rows if r["fate"] == "bank"]
    wrong = sorted(r["id"] for r in bank if (r["kept"] == "killed") != (r["kept_calling"] == "killed"))
    if wrong:
        stop(f"kept+calling kills other than the floor: {', '.join(wrong)}")

    def measure_of(selected: list[dict], everything: list[dict]) -> dict:
        one = {}
        for r in selected:
            one.setdefault(r["class"] or r["id"], r)
        per_class = list(one.values())
        return {"mutants": len(selected),
                "floor": sum(r["kept"] == "killed" for r in selected),
                "reference": sum(r["reference"] == "killed" for r in selected),
                "calling": sum(r["fate"] == "calling" for r in everything),
                "one_per_class": {"mutants": len(per_class),
                                  "floor": sum(r["kept"] == "killed" for r in per_class),
                                  "reference": sum(r["reference"] == "killed" for r in per_class)}}

    result = {"overall": measure_of(bank, rows), "rules": {}}
    for rule in RULES:
        scope = measure_of([r for r in bank if r["rule"] == rule], [r for r in rows if r["rule"] == rule])
        scope["breadth"] = scope["mutants"] >= 8 and scope["reference"] - scope["floor"] >= 5
        result["rules"][rule] = scope
    overall = result["overall"]
    if overall["reference"] - overall["floor"] < 5:
        stop(f"the reference kills {overall['reference'] - overall['floor']} mutants more than the floor, "
             f"fewer than 5: nothing runs")
    return result


def csv_bytes(rows: list[dict]) -> bytes:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=COLUMNS, lineterminator="\n")
    writer.writeheader()
    for r in sorted(rows, key=lambda r: r["id"]):
        writer.writerow({k: r.get(k, "") for k in COLUMNS})
    return buffer.getvalue().encode("utf-8")


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def put(files: dict[Path, bytes]) -> None:
    """Writes every file next to its target first, then moves them all into place."""
    staged = []
    for target, data in files.items():
        tmp = target.with_name(f".{target.name}.tmp")
        tmp.write_bytes(data)
        staged.append((tmp, target))
    for tmp, target in staged:
        os.replace(tmp, target)


def measure(root: Path = REPO, *, cosmic_ray: str | None = None, workers: int = 4,
            check_committed: bool = True, timeout: float = TIMEOUT) -> list[dict]:
    """First pass (R9): writes `bank/mutants.csv` and `bank/timings.json`, prints what the author
    reviews. Returns the rows."""
    root = Path(root)
    cosmic_ray = str(Path(cosmic_ray or COSMIC_RAY).expanduser())
    check_inputs(root, check_committed=check_committed)
    check_cosmic_ray(root, cosmic_ray)
    mutants = enumerate_mutants(root, cosmic_ray)
    slowest = dict.fromkeys(SUITES, 0.0)
    lock = threading.Lock()
    with tempfile.TemporaryDirectory(prefix="bank-measure-") as scratch:
        original = layout(root, Path(scratch) / "original")
        for suite in SUITES:
            outcome, failing = run_suite(original, suite, timeout)
            if outcome != "survived":
                stop(f"the {suite} suite does not pass on the original code: {outcome} {failing[:5]}")
        pristine = (original / MODULE).read_bytes()
        trees: list[Path] = []
        free = []
        for n in range(max(1, workers)):
            trees.append(layout(root, Path(scratch) / f"w{n}"))
            free.append(trees[-1])

        def one(m: Mutant) -> dict:
            with lock:
                tree = free.pop()
            try:
                (tree / MODULE).write_bytes(pristine)
                done = subprocess.run([cosmic_ray, "apply", MODULE, m.operator, str(m.occurrence)], cwd=tree,
                                      capture_output=True, text=True)
                if done.returncode != 0 or (tree / MODULE).read_bytes() == pristine:
                    stop(f"cosmic-ray could not apply {m.id}: {done.stderr.strip()[-300:]}")
                row = {"id": m.id, "line": str(m.line), "rule": m.rule, "operator": m.operator,
                       "occurrence": str(m.occurrence)}
                for suite in SUITES:
                    start = time.monotonic()
                    outcome, failing = run_suite(tree, suite, timeout)
                    with lock:
                        slowest[suite] = max(slowest[suite], time.monotonic() - start)
                    row[suite] = outcome
                    if suite == "reference":
                        row["killers"] = killers_digest(failing)
                        row["failing"] = failing
                (tree / MODULE).write_bytes(pristine)
                return row
            finally:
                with lock:
                    free.append(tree)

        with ThreadPoolExecutor(max_workers=len(trees)) as pool:
            rows = list(pool.map(one, mutants))
    kills = sorted((r["id"], test) for r in rows for test in r.pop("failing"))
    put({root / "bank" / "mutants.csv": csv_bytes(rows),
         root / "bank" / "kills.csv": "".join(["id,test\n", *(f"{csv_field(m)},{csv_field(t)}\n" for m, t in kills)])
         .encode("utf-8"),
         root / "bank" / "timings.json": (json.dumps({s: round(slowest[s], 2) for s in SUITES}, indent=2,
                                                     sort_keys=True) + "\n").encode("utf-8")})
    to_review = [r["id"] for r in sorted(rows, key=lambda r: r["id"])
                 if "timeout" in (r[s] for s in SUITES) or r["reference"] != "killed"]
    print(f"{len(rows)} mutants measured; for the author to review in bank/review.csv ({len(to_review)}):")
    for mid in to_review:
        print(f"  {mid}")
    return rows


def csv_field(value: str) -> str:
    buffer = io.StringIO()
    csv.writer(buffer, lineterminator="").writerow([value])
    return buffer.getvalue()


def nine_hashes(root: Path) -> dict[str, str]:
    bank = Path(root) / "bank"
    return {"bank/cosmic-ray.toml": sha((bank / "cosmic-ray.toml").read_bytes()),
            "bank/mutants.csv": sha((bank / "mutants.csv").read_bytes()),
            "bank/review.csv": sha((bank / "review.csv").read_bytes()),
            "bank/calling/": folder_hash(bank / "calling"),
            "scripts/strip_asserts.py": sha((SCRIPTS / "strip_asserts.py").read_bytes()),
            "bank/rules.csv": sha((bank / "rules.csv").read_bytes()),
            "bank/bank.json": sha((bank / "bank.json").read_bytes()),
            "bank/kills.csv": sha((bank / "kills.csv").read_bytes()),
            "bank/pytest.ini": sha((bank / "pytest.ini").read_bytes())}


def freeze(root: Path = REPO, *, check_committed: bool = True, cosmic_ray: str | None = None) -> dict[str, str]:
    """Second pass (R9, R10): cleans with `bank/review.csv`, rewrites `bank/mutants.csv`, writes
    `bank/bank.json`, and prints and returns the nine hashes of section 3."""
    root = Path(root)
    cosmic_ray = str(Path(cosmic_ray or COSMIC_RAY).expanduser())
    inputs = check_inputs(root, check_committed=check_committed)
    tools = check_cosmic_ray(root, cosmic_ray)
    measured = root / "bank" / "mutants.csv"
    if not measured.is_file():
        stop("bank/mutants.csv is missing: run --measure first")
    kills_path = root / "bank" / "kills.csv"
    if not kills_path.is_file():
        stop("bank/kills.csv is missing: run --measure first")
    failing: dict[str, list[str]] = {}
    for k in read_csv(kills_path):
        failing.setdefault(k["id"], []).append(k["test"])
    reviewed = root / "bank" / "review.csv"
    if not reviewed.is_file():
        stop("bank/review.csv is missing: the author writes it after --measure")
    review = {r["id"]: (r["fate"], r["reason"]) for r in read_csv(reviewed)}
    rows = clean(read_csv(measured), review)
    wrong = sorted(r["id"] for r in rows if killers_digest(failing.get(r["id"], [])) != r["killers"])
    if wrong or set(failing) - {r["id"] for r in rows}:
        stop(f"bank/kills.csv does not match the killers of bank/mutants.csv: {wrong[:5]}")
    counted = counts(rows)
    record = {"commit": scripts_commit(),
              "versions": {"python": platform.python_version(), "pytest": pytest_version(), **tools},
              "inputs": inputs,
              "bank": sorted(r["id"] for r in rows if r["fate"] == "bank"),
              "counts": counted}
    put({measured: csv_bytes(rows),
         root / "bank" / "bank.json": (json.dumps(record, indent=2, ensure_ascii=False, sort_keys=True) + "\n")
         .encode("utf-8")})
    hashes = nine_hashes(root)
    for path, digest in hashes.items():
        print(f"{digest}  {path}")
    return hashes


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--measure", action="store_true")
    mode.add_argument("--freeze", action="store_true")
    ap.add_argument("--root", type=Path, default=REPO)
    ap.add_argument("--cosmic-ray", default=COSMIC_RAY)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args(argv)
    if a.measure:
        measure(a.root.expanduser(), cosmic_ray=a.cosmic_ray, workers=a.workers)
    else:
        freeze(a.root.expanduser(), cosmic_ray=a.cosmic_ray)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
