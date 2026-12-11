"""Tests of specs/analysis.md, section 9, checks 7 (R14-R16: the drawings parsed) and 8 (I1, I2: nothing else is touched, the same
bytes twice) for analysis/matrix.py. Colour arithmetic and the expected cells come from matrix_builders.py, written from the
record; the palette R16 judges is the one the drawing uses, read back from the SVG."""
from __future__ import annotations

import re
from math import exp, log

import pytest

import matrix_builders as B
import matrix_data as D
from matrix_builders import M, Table, repo, template_repo  # noqa: F401  (fixtures)

SVG = B.SVG
THREE_DECIMALS = re.compile(r"^-?\d+\.\d{3}$")


def children(el):
    return list(el)


def value_text(e: dict) -> str:
    if e["letter"] == "N":
        return f"m = {e['m']}"
    if e["column"] == D.TOKENS:
        return "×" + format(exp(e["estimate"]), ".2f")
    return e["sign"] + format(abs(e["estimate"]), ".2f")


def check_cell_group(g, e: dict) -> None:
    where = f"{e['comparison']} / {e['column']}"
    assert g.get("data-comparison") == e["comparison"] and g.get("data-column") == e["column"], where
    kids = children(g)
    assert [k.tag for k in kids] == [SVG + "rect", SVG + "text", SVG + "text"], where
    rect, label, value = kids
    assert (B.classes(label), B.classes(value)) == (["label"], ["value"]), where
    conf = e["confirmatory"] == "true"
    fill = B.expected_fill(e["letter"], e["sign"])
    assert rect.get("fill") == fill, (where, rect.get("fill"), fill, e["text"])
    assert rect.get("stroke") == D.STROKE, where
    assert rect.get("stroke-dasharray") == (None if conf else D.DASH), (where, "confirmatory" if conf else "exploratory")
    colour = B.expected_text_colour(fill)
    assert (label.get("fill"), value.get("fill")) == (colour, colour), (where, fill)
    assert B.text_of(label) == e["text"], where
    assert B.text_of(value) == value_text(e), where


# ------------------------------------------------------------------------------------------ check 7: R14

def test_matrix_07_each_cell_of_matrix_svg_its_text_value_fill_text_colour_and_border(M, tmp_path):
    t = B.gallery()
    out = B.produce(M, tmp_path, t)
    root = out.svg("matrix.svg")
    assert root.tag == SVG + "svg"
    groups = B.cell_groups(root)
    exp_cells = B.expected_cells(t)
    assert len(groups) == 42
    fills = set()
    for g, e in zip(groups, exp_cells):
        check_cell_group(g, e)
        fills.add(B.expected_fill(e["letter"], e["sign"]))
    assert len(fills) >= 6, fills                      # the drawing was checked on many fills, N and grey included
    assert D.N_FILL in fills and any(f in fills for f in D.GREYS.values())


def test_matrix_07_row_and_column_headers_and_nothing_else_with_their_class(M, tmp_path):
    out = B.produce(M, tmp_path, B.gallery())
    root = out.svg("matrix.svg")
    rows = B.descendants(root, "text", "row-head")
    cols = B.descendants(root, "text", "column-head")
    assert [B.text_of(r) for r in rows] == [B.label(f, s) for f, s in D.COMPARISONS]
    assert [B.text_of(c) for c in cols] == [D.COLUMN_NAMES[c] for c in D.COLUMNS]
    assert sum("row-head" in B.classes(e) for e in root.iter()) == 6
    assert sum("column-head" in B.classes(e) for e in root.iter()) == 7
    assert not [g for g in B.cell_groups(root) if B.descendants(g, "text", "row-head") or B.descendants(g, "text", "column-head")]


def test_matrix_07_the_svg_is_well_formed_xml_in_the_svg_namespace_and_the_same_for_every_cell_order(M, tmp_path):
    out = B.produce(M, tmp_path, B.gallery())
    text = out.text("matrix.svg")
    assert 'xmlns="http://www.w3.org/2000/svg"' in text
    root = out.svg("matrix.svg")
    assert [(g.get("data-comparison"), g.get("data-column")) for g in B.cell_groups(root)] == \
        [(B.label(f, s), c) for f, s in D.COMPARISONS for c in D.COLUMNS]


