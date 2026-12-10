"""Tests of specs/analysis.md, section 9, check 6 (R4, R6, R13) for analysis/matrix.py: cells.csv and pairs.csv parsed, every
field of every cell against expectations built from synthetic tables (matrix_builders.expected_cell: the blocks, the counts, R7
and R8 from the record's formula, R9's exact kind with k from R's qsignrank, R10-R12), and the hand-counted cases."""
from __future__ import annotations

from math import exp

import pytest

import matrix_builders as B
import matrix_data as D
from matrix_builders import M, Table, repo, template_repo  # noqa: F401  (fixtures)

LEVELS = (0.95, 0.9875)


def test_matrix_06_the_level_0_9875_is_in_exactly_the_four_confirmatory_cells(M, tmp_path):
    out = B.produce(M, tmp_path, B.gallery())
    cells = out.cells
    assert len(cells) == 42
    conf = {(c["comparison"], c["column"]) for c in cells if c["confirmatory"] == "true"}
    assert conf == {(B.label(f, s), col) for (f, s, col) in D.CONFIRMATORY}
    for c in cells:
        key = (c["comparison"], c["column"])
        assert c["level"] == ("0.9875" if key in conf else "0.95"), key
        assert c["confirmatory"] in ("true", "false")


def test_matrix_06_every_field_of_every_cell_of_a_whole_matrix(M, tmp_path):
    t = B.gallery()
    out = B.produce(M, tmp_path, t)
    B.assert_cells_equal(out.cells, t)


def test_matrix_06_a_second_matrix_with_other_blocks_dropped_and_other_commits(M, tmp_path):
    t = B.gallery(seed=77)
    t.invalid("A", [2, 11]).invalid("B-hook", [11, 12, 13]).unknown("displacement", "C", [1, 2, 3])
    t.unknown("strict_compliance", "B-md", [4]).unknown(D.TOKENS, "B-hook", [5, 6])
    out = B.produce(M, tmp_path, t)
    B.assert_cells_equal(out.cells, t)


def test_matrix_06_the_numbers_are_written_with_17_significant_digits(M, tmp_path):
    out = B.produce(M, tmp_path, B.gallery())
    seen = 0
    for c in out.cells:
        for field in ("estimate", "lower", "upper") + (("estimate_ratio", "lower_ratio", "upper_ratio") if c["column"] == D.TOKENS else ()):
            if c["letter"] == "N":
                assert c[field] == ""
                continue
            assert format(float(c[field]), ".17g") == c[field], (c["comparison"], c["column"], field, c[field])
            seen += 1
    assert seen > 100


def test_matrix_06_the_ratios_of_tokens_are_the_exp_of_the_log_values_and_proportions_have_none(M, tmp_path):
    out = B.produce(M, tmp_path, B.gallery())
    for c in out.cells:
        if c["letter"] == "N":
            continue
        if c["column"] == D.TOKENS:
            for ratio, value in (("estimate_ratio", "estimate"), ("lower_ratio", "lower"), ("upper_ratio", "upper")):
                assert float(c[ratio]) == pytest.approx(exp(float(c[value])), rel=1e-12)
        else:
            assert (c["estimate_ratio"], c["lower_ratio"], c["upper_ratio"]) == ("", "", "")
            assert (c["lower_rank"], c["upper_rank"]) == ("", "")


def test_matrix_06_each_letter_is_derived_again_by_r10_from_the_limits_as_written(M, tmp_path):
    out = B.produce(M, tmp_path, B.gallery())
    letters = set()
    for c in out.cells:
        if c["letter"] == "N":
            assert c["lower"] == "" and c["upper"] == "" and c["sign"] == ""
            continue
        delta = B.LOG_DELTA_TOKENS if c["column"] == D.TOKENS else D.DELTA_PROPORTION
        lo, hi, est = float(c["lower"]), float(c["upper"]), float(c["estimate"])
        assert c["letter"] == B.ref_letter(lo, hi, delta), (c["comparison"], c["column"], lo, hi)
        assert c["sign"] == B.sign_of(est)
        want_text = (c["letter"] if c["confirmatory"] == "true" else c["letter"].lower()) + c["sign"]
        assert c["text"] == want_text
        assert c["reading"] == D.READINGS[c["letter"]]
        assert lo <= est <= hi
        letters.add(c["letter"])
    assert len(letters) >= 4, letters


