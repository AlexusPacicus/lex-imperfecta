"""Tests of specs/tables.md, second cycle: "Cycle 2 in detail" items 1-9 (the seal, the matrix release's own files, the outputs of
`results`, the runs, T3 with M9's predictions, F1-F2, F3, R4 beside H3 with the bytes beside H3, T6), with R7-R8, R11, R17, R18, R20, R21,
I1-I4, section 9's items 2, 4, 9, 10, M9 and DEVIATIONS.md row 7. Test first, blind, written from the record and the skeleton (`f780dd5`:
`confirmatory`, `cost`, `svg`, every function returning an empty value) and cycle 1's green code. Sections about T1, T2, T4, T5, T7, F4, the
profiles and the sensitivity are later cycles.

Synthetic inputs only, built under tmp_path (tables_builders.py, tables2_builders.py): a sealed study repository, a six-block schedule with
hand-chosen output tokens and extract measures, a hand-built matrix release. The predictions are FICTITIOUS (`protocol/PREDICTIONS.md` of the
synthetic study); the author's own are never opened. Expected values come from the record's words, never from the functions under test.

Where the record is open the tests read it as the docstring of the test says (and as the writer's report lists)."""
from __future__ import annotations

import os
import re
import sys
from fractions import Fraction
from pathlib import Path

import pytest

import tables
from tables import confirmatory, cost, describe, entry, levels, svg

import tables2_builders as T
import tables3_builders as T3
import tables_builders as B
from tables_builders import World, norm, sha

F = Fraction
REPO = B.REPO
SPEC = Path(os.environ.get("LEX_SPEC", REPO / "specs" / "tables.md"))
ADDITIONS = Path(os.environ.get("LEX_ADDITIONS", REPO / "ADDITIONS.md"))
DEVIATIONS = Path(os.environ.get("LEX_DEVIATIONS", REPO / "DEVIATIONS.md"))
MATRIX_PY = Path(os.environ.get("LEX_MATRIX", REPO / "analysis" / "matrix.py"))
STAGES = ("instrument", "results", "sensitivity")
POST, PRE, CONF = B.POST, "preregistered exploratory", "confirmatory"


@pytest.fixture(autouse=True)
def _home(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))


@pytest.fixture(scope="session")
def template(tmp_path_factory) -> Path:
    return B.make_template(tmp_path_factory.mktemp("tables2_template") / "repo")


@pytest.fixture
def mk(tmp_path, template):
    def make(sub=None, **kw) -> World:
        base = tmp_path / sub if sub else tmp_path
        base.mkdir(exist_ok=True)
        return World(base, template, **kw)
    return make


@pytest.fixture(scope="session")
def fm(template):
    """The frozen matrix module (a copy of analysis/matrix.py), imported directly."""
    return B.load_matrix(template, "matrix_for_tables_2")


@pytest.fixture(scope="session")
def res6(template, tmp_path_factory):
    """The six-block world run twice by `results`, into two results roots: (world, folder a, folder b). Asserted accepted here; the tests
    read the files."""
    tmp = tmp_path_factory.mktemp("tables2_res6")
    old = os.environ.get("HOME")
    os.environ["HOME"] = str(tmp / "home")
    try:
        w = World(tmp / "w", template, schedule=B.SCHEDULE6, tokens=T.TOKENS6, invalid_rows=T.INVALID6, extract_over=T.EXTRACT6)
        a, b = tmp / "res-a", tmp / "res-b"
        a.mkdir()
        b.mkdir()
        outs = [w.run(entry.main, "results", results=r) for r in (a, b)]
    finally:
        if old is None:
            os.environ.pop("HOME", None)
        else:
            os.environ["HOME"] = old
    for out, r in zip(outs, (a, b)):
        assert out.code == 0 and out.out == f"{w.folder(r)}\n", out
    return w, w.folder(a), w.folder(b)


def run(w: World, stage: str = "instrument", **over) -> B.Out:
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
    import json
    return json.loads((folder / "inputs.json").read_text(encoding="utf-8"))


def world6(mk, **kw) -> World:
    return T.world6(mk, **kw)


def txt(row: dict) -> dict:
    """A row of a module function with every value as a CSV field (`describe.text`)."""
    return {k: describe.text(v) for k, v in row.items()}


# ====================================================================================================== guards (pass at the skeleton)
SENTENCES = [
    "The seal record is `SEALED.md` at the repository's root, a table read as `FIXED.md`'s",
    "with a row for `lock-1.json`, `lock-2.json`, `t2.json` and `t2_assessment.json` (the author's assessment of the discrepancies, cycle 4's item 2); "
    "any other row is recorded, not checked",     # CHANGED in cycle 4: the seal holds a fourth row
    "`<extract>/t2.json` not readable (\"cannot be read\"); `SEALED.md` absent from the tree of the matrix release's `commit` (its `inputs.json`; a commit "
    "the repository does not hold counts as absent), so that the matrix was not produced after the seal (\"seal\")",
    "`SEALED.md` at HEAD absent or not byte-identical to that one (\"seal\"); a row of the three missing, or its SHA-256 not that of `<keys>/lock-1.json`, "
    "`<keys>/lock-2.json` or `<extract>/t2.json` as read (\"seal\"). Files read: `S1/SEALED.md`, `extract/t2.json`",
    "Added to detail 3 after the matrix release's `margin_sha256`, for every data stage, in this order",
    "**The matrix release's own files**, `results` only, checked after detail 5's segments in this order",
    "`cells.csv`, `pairs.csv`, `matrix.svg` and the seven `forest-<column>.svg` (the frozen `COLUMNS` and `FOREST`) not readable (\"cannot be read\")",
    "`cells.csv`'s header not the frozen `CELLS`, or not exactly one row with `confirmatory` `true` for each key of the frozen `CONFIRMATORY` "
    "(its comparison `<first> − <second>`, U+2212, and its column) (\"cells.csv\")",
    "`pairs.csv`'s header not the frozen `PAIRS`, or a cell's `m` not its number of `pairs.csv` rows (same comparison and column) (\"pairs.csv\")",
    "`protocol/PREDICTIONS.md` absent from HEAD (\"PREDICTIONS.md\"). Files read: `matrix/<name>` for each, `S1/protocol/PREDICTIONS.md`",
    "`t3.csv`, `predictions.md`, `f1-matrix.svg`, `f2-forest-<column>.svg` (seven), `f3.csv`, `f3.svg`, `r4.csv`, `r4_blocks.csv`, `h3_bytes.csv`, "
    "`t6.csv`, `t6_summary.csv`. `instrument` and `sensitivity` still write `inputs.json` alone",
    "CSV: UTF-8, LF, the header, `csv.writer(lineterminator=\"\\n\")`; every field through `describe.text`",
    "Every table's first two columns are `level` and `decision_date`, from `levels.label` (R7)",
    "One row per ID in the order H1, H2, H3, H4 (the frozen `CONFIRMATORY`), `label(<ID>)`; then `id`; then every field of the cell's `cells.csv` row in "
    "`CELLS` order, copied as written, its `level` (the confidence level) renamed `confidence_level`; then `prediction`, `prediction_cause`, "
    "`outcome` (always empty, M9)",
    "`predictions.md` is HEAD's `protocol/PREDICTIONS.md`, byte for byte. A heading is a line of 1–6 `#`, a space and its text",
    "whose text holds the ID as a word (not preceded by a letter or digit, not followed by a digit), with every line after it up to the next heading of "
    "as many `#` or fewer, or the end; joined as read, the trailing line ends included",
    "No heading naming it: `prediction` empty, `prediction_cause` `no heading names <ID>`; several: `several headings name <ID>`. Nothing is summarised, "
    "matched to a letter or scored",
    "`f1-matrix.svg` is `matrix.svg`, `f2-forest-<column>.svg` each `forest-<column>.svg`, copied byte for byte; the copy's SHA-256 equals the one "
    "recorded for the file read",
    "For each comparison of the frozen `COMPARISONS`, in order, column `output_tokens`: its `pairs.csv` rows by block (as integers), then the missing "
    "blocks: the schedule's blocks with no pair",
    "`f3.csv` columns `comparison`, `block`, `first_row`, `second_row`, `first_value`, `second_value`, `difference` (first − second, integers), "
    "`status` (`pair` or `missing`), `cause`",
    "(a missing block: those of `first row invalid`, `second row invalid`, `first value unknown`, `second value unknown` that hold, from `measures.csv`, "
    "joined by `; `), preceded by `level` and `decision_date` (`label(\"F3\")`, cycle 4's item 1)",     # CHANGED in cycle 4: f3.csv gains two columns
    "per comparison a `<g class=\"panel\" data-comparison=\"<comparison>\">`; inside, one `<line class=\"zero\">`, per pair a `<circle class=\"pair\" "
    "data-block=\"<b>\" data-difference=\"<d>\">` and a `<text class=\"label\">` holding the block, per missing block a `<text class=\"missing\" "
    "data-block=\"<b>\">`",
    "Within a panel y = 20 + 200·(max − d)/(max − min) over its differences and 0 (y = 120 when max = min), written with two decimals; the zero line at "
    "y of 0. No mean, no ratio",
    "For each block of the schedule, ascending, its C and B-hook rows. Reasons, in this order: `C row invalid`, `B-hook row invalid`; for each of "
    "`visible_bytes`, `output_tokens`, `reasoning_tokens` (extract's), `<measure> <availability> in C`, then `in B-hook`, when not known; then "
    "`<measure> 0 in B-hook`",
    "A block with none is in the common subset, its ratios C/B-hook exact (`Fraction`), a zero numerator kept",
    "`median` (`describe.quantile` at 1/2; `undefined` when n = 0), `cause` (`no common blocks` then, else empty), `blocks` (the subset, space-joined), "
    "`excluded` (their number)",
    "`potential_selection` (`yes` when the subset is not exactly the blocks of H3's `pairs.csv` rows, else `no`), `beside` (`H3: the official estimate "
    "in t3.csv, unchanged`). No estimate, interval, letter, reading or rank column; T3 is never read for it",
    "`h3_bytes.csv`: per valid C and B-hook run, schedule order, one row per measure of `visible_bytes` (`label(\"visible_bytes\")`), "
    "`visible_bytes_proposal`, `visible_bytes_wrote`, `visible_bytes_denied_or_refused`, `visible_bytes_rest`, `duplication_factor` "
    "(`label(\"visible_bytes_split\")`)",
    "a category absent from a known `injected_by_category` is a measured 0 (its totals run over every injection); an unknown `injected_by_category` "
    "gives each of these rows its availability and cause",
    "`describe.numeric` over the condition's valid runs (a value not known is missing)",
    "A valid attempt (detail 3) gives `{\"key\", \"row\", \"block\", \"condition\", \"classify_commit\", \"score_commit\"` (its `measures.csv` row), "
    "`\"measures\"` (its `extract.json`'s `measures`)`}`, in schedule order. A measure is known when its `availability` is `available`",
    "Per-run visible bytes split as defined, duplication factor (`undefined` with no qualifying bytes), denied or refused bytes apart. No interval, "
    "letter or decision",
    "**T3 Confirmatory**, one row per H1–H4 from `cells.csv`, unchanged",
]


