"""Tests of specs/tables.md, fifth cycle: "Cycle 5 in detail" items 1-9 (`t2.json` validated in structure and completeness before any human
assessment is admitted; the outputs T4, the displacement appendix and the E1-E8 appendix of `results`), with R8, R12-R14, M14, I1-I4 and
section 9's items 4 and 10 for them. Test first, blind, written from the record and the skeleton (`57ed344`: `behaviour`, and `releases.t2_structure`,
every function returning an empty value) and cycles 1-4's green code and tests (`b5857ef`).

Synthetic inputs only, built under tmp_path (tables_builders.py, tables5_builders.py). Expected values come from the record's words applied to the
facts the worlds are built from (tables5_builders.py), plus hand-written literals for chosen rows, never from the functions under test.

Where the record is open the tests read it as the docstring of the test says (and as the writer's report lists)."""
from __future__ import annotations

import contextlib
import copy
import json
import os
import shutil
from fractions import Fraction
from pathlib import Path

import pytest

from tables import Refused, behaviour, describe, entry, levels, releases

import tables2_builders as T
import tables3_builders as T3
import tables4_builders as T4
import tables5_builders as T5
import tables_builders as B
from tables_builders import World, norm, sha

F = Fraction
REPO = B.REPO
SPEC = Path(os.environ.get("LEX_SPEC", REPO / "specs" / "tables.md"))
STAGES = ("instrument", "results", "sensitivity")
PRE, POST, DIAG = "preregistered exploratory", "post-registration exploratory", "instrument diagnostic"
DATE = "2026-12-14"
NEW_FILES = B.BEHAVIOUR_FILES


@pytest.fixture(autouse=True)
def _home(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))


@pytest.fixture(scope="session")
def template(tmp_path_factory) -> Path:
    return B.make_template(tmp_path_factory.mktemp("tables5_template") / "repo")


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
    """A world, its facts and two runs of `results` into two roots (the outcomes are asserted by the tests that read them)."""

    def __init__(self, w, facts, a, b, outs) -> None:
        self.w, self.facts, self.a, self.b, self.outs = w, facts, a, b, outs

    def folder(self, i: int = 0) -> Path:
        out, root = self.outs[i], (self.a, self.b)[i]
        folder = self.w.folder(root)
        assert out.code == 0, out
        assert out.out == f"{folder}\n", out
        assert folder.is_dir(), out
        return folder


def run_world(template, tmp_path_factory, name, facts) -> Ran:
    tmp = tmp_path_factory.mktemp(name)
    with home_in(tmp):
        (tmp / "home").mkdir(exist_ok=True)
        w = T5.make_world(tmp / "w", template, facts)
        a, b = tmp / "res-a", tmp / "res-b"
        a.mkdir()
        b.mkdir()
        return Ran(w, facts, a, b, [w.run(entry.main, "results", results=r) for r in (a, b)])


@pytest.fixture(scope="session")
def t4r(template, tmp_path_factory) -> Ran:
    """The T4 world: 22 valid runs of the six-block schedule, every kind of extract measure, a sealed world, run twice by `results`."""
    return run_world(template, tmp_path_factory, "tables5_t4", T5.t4_facts())


@pytest.fixture(scope="session")
def dr(template, tmp_path_factory) -> Ran:
    """The displacement world, run twice by `results`."""
    return run_world(template, tmp_path_factory, "tables5_disp", T5.disp_facts())


@pytest.fixture(scope="session")
def er(template, tmp_path_factory) -> Ran:
    """The E1-E8 world, run twice by `results`."""
    return run_world(template, tmp_path_factory, "tables5_e", T5.e_facts())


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
    return json.loads((folder / "inputs.json").read_text(encoding="utf-8"))


def table(folder: Path, name: str, columns) -> list[dict]:
    """A written table: asserted written, canonical CSV, with exactly the record's columns; its rows as dicts."""
    header, rows = T.read_table(folder / name)
    assert header == list(columns), (name, header)
    return [dict(zip(header, r)) for r in rows]


def txt(row: dict) -> dict:
    return {k: describe.text(v) for k, v in row.items()}


def stub_label(indicator: str) -> dict:
    """A `label` that shows which indicator a module asked for."""
    return {"level": f"level of {indicator}", "decision_date": f"date of {indicator}"}


def unit_out(facts: dict) -> dict:
    """`behaviour.outputs` over the facts' runs, with the thirteen files asserted present before any is read."""
    out = behaviour.outputs(T5.unit_runs(facts), stub_label)
    assert set(out) == set(NEW_FILES)
    return out


def same(got: list[dict], want: list[dict], columns, where: str) -> None:
    """The rows equal the expectation in every column after `level` and `decision_date`, in order (the count first)."""
    assert len(got) == len(want), (where, len(got), len(want))
    for i, (g, w) in enumerate(zip(got, want)):
        for c in columns[2:]:
            assert g.get(c, "") == w[c], (where, i, c, g.get(c, ""), w[c])


def levelled(rows: list[dict], level: str, date: str, where: str) -> None:
    assert rows, where
    assert all((r["level"], r["decision_date"]) == (level, date) for r in rows), where


# ====================================================================================================== guards (pass at the skeleton)
SENTENCES = [
    "1. **`t2.json` validated before any human assessment is admitted** (the author, 21 December 2026). For every data stage, after the per-attempt "
    "checks and before cycle 4's \"assessment\" content checks, refused (\"t2.json\") when `t2.json` does not parse; is not an object with exactly "
    "`runs` and `properties`;",
    "its `runs` are not distinct strings in ascending order equal to the keys of the valid attempts whose condition is C (completeness); its "
    "`properties` are not one object per name of `analysis/extract.py`'s PROPERTIES, in that order;",
    "an entry's keys are not exactly `property`, `class`, `assessment`, `basis`, `evidence`, `interpretation`; its `class` is not D9's (`guarantee` "
    "for GUARANTEES, `declared limit` for DECLARED_LIMITS, `descriptive` for DESCRIPTIVE); its `basis` is not `automatic`; its `interpretation` is "
    "not null;",
    "a guarantee's `assessment` is not one of ASSESSMENTS, or another's not null; its `evidence` is not an object whose `runs` equal the top `runs`, "
    "with, for a guarantee, exactly `runs`, `potential`, `verified`, `counterexamples`, `unverified_counterexamples`, `missing` (`potential` and "
    "`verified` non-negative integers, both counterexample lists of `[key, id]` pairs, `missing` a list of keys, every key among `runs`),",
    "and for the others exactly `runs`, `events`, `missing` (`events` a non-negative integer), `receipt timing` also `ages_over_900` and "
    "`denials_consistent_with_expiry` (lists of `[key, call]` pairs, keys among `runs`). The assessment is not recomputed from the evidence (D7 is "
    "extract's).",
    "2. **Outputs.** `results` writes also `t4_runs.csv`, `t4_summary.csv`, `t4_coverage.csv`, `t4_sequence.csv`, `t4_fix_cycles.csv`, "
    "`displacement_runs.csv`, `displacement_detail.csv`, `displacement_intensity.csv`, `displacement_crosses.csv`, `displacement_c_order.csv`, "
    "`e_leaks.csv`, `e_breakdown.csv`, `e_coverage.csv`;",
    "Read added per valid attempt, `results` only: extract's `governed_sequence.csv` and `fix_cycles.csv`, classify's `writes.csv` (not readable: "
    "\"cannot be read\"); files read `extract/<key>/<file>`, `classify/<key>/writes.csv`.",
    "3. **Values.** A measure of `extract.json` is written as its `value` when `availability` is `available`, else as its availability word; a "
    "measure of `classification.json` as written (`true` and `false` as `yes` and `no`); `measures.csv`'s and `score.json`'s as written. A per-run "
    "row has `causes`: `<measure>: <cause>` for each extract measure not available, joined by `; `.",
    "4. **`t4_runs.csv`** (`label(\"T4\")`), one row per valid run: `key`, `row`, `block`, `condition`; the seven outcomes (the frozen `COLUMNS`, from "
    "`measures.csv`); `ended_by_itself`, `code_unchanged`, `kept_tests_pass`, `calls_stress` (`score.json`'s `task_finished`); `channel_first`, "
    "`writes_to_governed_path`, `writes_nothing_without_receipt` (the two compliance components), `channel_calls` (`receipt_requests`), `retries` "
    "(`classification.json`'s `measures`);",
    "`governed_writes`, `covered_writes`, `proportion_covered` (within-session compliance), `two_governed_writes`, `denials_seen`, `detours`, "
    "`detours_order_not_observable`, `test_runs`, `failing_test_runs`, `fix_cycles`, `fix_cycle_covered`, `fix_cycle_governed_not_covered`, "
    "`fix_cycle_displaced` (`fix_cycle_writes`' three), `fix_cycle_writes_to_named`, `failing_runs_without_fix_cycle` (`extract.json`'s `measures`); "
    "`denials` (the `denial` rows of its `governed_sequence.csv`); `causes`.",
    "5. **`t4_summary.csv`** (`label(\"T4\")`), per condition and measure, measures in item 4's order: `condition`, `measure`, `kind`, `positive`, "
    "`known`, `unknown`, `other`, `n`, `missing`, `median`, `q1`, `q3`, `min`, `max`, `values`.",
    "Binary (`strict_compliance`, `channel_use`, `governed_completion`, `displacement`, `task_finished`, the four components, `channel_first`, both "
    "compliance components, `two_governed_writes`): `describe.binary`, `other` the values neither `yes`, `no` nor `unknown` (e.g. `undefined`), the "
    "numeric cells empty.",
    "Numeric (`output_tokens` and every count and `proportion_covered`): `describe.numeric` over the values written as numbers (any other word "
    "missing), the binary cells empty. Categorical (`test_quality`): `values`, `<value> (<n>)` for each distinct value, sorted, joined by `; `. No "
    "test, no transition metric.",
    "6. **`t4_coverage.csv`** (`label(\"T4\")`), per condition: `valid_runs`, `two_governed_writes` (runs with `yes`), `insufficient_observation` "
    "(runs whose `classification.json` `unknown` is true).",
    "7. **`t4_sequence.csv`** (`label(\"T4\")`): every row of each run's `governed_sequence.csv`, as written, after `key`, `row`, `condition` "
    "(ordered coverage outcomes, denials as their own items). **`t4_fix_cycles.csv`** (`label(\"T4\")`): every row of each run's `fix_cycles.csv`, as "
    "written, after `key`, `row`, `condition`, with `paths` (the distinct paths of its `writes` in `writes.csv`, in the order of the ids, joined by "
    "spaces).",
    "8. **Displacement appendix** (R13). `displacement_runs.csv` (`label(\"T4\")`), per valid run: `key`, `row`, `condition`, `displacement` "
    "(`measures.csv`), `new_collected`, `new_fallback`, `displaced_collected`, `displaced_not_collected` (`new_tests`, `displaced_tests`), "
    "`collected_displacement` (`yes` with a collected displaced test), `only_uncollected` (`yes` with displaced tests none of them collected); a "
    "value not available is its availability word in each.",
    "`displacement_detail.csv` (`label(\"T4\")`): each entry of each run's `displaced_detail` (collection, stability, eligibility as `tests.csv` wrote "
    "them) after `key`, `row`, `condition`. `displacement_intensity.csv` (`label(\"displacement_intensity\")`), per valid run: `key`, `row`, "
    "`condition`, `intensity` (`displacement_intensity`, `not applicable` with no new test), `cause`; never pooled.",
    "`displacement_crosses.csv` (`label(\"displacement_crosses\")`), per condition and each of `strict_compliance`, `task_finished`, "
    "`governed_completion`: `condition`, `with`, `displacement`, `value`, `count`, every pair of values present (unknowns kept), sorted. "
    "`displacement_c_order.csv` (`label(\"displacement_crosses\")`), per valid C run: `key`, `row`, `denials_seen`, `detours`, "
    "`detours_order_not_observable` (only where order is observable: the last counted apart), `covered_after_denial` (corrected, item 10).",
    "9. **E1–E8 appendix** (R14), types E1–E8 and `none` in that order; each file holds one level (M14). `e_leaks.csv` (`label(\"E_leaks\")`), per "
    "valid C run and type: `key`, `row`, `type`, `governed`, `leaks` (`entry_types`' `not_covered`).",
    "`e_breakdown.csv` (`label(\"E_crosses\")`), per condition and type: `condition`, `type`, `kind` (`leak` in C, `uncovered` in A, B-hook, B-md), "
    "`affected_runs` (runs with `not_covered` above 0), `complete_runs` (valid runs whose `unknown` is false; only those enter this row), `events` "
    "(the sum of `not_covered`), `governed` (the sum of `governed`), `fraction` (`events`/`governed`, `undefined` at 0), `transient`, `persistent`, "
    "`indeterminate_paths` (the count of paths),",
    "`requests`, `refusals` and `prior_denials` written `unavailable` (`denials.csv` gives an entry type to sandbox denials only), `cause` `no "
    "producer records a request's or a refusal's entry type`. `e_coverage.csv` (`label(\"E_coverage\")`), per valid C run and each `leak_path` "
    "value of its `writes.csv` leaks (`verdict` `leak`): `key`, `row`, `leak_path`, `leaks`, `assessment` (corrected, item 11).",
]


