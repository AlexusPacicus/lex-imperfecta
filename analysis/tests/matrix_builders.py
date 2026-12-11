"""Helpers for the tests of specs/analysis.md, section 9 (test_spec_matrix*.py): a Setup of the test's own (a temporary
git repository holding copies of analysis/matrix.py, protocol/margin.py and protocol/schedule.csv, committed), synthetic
measures.csv files built from per-block values, the parsers of the outputs, and the references the expected values come from
(R7 written here from the record's formula, R9's Walsh averages, R10's letter, the colour arithmetic of R16).

The module under test is imported from the temporary repository, so that its REPO is that repository; the command line runs
`python3 <temporary repository>/analysis/matrix.py`. The real repository is never an argument: its working tree holds
uncommitted files, which the script refuses by design (R2).
"""
from __future__ import annotations

import csv
import hashlib
import importlib.util
import itertools
import json
import os
import random
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from fractions import Fraction
from math import exp, log, sqrt
from pathlib import Path
from statistics import NormalDist

import pytest

import matrix_data as D

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
FIXTURES = HERE / "fixtures"
SVG = "{http://www.w3.org/2000/svg}"
LOG_DELTA_TOKENS = log(D.DELTA_TOKENS_RATIO)


# ------------------------------------------------------------------------------------------ the frozen margin code

def _load_frozen_margin():
    spec = importlib.util.spec_from_file_location("margin_frozen_for_tests", REPO / "protocol" / "margin.py")
    mod = importlib.util.module_from_spec(spec)
    before = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.dont_write_bytecode = before
    return mod


MARGIN = _load_frozen_margin()          # `wilson` and `newcombe`, which R7, R8 and R18 name


def schedule() -> list[dict]:
    with (REPO / "protocol" / "schedule.csv").open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


SCHEDULE = schedule()
ROW_OF = {(int(r["block"]), r["condition"]): int(r["row"]) for r in SCHEDULE}
BLOCKS = sorted({int(r["block"]) for r in SCHEDULE})
assert len(SCHEDULE) == 80 and len(BLOCKS) == 20


# ------------------------------------------------------------------------------------------ the temporary repository

def git(repo: Path, *args: str, check: bool = True) -> str:
    done = subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args],
                          capture_output=True, text=True, env={**os.environ, **D.GIT_ENV})
    if check and done.returncode:
        raise RuntimeError(f"git {args}: {done.stderr}")
    return done.stdout


def make_repo(root: Path, commit: bool = True) -> Path:
    """A study repository of the test's own: copies of analysis/matrix.py, protocol/margin.py and protocol/schedule.csv."""
    root = Path(root).resolve()
    (root / "analysis").mkdir(parents=True)
    (root / "protocol").mkdir()
    shutil.copy(REPO / "analysis" / "matrix.py", root / "analysis" / "matrix.py")
    shutil.copy(REPO / "protocol" / "margin.py", root / "protocol" / "margin.py")
    shutil.copy(REPO / "protocol" / "schedule.csv", root / "protocol" / "schedule.csv")
    git(root, "init", "-q")
    if commit:
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", "study")
    return root


def commit_all(repo: Path, message: str = "more") -> str:
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "--allow-empty", "-m", message)
    return head(repo)


def head(repo: Path) -> str:
    return git(repo, "rev-parse", "HEAD").strip()


def short(repo: Path) -> str:
    return git(repo, "rev-parse", "--short=7", "HEAD").strip()


