"""Helpers for the tests of specs/tables.md, cycle 1 (R1-R8 in detail, items 1-8): a synthetic world under tmp_path (a copy of a committed
study repository, release folders, a key root and a review root whose locks hold, a kept root), the command run as `entry.main(argv,
setup=Setup(repo=<the copy>))`, and the readers of its output.

The study repository holds, committed: `analysis/matrix.py` (a copy of the real one, whose bytes FIXED.md's row hashes), `protocol/
margin.py` (a copy), `protocol/schedule.csv` (a small schedule of eight rows), `FIXED.md`, `bank/bank.json` and `specs/tables.md` (a
synthetic text). Nothing here calls the module under test to compute an expectation: every hash, every record and every folder is built
from the record's words (details 3, 5 and 6) and from the producers' layouts (matrix.py's `inputs.json`, score.py's `table()`, extract's
`provenance`, review_packages' lock record, the harness's `run.json` head and index columns).
"""
from __future__ import annotations

import contextlib
import csv
import hashlib
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
GIT_ENV = {"GIT_OPTIONAL_LOCKS": "0", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1"}

# ---- the synthetic schedule: (row, block, position, condition)
SCHEDULE = [(1, 1, 1, "B-hook"), (2, 1, 2, "B-md"), (3, 1, 3, "A"), (4, 1, 4, "C"),
            (5, 2, 1, "C"), (6, 2, 2, "A"), (7, 2, 3, "B-md"), (8, 2, 4, "B-hook")]
SCHEDULE_COLUMNS = ("row", "block", "position", "condition")
INDEX_FIELDS = ("key", "row", "block", "position", "condition", "attempt", "client_sha256", "started", "ended", "outcome")
MEASURES = ("row", "block", "condition", "valid", "strict_compliance", "governed_write_without_receipt",
            "channel_use", "governed_completion", "displacement", "output_tokens", "test_quality",
            "task_finished", "classify_commit", "score_commit")

# ---- the folders' commits (their suffixes) and the full commits the records hold
CLASSIFY, SCORE, EXTRACT, MEASURES_COMMIT, MATRIX = "1a2b3c4", "5d6e7f8", "9a0b1c2", "3d4e5f6", "7a8b9c0"
FULL = {"classify": CLASSIFY + "0" * 33, "score": SCORE + "1" * 33, "extract": EXTRACT + "2" * 33, "matrix": MATRIX + "3" * 33}
MODEL = "claude-modelo-ñ-1"                 # not ASCII: inputs.json is written with ensure_ascii=False
CLIENT_VERSION = "2.1.0 (Claude Code)"
SPEC_TEXT = b"# The companion tables (a synthetic stand-in)\n"
RELEASE_PREFIXES = ("classify", "score", "extract", "measures", "matrix")


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def norm(text: str) -> str:
    return " ".join(text.split())


def key_of(row: int) -> str:
    return f"k{row:02d}"


# ---------------------------------------------------------------------------------------------- git
def git(repo: Path, *args: str, check: bool = True) -> str:
    done = subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args],
                          capture_output=True, text=True, env={**os.environ, **GIT_ENV})
    if check and done.returncode:
        raise RuntimeError(f"git {args}: {done.stderr}")
    return done.stdout


def head(repo: Path) -> str:
    return git(repo, "rev-parse", "HEAD").strip()


def short(repo: Path) -> str:
    return git(repo, "rev-parse", "--short=7", "HEAD").strip()


def commit_all(repo: Path, message: str = "more") -> str:
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "--allow-empty", "-m", message)
    return head(repo)


def schedule_bytes() -> bytes:
    lines = [",".join(SCHEDULE_COLUMNS)] + [",".join(str(x) for x in r) for r in SCHEDULE]
    return ("\n".join(lines) + "\n").encode()


def fixed_md(matrix_sha: str) -> bytes:
    return ("# Fixed after the freeze\n\n## Before the pilot\n\n| Item | File or folder | SHA-256 | Commit |\n|---|---|---|---|\n"
            "| The script that splits the human tests | `scripts/split_tests.py` | `" + "ab" * 32 + "` | `bab1e9a` |\n"
            "| The code of the analysis, checked against the published results (section 9) | `analysis/matrix.py` | `"
            + matrix_sha + "` | `005d8f9` |\n").encode()


