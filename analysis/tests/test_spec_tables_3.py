"""Tests of specs/tables.md, third cycle: "Cycle 3 in detail" items 1-10 (the outputs of `enumerate` and `sensitivity`, the configuration
enumeration, the missing-data bounds, the reconstruction of a-d, the exact p, the Fay-Lumbard interval and its numerics, the positions and
checks, `supplementary.csv`, the reference), with R24-R26, M2-M8, I1-I4, section 9 items 6, 7, 8, 10 and specs/binary_sensitivity.md R1-R9.
Test first, blind, written from the record and the skeleton (`dea398f`/`0f693cc`: `mcnemar`, `sensitivity`, every function returning an empty
value), cycles 1 and 2's green code (`6d400f9`) and R's reference fixture (`bafd0e5`). Item 12 of section 9 (the comparison with earlier
diagnostic counts) is not a test, and no count from any earlier computation is written here.

Synthetic inputs only, built under tmp_path (tables_builders.py, tables3_builders.py). Expected values come from the record's words, from a
combinatorial identity, from a brute force written in the test, from the frozen `analysis/matrix.py` called directly, or from the fixture, never
from the functions under test.

Where the record is open the tests read it as the docstring of the test says (and as the writer's report lists)."""
from __future__ import annotations

import contextlib
import hashlib
import json
import math
import os
import re
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path

import pytest

import tables
from tables import Refused, describe, entry, levels, mcnemar, sensitivity

import tables3_builders as T
import tables_builders as B
from tables_builders import World, norm, sha

F = Fraction
REPO = B.REPO
SPEC = Path(os.environ.get("LEX_SPEC", REPO / "specs" / "tables.md"))
BINARY = Path(os.environ.get("LEX_BINARY", REPO / "specs" / "binary_sensitivity.md"))
FIXTURE_DIR = Path(os.environ.get("LEX_FIXTURE_DIR", T.FIXTURE_DIR))
MINUS = B.MINUS
POST = B.POST
RANGE = range(16, 21)
INPUTS955 = T.all_inputs()


@pytest.fixture(autouse=True)
def _home(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))


@pytest.fixture(scope="session")
def template(tmp_path_factory) -> Path:
    return B.make_template(tmp_path_factory.mktemp("tables3_template") / "repo")


@pytest.fixture
def mk(tmp_path, template):
    def make(sub=None, **kw) -> World:
        base = tmp_path / sub if sub else tmp_path
        base.mkdir(exist_ok=True)
        return World(base, template, **kw)
    return make


@pytest.fixture(scope="session")
def fm():
    return T.frozen_matrix()


@contextlib.contextmanager
def session_home(tmp: Path):
    old = os.environ.get("HOME")
    (tmp / "home").mkdir(exist_ok=True)
    os.environ["HOME"] = str(tmp / "home")
    try:
        yield
    finally:
        if old is None:
            os.environ.pop("HOME", None)
        else:
            os.environ["HOME"] = old


def run(w: World, stage: str = "sensitivity", **over) -> B.Out:
    return w.run(entry.main, stage, **over)


def accepted(w: World, out: B.Out, results: Path | None = None) -> Path:
    assert out.code == 0, out
    folder = w.folder(results)
    assert out.out == f"{folder}\n", out
    assert folder.is_dir(), out
    return folder


def refused(w: World, out: B.Out, before: dict, *words: str) -> None:
    assert out.code == 2, out
    assert out.err.startswith("tables: refused:"), out
    for word in words:
        assert word in out.err, (word, out.err)
    assert out.out == "", out
    assert B.tree_state(w.tmp) == before


def inputs_of(folder: Path) -> dict:
    return json.loads((folder / "inputs.json").read_text(encoding="utf-8"))


def txt(row: dict) -> dict:
    """A row of a module function with every value as a CSV field (`describe.text`)."""
    return {k: describe.text(v) for k, v in row.items()}


def exact(v) -> Fraction:
    assert isinstance(v, (Fraction, int)) and not isinstance(v, bool), f"{v!r} is not an exact Fraction (item 3)"
    return F(v)


def num(v) -> float:
    return float(v)


# ====================================================================================================== the worlds (session scope)
MAIN_TABLES = {"H1": T.table(12, 7, 0, 1), "H2": T.table(10, 0, 0, 10), "H4": T.table(4, 2, 7, 7)}      # (a, b, c, d) of each, m = 20


def bounds_world_args():
    """Twenty blocks with every kind of unknown and invalid row. H1 (B-hook, A strict compliance): 16 complete pairs (7 both yes, 3 first only,
    2 second only, 4 both no), block 17 first unknown and free, 18 second unknown and fixed (channel use no), 19 first unknown and fixed
    (channel use no), 20 both unknown and free. H2 (C, A displacement): block 3's C run invalid, the others known. H4 (C, B-md governed
    completion): block 3's C and block 5's B-md invalid, block 8 first unknown and fixed (task finished no), 9 second unknown and free, 10 second
    unknown and fixed (strict compliance no)."""
    schedule = T.schedule_n(20)
    h1 = T.table(7, 3, 2, 4) + [("unknown", "yes"), ("yes", "unknown"), ("unknown", "no"), ("unknown", "unknown")]
    h2 = T.table(5, 4, 3, 8)
    h4 = T.table(3, 5, 4, 8)
    h4[7], h4[8], h4[9] = ("unknown", "no"), ("yes", "unknown"), ("no", "unknown")
    extra = {T.row_of(schedule, 18, "A"): {"channel_use": "no"}, T.row_of(schedule, 19, "B-hook"): {"channel_use": "no"},
             T.row_of(schedule, 8, "C"): {"task_finished": "no"}, T.row_of(schedule, 10, "B-md"): {"strict_compliance": "no"}}
    invalid = {T.row_of(schedule, 3, "C"), T.row_of(schedule, 5, "B-md")}
    return {"H1": h1, "H2": h2, "H4": h4}, invalid, extra


def n_world_args():
    """Every cell is N: A invalid in blocks 1-5 (H1: m = 15, A has 15 valid runs: `fewer valid runs`; H2: with C invalid in 8-10, m = 12, the same
    cause), B-md invalid in 6-7 and C in 8-10 (H4: m = 15, both have 17 or more valid runs: `fewer blocks`)."""
    schedule = T.schedule_n(20)
    invalid = {T.row_of(schedule, b, "A") for b in range(1, 6)} | {T.row_of(schedule, b, "B-md") for b in (6, 7)} \
        | {T.row_of(schedule, b, "C") for b in (8, 9, 10)}
    return {i: T.pattern(20) for i in T.IDS}, invalid


@pytest.fixture(scope="session")
def enum_run(template, tmp_path_factory):
    """`enumerate` run twice into two roots on a world: (world, folder a, folder b)."""
    tmp = tmp_path_factory.mktemp("tables3_enum")
    with session_home(tmp):
        w = World(tmp / "w", template)
        a, b = tmp / "res-a", tmp / "res-b"
        a.mkdir()
        b.mkdir()
        outs = [run(w, "enumerate", results=r) for r in (a, b)]
    for out, r in zip(outs, (a, b)):
        assert out.code == 0 and out.out == f"{w.folder(r)}\n", out
    return w, w.folder(a), w.folder(b)


@pytest.fixture(scope="session")
def main_run(template, tmp_path_factory):
    """The main world (H1 (12, 7, 0, 1), H2 (10, 0, 0, 10), H4 (4, 2, 7, 7), twenty blocks) run twice by `sensitivity`: (world, folder a, folder b)."""
    tmp = tmp_path_factory.mktemp("tables3_main")
    with session_home(tmp):
        (tmp / "w").mkdir()
        w = T.world3(lambda sub, **kw: World(tmp / "w", template, **kw), MAIN_TABLES)
        a, b = tmp / "res-a", tmp / "res-b"
        a.mkdir()
        b.mkdir()
        outs = [run(w, results=r) for r in (a, b)]
    for out, r in zip(outs, (a, b)):
        assert out.code == 0 and out.out == f"{w.folder(r)}\n", out
    return w, w.folder(a), w.folder(b)


@pytest.fixture(scope="session")
def bounds_run(template, tmp_path_factory):
    tmp = tmp_path_factory.mktemp("tables3_bounds")
    with session_home(tmp):
        (tmp / "w").mkdir()
        tables_, invalid, extra = bounds_world_args()
        w = T.world3(lambda sub, **kw: World(tmp / "w", template, **kw), tables_, invalid_rows=invalid, extra=extra)
        r = tmp / "res"
        r.mkdir()
        out = run(w, results=r)
    assert out.code == 0 and out.out == f"{w.folder(r)}\n", out
    return w, w.folder(r)


@pytest.fixture(scope="session")
def n_run(template, tmp_path_factory):
    tmp = tmp_path_factory.mktemp("tables3_n")
    with session_home(tmp):
        (tmp / "w").mkdir()
        tables_, invalid = n_world_args()
        w = T.world3(lambda sub, **kw: World(tmp / "w", template, **kw), tables_, invalid_rows=invalid)
        r = tmp / "res"
        r.mkdir()
        out = run(w, results=r)
    assert out.code == 0 and out.out == f"{w.folder(r)}\n", out
    return w, w.folder(r)


@pytest.fixture(scope="session")
def pure_main(fm):
    return T.Pure.of_tables(fm, MAIN_TABLES)


@pytest.fixture(scope="session")
def fl():
    """`mcnemar.fay_lumbard(m, b, c)`, memoised: the 955 inputs are computed once."""
    cache = {}

    def get(m, b, c):
        if (m, b, c) not in cache:
            cache[(m, b, c)] = mcnemar.fay_lumbard(m, b, c)
        return cache[(m, b, c)]
    return get


@pytest.fixture(scope="session")
def fixture955():
    return {(m, b, c): (lo, up, p) for m, b, c, lo, up, p in T.fixture_rows(FIXTURE_DIR)}


@pytest.fixture(scope="session")
def enum_expected(fm):
    """{(m, a, b, c): expected row} by brute force over every table, the frozen matrix called directly (item 2), in the order of the item."""
    out = {}
    for m in RANGE:
        for a in range(m + 1):
            for b in range(m - a + 1):
                for c in range(m - a - b + 1):
                    d = m - a - b - c
                    iv = fm.proportions(a, b, c, d, fm.CONFIRMATORY_LEVEL)
                    out[(m, a, b, c)] = {"m": m, "a": a, "b": b, "c": c, "d": d, "kind": iv.kind, "estimate": iv.estimate, "lower": iv.lower,
                                         "upper": iv.upper, "letter": fm.letter(iv.lower, iv.upper, fm.DELTA_PROPORTION),
                                         "sign": "+" if b > c else (MINUS if b < c else "")}
    return out


def label_of(m: int) -> tuple[str, str]:
    return (POST, "2026-12-14") if m in (16, 18, 20) else (POST, "2026-12-20")


def expected_counts(enum_expected) -> list[tuple]:
    cnt = Counter((v["m"], v["letter"], v["sign"]) for v in enum_expected.values())
    return [(m, letter, sign, cnt.get((m, letter, sign), 0)) for m in RANGE for letter in "ABCDE" for sign in ("+", MINUS, "")]