def designed_table(designs: dict, level: float = 0.95) -> tuple[Table, dict]:
    """The C − A cell of each exploratory column from a paired table; designs: column -> table (a, b, c, d)."""
    t = Table()
    want = {}
    for column, table in designs.items():
        t.outcome_pattern(column, "C", "A", *table)
        _, theta, lo, hi = B.ref_paired(*table, level)
        want[column] = (B.ref_letter(lo, hi, D.DELTA_PROPORTION), B.sign_of(theta))
    return t, want


# The columns that R1's needs tie (governed completion -> strict compliance and task finished; strict compliance -> channel
# use) get nested designs, each one's runs with the outcome among those of the columns it needs: D (block 1) in governed
# completion, E (blocks 1-3) in strict compliance, B (1-6) in channel use, A (1-12) in task finished. So meeting the needs
# changes no designed cell.
DESIGNS = (("governed_completion", "D"), ("strict_compliance", "E"), ("channel_use", "B"), ("task_finished", "A"))


def _fills_of_two_tables(M, tmp_path):
    """Run two tables; return {(sign, letter): fill read from the drawing} and the cells' expectations."""
    observed = {}
    plus, _ = designed_table({**{c: B.PROPORTION_LETTERS[0.95][L] for c, L in DESIGNS},
                              "test_quality": B.PROPORTION_GREYS[0.95]["D"]})
    plus.tokens_pairs("C", "A", B.TOKENS_C["+"])
    minus, _ = designed_table({**{c: B.mirrored(B.PROPORTION_LETTERS[0.95][L], "−") for c, L in DESIGNS},
                               "test_quality": B.PROPORTION_GREYS[0.95]["E"]})
    minus.tokens_pairs("C", "A", B.TOKENS_C["−"])
    results = []
    for i, t in enumerate((plus, minus)):
        out = B.produce(M, tmp_path, t, results=tmp_path.resolve() / f"fills{i}")
        exp_cells = {(e["comparison"], e["column"]): e for e in B.expected_cells(t)}
        root = out.svg("matrix.svg")
        for g in B.cell_groups(root):
            e = exp_cells[(g.get("data-comparison"), g.get("data-column"))]
            if g.get("data-comparison") == "C − A" and e["letter"] != "N":
                results.append((g, e))
                observed[(e["sign"], e["letter"])] = children(g)[0].get("fill")
    return observed, results


def test_matrix_07_every_letter_and_sign_has_its_fill_its_text_colour_and_a_dashed_border(M, tmp_path):
    observed, results = _fills_of_two_tables(M, tmp_path)
    keys = {k for k in observed}
    assert keys == {("+", L) for L in "ABCDE"} | {(D.MINUS, L) for L in "ABCDE"} | {("", "D"), ("", "E")}, keys
    for g, e in results:
        if e["confirmatory"] == "false":
            check_cell_group(g, e)
            assert children(g)[0].get("stroke-dasharray") == D.DASH


@pytest.mark.parametrize("sign", ["+", D.MINUS])
@pytest.mark.parametrize("letter", ["A", "B", "D", "E"])
def test_matrix_07_a_confirmatory_cell_has_a_solid_border_and_the_fill_of_its_letter(M, tmp_path, letter, sign):
    table = B.mirrored(B.PROPORTION_LETTERS[0.9875][letter], "+" if sign == "+" else "−")
    t = B.single_cell_table("C", "A", "displacement", *table)                # H2
    out = B.produce(M, tmp_path, t)
    e = {(x["comparison"], x["column"]): x for x in B.expected_cells(t)}[("C − A", "displacement")]
    assert (e["letter"], e["sign"], e["confirmatory"]) == (letter, sign, "true")
    g = [g for g in B.cell_groups(out.svg("matrix.svg")) if g.get("data-column") == "displacement" and g.get("data-comparison") == "C − A"]
    assert len(g) == 1
    check_cell_group(g[0], e)
    assert children(g[0])[0].get("stroke-dasharray") is None
    assert children(g[0])[0].get("fill") == D.FILLS[sign][letter]


@pytest.mark.parametrize("sign", ["+", D.MINUS])
def test_matrix_07_the_confirmatory_tokens_cell_c_is_solid_and_prints_a_ratio(M, tmp_path, sign):
    t = Table().tokens_pairs("C", "B-hook", B.TOKENS_C[sign])
    out = B.produce(M, tmp_path, t)
    e = {(x["comparison"], x["column"]): x for x in B.expected_cells(t)}[("C − B-hook", D.TOKENS)]
    assert e["text"] == "C" + sign
    g = [g for g in B.cell_groups(out.svg("matrix.svg")) if g.get("data-column") == D.TOKENS and g.get("data-comparison") == "C − B-hook"][0]
    check_cell_group(g, e)
    assert children(g)[0].get("stroke-dasharray") is None
    assert B.text_of(children(g)[2]).startswith("×")