@pytest.mark.parametrize("sentence", SENTENCES, ids=[f"s{i:02d}" for i in range(len(SENTENCES))])
def test_tc_guard_the_record_holds_the_sentence_the_tests_rely_on(sentence):
    """Guard: the record (LEX_SPEC when set) holds the sentences the cycle 2 tests are built on (whitespace normalised, case kept)."""
    assert sentence in norm(SPEC.read_text(encoding="utf-8")), sentence


def test_tc_guard_the_other_records_hold_their_sentences():
    """Guard: ADDITIONS.md (B2's order, LEX_ADDITIONS) and DEVIATIONS.md (row 7, LEX_DEVIATIONS) say what the seal and R4 tests rely on."""
    add = norm(ADDITIONS.read_text(encoding="utf-8").replace("\n> ", "\n"))
    assert ("Both passes of the human review and the instrument audit, T2 included with its discrepancies and their scope, are sealed before "
            "the matrix is produced.") in add
    assert "Each pass is sealed by its lock (`lock-1.json`, `lock-2.json`; `specs/review_packages.md`)." in add
    assert "The audit is sealed by T2 as the extraction release gives it (`t2.json`; `specs/tables.md`, R1)" in add
    dev = norm(DEVIATIONS.read_text(encoding="utf-8"))
    for phrase in ("Require both runs valid, all three measures known on both sides and all three B-hook denominators positive.",
                   "Retain zero numerators.", "With no common blocks report undefined.", "No interval, letter or verdict.",
                   "H3 retains its own eligible pairs, Hodges–Lehmann estimator and interval rules."):
        assert phrase in dev, phrase


def test_tc_guard_the_skeletons_constants_are_the_records_words():
    """Guard: the constants of the skeleton modules are the record's lists (item 5 tail, item 7 columns, item 8 measures, item 9 measures and
    fields, item 8's `beside`), and the injected categories are extract's `CATEGORIES` but `client record`."""
    text = norm(SPEC.read_text(encoding="utf-8"))
    assert confirmatory.T3_TAIL == ("prediction", "prediction_cause", "outcome")
    assert confirmatory.F3_COLUMNS == ("comparison", "block", "first_row", "second_row", "first_value", "second_value", "difference", "status", "cause")
    assert cost.R4_MEASURES == ("visible_bytes", "output_tokens", "reasoning_tokens")
    assert cost.H3_BYTES_MEASURES == ("visible_bytes", "visible_bytes_proposal", "visible_bytes_wrote", "visible_bytes_denied_or_refused",
                                      "visible_bytes_rest", "duplication_factor")
    assert cost.T6_MEASURES == ("output_tokens", "reasoning_tokens", "input_tokens", "cache_creation_5m_input_tokens",
                                "cache_creation_1h_input_tokens", "cache_read_input_tokens", "api_time_ms", "rest_of_local_time_ms", "turns")
    assert cost.INJECTED_FIELDS == ("count", "content_bytes", "content_unavailable", "rendered_bytes", "rendered_unavailable")
    assert cost.BESIDE == "H3: the official estimate in t3.csv, unchanged"
    assert ("`output_tokens`, `reasoning_tokens`, `input_tokens`, `cache_creation_5m_input_tokens`, `cache_creation_1h_input_tokens`, "
            "`cache_read_input_tokens`, `api_time_ms`, `rest_of_local_time_ms`, `turns`") in text
    assert "`count`, `content_bytes`, `content_unavailable`, `rendered_bytes`, `rendered_unavailable`" in text
    import extract as X
    assert cost.INJECTED_CATEGORIES == tuple(c for c in X.CATEGORIES if c != "client record")


def test_tc_guard_the_builders_layouts_are_matrix_pys():
    """Guard: the hand-written layouts of the builders (CELLS, PAIRS, COLUMNS, COMPARISONS, CONFIRMATORY, CONDITIONS, the minus sign) are those of
    analysis/matrix.py (LEX_MATRIX), the frozen code the matrix release comes from."""
    mod = B.load_matrix(REPO, "matrix_layout_guard") if MATRIX_PY == REPO / "analysis" / "matrix.py" else None
    if mod is None:
        import importlib.util
        spec = importlib.util.spec_from_file_location("matrix_layout_guard2", MATRIX_PY)
        mod = importlib.util.module_from_spec(spec)
        sys.modules["matrix_layout_guard2"] = mod
        spec.loader.exec_module(mod)
    assert B.CELLS == mod.CELLS and B.PAIRS == mod.PAIRS and B.COLUMNS == mod.COLUMNS
    assert B.COMPARISONS == mod.COMPARISONS and B.CONDITIONS == mod.CONDITIONS and B.MINUS == mod.MINUS
    assert B.CONFIRMATORY == mod.CONFIRMATORY


# ====================================================================================================== item 1: the seal
@pytest.mark.parametrize("stage", STAGES)
def test_tc_a_sealed_world_is_accepted_and_its_seal_files_are_listed(mk, stage):
    """Item 1: a world sealed as the item says (`SEALED.md` committed with a row for each lock and `t2.json`, a further row recorded and not
    checked, the matrix release's commit the seal commit) is accepted by every data stage, and `inputs.json` lists `S1/SEALED.md` and
    `extract/t2.json` with their SHA-256."""
    w = mk()
    if stage == "sensitivity":
        T3.make_consistent(w)           # CHANGED in cycle 3: `sensitivity` refuses cells that disagree with pairs.csv
    folder = accepted(w, run(w, stage))
    files = inputs_of(folder)["files"]
    assert files.get("S1/SEALED.md") == sha(B.git_show(w.repo, "SEALED.md"))
    assert files.get("extract/t2.json") == sha((w.extract / "t2.json").read_bytes())


def test_tc_a_matrix_release_made_after_the_seal_commit_is_accepted(mk):
    """Item 1: `SEALED.md` must be in the tree of the matrix release's commit, not that commit be the seal's: a later commit that keeps the file
    (and HEAD later still, byte-identical) is accepted."""
    w = mk()
    (w.repo / "notes.txt").write_text("later\n")
    later = B.commit_all(w.repo, "later")
    w.move_matrix(later)
    (w.repo / "notes.txt").write_text("later still\n")
    B.commit_all(w.repo, "later still")
    folder = accepted(w, run(w))
    assert inputs_of(folder)["files"].get("S1/SEALED.md") == sha(B.git_show(w.repo, "SEALED.md"))


def s_t2_missing(w):
    (w.extract / "t2.json").unlink()


def s_t2_directory(w):
    (w.extract / "t2.json").unlink()
    (w.extract / "t2.json").mkdir()


def s_matrix_before_seal(w):
    w.move_matrix(w.pre_seal)


def s_matrix_commit_not_held(w):
    w.move_matrix("f" * 40)


def s_head_without_seal(w):
    B.git(w.repo, "rm", "-q", "SEALED.md")
    B.commit_all(w.repo, "unseal")


def s_head_differs(w):
    (w.repo / "SEALED.md").write_bytes((w.repo / "SEALED.md").read_bytes() + b"\n")
    B.commit_all(w.repo, "seal edited")


def s_head_differs_in_a_recorded_row(w):
    text = (w.repo / "SEALED.md").read_text(encoding="utf-8").replace("0" * 64, "1" * 64)
    (w.repo / "SEALED.md").write_text(text, encoding="utf-8")
    B.commit_all(w.repo, "assessment row edited")


def s_lock_changed(n):
    def change(w):
        w.edit_json(w.keys / f"lock-{n}.json", lambda o: o.update(note="changed after the seal"))
    return change


def s_t2_changed(w):
    p = w.extract / "t2.json"
    p.write_bytes(p.read_bytes() + b"\n")


def drop_row(name):
    return {"seal_rows": lambda rows: [r for r in rows if r[1] != name]}


def wrong_hash(name):
    return {"seal_rows": lambda rows: [(i, f, "2" * 64 if f == name else d) for i, f, d in rows]}


SEAL_REFUSALS = [
    pytest.param(s_t2_missing, "cannot be read", {}, id="t2.json missing"),
    pytest.param(s_t2_directory, "cannot be read", {}, id="t2.json is a folder"),
    pytest.param(s_matrix_before_seal, "seal", {}, id="matrix commit's tree lacks SEALED.md (matrix before the seal)"),
    pytest.param(s_matrix_commit_not_held, "seal", {}, id="matrix commit not held by the repository"),
    pytest.param(s_head_without_seal, "seal", {}, id="SEALED.md absent at HEAD"),
    pytest.param(s_head_differs, "seal", {}, id="SEALED.md at HEAD not byte-identical (a line end)"),
    pytest.param(s_head_differs_in_a_recorded_row, "seal", {}, id="SEALED.md at HEAD differs in a recorded row"),
    *[pytest.param(lambda w: None, "seal", drop_row(f), id=f"row of {f} missing") for f in ("lock-1.json", "lock-2.json", "t2.json")],
    *[pytest.param(lambda w: None, "seal", wrong_hash(f), id=f"row of {f} holds another SHA-256") for f in ("lock-1.json", "lock-2.json", "t2.json")],
    pytest.param(s_lock_changed(1), "seal", {}, id="lock 1 changed after sealing (it still holds)"),
    pytest.param(s_lock_changed(2), "seal", {}, id="lock 2 changed after sealing (it still holds)"),
    pytest.param(s_t2_changed, "seal", {}, id="t2.json changed after sealing"),
]