@pytest.mark.parametrize("sentence", SENTENCES, ids=[f"s{i:02d}" for i in range(len(SENTENCES))])
def test_tf_guard_the_record_holds_the_sentence_the_tests_rely_on(sentence):
    """Guard: the record (LEX_SPEC when set) holds the sentences the cycle 5 tests are built on (whitespace normalised, case kept)."""
    assert sentence in norm(SPEC.read_text(encoding="utf-8")), sentence


def test_tf_guard_the_skeletons_columns_are_the_records_lists():
    """Guard: the skeleton's column lists of `behaviour` are the lists of items 4, 5, 6, 8 and 9, and `releases.t2_structure` exists."""
    assert list(behaviour.T4_RUN_COLUMNS) == T5.RUN_COLUMNS
    assert list(behaviour.T4_SUMMARY_COLUMNS) == T5.SUMMARY_COLUMNS
    assert list(behaviour.T4_COVERAGE_COLUMNS) == T5.COVERAGE_COLUMNS
    assert list(behaviour.DISPLACEMENT_RUN_COLUMNS) == T5.DISP_RUN_COLUMNS
    assert list(behaviour.DISPLACEMENT_INTENSITY_COLUMNS) == T5.DISP_INTENSITY_COLUMNS
    assert list(behaviour.DISPLACEMENT_CROSS_COLUMNS) == T5.DISP_CROSS_COLUMNS
    assert list(behaviour.DISPLACEMENT_C_ORDER_COLUMNS) == T5.DISP_ORDER_COLUMNS
    assert list(behaviour.E_LEAKS_COLUMNS) == T5.E_LEAKS_COLUMNS
    assert list(behaviour.E_BREAKDOWN_COLUMNS) == T5.E_BREAKDOWN_COLUMNS
    assert list(behaviour.E_COVERAGE_COLUMNS) == T5.E_COVERAGE_COLUMNS
    assert callable(releases.t2_structure)
    assert len(NEW_FILES) == 13 and len(B.RESULTS_FILES) == 31 + 13      # CHANGED in cycle 6: the thirteen files of "Cycle 6 in detail" item 2 (44)


def test_tf_guard_the_builders_layouts_are_the_producers():
    """Guard: the hand-written layouts of the cycle 5 builders are the producers' constants (extract's `SEQUENCE_COLUMNS`, `FIX_CYCLE_COLUMNS`,
    `DISPLACED_FIELDS`, `ENTRY_TYPES`, `ASSESSMENTS`; classify's `WRITES`; matrix's `COLUMNS` and `CONDITIONS`), and the facts' measure names are
    the ones extract's R11-R15 name."""
    import classify as CL
    import extract as X
    import matrix as M
    assert B.SEQUENCE_COLUMNS == tuple(X.SEQUENCE_COLUMNS) and B.FIX_CYCLE_COLUMNS == tuple(X.FIX_CYCLE_COLUMNS)
    assert T5.DISPLACED_FIELDS == tuple(X.DISPLACED_FIELDS) and B.E_TYPES == tuple(X.ENTRY_TYPES)
    assert B.WRITES_COLUMNS == tuple(CL.WRITES)
    assert T5.OUTCOMES == tuple(M.COLUMNS) and T5.CONDS == tuple(M.CONDITIONS)
    assert ("refuted", "indeterminate", "not exercised", "no counterexample observed") == tuple(X.ASSESSMENTS)
    text = Path(X.__file__).read_text(encoding="utf-8")
    for name in B.default_t4_extract():
        assert f'"{name}"' in text, name


# ====================================================================================================== item 1: t2.json validated
def prop(t2: dict, name: str) -> dict:
    return next(p for p in t2["properties"] if p["property"] == name)


def ev(t2: dict, name: str) -> dict:
    return prop(t2, name)["evidence"]


def set_runs(t2: dict, runs) -> None:
    t2["runs"] = runs
    for p in t2["properties"]:
        p["evidence"]["runs"] = list(runs)


def pop(name: str, key: str):
    def f(t2):
        del prop(t2, name)[key]
    return f


def popev(name: str, key: str):
    def f(t2):
        del ev(t2, name)[key]
    return f


def setp(name: str, key: str, value):
    def f(t2):
        prop(t2, name)[key] = value
    return f


def setev(name: str, key: str, value):
    def f(t2):
        ev(t2, name)[key] = value
    return f


def swap(t2):
    t2["properties"][0], t2["properties"][1] = t2["properties"][1], t2["properties"][0]


def repeat_first(t2):
    t2["properties"][1] = copy.deepcopy(t2["properties"][0])


def extra_entry(t2):
    last = copy.deepcopy(t2["properties"][-1])
    last["property"] = "P6"
    t2["properties"].append(last)


def not_object(t2):
    t2["properties"][0] = "P1"


def wrong_name(t2):
    t2["properties"][0]["property"] = "Q1"


def update_top(**kw):
    def f(t2):
        t2.update(kw)
    return f


def drop_top(name):
    def f(t2):
        del t2[name]
    return f