def load_module(repo: Path, name: str | None = None):
    """analysis/matrix.py of `repo`, imported (no bytecode written into the repository)."""
    path = Path(repo) / "analysis" / "matrix.py"
    spec = importlib.util.spec_from_file_location(name or f"matrix_under_test_{abs(hash(str(repo)))}", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    before = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.dont_write_bytecode = before
    return mod


@pytest.fixture(scope="session")
def template_repo(tmp_path_factory) -> Path:
    """A clean, committed study repository, never modified: results go elsewhere."""
    return make_repo(tmp_path_factory.mktemp("matrix_study") / "repo")


@pytest.fixture(scope="session")
def M(template_repo):
    """The module under test, from the temporary repository."""
    return load_module(template_repo, "matrix_under_test")


@pytest.fixture
def repo(template_repo, tmp_path) -> Path:
    """A study repository of the test's own (a refusal test changes it)."""
    dst = tmp_path.resolve() / "study"
    shutil.copytree(template_repo, dst, symlinks=True)
    return dst


def tree_snapshot(root: Path, skip: tuple[str, ...] = (".git",)) -> dict:
    """Every file (its hash) and directory under root, as relative paths; {} when root does not exist."""
    root = Path(root)
    out: dict = {}
    if not root.exists():
        return out
    for dp, dns, fns in os.walk(root):
        dns[:] = sorted(d for d in dns if d not in skip)
        for d in dns:
            out[(Path(dp) / d).relative_to(root).as_posix() + "/"] = "dir"
        for f in sorted(fns):
            p = Path(dp) / f
            out[p.relative_to(root).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


# ------------------------------------------------------------------------------------------ the table of measures

def default_tokens(block: int, cond: str) -> int:
    """Distinct, deterministic, positive: no zero and no tie among the differences of any comparison (checked by a test)."""
    return random.Random(f"tokens-{block}-{cond}").randint(5000, 60000)


class Table:
    """The rows of one measures.csv: 80 rows of the schedule, valid, every measure `no`, tokens default_tokens. Before its
    lines are given, each valid row is given the values R1's needs imply (D.NEEDS: governed completion `yes` sets strict
    compliance and task finished to `yes`, strict compliance `yes` sets channel use to `yes` and a governed write without
    a receipt to `no`), in place, so that the expectations built from the rows afterwards see them. A test that wants a
    row against R1's needs edits the lines."""

    def __init__(self) -> None:
        self.rows: dict[tuple[int, str], dict] = {}
        for r in SCHEDULE:
            block, cond = int(r["block"]), r["condition"]
            row = {k: "no" for k in D.YES_NO_MEASURES}
            row.update(row=r["row"], block=r["block"], condition=cond, valid="yes",
                       output_tokens=str(default_tokens(block, cond)), classify_commit="1111111", score_commit="2222222")
            self.rows[(block, cond)] = {k: row[k] for k in D.MEASURES}

    # -- values
    def set(self, column: str, cond: str, values) -> "Table":
        """values: a list for blocks 1..len, or a dict block -> value; bools become yes/no."""
        items = values.items() if isinstance(values, dict) else enumerate(values, 1)
        for block, v in items:
            self.rows[(block, cond)][column] = yn(v) if isinstance(v, bool) else str(v)
        return self

    def invalid(self, cond: str, blocks) -> "Table":
        for b in blocks:
            row = self.rows[(b, cond)]
            for k in D.MEASURES:
                if k not in D.KEPT_WHEN_INVALID:
                    row[k] = ""
            row["valid"] = "no"
        return self

    def unknown(self, column: str, cond: str, blocks) -> "Table":
        for b in blocks:
            self.rows[(b, cond)][column] = "unknown"
        return self

    def commits(self, cond: str, classify=None, score=None) -> "Table":
        for col, vals in (("classify_commit", classify), ("score_commit", score)):
            if vals is not None:
                self.set(col, cond, vals)
        return self

    def outcome_pattern(self, column: str, first: str, second: str, a: int, b: int, c: int, d: int, start: int = 1) -> "Table":
        """Blocks start.. get the paired table (a, b, c, d) of `first` against `second`, in this order: a both, b first only,
        c second only, d neither."""
        block = start
        for n, (x, y) in ((a, (True, True)), (b, (True, False)), (c, (False, True)), (d, (False, False))):
            for _ in range(n):
                self.set(column, first, {block: x})
                self.set(column, second, {block: y})
                block += 1
        return self

    def tokens_pairs(self, first: str, second: str, pairs, others_unknown_after: bool = True) -> "Table":
        """The (first, second) output_tokens of blocks 1..len(pairs); in the remaining blocks `first`'s tokens are
        unknown, so that the cell of `first` against `second` has exactly len(pairs) blocks."""
        for i, (x, y) in enumerate(pairs, 1):
            self.set(D.TOKENS, first, {i: x})
            self.set(D.TOKENS, second, {i: y})
        if others_unknown_after:
            self.unknown(D.TOKENS, first, range(len(pairs) + 1, 21))
        return self

    def valid_blocks(self, cond: str) -> list[int]:
        return [b for b in BLOCKS if self.rows[(b, cond)]["valid"] == "yes"]

    def meet_needs(self) -> "Table":
        for row in self.rows.values():
            if row["valid"] != "yes":
                continue
            for measure in ("governed_completion", "strict_compliance"):        # in this order: the first implies the second
                if row[measure] == "yes":
                    for other, value in D.NEEDS[measure]:
                        row[other] = value
        return self

    def lines(self, order: list | None = None, header: list | None = None) -> list[list[str]]:
        self.meet_needs()
        keys = order or [(int(r["block"]), r["condition"]) for r in SCHEDULE]
        return [list(header or D.MEASURES)] + [[self.rows[k][c] for c in D.MEASURES] for k in keys]

    def write(self, path: Path, **kw) -> Path:
        write_csv(path, self.lines(**kw))
        return path

    def copy(self) -> "Table":
        t = Table.__new__(Table)
        t.rows = {k: dict(v) for k, v in self.rows.items()}
        return t


def yn(v: bool) -> str:
    return "yes" if v else "no"


def write_csv(path: Path, lines: list[list[str]]) -> Path:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with Path(path).open("w", encoding="utf-8", newline="") as f:
        csv.writer(f, lineterminator="\n").writerows(lines)
    return path


# ------------------------------------------------------------------------------------------ running it

def command_line(repo: Path, measures: Path, results: Path | None = None, env: dict | None = None,
                 extra_args: tuple = ()) -> subprocess.CompletedProcess:
    """python3 <repo>/analysis/matrix.py, in a process of its own: its REPO is `repo`."""
    args = [sys.executable, str(Path(repo) / "analysis" / "matrix.py"), str(measures), *extra_args]
    if results is not None:
        args += ["--results", str(results)]
    return subprocess.run(args, capture_output=True, text=True, cwd=str(repo),
                          env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1", **(env or {})})


class Out:
    """What a run wrote, read back."""

    def __init__(self, folder: Path) -> None:
        self.folder = Path(folder)
        assert self.folder.is_dir(), f"the output folder {self.folder} was not written"

    def path(self, name: str) -> Path:
        p = self.folder / name
        assert p.is_file(), f"{name} was not written in {self.folder}"
        return p

    def text(self, name: str) -> str:
        return self.path(name).read_text(encoding="utf-8")

    @property
    def cells(self) -> list[dict]:
        return read_csv(self.path("cells.csv"))

    def cell(self, comparison: tuple[str, str], column: str) -> dict:
        label = f"{comparison[0]} {D.MINUS} {comparison[1]}"
        found = [c for c in self.cells if c["comparison"] == label and c["column"] == column]
        assert len(found) == 1, f"{len(found)} lines for {label}, {column} in cells.csv"
        return found[0]

    @property
    def pairs(self) -> list[dict]:
        return read_csv(self.path("pairs.csv"))

    @property
    def inputs(self) -> dict:
        return json.loads(self.text("inputs.json"))

    def svg(self, name: str) -> ET.Element:
        return ET.fromstring(self.path(name).read_bytes())


def read_csv(path: Path) -> list[dict]:
    with Path(path).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def header_of(path: Path) -> list[str]:
    with Path(path).open(encoding="utf-8", newline="") as f:
        return next(csv.reader(f))


def produce(M, tmp_path: Path, table: Table, repo: Path | None = None, name: str = "measures.csv",
            results: Path | None = None) -> Out:
    """Write the table, run the module in this process, and read the folder it returns."""
    measures = table.write(Path(tmp_path).resolve() / name)
    results = results or Path(tmp_path).resolve() / "results"
    setup = M.Setup(repo=repo) if repo is not None else M.Setup()
    folder = M.matrix(measures, results, setup)
    return Out(folder)


def produce_cli(repo: Path, tmp_path: Path, table: Table, results: Path | None = None, env: dict | None = None,
                name: str = "measures.csv") -> tuple[Out, subprocess.CompletedProcess]:
    measures = table.write(Path(tmp_path).resolve() / name)
    results = results or Path(tmp_path).resolve() / "results"
    done = command_line(repo, measures, results, env=env)
    assert done.returncode == 0, f"exit {done.returncode}: {done.stderr}"
    folder = Path(done.stdout.strip().splitlines()[-1]) if done.stdout.strip() else Path("<nothing printed>")
    return Out(folder), done


# ------------------------------------------------------------------------------------------ the reference of R7 and R8

def z_ref(level: float) -> float:
    return NormalDist().inv_cdf(1 - (1 - level) / 2)


def ref_paired(a: int, b: int, c: int, d: int, level: float) -> tuple[str, float, float, float]:
    """(kind, θ, lower, upper) by R7 and R8, written from the record's formula with the frozen `wilson` and `newcombe`."""
    m = a + b + c + d
    n1, n2 = a + b, a + c
    theta = (b - c) / m
    if n1 in (0, m) or n2 in (0, m):
        lo, hi = MARGIN.newcombe(n1, n2, m, level)
        return "independent", theta, lo, hi
    z = z_ref(level)
    p1, p2 = n1 / m, n2 / m
    l1, u1 = MARGIN.wilson(n1, m, z)
    l2, u2 = MARGIN.wilson(n2, m, z)
    denominator = sqrt((a + b) * (c + d) * (a + c) * (b + d))
    numerator = a * d - b * c
    if a * d > b * c:
        numerator = max(a * d - b * c - m / 2, 0)
    phi = 0.0 if denominator == 0 else numerator / denominator
    lo = theta - sqrt((p1 - l1) ** 2 - 2 * phi * (p1 - l1) * (u2 - p2) + (u2 - p2) ** 2)
    hi = theta + sqrt((u1 - p1) ** 2 - 2 * phi * (u1 - p1) * (p2 - l2) + (p2 - l2) ** 2)
    return "paired", theta, lo, hi


def ref_letter(lower: float, upper: float, delta: float) -> str:
    """R10, from the record's words."""
    includes_zero = lower <= 0 <= upper
    inside = -delta < lower and upper < delta
    outside = upper < -delta or lower > delta
    if outside:
        return "A"
    if includes_zero:
        return "D" if inside else "E"
    return "C" if inside else "B"


def sign_of(x: float) -> str:
    return "+" if x > 0 else (D.MINUS if x < 0 else "")


# ------------------------------------------------------------------------------------------ the reference of R9

def ref_d(first: int, second: int) -> float:
    ratio = Fraction(first, second)
    return log(ratio.numerator) - log(ratio.denominator)


def ref_key(first: int, second: int) -> Fraction:
    ratio = Fraction(first, second)
    return max(ratio, 1 / ratio)


def ref_kind(pairs) -> str:
    """exact when no difference is 0 and no two |d| are equal, decided on the fractions."""
    keys = [ref_key(f, s) for f, s in pairs]
    if any(k == 1 for k in keys) or len(set(keys)) < len(keys):
        return "normal"
    return "exact"


def walsh(ds) -> list[float]:
    ds = list(ds)
    return sorted((ds[i] + ds[j]) / 2 for i in range(len(ds)) for j in range(i, len(ds)))


def median(sorted_values: list[float]) -> float:
    n = len(sorted_values)
    mid = n // 2
    return sorted_values[mid] if n % 2 else (sorted_values[mid - 1] + sorted_values[mid]) / 2


_WILCOX = json.loads((FIXTURES / "wilcox_r.json").read_text(encoding="utf-8"))
WILCOX_SETS = _WILCOX["sets"]
QSIGNRANK = {(q["m"], q["level"]): q["q"] for q in _WILCOX["qsignrank"]}


def k_ref(m: int, level: float) -> int:
    """R's qsignrank, from the fixture, with the floor of 1."""
    return max(QSIGNRANK[(m, level)], 1)


def ref_tokens_exact(pairs, level: float) -> dict:
    """The exact kind by R9, with k from R's qsignrank in the fixture; the pairs must have no zero and no tie."""
    assert ref_kind(pairs) == "exact"
    m = len(pairs)
    w = walsh(ref_d(f, s) for f, s in pairs)
    k = k_ref(m, level)
    big_m = len(w)
    return {"estimate": median(w), "lower": w[k - 1], "upper": w[big_m - k], "lower_rank": k, "upper_rank": big_m - k + 1}


def rank_consistency(pairs, lower: float, upper: float, lower_rank: int, upper_rank: int, tol: float = 1e-12) -> str:
    """'' when the limits are Walsh averages at their ranks, the lower limit's smallest rank and the upper's largest."""
    w = walsh(ref_d(f, s) for f, s in pairs)
    lo_idx = [i + 1 for i, v in enumerate(w) if abs(v - lower) <= tol]
    hi_idx = [i + 1 for i, v in enumerate(w) if abs(v - upper) <= tol]
    if not lo_idx or not hi_idx:
        return f"a limit is not a Walsh average: lower {lower!r}, upper {upper!r}"
    if lower_rank != min(lo_idx):
        return f"lower_rank {lower_rank}, the smallest rank of the lower limit is {min(lo_idx)}"
    if upper_rank != max(hi_idx):
        return f"upper_rank {upper_rank}, the largest rank of the upper limit is {max(hi_idx)}"
    return ""


# ------------------------------------------------------------------------------------------ the expected cells

def is_confirmatory(first: str, second: str, column: str) -> bool:
    return (first, second, column) in D.CONFIRMATORY


def label(first: str, second: str) -> str:
    return f"{first} {D.MINUS} {second}"


def cell_blocks(tab: Table, first: str, second: str, column: str) -> list[int]:
    out = []
    for b in BLOCKS:
        r1, r2 = tab.rows[(b, first)], tab.rows[(b, second)]
        if r1["valid"] == "yes" and r2["valid"] == "yes" and r1[column] != "unknown" and r2[column] != "unknown":
            out.append(b)
    return out


def commits_text(tab: Table, cond: str, blocks, column: str) -> str:
    return " ".join(sorted({tab.rows[(b, cond)][column] for b in blocks}))


def expected_cell(tab: Table, first: str, second: str, column: str) -> dict:
    """Every field of cells.csv for this cell, as strings; floats as floats under their names. Built from the table by
    hand: the blocks, the counts, R7/R8 (or R9's exact kind), R10, R11, R12."""
    blocks = cell_blocks(tab, first, second, column)
    m = len(blocks)
    conf = is_confirmatory(first, second, column)
    level = D.LEVEL_CONFIRMATORY if conf else D.LEVEL_EXPLORATORY
    e = {k: "" for k in D.CELLS}
    e.update(comparison=label(first, second), column=column, confirmatory="true" if conf else "false",
             level=str(level), m=str(m))
    for which, cond in (("first", first), ("second", second)):
        e[f"{which}_classify_commits"] = commits_text(tab, cond, blocks, "classify_commit")
        e[f"{which}_score_commits"] = commits_text(tab, cond, blocks, "score_commit")
    tokens = column == D.TOKENS
    if not tokens:
        a = b = c = d = 0
        for blk in blocks:
            o1 = tab.rows[(blk, first)][column] == "yes"
            o2 = tab.rows[(blk, second)][column] == "yes"
            a += o1 and o2
            b += o1 and not o2
            c += o2 and not o1
            d += not o1 and not o2
        e.update(a=str(a), b=str(b), c=str(c), d=str(d), first_count=str(a + b), second_count=str(a + c))
        if column == "strict_compliance":
            for which, cond in (("first", first), ("second", second)):
                e[f"{which}_without_receipt"] = str(sum(tab.rows[(blk, cond)]["governed_write_without_receipt"] == "yes"
                                                        for blk in blocks))
    if m < D.MIN_BLOCKS:
        few = any(len(tab.valid_blocks(cond)) < D.MIN_VALID_RUNS for cond in (first, second))
        e.update(n_cause=D.FEWER_VALID if few else D.FEWER_BLOCKS, letter="N", sign="", text="N" if conf else "n",
                 reading=D.READINGS["N"] if few else D.N_FEWER_BLOCKS)
        return e
    if tokens:
        pairs = [(int(tab.rows[(blk, first)][column]), int(tab.rows[(blk, second)][column])) for blk in blocks]
        r = ref_tokens_exact(pairs, level)
        est, lo, hi = r["estimate"], r["lower"], r["upper"]
        delta = LOG_DELTA_TOKENS
        e.update(kind="exact", lower_rank=str(r["lower_rank"]), upper_rank=str(r["upper_rank"]),
                 estimate_ratio=exp(est), lower_ratio=exp(lo), upper_ratio=exp(hi))
        e["_pairs"] = pairs
    else:
        kind, est, lo, hi = ref_paired(a, b, c, d, level)
        delta = D.DELTA_PROPORTION
        e["kind"] = kind
    letter = ref_letter(lo, hi, delta)
    sign = sign_of(est)
    e.update(estimate=est, lower=lo, upper=hi, letter=letter, sign=sign,
             text=(letter if conf else letter.lower()) + sign, reading=D.READINGS[letter])
    return e


def expected_cells(tab: Table) -> list[dict]:
    return [expected_cell(tab, f, s, col) for f, s in D.COMPARISONS for col in D.COLUMNS]


FLOAT_FIELDS = ("estimate", "lower", "upper")
RATIO_FIELDS = ("estimate_ratio", "lower_ratio", "upper_ratio")


def cell_differences(got: dict, exp: dict, tol: float = 1e-12) -> list[str]:
    """The fields of one cells.csv line that differ from the expected ones."""
    bad = []
    for k in D.CELLS:
        g, x = got.get(k), exp[k]
        if k in FLOAT_FIELDS and x != "":
            if g in (None, ""):
                bad.append(f"{k}: empty, expected {x!r}")
            else:
                try:
                    if abs(float(g) - x) > tol:
                        bad.append(f"{k}: {g}, expected {x!r}")
                except ValueError:
                    bad.append(f"{k}: {g!r} is not a number")
        elif k in RATIO_FIELDS and x != "":
            if g in (None, ""):
                bad.append(f"{k}: empty, expected {x!r}")
            else:
                try:
                    if abs(float(g) - x) > tol * max(1.0, x):
                        bad.append(f"{k}: {g}, expected {x!r}")
                except ValueError:
                    bad.append(f"{k}: {g!r} is not a number")
        elif g != x:
            bad.append(f"{k}: {g!r}, expected {x!r}")
    return bad


def assert_cells_equal(got: list[dict], tab: Table, tol: float = 1e-12) -> None:
    exp = expected_cells(tab)
    assert len(got) == len(exp), f"{len(got)} lines in cells.csv, expected {len(exp)}"
    problems = []
    for g, x in zip(got, exp):
        bad = cell_differences(g, x, tol)
        if bad:
            problems.append(f"{x['comparison']} / {x['column']}: " + "; ".join(bad))
    assert not problems, "\n".join(problems[:12])


def expected_pairs(tab: Table) -> list[dict]:
    out = []
    for first, second in D.COMPARISONS:
        for col in D.COLUMNS:
            for blk in cell_blocks(tab, first, second, col):
                out.append({"comparison": label(first, second), "column": col, "block": str(blk),
                            "first_row": str(ROW_OF[(blk, first)]), "second_row": str(ROW_OF[(blk, second)]),
                            "first_value": tab.rows[(blk, first)][col], "second_value": tab.rows[(blk, second)][col]})
    return out


# ------------------------------------------------------------------------------------------ the SVGs

def classes(el: ET.Element) -> list[str]:
    return el.get("class", "").split()


def descendants(el: ET.Element, tag: str, cls: str | None = None) -> list[ET.Element]:
    return [e for e in el.iter(SVG + tag) if cls is None or cls in classes(e)]


def text_of(el: ET.Element) -> str:
    return "".join(el.itertext())


def cell_groups(root: ET.Element) -> list[ET.Element]:
    return descendants(root, "g", "cell")


# ---- colour (R16): sRGB decoded to linear, the Machado matrices, CIE 1976 L*a*b* under D65

_MACHADO = json.loads((FIXTURES / "machado2009.json").read_text(encoding="utf-8"))
_WHITE = (0.95047, 1.0, 1.08883)
_RGB_TO_XYZ = ((0.4124564, 0.3575761, 0.1804375), (0.2126729, 0.7151522, 0.0721750), (0.0193339, 0.1191920, 0.9503041))


def rgb_of(hex_colour: str) -> tuple[int, int, int]:
    h = hex_colour.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def linear(v: int) -> float:
    c = v / 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def lab_of_linear(rgb: tuple[float, float, float]) -> tuple[float, float, float]:
    xyz = [sum(m * c for m, c in zip(row, rgb)) for row in _RGB_TO_XYZ]

    def f(t: float) -> float:
        return t ** (1 / 3) if t > (6 / 29) ** 3 else t / (3 * (6 / 29) ** 2) + 4 / 29
    fx, fy, fz = (f(v / w) for v, w in zip(xyz, _WHITE))
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def lab(hex_colour: str, cvd: str | None = None) -> tuple[float, float, float]:
    lin = [linear(v) for v in rgb_of(hex_colour)]
    if cvd:
        mat = _MACHADO[cvd]
        lin = [min(1.0, max(0.0, sum(m * c for m, c in zip(row, lin)))) for row in mat]
    return lab_of_linear(tuple(lin))


def lstar(hex_colour: str) -> float:
    return lab(hex_colour)[0]


def delta_e(c1: str, c2: str, cvd: str | None = None) -> float:
    l1, l2 = lab(c1, cvd), lab(c2, cvd)
    return sqrt(sum((x - y) ** 2 for x, y in zip(l1, l2)))


def expected_text_colour(fill: str) -> str:
    return D.TEXT_WHITE if lstar(fill) < D.LSTAR_WHITE_BELOW else D.TEXT_BLACK


def expected_fill(letter: str, sign: str) -> str:
    if letter == "N":
        return D.N_FILL
    return D.GREYS[letter] if sign == "" else D.FILLS[sign][letter]


# ------------------------------------------------------------------------------------------ one cell at a time

def single_cell_table(first: str, second: str, column: str, a: int, b: int, c: int, d: int) -> Table:
    """A table where the (first, second) cell of `column` has the paired table (a, b, c, d) over blocks 1..m and
    `first`'s measure is unknown in the remaining blocks."""
    t = Table()
    t.outcome_pattern(column, first, second, a, b, c, d)
    m = a + b + c + d
    t.unknown(column, first, range(m + 1, 21))
    return t


# ------------------------------------------------------------------------------------------ the gallery: a whole matrix

COMMITS_CLASSIFY = ("ccccccc", "a1b2c3d", "0123456789abcdef0123456789abcdef01234567")
COMMITS_SCORE = ("f00dfee", "beef123", "9999999999")


def gallery(seed: int = 20261211) -> Table:
    """A table whose 42 cells are all different kinds of cell: proportions of every rate, tokens with a shift per
    condition, governed writes without a receipt, three commits per condition in no order, and B-md's governed completion
    unknown in 6 blocks (its three cells N, `fewer blocks`)."""
    rng = random.Random(seed)
    t = Table()
    rates = {"A": 0.10, "B-hook": 0.70, "B-md": 0.45, "C": 0.92}
    for col in D.PROPORTION_COLUMNS:
        shuffled = list(rates.values())
        rng.shuffle(shuffled)
        latent = {b: rng.random() for b in BLOCKS}
        for cond, rate in zip(D.CONDITIONS, shuffled):
            for b in BLOCKS:
                noise = rng.random()
                t.rows[(b, cond)][col] = yn(0.6 * latent[b] + 0.4 * noise < rate)
    for cond in D.CONDITIONS:
        for b in BLOCKS:
            row = t.rows[(b, cond)]
            if row["strict_compliance"] == "no" and rng.random() < 0.5:
                row["governed_write_without_receipt"] = "yes"
            row["classify_commit"] = COMMITS_CLASSIFY[rng.randrange(3)]
            row["score_commit"] = COMMITS_SCORE[rng.randrange(3)]
    shift = {"A": 0.0, "B-hook": 0.12, "B-md": 0.05, "C": 0.45}
    for b in BLOCKS:
        base = rng.uniform(8000, 30000)
        for cond in D.CONDITIONS:
            t.rows[(b, cond)][D.TOKENS] = str(max(1, round(base * exp(shift[cond] + rng.gauss(0, 0.22)))))
    t.unknown("governed_completion", "B-md", range(1, 7))
    t.set("task_finished", "B-md", {b: t.rows[(b, "B-hook")]["task_finished"] for b in BLOCKS})     # θ = 0: a grey cell
    return t


# ------------------------------------------------------------------------------------------ designed cells

def drawn_pairs(mu: float, sigma: float, seed: int, m: int = 16) -> list[tuple[int, int]]:
    """m pairs of output tokens whose log ratios are drawn around mu with spread sigma, from a seeded generator."""
    rng = random.Random(seed)
    pairs = []
    for _ in range(m):
        second = rng.randint(4000, 40000)
        pairs.append((max(1, round(second * exp(rng.gauss(mu, sigma)))), second))
    return pairs


# tokens that give C (an interval that excludes 0 and lies inside the band), by sign; proportions never give C at 16-20 blocks
TOKENS_C = {"+": drawn_pairs(0.03, 0.02, 1), "−": drawn_pairs(-0.03, 0.02, 1)}
# an estimate of +0.0008 on the log scale: it prints as ×1.00 and keeps its sign
TOKENS_TINY = [(100000 + 1000 * i + 10 * (i + 1), 100000 + 1000 * i) for i in range(16)]
FILLER_PAIRS = [(5000 + 101 * i, 4000 + 37 * i) for i in range(14)]       # 14 distinct ratios, none 6/5, none a zero

# Tokens on the edge (R10, R11), found by a seeded search, m = 16, exact kind, 95% (k = 30). The tests check what they claim.
# The lower limit is the Walsh average of 12000/10000 with itself, product exactly 36/25, whose double ln 6 − ln 5 lies above
# ln 1.2 in floating point; the upper limit lies beyond the band: the letter is B (touching +Δ), the doubles would give A.
TOKENS_LOWER_ON_EDGE = [
    (12000, 10000), (24401, 24577), (23681, 20844), (9874, 10407), (13206, 13947), (27684, 28416), (27223, 27046),
    (41285, 23532), (36300, 23969), (22425, 11433), (52938, 26938), (46096, 22171), (47128, 27077), (20360, 10426),
    (28670, 14399), (52422, 24198)]
# The upper limit is the Walsh average of 11346/9307 and 55842/47275, product exactly 36/25, whose double lies below ln 1.2;
# the lower limit is above 0: the letter is B (touching +Δ), the doubles would give C.
TOKENS_UPPER_ON_EDGE = [
    (11346, 9307), (55842, 47275), (36775, 29224), (24977, 17483), (17363, 12863), (15729, 13594), (25835, 24666),
    (31637, 29865), (25186, 22698), (25674, 24660), (10124, 9707), (21597, 20328), (21952, 19679), (10557, 9446),
    (11278, 10895), (13913, 13047)]
# M = 136 is even; the two middle Walsh averages have the products 685/693 and 693/685, so the estimate is exactly 0, yet their
# doubles add up to 2.2e-16: the cell has no sign (an interval holding 0 and beyond the band, e), the doubles would give +.
TOKENS_ZERO_ESTIMATE = [
    (1644, 1701), (2310, 3000), (5400, 4110), (13500, 13200), (21011, 9991), (4286, 8310), (45956, 28425), (5440, 9246),
    (15375, 10375), (7718, 10832), (33429, 15692), (12969, 28680), (42836, 19603), (7223, 14902), (20665, 12370),
    (5923, 10436)]


def inverted(pairs):
    """The same blocks with the two runs swapped: every dᵢ changes sign exactly, every product is inverted."""
    return [(second, first) for first, second in pairs]


def mirrored(table: tuple[int, int, int, int], sign: str) -> tuple[int, int, int, int]:
    """The paired table with its first condition's lead in b for '+' and in c for '−' (tables here are written for '+')."""
    a, b, c, d = table
    return (a, b, c, d) if sign == "+" else (a, c, b, d)


# (a, b, c, d) over 20 blocks for the cell of `level`, by letter, written for the sign '+'; the letters are checked by
# ref_letter in the tests that use them. No table of 16-20 blocks gives C.
PROPORTION_LETTERS = {
    0.95: {"A": (0, 12, 0, 8), "B": (0, 6, 0, 14), "D": (0, 1, 0, 19), "E": (0, 3, 0, 17)},
    0.9875: {"A": (0, 14, 0, 6), "B": (0, 8, 0, 12), "D": (0, 1, 0, 19), "E": (0, 2, 0, 18)},
}
# θ = 0: grey cells
PROPORTION_GREYS = {0.95: {"D": (0, 0, 0, 20), "E": (0, 6, 6, 8)}, 0.9875: {"D": (0, 0, 0, 20), "E": (0, 3, 3, 14)}}
