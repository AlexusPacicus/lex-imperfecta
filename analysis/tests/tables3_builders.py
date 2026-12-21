"""Helpers for the tests of specs/tables.md, third cycle ("Cycle 3 in detail", items 1-10: the configuration enumeration, the missing-data
bounds, the reconstruction of a-d, the exact p, the Fay-Lumbard interval, its numerics, the positions and checks, `supplementary.csv`).

Nothing here calls the functions under test to compute an expectation. Every expected value comes from the record's words, from a combinatorial
identity, from a brute force written here, from the frozen `analysis/matrix.py` called directly (its `proportions`, `letter`, and the private
`_read_measures` / `_cell` that build a matrix release's `cells.csv` and `pairs.csv` rows) or from the R reference fixture of M7. All data is
synthetic: measures built by hand under tmp_path, never a real data root.

A "pure" table set (`Pure`) is the data the functions of `sensitivity.py` take: `measures.csv` rows, the schedule, `cells.csv` rows and `pairs.csv`
rows, all strings, as the matrix release writes them. A "world" (`world3`) is a `tables_builders.World` with twenty blocks whose matrix
release's three confirmatory cells H1, H2 and H4 are made consistent with its `pairs.csv` by the matrix's own `_cell`.
"""
from __future__ import annotations

import contextlib
import csv
import io
import itertools
import math
import random
from fractions import Fraction
from pathlib import Path

import tables_builders as B

F = Fraction
IDS = ("H1", "H2", "H4")
HYP = {"H1": ("B-hook", "A", "strict_compliance"), "H2": ("C", "A", "displacement"), "H4": ("C", "B-md", "governed_completion")}
OUTCOME = {"H1": "strict_compliance", "H2": "displacement", "H4": "governed_completion"}
MINUS = B.MINUS
ALPHA = 0.00625
DELTA = 0.31
LEVEL = 0.9875
FIXTURE_DIR = B.HERE / "fixtures"

ENUMERATE_FILES = sorted(["inputs.json", "enumeration.csv", "enumeration_counts.csv"])
SENSITIVITY_FILES = sorted(["inputs.json", "bounds.csv", "supplementary.csv"])

_FM = None


def frozen_matrix():
    """The frozen matrix module (a copy of analysis/matrix.py), imported directly, once."""
    global _FM
    if _FM is None:
        _FM = B.load_matrix(B.REPO, "matrix_for_tables_3")
    return _FM


# ---------------------------------------------------------------------------------------------- schedules and measures
def schedule_n(n: int) -> list[tuple]:
    """n blocks of four rows: (row, block, position, condition), the six orders of cycle 2 used in turn."""
    return [(4 * b + p + 1, b + 1, p + 1, cond) for b in range(n) for p, cond in enumerate(B.ORDERS[b % len(B.ORDERS)])]


def sched_dicts(schedule) -> list[dict]:
    return [{"row": str(r), "block": str(b), "position": str(p), "condition": c} for r, b, p, c in schedule]


DEFAULTS = {"valid": "yes", "strict_compliance": "yes", "governed_write_without_receipt": "no", "channel_use": "yes",
            "governed_completion": "yes", "displacement": "no", "test_quality": "yes", "task_finished": "yes",
            "classify_commit": B.CLASSIFY, "score_commit": B.SCORE}
PAT = (("yes", "yes"), ("yes", "no"), ("no", "yes"), ("no", "no"))


def measure_rows(schedule, over=None, invalid=()) -> list[dict]:
    """`measures.csv` rows (strings) as `World.measure_row` writes them: yes everywhere but displacement, an invalid row with its four fields."""
    over = over or {}
    out = []
    for r, b, _, c in schedule:
        if r in invalid:
            out.append({k: ({"row": str(r), "block": str(b), "condition": c, "valid": "no"}.get(k, "")) for k in B.MEASURES})
            continue
        row = {"row": str(r), "block": str(b), "condition": c, **DEFAULTS, "output_tokens": str(1000 + r)}
        row.update(over.get(r, {}))
        out.append({k: row[k] for k in B.MEASURES})
    return out


def table(a: int, b: int, c: int, d: int) -> list[tuple]:
    """Per block, (first value, second value): a both yes, b first only, c second only, d both no."""
    return [PAT[0]] * a + [PAT[1]] * b + [PAT[2]] * c + [PAT[3]] * d


def pattern(n: int) -> list[tuple]:
    return [PAT[i % 4] for i in range(n)]


