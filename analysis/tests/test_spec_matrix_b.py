"""Tests of specs/analysis.md, section 9, checks 4 (R9, R19) and 5 (R10-R12, I3) for analysis/matrix.py. The fixtures are R's
outputs (analysis/tests/fixtures/wilcox_r.json); the expected values of the hand-made sets come from helpers written from the
record (matrix_builders.py), never from the module."""
from __future__ import annotations

from fractions import Fraction
from math import exp, log

import pytest

import matrix_builders as B
import matrix_data as D
from matrix_builders import M, Table, repo, template_repo  # noqa: F401  (fixtures)

LEVELS = (0.95, 0.9875)


def as_interval(M, pairs, level):
    iv = M.tokens(pairs, level)
    assert isinstance(iv, M.Interval), f"tokens(<{len(pairs)} pairs>, {level}) returned {iv!r}, not an Interval"
    return iv


def fixture_id(s: dict) -> str:
    return f"{s['id']}-{s['case'].replace(' ', '_')}-{s['level']}-m{len(s['pairs'])}"


# ------------------------------------------------------------------------------------------ check 4: R9, R19

@pytest.mark.parametrize("fx", B.WILCOX_SETS, ids=fixture_id)
def test_matrix_04_r19_tokens_against_r_wilcox_test(M, fx):
    pairs = [tuple(p) for p in fx["pairs"]]
    level = fx["level"]
    iv = as_interval(M, pairs, level)
    assert iv.kind == fx["kind"]
    r = {k: float(v) for k, v in fx["r"].items()}
    walsh_median = float(fx["walsh_median"])
    if fx["kind"] == "exact":
        assert iv.estimate == pytest.approx(r["estimate"], abs=D.TOL_EXACT)
        assert iv.lower == pytest.approx(r["lower"], abs=D.TOL_EXACT)
        assert iv.upper == pytest.approx(r["upper"], abs=D.TOL_EXACT)
        big_m = len(pairs) * (len(pairs) + 1) // 2
        k = B.k_ref(len(pairs), level)
        assert (iv.lower_rank, iv.upper_rank) == (k, big_m - k + 1)
    else:
        assert abs(iv.lower - r["lower"]) <= D.TOL_NORMAL, (iv.lower, r["lower"])
        assert abs(iv.upper - r["upper"]) <= D.TOL_NORMAL, (iv.upper, r["upper"])
        assert abs(iv.estimate - walsh_median) <= D.TOL_ESTIMATE, (iv.estimate, walsh_median)
    # the fixture's differences are the reference's, and the limits are Walsh averages at the ranks given
    assert [float(x) for x in fx["d"]] == pytest.approx([B.ref_d(f, s) for f, s in pairs], abs=1e-15)
    assert isinstance(iv.lower_rank, int) and isinstance(iv.upper_rank, int)
    assert B.rank_consistency(pairs, iv.lower, iv.upper, iv.lower_rank, iv.upper_rank) == ""
    assert iv.estimate == pytest.approx(walsh_median, abs=D.TOL_ESTIMATE)


@pytest.mark.parametrize("fx", B.WILCOX_SETS, ids=fixture_id)
def test_matrix_04_r19_a_cell_of_cells_csv_end_to_end(M, tmp_path, fx):
    pairs = [tuple(p) for p in fx["pairs"]]
    level = fx["level"]
    first, second = ("C", "B-hook") if level == D.LEVEL_CONFIRMATORY else ("C", "A")
    t = Table().tokens_pairs(first, second, pairs)
    c = B.produce(M, tmp_path, t).cell((first, second), D.TOKENS)
    assert c["level"] == str(level) and c["m"] == str(len(pairs)) and c["n_cause"] == ""
    assert c["kind"] == fx["kind"]
    r = {k: float(v) for k, v in fx["r"].items()}
    est, lo, hi = float(c["estimate"]), float(c["lower"]), float(c["upper"])
    if fx["kind"] == "exact":
        assert (est, lo, hi) == pytest.approx((r["estimate"], r["lower"], r["upper"]), abs=D.TOL_EXACT)
        big_m = len(pairs) * (len(pairs) + 1) // 2
        k = B.k_ref(len(pairs), level)
        assert (c["lower_rank"], c["upper_rank"]) == (str(k), str(big_m - k + 1))
    else:
        assert abs(lo - r["lower"]) <= D.TOL_NORMAL and abs(hi - r["upper"]) <= D.TOL_NORMAL
        assert abs(est - float(fx["walsh_median"])) <= D.TOL_ESTIMATE
        assert B.rank_consistency(pairs, lo, hi, int(c["lower_rank"]), int(c["upper_rank"])) == ""
    for field, value in (("estimate_ratio", est), ("lower_ratio", lo), ("upper_ratio", hi)):
        assert float(c[field]) == pytest.approx(exp(value), rel=1e-12), field
    for field in ("estimate", "lower", "upper", "estimate_ratio", "lower_ratio", "upper_ratio"):
        assert format(float(c[field]), ".17g") == c[field], f"{field} is not written as format(x, '.17g'): {c[field]}"
    for field in ("a", "b", "c", "d", "first_count", "second_count", "first_without_receipt"):
        assert c[field] == "", field


