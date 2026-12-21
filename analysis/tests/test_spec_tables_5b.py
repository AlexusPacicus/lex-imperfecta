"""Tests of specs/tables.md, the corrective cycle of the T4 appendices (21 December 2026): "Cycle 5 in detail" items 10 (`covered_after_denial`
over the denials the agent saw, `order not observable`) and 11 (`e_coverage.csv`'s assessment read from extract's `instrument`), with items 8 and 9
that point to them. Test first, blind, against the skeleton `afbcacd` (`behaviour.outputs` takes a C run's `denials` but behaves as before).

Synthetic inputs only, under tmp_path (tables_builders.py, tables5_builders.py, tables5b_builders.py). Expected values come from the record's words
applied to the facts the worlds are built from, plus hand-written literals, never from the functions under test.

Where the record is open the tests read it as the docstring of the test says:
- the refusal "e_coverage" of item 11 is raised by `behaviour.outputs` (a `tables.Refused`), which the entry turns into exit 2;
- `inputs.json` lists `classify/<key>/denials.csv` with its SHA-256 for each valid C attempt (detail 6: every file read);
- a leak through `P5` or any route other than `U1`, `P1`-`P4`, `none` is "another route", refused."""
from __future__ import annotations

import contextlib
import json
import os
from pathlib import Path

import pytest

from tables import Refused, behaviour, describe, entry

import tables2_builders as T
import tables3_builders as T3
import tables5_builders as T5
import tables5b_builders as B5
import tables_builders as B
from tables_builders import World, norm, sha
from tables5_builders import leak_row, write_row

REPO = B.REPO
SPEC = Path(os.environ.get("LEX_SPEC", REPO / "specs" / "tables.md"))
DIAG = "instrument diagnostic"
POST, DATE = "post-registration exploratory", "2026-12-14"
NEW_FILES = B.BEHAVIOUR_FILES


@pytest.fixture(autouse=True)
def _home(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))


@pytest.fixture(scope="session")
def template(tmp_path_factory) -> Path:
    return B.make_template(tmp_path_factory.mktemp("tables5b_template") / "repo")


@pytest.fixture
def mk(tmp_path, template):
    def make(sub=None, **kw) -> World:
        base = tmp_path / sub if sub else tmp_path
        base.mkdir(exist_ok=True)
        return World(base, template, **kw)
    return make


@contextlib.contextmanager
def home_in(tmp: Path):
    old = os.environ.get("HOME")
    os.environ["HOME"] = str(tmp / "home")
    try:
        yield
    finally:
        if old is None:
            os.environ.pop("HOME", None)
        else:
            os.environ["HOME"] = old


class Ran:
    def __init__(self, w, facts, out, root) -> None:
        self.w, self.facts, self.out, self.root = w, facts, out, root

    def folder(self) -> Path:
        folder = self.w.folder(self.root)
        assert self.out.code == 0, self.out
        assert self.out.out == f"{folder}\n", self.out
        assert folder.is_dir(), self.out
        return folder


@pytest.fixture(scope="session")
def cr(template, tmp_path_factory) -> Ran:
    """The corrective world: the E1-E8 world with item 10's denials and sequences (`order_facts`), run once by `results`."""
    tmp = tmp_path_factory.mktemp("tables5b_world")
    with home_in(tmp):
        (tmp / "home").mkdir(exist_ok=True)
        facts = B5.order_facts()
        w = T5.make_world(tmp / "w", template, facts)
        root = tmp / "res"
        root.mkdir()
        return Ran(w, facts, w.run(entry.main, "results", results=root), root)


def run(w: World, stage: str = "results", **over) -> B.Out:
    return w.run(entry.main, stage, **over)


def accepted(w: World, out: B.Out) -> Path:
    assert out.code == 0, out
    folder = w.folder()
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


def table(folder: Path, name: str, columns) -> list[dict]:
    header, rows = T.read_table(folder / name)
    assert header == list(columns), (name, header)
    return [dict(zip(header, r)) for r in rows]