@pytest.mark.parametrize("confirmatory", [False, True], ids=["exploratory", "confirmatory"])
def test_matrix_07_an_n_cell_is_white_with_its_text_and_m(M, tmp_path, confirmatory):
    t = Table().invalid("A", range(1, 9))                                      # 12 valid runs of A
    out = B.produce(M, tmp_path, t)
    first, second, column = ("B-hook", "A", "strict_compliance") if confirmatory else ("B-md", "A", "channel_use")
    e = {(x["comparison"], x["column"]): x for x in B.expected_cells(t)}[(B.label(first, second), column)]
    g = [g for g in B.cell_groups(out.svg("matrix.svg")) if g.get("data-column") == column and g.get("data-comparison") == B.label(first, second)][0]
    check_cell_group(g, e)
    rect, label, value = children(g)
    assert rect.get("fill") == D.N_FILL and B.text_of(label) == ("N" if confirmatory else "n")
    assert B.text_of(value) == "m = 12"
    assert (rect.get("stroke-dasharray") is None) == confirmatory


def test_matrix_07_text_is_white_on_a_fill_whose_lstar_is_below_50_and_black_otherwise(M, tmp_path):
    observed, results = _fills_of_two_tables(M, tmp_path)
    for (sign, letter), fill in observed.items():
        assert fill == B.expected_fill(letter, sign)
    seen = {}
    for g, e in results:
        _, label, value = children(g)
        seen[(e["sign"], e["letter"])] = (label.get("fill"), value.get("fill"))
    for (sign, letter), (lc, vc) in seen.items():
        want = D.TEXT_WHITE if B.lstar(observed[(sign, letter)]) < D.LSTAR_WHITE_BELOW else D.TEXT_BLACK
        assert (lc, vc) == (want, want), (sign, letter)
    assert {c for pair in seen.values() for c in pair} == {D.TEXT_WHITE, D.TEXT_BLACK}


def test_matrix_07_a_tiny_estimate_prints_as_nothing_but_keeps_its_sign_and_its_fill(M, tmp_path):
    t = Table().tokens_pairs("C", "A", B.TOKENS_TINY)
    out = B.produce(M, tmp_path, t)
    e = {(x["comparison"], x["column"]): x for x in B.expected_cells(t)}[("C − A", D.TOKENS)]
    g = [g for g in B.cell_groups(out.svg("matrix.svg")) if g.get("data-column") == D.TOKENS and g.get("data-comparison") == "C − A"][0]
    check_cell_group(g, e)
    _, label, value = children(g)
    assert B.text_of(label) == "c+" and B.text_of(value) == "×1.00"
    assert children(g)[0].get("fill") == D.FILLS["+"]["C"]


def test_matrix_07_a_proportion_prints_its_difference_with_its_sign_and_two_decimals(M, tmp_path):
    t = Table()
    t.outcome_pattern("channel_use", "C", "A", 3, 6, 1, 10)                # θ = 0.25
    t.outcome_pattern("test_quality", "C", "A", 3, 1, 6, 10)               # θ = −0.25
    t.outcome_pattern("task_finished", "C", "A", 5, 3, 3, 9)               # θ = 0
    out = B.produce(M, tmp_path, t)
    texts = {g.get("data-column"): B.text_of(children(g)[2]) for g in B.cell_groups(out.svg("matrix.svg"))
             if g.get("data-comparison") == "C − A"}
    assert texts["channel_use"] == "+0.25"
    assert texts["test_quality"] == D.MINUS + "0.25"
    assert texts["task_finished"] == "0.00"


# ------------------------------------------------------------------------------------------ check 7: R16

def observed_palette(M, tmp_path) -> dict:
    observed, _ = _fills_of_two_tables(M, tmp_path)
    return observed