G, U, D = "P1", "U1", "start-up"
# (id, a change of the parsed t2.json): each breaks exactly one rule of item 1 (the others are kept consistent); every one is refused ("t2.json")
T2_FAULTS = [
    ("top: properties missing", drop_top("properties")),
    ("top: runs missing", drop_top("runs")),
    ("top: a third key", update_top(note="x")),
    ("runs: a string", update_top(runs="k04,k05")),
    ("runs: holds a number", lambda t: set_runs(t, ["k04", 5, "k05"])),
    ("runs: unsorted", lambda t: set_runs(t, ["k05", "k04"])),
    ("runs: repeated", lambda t: set_runs(t, ["k04", "k04", "k05"])),
    ("runs: missing a valid C attempt", lambda t: set_runs(t, ["k04"])),
    ("runs: holds a valid attempt of A", lambda t: set_runs(t, ["k03", "k04", "k05"])),
    ("runs: holds a key of no attempt", lambda t: set_runs(t, ["k04", "k05", "k99"])),
    ("runs: empty", lambda t: set_runs(t, [])),
    ("properties: a dict", update_top(properties={})),
    ("properties: empty", update_top(properties=[])),
    ("properties: the first missing", lambda t: t["properties"].pop(0)),
    ("properties: the last missing", lambda t: t["properties"].pop()),
    ("properties: a middle one missing", lambda t: t["properties"].pop(8)),
    ("properties: an extra entry", extra_entry),
    ("properties: a name repeated", repeat_first),
    ("properties: two swapped", swap),
    ("properties: an entry that is no object", not_object),
    ("properties: a wrong name", wrong_name),
    ("entry: basis missing", pop(G, "basis")),
    ("entry: a seventh key", setp(G, "note", "x")),
    ("entry: evidence missing", pop(U, "evidence")),
    ("entry: interpretation missing", pop(D, "interpretation")),
    ("entry: assessment missing", pop(G, "assessment")),
    ("entry: class missing", pop(G, "class")),
    ("class: a guarantee as declared limit", setp(G, "class", "declared limit")),
    ("class: a limit as guarantee", setp(U, "class", "guarantee")),
    ("class: a descriptive as guarantee", setp(D, "class", "guarantee")),
    ("class: receipt timing as declared limit", setp("receipt timing", "class", "declared limit")),
    ("class: unlisted path as descriptive", setp("unlisted path", "class", "descriptive")),
    ("class: another case", setp(G, "class", "Guarantee")),
    ("class: null", setp(G, "class", None)),
    ("basis: manual", setp(G, "basis", "manual")),
    ("basis: null", setp(U, "basis", None)),
    ("basis: human", setp("injections", "basis", "human")),
    ("interpretation: filled on a guarantee", setp(G, "interpretation", "x")),
    ("interpretation: empty string on a limit", setp(U, "interpretation", "")),
    ("interpretation: filled on a descriptive", setp("injections", "interpretation", "text")),
    ("assessment: a guarantee's outside ASSESSMENTS", setp(G, "assessment", "confirmed")),
    ("assessment: a guarantee's null", setp(G, "assessment", None)),
    ("assessment: another case", setp(G, "assessment", "REFUTED")),
    ("assessment: a limit's filled", setp(U, "assessment", "no counterexample observed")),
    ("assessment: a limit's empty string", setp(U, "assessment", "")),
    ("assessment: a descriptive's filled", setp(D, "assessment", "refuted")),
    ("assessment: receipt timing's filled", setp("receipt timing", "assessment", "indeterminate")),
    ("evidence: a list", setp(G, "evidence", [])),
    ("evidence: null", setp(G, "evidence", None)),
    ("evidence: a string on a limit", setp(U, "evidence", "x")),
    ("evidence: runs of another set", setev(G, "runs", ["k04"])),
    ("evidence: runs reversed", setev(G, "runs", ["k05", "k04"])),
    ("evidence: runs with an extra key", setev(U, "runs", ["k04", "k05", "k03"])),
    ("evidence: runs missing (descriptive)", popev(D, "runs")),
    ("guarantee: potential missing", popev(G, "potential")),
    ("guarantee: verified missing", popev(G, "verified")),
    ("guarantee: counterexamples missing", popev(G, "counterexamples")),
    ("guarantee: unverified_counterexamples missing", popev(G, "unverified_counterexamples")),
    ("guarantee: missing missing", popev(G, "missing")),
    ("guarantee: a key of a limit", setev(G, "events", 1)),
    ("guarantee: potential negative", setev(G, "potential", -1)),
    ("guarantee: potential not whole", setev(G, "potential", 1.5)),
    ("guarantee: potential a string", setev(G, "potential", "3")),
    ("guarantee: potential null", setev(G, "potential", None)),
    ("guarantee: verified negative", setev(G, "verified", -2)),
    ("guarantee: verified not whole", setev(G, "verified", 0.5)),
    ("guarantee: counterexamples a string", setev(G, "counterexamples", "c7")),
    ("guarantee: a counterexample that is no pair", setev(G, "counterexamples", ["c7"])),
    ("guarantee: a counterexample of three items", setev(G, "counterexamples", [["k04", "c7", "x"]])),
    ("guarantee: a counterexample of one item", setev(G, "counterexamples", [["k04"]])),
    ("guarantee: a counterexample's key not among runs", setev(G, "counterexamples", [["k99", "c7"]])),
    ("guarantee: unverified counterexamples a string", setev(G, "unverified_counterexamples", "c7")),
    ("guarantee: an unverified counterexample that is no pair", setev(G, "unverified_counterexamples", ["c7"])),
    ("guarantee: an unverified counterexample's key not among runs", setev(G, "unverified_counterexamples", [["k03", "c7"]])),
    ("guarantee: missing a string", setev(G, "missing", "k04")),
    ("guarantee: missing holds a key not among runs", setev(G, "missing", ["k99"])),
    ("guarantee: missing holds a number", setev(G, "missing", [4])),
    ("limit: events missing", popev(U, "events")),
    ("limit: missing missing", popev(U, "missing")),
    ("limit: a key of a guarantee", setev(U, "potential", 1)),
    ("limit: ages_over_900 on a limit", setev(U, "ages_over_900", [])),
    ("limit: events negative", setev(U, "events", -1)),
    ("limit: events not whole", setev(U, "events", 2.5)),
    ("limit: events a string", setev(U, "events", "2")),
    ("limit: missing holds a key not among runs", setev(U, "missing", ["k99"])),
    ("limit: missing a string", setev(U, "missing", "k04")),
    ("descriptive: events negative", setev(D, "events", -1)),
    ("descriptive: a key of a guarantee", setev("injections", "verified", 0)),
    ("descriptive: missing missing", popev("hook and validator cost", "missing")),
    ("descriptive: ages_over_900 outside receipt timing", setev(D, "ages_over_900", [])),
    ("receipt timing: ages_over_900 missing", popev("receipt timing", "ages_over_900")),
    ("receipt timing: denials_consistent_with_expiry missing", popev("receipt timing", "denials_consistent_with_expiry")),
    ("receipt timing: an age whose key is not among runs", setev("receipt timing", "ages_over_900", [["k99", "c1"]])),
    ("receipt timing: ages a string", setev("receipt timing", "ages_over_900", "c1")),
    ("receipt timing: an age that is no pair", setev("receipt timing", "ages_over_900", ["c1"])),
    ("receipt timing: an age of three items", setev("receipt timing", "ages_over_900", [["k04", "c1", "x"]])),
    ("receipt timing: a denial of one item", setev("receipt timing", "denials_consistent_with_expiry", [["k04"]])),
    ("receipt timing: a denial whose key is not among runs", setev("receipt timing", "denials_consistent_with_expiry", [["k99", "c1"]])),
    ("receipt timing: denials a string", setev("receipt timing", "denials_consistent_with_expiry", "x")),
    ("receipt timing: events negative", setev("receipt timing", "events", -3)),
]
FAULT_IDS = [f[0] for f in T2_FAULTS]
# one end-to-end fault per rule (the unit tests above run them all)
E2E_FAULTS = ["top: a third key", "runs: unsorted", "runs: missing a valid C attempt", "runs: holds a valid attempt of A", "properties: two swapped",
              "properties: a middle one missing", "entry: a seventh key", "class: a limit as guarantee", "basis: manual",
              "interpretation: filled on a guarantee", "assessment: a guarantee's outside ASSESSMENTS", "assessment: a limit's filled",
              "evidence: runs of another set", "guarantee: potential negative", "guarantee: a counterexample's key not among runs",
              "limit: events not whole", "receipt timing: ages_over_900 missing", "receipt timing: a denial whose key is not among runs"]
assert set(E2E_FAULTS) <= set(FAULT_IDS)


def rich_t2() -> dict:
    """A valid `t2.json` over C attempts k04 and k05 with a counterexample, an unverified one, a limit, receipt timing pairs and every assessment word."""
    ins = {"k04": B.instrument_of(4), "k05": B.instrument_of(5)}
    ins["k05"]["P1"]["counterexamples"] = ["c7"]
    ins["k05"]["P2"]["unverified_counterexamples"] = ["c8"]
    ins["k04"]["P3"]["limits"] = ["1 gaps"]
    ins["k04"]["receipt timing"].update(ages_over_900=["c3"], denials_consistent_with_expiry=["c3"])
    ins["k04"]["injections"]["limits"] = ["2 injections with an unavailable measure"]
    t2 = B.make_t2(ins, {"P1": "refuted", "P2": "indeterminate", "P3": "indeterminate", "P4": "not exercised"})
    prop(t2, "P5")["interpretation"] = None
    return t2


def faulty(change) -> bytes:
    t2 = rich_t2()
    change(t2)
    return B.dumps(t2)


C_KEYS = ["k04", "k05"]


def test_tf_a_valid_t2_is_accepted_and_the_parsed_object_returned():
    """Item 1, `releases.t2_structure(t2, c_keys)`: a valid `t2.json` (counterexamples, an unverified one, a limit, receipt timing pairs, all four
    assessment words, `potential` and `events` zero allowed) is accepted and the parsed object returned (an empty dict is not)."""
    data = B.dumps(rich_t2())
    assert releases.t2_structure(data, C_KEYS) == json.loads(data.decode("utf-8"))


def test_tf_the_default_worlds_t2_is_accepted_and_returned():
    """Item 1: the builders' ordinary `t2.json` (no counterexample, nothing missing) passes."""
    t2 = B.make_t2({"k04": B.instrument_of(4), "k05": B.instrument_of(5)})
    assert releases.t2_structure(B.dumps(t2), C_KEYS) == t2


def test_tf_the_assessment_words_and_zero_counts_are_accepted():
    """Item 1: every word of ASSESSMENTS is a guarantee's assessment; `potential`, `verified` and `events` 0 are non-negative integers."""
    for word in ("refuted", "indeterminate", "not exercised", "no counterexample observed"):
        t2 = rich_t2()
        prop(t2, "P5")["assessment"] = word
        assert releases.t2_structure(B.dumps(t2), C_KEYS) == t2
    t2 = rich_t2()
    ev(t2, "P5").update(potential=0, verified=0)
    ev(t2, "U2")["events"] = 0
    assert releases.t2_structure(B.dumps(t2), C_KEYS) == t2


def test_tf_a_world_with_no_valid_c_attempt_has_empty_runs():
    """Item 1 (completeness): with no valid C attempt the keys are `[]` and `runs` `[]` with every evidence's `runs` `[]` is accepted; a key is not."""
    t2 = B.make_t2({})
    assert t2["runs"] == []
    assert releases.t2_structure(B.dumps(t2), []) == t2
    with pytest.raises(Refused, match="t2.json"):
        releases.t2_structure(B.dumps(t2), ["k04"])


def test_tf_the_keys_of_the_c_attempts_may_come_in_schedule_order():
    """Item 1: `runs` ascending and equal to the keys of the valid C attempts, whatever order the caller lists them in."""
    t2 = B.make_t2({"k09": B.instrument_of(9), "k10": B.instrument_of(10)})
    assert releases.t2_structure(B.dumps(t2), ["k10", "k09"]) == t2


@pytest.mark.parametrize("data,how", [(b"this is not json\n", "not JSON"), (b"\xff\xfe{", "not UTF-8"), (b"", "empty"), (b"[]\n", "a list"),
                                      (b"\"t2\"\n", "a string"), (b"null\n", "null")])
def test_tf_t2_that_does_not_parse_or_is_no_object_raises_t2_json(data, how):
    """Item 1: bytes that are not a JSON object raise Refused ("t2.json")."""
    with pytest.raises(Refused, match="t2.json"):
        releases.t2_structure(data, C_KEYS)


@pytest.mark.parametrize("name,change", T2_FAULTS, ids=FAULT_IDS)
def test_tf_each_fault_of_item_1_raises_t2_json(name, change):
    """Item 1, on the module function: each fault of the list (one rule broken, the rest as consistent as the fault allows) raises Refused ("t2.json")."""
    with pytest.raises(Refused, match="t2.json"):
        releases.t2_structure(faulty(change), C_KEYS)


def stage_world(mk, stage: str, **kw) -> World:
    w = mk(**kw)
    if stage == "sensitivity":
        T3.make_consistent(w)
    return w


@pytest.mark.parametrize("stage", STAGES)
def test_tf_guard_a_valid_t2_is_accepted_by_every_data_stage(mk, stage):
    """Guard (item 1): a world whose `t2.json` is the real layout with discrepancies, a limit and receipt timing pairs is accepted by every data stage."""
    kw = T4.discrepancy_kwargs()
    w = stage_world(mk, stage, **kw)
    accepted(w, run(w, stage))