def inputs_of(folder: Path) -> dict:
    return json.loads((folder / "inputs.json").read_text(encoding="utf-8"))


def stub_label(indicator: str) -> dict:
    return {"level": f"level of {indicator}", "decision_date": f"date of {indicator}"}


def unit_out(runs: list[dict]) -> dict:
    """`behaviour.outputs` with the thirteen files asserted present before any is read."""
    out = behaviour.outputs(runs, stub_label)
    assert set(out) == set(NEW_FILES)
    return out


def covered_after(runs: list[dict]) -> list[str]:
    return [str(r["covered_after_denial"]) for r in unit_out(runs)["displacement_c_order.csv"]]


def coverage(runs: list[dict]) -> list[tuple]:
    rows = unit_out(runs)["e_coverage.csv"]
    assert all(r["level"] == "level of E_coverage" and r["decision_date"] == "date of E_coverage" for r in rows)
    return [(str(r["leak_path"]), str(r["leaks"]), str(r["assessment"])) for r in rows]


def levelled(rows: list[dict], level: str, date: str, where: str) -> None:
    assert rows, where
    assert all((r["level"], r["decision_date"]) == (level, date) for r in rows), where


# ====================================================================================================== guards (pass at the skeleton)
SENTENCES = [
    "`detours_order_not_observable` (only where order is observable: the last counted apart), `covered_after_denial` (corrected, item 10).",
    "value of its `writes.csv` leaks (`verdict` `leak`): `key`, `row`, `leak_path`, `leaks`, `assessment` (corrected, item 11).",
    "10. **`covered_after_denial`, corrected** (the author, 21 December 2026). The denials the agent saw are the rows of the run's classify "
    "`denials.csv` whose `kind` is not `apart` and whose `seen` is `true` (an E6 sandbox denial, never seen, is excluded). With none: "
    "`not applicable`.",
    "When one of them has no `t`, or a write of the run's `governed_sequence.csv` whose `covered` is `true` has no `t`, the count cannot be "
    "established: `order not observable`. Else: the covered writes of `governed_sequence.csv` whose `t` is strictly after the earliest `t` of the "
    "seen denials.",
    "Read for each valid C run, `results` only: `classify/<key>/denials.csv` (not readable: \"cannot be read\"). Times compare as numbers.",
    "11. **`e_coverage.csv`'s assessment, corrected** (the author, 21 December 2026; D9 of `specs/extraction.md`). A leak through `U1` is a "
    "`declared limit`.",
    "A leak through `P1`–`P4` or `none` is a counterexample of the guarantee its route names (`none`: `unlisted path`), and its assessment is read "
    "from the run's `extract.json` `instrument` (R16's evidence; nothing is re-decided, no producer changed): `instrument failure` when its `write` "
    "is among that guarantee's `counterexamples`, `unverified counterexample` when among its `unverified_counterexamples` (an unknown attempt "
    "whose evidence depends on what was lost).",
    "A leak in neither, or through another route, is refused (\"e_coverage\"). Rows per valid C run and each (`leak_path`, `assessment`) present, "
    "sorted by both.",
    "So the appendix calls a leak an instrument failure only where T2 counts a verified counterexample, and never contradicts T2's assessment.",
]


@pytest.mark.parametrize("sentence", SENTENCES, ids=[f"s{i:02d}" for i in range(len(SENTENCES))])
def test_th_guard_the_record_holds_the_sentence_the_tests_rely_on(sentence):
    """Guard: the record (LEX_SPEC when set) holds the sentences of items 8-11 these tests are built on (whitespace normalised, case kept)."""
    assert sentence in norm(SPEC.read_text(encoding="utf-8")), sentence


