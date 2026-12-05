#!/usr/bin/env python3
"""Mutation testing of prepare_case.py and split_tests.py against scripts/tests, test by test, and the
matrix of requirement x script x test it gives (MUTATION.md).

    python3 process/testing/mutate_scripts.py --cosmic-ray ~/.venvs/lex-mutation/bin/cosmic-ray \\
        [--workers 6] [--out <results.jsonl>]

cosmic-ray (8.9, the protocol's version) generates and applies each mutant; this script runs the whole
suite against it, in one git worktree per worker (the working copy of `scripts/` is copied in), and
records which tests turned red. A mutant survives when the suite passes. Each line of a script belongs
to the requirements of the nearest `# [..]` tag above it. Standard library only.

Two shortcuts, both declared in MUTATION.md: the suite stops at its first failure (`-x`), so a killed
mutant names the first test that killed it, not all of them; and the variants of `/` are left out,
since in these scripts `/` only joins `Path` objects and every variant raises `TypeError`.
"""
from __future__ import annotations

import argparse
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCRIPTS = ("scripts/prepare_case.py", "scripts/split_tests.py")
SKIPPED_OPERATORS = re.compile(r"ReplaceBinaryOperator_Div_")
TAG = re.compile(r"^\s*# \[([^\]]+)\]\s*$")
PYTEST = Path(sys.executable).with_name("pytest")


def run(argv, cwd, **kw):
    return subprocess.run(argv, cwd=cwd, capture_output=True, text=True, **kw)


def jobs(cr: str, scratch: Path) -> list[dict]:
    found = []
    for script in SCRIPTS:
        name = Path(script).stem
        config = scratch / f"{name}.toml"
        config.write_text(f'[cosmic-ray]\nmodule-path = "{script}"\ntimeout = 600.0\nexcluded-modules = []\n'
                          f'test-command = "true"\n\n[cosmic-ray.distributor]\nname = "local"\n', encoding="utf-8")
        session = scratch / f"{name}.sqlite"
        done = run([cr, "init", str(config), str(session)], REPO)
        if done.returncode != 0:
            sys.exit(f"cosmic-ray init failed for {script}: {done.stderr}")
        for line in run([cr, "dump", str(session)], REPO).stdout.splitlines():
            item = json.loads(line)[0]
            for m in item["mutations"]:
                if SKIPPED_OPERATORS.search(m["operator_name"]):
                    continue
                found.append({"script": script, "operator": m["operator_name"], "occurrence": m["occurrence"],
                              "line": m["start_pos"][0]})
    return found


def tags_by_line(source: str) -> dict[int, list[str]]:
    current: list[str] = ["untagged"]
    out = {}
    for number, line in enumerate(source.splitlines(), 1):
        m = TAG.match(line)
        if m:
            current = [t.strip() for t in m.group(1).split(",")]
        out[number] = current
    return out


def worker(cr: str, tree: Path, pristine: dict[str, bytes], work: queue.Queue, results: list, lock: threading.Lock,
           out) -> None:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")} | {"PYTHONDONTWRITEBYTECODE": "1"}
    while True:
        try:
            job = work.get_nowait()
        except queue.Empty:
            return
        for path, data in pristine.items():
            (tree / path).write_bytes(data)
        applied = run([cr, "apply", job["script"], job["operator"], str(job["occurrence"])], tree)
        mutated = (tree / job["script"]).read_bytes()
        if applied.returncode != 0 or mutated == pristine[job["script"]]:
            job |= {"outcome": "not applied", "red": [], "detail": applied.stderr[-300:]}
        else:
            before = pristine[job["script"]].decode("utf-8").splitlines()
            after = mutated.decode("utf-8").splitlines()
            job["mutated_line"] = next((a for b, a in zip(before, after) if a != b), "").strip()[:160]
            try:
                done = run([str(PYTEST), "-q", "-x", "-p", "no:cacheprovider", "-rfE", "scripts/tests"], tree,
                           env=env, timeout=900)
                red = sorted({re.sub(r"\[.*", "", t) for t in
                              re.findall(r"^(?:FAILED|ERROR) \S+::(\S+)", done.stdout, re.M)})
                job |= {"outcome": "survived" if done.returncode == 0 else "killed", "red": red,
                        "exit": done.returncode}
            except subprocess.TimeoutExpired:
                job |= {"outcome": "killed", "red": ["<timeout>"], "exit": "timeout"}
        with lock:
            results.append(job)
            out.write(json.dumps(job, ensure_ascii=False) + "\n")
            out.flush()
            print(f"{len(results):4d} {job['outcome']:11} {job['script'].split('/')[-1]}:{job['line']} "
                  f"{job['operator'].split('/')[-1]}#{job['occurrence']} red={len(job['red'])}", flush=True)