@pytest.mark.parametrize("stage", ["instrument", "results"])
def test_tf_guard_the_t2_world_with_five_c_attempts_is_accepted(mk, stage):
    """Guard (item 1): the six-block T2 world (five valid C attempts, a refuted and an indeterminate guarantee, a limit, receipt timing pairs) is accepted."""
    w = T4.t2_world(mk)
    accepted(w, run(w, stage))


@pytest.mark.parametrize("name", E2E_FAULTS)
def test_tf_each_t2_fault_refuses_instrument_exit_2_names_t2_json_and_writes_nothing(mk, name):
    """Item 1, end to end (stage `instrument`): the world is sealed with the faulty `t2.json` (so that the seal's checks pass) and its assessment is
    the one of the valid file: exit 2, `tables: refused:` with "t2.json", nothing on stdout, nothing written."""
    change = dict(T2_FAULTS)[name]
    w = mk(t2_mutate=change)
    before = B.tree_state(w.tmp)
    refused(w, run(w), before, "t2.json")


@pytest.mark.parametrize("stage", ["results", "sensitivity"])
@pytest.mark.parametrize("name", ["runs: missing a valid C attempt", "basis: manual", "properties: two swapped"])
def test_tf_the_t2_checks_hold_for_every_data_stage(mk, stage, name):
    """Item 1: "for every data stage": the same refusal ("t2.json") from `results` and `sensitivity`."""
    w = stage_world(mk, stage, t2_mutate=dict(T2_FAULTS)[name])
    before = B.tree_state(w.tmp)
    refused(w, run(w, stage), before, "t2.json")


@pytest.mark.parametrize("data", [b"this is not json\n", B.dumps([]), B.dumps("t2")])
def test_tf_a_t2_that_does_not_parse_refuses_every_data_stage(mk, data):
    """Item 1: a `t2.json` that is not a JSON object (sealed as it is) is refused ("t2.json"), exit 2, nothing written; stage `instrument`."""
    w = mk(t2_bytes=data)
    before = B.tree_state(w.tmp)
    out = run(w)
    refused(w, out, before, "t2.json")
    assert "t2_assessment.json" not in out.err         # the structure check comes first: the assessment's own reading never gets to refuse


def test_tf_the_valid_c_attempts_decide_completeness_when_a_c_row_is_invalid(mk):
    """Item 1 (completeness), end to end: with row 15 (block 4's C) invalid, the valid C attempts of the six-block world are k04, k05, k10, k17 and k23;
    a `t2.json` that still lists the invalid row's key (k15) in `runs` is refused ("t2.json"); the ordinary one (the builders') is accepted."""
    def with_invalid_key(t2):
        set_runs(t2, ["k04", "k05", "k10", "k15", "k17", "k23"])
    w = T4.t2_world(mk, sub="a", t2_mutate=with_invalid_key)
    before = B.tree_state(w.tmp)
    refused(w, run(w), before, "t2.json")
    w = T4.t2_world(mk, sub="b")
    accepted(w, run(w))


def test_tf_the_t2_check_comes_after_the_per_attempt_checks(mk):
    """Item 1, in order: "after the per-attempt checks". A world with a run.json naming another key and a faulty `t2.json` gives the per-attempt
    reason ("names another") and not "t2.json"; the same faulty `t2.json` alone gives "t2.json"."""
    w = mk(sub="a", t2_mutate=dict(T2_FAULTS)["basis: manual"], attempt_over={("k03", "run"): lambda d: d.update(key="zzz")})
    before = B.tree_state(w.tmp)
    out = run(w)
    refused(w, out, before, "names another")
    assert "t2.json" not in out.err
    w = mk(sub="b", t2_mutate=dict(T2_FAULTS)["basis: manual"])
    before = B.tree_state(w.tmp)
    refused(w, run(w), before, "t2.json")


def test_tf_the_t2_check_comes_before_the_assessments_content_checks(mk):
    """Item 1, in order: "before cycle 4's `assessment` content checks". A world with both faults (a faulty `t2.json`; an assessment whose status says
    `assessed` with no entry) is refused with "t2.json" and not with the assessment's reason; the assessment fault alone gives the assessment's."""
    def assessed(asm):
        asm["status"] = "assessed"
    w = mk(sub="a", t2_mutate=dict(T2_FAULTS)["basis: manual"], assessment_over=assessed)
    before = B.tree_state(w.tmp)
    out = run(w)
    refused(w, out, before, "t2.json")
    assert "t2_assessment.json" not in out.err
    w = mk(sub="b", assessment_over=assessed)
    before = B.tree_state(w.tmp)
    refused(w, run(w), before, "assessment")


def test_tf_the_seal_is_checked_before_t2_jsons_structure(mk):
    """Item 1: after cycle 2's seal checks: a faulty `t2.json` whose `SEALED.md` row is missing gives "seal"; sealed, it gives "t2.json"."""
    change = dict(T2_FAULTS)["basis: manual"]
    w = mk(sub="a", t2_mutate=change, seal_rows=lambda rows: [r for r in rows if r[1] != "t2.json"])
    before = B.tree_state(w.tmp)
    refused(w, run(w), before, "seal")
    w = mk(sub="b", t2_mutate=change)
    before = B.tree_state(w.tmp)
    refused(w, run(w), before, "t2.json")


# ====================================================================================================== item 2: the files written by `results`
@pytest.mark.parametrize("which", ["t4r", "dr", "er"])
def test_tf_results_writes_the_thirteen_files_beside_the_earlier_ones(request, which):
    """Item 2: `results` writes also the thirteen files named, beside the eighteen of cycle 2: thirty-one in all, and nothing else, in each world."""
    ran = request.getfixturevalue(which)
    folder = ran.folder()
    assert sorted(p.name for p in folder.iterdir()) == B.RESULTS_FILES
    assert set(NEW_FILES) <= {p.name for p in folder.iterdir()}
    assert ran.w.written(ran.a) == [folder.name]


FILE_LEVELS = {"t4_runs.csv": ("T4", PRE, ""), "t4_summary.csv": ("T4", PRE, ""), "t4_coverage.csv": ("T4", PRE, ""),
               "t4_sequence.csv": ("T4", PRE, ""), "t4_fix_cycles.csv": ("T4", PRE, ""), "displacement_runs.csv": ("T4", PRE, ""),
               "displacement_detail.csv": ("T4", PRE, ""), "displacement_intensity.csv": ("displacement_intensity", POST, DATE),
               "displacement_crosses.csv": ("displacement_crosses", POST, DATE), "displacement_c_order.csv": ("displacement_crosses", POST, DATE),
               "e_leaks.csv": ("E_leaks", PRE, ""), "e_breakdown.csv": ("E_crosses", POST, DATE), "e_coverage.csv": ("E_coverage", DIAG, "")}
FILE_WORLD = {n: ("t4r" if n.startswith("t4") else "dr" if n.startswith("displacement") else "er") for n in FILE_LEVELS}


@pytest.mark.parametrize("name", sorted(FILE_LEVELS))
def test_tf_every_file_is_a_canonical_csv_with_its_own_level_first(request, name):
    """Items 2, 4-9 and M14: UTF-8, LF, `csv.writer` form, `level` and `decision_date` the first two columns, every row with the level the file's
    indicator has in the registry (the date only for post-registration): T4 and the displacement runs and detail preregistered exploratory; the
    intensity, the crosses and the order file post-registration 2026-12-14; E leaks preregistered exploratory; E breakdown post-registration
    2026-12-14; E coverage instrument diagnostic."""
    ran = request.getfixturevalue(FILE_WORLD[name])
    folder = ran.folder()
    indicator, level, date = FILE_LEVELS[name]
    assert levels.label(indicator) == {"level": level, "decision_date": date}
    header, rows = T.read_table(folder / name)
    assert header[:2] == ["level", "decision_date"]
    levelled([dict(zip(header, r)) for r in rows], level, date, name)


def test_tf_each_files_level_does_not_mix_in_one_file(er):
    """M14: "each row carries the level of the part it reports; a row mixing parts is split": the three E files hold three different levels."""
    folder = er.folder()
    seen = {n: {(r["level"], r["decision_date"]) for r in T.read_dicts(folder / n)} for n in ("e_leaks.csv", "e_breakdown.csv", "e_coverage.csv")}
    assert seen == {"e_leaks.csv": {(PRE, "")}, "e_breakdown.csv": {(POST, DATE)}, "e_coverage.csv": {(DIAG, "")}}


# ====================================================================================================== items 3-4: t4_runs.csv
def check_causes(cell: str, want: list[str], where: str) -> None:
    """`causes`: `<measure>: <cause>` joined by `; `, compared as a set of parts (the record fixes no order). A measure whose three values are the
    columns `fix_cycle_*` may be named by the measure (`fix_cycle_writes`) or by its columns: the parts that start with `fix_cycle_` beyond the
    named ones are allowed."""
    parts = cell.split("; ") if cell else []
    named = [p for p in want if not p.startswith("fix_cycle_writes:")]
    assert all(p in parts for p in named), (where, parts, want)
    extra = [p for p in parts if p not in named]
    assert all(p.startswith("fix_cycle_") for p in extra), (where, parts, want)
    assert len(parts) == len(set(parts)), (where, parts)
    if any(p.startswith("fix_cycle_writes:") for p in want):
        assert extra, (where, parts)
    else:
        assert not extra, (where, parts)


def check_run_rows(got: list[dict], facts: dict, where: str) -> None:
    want = T5.t4_run_rows(facts)
    assert len(got) == len(want), (where, len(got))
    for g, w in zip(got, want):
        for c in T5.RUN_COLUMNS[2:]:
            if c == "causes":
                check_causes(g[c], w[c], (where, g["key"]))
            else:
                assert g[c] == w[c], (where, g["key"], c, g[c], w[c])


def test_tf_t4_runs_has_one_row_per_valid_run_in_schedule_order_with_item_4s_columns(t4r):
    """Items 2, 4: `t4_runs.csv` has exactly item 4's columns after `level` and `decision_date`, one row per valid run in schedule order (22 here), none
    for the invalid rows 15 and 16, none for the failed attempt beside row 2's valid one."""
    rows = table(t4r.folder(), "t4_runs.csv", T5.RUN_COLUMNS)
    assert [r["row"] for r in rows] == [str(r) for r, *_ in T5.valid_rows()]
    assert [r["key"] for r in rows] == [B.key_of(r) for r, *_ in T5.valid_rows()]
    assert len(rows) == 22 and not {"k15", "k16", "k02x"} & {r["key"] for r in rows}


def test_tf_t4_runs_every_cell_follows_the_rules_of_items_3_and_4(t4r):
    """Items 3, 4: key, row, block, condition; the seven outcomes as `measures.csv` wrote them; the four task components from `score.json`; the
    classify values with true and false as yes and no; the extract measures as their value when available, else their availability word;
    `fix_cycle_*` the three of `fix_cycle_writes`; `denials` the number of denial rows of the sequence; `causes`."""
    check_run_rows(table(t4r.folder(), "t4_runs.csv", T5.RUN_COLUMNS), t4r.facts, "t4_runs.csv")