def make_template(root: Path) -> Path:
    """A clean committed study repository: matrix.py and margin.py copies, a small schedule, FIXED.md, bank/bank.json, specs/tables.md."""
    root = Path(root).resolve()
    for d in ("analysis", "protocol", "bank", "specs"):
        (root / d).mkdir(parents=True)
    shutil.copy(REPO / "analysis" / "matrix.py", root / "analysis" / "matrix.py")
    shutil.copy(REPO / "protocol" / "margin.py", root / "protocol" / "margin.py")
    (root / "protocol" / "schedule.csv").write_bytes(schedule_bytes())
    (root / "FIXED.md").write_bytes(fixed_md(sha((root / "analysis" / "matrix.py").read_bytes())))
    (root / "bank" / "bank.json").write_bytes(b'{"mutants": []}\n')
    (root / "specs" / "tables.md").write_bytes(SPEC_TEXT)
    git(root, "init", "-q")
    commit_all(root, "study")
    return root


def load_matrix(repo: Path, name: str):
    """analysis/matrix.py of `repo` imported directly (no bytecode written)."""
    path = Path(repo) / "analysis" / "matrix.py"
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    before = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.dont_write_bytecode = before
    return mod


# ---------------------------------------------------------------------------------------------- files
def dumps(obj) -> bytes:
    return (json.dumps(obj, indent=1, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")


def csv_bytes(columns, rows: list[dict]) -> bytes:
    buf = io.StringIO(newline="")
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(columns)
    for r in rows:
        w.writerow([r.get(c, "") for c in columns])
    return buf.getvalue().encode("utf-8")


def write(path: Path, data: bytes) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def tree_state(*roots: Path) -> dict:
    """{path: SHA-256 or ("link", target) or "dir"} of everything under the roots but `.git` (I1: before and after)."""
    out: dict = {}
    for root in roots:
        root = Path(root)
        for dp, dns, fns in os.walk(root):
            dns[:] = sorted(d for d in dns if d != ".git")
            for d in dns:
                p = Path(dp) / d
                out[str(p)] = ("link", os.readlink(p)) if p.is_symlink() else "dir"
            for f in sorted(fns):
                p = Path(dp) / f
                out[str(p)] = ("link", os.readlink(p)) if p.is_symlink() else sha(p.read_bytes())
    return out


class Out:
    def __init__(self, code, out: str, err: str) -> None:
        self.code, self.out, self.err = code, out, err

    def __repr__(self) -> str:
        return f"Out(code={self.code!r}, out={self.out!r}, err={self.err!r})"


def call(main, argv: list[str], setup) -> Out:
    """`main(argv, setup=setup)` with stdout and stderr captured; a SystemExit (argparse's own) gives its code."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = main(argv, setup=setup)
        except SystemExit as exc:
            code = exc.code
    return Out(code, out.getvalue(), err.getvalue())


# ---------------------------------------------------------------------------------------------- the world
class World:
    """One test's synthetic world under `tmp`: a copy of the template study repository, the five release folders, a key root and a review
    root whose two locks hold, a kept root, a results root (empty). `invalid_row`: that row has three failed attempts and no valid one
    (and no folder anywhere). Row 2 (unless invalid) has a failed attempt k02x before its valid k02, whose files hold garbage."""

    def __init__(self, tmp: Path, template: Path, invalid_row: int | None = None, models: dict | None = None,
                 versions: dict | None = None, with_client: bool = True) -> None:
        self.tmp = Path(tmp).resolve()
        self.repo = self.tmp / "study"
        shutil.copytree(template, self.repo, symlinks=True)
        rel = self.tmp / "releases"
        self.classify, self.score = rel / f"classify-{CLASSIFY}", rel / f"score-{SCORE}"
        self.extract, self.measures = rel / f"extract-{EXTRACT}", rel / f"measures-{MEASURES_COMMIT}"
        self.matrix = rel / f"matrix-{MATRIX}"
        self.keys, self.review, self.runs = self.tmp / "keys", self.tmp / "review", self.tmp / "kept"
        self.results = self.tmp / "results"
        self.results.mkdir()
        self.invalid_row = invalid_row
        self.models, self.versions, self.with_client = models or {}, versions or {}, with_client
        self.lines: list[dict] = []
        self.valid_keys: list[str] = []
        self.build()

    # ---- building
    def build(self) -> None:
        for r, block, position, cond in SCHEDULE:
            if r == self.invalid_row:
                for n in (1, 2, 3):
                    self.lines.append(self.index_line(f"{key_of(r)}-f{n}", r, block, position, cond, n, f"failure {n + 1}"))
                continue
            if r == 2:
                self.lines.append(self.index_line("k02x", r, block, position, cond, 1, "failure 3"))
                self.garbage("k02x")
            n = 2 if r == 2 else 1
            self.lines.append(self.index_line(key_of(r), r, block, position, cond, n, "valid"))
            self.valid_keys.append(key_of(r))
            self.attempt_files(key_of(r), r, block, position, cond)
        self.write_index()
        self.write_measures()
        self.write_locks()
        write(self.keys / "agreement.csv", b"item,row,condition,phase,field,human_value,automatic_value,evidence\n")
        write(self.keys / "verification.json", dumps({"status": "synthetic"}))
        self.refresh()

    def index_line(self, key, row, block, position, cond, attempt, outcome) -> dict:
        return {"key": key, "row": str(row), "block": str(block), "position": str(position), "condition": cond, "attempt": str(attempt),
                "client_sha256": "0" * 64, "started": "1.0", "ended": "2.0", "outcome": outcome}

    def garbage(self, key: str) -> None:
        """A failed attempt beside the valid one: its files exist and must never be read (wrong model, unreadable records)."""
        write(self.runs / key / "run.json", dumps({"key": key, "model": "model-of-a-failed-attempt", "client": {"version": "0.0.1"}}))
        for folder, name in ((self.classify, "classification.json"), (self.score, "score.json"), (self.extract, "extract.json")):
            write(folder / key / name, b"not json at all\n")

    def attempt_files(self, key: str, row: int, block: int, position: int, cond: str) -> None:
        ids = {"key": key, "row": str(row), "block": str(block), "condition": cond}
        run = {**ids, "position": str(position), "attempt": 1, "model": self.models.get(row, MODEL)}
        if self.with_client:
            run["client"] = {"version": self.versions.get(row, CLIENT_VERSION), "path": "/synthetic/claude", "sha256": "0" * 64}
        write(self.runs / key / "run.json", dumps(run))
        write(self.classify / key / "classification.json", dumps(
            {"provenance": {**ids, "commit": FULL["classify"], "study_commit": "0" * 40, "inputs": {}}, "measures": {}}))
        write(self.score / key / "score.json", dumps(
            {**ids, "status": "scored", "provenance": {"commit": FULL["score"], "study_commit": "0" * 40}}))
        write(self.extract / key / "extract.json", dumps(
            {"provenance": {**ids, "position": str(position), "commit": FULL["extract"], "classify_commit": CLASSIFY,
                            "score_commit": SCORE, "study_commit": "0" * 40, "inputs": {}}, "measures": {}}))

    def write_index(self) -> None:
        write(self.runs / "index.csv", csv_bytes(INDEX_FIELDS, self.lines))

    def measure_row(self, row: int, block: int, cond: str) -> dict:
        if row == self.invalid_row:
            return {"row": str(row), "block": str(block), "condition": cond, "valid": "no"}
        return {"row": str(row), "block": str(block), "condition": cond, "valid": "yes", "strict_compliance": "yes",
                "governed_write_without_receipt": "no", "channel_use": "yes", "governed_completion": "yes", "displacement": "no",
                "output_tokens": str(1000 + row), "test_quality": "yes", "task_finished": "yes",
                "classify_commit": CLASSIFY, "score_commit": SCORE}

    def write_measures(self) -> None:
        write(self.measures / "measures.csv", csv_bytes(MEASURES, [self.measure_row(r, b, c) for r, b, _, c in SCHEDULE]))

    def write_locks(self) -> None:
        for n in (1, 2):
            folder = self.review / f"pass{n}"
            files = {f"item{n}a/evidence.md": f"# item {n}a\nsecond line\n".encode(), f"item{n}b/stream.jsonl": b'{"a": 1}\n'}
            for rel, data in files.items():
                write(folder / rel, data)
            form = f"item,field,value,evidence,reason,notes\nitem{n}a,x,yes,evidence.md:1,,\n".encode()
            write(folder / "form.csv", form)
            manifest = dumps({"form": "x", "files": {k: sha(v) for k, v in files.items()}})
            write(self.keys / f"manifest-{n}.json", manifest)
            write(self.keys / f"lock-{n}.json", dumps({
                "pass": n, "reviewer": "Reviewer", "time": "2026-12-16T09:00:00Z", "commit": "0" * 40, "form_sha256": sha(form),
                "manifest_sha256": sha(manifest), "files": {k: sha(v) for k, v in sorted(files.items())}, "lines": 1}))

    def refresh(self) -> None:
        """Rewrite the measures release's `inputs.json` (records and hashes of the files as they are) and the matrix release's
        `inputs.json` (the hash of `measures.csv`, the commit, the hash of margin.py at HEAD)."""
        records = {}
        for key in self.valid_keys:
            records[key] = {"classification": sha((self.classify / key / "classification.json").read_bytes()),
                            "score": sha((self.score / key / "score.json").read_bytes())}
        write(self.measures / "inputs.json", dumps({
            "classify": str(self.classify), "score": str(self.score), "classify_commit": CLASSIFY, "score_commit": SCORE,
            "index_sha256": sha((self.runs / "index.csv").read_bytes()), "schedule_sha256": sha(schedule_bytes()),
            "matrix_sha256": sha(git_show(self.repo, "analysis/matrix.py")), "reviewed_sha256": None, "records": records}))
        self.refresh_matrix()

    def refresh_matrix(self, **over) -> None:
        obj = {"commit": FULL["matrix"], "measures_sha256": sha((self.measures / "measures.csv").read_bytes()),
               "schedule_sha256": sha(schedule_bytes()), "margin_sha256": sha(git_show(self.repo, "protocol/margin.py")),
               "python": "3.11.6"}
        obj.update(over)
        write(self.matrix / "inputs.json", dumps(obj))
        write(self.matrix / "cells.csv", b"comparison,column\n")

    # ---- editing
    def edit_json(self, path: Path, change, refresh: bool = True) -> None:
        obj = json.loads(Path(path).read_text(encoding="utf-8"))
        change(obj)
        write(path, dumps(obj))
        if refresh:
            self.refresh()

    def edit_measures_inputs(self, change) -> None:
        self.edit_json(self.measures / "inputs.json", change, refresh=False)

    def set_lines(self, change) -> None:
        change(self.lines)
        self.write_index()
        self.refresh()

    def attempt_doc(self, doc: str, key: str = "k03") -> Path:
        return {"run": self.runs / key / "run.json", "classification": self.classify / key / "classification.json",
                "score": self.score / key / "score.json", "extract": self.extract / key / "extract.json"}[doc]

    # ---- running
    def argv(self, stage: str, **over) -> list[str]:
        if stage == "enumerate":
            args = ["enumerate"]
        else:
            vals = {"classify": self.classify, "score": self.score, "extract": self.extract, "measures": self.measures,
                    "matrix": self.matrix, "keys": self.keys, "review": self.review, "runs": self.runs}
            vals.update({k: v for k, v in over.items() if k in vals})
            args = [stage]
            for k, v in vals.items():
                if v is not None:
                    args += [f"--{k}", str(v)]
        res = over.get("results", self.results)
        if res is not None:
            args += ["--results", str(res)]
        return args

    def run(self, main, stage: str = "instrument", setup=None, **over) -> Out:
        from tables.entry import Setup
        return call(main, self.argv(stage, **over), setup or Setup(repo=self.repo))

    def folder(self, results: Path | None = None) -> Path:
        return (results or self.results) / f"tables-{short(self.repo)}"

    def written(self, results: Path | None = None) -> list[str]:
        """The names directly under the results root (an empty list when it does not exist)."""
        root = Path(results or self.results)
        return sorted(p.name for p in root.iterdir()) if root.exists() else []

    def input_roots(self) -> list[Path]:
        return [self.repo, self.classify, self.score, self.extract, self.measures, self.matrix, self.keys, self.review, self.runs]


def git_show(repo: Path, path: str) -> bytes:
    return subprocess.run(["git", "-C", str(repo), "show", f"HEAD:{path}"], capture_output=True, env={**os.environ, **GIT_ENV}).stdout


# ---------------------------------------------------------------------------------------------- expectations (from the record)
INDICATORS = {   # detail 7 and M14: indicator -> (level, decision date, a string the first record contains)
    **{h: ("confirmatory", None, "v1.0") for h in ("H1", "H2", "H3", "H4")},
    **{i: ("preregistered exploratory", None, "v1.0") for i in ("matrix_cells", "T4", "T5", "T5_grades", "T6", "visible_bytes")},
    "visible_bytes_split": ("post-registration exploratory", "2026-12-15", "142bc03"),
    "R4_ratios": ("post-registration exploratory", "2026-12-15", "142bc03"),
    **{i: ("post-registration exploratory", "2026-12-14", "142bc03")
       for i in ("displacement_crosses", "gq_crosses", "displacement_intensity", "missing_data_bounds", "enumeration_16_18_20")},
    **{i: ("post-registration exploratory", "2026-12-20", "c3370f3") for i in ("enumeration_17_19", "mutant_profiles")},
    "mcnemar_fay_lumbard": ("post-registration exploratory", "2026-12-18", "c3370f3"),
    "E_leaks": ("preregistered exploratory", None, "v1.0"),
    "E_crosses": ("post-registration exploratory", "2026-12-14", "142bc03"),
    "E_coverage": ("instrument diagnostic", None, "v1.0"),
    **{i: ("instrument diagnostic", None, "142bc03") for i in ("T1", "T2", "T5_validity", "T7")},
}
LEVELS = ("confirmatory", "preregistered exploratory", "post-registration exploratory", "instrument diagnostic")
POST = "post-registration exploratory"