def matrix(results: list[dict], sources: dict[str, str]) -> str:
    tags = {s: tags_by_line(src) for s, src in sources.items()}
    tests = sorted({t for r in results for t in r["red"] if t != "<timeout>"})
    rows: dict[tuple[str, str], dict] = defaultdict(lambda: {"mutants": 0, "killed": 0, "survived": [],
                                                            "by_test": defaultdict(int)})
    for r in results:
        if r["outcome"] == "not applied":
            continue
        for tag in tags[r["script"]].get(r["line"], ["untagged"]):
            row = rows[(r["script"].split("/")[-1], tag)]
            row["mutants"] += 1
            if r["outcome"] == "killed":
                row["killed"] += 1
                for t in r["red"]:
                    row["by_test"][t] += 1
            else:
                row["survived"].append(r)
    short = {t: re.sub(r"^test_item_(\d+)_.*$", r"\1", t).replace("test_spec_data_matches_the_spec", "g") for t in tests}
    order = sorted(rows, key=lambda k: (k[0], [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", k[1])]))
    head = "| Script | Requirement | Mutants | Killed | Survived | " + " | ".join(short[t] for t in tests) + " |"
    lines = [head, "|" + "---|" * (5 + len(tests))]
    for key in order:
        row = rows[key]
        lines.append(f"| `{key[0]}` | {key[1]} | {row['mutants']} | {row['killed']} | {len(row['survived'])} | "
                     + " | ".join(str(row["by_test"].get(t, "")) for t in tests) + " |")
    survivors = sorted({(r["script"], r["line"], r["operator"], r["occurrence"], r.get("mutated_line", ""))
                        for row in rows.values() for r in row["survived"]})
    total = [r for r in results if r["outcome"] != "not applied"]
    text = [f"# Mutation of the scripts\n",
            f"{len(total)} mutants applied ({sum(r['outcome'] == 'killed' for r in total)} killed, "
            f"{sum(r['outcome'] == 'survived' for r in total)} survived); "
            f"{sum(r['outcome'] == 'not applied' for r in results)} not applied. Columns are the tests "
            f"(their item numbers; g is the guard); a cell counts the mutants of that row the test killed "
            f"first (the suite stops at its first failure). The variants of `/` are left out: here `/` only "
            f"joins `Path` objects, and every variant raises `TypeError`.\n",
            *lines, "", "## Survivors", "", "| Script:line | Operator | Mutated line |", "|---|---|---|"]
    text += [f"| `{s.split('/')[-1]}:{l}` | {o.split('/')[-1]}#{n} | `{m}` |" for s, l, o, n, m in survivors]
    return "\n".join(text) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--cosmic-ray", required=True)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--out", type=Path, default=Path(tempfile.gettempdir()) / "mutation-results.jsonl")
    ap.add_argument("--matrix-only", action="store_true", help="build MUTATION.md from --out, run nothing")
    a = ap.parse_args(argv)
    sources = {s: (REPO / s).read_text(encoding="utf-8") for s in SCRIPTS}
    if a.matrix_only:
        results = [json.loads(l) for l in a.out.read_text(encoding="utf-8").splitlines() if l.strip()]
    else:
        scratch = Path(tempfile.mkdtemp(prefix="mutate-"))
        todo = jobs(a.cosmic_ray, scratch)
        print(f"{len(todo)} mutants", flush=True)
        pristine = {p: (REPO / p).read_bytes() for p in [*SCRIPTS, *[f"scripts/tests/{f.name}" for f in
                                                                     (REPO / "scripts/tests").iterdir() if f.is_file()]]}
        work: queue.Queue = queue.Queue()
        for job in todo:
            work.put(job)
        trees = []
        results: list[dict] = []
        lock = threading.Lock()
        try:
            for n in range(a.workers):
                tree = scratch / f"w{n}"
                run(["git", "worktree", "add", "--detach", str(tree), "HEAD"], REPO)
                trees.append(tree)
            with open(a.out, "w", encoding="utf-8") as out:
                threads = [threading.Thread(target=worker, args=(a.cosmic_ray, t, pristine, work, results, lock, out))
                           for t in trees]
                for t in threads:
                    t.start()
                for t in threads:
                    t.join()
        finally:
            for tree in trees:
                run(["git", "worktree", "remove", "--force", str(tree)], REPO)
            shutil.rmtree(scratch, ignore_errors=True)
    (REPO / "process/testing/MUTATION.md").write_text(matrix(results, sources), encoding="utf-8")
    print(f"matrix written: {REPO / 'process/testing/MUTATION.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