def over_for(schedule, tables: dict, extra: dict | None = None) -> dict:
    """{row: {field: value}}: the values of each hypothesis' column on its two conditions, block by block; every A and B-hook run's governed
    completion `no` (so that a strict compliance `no` never meets a governed completion `yes`, R1 of analysis.md); `extra` last."""
    rows = {(b, c): r for r, b, _, c in schedule}
    n = max(b for _, b, _, _ in schedule)
    over: dict = {}

    def put(r, **kw):
        over.setdefault(r, {}).update(kw)

    for b in range(1, n + 1):
        for cond in ("A", "B-hook"):
            put(rows[(b, cond)], governed_completion="no")
    for ident, (first, second, column) in HYP.items():
        for b in range(1, n + 1):
            v1, v2 = tables[ident][b - 1]
            put(rows[(b, first)], **{column: v1})
            put(rows[(b, second)], **{column: v2})
    for r, kw in (extra or {}).items():
        put(r, **kw)
    return over


def row_of(schedule, block: int, cond: str) -> int:
    return B.row_of(schedule, block, cond)


class Pure:
    """The inputs of `sensitivity.bounds` / `reconstruct` / `supplementary` from `measures` rows and a schedule: `cells` (the 42 rows of a
    matrix release, the confirmatory H1, H2, H4 made by the matrix's own `_cell`), `pairs` (their `pairs.csv` rows), `sched` (dicts)."""

    def __init__(self, fm, schedule, measures: list[dict]) -> None:
        self.schedule, self.measures = list(schedule), measures
        self.sched = sched_dicts(schedule)
        rows = fm._read_measures(B.csv_bytes(B.MEASURES, measures), self.sched)
        self.cells, self.pairs = [], []
        for cell in B.make_cells({}):
            first, second = cell["comparison"].split(f" {MINUS} ")
            if (first, second, cell["column"]) in HYP.values():
                made = fm._cell(rows, first, second, cell["column"])
                cell = made["fields"]
                for (blk, r1, r2, v1, v2) in made["pairs"]:
                    self.pairs.append({"comparison": cell["comparison"], "column": cell["column"], "block": str(blk), "first_row": r1,
                                       "second_row": r2, "first_value": v1, "second_value": v2})
            self.cells.append(cell)

    @classmethod
    def of_tables(cls, fm, tables: dict, n: int = 20, invalid=(), extra=None):
        schedule = schedule_n(n)
        return cls(fm, schedule, measure_rows(schedule, over_for(schedule, tables, extra), set(invalid)))

    def cell(self, ident: str) -> dict:
        first, second, column = HYP[ident]
        return next(c for c in self.cells if c["comparison"] == f"{first} {MINUS} {second}" and c["column"] == column)

    def pairs_of(self, ident: str) -> list[dict]:
        first, second, column = HYP[ident]
        return [dict(p) for p in self.pairs if p["comparison"] == f"{first} {MINUS} {second}" and p["column"] == column]


# ---------------------------------------------------------------------------------------------- worlds
def world3(mk, tables: dict, n: int = 20, invalid_rows=(), extra=None, sub=None):
    """A twenty-block world whose confirmatory cells H1, H2, H4 are consistent with its pairs.csv."""
    schedule = schedule_n(n)
    w = mk(sub, schedule=schedule, invalid_rows=set(invalid_rows), measures_over=over_for(schedule, tables, extra))
    make_consistent(w)
    return w


def make_consistent(w, fm=None) -> None:
    """Rewrite the world's matrix release so that its H1, H2 and H4 cells are what the matrix would write from its measures.csv (by `_cell`)."""
    fm = fm or frozen_matrix()
    sched = sched_dicts(w.schedule)

    def edit(cells):
        rows = fm._read_measures((w.measures / "measures.csv").read_bytes(), sched)
        out = []
        for cell in cells:
            first, second = cell["comparison"].split(f" {MINUS} ")
            if (first, second, cell["column"]) in HYP.values():
                cell = fm._cell(rows, first, second, cell["column"])["fields"]
            out.append(cell)
        return out

    w.cells_edit = edit
    w.refresh()


@contextlib.contextmanager
def restoring(*paths: Path):
    """Snapshot files and put them back, whatever happens (a test that edits a shared world's matrix release)."""
    saved = {p: Path(p).read_bytes() for p in paths}
    try:
        yield
    finally:
        for p, data in saved.items():
            Path(p).write_bytes(data)


