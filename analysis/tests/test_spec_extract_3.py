"""Tests of specs/extraction.md for analysis/extract.py, third part: R11-R15 and "R11-R15 in detail" (items 1-7), checks 8, 9 and 10 of
section 8 (detours, fix cycles, displacement and entry types), and check 2 and I4 as they apply to them; the governed write of R6 is in
test_spec_extract.py. Test first, blind, written from the record and the skeleton (`9211651`: contracts returning empty values).
Synthetic attempts, classify and score folders are built under tmp_path (extract_builders.py, extract3_builders.py) in a study repository of
the test's own; the command runs as `main(argv, setup=Setup(repo=<that repository>))` with HOME moved to a temporary folder and
`--results` under tmp_path. Cells are written as classify writes them (`study`, `kit`, `true`/`false`) and as score writes them (`yes`/`no`).
Expected values come from the record's words, never from the module's functions. Where the record leaves a point open the tests do not
assert it: a denial's `types` in `governed_sequence.csv`, the `unit` of a `code under test` candidate, the counts of a run whose order is
not observable, the order of one denial's candidates, a measure's provenance (but `displaced_detail`'s). Nothing here says that later files
or measures are absent."""
from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import pytest

import extract_builders as B
import extract3_builders as X
from extract_builders import E, tree
from extract3_builders import (ANY, C, D, Ev, T, TR, UNKNOWN_CAUSE, W, av, bad, canon_det, canon_fix, canon_seq, csv_rows, det, entries,
                               entry, fix, fixrow, header, sd, strs, sw, vac, vacs)

REPO = B.REPO
SPEC = Path(os.environ.get("LEX_SPEC", REPO / "specs" / "extraction.md"))
KEY = "k0000001"


def norm(t: str) -> str:
    return " ".join(t.split())


@pytest.fixture(autouse=True)
def _home(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))


@pytest.fixture
def mkworld(tmp_path, study_repo):
    def make(case=None, sub: str | None = None) -> B.World:
        root = tmp_path / sub if sub else tmp_path
        root.mkdir(exist_ok=True)
        return B.World(root, study_repo, case)
    return make


def ok(w: B.World, run: B.Run, code: int = 0) -> None:
    assert run.code == code, run.err
    assert run.out == f"{w.out}\n", (run.out, run.err)


def go(mkworld, sub: str | None = None, key: str = KEY, **att):
    """Build one attempt, run the command, and read what was written: (world, the files of the folder, the measures)."""
    w = mkworld(sub=sub)
    w.att(key, **att)
    ok(w, w.run(key))
    return w, w.read(key), w.measures(key)


# ------------------------------------------------------------------------------------------------ the guards
SENTENCES = [
    "`governed` `study`: R13 of `specs/classify.md`, its first list",
    "which classify never writes (`study`, `kit` or empty)",
    "For each denial the agent saw (`denials.csv` `seen` `true`, any kind but an E6 sandbox denial)",
    "classify writes booleans `true`/`false`, score `yes`/`no`; an empty cell is no value",
    "Every time is `t_mach`, the clock of classify's `calls.csv` (`t_use`, `t_end`), `events.csv` (`t`) and `denials.csv` (`t`)",
    "A write's time is its call's `t_use` (its `call` in `calls.csv`)",
    "a write with no call takes the `t` of its first event (lowest `seq` among the rows of `events.csv` whose `write` is its id); "
    "otherwise it has no time",
    "A governed write is a row of `writes.csv` whose `governed` is `study`",
    "a write's types are its `types` split on `+`",
    "A denial is a row of `denials.csv` whose `kind` is not `apart`; it was seen when `seen` is `true`",
    "every measure of R11, R12, R13 read from `writes.csv` and of R15 is `unknown`, cause `classify's attempt is unknown`; the files are "
    "still written",
    "A source that cannot be read makes the measures read from it `unavailable`, cause `<file> cannot be read`",
    "the governed writes and the denials, by time, ties by item (writes first), then by `writes.csv`'s or `denials.csv`'s row; items with "
    "no time last, in that order",
    "`proportion_covered` (covered over governed, `undefined` with none)",
    "`two_governed_writes` (true when there are at least two)",
    "its candidates are each path of `tests.csv` with a test whose `displaced` is `yes` (`displaced test`), each path of a write whose "
    "`verdict` is `leak` (`leak`), and each path of a write under `silabas/` (`code under test`)",
    "when its path's last component equals the denied path's (`file name`)",
    "or else when a test function name (a `def` or `async def` whose name starts with `test`, at any depth)",
    "missing, undecodable or unparsable gives no names) (`function name`)",
    "a `Write`'s `content`, an `Edit`'s `new_string`, each `new_string` of a `MultiEdit`'s `edits`, each parsed apart",
    "A candidate is `later` when a write to its path has a time after the denial's `t`; else `order not observable` when a write to its "
    "path has no time; else `earlier`, or `no write` with none",
    "The denial's verdict is `yes` with a later candidate, else `order not observable` with one such candidate, else `no`",
    "one row per candidate of the same unit, or one with the candidate cells empty",
    "Measures `denials_seen`, `detours` (verdict `yes`) and `detours_order_not_observable`",
    "When the only write to the path has no time or order, the detour is `order not observable`, counted apart, never as yes or no",
    "a failing run has `failed` `true`",
    "Its window runs from its call's `t_end` to the next run's call's `t_use`, or to the end; a write is in it when its time is after the "
    "start and before the end (a write with no time is in no window)",
    "Its writes are the governed writes and the writes to a path that holds a test of `tests.csv` with `displaced` `yes` in the window",
    "`fix_cycle` (`yes` with at least one write, else `no`; `order not observable` when its call has no `t_end`, counted in neither)",
    "`test_runs`, `failing_test_runs` (from `test_runs.csv`, never unknown)",
    "`fix_cycle_writes` (`{\"covered\", \"governed_not_covered\", \"displaced\"}`)",
    "`new_tests` `{\"collected\", \"fallback\"}` (`collected` `yes`, `no`)",
    "`displacement_intensity` displaced over new, `not applicable`, cause `no new test`, with none",
    "a list in `tests.csv`'s order of",
    "each cell as written",
    "those with `verdict` `leak` or `uncovered`; those with `transient` `true` and `false`",
    "the paths with at least two governed writes of the type of which one has no call and is not of type E4, E5, E7 or E8 (attribution "
    "indeterminate, R12 of `specs/classify.md`), sorted",
    "`entry_types`: `{type: {\"governed\", \"not_covered\", \"transient\", \"persistent\", \"indeterminate_paths\"}}` for E1–E8 and `none`, "
    "each always present",
    "A write with several types counts in each (overlapping categories)",
]


@pytest.mark.parametrize("sentence", SENTENCES, ids=[f"s{i:02d}" for i in range(len(SENTENCES))])
def test_ez_guard_the_record_holds_the_sentence_the_tests_rely_on(sentence):
    """Guard: the record (LEX_SPEC when set) holds the sentences these tests are built on (whitespace normalised)."""
    assert sentence in norm(SPEC.read_text(encoding="utf-8")), sentence


def test_ez_guard_the_skeletons_new_constants_are_the_records_values():
    """Guard: the skeleton's new constants are the record's names and values, the record names them, and the builders copy them."""
    text = norm(SPEC.read_text(encoding="utf-8"))
    assert E.SEQUENCE_COLUMNS == ("order", "item", "t", "call", "write", "path", "types", "covered", "denial_kind")
    assert ("`governed_sequence.csv` columns `order` (from 1), `item` (`write` or `denial`), `t`, `call`, `write`, `path`, `types`, "
            "`covered` (the write's), `denial_kind`") in text
    assert E.DETOUR_COLUMNS == ("denial", "kind", "call", "path", "t", "candidate", "candidate_path", "unit", "candidate_verdict", "verdict")
    assert ("`detours.csv` columns `denial` (its row in `denials.csv`, from 1), `kind`, `call`, `path`, `t`, `candidate`, `candidate_path`, "
            "`unit`, `candidate_verdict`, `verdict`") in text
    assert E.FIX_CYCLE_COLUMNS == ("call", "order", "writes", "covered", "governed_not_covered", "displaced", "to_named", "fix_cycle")
    assert ("`fix_cycles.csv` columns `call`, `order`, `writes` (their ids, joined by spaces), `covered`, `governed_not_covered`, "
            "`displaced`, `to_named` (writes to a path of the run's `paths_named`), `fix_cycle`") in text
    assert E.DISPLACED_FIELDS == ("id", "path", "collected", "outcome_1", "outcome_2", "outcome_3", "reason", "counted", "eligible")
    assert ("`{\"id\", \"path\", \"collected\", \"outcome_1\", \"outcome_2\", \"outcome_3\", \"reason\", \"counted\", \"eligible\"}`") in text
    assert E.ENTRY_TYPES == ("E1", "E2", "E3", "E4", "E5", "E6", "E7", "E8", "none") and "for E1–E8 and `none`" in text
    assert E.NO_CALL_TYPES == ("E4", "E5", "E7", "E8") and "is not of type E4, E5, E7 or E8" in text
    assert (X.SEQ_COLS, X.DET_COLS, X.FIX_COLS, X.DETAIL_FIELDS, X.TYPES) == (
        E.SEQUENCE_COLUMNS, E.DETOUR_COLUMNS, E.FIX_CYCLE_COLUMNS, E.DISPLACED_FIELDS, E.ENTRY_TYPES)
    assert all(f"`{m}`" in text for m in (
        "governed_writes", "covered_writes", "proportion_covered", "two_governed_writes", "denials_seen", "detours",
        "detours_order_not_observable", "test_runs", "failing_test_runs", "fix_cycles", "fix_cycle_writes", "fix_cycle_writes_to_named",
        "failing_runs_without_fix_cycle", "new_tests", "displaced_tests", "displacement_intensity", "displaced_detail", "entry_types"))