@pytest.mark.parametrize("level", LEVELS)
def test_matrix_04_signrank_k_against_qsignrank_for_m_from_1_to_20(M, level):
    got = {m: M.signrank_k(m, level) for m in range(1, 21)}
    assert all(type(v) is int for v in got.values()), got
    assert got == {m: B.k_ref(m, level) for m in range(1, 21)}


FLOOR = [(m, level) for level in LEVELS for m in range(1, 21) if B.QSIGNRANK[(m, level)] == 0]


@pytest.mark.parametrize("m,level", FLOOR)
def test_matrix_04_signrank_k_is_1_where_qsignrank_is_0(M, m, level):
    k = M.signrank_k(m, level)
    assert type(k) is int, f"signrank_k({m}, {level}) returned {k!r}"
    assert k == 1


@pytest.mark.parametrize("m", [16, 17, 18, 19, 20])
def test_matrix_04_the_median_of_the_walsh_averages_with_M_odd_and_even(M, m):
    # d_k = ln(1 + k/10 + k²/1000) for k = 1..m, no zero and no tie, and Walsh averages that are not symmetric: the middle value
    # (M = m(m + 1)/2 odd, m = 17, 18), or the two middle ones and their mean (M even, m = 16, 19, 20), differ from each other
    # and from the mean of all the averages by more than 1e-6, so another statistic fails the 1e-12 below
    pairs = [(10000 + 1000 * k + 10 * k * k, 10000) for k in range(1, m + 1)]
    w = B.walsh(B.ref_d(f, s) for f, s in pairs)
    big_m, mid = len(w), len(w) // 2
    mean_all = sum(w) / big_m
    if big_m % 2:
        want = w[mid]
    else:
        want = (w[mid - 1] + w[mid]) / 2
        assert w[mid] - w[mid - 1] > 1e-6
    assert abs(want - mean_all) > 1e-6
    iv = as_interval(M, pairs, 0.95)
    assert iv.kind == "exact"
    assert iv.estimate == pytest.approx(want, abs=1e-12)
    ref = B.ref_tokens_exact(pairs, 0.95)
    assert (iv.lower, iv.upper) == pytest.approx((ref["lower"], ref["upper"]), abs=1e-12)
    assert (iv.lower_rank, iv.upper_rank) == (ref["lower_rank"], ref["upper_rank"])


def test_matrix_04_log_difference_takes_the_ratio_in_lowest_terms(M):
    v = M.log_difference(1200, 1000)
    assert isinstance(v, float), f"log_difference(1200, 1000) returned {v!r}, not a float"
    assert v == pytest.approx(log(6) - log(5), abs=1e-15)
    assert v == M.log_difference(600, 500) == M.log_difference(6, 5) == M.log_difference(3000, 2500)
    assert M.log_difference(1000, 1200) == M.log_difference(500, 600) == -v
    assert M.log_difference(1000, 1000) == 0.0 == M.log_difference(7, 7)


