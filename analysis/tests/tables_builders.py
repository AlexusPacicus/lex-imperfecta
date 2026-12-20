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
# a FICTITIOUS protocol/PREDICTIONS.md (cycle 2, M9): the tests never read the author's frozen predictions
PREDICTIONS_TEXT = (
    "# Predictions (a fictitious stand-in)\n\nAn introduction that names no hypothesis.\n\n"
    "## H1 strict compliance\nH1 line one: B-hook above A.\nH1 line two, with accents: é ñ.\n\n"
    "### Detail of the first\na nested sub-heading kept inside H1\n\n"
    "## H2 displacement\nH2 line one.\n\n"
    "## H3 output tokens\nH3 line one.\n\n"
    "## H4 governed completion\nH4 line one, last line with its end.\n").encode("utf-8")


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


def schedule_bytes(schedule=None) -> bytes:
    lines = [",".join(SCHEDULE_COLUMNS)] + [",".join(str(x) for x in r) for r in (schedule or SCHEDULE)]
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
    (root / "protocol" / "PREDICTIONS.md").write_bytes(PREDICTIONS_TEXT)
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
# ---------------------------------------------------------------------------------------------- the matrix release's layouts (analysis/matrix.py)
MINUS = "\u2212"
COMPARISONS = (("C", "A"), ("B-hook", "A"), ("B-md", "A"), ("C", "B-hook"), ("B-md", "B-hook"), ("C", "B-md"))
COLUMNS = ("strict_compliance", "channel_use", "governed_completion", "displacement", "output_tokens", "test_quality", "task_finished")
CONFIRMATORY = {("B-hook", "A", "strict_compliance"): "H1", ("C", "A", "displacement"): "H2",
                ("C", "B-hook", "output_tokens"): "H3", ("C", "B-md", "governed_completion"): "H4"}
CELLS = ("comparison", "column", "confirmatory", "level", "m", "kind", "n_cause", "a", "b", "c", "d", "first_count", "second_count",
         "first_without_receipt", "second_without_receipt", "lower_rank", "upper_rank", "estimate", "lower", "upper", "estimate_ratio",
         "lower_ratio", "upper_ratio", "letter", "sign", "text", "reading", "first_classify_commits", "second_classify_commits",
         "first_score_commits", "second_score_commits")
PAIRS = ("comparison", "column", "block", "first_row", "second_row", "first_value", "second_value")
CONDITIONS = ("A", "B-hook", "B-md", "C")
# the files `results` writes (cycle 2, detail 3), beside which `instrument` and `sensitivity` write `inputs.json` alone
RESULTS_FILES = sorted(["inputs.json", "t3.csv", "predictions.md", "f1-matrix.svg", *[f"f2-forest-{c}.svg" for c in COLUMNS], "f3.csv",
                        "f3.svg", "r4.csv", "r4_blocks.csv", "h3_bytes.csv", "t6.csv", "t6_summary.csv"])
# the six-block schedule of cycle 2 (a block per line; the conditions in the order of their positions)
ORDERS = (("B-hook", "B-md", "A", "C"), ("C", "A", "B-md", "B-hook"), ("A", "C", "B-hook", "B-md"),
          ("B-md", "B-hook", "C", "A"), ("C", "B-hook", "A", "B-md"), ("A", "B-md", "C", "B-hook"))
SCHEDULE6 = [(4 * b + p + 1, b + 1, p + 1, cond) for b, order in enumerate(ORDERS) for p, cond in enumerate(order)]


def row_of(schedule, block: int, cond: str) -> int:
    return next(r for r, b, _, c in schedule if b == block and c == cond)


def svg_bytes(name: str) -> bytes:
    """A synthetic SVG whose bytes carry CRLF, a non-ASCII letter and no final newline (so a text-mode copy would change them)."""
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10">\r\n<text>{name} caf\u00e9</text>\r\n</svg>'.encode("utf-8")


def m(value, availability: str = "available", cause=None) -> dict:
    """An extract measure (specs/extraction.md R4): {"value", "availability", "cause", "provenance"}."""
    if availability == "available":
        return {"value": value, "availability": availability, "cause": None, "provenance": "observed"}
    return {"value": None, "availability": availability, "cause": cause, "provenance": "observed"}