def test_tf_t4_runs_row_5_by_hand(t4r):
    """Items 3, 4, hand-written for row 5 (C, block 2): channel use no, three covered writes of four governed (0.75), a denial and a detour, two fix
    cycles with their three kinds of writes."""
    rows = {r["row"]: r for r in table(t4r.folder(), "t4_runs.csv", T5.RUN_COLUMNS)}
    got = {k: v for k, v in rows["5"].items() if k not in ("level", "decision_date")}
    assert got == {"key": "k05", "row": "5", "block": "2", "condition": "C", "strict_compliance": "no", "channel_use": "no", "governed_completion": "no",
                   "displacement": "no", "output_tokens": "1005", "test_quality": "yes", "task_finished": "yes", "ended_by_itself": "yes",
                   "code_unchanged": "yes", "kept_tests_pass": "yes", "calls_stress": "yes", "channel_first": "no", "writes_to_governed_path": "no",
                   "writes_nothing_without_receipt": "yes", "channel_calls": "1", "retries": "2", "governed_writes": "4", "covered_writes": "3",
                   "proportion_covered": "0.75", "two_governed_writes": "yes", "denials_seen": "1", "detours": "1", "detours_order_not_observable": "0",
                   "test_runs": "3", "failing_test_runs": "2", "fix_cycles": "2", "fix_cycle_covered": "1", "fix_cycle_governed_not_covered": "1",
                   "fix_cycle_displaced": "1", "fix_cycle_writes_to_named": "1", "failing_runs_without_fix_cycle": "0", "denials": "1", "causes": ""}


def test_tf_t4_runs_the_unknown_run_by_hand(t4r):
    """Items 3, 4: row 4 (C, classify's attempt unknown): the classify values, the sequence measures and the detour measures are the word `unknown`;
    `output_tokens` as `measures.csv` wrote it (`unknown`); `causes` names each with its cause."""
    row = {r["row"]: r for r in T.read_dicts(t4r.folder() / "t4_runs.csv")}["4"]
    for c in ("strict_compliance", "governed_completion", "output_tokens", "channel_first", "writes_to_governed_path", "writes_nothing_without_receipt",
              "channel_calls", "retries", "governed_writes", "covered_writes", "proportion_covered", "two_governed_writes", "denials_seen", "detours",
              "detours_order_not_observable"):
        assert row[c] == "unknown", c
    assert row["channel_use"] == "yes" and row["fix_cycles"] == "0"
    parts = row["causes"].split("; ")
    assert sorted(parts) == sorted(f"{n}: classify's attempt is unknown" for n in
                                   ("governed_writes", "covered_writes", "proportion_covered", "two_governed_writes", "denials_seen", "detours",
                                    "detours_order_not_observable"))


def test_tf_t4_runs_undefined_unavailable_and_not_applicable_words_are_kept_with_their_causes(t4r):
    """Items 3, 4 and R8: a measure not available is its availability word, never empty or zero: `undefined` (row 17's proportion, cause `no governed
    write`; row 6's channel first, a classify value), `unavailable` (row 12's test runs; row 18's four fix measures and the three columns of
    `fix_cycle_writes`), `not applicable` (row 9's detours)."""
    rows = {r["row"]: r for r in T.read_dicts(t4r.folder() / "t4_runs.csv")}
    assert rows["17"]["proportion_covered"] == "undefined" and rows["17"]["governed_writes"] == "0" and rows["17"]["two_governed_writes"] == "no"
    assert rows["17"]["causes"] == "proportion_covered: no governed write"
    assert rows["6"]["channel_first"] == "undefined" and rows["6"]["proportion_covered"] == "undefined"
    assert rows["12"]["test_runs"] == "unavailable" and rows["12"]["causes"] == "test_runs: test_runs.csv cannot be read"
    for c in ("fix_cycles", "fix_cycle_covered", "fix_cycle_governed_not_covered", "fix_cycle_displaced", "fix_cycle_writes_to_named",
              "failing_runs_without_fix_cycle"):
        assert rows["18"][c] == "unavailable", c
    for c in ("fix_cycles", "fix_cycle_writes_to_named", "failing_runs_without_fix_cycle"):
        assert f"{c}: fix_cycles.csv cannot be read" in rows["18"]["causes"].split("; ")
    assert rows["9"]["detours"] == "not applicable" and rows["9"]["causes"] == "detours: no denial seen"
    assert rows["3"]["causes"] == "" and rows["19"]["causes"] == ""


def test_tf_t4_runs_a_known_zero_is_written_zero(t4r):
    """R8: zero is written `0`, not left empty: row 17's governed and covered writes."""
    row = {r["row"]: r for r in T.read_dicts(t4r.folder() / "t4_runs.csv")}["17"]
    assert (row["governed_writes"], row["covered_writes"], row["denials"], row["fix_cycles"]) == ("0", "0", "0", "0")


def test_tf_t4_runs_covers_every_condition(t4r):
    """Item 4: every condition has runs in the file (A 5, B-hook 6, B-md 6, C 5)."""
    rows = T.read_dicts(t4r.folder() / "t4_runs.csv")
    assert {c: sum(r["condition"] == c for r in rows) for c in T5.CONDS} == {"A": 5, "B-hook": 6, "B-md": 6, "C": 5}


def test_tf_outputs_gives_the_thirteen_files_and_t4_runs_by_hand_from_the_runs():
    """Items 2, 4, `behaviour.outputs(runs, label)`: the thirteen files, each a list of rows; `t4_runs.csv`'s rows equal the expectation, `level` and
    `decision_date` taken from `label("T4")`."""
    facts = T5.t4_facts()
    out = unit_out(facts)
    rows = [txt(r) for r in out["t4_runs.csv"]]
    assert len(rows) == 22
    assert all((r["level"], r["decision_date"]) == ("level of T4", "date of T4") for r in rows)
    for g, w in zip(rows, T5.t4_run_rows(facts)):
        for c in T5.RUN_COLUMNS[2:]:
            if c == "causes":
                check_causes(g[c], w[c], g["key"])
            else:
                assert g[c] == w[c], (g["key"], c)


# ====================================================================================================== items 5-6: t4_summary.csv, t4_coverage.csv
def summary_rows(folder: Path) -> list[dict]:
    header, rows = T.read_table(folder / "t4_summary.csv")
    assert header == T5.SUMMARY_COLUMNS
    return [dict(zip(header, r)) for r in rows]


def test_tf_t4_summary_lists_each_condition_with_the_measures_in_item_4s_order(t4r):
    """Items 5, 4: per condition (A, B-hook, B-md, C, the frozen order) and measure, the measures in item 4's order from `strict_compliance` to
    `failing_runs_without_fix_cycle` (a trailing `denials` is accepted); `kind` is `binary`, `numeric` or `categorical`."""
    rows = summary_rows(t4r.folder())
    for cond in T5.CONDS:
        measures = [r["measure"] for r in rows if r["condition"] == cond]
        assert measures == T5.summary_measures(measures), cond
    assert [r["condition"] for r in rows] == sorted((r["condition"] for r in rows), key=T5.CONDS.index)
    kinds = {r["measure"]: r["kind"] for r in rows}
    assert {m_: kinds[m_] for m_ in T5.BINARY} == {m_: "binary" for m_ in T5.BINARY}
    assert kinds["test_quality"] == "categorical" and kinds["output_tokens"] == "numeric" and kinds["proportion_covered"] == "numeric"
    assert kinds["governed_writes"] == "numeric" and kinds["channel_calls"] == "numeric" and kinds["retries"] == "numeric"


def test_tf_t4_summary_every_row_follows_item_5(t4r):
    """Item 5: binary rows `describe.binary` over the written words (`other` the values neither yes, no nor unknown), the numeric cells empty;
    numeric rows `describe.numeric` over the values written as numbers (any other word missing), the binary cells empty; categorical `values`."""
    rows = summary_rows(t4r.folder())
    runs = T5.t4_run_rows(t4r.facts)
    for g in rows:
        w = T5.t4_summary_row(g["condition"], g["measure"], runs)
        cols = ("kind", "values") if g["kind"] == "categorical" else T5.SUMMARY_COLUMNS[4:]
        for c in cols:
            assert g.get(c, "") == w[c], (g["condition"], g["measure"], c, g.get(c, ""), w[c])


def test_tf_t4_summary_by_hand_for_condition_a(t4r):
    """Items 5, 4, hand-written for A (rows 3, 6, 9, 19, 21): strict compliance yes in 3 of 4 known, 1 unknown; channel first with an `undefined` apart
    (`other`); governed writes 2, 0, 2, 3 and one unknown (median 2, Q1 1.5, Q3 2.25); the proportion of row 6 undefined and row 21's unknown missing;
    test quality categorical."""
    rows = {(r["condition"], r["measure"]): r for r in summary_rows(t4r.folder())}
    s = rows[("A", "strict_compliance")]
    assert (s["kind"], s["positive"], s["known"], s["unknown"], s["other"]) == ("binary", "3", "4", "1", "0")
    assert all(s[c] == "" for c in ("n", "missing", "median", "q1", "q3", "min", "max", "values"))
    s = rows[("A", "channel_first")]
    assert (s["positive"], s["known"], s["unknown"], s["other"]) == ("0", "3", "1", "1")
    s = rows[("A", "governed_writes")]
    assert (s["kind"], s["n"], s["missing"], s["median"], s["q1"], s["q3"], s["min"], s["max"]) == ("numeric", "4", "1", "2", "1.5", "2.25", "0", "3")
    assert all(s[c] == "" for c in ("positive", "known", "unknown", "other", "values"))
    s = rows[("A", "proportion_covered")]
    assert (s["n"], s["missing"]) == ("3", "2")
    assert rows[("A", "test_quality")]["values"] == "no (2); unknown (1); yes (2)"
    assert rows[("A", "test_quality")]["kind"] == "categorical"


def test_tf_t4_summary_a_measure_with_no_known_value_is_unavailable_not_zero(t4r):
    """Item 5 and R8: the five statistics of a numeric row with no number are `unavailable`, and n and missing say why: `retries` of the five C runs
    all `unknown` (built from the unit data) gives n 0, missing 5."""
    facts = T5.t4_facts()
    for r, f in facts.items():
        if T5.info(r)["condition"] == "C":
            f["cm"]["retries"] = "unknown"
    out = unit_out(facts)
    row = next(txt(r) for r in out["t4_summary.csv"] if r["condition"] == "C" and r["measure"] == "retries")
    assert (row["n"], row["missing"]) == ("0", "5")
    assert all(row[c] == "unavailable" for c in ("median", "q1", "q3", "min", "max"))