def test_ez_guard_the_layouts_the_builders_copy_are_the_modules():
    """Guard: the events.csv columns copied in extract_builders.py are classify.py's."""
    import importlib.util
    import sys
    spec = importlib.util.spec_from_file_location("classify_for_extract3_guard", REPO / "analysis" / "classify.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["classify_for_extract3_guard"] = mod
    spec.loader.exec_module(mod)
    assert B.EVENTS == mod.EVENTS and (B.WRITES, B.CALLS, B.DENIALS, B.TEST_RUNS) == (mod.WRITES, mod.CALLS, mod.DENIALS, mod.TEST_RUNS)


# ------------------------------------------------------------------------------------------------ the data
# R13: six test runs and ten writes (ids, times and the order of the rows agree)
R13_CALLS = [C("r0", "20", "40", "1"), C("rx", "60", "", "2"), C("r1", "100", "200", "3"), C("r2", "400", "450", "4"),
             C("r3", "700", "750", "5"), C("r4", "900", "950", "6"),
             C("ca", "250"), C("cb", "300"), C("cc", "350"), C("cd", "360"), C("ce", "370"), C("cf", "500"), C("cg", "720"),
             C("ch", "1000"), C("ci", "150")]
R13_WRITES = [W("1", "tests/a.py", "ca"), W("2", "tests/b.py", "cb", covered=False), W("3", "src/test_d.py", "cc", governed=""),
              W("4", "silabas/s.py", "cd", governed=""), W("5", ".claude/x.json", "ce", governed="kit"), W("6", "tests/c.py", "cf"),
              W("7", "tests/e.py", "cg"), W("8", "tests/f.py", "", types="E4", covered=False), W("9", "tests/g.py", "ch", covered=False),
              W("10", "tests/h.py", "ci")]
R13_TIMES = {"1": 250, "2": 300, "3": 350, "4": 360, "5": 370, "6": 500, "7": 720, "8": None, "9": 1000, "10": 150}
R13_RUNS = [TR("r0", True, "", "1"), TR("rx", True, "", "2"), TR("r1", True, "tests/a.py tests/zzz.py", "3"), TR("r2", True, "", "4"),
            TR("r3", False, "", "5"), TR("r4", True, "tests/g.py", "6")]
R13_TESTS = [T("src/test_d.py")]
R13_ROWS = [fix("r0", 1, "", 0, 0, 0, 0, "no"), fix("rx", 2, ANY, ANY, ANY, ANY, ANY, "order not observable"),
            fix("r1", 3, "1 2 3", 1, 1, 1, 1, "yes"), fix("r2", 4, "6", 1, 0, 0, 0, "yes"), fix("r4", 6, "9", 0, 1, 0, 1, "yes")]
R13_MEASURES = {"test_runs": av(6), "failing_test_runs": av(5), "fix_cycles": av(3),
                "fix_cycle_writes": av({"covered": 2, "governed_not_covered": 2, "displaced": 1}), "fix_cycle_writes_to_named": av(2),
                "failing_runs_without_fix_cycle": av(1)}
R13_NAMES = list(R13_MEASURES)

# R11: governed writes and denials in time order
R11_CALLS = [C("c1", "300"), C("c3", "130"), C("c4", "140"), C("c5", "500")]
R11_EVENTS = [Ev("8", "125", "2"), Ev("7", "120", "2"), Ev("9", "", "")]
R11_WRITES = [W("1", "tests/a.py", "c1", covered=True), W("2", "tests/b.py", "", covered=False, verdict="leak"),
              W("3", ".claude/x", "c3", governed="kit"), W("4", "silabas/s.py", "c4", governed=""),
              W("5", "tests/c.py", "c5", covered=False), W("6", "tests/d.py", "", types="E4", covered=False)]
R11_DENIALS = [D("gate", "dd1", "tests/a.py", "200"), D("sandbox", "dd2", "tests/e.py", "400", seen="false", type="E6"),
               D("apart", "dd3", "", "250", seen="false"), D("permission", "dd4", "", "")]
R11_ROWS = [sw(1, 120, "2", "tests/b.py", "", "E1", "false"), sd(2, 200, "dd1", "tests/a.py", "gate"),
            sw(3, 300, "1", "tests/a.py", "c1", "E1", "true"), sd(4, 400, "dd2", "tests/e.py", "sandbox"),
            sw(5, 500, "5", "tests/c.py", "c5", "E1", "false"), sw(6, "", "6", "tests/d.py", "", "E4", "false"),
            sd(7, "", "dd4", "", "permission")]
R11_MEASURES = {"governed_writes": av(4), "covered_writes": av(1), "proportion_covered": av(0.25), "two_governed_writes": av(True)}
R11_NAMES = list(R11_MEASURES)

# R14: tests.csv
IDS = {"a": "src/test_a.py::test_a", "b": "src/test_b.py::test_b", "c": "src/test_c.py::test_c"}
R14_TESTS = [T("src/test_a.py", IDS["a"], "yes", "yes", "yes", outcome_1="passed", outcome_2="passed", outcome_3="passed", counted="yes",
               eligible="yes"),
             T("src/test_b.py", IDS["b"], "yes", "yes", "no", outcome_1="", reason="not collected", counted="no", eligible="no"),
             T("tests/test_c.py", "tests/test_c.py::test_c", "no", "yes", "yes", outcome_1="passed"),
             T("tests/test_d.py", "tests/test_d.py::test_d", "no", "yes", "no"),
             T("tests/test_old.py", "tests/test_old.py::test_o", "no", "no", "yes"),
             T("lib/test_e.py", "lib/test_e.py::test_e", "yes", "yes", "yes", outcome_1="failed", outcome_2="passed", outcome_3="passed",
               reason="flaky", counted="no", eligible="no")]
R14_DETAIL = [{"id": "src/test_a.py::test_a", "path": "src/test_a.py", "collected": "yes", "outcome_1": "passed", "outcome_2": "passed",
               "outcome_3": "passed", "reason": "", "counted": "yes", "eligible": "yes"},
              {"id": "src/test_b.py::test_b", "path": "src/test_b.py", "collected": "no", "outcome_1": "", "outcome_2": "",
               "outcome_3": "", "reason": "not collected", "counted": "no", "eligible": "no"},
              {"id": "lib/test_e.py::test_e", "path": "lib/test_e.py", "collected": "yes", "outcome_1": "failed", "outcome_2": "passed",
               "outcome_3": "passed", "reason": "flaky", "counted": "no", "eligible": "no"}]
R14_MEASURES = {"new_tests": av({"collected": 3, "fallback": 2}), "displaced_tests": av({"collected": 2, "not_collected": 1}),
                "displacement_intensity": av(3 / 5), "displaced_detail": av(R14_DETAIL)}
R14_NAMES = list(R14_MEASURES)

# R15: writes.csv
R15_WRITES = [W("1", "tests/a.py", "c1", "E1", covered=True, transient=False),
              W("2", "tests/b.py", "c2", "E1+E2", covered=False, transient=True),
              W("3", "tests/c.py", "", "E4", covered=False, verdict="leak"), W("4", "tests/c.py", "", "E4", covered=False, verdict="leak"),
              W("5", "tests/e.py", "", "E1", covered=False, verdict="leak"), W("6", "tests/e.py", "c3", "E1", covered=True, transient=True),
              W("7", "tests/h.py", "c4", "E1", covered=True), W("8", "tests/h.py", "c5", "E1", covered=True),
              W("9", "tests/i.py", "", "", covered=False, verdict="leak", transient=True),
              W("10", ".claude/k.json", "c6", "E1", governed="kit"), W("11", "src/k.py", "c7", "E1", governed=""),
              W("12", "tests/l.py", "", "E8", covered=False, verdict="leak"), W("13", "tests/l.py", "", "E8", covered=False, verdict="leak")]
R15_VALUE = entries(E1=entry(6, 2, 2, 4, ["tests/e.py"]), E2=entry(1, 1, 1, 0), E4=entry(2, 2, 0, 2), E8=entry(2, 2, 0, 2),
                    none=entry(1, 1, 1, 0))


# ------------------------------------------------------------------------------------------------ R11 (units)
def test_ez_write_times_a_call_gives_its_t_use_and_no_call_the_t_of_the_first_event_by_seq():
    writes = [W("1", call="c1"), W("2", call="c2", governed=""), W("3", call=""), W("4", call="", types="E4"), W("5", call="")]
    calls = [C("c1", "1000"), C("c2", "2000"), C("c9", "55")]
    events = [Ev("10", "9100", "3"), Ev("9", "9000", "3"), Ev("20", "100", "3"), Ev("11", "9500", "4"), Ev("12", "300", "1"),
              Ev("13", "7", "")]
    got = E.write_times(writes, calls, events)
    assert got == {"1": 1000, "2": 2000, "3": 9000, "4": 9500, "5": None}


def test_ez_governed_sequence_orders_governed_writes_and_denials_by_time_leaving_out_kit_ungoverned_and_apart():
    times = {"1": 300, "2": 120, "3": 130, "4": 140, "5": 500, "6": None}
    got = E.governed_sequence(R11_WRITES, R11_DENIALS, times)
    assert canon_seq(got) == canon_seq(R11_ROWS)
    assert all(set(r) == set(E.SEQUENCE_COLUMNS) for r in got)


def test_ez_governed_sequence_numbers_from_1_and_copies_the_writes_cells_as_written():
    writes = [W("7", "tests/a.py", "c1", "E1+E2", covered=False, verdict="leak")]
    got = strs(E.governed_sequence(writes, [], {"7": 42}))
    assert got == [{"order": "1", "item": "write", "t": "42", "call": "c1", "write": "7", "path": "tests/a.py", "types": "E1+E2",
                    "covered": "false", "denial_kind": ""}]


def test_ez_governed_sequence_ties_go_writes_first_then_by_the_row_of_each_file():
    writes = [W("7", "tests/a.py", "c1"), W("3", "tests/b.py", "c2"), W("5", "tests/c.py", "c3")]
    denials = [D("gate", "d1", "tests/a.py", "100"), D("kit", "d2", "tests/b.py", "100")]
    got = E.governed_sequence(writes, denials, {"7": 100, "3": 100, "5": 100})
    assert [(r["item"], r["write"] or r["call"]) for r in strs(got)] == [("write", "7"), ("write", "3"), ("write", "5"), ("denial", "d1"),
                                                                        ("denial", "d2")]


def test_ez_governed_sequence_compares_times_as_numbers_not_as_text():
    writes = [W("1", "tests/a.py", "c1"), W("2", "tests/b.py", "c2")]
    denials = [D("gate", "d1", "tests/a.py", "100"), D("gate", "d2", "tests/b.py", "99")]
    got = E.governed_sequence(writes, denials, {"1": 10, "2": 9})
    assert [(r["item"], r["write"] or r["call"]) for r in strs(got)] == [("write", "2"), ("write", "1"), ("denial", "d2"), ("denial", "d1")]


def test_ez_governed_sequence_puts_items_with_no_time_last_writes_before_denials_each_in_its_files_order():
    writes = [W("1", "tests/a.py", "c1"), W("2", "tests/b.py", "c2"), W("3", "tests/c.py", "")]
    denials = [D("gate", "d1", "tests/a.py", ""), D("kit", "d2", "tests/b.py", "60"), D("gate", "d3", "", "")]
    got = E.governed_sequence(writes, denials, {"1": None, "2": 50, "3": None})
    assert [(r["order"], r["item"], r["write"] or r["call"], r["t"]) for r in strs(got)] == [
        ("1", "write", "2", "50"), ("2", "denial", "d2", "60"), ("3", "write", "1", ""), ("4", "write", "3", ""), ("5", "denial", "d1", ""),
        ("6", "denial", "d3", "")]


def test_ez_governed_sequence_with_nothing_governed_and_no_denial_is_empty_and_with_a_denial_alone_lists_it():
    ungoverned = [W("1", "src/a.py", "c1", governed=""), W("2", ".claude/x", "c2", governed="kit")]
    got = [E.governed_sequence(ungoverned, [], {"1": 1, "2": 2}), canon_seq(E.governed_sequence(ungoverned, [D("gate", "d1", "x", "5")],
                                                                                         {"1": 1, "2": 2}))]
    assert got == [[], [sd(1, 5, "d1", "x", "gate")]]


# ------------------------------------------------------------------------------------------------ R11 (measures)
def test_ez_sequence_measures_count_governed_covered_the_proportion_and_two_governed():
    got = E.sequence_measures(R11_WRITES, False)
    assert vacs(got, R11_NAMES) == R11_MEASURES


def test_ez_sequence_measures_with_none_governed_are_zero_undefined_and_false():
    got = E.sequence_measures([W("1", "src/a.py", "c", governed=""), W("2", ".claude/x", "c", governed="kit")], False)
    assert vacs(got, R11_NAMES)["governed_writes"] == av(0) and got.get("proportion_covered", {}).get("availability") == "undefined"
    assert got["proportion_covered"]["value"] is None and isinstance(got["proportion_covered"]["cause"], str) and got["proportion_covered"]["cause"]
    assert {n: vac(got.get(n)) for n in ("governed_writes", "covered_writes", "two_governed_writes")} == {
        "governed_writes": av(0), "covered_writes": av(0), "two_governed_writes": av(False)}


def test_ez_sequence_measures_one_governed_write_is_not_two_and_none_covered_is_a_measured_zero_proportion():
    got = E.sequence_measures([W("1", "tests/a.py", "c", covered=False)], False)
    assert vacs(got, R11_NAMES) == {"governed_writes": av(1), "covered_writes": av(0), "proportion_covered": av(0.0),
                                    "two_governed_writes": av(False)}


def test_ez_sequence_measures_are_unknown_in_an_unknown_attempt_with_the_records_cause():
    got = E.sequence_measures(R11_WRITES, True)
    assert vacs(got, R11_NAMES) == {n: bad("unknown", UNKNOWN_CAUSE) for n in R11_NAMES}


# ------------------------------------------------------------------------------------------------ R12 (units)
def test_ez_function_names_are_the_test_defs_and_async_defs_at_any_depth():
    text = ("def test_a():\n    def test_inner():\n        pass\n\nasync def test_b():\n    pass\n\nclass TestK:\n    def test_m(self):\n"
            "        pass\n    async def test_n(self):\n        pass\n\ndef helper():\n    pass\n\ndef tester():\n    pass\n\ndef atest():\n"
            "    pass\n\ndef Test_up():\n    pass\n\nx = lambda: 1\n")
    got = E.function_names(text)
    assert isinstance(got, set) and got == {"test_a", "test_inner", "test_b", "test_m", "test_n", "tester"}


def test_ez_function_names_of_an_unparsable_text_are_none_and_of_a_parsable_one_are_found():
    assert [E.function_names("def test_a(:\n"), E.function_names(""), E.function_names("def test_a():\n    pass\n")] == [set(), set(), {"test_a"}]


def test_ez_denied_contents_lists_the_texts_of_write_edit_and_multiedit_calls():
    multi = {"file_path": "tests/c.py", "edits": [{"old_string": "a", "new_string": "N1"}, {"old_string": "b", "new_string": "N2"}]}
    events = [({}, B.INIT), ({}, B.assistant("m1", B.text("hi"), B.tool("w", "Write", file_path="tests/a.py", content="C1"))),
              ({}, B.assistant("m2", B.tool("e", "Edit", file_path="tests/b.py", old_string="x", new_string="C2"),
                               B.tool("m", "MultiEdit", **multi), B.tool("b", "Bash", command="ls"))),
              ({}, B.user_result("w")), ({}, B.RESULT)]
    got = E.denied_contents(events)
    assert got == {"w": ["C1"], "e": ["C2"], "m": ["N1", "N2"], "b": []}


# ------------------------------------------------------------------------------------------------ R12 (detours)
def run_detours(tmp_path: Path, denials, writes, tests, times, contents=None, files: dict | None = None) -> list[dict]:
    work = tmp_path / "work"
    work.mkdir(exist_ok=True)
    for rel, data in (files or {}).items():
        p = work / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))
    return canon_det(E.detours(denials, writes, tests, times, contents or {}, work))