def test_matrix_07_r16_opposite_hues_of_a_step_differ_by_15_under_each_dichromacy(M, tmp_path):
    palette = observed_palette(M, tmp_path)
    assert {k for k in palette} >= {(s, L) for s in ("+", D.MINUS) for L in "ABCDE"}
    smallest = None
    for cvd in D.CVD_NAMES:
        for L in "ABCDE":
            de = B.delta_e(palette[("+", L)], palette[(D.MINUS, L)], cvd)
            assert de >= D.CVD_MIN_DELTA_E, (cvd, L, de)
            if smallest is None or de < smallest[0]:
                smallest = (de, cvd, L)
    assert smallest[1:] == ("tritanopia", "E")
    assert round(smallest[0]) == D.CVD_SMALLEST, smallest


def test_matrix_07_r16_each_hues_lstar_rises_from_a_to_e_and_the_greys_from_d_to_e(M, tmp_path):
    palette = observed_palette(M, tmp_path)
    for sign in ("+", D.MINUS):
        for cvd in (None, *D.CVD_NAMES):
            stars = [B.lab(palette[(sign, L)], cvd)[0] for L in "ABCDE"]
            assert stars == sorted(stars) and len(set(stars)) == 5, (sign, cvd, stars)
    for cvd in (None, *D.CVD_NAMES):
        assert B.lab(palette[("", "D")], cvd)[0] < B.lab(palette[("", "E")], cvd)[0]


# ------------------------------------------------------------------------------------------ check 7: R15

def parse_tick(column: str, label: str) -> float:
    if column == D.TOKENS:
        assert re.fullmatch(r"×\d+\.\d\d", label), label
        return log(float(label[1:]))
    assert re.fullmatch(r"[+−]?\d+\.\d\d", label), label
    return float(label.replace("−", "-"))


def read_forest(out: B.Out, column: str):
    root = out.svg(D.FOREST.format(column=column))
    return root


def check_forest(root, column: str, exp_cells: list[dict]) -> None:
    assert root.tag == SVG + "svg" and root.get("data-column") == column
    bands = B.descendants(root, "rect", "band")
    zeros = B.descendants(root, "line", "zero")
    assert len(bands) == 1 and len(zeros) == 1, (len(bands), len(zeros))
    delta = B.LOG_DELTA_TOKENS if column == D.TOKENS else D.DELTA_PROPORTION
    band, zero = bands[0], zeros[0]
    assert THREE_DECIMALS.match(band.get("x")), band.get("x")
    xl, xr = float(band.get("x")), float(band.get("x")) + float(band.get("width"))
    x0 = float(zero.get("x1"))
    assert zero.get("x1") == zero.get("x2") and THREE_DECIMALS.match(zero.get("x1"))
    assert xr > xl and xl < x0 < xr
    assert abs((x0 - xl) - (xr - x0)) <= 2.5e-3, "the band is symmetric about 0 on the axis"
    scale = (xr - xl) / (2 * delta)

    def f(v: float) -> float:
        return x0 + scale * v

    rows = B.descendants(root, "g", "row")
    mine = [e for e in exp_cells if e["column"] == column]
    assert [r.get("data-comparison") for r in rows] == [e["comparison"] for e in mine]
    for r, e in zip(rows, mine):
        where = e["comparison"]
        heads, labels = B.descendants(r, "text", "row-head"), B.descendants(r, "text", "label")
        assert [B.text_of(h) for h in heads] == [e["comparison"]] and [B.text_of(x) for x in labels] == [e["text"]], where
        lines, circles, values = (B.descendants(r, "line", "interval"), B.descendants(r, "circle", "estimate"),
                                  B.descendants(r, "text", "value"))
        if e["letter"] == "N":
            assert not lines and not circles, where
            assert [B.text_of(v) for v in values] == [f"m = {e['m']}"], where
            continue
        assert len(lines) == 1 and len(circles) == 1 and not values, where
        x1, x2, cx = lines[0].get("x1"), lines[0].get("x2"), circles[0].get("cx")
        assert all(THREE_DECIMALS.match(v) for v in (x1, x2, cx)), (x1, x2, cx)
        assert float(x1) < float(x2) or e["lower"] == e["upper"]
        assert float(x1) == pytest.approx(f(e["lower"]), abs=0.01), (where, "lower")
        assert float(x2) == pytest.approx(f(e["upper"]), abs=0.01), (where, "upper")
        assert float(cx) == pytest.approx(f(e["estimate"]), abs=0.01), (where, "estimate")
    ticks = B.descendants(root, "text", "tick")
    assert ticks, "the axis has ticks"
    pos = [(parse_tick(column, B.text_of(t)), float(t.get("x"))) for t in ticks]
    for v, x in pos:
        assert abs(x - f(v)) <= 0.05 * (xr - xl), (v, x, f(v))
    ordered = sorted(pos)
    assert [x for _, x in ordered] == sorted(x for _, x in ordered) and len({v for v, _ in pos}) == len(pos)