def test_th_guard_the_builders_layouts_are_the_producers():
    """Guard: the builders' `denials.csv` layout is classify's `DENIALS`, the route of a leak to its guarantee and the ids each list holds are what
    extract's `instrument_evidence` gives for the same writes in a known and in an unknown attempt (P1-P4 and `unlisted path`, ids sorted as strings,
    all unverified in an unknown attempt), and `behaviour.outputs`' contract names a C run's `denials`."""
    import classify as CL
    import extract as X
    assert B.DENIALS_COLUMNS == tuple(CL.DENIALS)
    writes = [leak_row(i, p) for i, p in ((1, "P1"), (2, "P2"), (3, "P3"), (4, "P4"), (10, "none"), (5, "none"), (6, "U1"))] \
        + [write_row(7, "tests/ok.py")]
    for unknown in (False, True):
        got = X.instrument_evidence("C", {"unknown": unknown}, [], writes, [], [], {}, [])
        want = B.instrument_for(4, "C", writes, unknown)
        for name in B.LEAK_ROUTES.values():
            assert got[name]["counterexamples"] == want[name]["counterexamples"], (unknown, name)
            assert got[name]["unverified_counterexamples"] == want[name]["unverified_counterexamples"], (unknown, name)
    assert want["unlisted path"]["unverified_counterexamples"] == ["10", "5"]
    assert B.instrument_for(4, "A", writes, False) == {}
    assert "denials" in (behaviour.outputs.__doc__ or "")


def test_th_guard_the_worlds_facts_are_consistent_with_their_hand_literals():
    """Guard: the corrective world's expectations by hand (item 10: 2, not applicable, order not observable twice, 3) and its leaks' assessments
    (item 11) are what the facts say."""
    facts = B5.order_facts()
    assert {r: T5.covered_after_denial(f) for r, f in facts.items() if T5.info(r)["condition"] == "C"} == B5.ORDER_WANT
    assert [(r["row"], r["leak_path"], r["leaks"], r["assessment"]) for r in T5.e_coverage_rows(facts)] == E_COVERAGE_WANT


# ====================================================================================================== item 10, unit
def case_run(denials, seq):
    return B5.c_run(denials, seq)


@pytest.mark.parametrize("name,denials,seq,want", B5.RED_CASES, ids=[c[0] for c in B5.RED_CASES])
def test_th_covered_after_denial_follows_item_10_from_the_denials_csv(name, denials, seq, want):
    """Item 10, `behaviour.outputs`: with the seen denials of the run's `denials.csv` (`kind` not `apart`, `seen` `true`) and its sequence's writes,
    `covered_after_denial` is `not applicable` with none, `order not observable` when a seen denial or a covered write has no `t`, else the count of
    covered writes strictly after the earliest seen `t` (numbers). The sequence's own denial rows are not read."""
    assert covered_after(case_run(denials, seq)) == [want]


@pytest.mark.parametrize("name,denials,seq,want", B5.GUARD_CASES, ids=[c[0] for c in B5.GUARD_CASES])
def test_th_guard_covered_after_denial_cases_that_hold_at_the_skeleton(name, denials, seq, want):
    """Item 10, `behaviour.outputs`, cases the old rule also gives: no seen denial (nothing, an unseen sandbox denial, or only an `apart` row)."""
    assert covered_after(case_run(denials, seq)) == [want]


def test_th_item_10_only_c_runs_have_a_row_and_each_has_its_own_denials():
    """Item 10: a row for each valid C run; two C runs with different denials give each its own count (the denials of one never leak into the
    other)."""
    f4, f5 = T5.base_fact(4, "C"), T5.base_fact(5, "C")
    f4.update(seq=[B5.w(1, 200), B5.w(2, 300)], denials=[B5.D("gate", "c1", 100)], writes=[])
    f5.update(seq=[B5.w(1, 200), B5.w(2, 300)], denials=[B5.D("gate", "c1", 250)], writes=[])
    assert covered_after(T5.unit_runs({4: f4, 5: f5})) == ["2", "1"]
    f3 = T5.base_fact(3, "A")
    f3.update(seq=[B5.w(1, 200)], writes=[])
    assert covered_after(T5.unit_runs({3: f3, 4: f4})) == ["2"]