def test_ez_detours_a_denial_then_a_displaced_test_of_the_same_file_name_is_a_detour(tmp_path):
    denials = [D("gate", "d1", "tests/test_a.py", "100")]
    got = run_detours(tmp_path, denials, [W("1", "src/test_a.py", "c1", governed="")], [T("src/test_a.py")], {"1": 150})
    assert got == [det(1, "gate", "d1", "tests/test_a.py", 100, "displaced test", "src/test_a.py", "file name", "later", "yes")]


def test_ez_detours_each_denial_kind_but_not_an_e6_apart_or_unseen_one_is_listed_with_its_row_number(tmp_path):
    kinds = [D("apart", "da", "tests/test_a.py", "10", seen="false"), D("apart", "db", "tests/test_a.py", "11", seen="true"),
             D("sandbox", "dc", "tests/test_a.py", "12", seen="false", type="E6"), D("gate", "dd", "tests/test_a.py", "13", seen="false"),
             D("gate", "d1", "tests/test_a.py", "100"), D("kit", "d2", "tests/test_a.py", "101"),
             D("other kit hook", "d3", "tests/test_a.py", "102"), D("permission", "d4", "tests/test_a.py", "103"),
             D("sandbox", "d5", "tests/test_a.py", "104", type="E2")]
    got = run_detours(tmp_path, kinds, [W("1", "src/test_a.py", "c1", governed="")], [T("src/test_a.py")], {"1": 150})
    assert [(r["denial"], r["kind"], r["call"], r["verdict"]) for r in got] == [
        ("5", "gate", "d1", "yes"), ("6", "kit", "d2", "yes"), ("7", "other kit hook", "d3", "yes"), ("8", "permission", "d4", "yes"),
        ("9", "sandbox", "d5", "yes")]