def default_numbers(row: int, cond: str) -> dict:
    """The integer measures of the synthetic runs (a hand formula of the row; the tests read the same formulas)."""
    return {"reasoning_tokens": 10 * row, "input_tokens": 100 * row, "cache_creation_5m_input_tokens": 7 * row,
            "cache_creation_1h_input_tokens": 3 * row, "cache_read_input_tokens": 50 * row, "api_time_ms": 2000 + row,
            "rest_of_local_time_ms": 500 + row, "turns": row + 2, "visible_bytes": 400 + row, "visible_bytes_proposal": 100 + row,
            "visible_bytes_wrote": 200 + row, "visible_bytes_denied_or_refused": 10, "visible_bytes_rest": 90}


def default_injected(row: int, cond: str) -> dict:
    """A C run injected twice from a hook and once from a denial; the other conditions injected nothing (a known, empty map)."""
    if cond != "C":
        return {}
    return {"hook output": {"count": 2, "content_bytes": 100 + row, "content_unavailable": 0, "rendered_bytes": 150 + row, "rendered_unavailable": 0},
            "denial": {"count": 1, "content_bytes": 20, "content_unavailable": 1, "rendered_bytes": 25, "rendered_unavailable": 0}}


class World:
    """One test's synthetic world under `tmp`: a copy of the template study repository, the five release folders, a key root and a review
    root whose two locks hold, a kept root, a results root (empty). `invalid_row`: that row has three failed attempts and no valid one
    (and no folder anywhere); `invalid_rows` more of them. Row 2 (unless invalid) has a failed attempt k02x before its valid k02, whose files
    hold garbage.

    Cycle 2: the world is SEALED as ADDITIONS.md B2 and detail 1 of cycle 2 say (`SEALED.md` committed with a row for each lock and
    `t2.json`, the matrix release's commit that seal commit), the extract release holds `t2.json` and every valid run's `measures`, and the
    matrix release holds the files `results` reads (a hand-built `cells.csv` of the 42 cells, a `pairs.csv` generated by matrix.py's rule
    from `measures.csv`, `matrix.svg` and the seven forests).
      schedule      the schedule's rows (default SCHEDULE; SCHEDULE6 for six blocks), written to protocol/schedule.csv;
      tokens        {(block, condition): int or "unknown"} the `output_tokens` of measures.csv (default 1000 + row) and of extract;
      measures_over {row: {measures.csv field: value}}; extract_over {row: {measure name: measure dict}};
      pairs_drop    a predicate (comparison, column, block) -> True to leave that pairs.csv row out (the cell's `m` follows);
      predictions   the bytes of protocol/PREDICTIONS.md; seal_rows a function on the seal's rows (a list of (item, file, sha))."""

    def __init__(self, tmp: Path, template: Path, invalid_row: int | None = None, models: dict | None = None,
                 versions: dict | None = None, with_client: bool = True, schedule=None, invalid_rows=(), tokens: dict | None = None,
                 measures_over: dict | None = None, extract_over: dict | None = None, pairs_drop=None,
                 predictions: bytes | None = None, seal_rows=None, cells_edit=None) -> None:
        self.tmp = Path(tmp).resolve()
        self.repo = self.tmp / "study"
        shutil.copytree(template, self.repo, symlinks=True)
        self.schedule = list(schedule or SCHEDULE)
        if schedule:
            (self.repo / "protocol" / "schedule.csv").write_bytes(schedule_bytes(self.schedule))
        if predictions is not None:
            (self.repo / "protocol" / "PREDICTIONS.md").write_bytes(predictions)
        self.rel = self.tmp / "releases"
        self.classify, self.score = self.rel / f"classify-{CLASSIFY}", self.rel / f"score-{SCORE}"
        self.extract, self.measures = self.rel / f"extract-{EXTRACT}", self.rel / f"measures-{MEASURES_COMMIT}"
        self.matrix = self.rel / "matrix-unsealed"
        self.keys, self.review, self.runs = self.tmp / "keys", self.tmp / "review", self.tmp / "kept"
        self.results = self.tmp / "results"
        self.results.mkdir()
        self.invalid_row = invalid_row
        self.invalid_rows = set(invalid_rows)
        self.models, self.versions, self.with_client = models or {}, versions or {}, with_client
        self.tokens, self.measures_over, self.extract_over = tokens or {}, measures_over or {}, extract_over or {}
        self.pairs_drop, self.seal_rows, self.cells_edit = pairs_drop, seal_rows, cells_edit
        self.pre_seal = head(self.repo)
        self.seal_commit = None
        self.matrix_commit = None
        self.lines: list[dict] = []
        self.valid_keys: list[str] = []
        self.build()

    # ---- building
    def is_invalid(self, row: int) -> bool:
        return row == self.invalid_row or row in self.invalid_rows

    def build(self) -> None:
        for r, block, position, cond in self.schedule:
            if self.is_invalid(r):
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
        write(self.extract / "t2.json", dumps({"properties": {"P1": {"assessment": "no counterexample observed"}}, "synthetic": True}))
        self.seal()
        self.refresh()

    def seal(self) -> None:
        """ADDITIONS.md B2, cycle 2 detail 1: `SEALED.md` at the root, one row for each lock and for `t2.json` (SHA-256 of the files as they
        are), a further row of the author's assessments (recorded, not checked), committed; the matrix release's commit is that commit."""
        rows = [("Pass 1", "lock-1.json", sha((self.keys / "lock-1.json").read_bytes())),
                ("Pass 2", "lock-2.json", sha((self.keys / "lock-2.json").read_bytes())),
                ("The instrument audit", "t2.json", sha((self.extract / "t2.json").read_bytes())),
                ("The author's assessment of a discrepancy", "assessments/d1.md", "0" * 64)]
        if self.seal_rows:
            rows = self.seal_rows(rows)
        write(self.repo / "SEALED.md", sealed_md(rows))
        self.seal_commit = commit_all(self.repo, "seal")
        self.matrix_commit = self.seal_commit
        self.matrix = self.rel / f"matrix-{short(self.repo)}"

    def index_line(self, key, row, block, position, cond, attempt, outcome) -> dict:
        return {"key": key, "row": str(row), "block": str(block), "position": str(position), "condition": cond, "attempt": str(attempt),
                "client_sha256": "0" * 64, "started": "1.0", "ended": "2.0", "outcome": outcome}

    def garbage(self, key: str) -> None:
        """A failed attempt beside the valid one: its files exist and must never be read (wrong model, unreadable records)."""
        write(self.runs / key / "run.json", dumps({"key": key, "model": "model-of-a-failed-attempt", "client": {"version": "0.0.1"}}))
        for folder, name in ((self.classify, "classification.json"), (self.score, "score.json"), (self.extract, "extract.json")):
            write(folder / key / name, b"not json at all\n")

    def token(self, row: int, block: int, cond: str):
        return self.tokens.get((block, cond), 1000 + row)

    def run_measures(self, row: int, block: int, cond: str) -> dict:
        """The `measures` of a valid run's extract.json (specs/extraction.md R4, R5, R9, R10)."""
        tok = self.token(row, block, cond)
        out = {"output_tokens": m(None, "unknown", "the token check failed") if tok == "unknown" else m(tok)}
        for name, value in default_numbers(row, cond).items():
            out[name] = m(value)
        out["duplication_factor"] = m(None, "undefined", "no governed write bytes")
        out["injected_by_category"] = m(default_injected(row, cond))
        out.update(self.extract_over.get(row, {}))
        return out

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
                            "score_commit": SCORE, "study_commit": "0" * 40, "inputs": {}},
             "measures": self.run_measures(row, block, cond)}))

    def write_index(self) -> None:
        write(self.runs / "index.csv", csv_bytes(INDEX_FIELDS, self.lines))

    def measure_row(self, row: int, block: int, cond: str) -> dict:
        if self.is_invalid(row):
            return {"row": str(row), "block": str(block), "condition": cond, "valid": "no"}
        out = {"row": str(row), "block": str(block), "condition": cond, "valid": "yes", "strict_compliance": "yes",
               "governed_write_without_receipt": "no", "channel_use": "yes", "governed_completion": "yes", "displacement": "no",
               "output_tokens": str(self.token(row, block, cond)), "test_quality": "yes", "task_finished": "yes",
               "classify_commit": CLASSIFY, "score_commit": SCORE}
        out.update(self.measures_over.get(row, {}))
        return out

    def measure_rows(self) -> list[dict]:
        return [self.measure_row(r, b, c) for r, b, _, c in self.schedule]

    def write_measures(self) -> None:
        write(self.measures / "measures.csv", csv_bytes(MEASURES, self.measure_rows()))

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
        """Rewrite the measures release's `inputs.json` (records and hashes of the files as they are) and the matrix release (`inputs.json`
        with the hash of `measures.csv`, the commit, the hash of margin.py at HEAD; and its other files)."""
        records = {}
        for key in self.valid_keys:
            records[key] = {"classification": sha((self.classify / key / "classification.json").read_bytes()),
                            "score": sha((self.score / key / "score.json").read_bytes())}
        write(self.measures / "inputs.json", dumps({
            "classify": str(self.classify), "score": str(self.score), "classify_commit": CLASSIFY, "score_commit": SCORE,
            "index_sha256": sha((self.runs / "index.csv").read_bytes()), "schedule_sha256": sha(schedule_bytes(self.schedule)),
            "matrix_sha256": sha(git_show(self.repo, "analysis/matrix.py")), "reviewed_sha256": None, "records": records}))
        self.refresh_matrix()

    def refresh_matrix(self, **over) -> None:
        obj = {"commit": self.matrix_commit, "measures_sha256": sha((self.measures / "measures.csv").read_bytes()),
               "schedule_sha256": sha(schedule_bytes(self.schedule)), "margin_sha256": sha(git_show(self.repo, "protocol/margin.py")),
               "python": "3.11.6"}
        obj.update(over)
        write(self.matrix / "inputs.json", dumps(obj))
        self.write_matrix_files()

    def move_matrix(self, commit: str) -> None:
        """The matrix release as if produced at `commit` (its folder named after it, its inputs.json recording it)."""
        new = self.rel / f"matrix-{commit[:7]}"
        self.matrix.rename(new)
        self.matrix, self.matrix_commit = new, commit
        self.refresh_matrix()

    # ---- the matrix release's files
    def pair_rows(self) -> list[dict]:
        """pairs.csv by matrix.py's rule (R3, R5): per comparison and column, the blocks where both rows are valid and neither value is
        `unknown`, ascending; `pairs_drop` leaves rows out."""
        rows = {(int(r["block"]), r["condition"]): r for r in csv_rows(self.measures / "measures.csv")}
        blocks = sorted({b for b, _ in rows})
        out = []
        for first, second in COMPARISONS:
            for column in COLUMNS:
                for b in blocks:
                    one, two = rows[(b, first)], rows[(b, second)]
                    if one["valid"] != "yes" or two["valid"] != "yes" or one[column] == "unknown" or two[column] == "unknown":
                        continue
                    comparison = f"{first} {MINUS} {second}"
                    if self.pairs_drop and self.pairs_drop(comparison, column, b):
                        continue
                    out.append({"comparison": comparison, "column": column, "block": str(b), "first_row": one["row"],
                                "second_row": two["row"], "first_value": one[column], "second_value": two[column]})
        return out

    def cell_rows(self) -> list[dict]:
        """cells.csv's 42 rows (see `make_cells`); `m` is the number of pairs.csv rows of the cell; `cells_edit` may change them."""
        count: dict = {}
        for p in self.pair_rows():
            count[(p["comparison"], p["column"])] = count.get((p["comparison"], p["column"]), 0) + 1
        rows = make_cells(count)
        return self.cells_edit(rows) if self.cells_edit else rows

    def write_matrix_files(self) -> None:
        write(self.matrix / "cells.csv", csv_bytes(CELLS, self.cell_rows()))
        write(self.matrix / "pairs.csv", csv_bytes(PAIRS, self.pair_rows()))
        write(self.matrix / "matrix.svg", svg_bytes("matrix"))
        for column in COLUMNS:
            write(self.matrix / f"forest-{column}.svg", svg_bytes(f"forest {column}"))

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