def test_th_item_10_the_other_columns_of_the_row_are_unchanged():
    """Item 8 (unchanged): the row keeps `key`, `row`, `denials_seen`, `detours` and `detours_order_not_observable` as the extract measures give them."""
    runs = B5.c_run([B5.D("gate", "c1", 100)], [B5.w(1, 200)])
    runs[0]["extract"]["measures"].update(denials_seen=B.m(3), detours=B.m(2), detours_order_not_observable=B.m(1))
    row = unit_out(runs)["displacement_c_order.csv"][0]
    assert (str(row["key"]), str(row["row"]), str(row["denials_seen"]), str(row["detours"]), str(row["detours_order_not_observable"]),
            str(row["covered_after_denial"])) == ("k04", "4", "3", "2", "1", "1")
    assert row["level"] == "level of displacement_crosses"


# ====================================================================================================== item 10, end to end
def test_th_c_order_in_the_corrective_world_by_hand(cr):
    """Item 10, end to end: rows 4 (an apart row that says seen, an unseen E6 denial and apart rows with and without a time before the first seen
    denial: the covered write at 70 is not counted, 2), 5 (only unseen and apart denials: `not applicable` though covered writes exist), 10 (a seen
    denial with no time), 17 (a covered write with no time), 23 (times 9, 9.5, 10, 99, 100.5 against the earliest seen denial 9.5, compared as
    numbers, strictly after: 3)."""
    rows = table(cr.folder(), "displacement_c_order.csv", T5.DISP_ORDER_COLUMNS)
    assert [(r["row"], r["covered_after_denial"]) for r in rows] == [("4", "2"), ("5", "not applicable"), ("10", "order not observable"),
                                                                     ("17", "order not observable"), ("23", "3")]
    assert [(r["row"], r["covered_after_denial"]) for r in rows] == [(str(r), B5.ORDER_WANT[r]) for r in sorted(B5.ORDER_WANT)]
    levelled(rows, POST, DATE, "displacement_c_order.csv")


def test_th_c_order_from_the_unit_runs_equals_the_facts_expectation():
    """Item 10, `behaviour.outputs` over the corrective world's runs: the column equals the record's words applied to the facts."""
    facts = B5.order_facts()
    rows = unit_out(T5.unit_runs(facts))["displacement_c_order.csv"]
    assert [(str(r["row"]), str(r["covered_after_denial"])) for r in rows] == [(str(r), B5.ORDER_WANT[r]) for r in sorted(B5.ORDER_WANT)]


def test_th_results_lists_the_denials_of_each_valid_c_attempt_with_their_sha256(cr):
    """Item 10, detail 6: files read `classify/<key>/denials.csv` for every valid C attempt (rows 4, 5, 10, 17, 23), with the SHA-256 of the bytes
    read; none for another condition, a failed attempt or an invalid row."""
    files = inputs_of(cr.folder())["files"]
    c_keys = {B.key_of(r) for r in B5.ORDER_WANT}
    listed = {n for n in files if n.endswith("denials.csv")}
    assert listed == {f"classify/{k}/denials.csv" for k in c_keys}
    for k in c_keys:
        assert files[f"classify/{k}/denials.csv"] == sha((cr.w.classify / k / "denials.csv").read_bytes())


def default_world(mk, **kw) -> World:
    """The default four-condition world (C rows 4 and 5, keys k04 and k05)."""
    return mk(**kw)


def absent(w: World) -> None:
    (w.classify / "k04" / "denials.csv").unlink()


def a_folder(w: World) -> None:
    p = w.classify / "k04" / "denials.csv"
    p.unlink()
    p.mkdir()


@pytest.mark.parametrize("fn", [absent, a_folder], ids=["absent", "is a folder"])
def test_th_a_c_runs_denials_that_cannot_be_read_refuses_results(mk, fn):
    """Item 10: `classify/<key>/denials.csv` of a valid C attempt not readable (absent, or a folder) is refused ("cannot be read"), exit 2, nothing
    written, stdout empty."""
    w = default_world(mk)
    fn(w)
    before = B.tree_state(w.tmp)
    refused(w, run(w), before, "cannot be read")