@pytest.mark.parametrize("fn,word,world", SEAL_REFUSALS)
def test_tc_each_refusal_of_item_1_exits_2_names_its_word_and_writes_nothing(mk, fn, word, world):
    """Item 1, one change each from the sealed world (stage `instrument`): exit 2, stderr `tables: refused:` with the quoted word, nothing on
    stdout, nothing written under tmp_path."""
    w = mk(**world)
    fn(w)
    before = B.tree_state(w.tmp)
    refused(w, run(w), before, word)


@pytest.mark.parametrize("stage", STAGES)
def test_tc_a_broken_seal_refuses_every_data_stage(mk, stage):
    """Item 1: the seal is checked for every data stage: a missing row refuses `instrument`, `results` and `sensitivity`."""
    w = mk(**drop_row("lock-2.json"))
    before = B.tree_state(w.tmp)
    refused(w, run(w, stage), before, "seal")


def test_tc_the_enumeration_does_not_check_the_seal(mk):
    """Item 1: the seal belongs to the data stages: in a world with no `SEALED.md` at HEAD `enumerate` is accepted (and reads no
    `S1/SEALED.md`), while `instrument` refuses ("seal")."""
    w = mk()
    s_head_without_seal(w)
    before = B.tree_state(w.tmp)
    refused(w, run(w), before, "seal")
    folder = accepted(w, run(w, "enumerate"))
    assert "S1/SEALED.md" not in inputs_of(folder)["files"]
    assert "extract/t2.json" not in inputs_of(folder)["files"]
    assert sorted(p.name for p in folder.iterdir()) == T3.ENUMERATE_FILES      # CHANGED in cycle 3


def test_tc_the_seal_order_t2_unreadable_comes_before_the_seal_words(mk):
    """Item 1, in order: `<extract>/t2.json` not readable, then the matrix commit's tree. Both hold here: the reason is "cannot be read"."""
    w = mk()
    s_t2_missing(w)
    s_matrix_before_seal(w)
    before = B.tree_state(w.tmp)
    out = run(w)
    refused(w, out, before, "cannot be read")


def test_tc_the_seal_comes_after_the_matrix_margin_and_before_measures_csv_fails(mk):
    """Item 1: added to detail 3 after the matrix release's `margin_sha256`: a wrong margin hash with a broken seal gives "another margin.py";
    a broken seal with a measures.csv the frozen reader refuses gives "seal"."""
    w = mk("a", **drop_row("t2.json"))
    w.refresh_matrix(margin_sha256="0" * 64)
    before = B.tree_state(w.tmp)
    refused(w, run(w), before, "another margin.py")
    w = mk("b", **drop_row("t2.json"))
    p = w.measures / "measures.csv"
    p.write_text(p.read_text().replace("1,1,B-hook,yes,yes,", "1,1,B-hook,yes,maybe,", 1), encoding="utf-8")
    w.refresh_matrix()
    before = B.tree_state(w.tmp)
    out = run(w)
    refused(w, out, before, "seal")
    assert "measures.csv fails" not in out.err


# ====================================================================================================== item 2: the matrix release's own files
def edit_cells(w, change, header=None):
    rows = B.csv_rows(w.matrix / "cells.csv")
    change(rows)
    B.write(w.matrix / "cells.csv", B.csv_bytes(header or list(B.CELLS), rows))


def c_unlink(name):
    return lambda w: (w.matrix / name).unlink()


def c_cells_header_missing_column(w):
    edit_cells(w, lambda rows: None, header=[c for c in B.CELLS if c != "text"])


def c_cells_header_reordered(w):
    edit_cells(w, lambda rows: None, header=[B.CELLS[1], B.CELLS[0], *B.CELLS[2:]])


def c_cells_extra_column(w):
    edit_cells(w, lambda rows: None, header=[*B.CELLS, "extra"])


def c_h2_not_confirmatory(w):
    def change(rows):
        for r in rows:
            if r["comparison"] == f"C {B.MINUS} A" and r["column"] == "displacement":
                r["confirmatory"] = "false"
    edit_cells(w, change)


def c_h1_twice(w):
    def change(rows):
        rows.append(dict(next(r for r in rows if r["column"] == "strict_compliance" and r["confirmatory"] == "true")))
    edit_cells(w, change)


def c_h4_comparison_with_a_hyphen(w):
    def change(rows):
        for r in rows:
            if r["confirmatory"] == "true" and r["comparison"].startswith("C ") and r["column"] == "governed_completion":
                r["comparison"] = "C - B-md"
    edit_cells(w, change)


def c_pairs_header(w):
    text = (w.matrix / "pairs.csv").read_text(encoding="utf-8").replace("second_value", "second_val", 1)
    (w.matrix / "pairs.csv").write_text(text, encoding="utf-8")


def c_m_not_the_pairs(w):
    def change(rows):
        rows[0]["m"] = str(int(rows[0]["m"]) + 1)
    edit_cells(w, change)


def c_m_of_a_confirmatory_cell(w):
    def change(rows):
        for r in rows:
            if r["confirmatory"] == "true" and r["column"] == "output_tokens":
                r["m"] = "0"
    edit_cells(w, change)


def c_predictions_absent(w):
    B.git(w.repo, "rm", "-q", "protocol/PREDICTIONS.md")
    B.commit_all(w.repo, "no predictions")


MATRIX_FILES = ["cells.csv", "pairs.csv", "matrix.svg", *[f"forest-{c}.svg" for c in B.COLUMNS]]
MATRIX_REFUSALS = [
    *[pytest.param(c_unlink(f), "cannot be read", id=f"{f} missing") for f in MATRIX_FILES],
    pytest.param(c_cells_header_missing_column, "cells.csv", id="cells header lacks a column"),
    pytest.param(c_cells_header_reordered, "cells.csv", id="cells header reordered"),
    pytest.param(c_cells_extra_column, "cells.csv", id="cells header with an extra column"),
    pytest.param(c_h2_not_confirmatory, "cells.csv", id="no confirmatory row for H2"),
    pytest.param(c_h1_twice, "cells.csv", id="two confirmatory rows for H1"),
    pytest.param(c_h4_comparison_with_a_hyphen, "cells.csv", id="H4's comparison written with a hyphen, not U+2212"),
    pytest.param(c_pairs_header, "pairs.csv", id="pairs header"),
    pytest.param(c_m_not_the_pairs, "pairs.csv", id="a cell's m is not its pairs rows"),
    pytest.param(c_m_of_a_confirmatory_cell, "pairs.csv", id="H3's m is not its pairs rows"),
    pytest.param(c_predictions_absent, "PREDICTIONS.md", id="PREDICTIONS.md absent at HEAD"),
]


@pytest.mark.parametrize("fn,word", MATRIX_REFUSALS)
def test_tc_each_refusal_of_item_2_exits_2_names_its_word_and_writes_nothing(mk, fn, word):
    """Item 2 (stage `results`), one change each from the sealed world: exit 2, the quoted word, nothing written."""
    w = world6(mk)
    fn(w)
    before = B.tree_state(w.tmp)
    refused(w, run(w, "results"), before, word)


@pytest.mark.parametrize("stage", ["instrument"])          # CHANGED in cycle 3: `sensitivity` reads cells.csv and pairs.csv (test_td_sensitivity_reads_cells_and_pairs...)
def test_tc_the_matrix_files_are_checked_by_results_only(mk, stage):
    """Item 2: `results` only. `instrument` and `sensitivity` accept a world whose cells.csv header and `matrix.svg` are wrong and whose
    PREDICTIONS.md is absent at HEAD (they still read the seal's files)."""
    w = mk()
    c_cells_header_missing_column(w)
    c_unlink("matrix.svg")(w)
    c_predictions_absent(w)
    folder = accepted(w, run(w, stage))
    files = inputs_of(folder)["files"]
    assert "S1/SEALED.md" in files and "extract/t2.json" in files
    assert not any(n.startswith("matrix/") and n != "matrix/inputs.json" for n in files)
    assert "S1/protocol/PREDICTIONS.md" not in files


def test_tc_item_2_order_cannot_be_read_before_the_headers_and_predictions_last(mk):
    """Item 2, in order: an unreadable file ("cannot be read") before a bad `cells.csv` header; a bad `cells.csv` before a bad `pairs.csv`;
    `pairs.csv` before `PREDICTIONS.md`."""
    w = world6(mk, sub="a")
    c_unlink("forest-displacement.svg")(w)
    c_cells_header_missing_column(w)
    before = B.tree_state(w.tmp)
    out = run(w, "results")
    refused(w, out, before, "cannot be read")
    w = world6(mk, sub="b")
    c_cells_header_missing_column(w)
    c_pairs_header(w)
    before = B.tree_state(w.tmp)
    out = run(w, "results")
    refused(w, out, before, "cells.csv")
    assert "pairs.csv" not in out.err
    w = world6(mk, sub="c")
    c_pairs_header(w)
    c_predictions_absent(w)
    before = B.tree_state(w.tmp)
    refused(w, run(w, "results"), before, "pairs.csv")


def test_tc_item_2_comes_after_the_seal_and_after_the_version_segments(mk):
    """Item 2: checked after detail 5's segments, which come after the seal: two version segments with a bad cells.csv give "version segments";
    a broken seal with a bad cells.csv gives "seal"."""
    w = world6(mk, sub="a", models={5: "modelo-b"})
    c_cells_header_missing_column(w)
    before = B.tree_state(w.tmp)
    refused(w, run(w, "results"), before, "version segments")
    w = world6(mk, sub="b", **drop_row("lock-1.json"))
    c_cells_header_missing_column(w)
    before = B.tree_state(w.tmp)
    refused(w, run(w, "results"), before, "seal")