SPECIAL = {
    "two different ratios": ([(1200, 1000), (1201, 1000)], "exact"),
    "1200/1000 and 600/500: equal fractions, a tie": ([(1200, 1000), (600, 500)], "normal"),
    "3000/2000 and 600/400: equal in lowest terms, a tie": ([(3000, 2000), (600, 400)], "normal"),
    "1200/1000 and 1000/1200: inverse fractions, a tie": ([(1200, 1000), (1000, 1200)], "normal"),
    "equal counts: a zero": ([(1000, 1000), (1200, 1000)], "normal"),
    "two zeros": ([(1000, 1000), (777, 777)], "normal"),
}


@pytest.mark.parametrize("level", LEVELS)
@pytest.mark.parametrize("name", list(SPECIAL))
def test_matrix_04_zeros_and_ties_are_decided_on_the_fractions(M, name, level):
    special, kind = SPECIAL[name]
    pairs = B.FILLER_PAIRS + special
    assert B.ref_kind(pairs) == kind, "the set was built to be " + kind
    iv = as_interval(M, pairs, level)
    assert iv.kind == kind
    w = B.walsh(B.ref_d(f, s) for f, s in pairs)
    assert iv.estimate == pytest.approx(B.median(w), abs=1e-12)
    assert B.rank_consistency(pairs, iv.lower, iv.upper, iv.lower_rank, iv.upper_rank) == ""
    assert iv.lower <= iv.estimate <= iv.upper


@pytest.mark.parametrize("name", list(SPECIAL))
def test_matrix_04_the_kind_reaches_cells_csv(M, tmp_path, name):
    special, kind = SPECIAL[name]
    pairs = B.FILLER_PAIRS + special
    c = B.produce(M, tmp_path, Table().tokens_pairs("C", "A", pairs)).cell(("C", "A"), D.TOKENS)
    assert c["kind"] == kind and c["m"] == "16"


# ------------------------------------------------------------------------------------------ check 5: R10-R12, I3

def at(delta: float, k: float, off: float = 0.0) -> float:
    return k * delta + off


# (lower in units of Δ, offset, upper in units of Δ, offset, letter): the letter at each edge and 1e-12 either side
E = D.EDGE
EDGE_CASES = {
    "A above": (1.2, 0, 2.0, 0, "A"), "A below": (-2.0, 0, -1.2, 0, "A"),
    "B crossing the upper edge": (0.2, 0, 1.5, 0, "B"), "B crossing the lower edge": (-1.5, 0, -0.2, 0, "B"),
    "C inside, positive": (0.1, 0, 0.8, 0, "C"), "C inside, negative": (-0.8, 0, -0.1, 0, "C"),
    "D inside, centred": (-0.5, 0, 0.5, 0, "D"), "D inside, uneven": (-0.9, 0, 0.2, 0, "D"),
    "E beyond the upper edge": (-0.5, 0, 1.5, 0, "E"), "E beyond the lower edge": (-1.5, 0, 0.5, 0, "E"),
    "E beyond both": (-1.5, 0, 1.5, 0, "E"),
    "lower = 0, inside": (0, 0, 0.5, 0, "D"), "upper = 0, inside": (-0.5, 0, 0, 0, "D"),
    "lower = upper = 0": (0, 0, 0, 0, "D"),
    "lower = 0, beyond": (0, 0, 1.5, 0, "E"), "upper = 0, beyond": (-1.5, 0, 0, 0, "E"),
    "lower = −Δ, includes 0": (-1, 0, 0.5, 0, "E"), "upper = +Δ, includes 0": (-0.5, 0, 1, 0, "E"),
    "lower = −Δ, upper = +Δ": (-1, 0, 1, 0, "E"),
    "upper = +Δ, excludes 0": (0.2, 0, 1, 0, "B"), "lower = −Δ, excludes 0": (-1, 0, -0.2, 0, "B"),
    "lower = +Δ": (1, 0, 1.5, 0, "B"), "upper = −Δ": (-1.5, 0, -1, 0, "B"),
    "lower = upper = +Δ": (1, 0, 1, 0, "B"), "lower = upper = −Δ": (-1, 0, -1, 0, "B"),
    "lower 1e-12 inside −Δ, includes 0": (-1, E, 0.5, 0, "D"), "upper 1e-12 inside +Δ, includes 0": (-0.5, 0, 1, -E, "D"),
    "lower 1e-12 inside −Δ, upper inside": (-1, E, 1, -E, "D"),
    "upper 1e-12 inside +Δ, excludes 0": (0.2, 0, 1, -E, "C"), "lower 1e-12 inside −Δ, excludes 0": (-1, E, -0.2, 0, "C"),
    "lower 1e-12 outside −Δ, includes 0": (-1, -E, 0.5, 0, "E"), "upper 1e-12 outside +Δ, includes 0": (-0.5, 0, 1, E, "E"),
    "upper 1e-12 outside +Δ, excludes 0": (0.2, 0, 1, E, "B"), "lower 1e-12 outside −Δ, excludes 0": (-1, -E, -0.2, 0, "B"),
    "lower 1e-12 outside +Δ": (1, E, 1.5, 0, "A"), "upper 1e-12 outside −Δ": (-1.5, 0, -1, -E, "A"),
    "lower 1e-12 above 0": (0, E, 0.5, 0, "C"), "upper 1e-12 below 0": (-0.5, 0, 0, -E, "C"),
    "lower 1e-12 below 0": (0, -E, 0.5, 0, "D"), "upper 1e-12 above 0": (-0.5, 0, 0, E, "D"),
}