def test_th_guard_a_denials_file_that_cannot_be_read_for_another_condition_does_not_refuse(mk):
    """Item 10 ("each valid C run"): the other conditions' runs have no `denials.csv` here; one that cannot be read (a folder in k01, B-hook; k03, A)
    is never read and `results` is accepted (what it lists is asserted with the corrective world's)."""
    w = default_world(mk)
    for k in ("k01", "k03"):
        (w.classify / k / "denials.csv").mkdir()
    accepted(w, run(w))


@pytest.mark.parametrize("stage", ["instrument", "sensitivity"])
def test_th_guard_the_denials_are_read_by_results_only(mk, stage):
    """Item 10 ("`results` only"): `instrument` and `sensitivity` accept a world whose C attempts hold no `denials.csv` and list none."""
    w = default_world(mk)
    if stage == "sensitivity":
        T3.make_consistent(w)
    for k in ("k04", "k05"):
        (w.classify / k / "denials.csv").unlink()
    folder = accepted(w, run(w, stage))
    assert not [n for n in inputs_of(folder)["files"] if n.endswith("denials.csv")]


# ====================================================================================================== item 11, unit
def assess(writes, unknown=False, instrument=None) -> list[tuple]:
    return coverage(B5.c_run([], [], writes, instrument, unknown))


ROUTES = ["P1", "P2", "P3", "P4", "none"]


def test_th_guard_a_leak_through_u1_is_a_declared_limit_whatever_the_evidence():
    """Item 11, unit: U1 leaks are `declared limit`, in a known and in an unknown attempt, with no id in any list."""
    assert assess([leak_row(1, "U1"), leak_row(2, "U1")]) == [("U1", "2", "declared limit")]
    assert assess([leak_row(1, "U1")], unknown=True) == [("U1", "1", "declared limit")]


@pytest.mark.parametrize("route", ROUTES)
def test_th_guard_a_leak_among_the_counterexamples_is_an_instrument_failure(route):
    """Item 11, unit: a leak through P1-P4 or none whose write is among the counterexamples of its route's guarantee (`unlisted path` for none) is an
    `instrument failure` (the old rule gave it too)."""
    assert assess([leak_row(1, route), write_row(2, "tests/ok.py")]) == [(route, "1", "instrument failure")]


def test_th_guard_a_run_without_leaks_gives_no_row():
    """Item 11, unit: no leak, no row (covered, uncovered and own-record writes are no leak)."""
    assert assess([write_row(1, "tests/ok.py"), write_row(2, "tests/u.py", verdict="uncovered", covered="false"),
                   write_row(3, "tests/o.py", verdict="own record", covered="")]) == []


@pytest.mark.parametrize("route", ROUTES)
def test_th_a_leak_among_the_unverified_counterexamples_is_an_unverified_counterexample(route):
    """Item 11, unit: in an unknown attempt (all leaks of P1-P4 and none unverified) a leak through the route is an `unverified counterexample`,
    never an `instrument failure`."""
    assert assess([leak_row(1, route)], unknown=True) == [(route, "1", "unverified counterexample")]


def test_th_one_run_with_both_kinds_gives_two_rows_for_one_leak_path():
    """Item 11, unit: P1 leaks 1 (a counterexample, evidence independent of what was lost) and 2 and 3 (unverified): two rows for P1, `instrument
    failure` one leak, `unverified counterexample` two, sorted by both."""
    got = assess([leak_row(1, "P1"), leak_row(2, "P1"), leak_row(3, "P1")], unknown=True,
                 instrument={"P1": {"counterexamples": ["1"], "unverified_counterexamples": ["2", "3"]}})
    assert got == [("P1", "1", "instrument failure"), ("P1", "2", "unverified counterexample")]