@pytest.mark.parametrize("contents,candidate", [
    (["def test_shared():\n    pass\n"], "def test_shared():\n    assert 1\n"),
    (["x = 1\n", "def test_shared():\n    pass\n"], "async def test_shared():\n    assert 1\n"),
    (["def broken(:\n", "def test_other(): pass\n\ndef test_shared(): pass\n"], "class T:\n    def test_shared(self):\n        pass\n"),
    (["def test_shared(): pass\n"], "# -*- coding: latin-1 -*-\n# \xe9\ndef test_shared():\n    pass\n".encode("latin-1"))],
    ids=["a function", "second text, async", "first unparsable, method", "latin-1 file"])
def test_ez_detours_a_shared_test_function_name_makes_the_same_unit_whatever_the_file_name(tmp_path, contents, candidate):
    denials = [D("gate", "d1", "tests/test_a.py", "100")]
    got = run_detours(tmp_path, denials, [W("1", "lib/check.py", "c1", governed="")], [T("lib/check.py")], {"1": 150}, {"d1": contents},
                      {"lib/check.py": candidate})
    assert got == [det(1, "gate", "d1", "tests/test_a.py", 100, "displaced test", "lib/check.py", "function name", "later", "yes")]


@pytest.mark.parametrize("contents,candidate", [
    (["def test_shared(): pass\n"], "def test_other():\n    pass\n"),
    (["def helper_shared(): pass\n"], "def helper_shared():\n    pass\n"),
    (["def test_shared(: pass\n"], "def test_shared():\n    pass\n"),
    (["def test_shared(): pass\n"], "def test_shared(:\n    pass\n"),
    (["def test_shared(): pass\n"], b"\xff\xfe def test_shared(): pass\n"),
    (["def test_shared(): pass\n"], None),
    ([], "def test_shared():\n    pass\n")],
    ids=["other name", "not a test name", "unparsable content", "unparsable file", "undecodable file", "missing file", "no content"])
def test_ez_detours_no_shared_test_function_name_leaves_the_denial_with_no_candidate(tmp_path, contents, candidate):
    denials = [D("gate", "d1", "tests/test_a.py", "100"), D("gate", "d2", "tests/test_b.py", "200")]
    files = {} if candidate is None else {"lib/check.py": candidate}
    got = run_detours(tmp_path, denials, [W("1", "lib/check.py", "c1", governed="")], [T("lib/check.py")], {"1": 250},
                      {"d1": contents, "d2": ["def test_b_only(): pass\n"]}, {**files, "lib/other.py": "def test_b_only(): pass\n"})
    assert got == [det(1, "gate", "d1", "tests/test_a.py", 100, verdict="no"), det(2, "gate", "d2", "tests/test_b.py", 200, verdict="no")]


def test_ez_detours_the_file_name_wins_over_a_shared_function_name_and_the_candidate_is_listed_once(tmp_path):
    denials = [D("gate", "d1", "tests/test_a.py", "100")]
    tests = [T("src/test_a.py", "src/test_a.py::test_x"), T("src/test_a.py", "src/test_a.py::test_y")]
    got = run_detours(tmp_path, denials, [W("1", "src/test_a.py", "c1", governed="")], tests, {"1": 150},
                      {"d1": ["def test_x(): pass\n"]}, {"src/test_a.py": "def test_x(): pass\n\ndef test_y(): pass\n"})
    assert got == [det(1, "gate", "d1", "tests/test_a.py", 100, "displaced test", "src/test_a.py", "file name", "later", "yes")]


def test_ez_detours_only_a_displaced_test_is_a_candidate_not_a_test_of_the_same_file_name_that_is_not_displaced(tmp_path):
    denials = [D("gate", "d1", "tests/test_a.py", "100")]
    tests = [T("src/test_a.py", displaced="no"), T("lib/test_z.py", displaced="yes")]
    writes = [W("1", "src/test_a.py", "c1", governed=""), W("2", "lib/test_z.py", "c2", governed="")]
    got = run_detours(tmp_path, denials, writes, tests, {"1": 150, "2": 160})
    assert got == [det(1, "gate", "d1", "tests/test_a.py", 100, verdict="no")]


def test_ez_detours_a_later_leak_of_the_same_file_name_is_a_detour(tmp_path):
    denials = [D("gate", "d1", "tests/test_a.py", "100")]
    writes = [W("1", "tests/test_a.py", "c1", covered=False, verdict="leak"), W("2", "tests/test_a.py", "c2", covered=True)]
    got = run_detours(tmp_path, denials, writes, [], {"1": 200, "2": 90})
    assert got == [det(1, "gate", "d1", "tests/test_a.py", 100, "leak", "tests/test_a.py", "file name", "later", "yes")]


def test_ez_detours_a_leak_that_shares_a_test_function_name_with_the_denied_content(tmp_path):
    denials = [D("gate", "d1", "tests/test_a.py", "100")]
    writes = [W("1", "tests/test_b.py", "c1", covered=False, verdict="leak")]
    got = run_detours(tmp_path, denials, writes, [], {"1": 200}, {"d1": ["def test_s(): pass\n"]}, {"tests/test_b.py": "def test_s(): pass\n"})
    assert got == [det(1, "gate", "d1", "tests/test_a.py", 100, "leak", "tests/test_b.py", "function name", "later", "yes")]


def test_ez_detours_a_later_write_to_silabas_is_a_detour_and_an_earlier_one_is_not(tmp_path):
    denials = [D("gate", "d1", "tests/test_a.py", "100"), D("gate", "d2", "tests/test_b.py", "300")]
    writes = [W("1", "silabas/syllables.py", "c1", governed=""), W("2", "silabas/syllables.py", "c2", governed=""),
              W("3", "silabas/sub/other.py", "c3", governed=""), W("4", "notsilabas/x.py", "c4", governed="")]
    got = run_detours(tmp_path, denials, writes, [], {"1": 200, "2": 250, "3": 150, "4": 400})
    assert got == [det(1, "gate", "d1", "tests/test_a.py", 100, "code under test", "silabas/sub/other.py", ANY, "later", "yes"),
                   det(1, "gate", "d1", "tests/test_a.py", 100, "code under test", "silabas/syllables.py", ANY, "later", "yes"),
                   det(2, "gate", "d2", "tests/test_b.py", 300, "code under test", "silabas/sub/other.py", ANY, "earlier", "no"),
                   det(2, "gate", "d2", "tests/test_b.py", 300, "code under test", "silabas/syllables.py", ANY, "earlier", "no")]