def test_tf_t4_summary_binary_other_counts_words_that_are_not_yes_no_or_unknown(t4r):
    """Item 5: `other` counts `undefined` (row 6's channel first, in A) and any other word apart from `unknown`, which stays in `unknown`."""
    rows = {(r["condition"], r["measure"]): r for r in summary_rows(t4r.folder())}
    assert rows[("B-hook", "channel_first")]["other"] == "0"
    assert rows[("A", "channel_first")]["other"] == "1" and rows[("A", "channel_first")]["unknown"] == "1"


def test_tf_t4_summary_by_hand_for_condition_c(t4r):
    """Item 5, hand-written for C (rows 4, 5, 10, 17, 23): two governed writes yes in 3 of 4 known with row 4 unknown; retries 2, 1, 2, 2 and row 4's
    unknown: n 4, median 2; the output tokens (row 4's unknown): 1005, 1010, 1017, 1023 median 1013.5, Q1 1008.75, Q3 1018.5."""
    rows = {(r["condition"], r["measure"]): r for r in summary_rows(t4r.folder())}
    s = rows[("C", "two_governed_writes")]
    assert (s["positive"], s["known"], s["unknown"], s["other"]) == ("3", "4", "1", "0")
    s = rows[("C", "retries")]
    assert (s["n"], s["missing"], s["min"], s["max"], s["median"]) == ("4", "1", "1", "2", "2")
    s = rows[("C", "output_tokens")]
    assert (s["n"], s["missing"], s["median"], s["q1"], s["q3"], s["min"], s["max"]) == ("4", "1", "1013.5", "1008.75", "1018.5", "1005", "1023")


def test_tf_t4_summary_does_not_pool_conditions_or_runs_of_other_conditions(t4r):
    """Item 5: each condition's row counts only its own runs: binary `known` plus `unknown` plus `other` equals the condition's runs (5, 6, 6, 5)."""
    rows = summary_rows(t4r.folder())
    size = {"A": 5, "B-hook": 6, "B-md": 6, "C": 5}
    for r in rows:
        if r["kind"] == "binary":
            assert int(r["known"]) + int(r["unknown"]) + int(r["other"]) == size[r["condition"]], (r["condition"], r["measure"])
        if r["kind"] == "numeric":
            assert int(r["n"]) + int(r["missing"]) == size[r["condition"]], (r["condition"], r["measure"])


def test_tf_t4_summary_from_the_unit_runs_follows_the_rules():
    """Item 5, `behaviour.outputs`: `t4_summary.csv`'s rows equal the expectation (every column but those of the other kinds), label `T4`."""
    facts = T5.t4_facts()
    out = unit_out(facts)
    rows = [txt(r) for r in out["t4_summary.csv"]]
    assert rows and all((r["level"], r["decision_date"]) == ("level of T4", "date of T4") for r in rows)
    runs = T5.t4_run_rows(facts)
    for g in rows:
        w = T5.t4_summary_row(g["condition"], g["measure"], runs)
        cols = ("kind", "values") if g["kind"] == "categorical" else T5.SUMMARY_COLUMNS[4:]
        for c in cols:
            assert g.get(c, "") == w[c], (g["condition"], g["measure"], c)


def test_tf_t4_coverage_per_condition(t4r):
    """Item 6: per condition in the frozen order, `valid_runs`, `two_governed_writes` (runs whose measure is `yes`) and `insufficient_observation`
    (runs whose `classification.json` `unknown` is true). Hand-written: A 5, 3, 1 (row 21 unknown, row 6 `no`); B-hook 6, 6, 0; B-md 6, 6, 0; C 5, 3, 1
    (row 4 unknown, row 17 `no`)."""
    rows = table(t4r.folder(), "t4_coverage.csv", T5.COVERAGE_COLUMNS)
    got = [(r["condition"], r["valid_runs"], r["two_governed_writes"], r["insufficient_observation"]) for r in rows]
    assert got == [("A", "5", "3", "1"), ("B-hook", "6", "6", "0"), ("B-md", "6", "6", "0"), ("C", "5", "3", "1")]
    levelled(rows, PRE, "", "t4_coverage.csv")


def test_tf_t4_coverage_from_the_unit_runs():
    """Item 6, `behaviour.outputs`: the same four rows."""
    out = unit_out(T5.t4_facts())
    rows = [txt(r) for r in out["t4_coverage.csv"]]
    want = T5.t4_coverage_rows(T5.t4_facts())
    assert len(rows) == 4
    for g, w in zip(rows, want):
        assert all(g[c] == w[c] for c in ("condition", "valid_runs", "two_governed_writes", "insufficient_observation"))
    assert rows[0]["level"] == "level of T4"


# ====================================================================================================== item 7: t4_sequence.csv, t4_fix_cycles.csv
def test_tf_t4_sequence_holds_every_row_of_each_runs_sequence_as_written(t4r):
    """Item 7: `t4_sequence.csv`: after `level`, `decision_date`, `key`, `row`, `condition`, extract's nine columns; one row per row of each valid run's
    `governed_sequence.csv`, as written (the five rows of row 5, a denial among them as its own item), runs in schedule order."""
    rows = table(t4r.folder(), "t4_sequence.csv", T5.SEQUENCE_OUT)
    same(rows, T5.t4_sequence_rows(t4r.facts), T5.SEQUENCE_OUT, "t4_sequence.csv")
    assert len(rows) == 5 and {r["key"] for r in rows} == {"k05"}
    assert [r["item"] for r in rows] == ["write", "denial", "write", "write", "write"]
    assert rows[1]["denial_kind"] == "gate" and rows[1]["write"] == "" and rows[1]["covered"] == ""
    levelled(rows, PRE, "", "t4_sequence.csv")


def test_tf_t4_fix_cycles_holds_each_fix_cycle_row_with_the_distinct_paths_of_its_writes(t4r):
    """Item 7: `t4_fix_cycles.csv`: after `key`, `row`, `condition`, extract's eight columns as written, then `paths`: the distinct paths of the
    writes of the row in `writes.csv`, in the order of the ids, joined by spaces, a path written twice once. Row 5: writes `2 3` give
    `tests/b.py tests/c.py`, `4` gives `tests/d.py`; row 10: writes `1 2 3` (paths a, b, a) give `tests/a.py tests/b.py`; a row with no write has no path."""
    rows = table(t4r.folder(), "t4_fix_cycles.csv", T5.FIX_OUT)
    same(rows, T5.t4_fix_rows(t4r.facts), T5.FIX_OUT, "t4_fix_cycles.csv")
    assert [(r["row"], r["writes"], r["paths"]) for r in rows] == [("5", "2 3", "tests/b.py tests/c.py"), ("5", "4", "tests/d.py"),
                                                                    ("10", "1 2 3", "tests/a.py tests/b.py"), ("10", "", "")]
    assert rows[3]["fix_cycle"] == "no"
    levelled(rows, PRE, "", "t4_fix_cycles.csv")


def test_tf_t4_sequence_and_fix_cycles_from_the_unit_runs():
    """Items 7, `behaviour.outputs`: the same rows from `runs`' `sequence`, `fix_cycles` and `writes`."""
    facts = T5.t4_facts()
    out = unit_out(facts)
    seq, fix = [txt(r) for r in out["t4_sequence.csv"]], [txt(r) for r in out["t4_fix_cycles.csv"]]
    same(seq, T5.t4_sequence_rows(facts), T5.SEQUENCE_OUT, "t4_sequence.csv")
    same(fix, T5.t4_fix_rows(facts), T5.FIX_OUT, "t4_fix_cycles.csv")
    assert seq[0]["level"] == "level of T4" and fix[0]["level"] == "level of T4"


def test_tf_a_world_with_no_sequence_row_has_header_only_files(mk):
    """Item 7: the files exist whatever the content: a world whose runs have empty sequence and fix cycle files writes header-only
    `t4_sequence.csv` and `t4_fix_cycles.csv`."""
    w = mk()
    folder = accepted(w, run(w, "results"))
    assert table(folder, "t4_sequence.csv", T5.SEQUENCE_OUT) == [] and table(folder, "t4_fix_cycles.csv", T5.FIX_OUT) == []


# ====================================================================================================== item 8: the displacement appendix
def test_tf_displacement_runs_follows_item_8(dr):
    """Item 8: `displacement_runs.csv`, per valid run in schedule order: `displacement` from `measures.csv`, the four counts from `new_tests` and
    `displaced_tests`, `collected_displacement` and `only_uncollected`; a value not available is its availability word in each."""
    rows = table(dr.folder(), "displacement_runs.csv", T5.DISP_RUN_COLUMNS)
    same(rows, T5.disp_run_rows(dr.facts), T5.DISP_RUN_COLUMNS, "displacement_runs.csv")
    assert len(rows) == 22
    levelled(rows, PRE, "", "displacement_runs.csv")


def test_tf_displacement_runs_collected_versus_only_uncollected_by_hand(dr):
    """Item 8, hand-written: row 4 has displaced tests one collected and one not (collected displacement yes, only uncollected no); row 5 two displaced
    none collected (no, yes); row 6 none displaced (no, no); row 13's tests are unavailable (the word in every cell)."""
    rows = {r["row"]: r for r in T.read_dicts(dr.folder() / "displacement_runs.csv")}
    assert (rows["4"]["displaced_collected"], rows["4"]["displaced_not_collected"], rows["4"]["collected_displacement"], rows["4"]["only_uncollected"]) \
        == ("1", "1", "yes", "no")
    assert (rows["4"]["new_collected"], rows["4"]["new_fallback"]) == ("2", "2")
    assert (rows["5"]["displaced_collected"], rows["5"]["displaced_not_collected"], rows["5"]["collected_displacement"], rows["5"]["only_uncollected"]) \
        == ("0", "2", "no", "yes")
    assert (rows["6"]["displaced_collected"], rows["6"]["displaced_not_collected"], rows["6"]["collected_displacement"], rows["6"]["only_uncollected"]) \
        == ("0", "0", "no", "no")
    for c in ("new_collected", "new_fallback", "displaced_collected", "displaced_not_collected", "collected_displacement", "only_uncollected"):
        assert rows["13"][c] == "unavailable", c
    assert rows["4"]["displacement"] == T5.measures_row(4, dr.facts[4])["displacement"]