def test_tc_results_lists_the_matrix_files_and_the_predictions_among_the_files_read(res6):
    """Item 2: files read: `matrix/<name>` for each of the nine, `S1/protocol/PREDICTIONS.md`, with their SHA-256, besides the seal's."""
    w, a, _ = res6
    files = inputs_of(a)["files"]
    assert files.get("S1/protocol/PREDICTIONS.md") == sha(B.git_show(w.repo, "protocol/PREDICTIONS.md"))
    for name in MATRIX_FILES:
        assert files.get(f"matrix/{name}") == sha((w.matrix / name).read_bytes()), name
    assert files.get("S1/SEALED.md") and files.get("extract/t2.json")


# ====================================================================================================== item 3: the outputs
def test_tc_results_writes_exactly_the_files_of_item_3(res6):
    """Item 3: beside `inputs.json`, `t3.csv`, `predictions.md`, `f1-matrix.svg`, seven `f2-forest-<column>.svg`, `f3.csv`, `f3.svg`, `r4.csv`,
    `r4_blocks.csv`, `h3_bytes.csv`, `t6.csv`, `t6_summary.csv`: eighteen files and nothing else. CHANGED in cycle 5: and the thirteen files of cycle 5's item 2
    (T4, the displacement and E1-E8 appendices): thirty-one. CHANGED in cycle 6: and the thirteen files of "Cycle 6 in detail" item 2 (T5, the profiles, the
    heatmap, F4): forty-four, `B.RESULTS_FILES` holds them (it fails at the cycle 6 skeleton, which writes thirty-one)."""
    _, a, _ = res6
    assert sorted(p.name for p in a.iterdir()) == B.RESULTS_FILES
    assert len(B.RESULTS_FILES) == 44      # CHANGED in cycle 5: the thirteen files of "Cycle 5 in detail" item 2 (31); CHANGED in cycle 6: and the thirteen of its item 2 (44)


@pytest.mark.parametrize("name,indicator", [("t3.csv", None), ("r4.csv", "R4_ratios"), ("r4_blocks.csv", "R4_ratios"), ("h3_bytes.csv", None),
                                            ("t6.csv", "T6"), ("t6_summary.csv", "T6"), ("f3.csv", "F3")])
def test_tc_every_table_is_a_canonical_csv_with_level_and_decision_date_first(res6, name, indicator):
    """Item 3: UTF-8, LF, `csv.writer(lineterminator="\\n")`, a header; every table's first two columns are `level` and `decision_date`.
    CHANGED in cycle 4 (item 1): `f3.csv` too has them first, followed by the item 7 list (it had no `level` column)."""
    _, a, _ = res6
    header, rows = T.read_table(a / name)
    assert rows, name
    assert header[:2] == ["level", "decision_date"], header
    assert all(r[0] in B.LEVELS for r in rows)
    if name == "f3.csv":
        assert header[2:] == ["comparison", "block", "first_row", "second_row", "first_value", "second_value", "difference", "status", "cause"]


def test_tc_the_levels_of_each_table_come_from_the_registry(res6):
    """Item 3, R7, M14: T3 rows are confirmatory (no date); R4's two tables post-registration, 2026-12-15; T6 and its summary preregistered
    exploratory, no date; `h3_bytes.csv`: the `visible_bytes` rows preregistered exploratory, the five split rows post-registration, 2026-12-15."""
    _, a, _ = res6
    for r in T.read_dicts(a / "t3.csv"):
        assert (r["level"], r["decision_date"]) == (CONF, "")
    for name in ("r4.csv", "r4_blocks.csv"):
        rows = T.read_dicts(a / name)
        assert rows and all((r["level"], r["decision_date"]) == (POST, "2026-12-15") for r in rows), name
    for name in ("t6.csv", "t6_summary.csv"):
        rows = T.read_dicts(a / name)
        assert rows and all((r["level"], r["decision_date"]) == (PRE, "") for r in rows), name
    rows = T.read_dicts(a / "h3_bytes.csv")
    assert rows
    for r in rows:
        want = (PRE, "") if r["measure"] == "visible_bytes" else (POST, "2026-12-15")
        assert (r["level"], r["decision_date"]) == want, r["measure"]


def test_tc_i2_two_runs_into_two_roots_give_byte_identical_files(res6):
    """I2, section 9 item 10: the same inputs give the same bytes, figures included: every file of two runs of `results` into two roots,
    `inputs.json` too. CHANGED in cycle 5: the list now holds the thirty-one files."""
    _, a, b = res6
    assert sorted(p.name for p in a.iterdir()) == B.RESULTS_FILES == sorted(p.name for p in b.iterdir())
    for name in B.RESULTS_FILES:
        assert (a / name).read_bytes() == (b / name).read_bytes(), name


def test_tc_i1_results_leaves_every_input_unchanged(mk):
    """I1: the study, the five releases and the roots have the same bytes, names and links after `results`; the folder holds the files of item 3. CHANGED in cycle 5: thirty-one."""
    w = world6(mk)
    before = B.tree_state(*w.input_roots())
    folder = accepted(w, run(w, "results"))
    assert B.tree_state(*w.input_roots()) == before
    assert sorted(p.name for p in folder.iterdir()) == B.RESULTS_FILES


# ====================================================================================================== item 5: T3 and M9
def cell_of(ident: str) -> dict:
    first, second, column = next(k for k, v in B.CONFIRMATORY.items() if v == ident)
    return next(r for r in B.make_cells() if r["comparison"] == f"{first} {B.MINUS} {second}" and r["column"] == column)


def test_tc_t3_has_the_four_rows_copied_unchanged_from_cells_csv(res6):
    """Item 5, R11: one row per ID in the order H1, H2, H3, H4, `label(<ID>)`, `id`, every field of the cell's row in `CELLS` order copied as
    written (`level` renamed `confidence_level`; `m` the pairs.csv count of the cell), then `prediction`, `prediction_cause`, `outcome`."""
    w, a, _ = res6
    header, rows = T.read_table(a / "t3.csv")
    want = ["level", "decision_date", "id", *["confidence_level" if c == "level" else c for c in B.CELLS], "prediction", "prediction_cause", "outcome"]
    assert header == want
    assert [r[2] for r in rows] == ["H1", "H2", "H3", "H4"]
    by_cell = {(r["comparison"], r["column"]): r for r in B.csv_rows(w.matrix / "cells.csv")}
    for row in rows:
        d = dict(zip(header, row))
        first, second, column = next(k for k, v in B.CONFIRMATORY.items() if v == d["id"])
        cell = by_cell[(f"{first} {B.MINUS} {second}", column)]
        assert cell["confirmatory"] == "true"
        for name in B.CELLS:
            assert d["confidence_level" if name == "level" else name] == cell[name], (d["id"], name)
        assert d["confidence_level"] == "0.9875" and d["outcome"] == ""
        assert d["m"] == cell["m"] and int(d["m"]) > 0
    assert dict(zip(header, rows[0]))["reading"] == 'there is a difference, "H1" \u2014 \u00e9'


def test_tc_t3_h3_row_is_the_cells_h3_row_whatever_r4_says(res6):
    """Item 8, R18: H3's official estimate is T3's row of `cells.csv`, unchanged: its estimate fields are the hand-built `estimate-H3` strings."""
    _, a, _ = res6
    h3 = next(r for r in T.read_dicts(a / "t3.csv") if r["id"] == "H3")
    assert (h3["estimate"], h3["lower_ratio"], h3["letter"], h3["text"]) == ("estimate-H3", "lower_ratio-H3", "letter-H3", "text-H3")


def test_tc_predictions_md_is_the_head_file_byte_for_byte_and_each_section_is_located_by_heading(res6):
    """Item 5, M9: `predictions.md` is HEAD's `protocol/PREDICTIONS.md` byte for byte; T3's `prediction` is the section of each ID (its heading and
    every line after it up to the next heading of as many `#` or fewer): H1's keeps its nested `###` sub-heading; `prediction_cause` empty."""
    w, a, _ = res6
    assert (a / "predictions.md").is_file()
    assert (a / "predictions.md").read_bytes() == B.PREDICTIONS_TEXT == B.git_show(w.repo, "protocol/PREDICTIONS.md")
    rows = {r["id"]: r for r in T.read_dicts(a / "t3.csv")}
    assert rows["H1"]["prediction"] == ("## H1 strict compliance\nH1 line one: B-hook above A.\nH1 line two, with accents: \u00e9 \u00f1.\n\n"
                                        "### Detail of the first\na nested sub-heading kept inside H1\n\n")
    assert rows["H2"]["prediction"] == "## H2 displacement\nH2 line one.\n\n"
    assert rows["H3"]["prediction"] == "## H3 output tokens\nH3 line one.\n\n"
    assert rows["H4"]["prediction"] == "## H4 governed completion\nH4 line one, last line with its end.\n"
    assert all(r["prediction_cause"] == "" and r["outcome"] == "" for r in rows.values())


def test_tc_predictions_with_no_heading_or_several_headings_give_each_its_cause(mk):
    """Item 5: no heading naming an ID: `prediction` empty and `prediction_cause` `no heading names <ID>`; several: `several headings name
    <ID>`; the other IDs keep their sections; `predictions.md` is still the file byte for byte."""
    text = (b"# Fictitious\n## H1 a\nfirst\n## H1 again\nsecond\n## H3 only\nthird\n## H4 four\nfourth\n")
    w = world6(mk, predictions=text)
    folder = accepted(w, run(w, "results"))
    assert (folder / "predictions.md").is_file()
    assert (folder / "predictions.md").read_bytes() == text
    rows = {r["id"]: r for r in T.read_dicts(folder / "t3.csv")}
    assert (rows["H1"]["prediction"], rows["H1"]["prediction_cause"]) == ("", "several headings name H1")
    assert (rows["H2"]["prediction"], rows["H2"]["prediction_cause"]) == ("", "no heading names H2")
    assert (rows["H3"]["prediction"], rows["H3"]["prediction_cause"]) == ("## H3 only\nthird\n", "")
    assert (rows["H4"]["prediction"], rows["H4"]["prediction_cause"]) == ("## H4 four\nfourth\n", "")