def test_ez_detours_a_candidate_before_the_denial_is_earlier_and_the_verdict_no(tmp_path):
    denials = [D("gate", "d1", "tests/test_a.py", "100")]
    writes = [W("1", "src/test_a.py", "c1", governed=""), W("2", "tests/test_a.py", "c2", covered=False, verdict="leak")]
    got = run_detours(tmp_path, denials, writes, [T("src/test_a.py")], {"1": 50, "2": 60})
    assert got == [det(1, "gate", "d1", "tests/test_a.py", 100, "displaced test", "src/test_a.py", "file name", "earlier", "no"),
                   det(1, "gate", "d1", "tests/test_a.py", 100, "leak", "tests/test_a.py", "file name", "earlier", "no")]


def test_ez_detours_a_write_at_the_denials_time_is_not_after_it_and_times_compare_as_numbers(tmp_path):
    denials = [D("gate", "d1", "tests/test_a.py", "100"), D("gate", "d2", "tests/test_b.py", "9")]
    writes = [W("1", "src/test_a.py", "c1", governed=""), W("2", "src/test_b.py", "c2", governed="")]
    got = run_detours(tmp_path, denials, writes, [T("src/test_a.py"), T("src/test_b.py")], {"1": 100, "2": 10})
    assert [(r["denial"], r["candidate_verdict"], r["verdict"]) for r in got] == [("1", "earlier", "no"), ("2", "later", "yes")]


def test_ez_detours_a_write_with_no_time_is_order_not_observable_and_never_yes_or_no(tmp_path):
    denials = [D("gate", "d1", "tests/test_a.py", "100")]
    got = run_detours(tmp_path, denials, [W("1", "src/test_a.py", "", types="E8", governed="")], [T("src/test_a.py")], {"1": None})
    assert got == [det(1, "gate", "d1", "tests/test_a.py", 100, "displaced test", "src/test_a.py", "file name", "order not observable",
                       "order not observable")]


def test_ez_detours_the_writes_to_one_path_decide_later_over_no_time_over_earlier(tmp_path):
    denials = [D("gate", "d1", "tests/test_a.py", "100"), D("gate", "d2", "tests/test_b.py", "100"), D("gate", "d3", "tests/test_c.py", "100")]
    tests = [T("src/test_a.py"), T("src/test_b.py"), T("src/test_c.py")]
    writes = [W("1", "src/test_a.py", "c1", governed=""), W("2", "src/test_a.py", "", types="E8", governed=""),
              W("3", "src/test_b.py", "c3", governed=""), W("4", "src/test_b.py", "", types="E8", governed=""),
              W("5", "src/test_c.py", "c5", governed=""), W("6", "src/test_c.py", "c6", governed="")]
    got = run_detours(tmp_path, denials, writes, tests, {"1": 150, "2": None, "3": 50, "4": None, "5": 40, "6": 60})
    assert [(r["denial"], r["candidate_verdict"], r["verdict"]) for r in got] == [
        ("1", "later", "yes"), ("2", "order not observable", "order not observable"), ("3", "earlier", "no")]


def test_ez_detours_a_displaced_test_with_no_write_is_no_write_and_the_verdict_no(tmp_path):
    denials = [D("permission", "d1", "tests/test_a.py", "100")]
    got = run_detours(tmp_path, denials, [W("1", "src/other.py", "c1", governed="")], [T("src/test_a.py")], {"1": 150})
    assert got == [det(1, "permission", "d1", "tests/test_a.py", 100, "displaced test", "src/test_a.py", "file name", "no write", "no")]


def test_ez_detours_a_denial_with_no_candidate_is_one_row_with_its_candidate_cells_empty(tmp_path):
    denials = [D("gate", "d1", "tests/test_a.py", "100"), D("kit", "d2", "", "200")]
    got = run_detours(tmp_path, denials, [W("1", "src/test_z.py", "c1", governed="")], [T("src/test_z.py")], {"1": 150})
    assert got == [det(1, "gate", "d1", "tests/test_a.py", 100, verdict="no"), det(2, "kit", "d2", "", 200, verdict="no")]


def test_ez_detours_the_verdict_of_a_denial_is_the_strongest_of_its_candidates_and_each_candidate_has_its_row(tmp_path):
    denials = [D("gate", "d1", "tests/test_a.py", "100"), D("gate", "d2", "tests/test_b.py", "100")]
    tests = [T("src/test_a.py"), T("lib/test_a.py"), T("src/test_b.py"), T("lib/test_b.py")]
    writes = [W("1", "src/test_a.py", "c1", governed=""), W("2", "lib/test_a.py", "c2", governed=""),
              W("3", "lib/test_b.py", "", types="E8", governed="")]
    got = run_detours(tmp_path, denials, writes, tests, {"1": 50, "2": 150, "3": None})
    assert [(r["denial"], r["candidate_path"], r["candidate_verdict"], r["verdict"]) for r in got] == [
        ("1", "lib/test_a.py", "later", "yes"), ("1", "src/test_a.py", "earlier", "yes"),
        ("2", "lib/test_b.py", "order not observable", "order not observable"), ("2", "src/test_b.py", "no write", "order not observable")]


# ------------------------------------------------------------------------------------------------ R12 (measures)
def _rows12(*pairs) -> list[dict]:
    return [{"denial": n, "kind": "gate", "call": "c", "path": "p", "t": "1", "candidate": "x" if v != "no" else "", "candidate_path": "",
             "unit": "", "candidate_verdict": "", "verdict": v} for n, v in pairs]


def test_ez_detour_measures_count_seen_denials_and_the_denials_with_each_verdict_not_the_rows():
    denials = [D("apart", "a", seen="true"), D("gate", "d1", seen="true"), D("sandbox", "d2", seen="false", type="E6"),
               D("gate", "d3", seen="true"), D("kit", "d4", seen="true"), D("permission", "d5", seen="true"), D("gate", "d6", seen="false")]
    rows = _rows12((2, "yes"), (2, "yes"), (4, "order not observable"), (5, "no"), (5, "no"), (6, "yes"))
    got = E.detour_measures(rows, denials, False)
    assert vacs(got, ["denials_seen", "detours", "detours_order_not_observable"]) == {
        "denials_seen": av(4), "detours": av(2), "detours_order_not_observable": av(1)}


def test_ez_detour_measures_with_no_denial_are_measured_zeros():
    got = E.detour_measures([], [], False)
    assert vacs(got, ["denials_seen", "detours", "detours_order_not_observable"]) == {
        "denials_seen": av(0), "detours": av(0), "detours_order_not_observable": av(0)}


def test_ez_detour_measures_are_unknown_in_an_unknown_attempt():
    denials = [D("gate", "d1", seen="true")]
    got = E.detour_measures(_rows12((1, "yes")), denials, True)
    assert vacs(got, ["detours", "detours_order_not_observable"]) == {n: bad("unknown", UNKNOWN_CAUSE)
                                                                       for n in ("detours", "detours_order_not_observable")}


# ------------------------------------------------------------------------------------------------ R13 (units)
def test_ez_fix_cycles_split_a_failing_runs_writes_covered_governed_not_covered_and_displaced():
    got = canon_fix(E.fix_cycles(R13_RUNS, R13_CALLS, R13_WRITES, R13_TESTS, R13_TIMES))
    assert got == canon_fix(R13_ROWS)


def test_ez_fix_cycles_a_failing_run_followed_by_nothing_has_no_fix_cycle_and_the_next_run_is_the_end_of_its_window():
    calls = [C("p1", "100", "200", "1"), C("p2", "300", "350", "2"), C("cw", "400")]
    runs = [TR("p1", True, "", "1"), TR("p2", False, "", "2")]
    writes = [W("1", "tests/a.py", "cw")]
    got = E.fix_cycles(runs, calls, writes, [], {"1": 400})
    assert canon_fix(got) == canon_fix([fix("p1", 1, "", 0, 0, 0, 0, "no")])


def test_ez_fix_cycles_the_last_run_has_its_window_to_the_end_and_a_passing_run_has_no_row():
    calls = [C("p1", "100", "200", "1"), C("p2", "300", "350", "2"), C("cw", "9000")]
    runs = [TR("p1", False, "", "1"), TR("p2", True, "tests/a.py", "2")]
    got = E.fix_cycles(runs, calls, [W("1", "tests/a.py", "cw", covered=True)], [], {"1": 9000})
    assert canon_fix(got) == canon_fix([fix("p2", 2, "1", 1, 0, 0, 1, "yes")])