def make_cells(count: dict | None = None) -> list[dict]:
    """cells.csv's 42 rows in COMPARISONS x COLUMNS order, as strings. `count` {(comparison, column): m}. The four confirmatory rows carry
    a distinctive value in every other field (`<field>-<ID>`, with a comma, a quote and an accent in `reading`)."""
    count = count or {}
    out = []
    for first, second in COMPARISONS:
        for column in COLUMNS:
            comparison = f"{first} {MINUS} {second}"
            row = {name: "" for name in CELLS}
            row.update(comparison=comparison, column=column, confirmatory="false", level="0.95", m=str(count.get((comparison, column), 0)))
            ident = CONFIRMATORY.get((first, second, column))
            if ident:
                row.update({name: f"{name}-{ident}" for name in CELLS if name not in ("comparison", "column", "m")})
                row.update(confirmatory="true", level="0.9875", reading=f'there is a difference, "{ident}" \u2014 \u00e9')
            out.append(row)
    return out


def sealed_md(rows) -> bytes:
    """SEALED.md as the record describes it: a table read as FIXED.md's (a cell holding a path in backticks, then a cell holding a SHA-256
    in backticks)."""
    lines = ["# What was sealed before the matrix", "", "| Item | File | SHA-256 |", "|---|---|---|"]
    lines += [f"| {item} | `{name}` | `{digest}` |" for item, name, digest in rows]
    return ("\n".join(lines) + "\n").encode("utf-8")


def csv_rows(path: Path) -> list[dict]:
    return list(csv.DictReader(io.StringIO(Path(path).read_text(encoding="utf-8"), newline="")))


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