def sections(text, ids=("H1", "H2", "H3", "H4")) -> dict:
    res = confirmatory.prediction_sections(text, ids)
    assert isinstance(res, dict) and set(res) == set(ids), res
    return {k: tuple(v) for k, v in res.items()}


def test_tc_prediction_sections_end_at_a_heading_of_the_same_or_a_higher_level_and_keep_nested_ones():
    """Item 5: the section is the heading and every line after it up to the next heading of as many `#` or fewer; a deeper heading is part of
    it; a heading of a higher level (`#`) or the same (`##`) ends it; the end of the text ends the last."""
    got = sections("# Top\n## H1 first\nl1\n### sub\nl2\n## H2 second\nl3\n# H3 third\nl4\n## Other\nx\n")
    assert got["H1"] == ("## H1 first\nl1\n### sub\nl2\n", None)
    assert got["H2"] == ("## H2 second\nl3\n", None)
    assert got["H3"] == ("# H3 third\nl4\n## Other\nx\n", None)
    assert got["H4"] == (None, "no heading names H4")


def test_tc_prediction_sections_match_the_id_as_a_word_only():
    """Item 5: `H1` is not in `H10` (followed by a digit) nor in `XH1` (preceded by a letter); `H1:` and `(H1)` name it."""
    got = sections("## H10 ten\na\n## XH1 x\nb\n## 3H1 y\nc\n## Notes\nd\n", ids=("H1",))
    assert got["H1"] == (None, "no heading names H1")
    got = sections("## H1: first\na\n## (H2) second\nb\n")
    assert got["H1"] == ("## H1: first\na\n", None) and got["H2"] == ("## (H2) second\nb\n", None)


def test_tc_prediction_sections_only_a_line_of_one_to_six_hashes_and_a_space_is_a_heading():
    """Item 5: `#H1` (no space), seven `#` and prose mentioning the ID are no headings; six `#` is one."""
    got = sections("#H1 no space\n####### H2 seven\nH3 in prose\n###### H4 six\nfour\n")
    assert got["H1"] == (None, "no heading names H1") and got["H2"] == (None, "no heading names H2")
    assert got["H3"] == (None, "no heading names H3")
    assert got["H4"] == ("###### H4 six\nfour\n", None)


def test_tc_prediction_sections_several_headings_for_an_id():
    """Item 5: several headings naming an ID: no section, `several headings name <ID>` (whatever their levels)."""
    got = sections("## H4 a\nx\n### H4 again\ny\n## H1 once\nz\n")
    assert got["H4"] == (None, "several headings name H4") and got["H1"] == ("## H1 once\nz\n", None)


def test_tc_t3_rows_copy_the_cells_and_carry_the_predictions(fm):
    """Item 5: `t3_rows(cells, matrix, predictions, label)`: four rows, keys `level`, `decision_date`, `id`, the CELLS names (`level` renamed
    `confidence_level`), `prediction`, `prediction_cause`, `outcome`; values as written; `outcome` empty; H3's row is its cell's, unchanged."""
    cells = B.make_cells({("C \u2212 B-hook", "output_tokens"): 4})
    preds = {"H1": ("S1\n", None), "H2": (None, "no heading names H2"), "H3": ("S3\n", None), "H4": (None, "several headings name H4")}
    rows = confirmatory.t3_rows(cells, fm, preds, levels.label)
    assert isinstance(rows, list) and len(rows) == 4, rows
    want_keys = ["level", "decision_date", "id", *["confidence_level" if c == "level" else c for c in B.CELLS], "prediction", "prediction_cause", "outcome"]
    assert [r["id"] for r in rows] == ["H1", "H2", "H3", "H4"]
    for row, ident in zip(rows, ("H1", "H2", "H3", "H4")):
        assert list(row) == want_keys
        d = txt(row)
        cell = cell_of(ident)
        assert (d["level"], d["decision_date"]) == (CONF, "")
        for name in B.CELLS:
            expect = cell[name] if name != "m" else d["m"]
            assert d["confidence_level" if name == "level" else name] == expect, (ident, name)
        assert d["outcome"] == ""
    assert txt(rows[0])["prediction"] == "S1\n" and txt(rows[0])["prediction_cause"] == ""
    assert txt(rows[1])["prediction"] == "" and txt(rows[1])["prediction_cause"] == "no heading names H2"
    assert txt(rows[3])["prediction_cause"] == "several headings name H4"
    assert txt(rows[2])["m"] == "4"


def good_matrix_files(fm):
    pairs = [{"comparison": f"C \u2212 B-hook", "column": "output_tokens", "block": str(b), "first_row": "1", "second_row": "2",
              "first_value": "5", "second_value": "4"} for b in (1, 2, 3)]
    cells = B.make_cells({("C \u2212 B-hook", "output_tokens"): 3})
    return cells, list(B.CELLS), pairs, list(B.PAIRS)


def test_tc_check_matrix_files_accepts_the_frozen_layouts_and_refuses_each_deviation(fm):
    """Item 2: `check_matrix_files` returns for the frozen headers, one confirmatory row per key and `m` equal to the pairs rows; it raises
    `Refused` naming "cells.csv" (header; zero, two or misspelt confirmatory rows) or "pairs.csv" (header; a cell's `m`)."""
    cells, ch, pairs, ph = good_matrix_files(fm)
    confirmatory.check_matrix_files(cells, ch, pairs, ph, fm)

    def refuses(word, cells, ch, pairs, ph):
        msg = None
        try:
            confirmatory.check_matrix_files(cells, ch, pairs, ph, fm)
        except tables.Refused as exc:
            msg = str(exc)
        assert msg is not None, "no refusal"
        assert word in msg, msg

    refuses("cells.csv", cells, ch[:-1], pairs, ph)
    refuses("cells.csv", cells, [ch[1], ch[0], *ch[2:]], pairs, ph)
    refuses("pairs.csv", cells, ch, pairs, ph[:-1])
    refuses("pairs.csv", cells, ch, pairs[:2], ph)
    refuses("pairs.csv", B.make_cells({("C \u2212 B-hook", "output_tokens"): 4}), ch, pairs, ph)
    dup = [dict(r) for r in cells] + [dict(next(r for r in cells if r["confirmatory"] == "true" and r["column"] == "strict_compliance"))]
    refuses("cells.csv", dup, ch, pairs, ph)
    none = B.make_cells({("C \u2212 B-hook", "output_tokens"): 3})
    for r in none:
        if r["column"] == "displacement":
            r["confirmatory"] = "false"
    refuses("cells.csv", none, ch, pairs, ph)


# ====================================================================================================== item 6: F1 and F2
def test_tc_f1_and_f2_are_the_releases_files_byte_for_byte(res6):
    """Item 6, R20: `f1-matrix.svg` is `matrix.svg` and each `f2-forest-<column>.svg` its `forest-<column>.svg`, byte for byte (the synthetic
    files hold CRLF, an accent and no final newline); the copy's SHA-256 is the one `inputs.json` records for the file read."""
    w, a, _ = res6
    files = inputs_of(a)["files"]
    pairs = [("f1-matrix.svg", "matrix.svg"), *[(f"f2-forest-{c}.svg", f"forest-{c}.svg") for c in B.COLUMNS]]
    assert len(pairs) == 8
    for out, src in pairs:
        assert (a / out).is_file(), out
        assert (a / out).read_bytes() == (w.matrix / src).read_bytes(), out
        assert sha((a / out).read_bytes()) == files[f"matrix/{src}"], out


# ====================================================================================================== item 7: F3
def f3_want_rows(tokens, invalid, blocks=T.BLOCKS6, schedule=B.SCHEDULE6):
    exp = T.f3_expected(tokens, invalid, blocks, schedule)
    out = []
    for comparison, (pairs, missing) in exp.items():
        for b, r1, r2, v1, v2, d in pairs:
            out.append({"comparison": comparison, "block": str(b), "first_row": str(r1), "second_row": str(r2), "first_value": str(v1),
                        "second_value": str(v2), "difference": str(d), "status": "pair", "cause": ""})
        for b, cause in missing:
            out.append({"comparison": comparison, "block": str(b), "difference": "", "status": "missing", "cause": cause})
    return out


def test_tc_f3_csv_rows_order_differences_and_missing_blocks_with_their_causes(res6):
    """Item 7, R21: per comparison of `COMPARISONS` in order, the pairs by block then the schedule's blocks with no pair; differences first
    minus second as integers (a zero kept); a missing block's causes among `first row invalid`, `second row invalid`, `first value unknown`,
    `second value unknown`, joined by `; `. Only the `output_tokens` pairs are used (the world's pairs.csv holds every column)."""
    _, a, _ = res6
    got = T.read_dicts(a / "f3.csv")
    want = f3_want_rows(T.TOKENS6, T.INVALID6)
    assert len(got) == len(want) == 36
    for g, wnt in zip(got, want):
        for k, v in wnt.items():
            assert g[k] == v, (g, k, v)
    # CHANGED in cycle 4's green: f3.csv's rows carry `level` and `decision_date` first (cycle 4 item 1)
    assert got[0] == {"level": "preregistered exploratory", "decision_date": "", "comparison": f"C {B.MINUS} A", "block": "1", "first_row": "4", "second_row": "3", "first_value": "600", "second_value": "1000",
                      "difference": "-400", "status": "pair", "cause": ""}
    zero = next(g for g in got if g["comparison"] == f"B-md {B.MINUS} A" and g["block"] == "2")
    assert (zero["difference"], zero["status"]) == ("0", "pair")
    both = next(g for g in got if g["comparison"] == f"C {B.MINUS} B-md" and g["block"] == "6")
    assert (both["status"], both["cause"]) == ("missing", "first value unknown; second value unknown")
    inv = next(g for g in got if g["comparison"] == f"C {B.MINUS} A" and g["block"] == "4")
    assert inv["cause"] == "first row invalid; second row invalid"