@pytest.mark.parametrize("column", D.COLUMNS)
def test_matrix_07_each_forest_plot_has_its_band_zero_line_rows_intervals_and_estimates(M, tmp_path, column):
    t = B.gallery()
    out = B.produce(M, tmp_path, t)
    check_forest(read_forest(out, column), column, B.expected_cells(t))


def test_matrix_07_a_forest_row_of_an_n_cell_gives_its_text_and_m_and_no_interval(M, tmp_path):
    t = B.gallery()
    out = B.produce(M, tmp_path, t)
    root = read_forest(out, "governed_completion")
    rows = {r.get("data-comparison"): r for r in B.descendants(root, "g", "row")}
    for comparison in ("B-md − A", "B-md − B-hook", "C − B-md"):
        r = rows[comparison]
        assert [B.text_of(v) for v in B.descendants(r, "text", "value")] == ["m = 14"]
        assert not B.descendants(r, "line", "interval") and not B.descendants(r, "circle", "estimate")
    assert B.text_of(B.descendants(rows["C − B-md"], "text", "label")[0]) == "N"
    assert B.text_of(B.descendants(rows["B-md − A"], "text", "label")[0]) == "n"
    assert B.descendants(rows["C − A"], "line", "interval")


def test_matrix_07_the_forest_of_tokens_is_on_a_log_axis_with_the_band_1_over_1_2_to_1_2(M, tmp_path):
    t = B.gallery()
    out = B.produce(M, tmp_path, t)
    root = read_forest(out, D.TOKENS)
    band = B.descendants(root, "rect", "band")[0]
    zero = B.descendants(root, "line", "zero")[0]
    xl, xr, x0 = float(band.get("x")), float(band.get("x")) + float(band.get("width")), float(zero.get("x1"))
    assert abs((x0 - xl) - (xr - x0)) <= 2.5e-3
    ticks = {B.text_of(t): float(t.get("x")) for t in B.descendants(root, "text", "tick")}
    assert all(label.startswith("×") for label in ticks)
    # on a log axis a ratio and its inverse are the same distance from the ratio 1
    pairs = [(float(k[1:]), x) for k, x in ticks.items()]
    scale = (xr - xl) / (2 * log(1.2))
    for ratio, x in pairs:
        assert x == pytest.approx(x0 + scale * log(ratio), abs=0.05 * (xr - xl))


def test_matrix_07_the_forest_of_proportions_has_signed_ticks(M, tmp_path):
    out = B.produce(M, tmp_path, B.gallery())
    root = read_forest(out, "channel_use")
    labels = [B.text_of(t) for t in B.descendants(root, "text", "tick")]
    assert labels and all(re.fullmatch(r"[+−]?\d+\.\d\d", x) for x in labels)
    assert any(x[0] in ("+", D.MINUS) for x in labels), "differences are signed"


# ------------------------------------------------------------------------------------------ check 8: I1, I2

def new_entries(before: dict, after: dict) -> list[str]:
    return sorted(k for k in after if k not in before)


def test_matrix_08_in_process_only_the_new_folder_is_added_and_the_inputs_are_untouched(M, repo, tmp_path):
    tmp = tmp_path.resolve()
    t = B.gallery()
    measures = t.write(tmp / "measures.csv")
    other = tmp / "results" / "matrix-1234567"
    other.mkdir(parents=True)
    (other / "keep.txt").write_text("an earlier run\n")
    status = B.git(repo, "status", "--porcelain")
    before, head = B.tree_snapshot(tmp), B.head(repo)
    inputs = {p: p.read_bytes() for p in (measures, repo / "protocol" / "schedule.csv", repo / "protocol" / "margin.py",
                                          repo / "analysis" / "matrix.py")}
    folder = M.matrix(measures, tmp / "results", M.Setup(repo=repo))
    out = B.Out(folder)
    after = B.tree_snapshot(tmp)
    prefix = f"results/{folder.name}/"
    added = new_entries(before, after)
    assert added and all(k == prefix or k.startswith(prefix) for k in added), added
    assert sorted(k[len(prefix):] for k in added if k != prefix) == sorted(D.OUTPUT_FILES)
    assert {k: v for k, v in after.items() if k in before} == before, "something that was there changed"
    assert all(p.read_bytes() == data for p, data in inputs.items())
    assert B.git(repo, "status", "--porcelain") == status and B.head(repo) == head
    assert out.folder.is_dir()