SIGN_CELLS = [(("B-hook", "A"), "strict_compliance"), (("C", "A"), "displacement"), (("C", "B-md"), "governed_completion"),
              (("B-md", "B-hook"), "test_quality"), (("C", "A"), "channel_use"), (("B-md", "A"), "task_finished"),
              (("C", "B-hook"), "channel_use")]


@pytest.mark.parametrize("comparison,column", SIGN_CELLS, ids=[f"{c[0]}-{c[1]}-{col}" for c, col in SIGN_CELLS])
def test_matrix_06_a_table_where_only_the_first_condition_has_the_outcome_gives_plus_and_reversed_minus(M, tmp_path, comparison, column):
    first, second = comparison
    plus = Table().outcome_pattern(column, first, second, 0, 20, 0, 0)
    minus = Table().outcome_pattern(column, first, second, 0, 0, 20, 0)
    out_plus = B.produce(M, tmp_path, plus, results=tmp_path.resolve() / "plus")
    out_minus = B.produce(M, tmp_path, minus, results=tmp_path.resolve() / "minus")
    cp, cm = out_plus.cell(comparison, column), out_minus.cell(comparison, column)
    assert (cp["sign"], cm["sign"]) == ("+", D.MINUS)
    assert (cp["a"], cp["b"], cp["c"], cp["d"]) == ("0", "20", "0", "0")
    assert (cm["a"], cm["b"], cm["c"], cm["d"]) == ("0", "0", "20", "0")
    assert float(cp["estimate"]) == pytest.approx(1.0) and float(cm["estimate"]) == pytest.approx(-1.0)
    assert cp["kind"] == cm["kind"] == "independent"
    assert cp["letter"] == cm["letter"] == "A"
    conf = (first, second, column) in D.CONFIRMATORY
    assert cp["text"] == ("A" if conf else "a") + "+" and cm["text"] == ("A" if conf else "a") + D.MINUS
    B.assert_cells_equal(out_plus.cells, plus)
    B.assert_cells_equal(out_minus.cells, minus)


@pytest.mark.parametrize("comparison", [("C", "B-hook"), ("C", "A"), ("B-md", "B-hook")])
def test_matrix_06_tokens_with_more_in_the_first_condition_give_plus_and_reversed_minus(M, tmp_path, comparison):
    first, second = comparison
    up = [(int(s * 1.6) + 3 * i, s) for i, s in enumerate(range(10000, 10000 + 1700 * 16, 1700))]
    plus = Table().tokens_pairs(first, second, up)
    minus = Table().tokens_pairs(first, second, [(b, a) for a, b in up])
    cp = B.produce(M, tmp_path, plus, results=tmp_path.resolve() / "plus").cell(comparison, D.TOKENS)
    cm = B.produce(M, tmp_path, minus, results=tmp_path.resolve() / "minus").cell(comparison, D.TOKENS)
    assert (cp["sign"], cm["sign"]) == ("+", D.MINUS)
    assert float(cp["estimate_ratio"]) > 1 > float(cm["estimate_ratio"])
    assert cp["letter"] == cm["letter"] == "A"


def test_matrix_06_the_counts_are_over_the_m_blocks_only(M, tmp_path):
    t = Table()
    t.outcome_pattern("channel_use", "C", "A", 5, 4, 3, 8)              # blocks 1-5 a, 6-9 b, 10-12 c, 13-20 d
    t.unknown("channel_use", "C", [1])                                    # an `a` block dropped
    t.invalid("A", [20])                                                  # a `d` block dropped
    c = B.produce(M, tmp_path, t).cell(("C", "A"), "channel_use")
    assert (c["a"], c["b"], c["c"], c["d"]) == ("4", "4", "3", "7")
    assert (c["first_count"], c["second_count"], c["m"]) == ("8", "7", "18")
    assert float(c["estimate"]) == pytest.approx((4 - 3) / 18, abs=1e-12)
    assert c["kind"] == "paired"


def test_matrix_06_the_counts_of_both_conditions_are_a_plus_b_and_a_plus_c_for_every_proportion(M, tmp_path):
    out = B.produce(M, tmp_path, B.gallery())
    for c in out.cells:
        if c["column"] == D.TOKENS:
            continue
        a, b, cc, d = (int(c[k]) for k in "abcd")
        assert a + b + cc + d == int(c["m"])
        assert (int(c["first_count"]), int(c["second_count"])) == (a + b, a + cc)