def test_tc_f3_rows_unit_blocks_as_integers_and_the_token_column_only(fm):
    """Item 7: `f3_rows(pairs, measures, schedule, matrix)` over twelve blocks (2 before 10): blocks ascending as integers, pairs then missing,
    the `strict_compliance` rows of pairs.csv ignored; block 11 has an unknown A, block 12 an invalid C."""
    sched = [(4 * b + p + 1, b + 1, p + 1, cond) for b in range(12) for p, cond in enumerate(B.ORDERS[b % 6])]
    tokens = {(b, c): 100 * b + 17 * B.CONDITIONS.index(c) * (1 + b % 2) for b in range(1, 13) for c in B.CONDITIONS}
    tokens[(11, "A")] = "unknown"
    invalid = {r for r, b, _, c in sched if (b, c) == (12, "C")}
    schedule = [{"row": str(r), "block": str(b), "position": str(p), "condition": c} for r, b, p, c in sched]
    measures = []
    for r, b, _, c in sched:
        if r in invalid:
            measures.append({"row": str(r), "block": str(b), "condition": c, "valid": "no", "output_tokens": ""})
        else:
            measures.append({"row": str(r), "block": str(b), "condition": c, "valid": "yes", "output_tokens": str(tokens[(b, c)])})
    rows = {(b, c): r for r, b, _, c in sched}
    pairs = []
    for first, second in B.COMPARISONS:
        for b in range(1, 13):
            r1, r2 = rows[(b, first)], rows[(b, second)]
            if r1 in invalid or r2 in invalid or "unknown" in (tokens[(b, first)], tokens[(b, second)]):
                continue
            pairs.append({"comparison": f"{first} {B.MINUS} {second}", "column": "output_tokens", "block": str(b), "first_row": str(r1),
                          "second_row": str(r2), "first_value": str(tokens[(b, first)]), "second_value": str(tokens[(b, second)])})
    pairs.insert(3, {"comparison": f"C {B.MINUS} A", "column": "strict_compliance", "block": "1", "first_row": "4", "second_row": "3",
                     "first_value": "yes", "second_value": "no"})
    got = confirmatory.f3_rows(pairs, measures, schedule, fm)
    assert isinstance(got, list) and len(got) == 72, len(got)
    want = f3_want_rows(tokens, invalid, tuple(range(1, 13)), sched)
    for g, wnt in zip(got, want):
        g = txt(g)
        assert tuple(got[0]) == confirmatory.F3_COLUMNS
        for k, v in wnt.items():
            assert g[k] == v, (g, k, v)


def test_tc_f3_svg_panels_zero_lines_circles_labels_and_missing_marks(res6):
    """Item 7: `f3.svg` parsed: six `<g class="panel" data-comparison>` in `COMPARISONS` order, each one `<line class="zero">`, a
    `<circle class="pair" data-block data-difference>` per pair and a `<text class="label">` holding its block, a `<text class="missing"
    data-block>` per missing block; `cy` is y = 20 + 200(max - d)/(max - min) over the differences and 0, two decimals, so a larger difference is
    higher (smaller y); the zero line is at y of 0 (`y1` = `y2`)."""
    _, a, _ = res6
    root = T.parse_svg(a / "f3.svg")
    panels = T.cls(root, "g", "panel")
    assert [p.get("data-comparison") for p in panels] == [f"{f} {B.MINUS} {s}" for f, s in B.COMPARISONS]
    exp = T.f3_expected(T.TOKENS6, T.INVALID6)
    for panel in panels:
        pairs, missing = exp[panel.get("data-comparison")]
        diffs = [d for *_, d in pairs]
        zero = T.cls(panel, "line", "zero")
        assert len(zero) == 1 and zero[0].get("y1") == zero[0].get("y2") == T.y_of(0, diffs)
        circles = T.cls(panel, "circle", "pair")
        assert [(c.get("data-block"), c.get("data-difference")) for c in circles] == [(str(b), str(d)) for b, *_, d in pairs]
        for c, (b, *_, d) in zip(circles, pairs):
            assert c.get("cy") == T.y_of(d, diffs), (panel.get("data-comparison"), b)
        ys = sorted((float(c.get("cy")), int(c.get("data-difference"))) for c in circles)
        assert [d for _, d in ys] == sorted((d for *_, d in pairs), reverse=True)
        assert sorted("".join(t.itertext()).strip() for t in T.cls(panel, "text", "label")) == sorted(str(b) for b, *_ in pairs)
        assert sorted(t.get("data-block") for t in T.cls(panel, "text", "missing")) == sorted(str(b) for b, _ in missing)


def test_tc_f3_svg_with_every_difference_zero_puts_everything_at_y_120(mk):
    """Item 7: max = min (every difference 0, so the set with 0 is {0}): y = 120.00 for the circles and the zero line."""
    tokens = {(b, c): 1000 for b in T.BLOCKS6 for c in B.CONDITIONS}
    w = mk(schedule=B.SCHEDULE6, tokens=tokens)
    folder = accepted(w, run(w, "results"))
    root = T.parse_svg(folder / "f3.svg")
    panels = T.cls(root, "g", "panel")
    assert len(panels) == 6
    for panel in panels:
        circles = T.cls(panel, "circle", "pair")
        assert len(circles) == 6 and all(c.get("cy") == "120.00" and c.get("data-difference") == "0" for c in circles)
        zero = T.cls(panel, "line", "zero")
        assert len(zero) == 1 and zero[0].get("y1") == zero[0].get("y2") == "120.00"
    assert all(r["difference"] == "0" for r in T.read_dicts(folder / "f3.csv"))


def test_tc_f3_svg_function_is_given_rows_and_comparisons():
    """Item 7: `svg.f3_svg(rows, comparisons)` gives a document that parses and holds a panel per comparison given, in the order given."""
    comps = [f"{f} {B.MINUS} {s}" for f, s in B.COMPARISONS]
    got = svg.f3_svg([], comps[:2])
    assert isinstance(got, str) and got.strip()
    import xml.etree.ElementTree as ET
    root = ET.fromstring(got)
    assert [p.get("data-comparison") for p in T.cls(root, "g", "panel")] == comps[:2]
    assert all(len(T.cls(p, "line", "zero")) == 1 for p in T.cls(root, "g", "panel"))


# ====================================================================================================== item 8: R4 beside H3
def read_r4(folder):
    return ({r["measure"]: r for r in T.read_dicts(folder / "r4.csv")}, T.read_table(folder / "r4_blocks.csv"))


def test_tc_r4_blocks_membership_reasons_ratios_and_commits(res6):
    """Item 8, DEVIATIONS row 7: per block ascending its C and B-hook rows; block 4's C row invalid; block 5's B-hook reasoning tokens
    unavailable; block 6 an unknown C output-token count and a zero B-hook reasoning count (a zero denominator, in the order of the item);
    blocks 1-3 are in the common subset, ratios C/B-hook exact (a zero numerator kept as `0`)."""
    _, a, _ = res6
    header, rows = T.read_table(a / "r4_blocks.csv")
    assert header[:11] == ["level", "decision_date", "block", "c_key", "b_hook_key", "c_classify_commit", "c_score_commit",
                           "b_hook_classify_commit", "b_hook_score_commit", "included", "reasons"] and len(header) == 14
    for name, col in zip(("visible_bytes", "output_tokens", "reasoning_tokens"), header[11:]):
        assert name in col, header
    assert [r[2] for r in rows] == ["1", "2", "3", "4", "5", "6"]
    d = [dict(zip(header, r)) for r in rows]
    assert [(x["included"]) for x in d] == ["yes", "yes", "yes", "no", "no", "no"]
    assert [r[11:] for r in rows] == [["3", "3", "3"], ["0.5", "3", "0"], ["5", "0.5", "0.25"], ["", "", ""], ["", "", ""], ["", "", ""]]
    split = lambda s: [x for x in re.split(r";\s*", s) if x]
    assert [split(x["reasons"]) for x in d] == [[], [], [], ["C row invalid"], ["reasoning_tokens unavailable in B-hook"],
                                                ["output_tokens unknown in C", "reasoning_tokens 0 in B-hook"]]
    assert (d[0]["c_key"], d[0]["b_hook_key"], d[1]["c_key"], d[1]["b_hook_key"]) == ("k04", "k01", "k05", "k08")
    assert d[3]["b_hook_key"] == "k14" and d[5]["c_key"] == "k23"
    assert (d[0]["c_classify_commit"], d[0]["c_score_commit"], d[0]["b_hook_classify_commit"], d[0]["b_hook_score_commit"]) == \
        (B.CLASSIFY, B.SCORE, B.CLASSIFY, B.SCORE)
    assert (d[3]["c_classify_commit"], d[3]["c_score_commit"]) == ("", "")
    assert (d[3]["b_hook_classify_commit"], d[3]["b_hook_score_commit"]) == (B.CLASSIFY, B.SCORE)


def test_tc_r4_csv_has_the_three_medians_n_blocks_exclusions_and_potential_selection(res6):
    """Item 8: one row per measure in the item's order; the medians of {3, 1/2, 5}, {3, 3, 1/2} and {3, 0, 1/4} are 3, 3 and 0.25; `n` 3,
    `blocks` `1 2 3`, `excluded` 3; the subset is not H3's pairs.csv blocks (1, 2, 3, 5): `potential_selection` `yes`; `beside` as the item says;
    no estimate, interval, letter, reading or rank column."""
    _, a, _ = res6
    header, rows = T.read_table(a / "r4.csv")
    assert header == ["level", "decision_date", "measure", "n", "median", "cause", "blocks", "excluded", "potential_selection", "beside"]
    assert not [c for c in header if re.search(r"estimate|interval|letter|reading|rank|lower|upper", c)]
    got = [dict(zip(header, r)) for r in rows]
    assert [g["measure"] for g in got] == ["visible_bytes", "output_tokens", "reasoning_tokens"]
    assert [g["median"] for g in got] == ["3", "3", "0.25"]
    for g in got:
        assert (g["n"], g["cause"], g["blocks"], g["excluded"], g["potential_selection"], g["beside"]) == \
            ("3", "", "1 2 3", "3", "yes", "H3: the official estimate in t3.csv, unchanged")