# ====================================================================================================== guards (pass at the skeleton)
SENTENCES = [
    "`enumerate` writes, beside `inputs.json`, `enumeration.csv` and `enumeration_counts.csv`; `sensitivity` writes `bounds.csv` and "
    "`supplementary.csv`. CSV as cycle 2's item 3, every field through `describe.text`, first columns `level` and `decision_date`",
    "For m = 16…20 and every a, b, c ≥ 0 with a + b + c ≤ m, d = m − a − b − c, in order of m, a, b, c ascending",
    "the sign `+` when b > c, `−` (U+2212) when b < c, empty when equal",
    "`enumeration.csv`: `label` (`enumeration_16_18_20` for m = 16, 18, 20, `enumeration_17_19` for 17, 19), `applies_to` (`H1 H2 H4`), `m`, `a`, "
    "`b`, `c`, `d`, `kind`, `estimate`, `lower`, `upper`, `letter`, `sign`",
    "`enumeration_counts.csv`: per m, letter A–E and sign `+`, `−`, empty in that order, the number of tables (0 written as 0): `label`, "
    "`applies_to`, `m`, `letter`, `sign`, `count`. No other number",
    "the lower bound is Σ(first − second)/E with free values 0 on the first side and 1 on the second, the upper bound the reverse (exact `Fraction`s)",
    "The reference is b − c over the complete pairs (both values known, none fixed); `sign_inversion` and `zero_reachable` as M6, with zero "
    "eligible pairs both bounds `undefined` (cause `no eligible pairs`) and both flags `not applicable`",
    "A side's value is its known `yes` (1) or `no` (0); an `unknown` is fixed `no` when its run's known fields force it (M4: `strict_compliance` "
    "when `channel_use` is `no` or `governed_write_without_receipt` is `yes`; `governed_completion` when `task_finished` or `strict_compliance` "
    "is `no`; `displacement` never), and free otherwise",
    "`bounds.csv`, one row per ID in the order H1, H2, H4: `label(\"missing_data_bounds\")`, `id`, `comparison`, `column`, `eligible_pairs`, "
    "`complete_pairs`, `official_m`, `official_letter` (the cell's), `first_free`, `first_fixed`, `second_free`, `second_fixed`, `lower_bound`, "
    "`upper_bound`, `cause`, `sign_inversion`, `zero_reachable` (`true`, `false`, `not applicable`), `invalid_blocks` (space-joined), `invalid_count`",
    "refused (\"binary_sensitivity R2\") when a block repeats, when a `first_row` is not a row of the first condition or a `second_row` not one of "
    "the second (the schedule's), when a value is not `yes` or `no`, or when m, a–d, `first_count`, `second_count` or the estimate "
    "(`format((b − c)/m, \".17g\")`) differ from the cell's. With m < 16 the row keeps the cell's N, m and `n_cause`, its inferential fields empty",
    "s = b + c; p = min(1, 2·Σ_{j=0}^{min(b,c)} C(s, j)/2^s) as an exact `Fraction` (s = 0 gives 1); `rejects` `yes` when p ≤ 1/80, else `no`",
    "Closed forms: s = 0 gives ∓(1 − α^(1/m)); s = m and b = 0 gives the lower limit −1; s = m and b = s the upper limit 1",
    "The upper limit is the Δ in [−1, 1] where P_U(Δ) = α: P_U(0) = 1 − I_{1/2}(b + 1, s − b); for Δ > 0, s = m: 1 − I_{1/2+Δ/2}(b + 1, s − b); "
    "b = s: 1 − I_Δ(s + 1, m − s); otherwise ∫_Δ^1 [1 − I_{1/2+Δ/(2t)}(b + 1, s − b)] f(t; s + 1, m − s) dt; for Δ < 0, b = s: 1; otherwise "
    "I_{−Δ}(s, m − s + 1) + ∫_{−Δ}^1 [1 − I_{1/2+Δ/(2t)}(b + 1, s − b)] f(t; s, m − s + 1) dt",
    "The lower limit is the Δ where P_L(Δ) = α: P_L(0) = I_{1/2}(b, s − b + 1); for Δ > 0, b = 0: 1; otherwise I_Δ(s, m − s + 1) + "
    "∫_Δ^1 I_{1/2+Δ/(2t)}(b, s − b + 1) f(t; s, m − s + 1) dt; for Δ < 0, s = m: I_{1/2+Δ/2}(b, s − b + 1); b = 0: 1 − I_{−Δ}(s + 1, m − s); "
    "otherwise ∫_{−Δ}^1 I_{1/2+Δ/(2t)}(b, s − b + 1) f(t; s + 1, m − s) dt",
    "I_y(a, b) = Σ_{j=a}^{a+b−1} C(a+b−1, j) y^j (1 − y)^{a+b−1−j} and f(t; a, b) = t^{a−1}(1 − t)^{b−1}(a + b − 1)!/((a − 1)!(b − 1)!)",
    "At level k = 0…6 the integral over [|Δ|, 1] is composite Gauss–Legendre of 16 points on 8·2^k equal panels (128 nodes at k = 0; nodes and "
    "weights from Newton's method on P₁₆ to 1e−15, fixed at import); the root is Brent's method (Brent 1973, as R's `uniroot`) on [−1, 1], "
    "absolute tolerance max(1e−10·10^(−k), 4·2^(−52))",
    "Endpoint positions are its side (`below`, `at`, `above`) of −0.31, 0 and 0.31. Convergence is accredited at k ≥ 1 when the endpoint moved by at "
    "most 1e−10 from k − 1 and its positions are the same; if it then lies within 1e−9 of an edge, at k + 2 instead, its positions unchanged at "
    "k + 1 and k + 2. A closed form needs no ladder",
    "Each endpoint records `levels` (the last k computed), `last_change` and `status` (`converged`, `not converged`, `at an edge` when within 1e−12 "
    "of one, or `closed form`)",
    "Zero axis: `negative` (upper < 0), `positive` (lower > 0), `includes zero` otherwise. Band, δ = 0.31: `strictly inside` (−δ < lower and "
    "upper < δ), `wholly below` (upper < −δ), `wholly above` (lower > δ), `touches or crosses` otherwise",
    "The primary positions use the cell's `lower` and `upper` as floats. A supplementary axis is `unresolved` when an endpoint is `not converged`, "
    "or `at an edge` of that axis (0 for the zero axis, ±0.31 for the band)",
    "R4's checks: both limits finite, lower ≤ upper, both in [−1, 1], the estimate between them, and zero excluded exactly when `rejects` is `yes`; "
    "each failure is named in `checks`",
    "`zero_disagreement` and `band_disagreement`: `yes` or `no` when the primary's and the supplementary's positions differ or not; `suspended` "
    "when that supplementary axis is `unresolved`; `withheld` when a check failed",
    "one row per ID in the order H1, H2, H4: `label(\"mcnemar_fay_lumbard\")`, `id`, `first`, `second`, `outcome`, `m`, "
    "`n_cause`, `a`, `b`, `c`, `d`, `estimate`, `primary_lower`, `primary_upper`, `primary_letter`, `supplementary_lower`, "
    "`supplementary_upper`, `p`, `rejects`, `primary_zero`, `primary_band`, `supplementary_zero`, `supplementary_band`, `zero_disagreement`, "
    "`band_disagreement`, `checks`, `lower_status`, `upper_status`",
    "`inputs.json` of `sensitivity` adds `\"integration\"`: `{\"rule\": \"Gauss-Legendre 16, composite\", \"panels_k0\": 8, \"levels\": \"0-6\", "
    "\"root\": \"Brent\", \"tolerances\": {…}, \"endpoints\": {ID: {\"lower\": {\"levels\", \"last_change\", \"status\"}, \"upper\": {…}}}}`",
    "`analysis/tests/fixtures/mcnemar_fay_lumbard.csv` (`bafd0e5`) holds R's limits and p for the 955 (m, b, c), with the call, R's version and "
    "the source's SHA-256 in the `.json` beside it",
    "R's `integrate` and `uniroot` run at their default tolerances (about 1.2e−4), which acceptance item 8's 1e−4 allows for",
    "every (m, b, c) with b + c ≤ m for m = 16…20 (955, an identity: the sum of (m + 1)(m + 2)/2); p against the binomial sum within 1e−12; limits "
    "within 1e−4 of the R reference fixture **[M7]**, with no boundary decision changed",
    "(12, 7, 0, 1) gives p = 0.015625, primary excludes zero, supplementary includes it; (10, 0, 0, 10) gives p = 1 and a nonzero width",
    "The bounds need not contain the complete-pair estimate, and no test asks them to.",
]

BINARY_SENTENCES = [
    "Set s = b+c. Under equal marginal probabilities and independent, exchangeable discordance signs under the null, condition on s.",
    "p = min(1, 2 × sum[choose(s,j), j = 0,…,min(b,c)] / 2^s).",
    "For s = 0 set p = 1. Use the unadjusted p against 0.0125, with rejection at p ≤ 0.0125.",
    "For s = 0 the limits are ±(1−0.00625^(1/m)).",
    "Check finite ordered limits in [−1,1], inclusion of the estimate and agreement between exclusion of zero and the exact test.",
    "Position relative to zero: negative, includes zero, positive.",
    "An endpoint equal to zero includes zero. Touching a band edge precludes a strict claim on that edge.",
    "Require 6,750 tables and 955 distinct (m,b,c) inputs.",
    "With m below 16, retain N, m and the original cause. Leave the inferential fields empty.",
    "For (a,b,c,d) = (12,7,0,1), require p = 0.015625, primary exclusion of zero and supplementary inclusion. For (10,0,0,10), require p = 1 and a "
    "nonzero interval width.",
]


@pytest.mark.parametrize("sentence", SENTENCES, ids=[f"s{i:02d}" for i in range(len(SENTENCES))])
def test_td_guard_the_record_holds_the_sentence_the_tests_rely_on(sentence):
    """Guard: the record (LEX_SPEC when set) holds the sentences the cycle 3 tests are built on (whitespace normalised, case kept)."""
    assert sentence in norm(SPEC.read_text(encoding="utf-8")), sentence


@pytest.mark.parametrize("sentence", BINARY_SENTENCES, ids=[f"b{i:02d}" for i in range(len(BINARY_SENTENCES))])
def test_td_guard_binary_sensitivity_holds_the_sentence_the_tests_rely_on(sentence):
    """Guard: specs/binary_sensitivity.md (LEX_BINARY when set) holds the sentences of R2-R5, R8, R9 the tests rely on."""
    assert sentence in norm(BINARY.read_text(encoding="utf-8")), sentence


def test_td_guard_the_skeletons_constants_are_the_records_words():
    """Guard: the column lists and constants of the skeleton modules are the record's lists (items 1-3, 5-9), and the record gives them."""
    text = norm(SPEC.read_text(encoding="utf-8"))
    assert sensitivity.ENUMERATION_COLUMNS == ("level", "decision_date", "applies_to", "m", "a", "b", "c", "d", "kind", "estimate", "lower", "upper",
                                               "letter", "sign")
    assert sensitivity.COUNT_COLUMNS == ("level", "decision_date", "applies_to", "m", "letter", "sign", "count")
    assert sensitivity.BOUNDS_COLUMNS == ("level", "decision_date", "id", "comparison", "column", "eligible_pairs", "complete_pairs", "official_m",
                                          "official_letter", "first_free", "first_fixed", "second_free", "second_fixed", "lower_bound",
                                          "upper_bound", "cause", "sign_inversion", "zero_reachable", "invalid_blocks", "invalid_count")
    assert sensitivity.SUPPLEMENTARY_COLUMNS == (
        "level", "decision_date", "id", "first", "second", "outcome", "m", "n_cause", "a", "b", "c", "d", "estimate", "primary_lower",
        "primary_upper", "primary_letter", "supplementary_lower", "supplementary_upper", "p", "rejects", "primary_zero", "primary_band",
        "supplementary_zero", "supplementary_band", "zero_disagreement", "band_disagreement", "checks", "lower_status", "upper_status")
    assert sensitivity.IDS == ("H1", "H2", "H4")
    assert mcnemar.ALPHA == 0.00625 and mcnemar.EDGES == (-0.31, 0.0, 0.31) and list(mcnemar.LEVELS) == list(range(7)) and mcnemar.PANELS_K0 == 8
    assert mcnemar.STATUSES == ("converged", "not converged", "at an edge", "closed form")
    assert "`status` (`converged`, `not converged`, `at an edge` when within 1e−12 of one, or `closed form`)" in text
    assert "6,750 in all" in text and "`enumeration_16_18_20`" in text and "`enumeration_17_19`" in text