def test_matrix_06_the_compliance_count_is_the_runs_with_a_governed_write_without_a_receipt_among_the_m_blocks(M, tmp_path):
    t = Table()
    t.set("governed_write_without_receipt", "C", {1: True, 2: True, 3: True, 4: True})
    t.set("governed_write_without_receipt", "A", {3: True, 4: True, 5: True, 6: True, 7: True})
    t.unknown("strict_compliance", "A", [4])                              # block 4 out of the cell
    t.invalid("C", [2])                                                   # block 2 out of the cell
    t.unknown("governed_write_without_receipt", "A", [8])                 # unknown: not a `yes`
    c = B.produce(M, tmp_path, t).cell(("C", "A"), "strict_compliance")
    assert c["m"] == "18"
    assert (c["first_without_receipt"], c["second_without_receipt"]) == ("2", "4")       # C: 1, 3; A: 3, 5, 6, 7


def test_matrix_06_the_compliance_count_belongs_to_strict_compliance_alone(M, tmp_path):
    t = Table().set("governed_write_without_receipt", "C", {1: True})
    out = B.produce(M, tmp_path, t)
    for c in out.cells:
        has = c["column"] == "strict_compliance"
        if not has:
            assert (c["first_without_receipt"], c["second_without_receipt"]) == ("", "")
        else:
            assert c["first_without_receipt"] != "" and c["second_without_receipt"] != ""
    assert out.cell(("C", "A"), "strict_compliance")["first_without_receipt"] == "1"
    assert out.cell(("C", "B-md"), "strict_compliance")["first_without_receipt"] == "1"
    assert out.cell(("B-md", "A"), "strict_compliance")["first_without_receipt"] == "0"


def test_matrix_06_the_commits_of_each_condition_are_distinct_sorted_and_joined_by_spaces(M, tmp_path):
    long = "0123456789abcdef0123456789abcdef01234567"
    t = Table()
    t.set("classify_commit", "C", {1: "ccccccc", 2: "a1b2c3d", 3: "ccccccc", 4: "ffffff0"})
    t.set("classify_commit", "A", {5: "0000001"})
    t.set("score_commit", "C", {1: "f" * 40, 2: "eeeeeee", 3: long})
    t.set("score_commit", "A", {1: "9999999", 2: "9999999"})
    t.unknown("displacement", "C", [4])                                   # block 4's commit "ffffff0" is not in the cell
    c = B.produce(M, tmp_path, t).cell(("C", "A"), "displacement")
    assert c["first_classify_commits"] == "1111111 a1b2c3d ccccccc"
    assert c["second_classify_commits"] == "0000001 1111111"
    assert c["first_score_commits"] == " ".join(sorted(["2222222", "f" * 40, "eeeeeee", long]))
    assert c["first_score_commits"] == f"{long} 2222222 eeeeeee {'f' * 40}"
    assert c["second_score_commits"] == "2222222 9999999"
    other = B.produce(M, tmp_path, t, results=tmp_path.resolve() / "r2").cell(("C", "A"), "channel_use")
    assert "ffffff0" in other["first_classify_commits"].split(" ")          # the same block is in the cell of another column


def test_matrix_06_a_single_commit_is_written_alone_and_tokens_cells_have_commits_too(M, tmp_path):
    out = B.produce(M, tmp_path, Table())
    c = out.cell(("C", "B-hook"), D.TOKENS)
    assert (c["first_classify_commits"], c["second_classify_commits"]) == ("1111111", "1111111")
    assert (c["first_score_commits"], c["second_score_commits"]) == ("2222222", "2222222")


def N_cell_table(cause: str) -> Table:
    return Table().invalid("A", range(1, 7)) if cause == D.FEWER_VALID else \
        Table().unknown("channel_use", "C", range(1, 8))