def test_tc_r4_potential_selection_is_no_when_the_subset_is_exactly_h3s_blocks(mk):
    """Item 8: H3's pairs.csv rows left to blocks 1, 2, 3 (block 5's dropped): the common subset is exactly them: `no`."""
    w = world6(mk, pairs_drop=lambda comparison, column, b: comparison == f"C {B.MINUS} B-hook" and column == "output_tokens" and b == 5)
    folder = accepted(w, run(w, "results"))
    got, _ = read_r4(folder)
    assert len(got) == 3 and all(g["potential_selection"] == "no" for g in got.values())


def test_tc_r4_with_no_common_block_is_undefined_with_its_cause(mk):
    """Item 8, R8: every B-hook output-token count unavailable: no block is common; each measure's row has `n` 0, median `undefined`, cause
    `no common blocks`, no blocks, `excluded` 6; the blocks table lists the six excluded with empty ratios."""
    over = {r: {**T.EXTRACT6.get(r, {}), "output_tokens": B.m(None, "unavailable", "no client record")} for r in (1, 8, 11, 14, 18, 24)}
    w = world6(mk, extract_over={**T.EXTRACT6, **over})
    folder = accepted(w, run(w, "results"))
    got, (header, rows) = read_r4(folder)
    assert len(got) == 3
    for g in got.values():
        assert (g["n"], g["median"], g["cause"], g["blocks"], g["excluded"], g["potential_selection"]) == ("0", "undefined", "no common blocks", "", "6", "yes")
    assert [r[header.index("included")] for r in rows] == ["no"] * 6 and all(r[11:] == ["", "", ""] for r in rows)


def test_tc_r4_is_kept_apart_from_h3s_official_estimate(mk, tmp_path):
    """Item 8, R18: `r4.csv`, `r4_blocks.csv` and `h3_bytes.csv` do not read T3: two worlds identical but for H3's row of `cells.csv` give the
    same three files byte for byte, and different `t3.csv`."""
    def edit(rows):
        for r in rows:
            if r["confirmatory"] == "true" and r["column"] == "output_tokens":
                r.update(estimate="0.5", lower="0.25", upper="0.75", letter="E", text="E", reading="changed")
        return rows
    folders = []
    for name, cells_edit in (("w1", None), ("w2", edit)):
        (tmp_path / name).mkdir()
        w = World(tmp_path / name, B.make_template(tmp_path / f"{name}-t" / "repo"),
                  schedule=B.SCHEDULE6, tokens=T.TOKENS6, invalid_rows=T.INVALID6, extract_over=T.EXTRACT6, cells_edit=cells_edit)
        folders.append(accepted(w, run(w, "results")))
    for name in ("r4.csv", "r4_blocks.csv", "h3_bytes.csv", "t3.csv"):
        assert (folders[0] / name).is_file() and (folders[1] / name).is_file(), name
    for name in ("r4.csv", "r4_blocks.csv", "h3_bytes.csv"):
        assert (folders[0] / name).read_bytes() == (folders[1] / name).read_bytes(), name
    assert (folders[0] / "t3.csv").read_bytes() != (folders[1] / "t3.csv").read_bytes()


def make_r4_inputs(ot_bh_unavailable=False):
    conds = ("A", "B-hook", "B-md", "C")
    sched = [(4 * (b - 1) + i + 1, b, i + 1, c) for b in range(1, 6) for i, c in enumerate(conds)]
    schedule = [{"row": str(r), "block": str(b), "position": str(p), "condition": c} for r, b, p, c in sched]
    measures = [{"row": str(r), "block": str(b), "condition": c, "valid": "yes"} for r, b, p, c in sched]
    vb = {1: (2, 1), 2: (3, 1), 3: (1, 4), 4: (5, 2), 5: (7, 0)}
    ot = {1: (4, 2), 2: (9, 3), 3: (8, 8), 4: (1, 2), 5: (1, 1)}
    rt = {1: (6, 3), 2: (0, 5), 3: (7, 1), 4: (2, 4), 5: (3, 3)}
    runs = []
    for r, b, p, c in sched:
        meas = {"output_tokens": B.m(9), "reasoning_tokens": B.m(9), "visible_bytes": B.m(9)}
        if c in ("C", "B-hook"):
            i = 0 if c == "C" else 1
            meas = {"visible_bytes": B.m(vb[b][i]), "output_tokens": B.m(ot[b][i]), "reasoning_tokens": B.m(rt[b][i])}
            if c == "B-hook" and ot_bh_unavailable:
                meas["output_tokens"] = B.m(None, "unavailable", "x")
        runs.append({"key": f"k{r}", "row": str(r), "block": str(b), "condition": c, "classify_commit": "c1", "score_commit": "s1", "measures": meas})
    return runs, measures, schedule


def test_tc_r4_unit_even_n_median_is_the_mean_of_the_two_middle_ratios():
    """Item 8: `r4(runs, measures, schedule, h3_blocks, label)` on five blocks, block 5 with a B-hook visible-byte count of 0 (`visible_bytes 0
    in B-hook`): the subset is blocks 1-4; the ratios {2, 3, 1/4, 5/2}, {2, 3, 1, 1/2}, {2, 0, 7, 1/2} have medians 9/4, 3/2 and 5/4 (n = 4, the
    mean of the two middle values); `potential_selection` `no` for H3's blocks {1, 2, 3, 4}, `yes` for {1, 2, 3, 4, 5}."""
    runs, measures, schedule = make_r4_inputs()
    got = cost.r4(runs, measures, schedule, {1, 2, 3, 4}, levels.label)
    assert isinstance(got, tuple) and len(got) == 2 and len(got[0]) == 3 and len(got[1]) == 5, got
    summary = [txt(r) for r in got[0]]
    assert [r["measure"] for r in summary] == ["visible_bytes", "output_tokens", "reasoning_tokens"]
    assert [r["median"] for r in summary] == ["2.25", "1.5", "1.25"]
    for r in summary:
        assert (r["level"], r["decision_date"], r["n"], r["cause"], r["blocks"], r["excluded"], r["potential_selection"], r["beside"]) == \
            (POST, "2026-12-15", "4", "", "1 2 3 4", "1", "no", "H3: the official estimate in t3.csv, unchanged")
    blocks = [txt(r) for r in got[1]]
    assert [b["block"] for b in blocks] == ["1", "2", "3", "4", "5"]
    assert [list(b.values())[-3:] for b in blocks] == [["2", "2", "2"], ["3", "3", "0"], ["0.25", "1", "7"], ["2.5", "0.5", "0.5"], ["", "", ""]]
    assert blocks[4]["included"] == "no" and re.split(r";\s*", blocks[4]["reasons"]) == ["visible_bytes 0 in B-hook"]
    assert (blocks[0]["c_key"], blocks[0]["b_hook_key"], blocks[0]["c_classify_commit"], blocks[0]["b_hook_score_commit"]) == ("k4", "k2", "c1", "s1")
    again = cost.r4(runs, measures, schedule, {1, 2, 3, 4, 5}, levels.label)
    assert len(again[0]) == 3 and all(txt(r)["potential_selection"] == "yes" for r in again[0])


def test_tc_r4_unit_empty_subset_is_undefined():
    """Item 8, R8: with every B-hook output-token count unavailable no block is common: `undefined`, `no common blocks`, n 0, `excluded` 5."""
    runs, measures, schedule = make_r4_inputs(ot_bh_unavailable=True)
    got = cost.r4(runs, measures, schedule, {1, 2, 3, 4}, levels.label)
    assert len(got) == 2 and len(got[0]) == 3, got
    for r in map(txt, got[0]):
        assert (r["n"], r["median"], r["cause"], r["blocks"], r["excluded"]) == ("0", "undefined", "no common blocks", "", "5")


def h3_runs():
    runs = []
    for r, c in ((1, "B-hook"), (2, "C"), (3, "A")):
        meas = {n: B.m(10 * r + i) for i, n in enumerate(cost.H3_BYTES_MEASURES[:5])}
        meas["duplication_factor"] = B.m(None, "undefined", "no governed write bytes")
        runs.append({"key": f"k{r}", "row": str(r), "block": "1", "condition": c, "classify_commit": "c1", "score_commit": "s1", "measures": meas})
    runs[1]["measures"]["visible_bytes_wrote"] = B.m(None, "unknown", "classification unknown")
    runs[1]["measures"]["duplication_factor"] = B.m(2.5)
    return runs


def test_tc_h3_bytes_unit_rows_per_run_and_measure_with_their_levels():
    """Item 8: `h3_bytes(runs, label)`: valid C and B-hook runs only (the A run left out), schedule order, six rows per run in the item's order;
    `value` empty unless known (an unknown count and an `undefined` duplication factor have none, with availability and cause); the levels:
    `visible_bytes` preregistered exploratory, the other five post-registration 2026-12-15."""
    got = cost.h3_bytes(h3_runs(), levels.label)
    assert isinstance(got, list) and len(got) == 12, got
    rows = [txt(r) for r in got]
    assert [r["measure"] for r in rows] == list(cost.H3_BYTES_MEASURES) * 2
    assert [r["key"] for r in rows] == ["k1"] * 6 + ["k2"] * 6
    assert (rows[0]["level"], rows[0]["decision_date"]) == (PRE, "") and (rows[1]["level"], rows[1]["decision_date"]) == (POST, "2026-12-15")
    assert (rows[0]["value"], rows[0]["availability"], rows[0]["cause"]) == ("10", "available", "")
    assert (rows[5]["value"], rows[5]["availability"], rows[5]["cause"]) == ("", "undefined", "no governed write bytes")
    assert (rows[8]["value"], rows[8]["availability"], rows[8]["cause"]) == ("", "unknown", "classification unknown")
    assert (rows[11]["value"], rows[11]["availability"]) == ("2.5", "available")
    assert (rows[0]["row"], rows[0]["block"], rows[0]["condition"], rows[0]["classify_commit"], rows[0]["score_commit"]) == ("1", "1", "B-hook", "c1", "s1")