@pytest.mark.parametrize("delta", [D.DELTA_PROPORTION, log(D.DELTA_TOKENS_RATIO)], ids=["delta 0.31", "delta ln 1.2"])
@pytest.mark.parametrize("name", list(EDGE_CASES))
def test_matrix_05_the_letter_at_each_edge_and_1e_12_either_side(M, name, delta):
    lo_k, lo_off, hi_k, hi_off, want = EDGE_CASES[name]
    lower, upper = at(delta, lo_k, lo_off), at(delta, hi_k, hi_off)
    got = M.letter(lower, upper, delta)
    assert isinstance(got, str), f"letter({lower!r}, {upper!r}, {delta!r}) returned {got!r}"
    assert got == want


# endpoints that round onto Δ = 0.31 or onto 0 at two decimals; the letter goes by the value, not by the print
ROUND_CASES = {
    "upper 0.3149 rounds to 0.31, crosses": (0.1, 0.3149, "B"), "upper 0.3051 rounds to 0.31, inside": (0.1, 0.3051, "C"),
    "lower 0.3051 rounds to 0.31, below Δ": (0.3051, 0.5, "B"), "lower 0.3149 rounds to 0.31, above Δ": (0.3149, 0.5, "A"),
    "lower −0.3149 excludes 0, crosses": (-0.3149, -0.1, "B"), "lower −0.3051 excludes 0, inside": (-0.3051, -0.1, "C"),
    "upper −0.3051 crosses": (-0.5, -0.3051, "B"), "upper −0.3149 outside": (-0.5, -0.3149, "A"),
    "−0.3051 and 0.1, includes 0, inside": (-0.3051, 0.1, "D"), "−0.3149 and 0.1, includes 0, beyond": (-0.3149, 0.1, "E"),
    "−0.1 and 0.3051, inside": (-0.1, 0.3051, "D"), "−0.1 and 0.3149, beyond": (-0.1, 0.3149, "E"),
    "lower 0.004 rounds to 0.00, excludes 0": (0.004, 0.2, "C"), "lower −0.004 rounds to 0.00, includes 0": (-0.004, 0.2, "D"),
    "upper 0.004, includes 0": (-0.2, 0.004, "D"), "upper −0.004, excludes 0": (-0.2, -0.004, "C"),
    "±0.004": (-0.004, 0.004, "D"), "0 and 0.004": (0.0, 0.004, "D"),
}


@pytest.mark.parametrize("name", list(ROUND_CASES))
def test_matrix_05_an_endpoint_that_rounds_onto_delta_or_0_is_decided_unrounded(M, name):
    lower, upper, want = ROUND_CASES[name]
    got = M.letter(lower, upper, D.DELTA_PROPORTION)
    assert isinstance(got, str), f"letter({lower!r}, {upper!r}, 0.31) returned {got!r}"
    assert got == want