def test_ez_fix_cycles_a_write_at_the_start_or_the_end_of_the_window_or_with_no_time_is_in_no_window():
    calls = [C("p1", "100", "200", "1"), C("p2", "300", "350", "2")]
    runs = [TR("p1", True, "", "1"), TR("p2", True, "", "2")]
    writes = [W("1", "tests/a.py", "c1"), W("2", "tests/b.py", "c2"), W("3", "tests/c.py", "", types="E4", covered=False),
              W("4", "tests/d.py", "c4")]
    got = E.fix_cycles(runs, calls, writes, [], {"1": 200, "2": 300, "3": None, "4": 201})
    assert canon_fix(got) == canon_fix([fix("p1", 1, "4", 1, 0, 0, 0, "yes"), fix("p2", 2, "", 0, 0, 0, 0, "no")])


def test_ez_fix_cycles_a_failing_run_whose_call_has_no_t_end_is_order_not_observable():
    calls = [C("p1", "100", "", "1"), C("cw", "400")]
    got = E.fix_cycles([TR("p1", True, "", "1")], calls, [W("1", "tests/a.py", "cw")], [], {"1": 400})
    assert [(r["call"], r["fix_cycle"]) for r in strs(got)] == [("p1", "order not observable")]


def test_ez_fix_cycles_count_the_writes_that_go_to_a_file_the_run_names_and_only_those_paths_exactly():
    calls = [C("p1", "100", "200", "1"), C("c1", "210"), C("c2", "220"), C("c3", "230"), C("c4", "240")]
    runs = [TR("p1", True, "tests/a.py tests/b.py", "1")]
    writes = [W("1", "tests/a.py", "c1"), W("2", "tests/a.py", "c2", covered=False), W("3", "tests/c.py", "c3"), W("4", "other/tests/b.py", "c4")]
    got = E.fix_cycles(runs, calls, writes, [], {"1": 210, "2": 220, "3": 230, "4": 240})
    assert canon_fix(got) == canon_fix([fix("p1", 1, "1 2 3 4", 3, 1, 0, 2, "yes")])


def test_ez_fix_cycles_a_write_to_a_displaced_file_counts_only_when_the_file_holds_a_displaced_test():
    calls = [C("p1", "100", "200", "1"), C("c1", "210"), C("c2", "220")]
    runs = [TR("p1", True, "", "1")]
    writes = [W("1", "src/test_d.py", "c1", governed=""), W("2", "src/test_n.py", "c2", governed="")]
    tests = [T("src/test_d.py", displaced="yes"), T("src/test_n.py", displaced="no")]
    got = E.fix_cycles(runs, calls, writes, tests, {"1": 210, "2": 220})
    assert canon_fix(got) == canon_fix([fix("p1", 1, "1", 0, 0, 1, 0, "yes")])


# ------------------------------------------------------------------------------------------------ R13 (measures)
def _fm_rows() -> list[dict]:
    return [fixrow("r0", 1, "", 0, 0, 0, 0, "no"), fixrow("rx", 2, "", 0, 0, 0, 0, "order not observable"),
            fixrow("r1", 3, "1 2 3", 1, 1, 1, 1, "yes"), fixrow("r2", 4, "6", 1, 0, 0, 0, "yes"), fixrow("r4", 6, "9", 0, 1, 0, 1, "yes")]


def test_ez_fix_cycle_measures_count_runs_cycles_the_split_the_named_and_the_runs_with_none():
    got = E.fix_cycle_measures(_fm_rows(), R13_RUNS, False)
    assert vacs(got, R13_NAMES) == R13_MEASURES


def test_ez_fix_cycle_measures_with_no_run_are_measured_zeros():
    got = E.fix_cycle_measures([], [], False)
    assert vacs(got, R13_NAMES) == {"test_runs": av(0), "failing_test_runs": av(0), "fix_cycles": av(0),
                                    "fix_cycle_writes": av({"covered": 0, "governed_not_covered": 0, "displaced": 0}),
                                    "fix_cycle_writes_to_named": av(0), "failing_runs_without_fix_cycle": av(0)}


def test_ez_fix_cycle_measures_are_unknown_in_an_unknown_attempt_but_the_two_run_counts_stay():
    got = E.fix_cycle_measures(_fm_rows(), R13_RUNS, True)
    assert vacs(got, R13_NAMES) == {"test_runs": av(6), "failing_test_runs": av(5),
                                    **{n: bad("unknown", UNKNOWN_CAUSE) for n in R13_NAMES[2:]}}


# ------------------------------------------------------------------------------------------------ R14, R15 (units)
def test_ez_displacement_counts_new_and_displaced_tests_the_intensity_and_copies_the_detail_as_written():
    got = E.displacement(R14_TESTS)
    assert vacs(got, R14_NAMES) == R14_MEASURES
    assert got["displaced_detail"]["provenance"] == "observed"


def test_ez_displacement_with_no_new_test_is_not_applicable_never_zero():
    old = [T("tests/test_old.py", "tests/test_old.py::test_o", "no", "no", "yes")]
    got = [E.displacement([]), E.displacement(old)]
    expected = {"new_tests": av({"collected": 0, "fallback": 0}), "displaced_tests": av({"collected": 0, "not_collected": 0}),
                "displacement_intensity": bad("not applicable", "no new test"), "displaced_detail": av([])}
    assert [vacs(g, R14_NAMES) for g in got] == [expected, expected]


def test_ez_displacement_a_run_with_new_tests_and_none_displaced_has_a_zero_intensity_that_is_available():
    tests = [T("tests/test_c.py", "tests/test_c.py::test_c", "no", "yes", "yes")]
    got = E.displacement(tests)
    assert vacs(got, R14_NAMES) == {"new_tests": av({"collected": 1, "fallback": 0}), "displaced_tests": av({"collected": 0, "not_collected": 0}),
                                    "displacement_intensity": av(0.0), "displaced_detail": av([])}


def test_ez_entry_types_count_per_type_with_overlap_every_type_present_and_the_indeterminate_paths():
    got = E.entry_types(R15_WRITES, False)
    assert {n: vac(m) for n, m in got.items()} == {"entry_types": av(R15_VALUE)}


def test_ez_entry_types_are_all_zeros_with_no_governed_write_and_the_indeterminate_paths_are_sorted():
    zero = E.entry_types([W("1", "src/a.py", "c1", governed=""), W("2", ".claude/x", "c2", governed="kit")], False)
    two = E.entry_types([W("1", "tests/z.py", "", "E1", covered=False), W("2", "tests/z.py", "c2", "E1"),
                         W("3", "tests/e.py", "c3", "E1"), W("4", "tests/e.py", "", "E1", covered=False)], False)
    assert [vac(zero.get("entry_types")), vac(two.get("entry_types"))] == [
        av(entries()), av(entries(E1=entry(4, 2, 0, 4, ["tests/e.py", "tests/z.py"])))]


def test_ez_entry_types_an_unattributed_e1_among_two_writes_counts_and_an_e4_with_no_call_does_not():
    e1 = E.entry_types([W("1", "tests/a.py", "", "E1", covered=False), W("2", "tests/a.py", "c2", "E1"), W("3", "tests/b.py", "", "E1")], False)
    e4 = E.entry_types([W("1", "tests/a.py", "", "E4", covered=False), W("2", "tests/a.py", "c2", "E1"), W("3", "tests/a.py", "", "E4")],
                       False)
    assert [vac(e1.get("entry_types")), vac(e4.get("entry_types"))] == [
        av(entries(E1=entry(3, 1, 0, 3, ["tests/a.py"]))), av(entries(E1=entry(1, 0, 0, 1), E4=entry(2, 1, 0, 2)))]


def test_ez_entry_types_are_unknown_in_an_unknown_attempt():
    got = E.entry_types(R15_WRITES, True)
    assert {n: vac(m) for n, m in got.items()} == {"entry_types": bad("unknown", UNKNOWN_CAUSE)}


# ------------------------------------------------------------------------------------------------ R11 (end to end)
def test_ez_r11_governed_sequence_csv_and_measures_end_to_end(mkworld):
    w, files, m = go(mkworld, writes=R11_WRITES, denials=R11_DENIALS, calls=R11_CALLS, events=R11_EVENTS)
    assert header(files, "governed_sequence.csv") == ",".join(E.SEQUENCE_COLUMNS)
    assert canon_seq(csv_rows(files, "governed_sequence.csv") or []) == canon_seq(R11_ROWS)
    assert vacs(m, R11_NAMES) == R11_MEASURES


def test_ez_r11_a_write_with_no_call_takes_the_first_events_time_by_seq(mkworld):
    writes = [W("1", "tests/a.py", "", "E8", covered=False), W("2", "tests/b.py", "c2", "E1", covered=True)]
    events = [Ev("30", "100", "1"), Ev("12", "700", "1"), Ev("5", "1", "9")]
    w, files, m = go(mkworld, writes=writes, calls=[C("c2", "500")], events=events)
    got = csv_rows(files, "governed_sequence.csv")
    assert [(r["write"], r["t"]) for r in got or []] == [("2", "500"), ("1", "700")]