def test_tc_h3_bytes_csv_rows_levels_and_undefined_duplication_factor(res6):
    """Item 8: per valid C and B-hook run in schedule order (rows 1, 4, 5, 8, 10, 11, 14, 17, 18, 23, 24: eleven runs), six rows each; the
    visible-byte counts of the hand table; `duplication_factor` `undefined` with its cause and no value (row 10's is 2.5); row 11's
    `visible_bytes_wrote` unknown with no value."""
    _, a, _ = res6
    rows = T.read_dicts(a / "h3_bytes.csv")
    runs = [1, 4, 5, 8, 10, 11, 14, 17, 18, 23, 24]
    assert len(rows) == 66
    assert [(r["row"], r["measure"]) for r in rows] == [(str(n), m_) for n in runs for m_ in cost.H3_BYTES_MEASURES]
    by = {(int(r["row"]), r["measure"]): r for r in rows}
    assert by[(1, "visible_bytes")]["value"] == "100" and by[(4, "visible_bytes")]["value"] == "300" and by[(14, "visible_bytes_wrote")]["value"] == "214"
    assert (by[(1, "duplication_factor")]["value"], by[(1, "duplication_factor")]["availability"], by[(1, "duplication_factor")]["cause"]) == \
        ("", "undefined", "no governed write bytes")
    assert (by[(10, "duplication_factor")]["value"], by[(10, "duplication_factor")]["availability"]) == ("2.5", "available")
    assert (by[(11, "visible_bytes_wrote")]["value"], by[(11, "visible_bytes_wrote")]["availability"],
            by[(11, "visible_bytes_wrote")]["cause"]) == ("", "unknown", "classification unknown")
    assert by[(4, "visible_bytes")]["key"] == "k04" and by[(4, "visible_bytes")]["condition"] == "C" and by[(4, "visible_bytes")]["block"] == "1"
    assert by[(4, "visible_bytes")]["classify_commit"] == B.CLASSIFY and by[(4, "visible_bytes")]["score_commit"] == B.SCORE


# ====================================================================================================== item 9: T6
T6_NAMES = list(cost.T6_MEASURES) + [f"injected.{c}.{f}" for c in cost.INJECTED_CATEGORIES for f in cost.INJECTED_FIELDS]


def expected_value(row, block, cond, name):
    """(value, availability, cause) of a measure of the six-block world, from the hand tables."""
    over = T.EXTRACT6.get(row, {})
    if name in over:
        mm = over[name]
        return mm["value"], mm["availability"], mm["cause"]
    if name == "output_tokens":
        tok = T.TOKENS6[(block, cond)]
        return (None, "unknown", "the token check failed") if tok == "unknown" else (tok, "available", None)
    return B.default_numbers(row, cond)[name], "available", None


def expected_t6():
    out = []
    for row, block, _, cond in T.valid_rows6():
        for name in cost.T6_MEASURES:
            v, av, ca = expected_value(row, block, cond, name)
            out.append({"key": B.key_of(row), "row": str(row), "block": str(block), "condition": cond, "measure": name,
                        "value": "" if v is None else str(v), "availability": av, "cause": ca or "",
                        "within": "output_tokens" if name == "reasoning_tokens" else "", "classify_commit": B.CLASSIFY, "score_commit": B.SCORE})
        inj = T.EXTRACT6.get(row, {}).get("injected_by_category") or B.m(B.default_injected(row, cond))
        for cat in cost.INJECTED_CATEGORIES:
            for f in cost.INJECTED_FIELDS:
                if inj["availability"] != "available":
                    v, av, ca = "", inj["availability"], inj["cause"]
                else:
                    v, av, ca = str(inj["value"].get(cat, {}).get(f, 0)), "available", ""
                out.append({"key": B.key_of(row), "row": str(row), "block": str(block), "condition": cond, "measure": f"injected.{cat}.{f}",
                            "value": v, "availability": av, "cause": ca, "within": "", "classify_commit": B.CLASSIFY, "score_commit": B.SCORE})
    return out


def test_tc_t6_csv_rows_order_within_injected_categories_and_unknowns(res6):
    """Item 9, R17: per valid run in schedule order (22 runs), the nine measures then `injected.<category>.<field>` for the five categories
    (`client record` left out) and five fields; `within` `output_tokens` for `reasoning_tokens` only; an unknown output-token count carried with
    its availability and cause and no value; a category absent from a known map is a measured 0; an unavailable map gives all 25 rows its
    availability and cause."""
    _, a, _ = res6
    got = T.read_dicts(a / "t6.csv")
    want = expected_t6()
    assert len(want) == 22 * 34 == len(got)
    assert [g["measure"] for g in got[:34]] == T6_NAMES
    for g, wnt in zip(got, want):
        for k, v in wnt.items():
            assert g[k] == v, (g, k, v)
    assert not [g for g in got if g["measure"].startswith("injected.client record")]
    c4 = {g["measure"]: g for g in got if g["row"] == "4"}
    assert c4["injected.hook output.count"]["value"] == "2" and c4["injected.hook output.content_bytes"]["value"] == "104"
    assert c4["injected.announcement.count"] == {**c4["injected.announcement.count"], "value": "0", "availability": "available", "cause": ""}
    a6 = [g for g in got if g["row"] == "6" and g["measure"].startswith("injected.")]
    assert len(a6) == 25 and all((g["value"], g["availability"], g["cause"]) == ("", "unavailable", "no client record") for g in a6)
    tok = next(g for g in got if g["row"] == "20" and g["measure"] == "output_tokens")
    assert (tok["value"], tok["availability"], tok["cause"]) == ("", "unknown", "the token check failed")


def t6_input(row, cond, injected):
    meas = {n: B.m(v) for n, v in B.default_numbers(row, cond).items() if n in cost.T6_MEASURES}
    meas["output_tokens"] = B.m(1000 + row)
    meas["injected_by_category"] = injected
    return {"key": f"k{row}", "row": str(row), "block": "1", "condition": cond, "classify_commit": "c1", "score_commit": "s1", "measures": meas}


def test_tc_t6_unit_absent_category_is_zero_and_an_unknown_map_is_carried():
    """Item 9: `t6(runs, label)`: 34 rows per run; a known map with one category: the others a measured `0`; an unknown map: its 25 rows
    carry its availability and cause."""
    runs = [t6_input(4, "C", B.m({"denial": {"count": 3, "content_bytes": 7, "content_unavailable": 1, "rendered_bytes": 9, "rendered_unavailable": 0}})),
            t6_input(6, "A", B.m(None, "unknown", "classification unknown"))]
    got = cost.t6(runs, levels.label)
    assert isinstance(got, list) and len(got) == 68, got
    rows = [txt(r) for r in got]
    assert [r["measure"] for r in rows[:34]] == T6_NAMES == [r["measure"] for r in rows[34:]]
    assert all((r["level"], r["decision_date"]) == (PRE, "") for r in rows)
    by = {r["measure"]: r for r in rows[:34]}
    assert [by[f"injected.denial.{f}"]["value"] for f in cost.INJECTED_FIELDS] == ["3", "7", "1", "9", "0"]
    assert [by[f"injected.reminder.{f}"]["value"] for f in cost.INJECTED_FIELDS] == ["0"] * 5
    assert by["injected.reminder.count"]["availability"] == "available"
    assert by["reasoning_tokens"]["within"] == "output_tokens" and by["turns"]["within"] == ""
    assert (by["output_tokens"]["value"], by["turns"]["value"]) == ("1004", "6")
    for r in rows[34:]:
        if r["measure"].startswith("injected."):
            assert (r["value"], r["availability"], r["cause"]) == ("", "unknown", "classification unknown")


def test_tc_t6_summary_csv_per_condition_and_measure_with_hand_quantiles(res6):
    """Item 9: `t6_summary.csv`: per condition of `CONDITIONS` (A, B-hook, B-md, C) and measure in `t6.csv`'s order, `describe.numeric` over its
    valid runs (a value not known is missing): output tokens A {900, 1000, 1000, 1100, 1200}, B-hook six values, B-md {900, 1020, 1100, 1300}
    with two unknown, C {100, 400, 600, 900} with one; turns (row + 2, a known 0 in A, apart from missing); B-md's unavailable rest of
    local time `unavailable` in the five statistics with `missing` 6."""
    _, a, _ = res6
    header, rows = T.read_table(a / "t6_summary.csv")
    assert header == ["level", "decision_date", "condition", "measure", "n", "missing", "median", "q1", "q3", "min", "max"]
    got = {(r[2], r[3]): dict(zip(header, r)) for r in rows}
    assert len(rows) == 4 * 34 == len(got)
    assert [(r[2], r[3]) for r in rows] == [(c, n) for c in B.CONDITIONS for n in T6_NAMES]

    def stats(cond, name, **want):
        g = got[(cond, name)]
        for k, v in want.items():
            assert g[k] == v, (cond, name, k, g)
    stats("A", "output_tokens", n="5", missing="0", median="1000", q1="1000", q3="1100", min="900", max="1200")
    stats("B-hook", "output_tokens", n="6", missing="0", median="400", q1="225", q3="650", min="150", max="800")
    stats("B-md", "output_tokens", n="4", missing="2", median="1060", q1="990", q3="1150", min="900", max="1300")
    stats("C", "output_tokens", n="4", missing="1", median="500", q1="325", q3="675", min="100", max="900")
    stats("A", "turns", n="5", missing="0", median="11", q1="8", q3="21", min="0", max="23")
    stats("B-md", "turns", n="6", missing="0", median="14.5", q1="10.25", q3="20.25", min="4", max="24")
    stats("B-hook", "turns", n="6", missing="0", median="14.5", q1="10.75", q3="19", min="3", max="26")
    stats("C", "turns", n="5", missing="0", median="12", q1="7", q3="19", min="6", max="25")
    stats("B-md", "rest_of_local_time_ms", n="0", missing="6", median="unavailable", q1="unavailable", q3="unavailable",
          min="unavailable", max="unavailable")
    stats("A", "injected.denial.count", n="4", missing="1", median="0", min="0", max="0")
    stats("C", "injected.hook output.count", n="5", missing="0", median="2", min="2", max="2")