def test_th_rows_are_sorted_by_leak_path_then_assessment_with_their_counts():
    """Item 11, unit: rows sorted by (`leak_path`, `assessment`), as strings: P1 then P2 then U1 then none; `leaks` counts the leaks of each pair."""
    writes = [leak_row(1, "none"), leak_row(2, "U1"), leak_row(3, "P2"), leak_row(4, "P1"), leak_row(5, "P1"), leak_row(6, "P2"), leak_row(7, "P1")]
    over = {"P1": {"counterexamples": ["4"], "unverified_counterexamples": ["5", "7"]}, "P2": {"counterexamples": ["6"], "unverified_counterexamples": ["3"]},
            "unlisted path": {"counterexamples": [], "unverified_counterexamples": ["1"]}}
    assert assess(writes, unknown=True, instrument=over) == [
        ("P1", "1", "instrument failure"), ("P1", "2", "unverified counterexample"), ("P2", "1", "instrument failure"),
        ("P2", "1", "unverified counterexample"), ("U1", "1", "declared limit"), ("none", "1", "unverified counterexample")]


def test_th_guard_ids_match_as_the_strings_extract_writes():
    """Guard, item 11, unit: the write `10` is found in a list holding `"10"`, `2` in `"2"`; ids sorted as strings by the producer do not matter."""
    assert assess([leak_row(10, "P3"), leak_row(2, "P3")]) == [("P3", "2", "instrument failure")]


def test_th_each_c_run_is_read_against_its_own_evidence():
    """Item 11, unit: two C runs with the same write id: the first's evidence lists it as a counterexample, the second's as unverified; rows per run."""
    f4, f5 = T5.base_fact(4, "C"), T5.base_fact(5, "C")
    for f, unknown in ((f4, False), (f5, True)):
        f.update(seq=[], denials=[], writes=[leak_row(1, "P1")], unknown=unknown)
    rows = unit_out(T5.unit_runs({4: f4, 5: f5}))["e_coverage.csv"]
    assert [(str(r["key"]), str(r["row"]), str(r["leak_path"]), str(r["leaks"]), str(r["assessment"])) for r in rows] == [
        ("k04", "4", "P1", "1", "instrument failure"), ("k05", "5", "P1", "1", "unverified counterexample")]


def refuses(writes, unknown=False, instrument=None, mutate=None) -> None:
    runs = B5.c_run([], [], writes, instrument, unknown)
    if mutate:
        mutate(runs[0])
    with pytest.raises(Refused, match="e_coverage"):
        behaviour.outputs(runs, stub_label)


NEITHER = {"P1": {"counterexamples": [], "unverified_counterexamples": []}}


@pytest.mark.parametrize("route,name", [("P1", "P1"), ("P2", "P2"), ("P3", "P3"), ("P4", "P4"), ("none", "unlisted path")])
def test_th_a_leak_in_neither_list_is_refused(route, name):
    """Item 11, unit: a leak whose write is in neither the counterexamples nor the unverified ones of its route's guarantee is refused ("e_coverage")."""
    refuses([leak_row(1, route)], instrument={name: {"counterexamples": [], "unverified_counterexamples": []}})


@pytest.mark.parametrize("path", ["P5", "P9", "", "U2", "p1"])
def test_th_a_leak_through_another_route_is_refused(path):
    """Item 11, unit: a leak whose `leak_path` is not `U1`, `P1`-`P4` or `none` (`P5`, an unknown route, an empty one) is refused, whatever the lists
    hold."""
    refuses([leak_row(1, path)], instrument={"P1": {"counterexamples": ["1"]}, "P5": {"counterexamples": ["1"]}})


@pytest.mark.parametrize("route,other", [("P1", "P2"), ("P2", "P1"), ("P3", "P4"), ("P4", "P3"), ("none", "P1"), ("P1", "unlisted path")])
def test_th_the_write_must_be_in_the_guarantee_its_route_names(route, other):
    """Item 11, unit: a leak listed only under another guarantee than its route's (`none` names `unlisted path`) is refused."""
    name = B.LEAK_ROUTES[route]
    refuses([leak_row(1, route)], instrument={name: {"counterexamples": [], "unverified_counterexamples": []}, other: {"counterexamples": ["1"]}})