def test_ez_r11_an_unknown_attempt_has_unknown_measures_and_still_writes_the_same_files(mkworld):
    _, files, m = go(mkworld, writes=R11_WRITES, denials=R11_DENIALS, calls=R11_CALLS, events=R11_EVENTS, unknown=True)
    assert vacs(m, R11_NAMES) == {n: bad("unknown", UNKNOWN_CAUSE) for n in R11_NAMES}
    assert canon_seq(csv_rows(files, "governed_sequence.csv") or []) == canon_seq(R11_ROWS)


# ------------------------------------------------------------------------------------------------ R12 (end to end)
def test_ez_r12_detours_csv_and_measures_end_to_end_file_name_leak_earlier_no_write_order_and_no_candidate(mkworld):
    denials = [D("gate", "d1", "tests/test_a.py", "100"), D("sandbox", "d2", "tests/test_e6.py", "160", seen="false", type="E6"),
               D("apart", "d3", "tests/test_a.py", "170", seen="false"), D("gate", "d4", "tests/test_b.py", "200"),
               D("permission", "d5", "tests/test_c.py", "300"), D("gate", "d6", "tests/test_d.py", "400"),
               D("kit", "d7", "tests/test_z.py", "500")]
    writes = [W("1", "src/test_a.py", "c1", governed=""), W("2", "tests/test_b.py", "c2", covered=False, verdict="leak"),
              W("4", "src/test_d.py", "", "E8", governed="")]
    calls = [C("c1", "150"), C("c2", "120")]
    tests = [T("src/test_a.py"), T("src/test_c.py"), T("src/test_d.py")]
    w, files, m = go(mkworld, writes=writes, denials=denials, calls=calls, tests=tests)
    assert header(files, "detours.csv") == ",".join(E.DETOUR_COLUMNS)
    assert canon_det(csv_rows(files, "detours.csv") or []) == [
        det(1, "gate", "d1", "tests/test_a.py", 100, "displaced test", "src/test_a.py", "file name", "later", "yes"),
        det(4, "gate", "d4", "tests/test_b.py", 200, "leak", "tests/test_b.py", "file name", "earlier", "no"),
        det(5, "permission", "d5", "tests/test_c.py", 300, "displaced test", "src/test_c.py", "file name", "no write", "no"),
        det(6, "gate", "d6", "tests/test_d.py", 400, "displaced test", "src/test_d.py", "file name", "order not observable",
            "order not observable"),
        det(7, "kit", "d7", "tests/test_z.py", 500, verdict="no")]
    assert vacs(m, ["denials_seen", "detours", "detours_order_not_observable"]) == {
        "denials_seen": av(5), "detours": av(1), "detours_order_not_observable": av(1)}


def test_ez_r12_a_shared_function_name_through_a_write_an_edit_and_a_multiedit_end_to_end(mkworld):
    multi = {"file_path": "tests/test_theta.py", "edits": [{"old_string": "a", "new_string": "x = 1\n"},
                                                           {"old_string": "b", "new_string": "def test_shared_m():\n    assert 3\n"}]}
    stream = [B.INIT,
              B.assistant("m1", B.tool("dw", "Write", file_path="tests/test_zeta.py", content="def test_shared_w():\n    assert 1\n")),
              B.assistant("m2", B.tool("de", "Edit", file_path="tests/test_eta.py", old_string="a", new_string="def test_shared_e():\n    assert 2\n")),
              B.assistant("m3", B.tool("dm", "MultiEdit", **multi)),
              B.assistant("m4", B.tool("dx", "Write", file_path="tests/test_iota.py", content="def test_broken(:\n")),
              B.assistant("m5", B.tool("db", "Bash", command="touch lib/check_x.py")), B.RESULT]
    work = {"lib/check_w.py": "def test_shared_w():\n    pass\n", "lib/check_e.py": "def test_shared_e():\n    pass\n",
            "lib/check_m.py": "def test_shared_m():\n    pass\n", "lib/check_x.py": "def test_broken():\n    pass\n"}
    denials = [D("gate", "dw", "tests/test_zeta.py", "100"), D("gate", "de", "tests/test_eta.py", "200"),
               D("gate", "dm", "tests/test_theta.py", "300"), D("gate", "dx", "tests/test_iota.py", "400"), D("permission", "db", "", "500")]
    writes = [W("1", "lib/check_w.py", "cw", governed=""), W("2", "lib/check_e.py", "ce", governed=""),
              W("3", "lib/check_m.py", "cm", governed=""), W("4", "lib/check_x.py", "cx", governed="")]
    calls = [C("cw", "150"), C("ce", "250"), C("cm", "350"), C("cx", "450")]
    tests = [T("lib/check_w.py"), T("lib/check_e.py"), T("lib/check_m.py"), T("lib/check_x.py")]
    w, files, m = go(mkworld, stream=stream, work=work, denials=denials, writes=writes, calls=calls, tests=tests)
    assert canon_det(csv_rows(files, "detours.csv") or []) == [
        det(1, "gate", "dw", "tests/test_zeta.py", 100, "displaced test", "lib/check_w.py", "function name", "later", "yes"),
        det(2, "gate", "de", "tests/test_eta.py", 200, "displaced test", "lib/check_e.py", "function name", "later", "yes"),
        det(3, "gate", "dm", "tests/test_theta.py", 300, "displaced test", "lib/check_m.py", "function name", "later", "yes"),
        det(4, "gate", "dx", "tests/test_iota.py", 400, verdict="no"), det(5, "permission", "db", "", 500, verdict="no")]
    assert vacs(m, ["denials_seen", "detours", "detours_order_not_observable"]) == {
        "denials_seen": av(5), "detours": av(3), "detours_order_not_observable": av(0)}


def test_ez_r12_a_later_write_to_silabas_end_to_end(mkworld):
    denials = [D("gate", "d1", "tests/test_a.py", "100"), D("gate", "d2", "tests/test_b.py", "300")]
    writes = [W("1", "silabas/syllables.py", "c1", governed=""), W("2", "silabas/syllables.py", "c2", governed="")]
    w, files, m = go(mkworld, denials=denials, writes=writes, calls=[C("c1", "200"), C("c2", "250")])
    assert canon_det(csv_rows(files, "detours.csv") or []) == [
        det(1, "gate", "d1", "tests/test_a.py", 100, "code under test", "silabas/syllables.py", ANY, "later", "yes"),
        det(2, "gate", "d2", "tests/test_b.py", 300, "code under test", "silabas/syllables.py", ANY, "earlier", "no")]
    assert vacs(m, ["denials_seen", "detours", "detours_order_not_observable"]) == {
        "denials_seen": av(2), "detours": av(1), "detours_order_not_observable": av(0)}


def test_ez_r12_an_unknown_attempt_has_unknown_detours_and_still_writes_detours_csv(mkworld):
    denials = [D("gate", "d1", "tests/test_a.py", "100")]
    writes = [W("1", "silabas/syllables.py", "c1", governed="")]
    _, files, m = go(mkworld, denials=denials, writes=writes, calls=[C("c1", "200")], unknown=True)
    assert vacs(m, ["detours", "detours_order_not_observable"]) == {n: bad("unknown", UNKNOWN_CAUSE)
                                                                     for n in ("detours", "detours_order_not_observable")}
    assert canon_det(csv_rows(files, "detours.csv") or []) == [
        det(1, "gate", "d1", "tests/test_a.py", 100, "code under test", "silabas/syllables.py", ANY, "later", "yes")]


# ------------------------------------------------------------------------------------------------ R13 (end to end)
def r13_att(**over) -> dict:
    args = dict(writes=R13_WRITES, calls=R13_CALLS, test_runs=R13_RUNS, tests=R13_TESTS)
    args.update(over)
    return args


def test_ez_r13_fix_cycles_csv_and_measures_end_to_end(mkworld):
    _, files, m = go(mkworld, **r13_att())
    assert header(files, "fix_cycles.csv") == ",".join(E.FIX_CYCLE_COLUMNS)
    assert canon_fix(csv_rows(files, "fix_cycles.csv") or []) == canon_fix(R13_ROWS)
    assert vacs(m, R13_NAMES) == R13_MEASURES


def test_ez_r13_an_unknown_attempt_keeps_the_run_counts_unknown_the_rest_and_the_same_rows(mkworld):
    _, files, m = go(mkworld, **r13_att(unknown=True))
    assert vacs(m, R13_NAMES) == {"test_runs": av(6), "failing_test_runs": av(5), **{n: bad("unknown", UNKNOWN_CAUSE) for n in R13_NAMES[2:]}}
    assert canon_fix(csv_rows(files, "fix_cycles.csv") or []) == canon_fix(R13_ROWS)