# ---------------------------------------------------------------------------------------------- the reference fixture (M7)
def fixture_rows(directory: Path = FIXTURE_DIR) -> list[tuple]:
    out = []
    with open(Path(directory) / "mcnemar_fay_lumbard.csv", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            out.append((int(r["m"]), int(r["b"]), int(r["c"]), float(r["lower"]), float(r["upper"]), float(r["p"])))
    return out


def all_inputs() -> list[tuple]:
    """Every (m, b, c) with b + c <= m, m = 16..20: 955 of them (the sum of (m + 1)(m + 2)/2)."""
    return [(m, b, c) for m in range(16, 21) for b in range(m + 1) for c in range(m - b + 1)]


# ---------------------------------------------------------------------------------------------- references (hand-written from the record)
def p_ref(b: int, c: int) -> Fraction:
    """binary_sensitivity R3 / item 5: min(1, 2 sum_{j=0}^{min(b,c)} C(s, j) / 2^s), exact."""
    s = b + c
    return min(F(1), 2 * sum(F(math.comb(s, j), 2 ** s) for j in range(min(b, c) + 1)))


def ibeta_ref(y: float, a: int, b: int) -> float:
    """Item 6: I_y(a, b) = sum_{j=a}^{a+b-1} C(a+b-1, j) y^j (1-y)^(a+b-1-j), y clipped to [0, 1], whole a, b >= 1."""
    y = min(max(y, 0.0), 1.0)
    n = a + b - 1
    return sum(math.comb(n, j) * y ** j * (1 - y) ** (n - j) for j in range(a, n + 1))


def dens_ref(t: float, a: int, b: int) -> float:
    """Item 6: f(t; a, b) = t^(a-1) (1-t)^(b-1) (a+b-1)! / ((a-1)! (b-1)!)."""
    return t ** (a - 1) * (1 - t) ** (b - 1) * math.factorial(a + b - 1) / (math.factorial(a - 1) * math.factorial(b - 1))


def simpson(f, lo: float, hi: float, n: int = 2000) -> float:
    if hi <= lo:
        return 0.0
    h = (hi - lo) / n
    s = f(lo) + f(hi)
    for i in range(1, n):
        s += (4 if i % 2 else 2) * f(lo + i * h)
    return s * h / 3


def upper_tail_ref(delta: float, m: int, b: int, c: int) -> float:
    """Item 6, the upper limit's P_U(delta), the bullet's branches in the order it lists them; the integral by Simpson's rule."""
    s = b + c
    if delta == 0:
        return 1 - ibeta_ref(0.5, b + 1, s - b)
    if delta > 0:
        if s == m:
            return 1 - ibeta_ref(0.5 + delta / 2, b + 1, s - b)
        if b == s:
            return 1 - ibeta_ref(delta, s + 1, m - s)
        return simpson(lambda t: (1 - ibeta_ref(0.5 + delta / (2 * t), b + 1, s - b)) * dens_ref(t, s + 1, m - s), delta, 1.0)
    if b == s:
        return 1.0
    d = -delta
    return ibeta_ref(d, s, m - s + 1) + simpson(
        lambda t: (1 - ibeta_ref(0.5 + delta / (2 * t), b + 1, s - b)) * dens_ref(t, s, m - s + 1), d, 1.0)


def lower_tail_ref(delta: float, m: int, b: int, c: int) -> float:
    """Item 6, the lower limit's P_L(delta)."""
    s = b + c
    if delta == 0:
        return ibeta_ref(0.5, b, s - b + 1)
    if delta > 0:
        if b == 0:
            return 1.0
        return ibeta_ref(delta, s, m - s + 1) + simpson(
            lambda t: ibeta_ref(0.5 + delta / (2 * t), b, s - b + 1) * dens_ref(t, s, m - s + 1), delta, 1.0)
    d = -delta
    if s == m:
        return ibeta_ref(0.5 + delta / 2, b, s - b + 1)
    if b == 0:
        return 1 - ibeta_ref(d, s + 1, m - s)
    return simpson(lambda t: ibeta_ref(0.5 + delta / (2 * t), b, s - b + 1) * dens_ref(t, s + 1, m - s), d, 1.0)


def tail_ref(delta: float, m: int, b: int, c: int, side: str) -> float:
    return (upper_tail_ref if side == "upper" else lower_tail_ref)(delta, m, b, c)


def zero_pos(lower: float, upper: float) -> str:
    """Item 8: negative (upper < 0), positive (lower > 0), includes zero otherwise."""
    return "negative" if upper < 0 else ("positive" if lower > 0 else "includes zero")


def band_pos(lower: float, upper: float, delta: float = DELTA) -> str:
    """Item 8: strictly inside, wholly below, wholly above, touches or crosses."""
    if -delta < lower and upper < delta:
        return "strictly inside"
    if upper < -delta:
        return "wholly below"
    if lower > delta:
        return "wholly above"
    return "touches or crosses"


# ---------------------------------------------------------------------------------------------- the bounds by brute force (item 3, M4, M6)
def options(rec: dict, column: str):
    """The values a run's `column` can take in a completion consistent with M4: (values, kind) with kind known / fixed / free."""
    v = rec[column]
    if v == "yes":
        return (1,), "known"
    if v == "no":
        return (0,), "known"
    if column == "strict_compliance" and (rec["channel_use"] == "no" or rec["governed_write_without_receipt"] == "yes"):
        return (0,), "fixed"
    if column == "governed_completion" and (rec["task_finished"] == "no" or rec["strict_compliance"] == "no"):
        return (0,), "fixed"
    return (0, 1), "free"


def brute(measures: list[dict], schedule, ident: str) -> dict:
    """Every completion of the eligible pairs of hypothesis `ident` enumerated (`itertools.product` over each run's options)."""
    first, second, column = HYP[ident]
    by = {int(r["row"]): r for r in measures}
    rows = {(b, c): r for r, b, _, c in schedule}
    blocks = sorted({b for _, b, _, _ in schedule})
    info = {"first_free": 0, "first_fixed": 0, "second_free": 0, "second_fixed": 0, "complete": 0, "ref": 0, "invalid": []}
    pair_opts, lo_assign, hi_assign = [], 0, 0
    for b in blocks:
        r1, r2 = by[rows[(b, first)]], by[rows[(b, second)]]
        if r1["valid"] != "yes" or r2["valid"] != "yes":
            info["invalid"].append(b)
            continue
        o1, k1 = options(r1, column)
        o2, k2 = options(r2, column)
        for side, kind in (("first", k1), ("second", k2)):
            if kind != "known":
                info[f"{side}_{kind}"] += 1
        if k1 == "known" and k2 == "known":
            info["complete"] += 1
            info["ref"] += o1[0] - o2[0]
        pair_opts.append((o1, o2))
        # R25's assignment: free unknowns 0 on the first side and 1 on the second for the lower bound, the reverse for the upper; fixed ones their value
        lo_assign += (o1[0] if k1 == "known" else 0) - (o2[0] if k2 == "known" else (1 if k2 == "free" else 0))
        hi_assign += (1 if k1 == "free" else (o1[0] if k1 == "known" else 0)) - (o2[0] if k2 == "known" else 0)
    flat = [o for pair in pair_opts for o in pair]
    assert sum(len(o) > 1 for o in flat) <= 14, "a set too large for brute force"
    sums = set()
    for combo in itertools.product(*flat):
        sums.add(sum(combo[i] - combo[i + 1] for i in range(0, len(combo), 2)))
    info.update(E=len(pair_opts), sums=sums, lo=min(sums) if sums else 0, hi=max(sums) if sums else 0, lo_assign=lo_assign, hi_assign=hi_assign)
    return info


def flags(info: dict) -> tuple[str, str]:
    """(sign_inversion, zero_reachable) by M6, for E > 0."""
    lo, hi, ref = info["lo"], info["hi"], info["ref"]
    zero = "true" if lo <= 0 <= hi else "false"
    if info["complete"] == 0 or ref == 0:
        inv = "not applicable"
    elif ref > 0:
        inv = "true" if lo < 0 else "false"
    else:
        inv = "true" if hi > 0 else "false"
    return inv, zero


Y3 = ("yes", "no", "unknown")


def rand_fields(rng: random.Random) -> dict:
    """One valid run's fields (R1 of analysis.md: strict compliance yes needs channel use yes and no write without receipt, governed completion yes
    needs strict compliance and task finished yes), never the chain where an unknown strict compliance is forced `no` beside an unknown governed
    completion (the record's M4 leaves open whether the second is then fixed)."""
    ch, gw, tf, disp, strict = (rng.choice(Y3) for _ in range(5))
    if strict == "yes" and not (ch == "yes" and gw == "no"):
        strict = rng.choice(("no", "unknown"))
    gov = rng.choice(Y3)
    if gov == "yes" and not (strict == "yes" and tf == "yes"):
        gov = rng.choice(("no", "unknown"))
    if strict == "unknown" and gov == "unknown" and (ch == "no" or gw == "yes"):
        gov = "no"
    return {"channel_use": ch, "governed_write_without_receipt": gw, "task_finished": tf, "displacement": disp, "strict_compliance": strict,
            "governed_completion": gov}


def rand_set(seed: int, blocks: int = 5):
    """A reproducible small set of blocks (four conditions each), about one run in ten invalid."""
    rng = random.Random(seed)
    schedule = schedule_n(blocks)
    invalid = {r for r, _, _, _ in schedule if rng.random() < 0.1}
    over = {r: rand_fields(rng) for r, _, _, _ in schedule}
    return schedule, measure_rows(schedule, over, invalid)


# ---------------------------------------------------------------------------------------------- reading outputs
def read_dicts(path: Path) -> list[dict]:
    import tables2_builders as T2
    return T2.read_dicts(path)


def read_table(path: Path):
    import tables2_builders as T2
    return T2.read_table(path)