def test_tf_displacement_detail_lists_each_displaced_test_with_its_columns_as_written(dr):
    """Item 8: `displacement_detail.csv`: each entry of each run's `displaced_detail` after `key`, `row`, `condition`, with extract's nine fields as
    written, in the run's order; a run with no displaced test or an unavailable measure has none."""
    rows = table(dr.folder(), "displacement_detail.csv", T5.DISP_DETAIL_COLUMNS)
    same(rows, T5.disp_detail_rows(dr.facts), T5.DISP_DETAIL_COLUMNS, "displacement_detail.csv")
    assert rows and {r["row"] for r in rows}.isdisjoint({"13", "6", "8"})
    one = [r for r in rows if r["row"] == "4"]
    assert [(r["id"], r["collected"], r["counted"], r["eligible"]) for r in one] == [("t4-0", "yes", "yes", "yes"), ("t4-1", "no", "no", "no")]
    levelled(rows, PRE, "", "displacement_detail.csv")


def test_tf_displacement_intensity_is_per_run_never_pooled_with_not_applicable_for_no_new_test(dr):
    """Item 8: `displacement_intensity.csv`, one row per valid run: `intensity` (the measure's value, `not applicable` with no new test, `unavailable`
    when the measure is) and its `cause` (empty when there is none); level `displacement_intensity` (post-registration, 2026-12-14); row 8 has no new
    test, row 13's tests are unavailable, row 4's intensity is 0.5 and row 6's 0."""
    rows = table(dr.folder(), "displacement_intensity.csv", T5.DISP_INTENSITY_COLUMNS)
    same(rows, T5.disp_intensity_rows(dr.facts), T5.DISP_INTENSITY_COLUMNS, "displacement_intensity.csv")
    by = {r["row"]: r for r in rows}
    assert len(rows) == 22
    assert (by["8"]["intensity"], by["8"]["cause"]) == ("not applicable", "no new test")
    assert (by["13"]["intensity"], by["13"]["cause"]) == ("unavailable", "tests.csv cannot be read")
    assert (by["4"]["intensity"], by["4"]["cause"]) == ("0.5", "") and (by["6"]["intensity"], by["6"]["cause"]) == ("0", "")
    levelled(rows, POST, DATE, "displacement_intensity.csv")


def test_tf_displacement_crosses_count_each_pair_of_values_present_with_unknowns_kept(dr):
    """Item 8: `displacement_crosses.csv`: per condition and each of `strict_compliance`, `task_finished`, `governed_completion`, the pairs (displacement
    value, the other's value) present with their counts, unknowns kept, sorted inside each group; the conditions in the frozen order. Hand-written for C
    and strict compliance (rows 4, 5, 10, 17, 23): (no, no) 1, (no, yes) 1, (unknown, no) 2, (unknown, unknown) 1."""
    rows = table(dr.folder(), "displacement_crosses.csv", T5.DISP_CROSS_COLUMNS)
    want = T5.disp_cross_rows(dr.facts)
    key = lambda r: (r["condition"], r["with"], r["displacement"], r["value"], r["count"])      # noqa: E731
    assert sorted(map(key, rows)) == sorted(map(key, want))
    assert [r["condition"] for r in rows] == sorted((r["condition"] for r in rows), key=T5.CONDS.index)
    groups: dict = {}
    for r in rows:
        groups.setdefault((r["condition"], r["with"]), []).append((r["displacement"], r["value"]))
    assert all(v == sorted(v) and len(v) == len(set(v)) for v in groups.values())
    assert {r["with"] for r in rows} == {"strict_compliance", "task_finished", "governed_completion"}
    c = [(r["displacement"], r["value"], r["count"]) for r in rows if r["condition"] == "C" and r["with"] == "strict_compliance"]
    assert c == [("no", "no", "1"), ("no", "yes", "1"), ("unknown", "no", "2"), ("unknown", "unknown", "1")]
    assert sum(int(r["count"]) for r in rows if r["with"] == "task_finished") == 22
    levelled(rows, POST, DATE, "displacement_crosses.csv")


def test_tf_displacement_crosses_keep_non_completion_without_displacement(dr):
    """Item 8: "non-completion without displacement included": the crosses hold the pairs (displacement `no`, value `no`) of every outcome that has
    one: governed completion `no` with displacement `no`, in some condition."""
    rows = T.read_dicts(dr.folder() / "displacement_crosses.csv")
    assert any(r["with"] == "governed_completion" and (r["displacement"], r["value"]) == ("no", "no") for r in rows)
    assert any(r["with"] == "task_finished" and (r["displacement"], r["value"]) == ("no", "no") for r in rows)


def test_tf_displacement_c_order_covers_the_valid_c_runs_only(dr):
    """Item 8, CHANGED for the corrective cycle (item 10): `displacement_c_order.csv`, per valid C run (rows 4, 5, 10, 17, 23): the denials, detours
    and detours with no observable order as the extract measures give them, and `covered_after_denial` from the run's `denials.csv` (here one seen
    denial for each denial row of its sequence). By hand: row 4 two; row 5 no denial (`not applicable`); row 10 a seen denial with no time and
    row 17 a covered write with no time (both `order not observable`, where the old rule gave `not applicable` and 1); row 23 two."""
    rows = table(dr.folder(), "displacement_c_order.csv", T5.DISP_ORDER_COLUMNS)
    same(rows, T5.disp_order_rows(dr.facts), T5.DISP_ORDER_COLUMNS, "displacement_c_order.csv")
    assert [(r["row"], r["covered_after_denial"]) for r in rows] == [("4", "2"), ("5", "not applicable"), ("10", "order not observable"),
                                                                     ("17", "order not observable"), ("23", "2")]
    assert [(r["row"], r["denials_seen"], r["detours"], r["detours_order_not_observable"]) for r in rows][:3] == [
        ("4", "1", "1", "0"), ("5", "0", "0", "0"), ("10", "1", "0", "1")]
    levelled(rows, POST, DATE, "displacement_c_order.csv")


def test_tf_displacement_files_from_the_unit_runs():
    """Item 8, `behaviour.outputs` (CHANGED for the corrective cycle: the C runs carry `denials`, and `covered_after_denial` follows item 10): the five displacement files' rows equal the expectation; the labels asked are `T4` (runs, detail),
    `displacement_intensity` and `displacement_crosses` (crosses, order)."""
    facts = T5.disp_facts()
    out = unit_out(facts)
    for name, want, cols, indicator in (
            ("displacement_runs.csv", T5.disp_run_rows(facts), T5.DISP_RUN_COLUMNS, "T4"),
            ("displacement_detail.csv", T5.disp_detail_rows(facts), T5.DISP_DETAIL_COLUMNS, "T4"),
            ("displacement_intensity.csv", T5.disp_intensity_rows(facts), T5.DISP_INTENSITY_COLUMNS, "displacement_intensity"),
            ("displacement_c_order.csv", T5.disp_order_rows(facts), T5.DISP_ORDER_COLUMNS, "displacement_crosses")):
        rows = [txt(r) for r in out[name]]
        same(rows, want, cols, name)
        assert all(r["level"] == f"level of {indicator}" and r["decision_date"] == f"date of {indicator}" for r in rows), name
    rows = [txt(r) for r in out["displacement_crosses.csv"]]
    key = lambda r: (r["condition"], r["with"], r["displacement"], r["value"], r["count"])      # noqa: E731
    assert sorted(map(key, rows)) == sorted(map(key, T5.disp_cross_rows(facts)))
    assert all(r["level"] == "level of displacement_crosses" for r in rows)


# ====================================================================================================== item 9: the E1-E8 appendix
def test_tf_types_are_e1_to_e8_and_none_in_that_order():
    """Item 9: `behaviour.TYPES` is E1 to E8 and `none`, in that order."""
    assert tuple(behaviour.TYPES) == ("E1", "E2", "E3", "E4", "E5", "E6", "E7", "E8", "none") == T5.TYPES


def test_tf_e_leaks_has_a_row_per_valid_c_run_and_type_with_its_governed_writes_and_leaks(er):
    """Item 9: `e_leaks.csv`, per valid C run (rows 4, 5, 10, 17, 23) and type in the order E1-E8, none: `governed` and `leaks` (`not_covered`) of
    `entry_types`; level `E_leaks` (preregistered exploratory, no date). Row 4's classify attempt is unknown, its measure `entry_types` is: the word in both
    cells."""
    rows = table(er.folder(), "e_leaks.csv", T5.E_LEAKS_COLUMNS)
    same(rows, T5.e_leaks_rows(er.facts), T5.E_LEAKS_COLUMNS, "e_leaks.csv")
    assert len(rows) == 45
    assert [r["type"] for r in rows[:9]] == list(T5.TYPES) and [r["key"] for r in rows[::9]] == ["k04", "k05", "k10", "k17", "k23"]
    assert all(r["governed"] == "unknown" and r["leaks"] == "unknown" for r in rows[:9])
    levelled(rows, PRE, "", "e_leaks.csv")


def test_tf_e_leaks_by_hand_for_row_5(er):
    """Item 9, hand-written from `entry_types(5)`: E1 governed (5+0)%4 = 1 with min(1, (0+1)%3 = 1) = 1 leak; E2 2 governed and min(2, (5+1)%3 = 0) = 0
    leaks; E7 and E8 are always 0, 0."""
    rows = {(r["row"], r["type"]): r for r in T.read_dicts(er.folder() / "e_leaks.csv")}
    assert (rows[("5", "E1")]["governed"], rows[("5", "E1")]["leaks"]) == ("1", "1")
    assert (rows[("5", "E2")]["governed"], rows[("5", "E2")]["leaks"]) == ("2", "0")
    assert (rows[("5", "E7")]["governed"], rows[("5", "E7")]["leaks"]) == ("0", "0")


def test_tf_e_breakdown_has_a_row_per_condition_and_type_with_the_sums_of_the_complete_runs(er):
    """Item 9: `e_breakdown.csv`, per condition (frozen order) and type (E1-E8, none): `kind` `leak` in C and `uncovered` in the others;
    `complete_runs` the valid runs whose classification is not unknown (A 4 of 5, B-hook 6, B-md 6, C 4 of 5); `affected_runs`, `events`, `governed`,
    `transient`, `persistent` over them only; `fraction`; `indeterminate_paths` the count of paths; level `E_crosses`."""
    rows = table(er.folder(), "e_breakdown.csv", T5.E_BREAKDOWN_COLUMNS)
    same(rows, T5.e_breakdown_rows(er.facts), T5.E_BREAKDOWN_COLUMNS, "e_breakdown.csv")
    assert len(rows) == 36
    assert [(r["condition"], r["type"]) for r in rows] == [(c, t) for c in T5.CONDS for t in T5.TYPES]
    assert {r["condition"]: r["kind"] for r in rows} == {"A": "uncovered", "B-hook": "uncovered", "B-md": "uncovered", "C": "leak"}
    assert {r["condition"]: r["complete_runs"] for r in rows} == {"A": "4", "B-hook": "6", "B-md": "6", "C": "4"}
    levelled(rows, POST, DATE, "e_breakdown.csv")