def test_matrix_08_an_absent_results_root_is_created_with_its_parents_and_nothing_else(M, tmp_path):
    tmp = tmp_path.resolve()
    measures = Table().write(tmp / "measures.csv")
    before = B.tree_snapshot(tmp)
    folder = M.matrix(measures, tmp / "new" / "deeper" / "results", M.Setup())
    added = new_entries(before, B.tree_snapshot(tmp))
    prefix = f"new/deeper/results/{folder.name}/"
    assert [k for k in added if not k.startswith(prefix)] == ["new/", "new/deeper/", "new/deeper/results/"], added
    assert sorted(k[len(prefix):] for k in added if k.startswith(prefix) and k != prefix) == sorted(D.OUTPUT_FILES)


def test_matrix_08_the_command_line_adds_only_the_new_folder(repo, tmp_path):
    tmp = tmp_path.resolve()
    measures = B.gallery().write(tmp / "measures.csv")
    (tmp / "results" / "earlier").mkdir(parents=True)
    (tmp / "results" / "earlier" / "keep.txt").write_text("kept\n")
    before = B.tree_snapshot(tmp)
    status = B.git(repo, "status", "--porcelain")
    done = B.command_line(repo, measures, tmp / "results")
    assert done.returncode == 0, done.stderr
    after = B.tree_snapshot(tmp)
    prefix = f"results/matrix-{B.short(repo)}/"
    added = new_entries(before, after)
    assert added and all(k == prefix or k.startswith(prefix) for k in added), added
    assert sorted(k[len(prefix):] for k in added if k != prefix) == sorted(D.OUTPUT_FILES)
    assert {k: v for k, v in after.items() if k in before} == before
    assert B.git(repo, "status", "--porcelain") == status


def folder_bytes(folder) -> dict:
    return {p.name: p.read_bytes() for p in sorted(folder.iterdir())}


def test_matrix_08_two_runs_in_separate_processes_with_several_commits_are_byte_identical(repo, tmp_path):
    tmp = tmp_path.resolve()
    t = B.gallery()
    measures = t.write(tmp / "measures.csv")
    folders = []
    for i, seed in enumerate(("0", "1", "4242")):
        done = B.command_line(repo, measures, tmp / f"r{i}", env={"PYTHONHASHSEED": seed})
        assert done.returncode == 0, done.stderr
        folders.append(B.Out(tmp / f"r{i}" / f"matrix-{B.short(repo)}").folder)
    first = folder_bytes(folders[0])
    assert sorted(first) == sorted(D.OUTPUT_FILES)
    cells = B.read_csv(folders[0] / "cells.csv")
    assert any(" " in c["first_classify_commits"] for c in cells), "the set has several commits in a cell"
    for other in folders[1:]:
        got = folder_bytes(other)
        assert got.keys() == first.keys()
        assert [n for n in first if got[n] != first[n]] == []


def test_matrix_08_two_runs_in_one_process_are_byte_identical_the_drawings_included(M, tmp_path):
    t = B.gallery()
    one = B.produce(M, tmp_path, t, results=tmp_path.resolve() / "one")
    two = B.produce(M, tmp_path, t, results=tmp_path.resolve() / "two")
    a, b = folder_bytes(one.folder), folder_bytes(two.folder)
    assert a.keys() == b.keys() and set(a) == set(D.OUTPUT_FILES)
    assert [n for n in a if a[n] != b[n]] == []
    assert b"<svg" in a["matrix.svg"] and all(b"<svg" in a[D.FOREST.format(column=c)] for c in D.COLUMNS)


def test_matrix_08_a_table_read_from_another_path_gives_the_same_bytes(M, tmp_path):
    t = B.gallery()
    one = B.produce(M, tmp_path, t, name="a.csv", results=tmp_path.resolve() / "one")
    two = B.produce(M, tmp_path, t, name="b.csv", results=tmp_path.resolve() / "two")
    a, b = folder_bytes(one.folder), folder_bytes(two.folder)
    assert a == b                                  # inputs.json holds the hash of the table, not its path