@pytest.mark.parametrize("letter", ["A", "B", "C", "D", "E"])
def test_matrix_05_every_letter_is_given_by_the_function(M, letter):
    cases = {n: v for n, v in EDGE_CASES.items() if v[4] == letter}
    assert cases, letter
    got = {n: M.letter(at(0.31, v[0], v[1]), at(0.31, v[2], v[3]), 0.31) for n, v in cases.items()}
    assert all(isinstance(g, str) for g in got.values()), got
    assert set(got.values()) == {letter}, got


def single(first, second, column, table):
    t = B.single_cell_table(first, second, column, *table)
    return t


def cell_of(M, tmp_path, first, second, column, table):
    return B.produce(M, tmp_path, single(first, second, column, table)).cell((first, second), column)


@pytest.mark.parametrize("sign", ["+", D.MINUS])
@pytest.mark.parametrize("letter", ["A", "B", "D", "E"])
@pytest.mark.parametrize("confirmatory", [False, True], ids=["exploratory", "confirmatory"])
def test_matrix_05_each_letter_with_its_sign_and_its_case(M, tmp_path, letter, sign, confirmatory):
    if confirmatory:
        first, second, column, level = "B-hook", "A", "strict_compliance", 0.9875          # H1
    else:
        first, second, column, level = "C", "A", "channel_use", 0.95
    table = B.mirrored(B.PROPORTION_LETTERS[level][letter], "+" if sign == "+" else "−")
    kind, theta, lo, hi = B.ref_paired(*table, level)
    assert B.ref_letter(lo, hi, 0.31) == letter, "the table was built to give this letter"
    c = cell_of(M, tmp_path, first, second, column, table)
    assert c["letter"] == letter and c["sign"] == sign
    assert c["text"] == (letter if confirmatory else letter.lower()) + sign
    assert c["confirmatory"] == ("true" if confirmatory else "false") and c["level"] == str(level)
    assert c["reading"] == D.READINGS[letter]


@pytest.mark.parametrize("sign", ["+", D.MINUS])
@pytest.mark.parametrize("confirmatory", [False, True], ids=["exploratory", "confirmatory"])
def test_matrix_05_letter_c_through_tokens(M, tmp_path, sign, confirmatory):
    pairs = B.TOKENS_C[sign]
    if confirmatory:
        first, second, level = "C", "B-hook", 0.9875                                           # H3
    else:
        first, second, level = "C", "A", 0.95
    r = B.ref_tokens_exact(pairs, level)
    assert B.ref_letter(r["lower"], r["upper"], B.LOG_DELTA_TOKENS) == "C" and B.sign_of(r["estimate"]) == sign
    c = B.produce(M, tmp_path, Table().tokens_pairs(first, second, pairs)).cell((first, second), D.TOKENS)
    assert c["letter"] == "C" and c["sign"] == sign
    assert c["text"] == ("C" if confirmatory else "c") + sign
    assert c["reading"] == D.READINGS["C"]


@pytest.mark.parametrize("letter", ["D", "E"])
@pytest.mark.parametrize("confirmatory", [False, True], ids=["exploratory", "confirmatory"])
def test_matrix_05_an_estimate_of_exactly_0_has_no_sign(M, tmp_path, letter, confirmatory):
    if confirmatory:
        first, second, column, level = "C", "A", "displacement", 0.9875                         # H2
    else:
        first, second, column, level = "B-md", "B-hook", "test_quality", 0.95
    table = B.PROPORTION_GREYS[level][letter]
    c = cell_of(M, tmp_path, first, second, column, table)
    assert c["letter"] == letter and c["sign"] == ""
    assert float(c["estimate"]) == 0.0
    assert c["text"] == (letter if confirmatory else letter.lower())


@pytest.mark.parametrize("confirmatory", [False, True], ids=["exploratory", "confirmatory"])
def test_matrix_05_n_and_n(M, tmp_path, confirmatory):
    first, second, column = ("B-hook", "A", "strict_compliance") if confirmatory else ("B-md", "A", "channel_use")
    t = Table().invalid("A", range(1, 7))                                     # 14 valid runs of A: N
    c = B.produce(M, tmp_path, t).cell((first, second), column)
    assert (c["letter"], c["sign"], c["text"]) == ("N", "", "N" if confirmatory else "n")
    assert c["reading"] == D.READINGS["N"]