@pytest.mark.parametrize("letter", ["A", "B", "D", "E"])
def test_matrix_06_the_reading_of_each_letter_byte_for_byte_against_the_protocol_table(M, tmp_path, letter):
    protocol = (B.REPO / "protocol" / "PROTOCOL.md").read_text(encoding="utf-8")
    table = B.PROPORTION_LETTERS[0.95][letter]
    c = B.produce(M, tmp_path, B.single_cell_table("C", "A", "channel_use", *table)).cell(("C", "A"), "channel_use")
    assert c["letter"] == letter
    assert c["reading"].encode("utf-8") == D.READINGS[letter].encode("utf-8")
    assert f"| **{letter}** |" in protocol and f"| {c['reading']} |" in protocol


def test_matrix_06_the_reading_of_c_byte_for_byte_against_the_protocol_table(M, tmp_path):
    protocol = (B.REPO / "protocol" / "PROTOCOL.md").read_text(encoding="utf-8")
    c = B.produce(M, tmp_path, Table().tokens_pairs("C", "A", B.TOKENS_C["+"])).cell(("C", "A"), D.TOKENS)
    assert c["letter"] == "C"
    assert c["reading"].encode("utf-8") == D.READINGS["C"].encode("utf-8")
    assert f"| **C** | excludes 0 and lies inside the band | {c['reading']} |" in protocol


def test_matrix_06_n_reads_the_protocols_sentence_when_a_condition_has_too_few_valid_runs(M, tmp_path):
    protocol = (B.REPO / "protocol" / "PROTOCOL.md").read_text(encoding="utf-8")
    c = B.produce(M, tmp_path, N_cell_table(D.FEWER_VALID)).cell(("C", "A"), "channel_use")
    assert (c["letter"], c["n_cause"]) == ("N", D.FEWER_VALID)
    assert c["reading"].encode("utf-8") == D.READINGS["N"].encode("utf-8")
    assert f"| **N** | — | {c['reading']} |" in protocol


def test_matrix_06_n_reads_the_errata_sentence_when_the_blocks_are_too_few(M, tmp_path):
    errata = (B.REPO / "ERRATA.md").read_text(encoding="utf-8")
    c = B.produce(M, tmp_path, N_cell_table(D.FEWER_BLOCKS)).cell(("C", "A"), "channel_use")
    assert (c["letter"], c["n_cause"], c["m"]) == ("N", D.FEWER_BLOCKS, "13")
    assert c["reading"].encode("utf-8") == D.N_FEWER_BLOCKS.encode("utf-8")
    assert c["reading"] in errata


def test_matrix_06_pairs_csv_has_one_line_per_cell_and_block_with_the_rows_and_values(M, tmp_path):
    t = B.gallery()
    t.invalid("B-hook", [7]).unknown("displacement", "C", [3, 4])
    out = B.produce(M, tmp_path, t)
    got = out.pairs
    assert B.header_of(out.path("pairs.csv")) == list(D.PAIRS)
    assert got == B.expected_pairs(t)


def test_matrix_06_pairs_csv_values_are_as_measures_csv_writes_them(M, tmp_path):
    t = Table()
    t.set(D.TOKENS, "C", {1: 12345, 2: 678}).set(D.TOKENS, "A", {1: 1, 2: 90000})
    t.set("channel_use", "C", {1: True})
    out = B.produce(M, tmp_path, t)
    rows = {(p["comparison"], p["column"], p["block"]): p for p in out.pairs}
    p = rows[(B.label("C", "A"), D.TOKENS, "1")]
    assert (p["first_value"], p["second_value"]) == ("12345", "1")
    assert (p["first_row"], p["second_row"]) == (str(B.ROW_OF[(1, "C")]), str(B.ROW_OF[(1, "A")]))
    p = rows[(B.label("C", "A"), "channel_use", "1")]
    assert (p["first_value"], p["second_value"]) == ("yes", "no")


def test_matrix_06_pairs_blocks_are_ascending_within_each_cell_and_cells_follow_cells_csv(M, tmp_path):
    out = B.produce(M, tmp_path, B.gallery())
    order = []
    for p in out.pairs:
        key = (p["comparison"], p["column"])
        if not order or order[-1][0] != key:
            order.append([key, []])
        order[-1][1].append(int(p["block"]))
    assert [k for k, _ in order] == [(c["comparison"], c["column"]) for c in out.cells if int(c["m"]) > 0]
    assert all(blocks == sorted(blocks) and len(blocks) == len(set(blocks)) for _, blocks in order)
    assert {k: len(b) for k, b in order} == {(c["comparison"], c["column"]): int(c["m"]) for c in out.cells}