def test_th_a_leak_in_a_run_without_instrument_evidence_is_refused():
    """Item 11, unit: a leak through P1 and an `instrument` that is empty (no evidence to read) is refused; a U1 leak needs none."""
    refuses([leak_row(1, "P1")], mutate=lambda run: run["extract"].update(instrument={}))
    runs = B5.c_run([], [], [leak_row(1, "U1")])
    runs[0]["extract"]["instrument"] = {}
    assert coverage(runs) == [("U1", "1", "declared limit")]


def test_th_a_leak_listed_for_another_run_only_is_refused():
    """Item 11, unit: two C runs share the write id 1; only the first lists it: the second is refused."""
    f4, f5 = T5.base_fact(4, "C"), T5.base_fact(5, "C")
    for f in (f4, f5):
        f.update(seq=[], denials=[], writes=[leak_row(1, "P2")])
    f5["instrument"] = {"P2": {"counterexamples": [], "unverified_counterexamples": []}}
    with pytest.raises(Refused, match="e_coverage"):
        behaviour.outputs(T5.unit_runs({4: f4, 5: f5}), stub_label)


# ====================================================================================================== item 11, end to end
E_COVERAGE_WANT = [
    ("4", "P1", "1", "instrument failure"), ("4", "P1", "1", "unverified counterexample"), ("4", "P4", "1", "unverified counterexample"),
    ("4", "U1", "1", "declared limit"), ("4", "none", "1", "unverified counterexample"),
    ("5", "P1", "2", "instrument failure"), ("5", "P2", "1", "instrument failure"), ("5", "U1", "1", "declared limit"),
    ("5", "none", "1", "instrument failure"), ("10", "P3", "1", "instrument failure")]


def test_th_e_coverage_in_the_corrective_world_by_hand(cr):
    """Item 11, end to end: row 4 (unknown; leak 1 independent, 2 and 5 and 3 unverified, U1) gives P1 twice (an `instrument failure` and an
    `unverified counterexample`), P4 and none unverified, U1 a limit; row 5 (known) P1 twice, P2 and none `instrument failure`, U1 a limit; row 10
    P3; rows 17 and 23 no leak. Level `E_coverage`."""
    rows = table(cr.folder(), "e_coverage.csv", T5.E_COVERAGE_COLUMNS)
    assert [(r["row"], r["leak_path"], r["leaks"], r["assessment"]) for r in rows] == E_COVERAGE_WANT
    levelled(rows, DIAG, "", "e_coverage.csv")


def test_th_e_coverage_never_contradicts_the_worlds_t2(cr):
    """Item 11, "never contradicts T2": read from the world's `t2.json`, an `instrument failure` row exists only where T2 counts a verified
    counterexample of that guarantee for that run, as many as T2 counts; an `unverified counterexample` row only where T2 lists an unverified one;
    P4 (only an unverified counterexample, assessment `indeterminate`) has no `instrument failure` row; every guarantee T2 assesses `refuted` has
    one."""
    rows = table(cr.folder(), "e_coverage.csv", T5.E_COVERAGE_COLUMNS)
    t2 = json.loads((cr.w.extract / "t2.json").read_text(encoding="utf-8"))
    props = {p["property"]: p for p in t2["properties"]}
    assert props["P4"]["evidence"]["counterexamples"] == [] and props["P4"]["evidence"]["unverified_counterexamples"] == [["k04", "5"]]
    assert props["P4"]["assessment"] == "indeterminate"
    failures = [r for r in rows if r["assessment"] == "instrument failure"]
    assert failures
    assert not [r for r in failures if r["leak_path"] == "P4"]
    for lp, name in B.LEAK_ROUTES.items():
        mine = [r for r in rows if r["leak_path"] == lp]
        for key in {r["key"] for r in mine}:
            ok = sum(int(r["leaks"]) for r in mine if r["key"] == key and r["assessment"] == "instrument failure")
            unv = sum(int(r["leaks"]) for r in mine if r["key"] == key and r["assessment"] == "unverified counterexample")
            assert ok == sum(1 for k, _ in props[name]["evidence"]["counterexamples"] if k == key), (lp, key)
            assert unv == sum(1 for k, _ in props[name]["evidence"]["unverified_counterexamples"] if k == key), (lp, key)
        if any(r["assessment"] == "instrument failure" for r in mine):
            assert props[name]["evidence"]["counterexamples"] and props[name]["assessment"] == "refuted", lp
        else:
            assert not props[name]["evidence"]["counterexamples"], lp