def test_matrix_05_a_tiny_estimate_keeps_its_sign_and_its_letter_though_it_prints_as_nothing(M, tmp_path):
    r = B.ref_tokens_exact(B.TOKENS_TINY, 0.95)
    assert B.ref_letter(r["lower"], r["upper"], B.LOG_DELTA_TOKENS) == "C" and 0 < exp(r["estimate"]) - 1 < 0.005
    c = B.produce(M, tmp_path, Table().tokens_pairs("C", "A", B.TOKENS_TINY)).cell(("C", "A"), D.TOKENS)
    assert (c["letter"], c["sign"], c["text"]) == ("C", "+", "c+")
    assert 0 < float(c["estimate"]) < 0.005
    assert float(c["lower"]) > 0          # the interval excludes 0 by a margin that two decimals would round away


# ---- tokens on the edge, decided on the products of R9's fractions (R10, R11; second cycle, item 5 of the phase 2 review)

def walsh_products(pairs) -> list[Fraction]:
    r = [Fraction(f, s) for f, s in pairs]                    # p/q in lowest terms, as R9
    return sorted(r[i] * r[j] for i in range(len(r)) for j in range(i, len(r)))


ON_EDGE = {
    "lower limit on +Δ, its double above": (B.TOKENS_LOWER_ON_EDGE, "lower", "+", "A"),
    "upper limit on −Δ, its double below": (B.inverted(B.TOKENS_LOWER_ON_EDGE), "upper", D.MINUS, "A"),
    "upper limit on +Δ, its double below": (B.TOKENS_UPPER_ON_EDGE, "upper", "+", "C"),
    "lower limit on −Δ, its double above": (B.inverted(B.TOKENS_UPPER_ON_EDGE), "lower", D.MINUS, "C"),
}


@pytest.mark.parametrize("name", list(ON_EDGE))
def test_matrix_05_tokens_a_limit_whose_product_is_exactly_on_the_edge_touches_it(M, tmp_path, name):
    pairs, which, sign, by_doubles = ON_EDGE[name]
    products = walsh_products(pairs)
    k = B.k_ref(len(pairs), 0.95)
    rank = k if which == "lower" else len(products) - k + 1
    assert products[rank - 1] == (Fraction(36, 25) if sign == "+" else Fraction(25, 36)), "the limit's product is the edge"
    ref = B.ref_tokens_exact(pairs, 0.95)
    assert B.ref_letter(ref["lower"], ref["upper"], B.LOG_DELTA_TOKENS) == by_doubles, "the doubles give another letter"
    c = B.produce(M, tmp_path, Table().tokens_pairs("C", "A", pairs)).cell(("C", "A"), D.TOKENS)
    assert (c["letter"], c["sign"], c["text"]) == ("B", sign, "b" + sign)
    assert c["reading"] == D.READINGS["B"]
    assert c[which] == format((1 if sign == "+" else -1) * B.LOG_DELTA_TOKENS, ".17g"), "written as ±Δ"


@pytest.mark.parametrize("inverted", [False, True], ids=["as built", "inverted"])
def test_matrix_05_tokens_an_estimate_whose_product_is_exactly_1_has_no_sign_and_is_written_0(M, tmp_path, inverted):
    pairs = B.inverted(B.TOKENS_ZERO_ESTIMATE) if inverted else B.TOKENS_ZERO_ESTIMATE
    products = walsh_products(pairs)
    mid = len(products) // 2
    assert len(products) % 2 == 0 and products[mid - 1] * products[mid] == 1 and products[mid] != 1
    ref = B.ref_tokens_exact(pairs, 0.95)
    assert ref["estimate"] != 0, "the doubles leave a sign"
    assert B.ref_letter(ref["lower"], ref["upper"], B.LOG_DELTA_TOKENS) == "E"
    c = B.produce(M, tmp_path, Table().tokens_pairs("C", "A", pairs)).cell(("C", "A"), D.TOKENS)
    assert (c["letter"], c["sign"], c["text"]) == ("E", "", "e")
    assert (c["estimate"], c["estimate_ratio"]) == ("0", "1")