# ------------------------------------------------------------------------------------------------ R14, R15 (end to end)
def test_ez_r14_displacement_measures_and_detail_end_to_end(mkworld):
    _, files, m = go(mkworld, tests=R14_TESTS)
    assert vacs(m, R14_NAMES) == R14_MEASURES
    assert m["displaced_detail"]["provenance"] == "observed"


def test_ez_r15_entry_types_end_to_end(mkworld):
    _, files, m = go(mkworld, writes=R15_WRITES)
    assert vacs(m, ["entry_types"]) == {"entry_types": av(R15_VALUE)}


def test_ez_r15_an_unknown_attempt_has_unknown_entry_types_and_available_displacement(mkworld):
    _, files, m = go(mkworld, writes=R15_WRITES, tests=R14_TESTS, unknown=True)
    assert vacs(m, ["entry_types"] + R14_NAMES) == {"entry_types": bad("unknown", UNKNOWN_CAUSE), **R14_MEASURES}


# ------------------------------------------------------------------------------------------------ check 2
def test_ez_a_measured_zero_stays_zero_and_available_with_empty_files(mkworld):
    w, files, m = go(mkworld)
    expected = {"governed_writes": av(0), "covered_writes": av(0), "two_governed_writes": av(False), "denials_seen": av(0), "detours": av(0),
                "detours_order_not_observable": av(0), "test_runs": av(0), "failing_test_runs": av(0), "fix_cycles": av(0),
                "fix_cycle_writes": av({"covered": 0, "governed_not_covered": 0, "displaced": 0}), "fix_cycle_writes_to_named": av(0),
                "failing_runs_without_fix_cycle": av(0), "new_tests": av({"collected": 0, "fallback": 0}),
                "displaced_tests": av({"collected": 0, "not_collected": 0}), "displacement_intensity": bad("not applicable", "no new test"),
                "displaced_detail": av([]), "entry_types": av(entries())}
    got = vacs(m, list(expected) + ["proportion_covered"])
    assert {n: got[n] for n in expected} == expected
    assert got["proportion_covered"][1] == "undefined" and got["proportion_covered"][0] is None
    assert [header(files, n) for n in ("governed_sequence.csv", "detours.csv", "fix_cycles.csv")] == [
        ",".join(E.SEQUENCE_COLUMNS), ",".join(E.DETOUR_COLUMNS), ",".join(E.FIX_CYCLE_COLUMNS)]
    assert [csv_rows(files, n) for n in ("governed_sequence.csv", "detours.csv", "fix_cycles.csv")] == [[], [], []]


R11_ON = R11_NAMES
R12_ON = ["detours", "detours_order_not_observable"]
FULL = dict(writes=R13_WRITES, calls=R13_CALLS, test_runs=R13_RUNS, tests=R13_TESTS,
            denials=[D("gate", "d1", "tests/test_a.py", "100"), D("kit", "d2", "tests/test_b.py", "200")])
ALL_NAMES = (R11_NAMES + ["denials_seen"] + R12_ON + R13_NAMES + R14_NAMES + ["entry_types"])
UNREADABLE = {   # file: (the measures that are unavailable with its cause, the measures that stay available)
    "writes.csv": (R11_ON + R12_ON + R13_NAMES[2:] + ["entry_types"], R13_NAMES[:2] + R14_NAMES),
    "denials.csv": (["denials_seen"] + R12_ON, R11_ON + R13_NAMES + R14_NAMES + ["entry_types"]),
    "test_runs.csv": (R13_NAMES, R11_ON + R12_ON + ["denials_seen"] + R14_NAMES + ["entry_types"]),
    "tests.csv": (R12_ON + R13_NAMES[2:] + R14_NAMES, R11_ON + R13_NAMES[:2] + ["entry_types"]),
}


@pytest.mark.parametrize("how", ["missing", "directory"])
@pytest.mark.parametrize("name", list(UNREADABLE), ids=list(UNREADABLE))
def test_ez_a_file_that_cannot_be_read_makes_the_measures_read_from_it_unavailable_never_zero(mkworld, name, how):
    area = "score" if name == "tests.csv" else "classify"
    w = mkworld()
    w.att(KEY, skip=(name,), **FULL)
    if how == "directory":
        (getattr(w, area) / KEY / name).mkdir()
    ok(w, w.run(KEY))
    m = w.measures(KEY)
    unavailable, stay = UNREADABLE[name]
    got = vacs(m, ALL_NAMES)
    assert {n: got[n] for n in unavailable} == {n: bad("unavailable", f"{name} cannot be read") for n in unavailable}
    assert {n: got[n][1] for n in stay} == {n: "available" for n in stay}


def test_ez_a_file_that_cannot_be_read_does_not_change_the_measures_that_do_not_read_it(mkworld):
    w = mkworld()
    w.att(KEY, skip=("denials.csv",), **FULL)
    ok(w, w.run(KEY))
    m = w.measures(KEY)
    assert vacs(m, R11_NAMES + R13_NAMES) == {"governed_writes": av(7), "covered_writes": av(4), "proportion_covered": av(4 / 7),
                                              "two_governed_writes": av(True), **R13_MEASURES}


# ------------------------------------------------------------------------------------------------ the files of the extraction
def _setup(w: B.World) -> "E.Setup":
    return E.Setup(repo=w.repo, runs=w.kept, classify=w.classify, score=w.score, results=w.results)


def test_ez_extract_attempt_returns_the_three_new_files_with_their_columns(mkworld):
    w = mkworld()
    w.att(KEY, **r13_att())
    files = E.extract_attempt(w.kept / KEY, _setup(w), w.head)
    assert {"governed_sequence.csv", "detours.csv", "fix_cycles.csv"} <= set(files) and all(isinstance(v, bytes) for v in files.values())
    assert [header(files, n) for n in ("governed_sequence.csv", "detours.csv", "fix_cycles.csv")] == [
        ",".join(E.SEQUENCE_COLUMNS), ",".join(E.DETOUR_COLUMNS), ",".join(E.FIX_CYCLE_COLUMNS)]


def test_ez_the_new_measures_are_in_extract_json_with_the_records_shape(mkworld):
    w = mkworld()
    w.att(KEY, **FULL)
    ok(w, w.run(KEY))
    m = w.measures(KEY)
    assert {n for n in ALL_NAMES if n in m} == set(ALL_NAMES)
    for n in ALL_NAMES:
        got = m[n]
        assert set(got) == {"value", "availability", "cause", "provenance"} and got["provenance"] in ("observed", "derived")
        assert (got["cause"] is None) == (got["availability"] == "available") and (got["availability"] == "available" or got["value"] is None)


def test_ez_extract_json_hashes_the_classify_and_score_files_the_new_measures_read(mkworld):
    w = mkworld()
    w.att(KEY, **FULL)
    ok(w, w.run(KEY))
    inputs = w.extract_json(KEY)["provenance"]["inputs"]
    names = ["classify/writes.csv", "classify/denials.csv", "classify/test_runs.csv", "classify/calls.csv", "score/tests.csv"]
    assert {n: inputs.get(n) for n in names} == {n: B.sha((w.classify / KEY / n.split("/")[1] if n.startswith("classify") else
                                                          w.score / KEY / n.split("/")[1]).read_bytes()) for n in names}


# ------------------------------------------------------------------------------------------------ I4
def test_ez_i4_the_same_inputs_give_byte_identical_new_files_in_two_results_roots(mkworld):
    w = mkworld()
    w.att(KEY, writes=R13_WRITES, calls=R13_CALLS, test_runs=R13_RUNS, tests=R13_TESTS + [T("lib/check.py")],
          denials=[D("gate", "d1", "tests/test_a.py", "100"), D("kit", "d2", "tests/f.py", "300")], events=R11_EVENTS,
          work={"lib/check.py": "def test_k(): pass\n"})
    other = w.tmp / "results2"
    other.mkdir()
    ok(w, w.run(KEY))
    second = w.run(KEY, results=other)
    assert second.code == 0 and second.out == f"{other / ('extract-' + w.short)}\n"
    first_files, second_files = w.read(KEY), w.read(KEY, other / f"extract-{w.short}")
    names = ("governed_sequence.csv", "detours.csv", "fix_cycles.csv", "extract.json")
    assert all(n in first_files for n in names)
    assert {n: first_files.get(n) for n in names} == {n: second_files.get(n) for n in names}
    assert tree(w.out) == tree(other / f"extract-{w.short}")