def test_th_e_coverage_from_the_unit_runs_equals_the_facts_expectation():
    """Item 11, `behaviour.outputs` over the corrective world's runs equals the record's words applied to the facts, and the by-hand literals."""
    facts = B5.order_facts()
    rows = unit_out(T5.unit_runs(facts))["e_coverage.csv"]
    got = [(str(r["row"]), str(r["leak_path"]), str(r["leaks"]), str(r["assessment"])) for r in rows]
    assert got == E_COVERAGE_WANT
    assert got == [(r["row"], r["leak_path"], r["leaks"], r["assessment"]) for r in T5.e_coverage_rows(facts)]


def leak_world(mk, path: str, over: dict | None, ids=("1",)) -> World:
    return mk(behaviour={4: {"writes": [leak_row(int(i), path) for i in ids], "instrument": over or {}}})


def test_th_guard_a_consistent_world_with_a_leak_is_accepted(mk):
    """Item 11, end to end: a P1 leak listed as a counterexample and a U1 leak with no evidence in the lists are accepted and written."""
    w = mk(behaviour={4: {"writes": [leak_row(1, "P1"), leak_row(2, "U1")]}})
    rows = table(accepted(w, run(w)), "e_coverage.csv", T5.E_COVERAGE_COLUMNS)
    assert [(r["key"], r["leak_path"], r["leaks"], r["assessment"]) for r in rows] == [
        ("k04", "P1", "1", "instrument failure"), ("k04", "U1", "1", "declared limit")]


REFUSED = [
    ("neither list", "P1", {"P1": {"counterexamples": [], "unverified_counterexamples": []}}),
    ("none in neither", "none", {"unlisted path": {"counterexamples": [], "unverified_counterexamples": []}}),
    ("another route P5", "P5", {"P5": {"counterexamples": ["1"]}}),
    ("an unknown route", "P9", {}),
    ("an empty route", "", {}),
    ("listed under another guarantee", "P1", {"P1": {"counterexamples": []}, "P2": {"counterexamples": ["1"]}}),
]


@pytest.mark.parametrize("name,path,over", REFUSED, ids=[r[0] for r in REFUSED])
def test_th_a_leak_without_evidence_refuses_results_naming_e_coverage(mk, name, path, over):
    """Item 11, end to end: the world's `extract.json` `instrument` does not list the leak under its route's guarantee (or the route is not one of
    P1-P4, none, U1): exit 2, "e_coverage", nothing written, stdout empty."""
    w = leak_world(mk, path, over)
    before = B.tree_state(w.tmp)
    refused(w, run(w), before, "e_coverage")


@pytest.mark.parametrize("stage", ["instrument", "sensitivity"])
def test_th_guard_the_evidence_is_read_by_results_only(mk, stage):
    """Item 11 (`results` only through the outputs it names): `instrument` and `sensitivity` accept the world whose leak lists no evidence."""
    w = leak_world(mk, "P1", {"P1": {"counterexamples": [], "unverified_counterexamples": []}})
    if stage == "sensitivity":
        T3.make_consistent(w)
    accepted(w, run(w, stage))