def test_td_guard_the_fixture_is_the_one_the_record_describes():
    """Guard: the three fixture files (LEX_FIXTURE_DIR when set): the csv's SHA-256 is the `.json`'s `output_sha256`, the source's SHA-256 and the
    call are the record's (M7, item 10), the csv has 955 rows whose (m, b, c) are exactly those of the enumeration, and the `.R` names the call."""
    meta = json.loads((FIXTURE_DIR / "mcnemar_fay_lumbard.json").read_text(encoding="utf-8"))
    data = (FIXTURE_DIR / "mcnemar_fay_lumbard.csv").read_bytes()
    assert hashlib.sha256(data).hexdigest() == meta["output_sha256"]
    assert meta["source_sha256"] == "5d930f108d3f8b77ab754ef91eb182d3859bab6701235595922a0d28ca46840f"
    assert meta["rows"] == 955 and meta["r_version"].startswith("R version 4.6.2")
    assert "mcnemarExactDP" in meta["call"] and "conf.level = 0.9875" in meta["call"]
    rows = T.fixture_rows(FIXTURE_DIR)
    assert len(rows) == 955 == sum((m + 1) * (m + 2) // 2 for m in RANGE)
    assert sorted((m, b, c) for m, b, c, *_ in rows) == sorted(INPUTS955)
    assert "mcnemarExactDP" in (FIXTURE_DIR / "mcnemar_fay_lumbard.R").read_text(encoding="utf-8")


def test_td_guard_the_builders_confirmatory_cells_are_the_matrixs_own():
    """Guard: the hand-written ID/comparison/column table of the builders is the frozen `CONFIRMATORY`'s (H1, H2, H4) and `_cell`, `_read_measures`
    exist with the signatures the builders call."""
    mod = T.frozen_matrix()
    assert {v: k for k, v in mod.CONFIRMATORY.items() if v != "H3"} == {k: v for k, v in T.HYP.items()}
    assert mod.CONFIRMATORY_LEVEL == T.LEVEL and mod.DELTA_PROPORTION == T.DELTA and mod.MINUS == MINUS and mod.MIN_BLOCKS == 16
    assert mod.NEEDS["strict_compliance"] == (("channel_use", "yes"), ("governed_write_without_receipt", "no"))
    assert mod.NEEDS["governed_completion"] == (("strict_compliance", "yes"), ("task_finished", "yes"))
    assert callable(mod._cell) and callable(mod._read_measures)


# ====================================================================================================== items 1-2: the enumeration
def test_td_enumerate_writes_exactly_the_enumeration_files(enum_run):
    """Item 1: `enumerate` writes `enumeration.csv` and `enumeration_counts.csv` beside `inputs.json` and nothing else; both canonical CSVs
    (UTF-8, LF, `csv.writer`), their first columns `level` and `decision_date`, headers the items' lists."""
    _, a, _ = enum_run
    assert sorted(p.name for p in a.iterdir()) == T.ENUMERATE_FILES
    header, rows = T.read_table(a / "enumeration.csv")
    assert header == list(sensitivity.ENUMERATION_COLUMNS) and len(rows) == 6750
    header, rows = T.read_table(a / "enumeration_counts.csv")
    assert header == list(sensitivity.COUNT_COLUMNS) and len(rows) == 75


def test_td_the_enumeration_has_each_table_once_in_order_with_c_m_plus_3_choose_3_per_m(fm, enum_expected):
    """Item 2, acceptance 6: every nonnegative (a, b, c, d) summing to m for m = 16…20, in order of m, a, b, c ascending, d = m − a − b − c: C(m + 3, 3)
    tables per m (969, 1,140, 1,330, 1,540, 1,771), 6,750 in all, each exactly once."""
    rows = sensitivity.enumeration(fm, levels.label)
    assert len(rows) == 6750
    keys = [(int(r["m"]), int(r["a"]), int(r["b"]), int(r["c"])) for r in rows]
    assert keys == list(enum_expected)
    assert len(set(keys)) == 6750
    assert all(int(r["d"]) == m - a - b - c for r, (m, a, b, c) in zip(rows, keys))
    per_m = Counter(k[0] for k in keys)
    assert [per_m[m] for m in RANGE] == [969, 1140, 1330, 1540, 1771] == [math.comb(m + 3, 3) for m in RANGE]


def chosen(m: int) -> list[tuple]:
    return [(m, 0, 0, 0), (0, 0, 0, m), (0, m, 0, 0), (0, 0, m, 0), (m - 2, 1, 1, 0), (3, 4, 5, m - 12), (m // 2, 0, 0, m - m // 2),
            (1, m - 3, 1, 1), (2, 2, 2, m - 6), (0, 1, m - 1, 0), (5, 6, 0, m - 11), (0, 0, 7, m - 7)]


@pytest.mark.parametrize("m", RANGE)
def test_td_hand_chosen_tables_have_the_matrixs_kind_limits_and_letter(fm, m):
    """Item 2, acceptance 6: on hand-chosen tables of each m (a constant margin, all concordant, all discordant, one-sided, balanced) `kind`,
    `estimate`, `lower`, `upper` and `letter` equal `matrix.proportions` at 0.9875 and `matrix.letter` against 0.31 called directly; the label
    and `applies_to`; the sign `+`, `−` (U+2212) or empty."""
    rows = sensitivity.enumeration(fm, levels.label)
    assert len(rows) == 6750
    by = {(int(r["m"]), int(r["a"]), int(r["b"]), int(r["c"]), int(r["d"])): r for r in rows}
    for a, b, c, d in chosen(m):
        assert a + b + c + d == m
        iv = fm.proportions(a, b, c, d, 0.9875)
        r = by[(m, a, b, c, d)]
        t = txt(r)
        assert t["kind"] == iv.kind
        assert (num(r["estimate"]), num(r["lower"]), num(r["upper"])) == (iv.estimate, iv.lower, iv.upper), (a, b, c, d)
        assert t["letter"] == fm.letter(iv.lower, iv.upper, 0.31), (a, b, c, d)
        assert t["sign"] == ("+" if b > c else (MINUS if b < c else "")), (a, b, c, d)
        assert (t["level"], t["decision_date"]) == label_of(m)
        assert t["applies_to"] == "H1 H2 H4"


def test_td_enumeration_csv_holds_every_table_with_the_matrixs_values(enum_run, enum_expected):
    """Items 1-2: `enumeration.csv` has, in order, the 6,750 tables with m, a-d, `kind`, limits, letter and sign of the frozen matrix, `applies_to` `H1
    H2 H4`, the level `post-registration exploratory` with the date 2026-12-14 for m = 16, 18, 20 (`enumeration_16_18_20`) and 2026-12-20 for 17, 19
    (`enumeration_17_19`)."""
    _, a, _ = enum_run
    rows = T.read_dicts(a / "enumeration.csv")
    assert len(rows) == 6750
    for r, e in zip(rows, enum_expected.values()):
        assert (r["m"], r["a"], r["b"], r["c"], r["d"]) == tuple(str(e[k]) for k in "mabcd")
        assert (r["kind"], r["letter"], r["sign"]) == (e["kind"], e["letter"], e["sign"])
        assert (float(r["estimate"]), float(r["lower"]), float(r["upper"])) == (e["estimate"], e["lower"], e["upper"])
        assert (r["level"], r["decision_date"], r["applies_to"]) == (*label_of(e["m"]), "H1 H2 H4")


def test_td_swapping_b_and_c_negates_and_reverses_the_limits(fm):
    """Item 2, acceptance 6: for every table, the table with b and c swapped has lower = −upper and upper = −lower within 1e−12 (and the opposite
    estimate)."""
    rows = sensitivity.enumeration(fm, levels.label)
    assert len(rows) == 6750
    by = {(int(r["m"]), int(r["a"]), int(r["b"]), int(r["c"])): r for r in rows}
    for (m, a, b, c), r in by.items():
        s = by[(m, a, c, b)]
        assert abs(num(s["lower"]) + num(r["upper"])) <= 1e-12 and abs(num(s["upper"]) + num(r["lower"])) <= 1e-12, (m, a, b, c)
        assert abs(num(s["estimate"]) + num(r["estimate"])) <= 1e-12


def hand_rows(enum_expected) -> list[dict]:
    """enumeration.csv's rows as the record writes them, built from the brute force (typed values), for the counts' unit test."""
    return [{"level": label_of(e["m"])[0], "decision_date": label_of(e["m"])[1], "applies_to": "H1 H2 H4", **e} for e in enum_expected.values()]


def test_td_counts_by_letter_and_sign_sum_to_each_ms_tables_with_zeros_written(enum_expected):
    """Item 2: `enumeration_counts(rows, label)`: per m, letter A–E and sign `+`, `−`, empty in that order (75 rows), `count` the number of the
    m's tables with that letter and sign, 0 written as 0; they sum to C(m + 3, 3) per m and 6,750 in all; level and date by m; `applies_to` `H1 H2 H4`."""
    got = sensitivity.enumeration_counts(hand_rows(enum_expected), levels.label)
    assert len(got) == 75
    want = expected_counts(enum_expected)
    t = [txt(r) for r in got]
    assert [(r["m"], r["letter"], r["sign"], r["count"]) for r in t] == [(str(m), le, s, str(n)) for m, le, s, n in want]
    assert all((r["level"], r["decision_date"], r["applies_to"]) == (*label_of(int(r["m"])), "H1 H2 H4") for r in t)
    for m in RANGE:
        assert sum(int(r["count"]) for r in t if r["m"] == str(m)) == math.comb(m + 3, 3)
    assert sum(int(r["count"]) for r in t) == 6750
    assert any(r["count"] == "0" for r in t)


def test_td_enumeration_counts_csv_matches_the_brute_force(enum_run, enum_expected):
    """Items 1-2: `enumeration_counts.csv` has the 75 rows of the brute force, zero counts written, the label by m."""
    _, a, _ = enum_run
    rows = T.read_dicts(a / "enumeration_counts.csv")
    assert len(rows) == 75
    assert [(r["m"], r["letter"], r["sign"], r["count"]) for r in rows] == [(str(m), le, s, str(n)) for m, le, s, n in expected_counts(enum_expected)]
    assert all((r["level"], r["decision_date"], r["applies_to"]) == (*label_of(int(r["m"])), "H1 H2 H4") for r in rows)
    assert sum(int(r["count"]) for r in rows) == 6750


def test_td_the_levels_of_the_enumeration_by_m(enum_run):
    """Item 2, M14: m = 16, 18, 20 are `enumeration_16_18_20` (2026-12-14), m = 17, 19 `enumeration_17_19` (2026-12-20), both post-registration
    exploratory, in both files."""
    _, a, _ = enum_run
    for name in ("enumeration.csv", "enumeration_counts.csv"):
        rows = T.read_dicts(a / name)
        assert rows
        seen = {(r["m"], r["level"], r["decision_date"]) for r in rows}
        assert seen == {(str(m), *label_of(m)) for m in RANGE}, name


def test_td_i1_i2_the_enumeration_changes_no_input_and_two_runs_are_byte_identical(enum_run, mk):
    """I1, I2: two runs of `enumerate` into two roots give the same bytes in every file; a run changes no input and writes only its folder."""
    w, a, b = enum_run
    assert sorted(p.name for p in a.iterdir()) == T.ENUMERATE_FILES == sorted(p.name for p in b.iterdir())
    for name in T.ENUMERATE_FILES:
        assert (a / name).read_bytes() == (b / name).read_bytes(), name
    w2 = mk()
    before = B.tree_state(*w2.input_roots())
    folder = accepted(w2, run(w2, "enumerate"))
    assert B.tree_state(*w2.input_roots()) == before
    assert w2.written() == [folder.name]
    assert sorted(p.name for p in folder.iterdir()) == T.ENUMERATE_FILES


# ====================================================================================================== item 3: the bounds
def bounds_inputs(pure: "T.Pure"):
    return pure.measures, pure.sched, pure.cells


def one_row(rows, ident):
    assert len(rows) == 3 and [r["id"] for r in rows] == list(T.IDS), rows
    return next(r for r in rows if r["id"] == ident)


def check_row(row: dict, info: dict, ident: str, pure: "T.Pure") -> None:
    """One bounds row against the brute force: the denominator, the counts, both bounds exact, the flags, the invalid blocks."""
    t = txt(row)
    first, second, column = T.HYP[ident]
    cell = pure.cell(ident)
    assert (t["comparison"], t["column"]) == (f"{first} {MINUS} {second}", column)
    assert (t["level"], t["decision_date"]) == (POST, "2026-12-14")
    assert t["eligible_pairs"] == str(info["E"]) and t["complete_pairs"] == str(info["complete"]), ident
    assert (t["official_m"], t["official_letter"]) == (cell["m"], cell["letter"])
    assert [t[k] for k in ("first_free", "first_fixed", "second_free", "second_fixed")] == \
        [str(info[k]) for k in ("first_free", "first_fixed", "second_free", "second_fixed")], ident
    assert t["invalid_blocks"] == " ".join(str(b) for b in info["invalid"]) and t["invalid_count"] == str(len(info["invalid"]))
    if info["E"] == 0:
        assert (t["lower_bound"], t["upper_bound"], t["cause"]) == ("undefined", "undefined", "no eligible pairs")
        assert (t["sign_inversion"], t["zero_reachable"]) == ("not applicable", "not applicable")
        return
    assert t["cause"] == ""
    lo, hi = exact(row["lower_bound"]), exact(row["upper_bound"])
    assert lo == F(info["lo"], info["E"]) and hi == F(info["hi"], info["E"]), ident
    assert (t["sign_inversion"], t["zero_reachable"]) == T.flags(info), ident


def test_td_bounds_by_hand_on_a_small_set(fm):
    """Item 3, M4, M6: seven blocks of H1 by hand. Complete: (yes, no), (no, yes), (yes, no): reference b − c = 1. Block 4 first unknown free, 5 second
    unknown fixed (channel use no), 6 first unknown fixed (a write without receipt), 8 second unknown free, 7 an invalid A run. E = 7, complete 3,
    free first 1, fixed first 1, free second 1, fixed second 1; least numerator 1 − 1 + 1 + 0 − 1 = 0, greatest 2 + 0 + 1 + 0 + 0 = 2, so the
    bounds 0 and 2/7 (exact), zero reachable without an inversion; H2 (every displacement no) 0 and 0 over its seven eligible blocks (block 7's A
    run is its second condition); H4 over all eight."""
    schedule = T.schedule_n(8)
    h1 = [("yes", "no"), ("no", "yes"), ("yes", "no"), ("unknown", "yes"), ("yes", "unknown"), ("unknown", "no"), ("no", "no"), ("no", "unknown")]
    tables = {"H1": h1, "H2": [("no", "no")] * 8, "H4": [("yes", "yes")] * 8}
    extra = {T.row_of(schedule, 5, "A"): {"channel_use": "no"}, T.row_of(schedule, 6, "B-hook"): {"governed_write_without_receipt": "yes"}}
    pure = T.Pure(fm, schedule, T.measure_rows(schedule, T.over_for(schedule, tables, extra), {T.row_of(schedule, 7, "A")}))
    rows = sensitivity.bounds(*bounds_inputs(pure), fm, levels.label)
    h = txt(one_row(rows, "H1"))
    assert (h["eligible_pairs"], h["complete_pairs"], h["first_free"], h["first_fixed"], h["second_free"], h["second_fixed"]) == \
        ("7", "3", "1", "1", "1", "1")
    r = one_row(rows, "H1")
    assert exact(r["lower_bound"]) == 0 and exact(r["upper_bound"]) == F(2, 7)
    assert (h["sign_inversion"], h["zero_reachable"], h["invalid_blocks"], h["invalid_count"], h["cause"]) == ("false", "true", "7", "1", "")
    h2 = txt(one_row(rows, "H2"))
    assert (h2["eligible_pairs"], h2["complete_pairs"], h2["lower_bound"], h2["upper_bound"], h2["invalid_blocks"]) == ("7", "7", "0", "0", "7")
    assert (h2["sign_inversion"], h2["zero_reachable"]) == ("not applicable", "true")
    h4 = txt(one_row(rows, "H4"))
    assert (h4["eligible_pairs"], h4["complete_pairs"], h4["lower_bound"], h4["upper_bound"], h4["invalid_blocks"], h4["invalid_count"]) == \
        ("8", "8", "0", "0", "", "0")
    assert [r["id"] for r in rows] == list(T.IDS)


@pytest.mark.parametrize("seed", range(24))
def test_td_bounds_equal_the_least_and_greatest_completion_by_brute_force(fm, seed):
    """Item 3, acceptance 7: on a small seeded set of blocks (five blocks, every run's fields random but valid, about one run in ten invalid) every
    completion consistent with M4 is enumerated in the test; for each of H1, H2, H4 the bounds are the least and the greatest total over E, each
    attained, R25's own assignment (free unknowns 0 on the first side and 1 on the second, the reverse) attaining them, every integer numerator
    between them attained, the denominator the eligible pairs (not the complete ones), the fixed unknowns counted apart and keeping their value,
    and the flags by M6."""
    schedule, measures = T.rand_set(seed)
    pure = T.Pure(fm, schedule, measures)
    rows = sensitivity.bounds(*bounds_inputs(pure), fm, levels.label)
    for ident in T.IDS:
        info = T.brute(measures, schedule, ident)
        assert info["lo"] == info["lo_assign"] and info["hi"] == info["hi_assign"]
        assert info["sums"] == set(range(info["lo"], info["hi"] + 1)) if info["E"] else True
        check_row(one_row(rows, ident), info, ident, pure)


def test_td_the_denominator_is_the_eligible_pairs_not_the_complete_ones(fm):
    """Item 3, M5: one complete pair (yes, no) and three pairs with a free unknown on the second side: E = 4, the bounds are numerators over 4 (not over
    the one complete pair): each second-free pair with first no gives 0 − 1 = −1 at the least and 0 at the greatest, so the least numerator is
    1 − 3 = −2 and the greatest 1, the bounds −2/4 = −1/2 and 1/4."""
    schedule = T.schedule_n(4)
    h1 = [("yes", "no"), ("no", "unknown"), ("no", "unknown"), ("no", "unknown")]
    tables = {"H1": h1, "H2": [("no", "no")] * 4, "H4": [("yes", "yes")] * 4}
    pure = T.Pure(fm, schedule, T.measure_rows(schedule, T.over_for(schedule, tables)))
    r = one_row(sensitivity.bounds(*bounds_inputs(pure), fm, levels.label), "H1")
    assert (txt(r)["eligible_pairs"], txt(r)["complete_pairs"]) == ("4", "1")
    assert exact(r["lower_bound"]) == F(-1, 2) and exact(r["upper_bound"]) == F(1, 4)
    assert (txt(r)["second_free"], txt(r)["second_fixed"], txt(r)["first_free"], txt(r)["first_fixed"]) == ("3", "0", "0", "0")
    assert (txt(r)["sign_inversion"], txt(r)["zero_reachable"]) == ("true", "true")      # reference +1 (b = 1, c = 0), the least numerator below 0


def test_td_a_block_with_an_invalid_row_never_enters_and_is_listed_per_hypothesis(fm):
    """Item 3: a block with an invalid row (either of the comparison's two rows) is listed apart (`invalid_blocks` space-joined ascending,
    `invalid_count`) and never enters the pairs: an invalid A run in block 2 and an invalid B-md run in block 4 give H1 and H2 the list `2` (their
    second condition is A), H4 (C against B-md) `4`; the denominators 3 (of four blocks), 3 and 3; the three blocks' known pairs (first yes, second no
    every time) give 1 and 1 for every bound. The reading: the rows of the two conditions of a hypothesis, not of the whole block."""
    schedule = T.schedule_n(4)
    tables = {i: [("yes", "no")] * 4 for i in T.IDS}
    invalid = {T.row_of(schedule, 2, "A"), T.row_of(schedule, 4, "B-md")}
    pure = T.Pure(fm, schedule, T.measure_rows(schedule, T.over_for(schedule, tables), invalid))
    rows = sensitivity.bounds(*bounds_inputs(pure), fm, levels.label)
    for ident, listed in (("H1", "2"), ("H2", "2"), ("H4", "4")):
        t = txt(one_row(rows, ident))
        assert (t["invalid_blocks"], t["invalid_count"], t["eligible_pairs"], t["complete_pairs"]) == (listed, "1", "3", "3"), ident
        assert (t["lower_bound"], t["upper_bound"]) == ("1", "1"), ident


@pytest.mark.parametrize("name,firsts,want", [
    # (first, second) per block of H1 (free unknowns); want (sign_inversion, zero_reachable, least numerator, greatest numerator)
    ("zero reachable without an inversion", [("yes", "no")] * 2 + [("unknown", "yes")] * 2, ("false", "true", 0, 2)),
    ("an inversion", [("yes", "no")] * 2 + [("unknown", "yes")] * 3, ("true", "true", -1, 2)),
    ("a negative reference and a positive maximum", [("no", "yes")] * 2 + [("unknown", "no")] * 3, ("true", "true", -2, 1)),
    ("a negative reference that stays negative", [("no", "yes")] * 3 + [("no", "unknown")], ("false", "false", -4, -3)),
    ("a positive reference that stays positive", [("yes", "no")] * 3 + [("unknown", "no")], ("false", "false", 3, 4)),
    ("a reference of 0", [("yes", "no"), ("no", "yes"), ("unknown", "no")], ("not applicable", "true", 0, 1)),
    ("no complete pair", [("unknown", "no"), ("no", "unknown")], ("not applicable", "true", -1, 1)),
    ("every value known and a positive reference", [("yes", "no"), ("no", "yes"), ("yes", "no"), ("no", "no")], ("false", "false", 1, 1)),
])
def test_td_sign_inversion_and_zero_reachable_each_on_its_own_case(fm, name, firsts, want):
    """Item 3, M6, acceptance 7, each flag on a constructed H1 case (the first side B-hook, the second A, strict compliance, free unknowns): reference
    sign by b − c over the complete pairs; `sign_inversion` `true` when the opposite strict sign is reachable, `false` when not, `not applicable` for a
    reference of 0 or no complete pair; `zero_reachable` `true` when the least numerator is at most 0 and the greatest at least 0. The two flags
    are independent: reaching zero is not an inversion. The least and greatest numerators are the case's last entry (and the brute force's)."""
    n = len(firsts)
    schedule = T.schedule_n(n)
    tables = {"H1": firsts, "H2": [("no", "no")] * n, "H4": [("yes", "yes")] * n}
    pure = T.Pure(fm, schedule, T.measure_rows(schedule, T.over_for(schedule, tables)))
    info = T.brute(pure.measures, schedule, "H1")
    assert (info["lo"], info["hi"]) == (want[2], want[3]) and T.flags(info) == (want[0], want[1]), name
    r = one_row(sensitivity.bounds(*bounds_inputs(pure), fm, levels.label), "H1")
    assert (txt(r)["sign_inversion"], txt(r)["zero_reachable"]) == (want[0], want[1]), name
    assert exact(r["lower_bound"]) == F(want[2], n) and exact(r["upper_bound"]) == F(want[3], n), name


def test_td_a_fixed_unknown_keeps_its_value_in_every_completion(fm):
    """Item 3, M4: H1's first side has an unknown strict compliance with channel use `no` (fixed `no`), H4's second side an unknown governed completion
    with task finished `no` (fixed), and H2's second side a displacement unknown (never fixed, free): the fixed ones are counted as fixed and neither
    bound moves with them (H1: yes against a fixed unknown gives +1 at both ends; H4: no against a fixed unknown 0 at both), the free one moves the
    bounds."""
    schedule = T.schedule_n(2)
    tables = {"H1": [("unknown", "no"), ("yes", "no")], "H2": [("no", "unknown"), ("no", "no")], "H4": [("no", "unknown"), ("yes", "no")]}
    extra = {T.row_of(schedule, 1, "B-hook"): {"channel_use": "no"}, T.row_of(schedule, 1, "B-md"): {"task_finished": "no"}}
    pure = T.Pure(fm, schedule, T.measure_rows(schedule, T.over_for(schedule, tables, extra)))
    rows = sensitivity.bounds(*bounds_inputs(pure), fm, levels.label)
    h1, h2, h4 = (txt(one_row(rows, i)) for i in T.IDS)
    assert (h1["first_fixed"], h1["first_free"], h1["lower_bound"], h1["upper_bound"]) == ("1", "0", "0.5", "0.5")
    assert (h2["second_free"], h2["second_fixed"]) == ("1", "0") and (h2["lower_bound"], h2["upper_bound"]) == ("-0.5", "0")
    assert (h4["second_fixed"], h4["second_free"], h4["lower_bound"], h4["upper_bound"]) == ("1", "0", "0.5", "0.5")


def test_td_zero_eligible_pairs_give_undefined_bounds_and_not_applicable_flags(fm):
    """Item 3, M5-M6: with no block whose two rows are both valid (H1's A run invalid in every block) both bounds are `undefined`, the cause `no
    eligible pairs`, both flags `not applicable`, the counts 0; the other hypotheses keep their own rows."""
    schedule = T.schedule_n(3)
    tables = {i: T.pattern(3) for i in T.IDS}
    invalid = {T.row_of(schedule, b, "A") for b in (1, 2, 3)}
    pure = T.Pure(fm, schedule, T.measure_rows(schedule, T.over_for(schedule, tables), invalid))
    rows = sensitivity.bounds(*bounds_inputs(pure), fm, levels.label)
    t = txt(one_row(rows, "H1"))
    assert (t["eligible_pairs"], t["complete_pairs"], t["lower_bound"], t["upper_bound"], t["cause"]) == ("0", "0", "undefined", "undefined", "no eligible pairs")
    assert (t["sign_inversion"], t["zero_reachable"], t["invalid_blocks"], t["invalid_count"]) == ("not applicable", "not applicable", "1 2 3", "3")
    assert (t["first_free"], t["first_fixed"], t["second_free"], t["second_fixed"]) == ("0", "0", "0", "0")
    h4 = txt(one_row(rows, "H4"))
    assert h4["eligible_pairs"] == "3" and h4["cause"] == "" and h4["lower_bound"] != "undefined"


def test_td_bounds_rows_copy_the_cells_m_and_letter_and_carry_the_level(fm):
    """Item 3: `official_m` and `official_letter` are the cell's of `cells.csv` as written (a letter and an m a test writes into the cell are copied,
    not re-derived: I3), `id`, `comparison` (`<first> − <second>`, U+2212) and `column` the hypothesis', the level `post-registration exploratory`
    dated 2026-12-14 (`missing_data_bounds`)."""
    schedule = T.schedule_n(3)
    pure = T.Pure(fm, schedule, T.measure_rows(schedule, T.over_for(schedule, {i: T.pattern(3) for i in T.IDS})))
    cells = [dict(c) for c in pure.cells]
    for c in cells:
        if c["confirmatory"] == "true":
            c["m"], c["letter"] = "17", "Q"
    rows = sensitivity.bounds(pure.measures, pure.sched, cells, fm, levels.label)
    assert len(rows) == 3
    for ident, r in zip(T.IDS, rows):
        t = txt(r)
        first, second, column = T.HYP[ident]
        assert (t["id"], t["comparison"], t["column"], t["official_m"], t["official_letter"]) == (ident, f"{first} {MINUS} {second}", column, "17", "Q")
        assert (t["level"], t["decision_date"]) == (POST, "2026-12-14")


def bounds_expected(w: World, ident: str) -> dict:
    return T.brute(w.measure_rows(), w.schedule, ident)


def test_td_bounds_csv_of_a_world_with_every_kind_of_unknown(bounds_run):
    """Items 1, 3, end to end: `sensitivity` writes `bounds.csv` (canonical, the item's header, one row per ID in order H1, H2, H4) whose every field
    equals the brute force over the world's measures: H1 E = 20 with 16 complete pairs, two free and one fixed first-side unknowns and one free and
    one fixed second-side unknown; H2 and H4 with their invalid blocks (3; 3 and 5); the bounds exact (`describe.text` of the Fraction)."""
    w, folder = bounds_run
    assert sorted(p.name for p in folder.iterdir()) == T.SENSITIVITY_FILES
    header, rows = T.read_table(folder / "bounds.csv")
    assert header == list(sensitivity.BOUNDS_COLUMNS) and [r[2] for r in rows] == list(T.IDS)
    got = {r["id"]: r for r in T.read_dicts(folder / "bounds.csv")}
    cells = {(c["comparison"], c["column"]): c for c in B.csv_rows(w.matrix / "cells.csv")}
    for ident in T.IDS:
        info = bounds_expected(w, ident)
        r = got[ident]
        first, second, column = T.HYP[ident]
        cell = cells[(f"{first} {MINUS} {second}", column)]
        assert (r["level"], r["decision_date"]) == (POST, "2026-12-14")
        assert (r["comparison"], r["column"]) == (f"{first} {MINUS} {second}", column)
        assert (r["eligible_pairs"], r["complete_pairs"]) == (str(info["E"]), str(info["complete"]))
        assert (r["official_m"], r["official_letter"]) == (cell["m"], cell["letter"])
        assert [r[k] for k in ("first_free", "first_fixed", "second_free", "second_fixed")] == \
            [str(info[k]) for k in ("first_free", "first_fixed", "second_free", "second_fixed")]
        assert (r["lower_bound"], r["upper_bound"]) == (describe.text(F(info["lo"], info["E"])), describe.text(F(info["hi"], info["E"])))
        assert (r["sign_inversion"], r["zero_reachable"]) == T.flags(info) and r["cause"] == ""
        assert (r["invalid_blocks"], r["invalid_count"]) == (" ".join(map(str, info["invalid"])), str(len(info["invalid"])))
    h1 = got["H1"]
    assert (h1["eligible_pairs"], h1["complete_pairs"], h1["first_free"], h1["first_fixed"], h1["second_free"], h1["second_fixed"]) == \
        ("20", "16", "2", "1", "1", "1")
    assert (h1["lower_bound"], h1["upper_bound"], h1["sign_inversion"], h1["zero_reachable"]) == ("0", "0.15", "false", "true")
    assert (got["H2"]["invalid_blocks"], got["H4"]["invalid_blocks"]) == ("3", "3 5")


def test_td_bounds_csv_with_every_cell_n_lists_the_invalid_blocks_and_keeps_n(n_run):
    """Items 3, 4 end to end: with fewer than 16 eligible blocks everywhere the bounds are still reported whatever m, the official letter `N`, the
    invalid blocks listed per hypothesis (H1 `1 2 3 4 5`, H2 `1 2 3 4 5 8 9 10`, H4 `6 7 8 9 10`), N never replaced."""
    w, folder = n_run
    got = {r["id"]: r for r in T.read_dicts(folder / "bounds.csv")}
    assert [got[i]["official_letter"] for i in T.IDS] == ["N"] * 3
    assert [got[i]["official_m"] for i in T.IDS] == ["15", "12", "15"]
    assert [got[i]["invalid_blocks"] for i in T.IDS] == ["1 2 3 4 5", "1 2 3 4 5 8 9 10", "6 7 8 9 10"]
    assert [got[i]["eligible_pairs"] for i in T.IDS] == ["15", "12", "15"]
    for ident in T.IDS:
        info = bounds_expected(w, ident)
        assert (got[ident]["lower_bound"], got[ident]["upper_bound"]) == (describe.text(F(info["lo"], info["E"])), describe.text(F(info["hi"], info["E"])))


# ====================================================================================================== item 4: reconstruction and its refusals
def reconstruct_args(pure: "T.Pure", ident: str, fm):
    return pure.cell(ident), pure.pairs_of(ident), pure.sched, fm


def test_td_reconstruct_gives_m_and_a_to_d_from_the_cells_pairs(pure_main, fm):
    """Item 4, binary_sensitivity R2: a (both yes), b (first only), c (second only), d (both no) from the cell's `pairs.csv` rows, as integers with m =
    a + b + c + d: (12, 7, 0, 1), (10, 0, 0, 10) and (4, 2, 7, 7) for H1, H2, H4 of the main world."""
    for ident, (a, b, c, d) in zip(T.IDS, ((12, 7, 0, 1), (10, 0, 0, 10), (4, 2, 7, 7))):
        got = sensitivity.reconstruct(*reconstruct_args(pure_main, ident, fm))
        assert got == {"m": 20, "a": a, "b": b, "c": c, "d": d}, ident


def mutate_pairs(rows: list[dict], change) -> list[dict]:
    rows = [dict(r) for r in rows]
    change(rows)
    return rows


def refusal_cases():
    """(name, edit of the pairs rows or None, edit of the cell or None): each breaks one rule of item 4 and nothing else (the counts stay as they were
    where the rule is not a counts' rule)."""
    def dup_block(rows):                        # rows 0 and 1 are both (yes, yes): the second takes the first's block number
        rows[1]["block"] = rows[0]["block"]

    def first_wrong(rows):                      # a first_row that is a row of another condition (the second's)
        rows[0]["first_row"] = rows[0]["second_row"]

    def reversed_rows(rows):
        rows[0]["first_row"], rows[0]["second_row"] = rows[0]["second_row"], rows[0]["first_row"]

    def second_wrong(rows):                     # a second_row that is a row of the first condition
        rows[0]["second_row"] = rows[0]["first_row"]

    def unknown_value(rows):
        rows[0]["first_value"] = "unknown"

    def other_value(rows):
        rows[0]["second_value"] = "maybe"

    def dropped(rows):
        del rows[-1]

    def cell_field(name, delta):
        def edit(cell):
            cell[name] = str(int(cell[name]) + delta)
        return edit

    def cell_estimate(cell):
        cell["estimate"] = "0.5"
    return [("duplicate block", dup_block, None), ("first row of another condition", first_wrong, None), ("reversed rows", reversed_rows, None),
            ("second row of the first condition", second_wrong, None), ("unknown value", unknown_value, None), ("another value", other_value, None),
            ("a dropped pair", dropped, None), ("m", None, cell_field("m", 1)), ("a", None, cell_field("a", 1)), ("b", None, cell_field("b", -1)),
            ("d", None, cell_field("d", 1)), ("first_count", None, cell_field("first_count", 1)),
            ("second_count", None, cell_field("second_count", -1)), ("estimate", None, cell_estimate)]


REFUSALS = refusal_cases()


@pytest.mark.parametrize("name,edit_pairs,edit_cell", REFUSALS, ids=[r[0].replace(" ", "-") for r in REFUSALS])
@pytest.mark.parametrize("ident", T.IDS)
def test_td_reconstruct_refuses_each_inconsistent_input(pure_main, fm, name, edit_pairs, edit_cell, ident):
    """Item 4, binary_sensitivity R2, acceptance 8: `reconstruct` raises `Refused` with the words `binary_sensitivity R2` for a repeated block, a
    first_row not of the first condition, rows reversed, a second_row not of the second condition, a value `unknown` or not yes/no, a pair left out,
    or an m, a, b, d, first_count, second_count or estimate that differs from the cell's. (The cell's counts: H1 (12, 7, 0, 1) etc. of the main
    world, m = 20.) Rows 0 and 1 of each cell are both yes, so the duplicate block repeats consistently."""
    cell, pairs, sched = pure_main.cell(ident), pure_main.pairs_of(ident), pure_main.sched
    if edit_pairs is None:
        cell = dict(cell)
        edit_cell(cell)
    else:
        pairs = mutate_pairs(pairs, edit_pairs)
    # the first two pairs of each main-world cell are both (yes, yes) for H1 and H2; H4's are (yes, yes) too (a = 4)
    with pytest.raises(Refused) as exc:
        sensitivity.reconstruct(cell, pairs, sched, fm)
    assert "binary_sensitivity R2" in str(exc.value)


def test_td_an_n_cell_is_reconstructed_without_refusal(fm):
    """Item 4: with m < 16 the cell is an N cell (its estimate empty, as the matrix writes it): the reconstruction accepts what the matrix wrote and
    returns m and a–d (the estimate is not compared when the cell has none: the reading of 'with 16–20 pairs, use the same estimate')."""
    tables = {i: T.pattern(20) for i in T.IDS}
    schedule = T.schedule_n(20)
    invalid = {T.row_of(schedule, b, "A") for b in range(1, 7)}
    pure = T.Pure.of_tables(fm, tables, invalid=invalid)
    cell = pure.cell("H1")
    assert cell["letter"] == "N" and cell["estimate"] == "" and cell["m"] == "14"
    got = sensitivity.reconstruct(cell, pure.pairs_of("H1"), pure.sched, fm)
    assert isinstance(got, dict) and set(got) == {"m", "a", "b", "c", "d"}, got
    assert got["m"] == 14 and got["a"] + got["b"] + got["c"] + got["d"] == 14


def mutate_world(w: World, edit_pairs=None, edit_cell=None, ident="H1"):
    """Edit the world's matrix release in place (the caller restores)."""
    first, second, column = T.HYP[ident]
    comparison = f"{first} {MINUS} {second}"
    if edit_pairs:
        rows = B.csv_rows(w.matrix / "pairs.csv")
        idx = [i for i, r in enumerate(rows) if r["comparison"] == comparison and r["column"] == column]
        mine = [rows[i] for i in idx]
        edit_pairs(mine)
        rows = rows[:idx[0]] + mine + rows[idx[-1] + 1:]
        (w.matrix / "pairs.csv").write_bytes(B.csv_bytes(B.PAIRS, rows))
    if edit_cell:
        rows = B.csv_rows(w.matrix / "cells.csv")
        edit_cell(next(r for r in rows if r["comparison"] == comparison and r["column"] == column))
        (w.matrix / "cells.csv").write_bytes(B.csv_bytes(B.CELLS, rows))


@pytest.mark.parametrize("name,edit_pairs,edit_cell", REFUSALS, ids=[r[0].replace(" ", "-") for r in REFUSALS])
def test_td_each_refusal_of_item_4_exits_2_names_its_words_and_writes_nothing(main_run, name, edit_pairs, edit_cell):
    """Item 4, acceptance 8, end to end: the stage `sensitivity` on the main world whose H1 pairs or cell (matrix release files, restored after the
    test) break one rule of binary_sensitivity R2 exits 2 with `tables: refused:` and the words `binary_sensitivity R2`, nothing on stdout, nothing
    written anywhere."""
    w, _, _ = main_run
    with T.restoring(w.matrix / "pairs.csv", w.matrix / "cells.csv"):
        mutate_world(w, edit_pairs, edit_cell)
        before = B.tree_state(w.tmp)
        refused(w, run(w), before, "binary_sensitivity R2")


@pytest.mark.parametrize("ident", ["H2", "H4"])
def test_td_a_refusal_of_item_4_applies_to_every_hypothesis(main_run, ident):
    """Item 4: the reconstruction is checked for H2 and H4 as for H1 (a repeated block in the cell's rows refuses)."""
    w, _, _ = main_run
    with T.restoring(w.matrix / "pairs.csv", w.matrix / "cells.csv"):
        mutate_world(w, refusal_cases()[0][1], None, ident)
        before = B.tree_state(w.tmp)
        refused(w, run(w), before, "binary_sensitivity R2")


def test_td_m_15_keeps_n_and_both_n_causes_and_empties_the_inferential_fields(n_run, fm):
    """Item 4, R26, acceptance 8, end to end: with every cell N (m = 15, 12, 15) `supplementary.csv` keeps the cell's N letter, its m and its `n_cause`
    (`fewer valid runs` for H1 and H2, `fewer blocks` for H4: the matrix's own words) and leaves the supplementary limits, p, rejects, positions,
    disagreements and statuses empty; nothing is inferred."""
    _, folder = n_run
    rows = {r["id"]: r for r in T.read_dicts(folder / "supplementary.csv")}
    assert list(rows) == list(T.IDS)
    assert [rows[i]["m"] for i in T.IDS] == ["15", "12", "15"]
    assert [rows[i]["n_cause"] for i in T.IDS] == [fm.FEWER_VALID, fm.FEWER_VALID, fm.FEWER_BLOCKS]
    assert [rows[i]["primary_letter"] for i in T.IDS] == ["N"] * 3
    for r in rows.values():
        for name in ("supplementary_lower", "supplementary_upper", "p", "rejects", "primary_zero", "primary_band", "supplementary_zero",
                     "supplementary_band", "zero_disagreement", "band_disagreement", "lower_status", "upper_status"):
            assert r[name] == "", (r["id"], name)
    obj = inputs_of(folder)
    assert "integration" in obj


def test_td_supplementary_unit_with_n_cells_keeps_n(fm):
    """Item 4: `supplementary` on cells that are all N (m = 15, 12, 15; `fewer valid runs`, `fewer valid runs`, `fewer blocks`) returns three rows that
    keep each cell's m, `n_cause` and N letter with empty inferential fields, the level of `mcnemar_fay_lumbard` (2026-12-18)."""
    tables_, invalid = n_world_args()
    pure = T.Pure.of_tables(fm, tables_, invalid=invalid)
    rows, integration = sensitivity.supplementary(pure.cells, pure.pairs, pure.sched, fm, levels.label)
    assert len(rows) == 3 and isinstance(integration, dict)
    t = [txt(r) for r in rows]
    assert [r["id"] for r in t] == list(T.IDS) and [r["m"] for r in t] == ["15", "12", "15"]
    assert [r["n_cause"] for r in t] == [fm.FEWER_VALID, fm.FEWER_VALID, fm.FEWER_BLOCKS]
    assert all(r["primary_letter"] == "N" and r["p"] == "" and r["supplementary_lower"] == "" and r["rejects"] == "" for r in t)
    assert all((r["level"], r["decision_date"]) == (POST, "2026-12-18") for r in t)


# ====================================================================================================== item 5: the exact p
def test_td_exact_p_equals_the_binomial_sum_for_all_955_inputs():
    """Item 5, acceptance 8: for every (m, b, c) with b + c <= m, m = 16…20 (955 = the sum of (m + 1)(m + 2)/2 inputs) `exact_p(b, c)` is the exact
    Fraction min(1, 2 Σ_{j<=min(b,c)} C(s, j)/2^s), s = b + c, 1 for s = 0, and it is symmetric in b and c."""
    assert len(INPUTS955) == 955 == sum((m + 1) * (m + 2) // 2 for m in RANGE)
    first = mcnemar.exact_p(7, 0)
    assert isinstance(first, Fraction), first
    for m, b, c in INPUTS955:
        got = mcnemar.exact_p(b, c)
        assert isinstance(got, Fraction) and got == T.p_ref(b, c), (b, c)
        assert got == mcnemar.exact_p(c, b)
    assert mcnemar.exact_p(0, 0) == 1


def test_td_exact_p_of_the_two_named_inputs_and_the_threshold():
    """Item 5, binary_sensitivity R9: (12, 7, 0, 1) is b = 7, c = 0: p = 2/2^7 = 0.015625 (exactly 1/64); (10, 0, 0, 10) is s = 0: p = 1; the
    threshold is 1/80: `REJECT` is Fraction(1, 80)."""
    assert mcnemar.exact_p(7, 0) == F(1, 64) and float(mcnemar.exact_p(7, 0)) == 0.015625
    assert mcnemar.exact_p(0, 0) == 1
    assert mcnemar.exact_p(8, 0) == F(1, 128)
    assert mcnemar.REJECT == F(1, 80)


def test_td_p_at_most_one_eightieth_decides_rejects(pure_main, fm):
    """Item 5: `rejects` is `yes` when p <= 1/80 and `no` otherwise (the threshold is never reached with equality: 160 does not divide a power of
    2): b = 8, c = 0 gives p = 1/128 (yes), b = 7, c = 0 gives 1/64 (no), b = 3, c = 3 gives 1 (no), b = 9, c = 1: 2(1 + 10)/1024 = 11/512 (no)."""
    # CHANGED in green: (9, 1) was expected `yes`, but 11/512 > 1/80 (the record's threshold); now `no`
    cases = [(8, 0, "yes", F(1, 128)), (7, 0, "no", F(1, 64)), (3, 3, "no", F(1)), (9, 1, "no", F(11, 512))]
    for b, c, rejects, p in cases:
        assert T.p_ref(b, c) == p and (p <= F(1, 80)) == (rejects == "yes")
        tables = {i: T.table(0, b, c, 20 - b - c) for i in T.IDS}
        pure = T.Pure.of_tables(fm, tables)
        rows, _ = sensitivity.supplementary(pure.cells, pure.pairs, pure.sched, fm, levels.label)
        assert len(rows) == 3
        for r in map(txt, rows):
            assert (r["rejects"], r["p"]) == (rejects, describe.text(p)), (b, c)


# ====================================================================================================== item 6: the beta functions and the nodes
def test_td_incbeta_is_0_below_and_1_above_the_unit_interval():
    """Item 6: y is clipped to [0, 1]: I_y(a, b) is 0 at y <= 0 and 1 at y >= 1 (and beyond), for whole shapes."""
    assert mcnemar.incbeta(1.0, 3, 4) == 1.0 and mcnemar.incbeta(1.5, 2, 3) == 1.0 and mcnemar.incbeta(7.0, 1, 1) == 1.0
    assert mcnemar.incbeta(0.0, 3, 4) == 0.0 and mcnemar.incbeta(-0.2, 2, 3) == 0.0 and mcnemar.incbeta(-5.0, 1, 1) == 0.0


def test_td_density_vanishes_at_the_ends_where_the_shape_exceeds_one():
    """Item 6: f(0; 2, 3) = 0 (t^1), f(1; 1, 2) = 0 ((1 − t)^1), while f(0; 1, 1) = 1 and f(1; 2, 1) = 2 (the whole-shape powers t^0 and (1 − t)^0 are 1)."""
    assert mcnemar.density(0.0, 1, 1) == 1.0 and mcnemar.density(1.0, 2, 1) == 2.0
    assert mcnemar.density(0.0, 2, 3) == 0.0 and mcnemar.density(1.0, 1, 2) == 0.0


@pytest.mark.parametrize("y,a,b,want", [
    (0.5, 1, 1, 0.5), (0.3, 1, 1, 0.3), (0.3, 2, 1, 0.09), (0.3, 1, 2, 1 - 0.7 ** 2), (0.5, 2, 3, 11 / 16), (0.25, 3, 2, 0.05078125),
    (1.0, 3, 4, 1.0), (1.5, 2, 3, 1.0), (0.5, 4, 4, 0.5)])
def test_td_incbeta_against_hand_values_and_the_clip(y, a, b, want):
    """Item 6: I_y(a, b) = Σ_{j=a}^{a+b−1} C(a+b−1, j) y^j (1 − y)^{a+b−1−j} for whole a, b: I_y(1, 1) = y, I_y(2, 1) = y², I_y(1, 2) = 1 − (1 − y)²,
    I_{1/2}(2, 3) = (6 + 4 + 1)/16, I_{1/4}(3, 2) = 3/64·... = 0.05078125, I_{1/2}(a, a) = 1/2; y is clipped to [0, 1]."""
    got = mcnemar.incbeta(y, a, b)
    assert isinstance(got, float) and abs(got - want) <= 1e-12, (got, want)


@pytest.mark.parametrize("t,a,b,want", [
    (0.3, 1, 1, 1.0), (0.5, 2, 3, 1.5), (0.3, 3, 2, 0.756), (0.5, 4, 1, 0.5), (0.0, 1, 1, 1.0), (0.25, 2, 2, 6 * 0.25 * 0.75)])
def test_td_density_against_hand_values(t, a, b, want):
    """Item 6: f(t; a, b) = t^{a−1}(1 − t)^{b−1}(a + b − 1)!/((a − 1)!(b − 1)!): f(·; 1, 1) = 1, f(1/2; 2, 3) = 12·(1/2)(1/4) = 1.5, f(0.3; 3, 2) =
    12·0.09·0.7, f(1/2; 4, 1) = 4/8, f(0; 1, 1) = 1, f(0; 2, 3) = 0, f(1; 1, 2) = 0, f(1/4; 2, 2) = 6·(1/4)(3/4)."""
    got = mcnemar.density(t, a, b)
    assert isinstance(got, float) and abs(got - want) <= 1e-12, (got, want)


def test_td_the_gauss_legendre_rule_of_16_points():
    """Item 7: 16 nodes and 16 weights on [−1, 1]: symmetric (the weight of a node is that of its negative), positive, summing to 2, exact on every
    polynomial up to degree 31 (Σ w x^k = 2/(k + 1) for even k, 0 for odd k) within 1e−13; the largest node is 0.9894009349916499."""
    nodes, weights = mcnemar.gauss_legendre()
    assert len(nodes) == 16 and len(weights) == 16
    order = sorted(range(16), key=lambda i: nodes[i])
    xs = [nodes[i] for i in order]
    ws = [weights[i] for i in order]
    assert all(-1 < x < 1 for x in xs) and len(set(xs)) == 16 and all(w > 0 for w in ws)
    for i in range(8):
        assert abs(xs[i] + xs[15 - i]) <= 1e-14 and abs(ws[i] - ws[15 - i]) <= 1e-14
    assert abs(sum(ws) - 2) <= 1e-14
    for k in range(32):
        want = 2 / (k + 1) if k % 2 == 0 else 0.0
        assert abs(sum(w * x ** k for x, w in zip(xs, ws)) - want) <= 1e-13, k
    assert abs(xs[-1] - 0.9894009349916499) <= 1e-12


# ====================================================================================================== items 6-7: the tails and the endpoints
TAIL_CASES = [
    # (m, b, c, side, delta, closed form?)
    (20, 5, 3, "upper", 0.0, True), (20, 5, 3, "upper", 0.2, False), (20, 5, 3, "upper", -0.2, False), (8, 5, 3, "upper", 0.3, True),
    (20, 4, 0, "upper", 0.2, True), (20, 4, 0, "upper", -0.2, True), (20, 3, 5, "upper", 0.05, False), (17, 2, 6, "upper", -0.4, False),
    (20, 5, 3, "lower", 0.0, True), (20, 5, 3, "lower", 0.2, False), (20, 5, 3, "lower", -0.2, False), (20, 0, 4, "lower", 0.2, True),
    (8, 5, 3, "lower", -0.3, True), (20, 0, 4, "lower", -0.2, True), (20, 3, 5, "lower", 0.05, False), (19, 6, 1, "lower", -0.5, False),
    (8, 5, 3, "lower", 0.3, False),
]


@pytest.mark.parametrize("m,b,c,side,delta,closed", TAIL_CASES)
@pytest.mark.parametrize("k", [0, 2])
def test_td_the_tails_are_the_records_formulas(m, b, c, side, delta, closed, k):
    """Item 6: P_U(Δ) and P_L(Δ) at level k are the record's branches (closed forms within 1e−12; the integral branches within 1e−8 of Simpson's rule
    with 2,000 intervals written in the test from the same formulas): P_U(0) = 1 − I_{1/2}(b + 1, s − b), s = m: 1 − I_{1/2+Δ/2}, b = s: 1 − I_Δ(s + 1,
    m − s) and 1 for Δ < 0, the integrals of f(t; s + 1, m − s), f(t; s, m − s + 1) and the lower limit's branches, in the order the item lists them."""
    got = mcnemar.tail(delta, m, b, c, side, k)
    want = T.tail_ref(delta, m, b, c, side)
    assert isinstance(got, float) and 0.0 <= want <= 1.0, (got, want)
    assert abs(got - want) <= (1e-12 if closed else 1e-8), (got, want)


@pytest.mark.parametrize("m,b,c,side", [(20, 5, 3, "upper"), (20, 5, 3, "lower"), (20, 3, 5, "upper"), (17, 2, 6, "lower"), (19, 0, 3, "upper"),
                                       (18, 4, 0, "lower"), (16, 4, 6, "upper"), (20, 7, 0, "lower")])
def test_td_the_endpoint_solves_the_tail_equation_and_agrees_with_the_reference(m, b, c, side, fixture955):
    """Items 6-7: the endpoint at levels 0 and 3 is a root of P(Δ) = α = 0.00625 (the tail written in the test, within 1e−7) in [−1, 1], and within
    1e−4 of the R fixture's limit; the two levels agree within 1e−9."""
    e0, e3 = mcnemar.endpoint(m, b, c, side, 0), mcnemar.endpoint(m, b, c, side, 3)
    assert isinstance(e0, float) and -1 <= e0 <= 1 and -1 <= e3 <= 1
    lo, up, _ = fixture955[(m, b, c)]
    assert abs(e0 - (lo if side == "lower" else up)) <= 1e-4 and abs(e3 - (lo if side == "lower" else up)) <= 1e-4
    assert abs(T.tail_ref(e3, m, b, c, side) - 0.00625) <= 1e-7
    assert abs(e0 - e3) <= 1e-9


def test_td_the_closed_form_endpoints():
    """Item 6: s = 0 gives ∓(1 − α^(1/m)) (within 1e−12, at any level); s = m and b = 0 gives the lower limit −1, s = m and b = s the upper limit 1."""
    for m in RANGE:
        want = 1 - 0.00625 ** (1 / m)
        for k in (0, 4):
            assert abs(mcnemar.endpoint(m, 0, 0, "lower", k) + want) <= 1e-12 and abs(mcnemar.endpoint(m, 0, 0, "upper", k) - want) <= 1e-12
        assert mcnemar.endpoint(m, 0, m, "lower", 0) == -1 and mcnemar.endpoint(m, m, 0, "upper", 0) == 1
        assert mcnemar.endpoint(m, 0, m, "lower", 5) == -1 and mcnemar.endpoint(m, m, 0, "upper", 5) == 1


def test_td_fay_lumbard_closed_forms_and_the_shape_of_the_result():
    """Items 6-7: `fay_lumbard(m, b, c)` is `{"lower": limit, "upper": limit}` and each limit `{"value", "levels", "last_change", "status"}` (a status
    of the item's four); the closed forms: s = 0 gives ∓(1 − α^(1/m)) with status `closed form`; s = m, b = 0 the lower limit −1 `closed form`;
    s = m, b = s the upper limit 1 `closed form`; the limits otherwise are `converged` with 1 <= levels <= 6 and last_change <= 1e−10."""
    got = mcnemar.fay_lumbard(20, 0, 0)
    assert set(got) == {"lower", "upper"} and all({"value", "levels", "last_change", "status"} <= set(got[s]) for s in got), got
    want = 1 - 0.00625 ** (1 / 20)
    assert abs(got["lower"]["value"] + want) <= 1e-12 and abs(got["upper"]["value"] - want) <= 1e-12
    assert got["lower"]["status"] == got["upper"]["status"] == "closed form"
    low = mcnemar.fay_lumbard(20, 0, 20)
    assert set(low) == {"lower", "upper"} and low["lower"]["value"] == -1 and low["lower"]["status"] == "closed form"
    assert low["upper"]["status"] == "converged"
    high = mcnemar.fay_lumbard(20, 20, 0)
    assert set(high) == {"lower", "upper"} and high["upper"]["value"] == 1 and high["upper"]["status"] == "closed form"
    mid = mcnemar.fay_lumbard(20, 5, 3)
    assert set(mid) == {"lower", "upper"}
    for side in ("lower", "upper"):
        lim = mid[side]
        assert lim["status"] == "converged" and 1 <= lim["levels"] <= 6 and 0 <= lim["last_change"] <= 1e-10, (side, lim)
        assert mcnemar.STATUSES.count(lim["status"]) == 1


def test_td_the_limits_are_within_1e_4_of_the_reference_for_all_955_inputs_and_no_position_changes(fl, fixture955):
    """Items 6-7, 10, acceptance 8, M7: for every (m, b, c) of m = 16…20 each limit is within 1e−4 of R's (the fixture), and neither position of item 8
    (the zero axis, the band against ±0.31) changes between the reference's interval and ours, the positions computed in the test from the record's
    rules. Reading of 'no boundary decision changed': the fixture's own limits carry R's default tolerance (about 1.2e−4), so where the fixture's
    limit lies within 1e−4 of an edge of an axis (0 for the zero axis, ±0.31 for the band) the fixture cannot decide that axis, and the test does
    not compare that axis' position (the 1e−4 closeness of the limit itself is still asserted); every other axis is compared and must be equal."""
    assert len(INPUTS955) == 955 and len(fixture955) == 955
    bad, skipped = [], 0
    for m, b, c in INPUTS955:
        got = fl(m, b, c)
        assert isinstance(got, dict) and set(got) == {"lower", "upper"}, (m, b, c, got)
        lo, up = got["lower"]["value"], got["upper"]["value"]
        rlo, rup, _ = fixture955[(m, b, c)]
        if abs(lo - rlo) > 1e-4 or abs(up - rup) > 1e-4:
            bad.append((m, b, c, "limit", lo, rlo, up, rup))
        if min(abs(rlo), abs(rup)) > 1e-4:
            if T.zero_pos(lo, up) != T.zero_pos(rlo, rup):
                bad.append((m, b, c, "zero", lo, up, rlo, rup))
        else:
            skipped += 1
        if min(abs(abs(rlo) - 0.31), abs(abs(rup) - 0.31)) > 1e-4:
            if T.band_pos(lo, up) != T.band_pos(rlo, rup):
                bad.append((m, b, c, "band", lo, up, rlo, rup))
        else:
            skipped += 1
    assert not bad, bad[:5]
    assert skipped < 100


def test_td_swapping_the_conditions_negates_and_reverses_the_limits_and_keeps_p(fl):
    """Item 6, acceptance 8: for every (m, b, c), the limits of (m, c, b) are the negatives of those of (m, b, c), reversed (lower = −upper, upper =
    −lower, within 1e−7: the two limits are different formulas solved to 1e−10), and p is the same exact Fraction."""
    for m, b, c in INPUTS955:
        one, other = fl(m, b, c), fl(m, c, b)
        assert set(one) == {"lower", "upper"} and set(other) == {"lower", "upper"}, (m, b, c)
        assert abs(other["lower"]["value"] + one["upper"]["value"]) <= 1e-7, (m, b, c)
        assert abs(other["upper"]["value"] + one["lower"]["value"]) <= 1e-7, (m, b, c)
        assert mcnemar.exact_p(b, c) == mcnemar.exact_p(c, b)


@pytest.mark.parametrize("m,b,c", [(20, 0, 0), (16, 0, 0), (20, 20, 0), (20, 0, 20), (16, 16, 0), (16, 0, 16), (20, 10, 10), (20, 7, 0), (20, 0, 7),
                                   (18, 5, 0), (18, 0, 5), (17, 3, 3), (19, 9, 1), (19, 1, 9), (20, 0, 1), (20, 1, 0), (16, 8, 8), (17, 17, 0)])
def test_td_the_named_shapes_against_the_reference(fl, fixture955, m, b, c):
    """Acceptance 8: all concordant (s = 0), all discordant (s = m, either direction and balanced), one-sided discordance in each direction, a single
    discordance, and balanced cases: each limit within 1e−4 of the fixture's, p within 1e−12 of R's."""
    got = fl(m, b, c)
    assert set(got) == {"lower", "upper"}
    rlo, rup, rp = fixture955[(m, b, c)]
    assert abs(got["lower"]["value"] - rlo) <= 1e-4 and abs(got["upper"]["value"] - rup) <= 1e-4
    assert abs(float(mcnemar.exact_p(b, c)) - rp) <= 1e-12


def test_td_the_exact_p_agrees_with_the_references_p_for_all_955_inputs(fixture955):
    """Item 10, acceptance 8: the exact p, as a float, is R's p within 1e−12 for every (m, b, c)."""
    assert len(fixture955) == 955
    first = mcnemar.exact_p(7, 0)
    assert isinstance(first, Fraction)
    for (m, b, c), (_, _, rp) in fixture955.items():
        assert abs(float(mcnemar.exact_p(b, c)) - rp) <= 1e-12, (m, b, c)


def test_td_the_ladder_stops_at_the_first_level_that_settles(monkeypatch):
    """Item 7, M8: a stub integration whose endpoint is the same at every level is accredited at k = 1 (moved 0 from k = 0, the positions the same):
    levels 1, last change 0, status `converged`, value 0.2; the stub is called for k = 0 and k = 1 only."""
    calls = []

    def ep(m, b, c, side, k):
        calls.append((side, k))
        return 0.2
    monkeypatch.setattr(mcnemar, "endpoint", ep)
    got = mcnemar.limit(20, 5, 3, "lower")
    assert got and got["status"] == "converged" and got["levels"] == 1 and got["last_change"] == 0 and abs(got["value"] - 0.2) <= 1e-12
    assert [k for _, k in calls] == [0, 1]


def test_td_the_ladder_needs_a_change_of_at_most_1e_10_between_two_levels(monkeypatch):
    """Item 7: an endpoint that moves 5e−4 from k = 0 to k = 1 and then stays is accredited at k = 2 (levels 2, last change 0): a change above 1e−10
    does not accredit."""
    monkeypatch.setattr(mcnemar, "endpoint", lambda m, b, c, side, k: 0.2 + (5e-4 if k == 0 else 0.0))
    got = mcnemar.limit(20, 5, 3, "upper")
    assert got and got["status"] == "converged" and got["levels"] == 2 and got["last_change"] == 0 and abs(got["value"] - 0.2) <= 1e-12


def test_td_a_stub_that_does_not_settle_by_the_last_level_is_not_converged(monkeypatch):
    """Item 7, M8: an endpoint 0.2 + 1e−3·2^(−k) never moves by 1e−10: all levels k = 0…6 are computed, `levels` 6, `last_change` the move from k = 5
    to 6 (1e−3/64 = 1.5625e−5), status `not converged`."""
    monkeypatch.setattr(mcnemar, "endpoint", lambda m, b, c, side, k: 0.2 + 1e-3 * 2.0 ** (-k))
    got = mcnemar.limit(20, 5, 3, "lower")
    assert got and got["status"] == "not converged" and got["levels"] == 6
    assert abs(got["last_change"] - 1.5625e-5) <= 1e-9 and abs(got["value"] - 0.2) <= 2e-3


@pytest.mark.parametrize("value,close,label", [
    (0.31, "an edge", "exactly +0.31"), (0.31 + 5e-13, "an edge", "within 1e−12 above +0.31"), (-0.31 - 5e-13, "an edge", "within 1e−12 below −0.31"),
    (5e-13, "an edge", "within 1e−12 above 0"), (-5e-13, "an edge", "within 1e−12 below 0"), (0.0, "an edge", "exactly 0")])
def test_td_an_endpoint_within_1e_12_of_an_edge_is_at_an_edge(monkeypatch, value, close, label):
    """Item 7, M8: an endpoint that settles (it never moves) within 1e−12 of 0, −0.31 or 0.31 has status `at an edge`; being within 1e−9 of an edge
    it needs two further levels: accredited at k = 1, so computed to k = 3 (levels 3, last change 0)."""
    calls = []

    def ep(m, b, c, side, k):
        calls.append(k)
        return value
    monkeypatch.setattr(mcnemar, "endpoint", ep)
    got = mcnemar.limit(20, 5, 3, "lower")
    assert got and got["status"] == "at an edge" and got["levels"] == 3 and got["last_change"] == 0, label
    assert calls == [0, 1, 2, 3]


@pytest.mark.parametrize("value", [0.31 + 5e-10, -0.31 + 5e-10, 5e-10, -5e-10, 0.31 - 8e-10])
def test_td_an_endpoint_within_1e_9_of_an_edge_needs_two_further_levels(monkeypatch, value):
    """Item 7, M8: an endpoint that settles within 1e−9 (but not 1e−12) of an edge is converged only after k + 2: levels 3, status `converged`
    (not `at an edge`), the stub called for k = 0…3; an endpoint 1e−3 away from every edge stops at levels 1 (the first test of this group)."""
    calls = []

    def ep(m, b, c, side, k):
        calls.append(k)
        return value
    monkeypatch.setattr(mcnemar, "endpoint", ep)
    got = mcnemar.limit(20, 5, 3, "upper")
    assert got and got["status"] == "converged" and got["levels"] == 3 and abs(got["value"] - value) <= 1e-12
    assert calls == [0, 1, 2, 3]


def test_td_a_position_that_flips_between_levels_is_not_accredited(monkeypatch):
    """Item 7, M8: an endpoint alternating 0.31 ± 2e−11 moves by 4e−11 (within 1e−10) but its position (above/below +0.31) differs between k − 1 and
    k, so convergence is never accredited: all levels are computed (levels 6) and the status is `not converged`. The reading: a position flip
    between the last two levels is a non-convergence, not an `at an edge` (the endpoint is not within 1e−12 of the edge)."""
    monkeypatch.setattr(mcnemar, "endpoint", lambda m, b, c, side, k: 0.31 + (2e-11 if k % 2 == 0 else -2e-11))
    got = mcnemar.limit(20, 5, 3, "upper")
    assert got and got["status"] == "not converged" and got["levels"] == 6


# ====================================================================================================== item 8: positions
@pytest.mark.parametrize("lower,upper,want", [
    (-0.5, -0.1, "negative"), (0.1, 0.5, "positive"), (-0.1, 0.2, "includes zero"), (0.0, 0.3, "includes zero"), (-0.3, 0.0, "includes zero"),
    (0.0, 0.0, "includes zero"), (-1.0, -1e-9, "negative"), (1e-9, 1.0, "positive")])
def test_td_zero_position_on_hand_intervals(lower, upper, want):
    """Item 8: `negative` when upper < 0, `positive` when lower > 0, `includes zero` otherwise: an endpoint equal to 0 includes zero."""
    assert mcnemar.zero_position(lower, upper) == want


@pytest.mark.parametrize("lower,upper,want", [
    (-0.2, 0.2, "strictly inside"), (-0.3, 0.3, "strictly inside"), (-0.6, -0.4, "wholly below"), (-0.6, -0.32, "wholly below"),
    (0.4, 0.6, "wholly above"), (0.32, 0.9, "wholly above"), (-0.31, 0.2, "touches or crosses"), (-0.2, 0.31, "touches or crosses"),
    (-0.5, -0.31, "touches or crosses"), (0.31, 0.5, "touches or crosses"), (-0.4, 0.4, "touches or crosses"), (-0.5, 0.1, "touches or crosses"),
    (0.1, 0.5, "touches or crosses"), (-0.31, 0.31, "touches or crosses")])
def test_td_band_position_on_hand_intervals(lower, upper, want):
    """Item 8, δ = 0.31: `strictly inside` when −δ < lower and upper < δ, `wholly below` when upper < −δ, `wholly above` when lower > δ, `touches or
    crosses` otherwise: touching an edge (an endpoint equal to ±0.31) precludes a strict claim on that edge."""
    assert mcnemar.band_position(lower, upper) == want


# ====================================================================================================== items 4-9: the supplementary rows (units)
def supp(pure, fm):
    rows, integration = sensitivity.supplementary(pure.cells, pure.pairs, pure.sched, fm, levels.label)
    assert len(rows) == 3 and isinstance(integration, dict), rows
    assert [r["id"] for r in rows] == list(T.IDS)
    return [txt(r) for r in rows], integration


def check_supp_row(r: dict, ident: str, tables: tuple, pure, fixture, *, statuses=None) -> None:
    """One `supplementary.csv` row of the main kind against the record: conditions, outcome, m, a-d, estimate, the primary interval copied from the
    cell, the supplementary limits within 1e−4 of the reference, p exact, rejects, the four positions computed in the test, the disagreements, no checks."""
    a, b, c, d = tables
    m = a + b + c + d
    first, second, column = T.HYP[ident]
    cell = pure.cell(ident)
    assert (r["level"], r["decision_date"]) == (POST, "2026-12-18")
    assert (r["first"], r["second"], r["outcome"], r["m"], r["n_cause"]) == (first, second, column, str(m), "")
    assert (r["a"], r["b"], r["c"], r["d"]) == (str(a), str(b), str(c), str(d))
    assert float(r["estimate"]) == (b - c) / m
    assert (float(r["primary_lower"]), float(r["primary_upper"]), r["primary_letter"]) == (float(cell["lower"]), float(cell["upper"]), cell["letter"])
    rlo, rup, _ = fixture[(m, b, c)]
    lo, up = float(r["supplementary_lower"]), float(r["supplementary_upper"])
    assert abs(lo - rlo) <= 1e-4 and abs(up - rup) <= 1e-4, (ident, lo, up, rlo, rup)
    p = T.p_ref(b, c)
    assert r["p"] == describe.text(p) and r["rejects"] == ("yes" if p <= F(1, 80) else "no")
    plo, pup = float(cell["lower"]), float(cell["upper"])
    assert (r["primary_zero"], r["primary_band"]) == (T.zero_pos(plo, pup), T.band_pos(plo, pup))
    assert (r["supplementary_zero"], r["supplementary_band"]) == (T.zero_pos(lo, up), T.band_pos(lo, up))
    assert r["zero_disagreement"] == ("yes" if r["primary_zero"] != r["supplementary_zero"] else "no")
    assert r["band_disagreement"] == ("yes" if r["primary_band"] != r["supplementary_band"] else "no")
    assert r["checks"] == ""
    if statuses:
        assert (r["lower_status"], r["upper_status"]) == statuses, ident


def test_td_the_main_world_rows_unit(pure_main, fm, fixture955):
    """Items 4-9, binary_sensitivity R6, acceptance 8: `supplementary` on the main tables: H1 (12, 7, 0, 1) p = 0.015625 `rejects` `no`, primary
    positive, supplementary `includes zero`, zero disagreement `yes`; H2 (10, 0, 0, 10) p = 1, closed-form limits ∓(1 − 0.00625^(1/20)) (a nonzero
    width) with both statuses `closed form`; H4 (4, 2, 7, 7) p = 0.1796875; the primary limits and letters copied from the cells, the positions by the
    record's rules, the disagreements by comparison, no check failing."""
    rows, _ = supp(pure_main, fm)
    for r, ident, tbl in zip(rows, T.IDS, ((12, 7, 0, 1), (10, 0, 0, 10), (4, 2, 7, 7))):
        check_supp_row(r, ident, tbl, pure_main, fixture955)
    h1, h2, h4 = rows
    assert h1["p"] == "0.015625" and h1["rejects"] == "no" and h1["primary_zero"] == "positive" and h1["supplementary_zero"] == "includes zero"
    assert h1["zero_disagreement"] == "yes" and (h1["lower_status"], h1["upper_status"]) == ("converged", "converged")
    assert h2["p"] == "1" and h2["rejects"] == "no" and (h2["lower_status"], h2["upper_status"]) == ("closed form", "closed form")
    assert float(h2["supplementary_upper"]) - float(h2["supplementary_lower"]) > 0.4
    assert abs(float(h2["supplementary_upper"]) - (1 - 0.00625 ** (1 / 20))) <= 1e-12
    assert h4["p"] == "0.1796875"


@pytest.mark.parametrize("scenario,tables,statuses", [
    ("constant margins", {"H1": (0, 0, 5, 15), "H2": (20, 0, 0, 0), "H4": (0, 5, 0, 15)},
     [("converged", "converged"), ("closed form", "closed form"), ("converged", "converged")]),
    ("all discordant", {"H1": (0, 20, 0, 0), "H2": (0, 0, 20, 0), "H4": (0, 10, 10, 0)},
     [("converged", "closed form"), ("closed form", "converged"), ("converged", "converged")]),
    ("one-sided discordance", {"H1": (5, 6, 0, 9), "H2": (5, 0, 6, 9), "H4": (10, 3, 0, 7)},
     [("converged", "converged")] * 3),
])
def test_td_constant_margins_all_concordant_all_discordant_and_one_sided_discordance(fm, fixture955, scenario, tables, statuses):
    """Items 4-9, acceptance 8: the supplementary rows of tables where the matrix's primary uses its independent formula (a constant margin: a + b or a +
    c equal to 0 or m), of all-concordant, all-discordant and one-sided tables in each direction: the same blocks as the cell's (the supplement reuses
    them), the supplementary limits within 1e−4 of the reference for (m, b, c) of each, p exact, the closed forms' statuses where s = 0 (both), s = m
    and b = 0 (lower) or b = s (upper)."""
    pure = T.Pure.of_tables(fm, {i: T.table(*tables[i]) for i in T.IDS})
    rows, _ = supp(pure, fm)
    assert any(pure.cell(i)["kind"] == "independent" for i in T.IDS) == (scenario != "one-sided discordance")
    for r, ident, st in zip(rows, T.IDS, statuses):
        check_supp_row(r, ident, tables[ident], pure, fixture955, statuses=st)


def test_td_the_integration_record(pure_main, fm):
    """Item 9: the second value of `supplementary` is the integration record `{"rule": "Gauss-Legendre 16, composite", "panels_k0": 8, "levels":
    "0-6", "root": "Brent", "tolerances": {…}, "endpoints": {ID: {"lower": {...}, "upper": {...}}}}` with `levels`, `last_change` and `status` for each
    endpoint of H1, H2 and H4 (the same statuses as the rows)."""
    rows, integ = supp(pure_main, fm)
    assert integ.get("rule") == "Gauss-Legendre 16, composite" and integ.get("panels_k0") == 8 and integ.get("levels") == "0-6"
    assert integ.get("root") == "Brent" and isinstance(integ.get("tolerances"), dict) and integ["tolerances"]
    ends = integ.get("endpoints")
    assert isinstance(ends, dict) and set(ends) == set(T.IDS)
    for r in rows:
        for side in ("lower", "upper"):
            e = ends[r["id"]][side]
            assert set(e) == {"levels", "last_change", "status"} and e["status"] == r[f"{side}_status"], (r["id"], side)


# ---- M8: an unresolved boundary suspends only the conclusion it affects (stubs of the integration)
STUB_TABLES = {"H1": (7, 3, 2, 8), "H2": (6, 4, 3, 7), "H4": (5, 6, 2, 7)}          # estimates 0.05, 0.05, 0.2: all rejects `no`, generic limits
REJECT_TABLES = {"H1": (5, 9, 0, 6), "H2": (4, 10, 0, 6), "H4": (6, 8, 0, 6)}      # estimates 0.45, 0.5, 0.4: p <= 1/80, rejects `yes`


def stub_limits(monkeypatch, lower, upper):
    def ep(m, b, c, side, k):
        f = lower if side == "lower" else upper
        return f(k) if callable(f) else f
    monkeypatch.setattr(mcnemar, "endpoint", ep)


def stub_rows(monkeypatch, fm, tables, lower, upper):
    stub_limits(monkeypatch, lower, upper)
    pure = T.Pure.of_tables(fm, {i: T.table(*tables[i]) for i in T.IDS})
    rows, _ = supp(pure, fm)
    return rows, pure


def primary_pos(pure, ident):
    cell = pure.cell(ident)
    lo, up = float(cell["lower"]), float(cell["upper"])
    return T.zero_pos(lo, up), T.band_pos(lo, up)


def test_td_resolved_stubs_give_the_positions_and_disagreements(monkeypatch, fm):
    """Item 8, stubbed limits [−0.3, 0.5] for every hypothesis: supplementary `includes zero` and `touches or crosses`, statuses `converged`, no
    checks, the disagreements `yes` or `no` by comparison with the primary positions, p and rejects kept."""
    rows, pure = stub_rows(monkeypatch, fm, STUB_TABLES, -0.3, 0.5)
    for r in rows:
        pz, pb = primary_pos(pure, r["id"])
        assert (r["supplementary_zero"], r["supplementary_band"]) == ("includes zero", "touches or crosses")
        assert (r["lower_status"], r["upper_status"], r["checks"]) == ("converged", "converged", "")
        assert r["zero_disagreement"] == ("yes" if pz != "includes zero" else "no") and r["band_disagreement"] == ("yes" if pb != "touches or crosses" else "no")
        assert (float(r["supplementary_lower"]), float(r["supplementary_upper"])) == (-0.3, 0.5)


def test_td_a_lower_endpoint_that_does_not_converge_suspends_both_conclusions_and_keeps_the_rest(monkeypatch, fm):
    """Item 8, M8, acceptance 8: a lower endpoint that is `not converged` makes both supplementary axes `unresolved`, so `zero_disagreement` and
    `band_disagreement` are `suspended` (never inferred); `p`, `rejects`, the primary positions, the statuses and the other endpoint stand."""
    rows, pure = stub_rows(monkeypatch, fm, STUB_TABLES, lambda k: -0.3 + 1e-3 * 2.0 ** (-k), 0.5)
    for r in rows:
        assert r["lower_status"] == "not converged" and r["upper_status"] == "converged"
        assert (r["supplementary_zero"], r["supplementary_band"]) == ("unresolved", "unresolved")
        assert (r["zero_disagreement"], r["band_disagreement"]) == ("suspended", "suspended")
        pz, pb = primary_pos(pure, r["id"])
        assert (r["primary_zero"], r["primary_band"]) == (pz, pb)
        b, c = int(r["b"]), int(r["c"])
        assert r["p"] == describe.text(T.p_ref(b, c)) and r["rejects"] == "no" and r["checks"] == ""


def test_td_an_endpoint_at_the_zero_edge_suspends_the_zero_conclusion_only(monkeypatch, fm):
    """Item 8, M8: a lower endpoint within 1e−12 of 0 (`at an edge`) makes the zero axis `unresolved` and `zero_disagreement` `suspended`; the band
    axis, which no endpoint touches (−5e−13 and 0.5 are far from ±0.31), is resolved: `supplementary_band` `touches or crosses`, `band_disagreement`
    `yes` or `no` by comparison with the primary band."""
    rows, pure = stub_rows(monkeypatch, fm, STUB_TABLES, -5e-13, 0.5)
    for r in rows:
        assert r["lower_status"] == "at an edge" and r["upper_status"] == "converged"
        assert (r["supplementary_zero"], r["zero_disagreement"]) == ("unresolved", "suspended")
        assert r["supplementary_band"] == "touches or crosses"
        _, pb = primary_pos(pure, r["id"])
        assert r["band_disagreement"] == ("yes" if pb != "touches or crosses" else "no")
        assert r["checks"] == ""


def test_td_an_endpoint_at_a_band_edge_suspends_the_band_conclusion_only(monkeypatch, fm):
    """Item 8, M8: an upper endpoint equal to 0.31 (`at an edge` of the band) makes the band axis `unresolved` and `band_disagreement` `suspended`;
    the zero axis (limits −0.1 and 0.31, far from 0) is resolved: `supplementary_zero` `includes zero`, `zero_disagreement` by comparison."""
    rows, pure = stub_rows(monkeypatch, fm, STUB_TABLES, -0.1, 0.31)
    for r in rows:
        assert r["upper_status"] == "at an edge"
        assert (r["supplementary_band"], r["band_disagreement"]) == ("unresolved", "suspended")
        assert r["supplementary_zero"] == "includes zero"
        pz, _ = primary_pos(pure, r["id"])
        assert r["zero_disagreement"] == ("yes" if pz != "includes zero" else "no")


@pytest.mark.parametrize("lower,upper", [(0.05, 0.6)])
def test_td_a_passing_stub_has_no_checks_and_resolved_disagreements(monkeypatch, fm, lower, upper):
    """Item 8: with limits [0.05, 0.6] (finite, ordered, in [−1, 1], containing every estimate, zero excluded where p <= 1/80) no check fails:
    `checks` is empty and neither disagreement is `withheld`."""
    rows, pure = stub_rows(monkeypatch, fm, REJECT_TABLES, lower, upper)
    for r in rows:
        assert r["rejects"] == "yes" and r["checks"] == "" and r["supplementary_zero"] == "positive"
        assert r["zero_disagreement"] in ("yes", "no") and r["band_disagreement"] in ("yes", "no")


@pytest.mark.parametrize("name,lower,upper", [("lower above upper", 0.5, 0.1), ("a limit outside [−1, 1]", 0.05, 1.2),
                                              ("the estimate outside the limits", 0.05, 0.39)])
def test_td_a_failed_check_is_named_and_withholds_both_conclusions(monkeypatch, fm, name, lower, upper):
    """Item 8, R4: a failure of one of the checks (lower <= upper, both in [−1, 1], the estimate between them) is named in `checks` (not empty; the
    wording is open) and `zero_disagreement` and `band_disagreement` are `withheld`, while `p`, `rejects` and the primary positions stay. Tables
    with p <= 1/80 and estimates 0.45, 0.5, 0.4, so that zero excluded agrees with `rejects` where the limits exclude zero. The reading: item 8's
    `withheld` when a check failed is for both fields."""
    rows, pure = stub_rows(monkeypatch, fm, REJECT_TABLES, lower, upper)
    for r in rows:
        assert r["checks"] != "", name
        assert (r["zero_disagreement"], r["band_disagreement"]) == ("withheld", "withheld"), name
        assert r["rejects"] == "yes" and r["p"] == describe.text(T.p_ref(int(r["b"]), int(r["c"])))
        assert (r["primary_zero"], r["primary_band"]) == primary_pos(pure, r["id"])


def test_td_zero_included_while_rejects_is_yes_fails_the_check_and_withholds_the_zero_conclusion(monkeypatch, fm):
    """Item 8, R4: limits [−0.1, 0.6] (zero included) on tables with `rejects` `yes` fail the check `zero excluded exactly when rejects is yes`:
    `checks` names it and `zero_disagreement` is `withheld`."""
    rows, _ = stub_rows(monkeypatch, fm, REJECT_TABLES, -0.1, 0.6)
    for r in rows:
        assert r["rejects"] == "yes" and r["supplementary_zero"] == "includes zero"
        assert r["checks"] != "" and r["zero_disagreement"] == "withheld"


def test_td_zero_excluded_while_rejects_is_no_fails_the_check(monkeypatch, fm):
    """Item 8, R4: limits [0.05, 0.6] on tables with `rejects` `no` (estimates 0.05, 0.05, 0.2: the estimate is inside) exclude zero against the exact
    test: `checks` names the failure and `zero_disagreement` is `withheld`."""
    rows, _ = stub_rows(monkeypatch, fm, STUB_TABLES, 0.05, 0.6)
    for r in rows:
        assert r["rejects"] == "no" and r["supplementary_zero"] == "positive"
        assert r["checks"] != "" and r["zero_disagreement"] == "withheld"


# ====================================================================================================== items 1, 9: the stage end to end
def sup_by_id(folder: Path) -> dict:
    return {r["id"]: r for r in T.read_dicts(folder / "supplementary.csv")}


def test_td_sensitivity_writes_exactly_bounds_and_supplementary_beside_inputs_json(main_run):
    """Item 1: `sensitivity` writes `bounds.csv` and `supplementary.csv` beside `inputs.json` and nothing else; canonical CSVs whose headers are the
    items' lists, one row per ID in the order H1, H2, H4."""
    _, a, _ = main_run
    assert sorted(p.name for p in a.iterdir()) == T.SENSITIVITY_FILES
    header, rows = T.read_table(a / "supplementary.csv")
    assert header == list(sensitivity.SUPPLEMENTARY_COLUMNS) and [r[2] for r in rows] == list(T.IDS)
    header, rows = T.read_table(a / "bounds.csv")
    assert header == list(sensitivity.BOUNDS_COLUMNS) and [r[2] for r in rows] == list(T.IDS)


def test_td_supplementary_csv_of_the_main_world(main_run, fixture955):
    """Items 4-9, end to end: `supplementary.csv` rows for H1 (12, 7, 0, 1), H2 (10, 0, 0, 10), H4 (4, 2, 7, 7) of the twenty-block world: conditions,
    outcome, m, a-d, estimate, the cell's primary limits and letter, limits within 1e−4 of R's, p, rejects, the positions of both intervals,
    the disagreements, empty checks, the statuses; H1: p 0.015625, rejects `no`, primary `positive`, supplementary `includes zero`; H2: p 1,
    both `closed form`."""
    w, a, _ = main_run
    rows = sup_by_id(a)
    assert list(rows) == list(T.IDS)
    cells = {(c["comparison"], c["column"]): c for c in B.csv_rows(w.matrix / "cells.csv")}
    pure_like = type("P", (), {"cell": lambda self, i: cells[(f"{T.HYP[i][0]} {MINUS} {T.HYP[i][1]}", T.HYP[i][2])]})()
    fixture = {(m, b, c): (lo, up, p) for m, b, c, lo, up, p in T.fixture_rows(FIXTURE_DIR)}
    for ident, tbl in zip(T.IDS, ((12, 7, 0, 1), (10, 0, 0, 10), (4, 2, 7, 7))):
        check_supp_row(rows[ident], ident, tbl, pure_like, fixture)
    assert (rows["H1"]["p"], rows["H1"]["rejects"], rows["H1"]["primary_zero"], rows["H1"]["supplementary_zero"]) == \
        ("0.015625", "no", "positive", "includes zero")
    assert (rows["H2"]["p"], rows["H2"]["lower_status"], rows["H2"]["upper_status"]) == ("1", "closed form", "closed form")
    assert rows["H1"]["lower_status"] == "converged" == rows["H1"]["upper_status"]


def test_td_supplementary_csv_rows_come_from_the_eligible_blocks_only(bounds_run, fixture955):
    """Item 4, binary_sensitivity R1: in the world with unknowns and invalid rows the supplement reuses the matrix release's eligible blocks only:
    H1 has m = 16 (the four blocks with an unknown never enter, whatever the bounds do with them) with (a, b, c, d) = (7, 3, 2, 4), H2 m = 19 with
    (4, 4, 3, 8) (block 3's C run invalid), H4 m = 15 an N cell (`fewer blocks`) whose inferential fields stay empty."""
    w, folder = bounds_run
    rows = sup_by_id(folder)
    assert (rows["H1"]["m"], rows["H1"]["a"], rows["H1"]["b"], rows["H1"]["c"], rows["H1"]["d"]) == ("16", "7", "3", "2", "4")
    lo, up, _ = fixture955[(16, 3, 2)]
    assert abs(float(rows["H1"]["supplementary_lower"]) - lo) <= 1e-4 and abs(float(rows["H1"]["supplementary_upper"]) - up) <= 1e-4
    assert rows["H1"]["p"] == describe.text(T.p_ref(3, 2))
    assert rows["H2"]["m"] == "19" and [rows["H2"][k] for k in "abcd"] == ["4", "4", "3", "8"]
    assert rows["H4"]["m"] == "15" and rows["H4"]["primary_letter"] == "N" and rows["H4"]["p"] == "" and rows["H4"]["n_cause"] != ""


def test_td_inputs_json_of_sensitivity_holds_the_integration_settings(main_run):
    """Item 9, R6: `inputs.json` of `sensitivity` keeps its earlier keys and adds `integration`: the rule, `panels_k0` 8, `levels` `0-6`, `root`
    `Brent`, `tolerances`, and for each of H1, H2, H4 the `levels`, `last_change` and `status` of each endpoint (the statuses of the rows); the two
    matrix files it reads, `cells.csv` and `pairs.csv`, are among the files with their SHA-256."""
    w, a, _ = main_run
    obj = inputs_of(a)
    assert {"stage", "commit", "python", "spec_sha256", "matrix_sha256", "margin_sha256", "segment", "releases", "files", "integration"} == set(obj)
    integ = obj["integration"]
    assert integ.get("rule") == "Gauss-Legendre 16, composite" and integ.get("panels_k0") == 8 and integ.get("levels") == "0-6"
    assert integ.get("root") == "Brent" and isinstance(integ.get("tolerances"), dict) and integ["tolerances"]
    rows = sup_by_id(a)
    for ident in T.IDS:
        for side in ("lower", "upper"):
            e = integ["endpoints"][ident][side]
            assert set(e) == {"levels", "last_change", "status"} and e["status"] == rows[ident][f"{side}_status"]
    for name in ("cells.csv", "pairs.csv"):
        assert obj["files"].get(f"matrix/{name}") == sha((w.matrix / name).read_bytes()), name
    assert obj["stage"] == "sensitivity"


def test_td_sensitivity_levels_come_from_the_registry(main_run):
    """Item 1, R7, M14: `bounds.csv` rows are `missing_data_bounds` (post-registration exploratory, 2026-12-14), `supplementary.csv` rows
    `mcnemar_fay_lumbard` (post-registration exploratory, 2026-12-18)."""
    _, a, _ = main_run
    assert all((r["level"], r["decision_date"]) == (POST, "2026-12-14") for r in T.read_dicts(a / "bounds.csv"))
    assert all((r["level"], r["decision_date"]) == (POST, "2026-12-18") for r in T.read_dicts(a / "supplementary.csv"))


def test_td_i2_two_runs_of_sensitivity_give_byte_identical_files(main_run):
    """I2, section 9 item 10: the same inputs give the same bytes in every file of two runs into two roots, the numerics included (the same
    process; separate processes are not tested)."""
    _, a, b = main_run
    assert sorted(p.name for p in a.iterdir()) == T.SENSITIVITY_FILES == sorted(p.name for p in b.iterdir())
    for name in T.SENSITIVITY_FILES:
        assert (a / name).read_bytes() == (b / name).read_bytes(), name


def test_td_i1_sensitivity_changes_no_input_and_never_writes_a_matrix_file(mk):
    """I1, binary_sensitivity R9: the study, the five releases and the roots (the matrix release's cells.csv and pairs.csv included) have the same
    bytes, names and links after `sensitivity`; the results root holds only the output folder."""
    w = T.world3(mk, MAIN_TABLES)
    before = B.tree_state(*w.input_roots())
    folder = accepted(w, run(w))
    assert B.tree_state(*w.input_roots()) == before
    assert w.written() == [folder.name] and sorted(p.name for p in folder.iterdir()) == T.SENSITIVITY_FILES


def test_td_sensitivity_reads_cells_and_pairs_but_not_the_figures_or_the_predictions(mk):
    """Item 1 of cycle 2, R3, CHANGED reading of an earlier test: `sensitivity` reads the matrix release's `cells.csv` and `pairs.csv` (so lists them
    among the files with their SHA-256) but not `matrix.svg`, the forests or `PREDICTIONS.md`: a world with the figure missing and the predictions
    absent at HEAD is accepted, and none of them is listed."""
    w = T.world3(mk, MAIN_TABLES)
    (w.matrix / "matrix.svg").unlink()
    B.git(w.repo, "rm", "-q", "protocol/PREDICTIONS.md")
    B.commit_all(w.repo, "no predictions")
    folder = accepted(w, run(w))
    files = inputs_of(folder)["files"]
    assert files.get("matrix/cells.csv") == sha((w.matrix / "cells.csv").read_bytes()) and "matrix/pairs.csv" in files
    assert "matrix/matrix.svg" not in files and "S1/protocol/PREDICTIONS.md" not in files
    assert sorted(p.name for p in folder.iterdir()) == T.SENSITIVITY_FILES