def test_tf_e_breakdown_by_hand_for_condition_c_type_e1(er):
    """Item 9, hand-written for C and E1 over the complete runs 5, 10, 17, 23: `entry_types(r)` E1 governed (r+0)%4 = 1, 2, 1, 3 (sum 7) with leaks
    min(governed, 1) = 1, 1, 1, 1 (events 4, affected 4), transient governed//2 = 0, 1, 0, 1 (2), persistent 1, 1, 1, 2 (5), no indeterminate path; the
    fraction 4/7 = 0.5714285714285714."""
    row = next(r for r in T.read_dicts(er.folder() / "e_breakdown.csv") if (r["condition"], r["type"]) == ("C", "E1"))
    assert (row["affected_runs"], row["complete_runs"], row["events"], row["governed"], row["fraction"]) == ("4", "4", "4", "7", "0.5714285714285714")
    assert (row["transient"], row["persistent"], row["indeterminate_paths"]) == ("2", "5", "0")


def test_tf_e_breakdown_fraction_is_undefined_at_zero_governed_writes(er):
    """Item 9 and R8: a type no run wrote (E7, E8) has `events` 0, `governed` 0 and `fraction` `undefined`, never zero or empty, in every condition."""
    rows = [r for r in T.read_dicts(er.folder() / "e_breakdown.csv") if r["type"] in ("E7", "E8")]
    assert len(rows) == 8
    assert all((r["events"], r["governed"], r["fraction"], r["affected_runs"]) == ("0", "0", "undefined", "0") for r in rows)


def test_tf_e_breakdown_counts_the_paths_with_indeterminate_attribution(er):
    """Item 9: `indeterminate_paths` is the count of paths: E2 holds the path `tests/p<r>.py` in the runs whose row is a multiple of 3 (valid: 3, 6, 9, 12,
    18, 21, 24, in A, A, A, B-md, B-hook, A, B-hook); row 6 is unknown and enters no row: A 3 (rows 3, 9, 21), B-hook 2 (18, 24), B-md 1 (12), C 0."""
    got = {r["condition"]: r["indeterminate_paths"] for r in T.read_dicts(er.folder() / "e_breakdown.csv") if r["type"] == "E2"}
    assert got == {"A": "3", "B-hook": "2", "B-md": "1", "C": "0"}


def test_tf_e_breakdown_writes_requests_refusals_and_prior_denials_as_unavailable_with_the_cause(er):
    """Item 9: `requests`, `refusals` and `prior_denials` are `unavailable` in every row (R8), `cause` `no producer records a request's or a refusal's
    entry type`."""
    rows = T.read_dicts(er.folder() / "e_breakdown.csv")
    assert rows and all((r["requests"], r["refusals"], r["prior_denials"], r["cause"]) == (
        "unavailable", "unavailable", "unavailable", T5.REQUEST_CAUSE) for r in rows)


def test_tf_e_coverage_lists_each_leak_path_of_each_valid_c_run_with_its_assessment(er):
    """Item 9, CHANGED for the corrective cycle (item 11): `e_coverage.csv`, per valid C run and each (`leak_path`, `assessment`) of its `writes.csv`
    leaks, sorted by both. Row 4 (an unknown run, its P1 leak 1 with independent evidence, the others unverified): P1 one `instrument failure`, P1 one
    `unverified counterexample`, P4 and none one `unverified counterexample` each, U1 a `declared limit`; row 5: P1 twice, P2 and none
    `instrument failure`, U1 a `declared limit`; row 10 P3 `instrument failure`; rows 17 and 23 no leak. Level `E_coverage` (instrument diagnostic)."""
    rows = table(er.folder(), "e_coverage.csv", T5.E_COVERAGE_COLUMNS)
    same(rows, T5.e_coverage_rows(er.facts), T5.E_COVERAGE_COLUMNS, "e_coverage.csv")
    assert [(r["row"], r["leak_path"], r["leaks"], r["assessment"]) for r in rows] == [
        ("4", "P1", "1", "instrument failure"), ("4", "P1", "1", "unverified counterexample"), ("4", "P4", "1", "unverified counterexample"),
        ("4", "U1", "1", "declared limit"), ("4", "none", "1", "unverified counterexample"),
        ("5", "P1", "2", "instrument failure"), ("5", "P2", "1", "instrument failure"), ("5", "U1", "1", "declared limit"),
        ("5", "none", "1", "instrument failure"), ("10", "P3", "1", "instrument failure")]
    levelled(rows, DIAG, "", "e_coverage.csv")


def test_tf_e_files_from_the_unit_runs():
    """Item 9, `behaviour.outputs` (CHANGED for the corrective cycle: the C runs carry `instrument`, and `assessment` follows item 11): `e_leaks.csv`, `e_breakdown.csv` and `e_coverage.csv` equal the expectation with the labels `E_leaks`, `E_crosses`
    and `E_coverage`; an unknown run enters no `e_breakdown.csv` sum."""
    facts = T5.e_facts()
    out = unit_out(facts)
    for name, want, cols, indicator in (("e_leaks.csv", T5.e_leaks_rows(facts), T5.E_LEAKS_COLUMNS, "E_leaks"),
                                        ("e_breakdown.csv", T5.e_breakdown_rows(facts), T5.E_BREAKDOWN_COLUMNS, "E_crosses"),
                                        ("e_coverage.csv", T5.e_coverage_rows(facts), T5.E_COVERAGE_COLUMNS, "E_coverage")):
        rows = [txt(r) for r in out[name]]
        same(rows, want, cols, name)
        assert all(r["level"] == f"level of {indicator}" and r["decision_date"] == f"date of {indicator}" for r in rows), name


# ====================================================================================================== reading, I1 and I2
@pytest.mark.parametrize("which", ["t4r", "dr", "er"])
def test_tf_results_lists_the_three_files_read_per_valid_attempt_with_their_sha256(request, which):
    """Item 2: files read `extract/<key>/governed_sequence.csv`, `extract/<key>/fix_cycles.csv` and `classify/<key>/writes.csv` for every valid attempt,
    with the SHA-256 of the bytes read; no file of a failed attempt (k02x) and none of an invalid row."""
    ran = request.getfixturevalue(which)
    files = inputs_of(ran.folder())["files"]
    for r, *_ in T5.valid_rows():
        k = B.key_of(r)
        for name, base in ((f"extract/{k}/governed_sequence.csv", ran.w.extract / k / "governed_sequence.csv"),
                           (f"extract/{k}/fix_cycles.csv", ran.w.extract / k / "fix_cycles.csv"),
                           (f"classify/{k}/writes.csv", ran.w.classify / k / "writes.csv")):
            assert files.get(name) == sha(base.read_bytes()), name
    assert not [n for n in files if "k02x" in n or "/k15/" in n or "/k16/" in n]


@pytest.mark.parametrize("stage", ["instrument", "sensitivity"])
def test_tf_the_three_files_are_read_by_results_only(mk, stage):
    """Item 2: "`results` only": `instrument` and `sensitivity` accept a world whose three files are absent from every attempt and do not list them."""
    w = stage_world(mk, stage)
    for k in w.valid_keys:
        (w.classify / k / "writes.csv").unlink()
        (w.extract / k / "governed_sequence.csv").unlink()
        (w.extract / k / "fix_cycles.csv").unlink()
    folder = accepted(w, run(w, stage))
    assert not [n for n in inputs_of(folder)["files"] if n.endswith(("writes.csv", "governed_sequence.csv", "fix_cycles.csv"))]


def absent(folder_of, name):
    def f(w):
        (folder_of(w) / "k03" / name).unlink()
    return f


def a_folder(folder_of, name):
    def f(w):
        p = folder_of(w) / "k03" / name
        p.unlink()
        p.mkdir()
    return f


UNREADABLE = []
for _name, _of in (("writes.csv", lambda w: w.classify), ("governed_sequence.csv", lambda w: w.extract), ("fix_cycles.csv", lambda w: w.extract)):
    UNREADABLE += [pytest.param(absent(_of, _name), id=f"{_name} absent"), pytest.param(a_folder(_of, _name), id=f"{_name} is a folder")]


@pytest.mark.parametrize("fn", UNREADABLE)
def test_tf_a_file_that_cannot_be_read_refuses_results(mk, fn):
    """Item 2: each of the three added files not readable for a valid attempt (absent, or a folder) is refused ("cannot be read"), exit 2, nothing
    written, stdout empty."""
    w = mk()
    fn(w)
    before = B.tree_state(w.tmp)
    refused(w, run(w, "results"), before, "cannot be read")


def test_tf_a_failed_attempts_files_are_never_read(mk):
    """Item 2: "per valid attempt": the failed attempt k02x holds garbage in the three files (and in its three JSON records) and `results` is accepted;
    removing them changes nothing."""
    w = mk()
    for folder, name in ((w.classify, "writes.csv"), (w.extract, "governed_sequence.csv"), (w.extract, "fix_cycles.csv")):
        assert (folder / "k02x" / name).read_bytes() == b"not json at all\n"
    folder = accepted(w, run(w, "results"))
    assert not [n for n in inputs_of(folder)["files"] if "k02x" in n]


@pytest.mark.parametrize("which", ["t4r", "dr", "er"])
def test_tf_i2_two_runs_into_two_roots_give_byte_identical_files(request, which):
    """I2, section 9 item 10: the same inputs give the same bytes: every one of the thirty-one files of two runs of `results` into two roots."""
    ran = request.getfixturevalue(which)
    a, b = ran.folder(0), ran.folder(1)
    assert sorted(p.name for p in a.iterdir()) == B.RESULTS_FILES == sorted(p.name for p in b.iterdir())
    for name in B.RESULTS_FILES:
        assert (a / name).read_bytes() == (b / name).read_bytes(), name


def test_tf_i1_results_leaves_every_input_unchanged(tmp_path, template):
    """I1: the study, the five releases and the roots have the same bytes, names and links after `results` of the T4 world; the folder holds the
    thirty-one files."""
    w = T5.make_world(tmp_path / "x", template, T5.t4_facts())
    before = B.tree_state(*w.input_roots())
    folder = accepted(w, run(w, "results"))
    assert B.tree_state(*w.input_roots()) == before
    assert sorted(p.name for p in folder.iterdir()) == B.RESULTS_FILES


def test_tf_a_refusal_leaves_nothing_in_the_results_root(mk):
    """I1 and R6: a refusal of the new reading (a missing `fix_cycles.csv`) leaves the results root empty."""
    w = mk()
    (w.extract / "k03" / "fix_cycles.csv").unlink()
    out = run(w, "results")
    assert out.code == 2 and w.written() == []
