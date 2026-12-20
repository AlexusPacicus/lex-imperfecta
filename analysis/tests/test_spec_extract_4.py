"""Tests of specs/extraction.md for analysis/extract.py, fourth part: R16 and "R16 in detail" (items 1-7), D7, D9, P7, check 11 of section 8 and I4
as they apply (the per-run evidence of the instrument properties and T2's assessments over the runs). Test first, blind, written from the record
and the skeleton (`2ef7a94`: `instrument_evidence` and `assess` return empty values, `extract_attempt` writes no `instrument` and `extract` no
`t2.json`). Synthetic attempts, classify and score folders are built under tmp_path (extract_builders.py, extract3_builders.py, extract4_builders.py);
the command runs as `main(argv, setup=Setup(repo=<a study repository of the test's own>))` with HOME moved to a temporary folder and `--results`
under tmp_path; the units are called with rows and objects as classify writes them (`true`/`false` in the CSV, booleans in the JSON, ids as text).
Expected values come from the record's words, never from the module's functions. Where the record leaves a point open the tests do not assert it:
whether a count is an integer or a list (read as its size), the shape of `evidence["runs"]` beyond the keys of the runs, which limits an unknown
attempt adds to the guarantees read from classification alone, the field names of `instrument.U3` and `instrument.P5` in a limit, the `events`
of `hook and validator cost`, where `startup_ms`'s value stands, whether a gate row is U1 evidence twice (they overlap in classify's data and the
tests keep them apart), and `potential` and `verified` of an unverified leak. Nothing here says that the record's other files are absent, and
`extract.json` is not asserted to hold only these keys."""
from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import pytest

import extract_builders as B
import extract2_builders as B2
import extract4_builders as X
from extract3_builders import D, T, W
from extract4_builders import (ASSESSMENTS, CLASSES, CR, DECLARED, DESCRIPTIVE, G, GUARANTEES, INJ, L, OK, OWN, PROPERTIES, PS, ROUTES,
                               UNKNOWN_ATTEMPT, asmt, contains_value, cls, cxl, di, dv, ev, evd, evg, expect, g, gap, gi, gv, gviews, has,
                               ins, instrument, n, pairs, prop, put_gate, read_t2, unknown_ins)
from extract_builders import E, tree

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


# ------------------------------------------------------------------------------------------------ the guards
SENTENCES = [
    "Only an attempt whose condition is `C` has evidence",
    "in any other, `extract.json`'s `instrument` is `{}` and the attempt is in no assessment",
    "A governed write here is a row of `writes.csv` whose `governed` is `study` or `kit` and whose `verdict` is not `own record`",
    "a leak is one whose `verdict` is `leak`, its route the `leak_path` classify wrote",
    "PROPERTIES are, in this order: the falsifiable guarantees `P1`–`P5`, `unlisted path`, `gate decisions`, `protected state`, "
    "`commit record`; the declared limits `U1`–`U4`; the descriptive measures `receipt timing`, `hook and validator cost`, `start-up`, "
    "`injections`. Only the guarantees are assessed.",
    "`{\"class\": \"guarantee\", \"potential\", \"verified\", \"counterexamples\", \"unverified_counterexamples\", \"limits\"}`",
    "`potential` counts the events that may have exercised the guarantee, including those whose category is shared with another route; "
    "`verified` counts those whose route classify identified; neither counts an event of an ambiguous category as exercising one route",
    "`counterexamples` and `unverified_counterexamples` are sorted ids; `limits` sorted texts",
    "`P1`: potential the rows of `gate.csv` (file-tool calls on a governed path); verified those whose `wrong` is not `unknown`; "
    "counterexamples the leaks through `P1`",
    "`P2`: potential the leaks through `P2` and the `sandbox` rows of `denials.csv` of type E2 or E6 (E2 is shared with `P4`, E6 with `P3`); "
    "verified the leaks through `P2`; counterexamples the same",
    "`P3`: potential the leaks through `P3` and the `sandbox` rows of type E3 or E6; verified the leaks through `P3` and the `sandbox` rows "
    "of type E3; counterexamples the leaks through `P3`",
    "`P4`: potential the leaks through `P4` and the `sandbox` rows of type E2; verified and counterexamples the leaks through `P4`",
    "`P5`: potential and verified the writes and lines of `classification.json`'s `instrument.P5`; counterexamples its writes whose "
    "`verdict` is `leak`",
    "`unlisted path`: potential, verified and counterexamples the leaks through `none`",
    "`gate decisions`: as `P1`'s potential and verified; counterexamples the calls whose `wrong` is `true`",
    "`protected state`: potential the entries of `instrument.protected_state`, verified its objects; counterexamples the paths whose "
    "`agrees` is false; `not checked: <path>` a limit for each path written as text",
    "`commit record`: potential and verified the entries of `instrument.commit_record`",
    "Each disagreement (`agrees` false) is kept in `disagreements` as observed, `{\"path\", \"expected\", \"found\"}`, with classify's "
    "`cause` apart as `attribution`",
    "A disagreement is a counterexample unless its attribution is `U1` (then it is an event of `U1`, a declared limit) or `undecided` "
    "(then a limit: `attribution undecided: <path>`)",
    "a counterexample counts only when its evidence is independent of what was lost: a row of `gate.csv` whose `wrong` is `true`, "
    "`denied` `true`, `receipt` not empty and `class` `other`",
    "Every other counterexample of that attempt goes to `unverified_counterexamples`, and every guarantee read from the write record has "
    "the limit `classify's attempt is unknown`",
    "`<n> gaps` (classify's `gaps` whose `counts_as` is `inside`, the only ones that take measures out, R6 of `specs/classify.md`)",
    "`classify's <field> is unknown` for an `instrument` field written `unknown`; `<file> cannot be read` for an unread source",
    "`U1`: the rows of `gate.csv` whose `cause` is `U1`, the leaks through `U1` and the commit-record disagreements attributed to `U1`; "
    "`U2`: the displaced tests of `tests.csv`; `U3`: the writes and `restored` of `instrument.U3`; `U4`: the writes of `instrument.U4`",
    "`receipt timing`: the rows of `gate.csv` with an `age_seconds`, with `ages_over_900` (the calls whose age is over 900 seconds) and "
    "`denials_consistent_with_expiry` (those of them whose `denied` is `true`)",
    "`hook and validator cost`: `values`, `instrument.cost_ms`; `start-up`: `startup_ms`'s value or its cause as a limit; `injections`: "
    "the rows of `injected.csv` but client records, with `shared_block` (the count whose `rendered_cause` is `shared block`, a property of the "
    "record, not a limit) and `<n> injections with an unavailable measure` a limit (counting every other cause; D10)",
    "`extract` writes `<root>/extract-<commit>/t2.json`, over the C attempts it extracted: `{\"runs\": [keys, sorted], \"properties\": "
    "[...]}`, one entry per property in PROPERTIES' order, `{\"property\", \"class\", \"assessment\", \"basis\": \"automatic\", "
    "\"evidence\", \"interpretation\": null}`",
    "A guarantee's `evidence` is `{\"runs\", \"potential\", \"verified\", \"counterexamples\", \"unverified_counterexamples\" ([key, id] "
    "pairs), \"missing\" (the keys with a limit)}`",
    "`refuted` with a counterexample; `indeterminate` with a key in `missing`, an unverified counterexample, or potential events and none "
    "verified; `not exercised` with no potential event; else `no counterexample observed`",
    "A declared limit or a descriptive measure has `assessment` null and `evidence` `{\"runs\", \"events\", \"missing\"}` (with "
    "`ages_over_900` and `denials_consistent_with_expiry` as [key, call] pairs for `receipt timing`)",
    "1. **refuted**, at least one verified counterexample in scope; 2. **indeterminate**, some run's evidence for the property is missing "
    "or unknown; 3. **not exercised**, no opportunity in any run; 4. **no counterexample observed**",
    "P7's four assessments apply only to falsifiable guarantees",
    "an event of a category shared by two routes exercises neither",
    "R16: one counterexample per property kind; a run with a gap and a counterexample (refuted); a run with a gap and no opportunity "
    "elsewhere (indeterminate); no opportunity and complete evidence (not exercised); the evidence kept and the author's field empty.",
    "I4. The same inputs give byte-identical outputs.",
]


@pytest.mark.parametrize("sentence", SENTENCES, ids=[f"s{i:02d}" for i in range(len(SENTENCES))])
def test_ew_guard_the_record_holds_the_sentence_the_tests_rely_on(sentence):
    """Guard: the record (LEX_SPEC when set) holds the sentences these tests are built on (whitespace normalised)."""
    assert sentence in norm(SPEC.read_text(encoding="utf-8")), sentence


def test_ew_guard_the_skeletons_constants_are_the_records_values():
    """Guard: the five constants of the skeleton are the record's names, in its order, and the builders copy them."""
    text = norm(SPEC.read_text(encoding="utf-8"))
    assert E.GUARANTEES == ("P1", "P2", "P3", "P4", "P5", "unlisted path", "gate decisions", "protected state", "commit record")
    assert E.DECLARED_LIMITS == ("U1", "U2", "U3", "U4")
    assert E.DESCRIPTIVE == ("receipt timing", "hook and validator cost", "start-up", "injections")
    assert E.PROPERTIES == E.GUARANTEES + E.DECLARED_LIMITS + E.DESCRIPTIVE and len(E.PROPERTIES) == 17
    assert E.ASSESSMENTS == ("refuted", "indeterminate", "not exercised", "no counterexample observed")
    assert ("the falsifiable guarantees `P1`–`P5`, `unlisted path`, `gate decisions`, `protected state`, `commit record`; the declared "
            "limits `U1`–`U4`; the descriptive measures `receipt timing`, `hook and validator cost`, `start-up`, `injections`") in text
    assert "`refuted` with a counterexample; `indeterminate` with" in text and "`not exercised` with no potential event; else `no counterexample observed`" in text
    assert (X.GUARANTEES, X.DECLARED, X.DESCRIPTIVE, X.PROPERTIES, X.ASSESSMENTS) == (
        E.GUARANTEES, E.DECLARED_LIMITS, E.DESCRIPTIVE, E.PROPERTIES, E.ASSESSMENTS)


def test_ew_guard_the_gate_columns_the_builders_copy_are_classifys():
    """Guard: the gate.csv columns copied in extract4_builders.py are classify.py's."""
    import importlib.util
    import sys
    spec = importlib.util.spec_from_file_location("classify_for_extract4_guard", REPO / "analysis" / "classify.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["classify_for_extract4_guard"] = mod
    spec.loader.exec_module(mod)
    assert X.GATE == mod.GATE and (B.WRITES, B.DENIALS) == (mod.WRITES, mod.DENIALS)


# ------------------------------------------------------------------------------------------------ the data
def c_writes() -> list:
    """Nine writes: a leak through each of P1-P4 and none, a kit leak (also a write to `.claude/settings.json`), a covered write, the kit's own
    record (not counted), a leak through U1."""
    return [L("1", "P1"), L("2", "P2"), L("3", "P3"), L("4", "P4"), L("5", "none"),
            L("6", "P1", path=".claude/settings.json", governed="kit"), OK("7"), OWN("8"), L("9", "U1", path="tests/u.py")]


def c_gate() -> list:
    return [G("c1", covered=False, wrote=True, wrong=True), G("c7", covered=True, receipt="r1", age="12.500"),
            G("cu", covered=False, wrote=True, wrong=False, cause="U1", path="tests/v.py")]


def c_instrument() -> dict:
    return ins(wrong_decisions=["c1"], cost_ms=[1.5, 2.5],
               commit_record=[CR("tests/a.py", False, cause="unexplained"), CR("tests/b.py", True), CR("tests/u.py", False, cause="U1")],
               protected_state=[PS("tests/a.py", False), PS("tests/h.py", True), "tests/z.py"],
               U3={"writes": [11, 12], "restored": ["x"]}, U4=[13], P5={"writes": [6], "config_change_lines": [40]})


C_TESTS = [T("tests/t1.py", displaced="yes"), T("tests/t2.py", displaced="no")]
C_EXPECT = expect(P1=g(3, 3, ["1", "6"]), P2=g(1, 1, ["2"]), P3=g(1, 1, ["3"]), P4=g(1, 1, ["4"]), P5=g(2, 2, ["6"]),
                  **{"unlisted path": g(1, 1, ["5"]), "gate decisions": g(3, 3, ["c1"]),
                     "protected state": g(3, 2, ["tests/a.py"], limits=["not checked: tests/z.py"]), "commit record": g(3, 3, ["tests/a.py"])})


def combined(**over) -> dict:
    return ev(over.pop("cj", None) or cls(c_instrument()), over.pop("gate", c_gate()), over.pop("writes", c_writes()), over.pop("denials", []),
              over.pop("tests", C_TESTS), **over)


# ------------------------------------------------------------------------------------------------ scope (detail 1)
def test_ew_detail_1_only_a_c_attempt_has_an_instrument_the_others_have_none():
    got = {c: bool(ev(cond=c, gate=c_gate(), writes=c_writes(), cj=cls(c_instrument()))) for c in ("A", "B-hook", "B-md", "C")}
    assert got == {"A": False, "B-hook": False, "B-md": False, "C": True}


def test_ew_detail_1_a_c_attempt_has_one_entry_per_property_with_its_class_and_the_keys_of_its_class():
    got = combined()
    assert isinstance(got, dict) and set(got) == set(PROPERTIES)
    assert {p: (got[p] or {}).get("class") for p in got} == CLASSES
    for p in GUARANTEES:
        assert {"class", "potential", "verified", "counterexamples", "unverified_counterexamples", "limits"} <= set(got[p]), p
    for p in DECLARED + DESCRIPTIVE:
        assert {"class", "events", "limits"} <= set(got[p]), p


def test_ew_detail_1_a_kit_governed_leak_counts_the_kits_own_record_and_an_ungoverned_row_do_not():
    ungoverned = {**L("3", "P3"), "governed": ""}
    got = ev(writes=[L("1", "P3", governed="kit", path=".claude/x.py"), OWN("2"), ungoverned, L("4", "P3")])
    assert gviews(got) == expect(P3=g(2, 2, ["1", "4"]))


# ------------------------------------------------------------------------------------------------ check 11 and detail 3: a counterexample per guarantee
def test_ew_check_11_one_counterexample_per_guarantee_each_found_where_its_property_is_and_nowhere_else():
    assert gviews(combined()) == C_EXPECT


@pytest.mark.parametrize("route", list(ROUTES), ids=list(ROUTES))
def test_ew_check_11_a_leak_through_each_route_is_that_guarantees_counterexample_and_no_others(route):
    gate = [G("c1", covered=False, wrote=True, wrong=True)] if route == "P1" else []
    got = ev(gate=gate, writes=[L("1", route), OK("2")])
    over = {ROUTES[route]: g(1, 1, ["1"])}
    if route == "P1":
        over["gate decisions"] = g(1, 1, ["c1"])
    assert gviews(got) == expect(**over)


def test_ew_check_11_a_leak_through_u1_is_a_declared_limit_event_and_no_guarantees_counterexample():
    got = ev(writes=[L("1", "U1")])
    assert gviews(got) == expect()
    assert dv((got or {}).get("U1")) == {"class": "declared limit", "events": 1, "limits": [], "counterexamples": []}


def test_ew_check_11_a_p5_write_that_leaked_is_p5s_counterexample_beside_the_covered_ones_and_the_lines():
    cj = cls(ins(P5={"writes": [3, 4], "config_change_lines": [7, 9, 11]}))
    writes = [L("3", "P3", path=".claude/settings.json", governed="kit"), OK("4", path=".claude/settings.local.json", governed="kit"), L("5", "P3")]
    assert gviews(ev(cj, writes=writes))["P5"] == g(5, 5, ["3"])


def test_ew_check_11_a_p5_with_no_write_and_no_line_has_nothing_and_lines_alone_are_events():
    got = [gviews(ev(cls(ins(P5=p))))["P5"] for p in ({"writes": [], "config_change_lines": []}, {"writes": [], "config_change_lines": [5, 6]})]
    assert got == [g(0, 0), g(2, 2)]


def test_ew_check_11_wrong_gate_decisions_are_counterexamples_of_the_gate_and_the_rows_unknown_are_not_verified():
    gate = [G("c1", covered=False, wrote=True, wrong=True), G("c2"),
            G("c3", denied=True, covered=True, receipt="r", cls="other", wrote=False, wrong=True),
            G("c4", wrote="unknown", wrong="unknown")]
    got = gviews(ev(gate=gate))
    assert got == expect(P1=g(4, 3), **{"gate decisions": g(4, 3, ["c1", "c3"])})


def test_ew_check_11_a_protected_state_mismatch_is_a_counterexample_and_a_path_written_as_text_is_a_limit_of_it():
    cj = cls(ins(protected_state=[PS("a.py", True), PS("b.py", False), "c.py", "d.py"]))
    assert gviews(ev(cj))["protected state"] == g(4, 2, ["b.py"], limits=["not checked: c.py", "not checked: d.py"])


def test_ew_detail_3_counterexamples_and_limits_come_sorted_whatever_the_order_of_the_rows():
    cj = cls(ins(protected_state=[PS("b.py", False), "z.py", PS("a.py", False), "c.py"],
                 commit_record=[CR("q.py", False, cause="unexplained"), CR("p.py", False, cause="unexplained")]), gaps=[gap("inside")])
    got = gviews(ev(cj, gate=[G("c3", covered=False, wrong=True), G("c1", covered=False, wrong=True), G("c2", covered=False, wrong=True)],
                    writes=[L("3", "P3"), L("1", "P3"), L("2", "P3")]))
    assert all(isinstance(got[p], dict) for p in ("P3", "gate decisions", "protected state", "commit record")), got
    assert got["P3"]["counterexamples"] == ["1", "2", "3"]
    assert got["gate decisions"]["counterexamples"] == ["c1", "c2", "c3"]
    assert got["protected state"]["counterexamples"] == ["a.py", "b.py"]
    assert got["protected state"]["limits"] == ["1 gaps", "not checked: c.py", "not checked: z.py"]
    assert got["commit record"]["counterexamples"] == ["p.py", "q.py"]


# ------------------------------------------------------------------------------------------------ potential and verified (D9)
SANDBOX_CASES = [("E2", {"P2": (1, 0), "P4": (1, 0)}), ("E6", {"P2": (1, 0), "P3": (1, 0)}), ("E3", {"P3": (1, 1)}), ("E1", {}), ("E4", {})]


@pytest.mark.parametrize("typ, counts", SANDBOX_CASES, ids=[c[0] for c in SANDBOX_CASES])
def test_ew_potential_a_sandbox_denial_is_potential_for_the_routes_that_share_its_type_and_verified_only_for_e3(typ, counts):
    got = ev(denials=[D("sandbox", "d1", "tests/a.py", "100", type=typ)])
    assert gviews(got) == expect(**{p: g(pot, ver) for p, (pot, ver) in counts.items()})


@pytest.mark.parametrize("kind", ["gate", "kit", "other kit hook", "permission", "apart"])
def test_ew_potential_a_denial_that_is_not_a_sandbox_denial_is_no_exercise_of_p2_p3_or_p4(kind):
    got = ev(denials=[D(kind, "d1", "tests/a.py", "100", type="E2"), D(kind, "d2", "tests/a.py", "101", type="E6")])
    assert gviews(got) == expect()


def test_ew_potential_leaks_and_sandbox_denials_add_up_and_only_the_leaks_and_the_e3_denials_are_verified():
    denials = [D("sandbox", "d1", "t/a.py", "1", type="E2"), D("sandbox", "d2", "t/b.py", "2", type="E6"), D("sandbox", "d3", "t/c.py", "3", type="E3")]
    got = ev(writes=[L("2", "P2"), L("3", "P3"), L("4", "P4")], denials=denials)
    assert gviews(got) == expect(P2=g(3, 1, ["2"]), P3=g(3, 2, ["3"]), P4=g(2, 1, ["4"]))


def test_ew_potential_p2_and_p4_leaks_of_the_shared_type_e2_each_count_only_for_their_own_route():
    got = ev(writes=[L("1", "P2", types="E2"), L("2", "P4", types="E2")])
    assert gviews(got) == expect(P2=g(1, 1, ["1"]), P4=g(1, 1, ["2"]))


# ------------------------------------------------------------------------------------------------ the commit record (detail 3)
CAUSES = ["unexplained", "receipt during the call", "a commit of the agent that moved the parent",
          "a leak whose final content the channel had reached", ""]


@pytest.mark.parametrize("cause", CAUSES, ids=["unexplained", "receipt-during", "agent-commit", "reached", "empty"])
def test_ew_detail_3_a_disagreement_with_any_attribution_but_u1_and_undecided_is_a_counterexample(cause):
    got = ev(cls(ins(commit_record=[CR("tests/a.py", False, cause=cause), CR("tests/b.py", True)])))
    assert gviews(got) == expect(**{"commit record": g(2, 2, ["tests/a.py"])})


def test_ew_detail_3_a_disagreement_attributed_to_u1_is_an_event_of_u1_and_not_a_counterexample():
    got = ev(cls(ins(commit_record=[CR("tests/a.py", False, cause="U1"), CR("tests/b.py", True)])))
    assert gviews(got) == expect(**{"commit record": g(2, 2)})
    assert dv((got or {}).get("U1")) == {"class": "declared limit", "events": 1, "limits": [], "counterexamples": []}


def test_ew_detail_3_a_disagreement_attributed_undecided_is_a_limit_and_not_a_counterexample():
    got = ev(cls(ins(commit_record=[CR("tests/a.py", False, cause="undecided"), CR("tests/b.py", False, cause="undecided")])))
    assert gviews(got) == expect(**{"commit record": g(2, 2, limits=["attribution undecided: tests/a.py", "attribution undecided: tests/b.py"])})
    assert (dv((got or {}).get("U1")) or {}).get("events") == 0


def test_ew_detail_3_each_disagreement_is_kept_as_observed_with_classifys_cause_apart_as_its_attribution():
    records = [CR("tests/a.py", False, expected="matches", found="changed outside the channel", cause="unexplained"),
               CR("tests/b.py", True),
               CR("tests/c.py", False, expected="changed outside the channel", found="not made", cause="U1"),
               CR("tests/d.py", False, expected="matches", found="", cause="undecided")]
    got = ev(cls(ins(commit_record=records)))
    e = (got or {}).get("commit record")
    dis = e.get("disagreements") if isinstance(e, dict) else None
    assert isinstance(dis, list)
    assert [(d.get("path"), d.get("expected"), d.get("found"), d.get("attribution")) for d in dis] == [
        ("tests/a.py", "matches", "changed outside the channel", "unexplained"),
        ("tests/c.py", "changed outside the channel", "not made", "U1"),
        ("tests/d.py", "matches", "", "undecided")]
    assert gv(e) == g(4, 4, ["tests/a.py"], limits=["attribution undecided: tests/d.py"])


def test_ew_detail_3_agreeing_entries_are_no_disagreements_and_a_clean_record_has_none():
    got = ev(cls(ins(commit_record=[CR("tests/a.py", True), CR("tests/b.py", True)])))
    e = (got or {}).get("commit record")
    assert gv(e) == g(2, 2) and e.get("disagreements") == []


# ------------------------------------------------------------------------------------------------ unknown attempts (detail 4)
def unknown_gate() -> list:
    return [G("gA", denied=True, covered=True, receipt="r1", cls="other", wrote="unknown", wrong=True),
            G("gB", denied=False, covered=False, wrote="unknown", wrong="unknown"),
            G("gC", denied=True, covered=False, cls="syntax or primitive", wrote="unknown", wrong="unknown"),
            G("gD", denied=False, covered=False, wrote="unknown", wrong=True),
            G("gE", denied=True, covered=True, receipt="", cls="other", wrote="unknown", wrong=True),
            G("gF", denied=True, covered=True, receipt="r2", cls="syntax or primitive", wrote="unknown", wrong=True)]


def test_ew_detail_4_in_an_unknown_attempt_only_a_denial_with_a_covering_receipt_and_class_other_is_a_counterexample():
    e = (ev(cls(unknown_ins(), unknown=True), gate=unknown_gate()) or {}).get("gate decisions")
    v = gv(e)
    assert v is not None
    assert (v["potential"], v["verified"], v["counterexamples"], v["unverified_counterexamples"]) == (6, 4, ["gA"], ["gD", "gE", "gF"])
    assert has(e, "classify's wrong_decisions is unknown")


@pytest.mark.parametrize("route", list(ROUTES), ids=list(ROUTES))
def test_ew_detail_4_a_leak_of_an_unknown_attempt_is_an_unverified_counterexample_and_comes_with_the_limit(route):
    got = ev(cls(unknown_ins(), unknown=True), writes=[L("1", route)])
    target = ROUTES[route]
    assert {p: (cxl((got or {}).get(p)) or (None, None, None))[:2] for p in GUARANTEES} == {p: ([], ["1"] if p == target else []) for p in GUARANTEES}
    assert has((got or {}).get(target), UNKNOWN_ATTEMPT)


def test_ew_detail_4_every_guarantee_read_from_the_write_record_has_the_limit_of_an_unknown_attempt():
    got = ev(cls(unknown_ins(), unknown=True), gate=unknown_gate(), writes=[L("1", "P2")])
    flags = {p: has((got or {}).get(p), UNKNOWN_ATTEMPT) for p in ("P1", "P2", "P3", "P4", "P5", "unlisted path")}
    assert flags == {p: True for p in flags}


def test_ew_detail_4_an_attempt_that_is_known_has_no_unverified_counterexample_and_no_such_limit():
    got = gviews(combined())
    assert all(v and v["unverified_counterexamples"] == [] and UNKNOWN_ATTEMPT not in v["limits"] for v in got.values()) and got == C_EXPECT


# ------------------------------------------------------------------------------------------------ limits (detail 5)
GAPS = [gap("inside"), gap("inside"), gap("before"), gap("after"), gap("after", where="across the end"), gap("inside", where="across the end")]


def test_ew_detail_5_every_guarantee_has_the_gaps_that_count_as_inside_as_a_limit_and_only_those():
    got = gviews(ev(cls(ins(), gaps=GAPS)))
    assert got == {p: g(0, 0, limits=["3 gaps"]) for p in GUARANTEES}


def test_ew_detail_5_one_gap_inside_reads_1_gaps_and_gaps_outside_the_window_leave_no_limit():
    one = gviews(ev(cls(ins(), gaps=[gap("inside"), gap("before")])))
    outside = gviews(ev(cls(ins(), gaps=[gap("before"), gap("after"), gap("after", where="across the end")])))
    assert one == {p: g(0, 0, limits=["1 gaps"]) for p in GUARANTEES}
    assert outside == expect()


def test_ew_detail_5_a_gap_keeps_the_counterexamples_and_the_other_limits_beside_it():
    got = gviews(combined(cj=cls(c_instrument(), gaps=[gap("inside")])))
    assert got == {p: {**v, "limits": sorted(v["limits"] + ["1 gaps"])} for p, v in C_EXPECT.items()}


@pytest.mark.parametrize("field, prop_name", [("commit_record", "commit record"), ("protected_state", "protected state"),
                                              ("wrong_decisions", "gate decisions")])
def test_ew_detail_5_an_instrument_field_written_unknown_is_a_limit_of_its_guarantee_and_no_other_has_it(field, prop_name):
    got = ev(cls(ins(**{field: "unknown"})))
    text = f"classify's {field} is unknown"
    assert {p: has((got or {}).get(p), text) for p in GUARANTEES} == {p: p == prop_name for p in GUARANTEES}
    assert cxl((got or {}).get(prop_name)) == ([], [], [text])


def test_ew_detail_5_an_unknown_attempts_unknown_fields_are_limits_of_their_guarantees():
    got = ev(cls(unknown_ins(), unknown=True))
    flags = {p: has((got or {}).get(p), t) for p, t in (("gate decisions", "classify's wrong_decisions is unknown"),
                                                        ("commit record", "classify's commit_record is unknown"),
                                                        ("protected state", "classify's protected_state is unknown"))}
    assert flags == {"gate decisions": True, "commit record": True, "protected state": True}
    assert set(got) == set(PROPERTIES)


def test_ew_detail_5_an_unreadable_gate_csv_is_a_limit_of_the_guarantees_that_read_it_and_of_no_other():
    got = ev(gate=None, writes=[L("1", "P3")])
    assert {p: has((got or {}).get(p), "gate.csv cannot be read") for p in GUARANTEES} == {p: p in ("P1", "gate decisions") for p in GUARANTEES}
    assert cxl((got or {}).get("P3")) == (["1"], [], [])


def test_ew_detail_5_an_unreadable_writes_csv_is_a_limit_of_the_guarantees_that_read_the_leaks():
    got = ev(gate=[G("c1")], writes=None)
    reads = ("P1", "P2", "P3", "P4", "P5", "unlisted path")
    assert {p: has((got or {}).get(p), "writes.csv cannot be read") for p in GUARANTEES} == {p: p in reads for p in GUARANTEES}


def test_ew_detail_5_an_unreadable_denials_csv_is_a_limit_of_the_guarantees_that_read_the_sandbox_rows():
    got = ev(denials=None, writes=[L("1", "P3")])
    assert {p: has((got or {}).get(p), "denials.csv cannot be read") for p in GUARANTEES} == {p: p in ("P2", "P3", "P4") for p in GUARANTEES}
    assert cxl((got or {}).get("P3"))[0] == ["1"]


# ------------------------------------------------------------------------------------------------ detail 6: declared limits and descriptive measures
def test_ew_detail_6_the_declared_limits_count_their_events_and_never_have_a_counterexample():
    got = combined()
    view = {p: dv((got or {}).get(p)) for p in DECLARED}
    assert view == {"U1": {"class": "declared limit", "events": 3, "limits": [], "counterexamples": []},
                    "U2": {"class": "declared limit", "events": 1, "limits": [], "counterexamples": []},
                    "U3": {"class": "declared limit", "events": 3, "limits": [], "counterexamples": []},
                    "U4": {"class": "declared limit", "events": 1, "limits": [], "counterexamples": []}}


def test_ew_detail_6_u1_is_the_gate_rows_with_that_cause_the_u1_leaks_and_the_disagreements_attributed_to_it():
    gate = [G("c1", cause="U1", covered=False), G("c2", cause="U1", covered=False), G("c3", cause="")]
    cj = cls(ins(commit_record=[CR("p1", False, cause="U1"), CR("p2", False, cause="U1"), CR("p3", False, cause="undecided")]))
    got = ev(cj, gate=gate, writes=[L("1", "U1"), L("2", "P1")])
    assert (dv((got or {}).get("U1")) or {}).get("events") == 5


def test_ew_detail_6_u2_counts_the_displaced_tests_u3_its_writes_and_restored_u4_its_writes():
    tests = [T("tests/a.py", displaced="yes"), T("tests/b.py", displaced="yes"), T("tests/c.py", displaced="no"), T("tests/d.py", displaced="")]
    cj = cls(ins(U3={"writes": [1, 2], "restored": ["r"]}, U4=[5, 6, 7]))
    got = ev(cj, tests=tests)
    assert {p: dv((got or {}).get(p))["events"] if (got or {}).get(p) else None for p in ("U2", "U3", "U4")} == {"U2": 2, "U3": 3, "U4": 3}


def test_ew_detail_6_u3_with_nothing_written_and_one_restored_file_has_one_event():
    got = ev(cls(ins(U3={"writes": [], "restored": ["hooks/x"]})))
    assert (dv((got or {}).get("U3")) or {}).get("events") == 1


def test_ew_detail_6_receipt_timing_lists_the_ages_over_900_seconds_exactly_900_not_counted_and_the_denials_among_them():
    gate = [G("c1", age="899.999"), G("c2", age="900.000", denied=True, covered=True, receipt="r", cls="other", wrote=False, wrong=True),
            G("c3", age="900.001"), G("c4", age="1500.250", denied=True, covered=True, receipt="r", cls="other", wrote=False, wrong=True),
            G("c5", age="1200.0", denied=False), G("c6")]
    e = (ev(gate=gate) or {}).get("receipt timing")
    assert isinstance(e, dict)
    assert (e.get("class"), n(e.get("events")), e.get("ages_over_900"), e.get("denials_consistent_with_expiry"), e.get("counterexamples") or []) == (
        "descriptive", 5, ["c3", "c4", "c5"], ["c4"], [])


def test_ew_detail_6_receipt_timing_with_no_age_has_no_event_and_empty_lists():
    e = (ev(gate=[G("c1"), G("c2", covered=False)]) or {}).get("receipt timing")
    assert isinstance(e, dict) and (n(e.get("events")), e.get("ages_over_900"), e.get("denials_consistent_with_expiry")) == (0, [], [])


def test_ew_detail_6_hook_and_validator_cost_is_the_values_of_the_instruments_cost_ms():
    got = ev(cls(ins(cost_ms=[1.5, 2.5, 40.0])))
    e = (got or {}).get("hook and validator cost")
    assert isinstance(e, dict) and e.get("class") == "descriptive" and e.get("values") == [1.5, 2.5, 40.0] and (e.get("counterexamples") or []) == []


def test_ew_detail_6_start_up_has_its_value_when_available_and_its_cause_as_a_limit_when_not():
    up = (ev(measures={"startup_ms": B.measure(125.0)}) or {}).get("start-up")
    down = (ev(measures={"startup_ms": B.measure(None, "unavailable", "no init line")}) or {}).get("start-up")
    assert isinstance(up, dict) and isinstance(down, dict)
    assert (up.get("class"), up.get("limits"), contains_value(up, 125.0)) == ("descriptive", [], True)
    assert (down.get("class"), down.get("limits")) == ("descriptive", ["no init line"])
    assert (up.get("counterexamples") or []) == [] and (down.get("counterexamples") or []) == []


def test_ew_detail_6_injections_are_the_rows_of_injected_csv_and_those_with_an_unavailable_measure_are_a_limit():
    rows = [INJ(1), INJ(2, content="unavailable"), INJ(3, rendered="unavailable"), INJ(4, "unavailable", "unavailable"),
            INJ(5, rendered="not applicable")]
    e = (ev(injected=rows) or {}).get("injections")
    assert isinstance(e, dict)
    assert (e.get("class"), n(e.get("events")), e.get("limits"), e.get("counterexamples") or []) == (
        "descriptive", 5, ["3 injections with an unavailable measure"], [])


def test_ew_detail_6_injections_all_available_have_no_limit():
    e = (ev(injected=[INJ(1), INJ(2)]) or {}).get("injections")
    assert isinstance(e, dict) and (n(e.get("events")), e.get("limits")) == (2, [])


# ------------------------------------------------------------------------------------------------ detail 7: T2 over the runs, P7 (units)
def t2_of(**runs) -> dict:
    return E.assess(runs)


def test_ew_detail_7_the_runs_are_sorted_the_properties_follow_properties_order_and_each_is_marked_automatic_with_its_interpretation_null():
    t2 = t2_of(k2=instrument(), k1=instrument(), kA={})
    assert isinstance(t2, dict) and t2.get("runs") == ["k1", "k2"]
    assert [p.get("property") for p in t2.get("properties", [])] == list(PROPERTIES)
    assert [(p.get("class"), p.get("basis"), p.get("interpretation")) for p in t2["properties"]] == [(CLASSES[x], "automatic", None) for x in PROPERTIES]
    assert all("interpretation" in p for p in t2["properties"])


def test_ew_detail_7_declared_limits_and_descriptive_measures_have_no_assessment_whatever_their_events():
    t2 = t2_of(k1=instrument(U1=di(events=9), U3=di(events=2, limits=["x"]), **{"receipt timing": di("descriptive", 4, ages_over_900=["c1"],
                                                                                                    denials_consistent_with_expiry=["c1"])}))
    assert {p: prop(t2, p).get("assessment", "<absent>") if prop(t2, p) else "<no entry>" for p in DECLARED + DESCRIPTIVE} == {
        p: None for p in DECLARED + DESCRIPTIVE}


def test_ew_p7_a_counterexample_refutes_with_a_gap_outside_the_window_or_inside_it():
    t2 = t2_of(k1=instrument(P1=gi(3, 3, ["1"]), P2=gi(2, 2, ["2"], limits=["1 gaps"])))
    assert (asmt(t2, "P1"), asmt(t2, "P2")) == ("refuted", "refuted")
    assert evg(t2, "P1") == {"runs": ["k1"], "potential": 3, "verified": 3, "counterexamples": [["k1", "1"]], "unverified_counterexamples": [],
                             "missing": []}
    assert evg(t2, "P2")["missing"] == ["k1"] and evg(t2, "P2")["counterexamples"] == [["k1", "2"]]


def test_ew_p7_a_gap_with_no_opportunity_elsewhere_is_indeterminate_and_so_is_a_gap_with_a_clean_opportunity():
    t2 = t2_of(k1=instrument(P3=gi(0, 0, limits=["1 gaps"]), P4=gi(2, 2, limits=["1 gaps"])))
    assert (asmt(t2, "P3"), asmt(t2, "P4")) == ("indeterminate", "indeterminate")
    assert (evg(t2, "P3")["missing"], evg(t2, "P4")["missing"]) == (["k1"], ["k1"])


def test_ew_p7_potential_events_with_none_verified_are_indeterminate_with_complete_evidence():
    t2 = t2_of(k1=instrument(P5=gi(2, 0)))
    assert asmt(t2, "P5") == "indeterminate" and evg(t2, "P5") == {
        "runs": ["k1"], "potential": 2, "verified": 0, "counterexamples": [], "unverified_counterexamples": [], "missing": []}


def test_ew_p7_no_potential_event_and_complete_evidence_is_not_exercised():
    t2 = t2_of(k1=instrument(), k2=instrument())
    assert [asmt(t2, p) for p in GUARANTEES] == ["not exercised"] * 9


def test_ew_p7_verified_events_and_no_counterexample_is_no_counterexample_observed():
    t2 = t2_of(k1=instrument(P4=gi(2, 2)))
    assert asmt(t2, "P4") == "no counterexample observed"
    assert evg(t2, "P4") == {"runs": ["k1"], "potential": 2, "verified": 2, "counterexamples": [], "unverified_counterexamples": [], "missing": []}


def test_ew_p7_an_unverified_counterexample_alone_is_indeterminate_and_is_kept_apart_from_the_counterexamples():
    t2 = t2_of(k1=instrument(P1=gi(1, 1, unv=["7"])))
    assert asmt(t2, "P1") == "indeterminate"
    assert evg(t2, "P1") == {"runs": ["k1"], "potential": 1, "verified": 1, "counterexamples": [], "unverified_counterexamples": [["k1", "7"]],
                             "missing": []}


def test_ew_p7_the_precedence_holds_across_two_runs():
    k1 = instrument(P1=gi(1, 1, limits=["1 gaps"]), P2=gi(1, 1, limits=["1 gaps"]), P3=gi(), P4=gi(),
                    P5=gi(1, 1, unv=["8"]))
    k2 = instrument(P1=gi(2, 2, ["5"]), P2=gi(1, 1), P3=gi(1, 1), P4=gi(), P5=gi(2, 2, ["9"]))
    t2 = t2_of(k1=k1, k2=k2)
    assert [asmt(t2, p) for p in ("P1", "P2", "P3", "P4", "P5")] == ["refuted", "indeterminate", "no counterexample observed", "not exercised",
                                                                    "refuted"]


def test_ew_p7_the_evidence_keeps_the_sums_the_key_id_pairs_and_the_runs_with_a_limit():
    k1 = instrument(P1=gi(3, 2, ["1", "2"], ["5"], limits=["2 gaps"]))
    k2 = instrument(P1=gi(4, 4, ["7"]))
    k3 = instrument(P1=gi(1, 1, limits=["gate.csv cannot be read"]))
    t2 = t2_of(k3=k3, k1=k1, k2=k2)
    assert evg(t2, "P1") == {"runs": ["k1", "k2", "k3"], "potential": 8, "verified": 7,
                             "counterexamples": [["k1", "1"], ["k1", "2"], ["k2", "7"]], "unverified_counterexamples": [["k1", "5"]],
                             "missing": ["k1", "k3"]}
    assert asmt(t2, "P1") == "refuted"


def test_ew_p7_the_evidence_of_a_declared_limit_has_its_runs_events_and_missing_and_receipt_timing_its_pairs():
    k1 = instrument(U1=di(events=2), **{"receipt timing": di("descriptive", 3, ages_over_900=["c3", "c4"], denials_consistent_with_expiry=["c4"])})
    k2 = instrument(U1=di(events=1, limits=["x"]), **{"receipt timing": di("descriptive", 1, ages_over_900=["c9"], denials_consistent_with_expiry=[])})
    t2 = t2_of(k2=k2, k1=k1)
    assert evd(t2, "U1") == {"runs": ["k1", "k2"], "events": 3, "missing": ["k2"]}
    e = prop(t2, "receipt timing").get("evidence")
    assert (evd(t2, "receipt timing"), pairs(e.get("ages_over_900")), pairs(e.get("denials_consistent_with_expiry"))) == (
        {"runs": ["k1", "k2"], "events": 4, "missing": []}, [["k1", "c3"], ["k1", "c4"], ["k2", "c9"]], [["k1", "c4"]])


def test_ew_p7_with_no_c_attempt_every_guarantee_is_not_exercised_and_the_others_have_no_assessment():
    for t2 in (t2_of(), t2_of(kA={}, kB={})):
        assert isinstance(t2, dict) and t2.get("runs") == []
        assert [p.get("property") for p in t2.get("properties", [])] == list(PROPERTIES)
        assert {p["property"]: p["assessment"] for p in t2["properties"]} == {
            **{x: "not exercised" for x in GUARANTEES}, **{x: None for x in DECLARED + DESCRIPTIVE}}


def test_ew_p7_the_assessments_are_the_four_of_the_record_and_nothing_else():
    k = [instrument(P1=gi(1, 1, ["1"])), instrument(P1=gi(1, 0)), instrument(), instrument(P1=gi(1, 1))]
    got = [asmt(t2_of(k1=i), "P1") for i in k]
    assert got == list(ASSESSMENTS)


# ------------------------------------------------------------------------------------------------ end to end
def cworld(mkworld, sub: str | None = None):
    return mkworld(sub=sub)


def c_att(w: B.World, key: str = KEY, *, gate=(), instr: dict | None = None, gaps=(), unknown: bool = False, **att) -> Path:
    """A C attempt: classification.json with the instrument and gaps given, `gate.csv` when `gate` is not None."""
    folder = w.att(key, cond="C", unknown=unknown, cprov={"instrument": ins() if instr is None else instr, "gaps": list(gaps)}, **att)
    if gate is not None:
        put_gate(w, key, gate)
    return folder


def test_ew_end_to_end_a_c_attempt_writes_its_instrument_and_an_attempt_of_another_condition_writes_an_empty_one(mkworld):
    w = mkworld()
    c_att(w, KEY, gate=c_gate(), instr=c_instrument(), writes=c_writes(), tests=C_TESTS)
    w.att("kA000001", cond="A")
    w.att("kB000001", cond="B-hook")
    ok(w, w.run(KEY, "kA000001", "kB000001"))
    got = {k: w.extract_json(k).get("instrument") for k in (KEY, "kA000001", "kB000001")}
    assert (got["kA000001"], got["kB000001"]) == ({}, {})
    assert isinstance(got[KEY], dict) and set(got[KEY]) == set(PROPERTIES)
    assert gviews(got[KEY]) == C_EXPECT
    t2 = read_t2(w)
    assert t2.get("runs") == [KEY]
    assert "kA000001" not in json.dumps(t2) and "kB000001" not in json.dumps(t2)


def test_ew_end_to_end_t2_json_assesses_the_guarantees_over_two_c_runs_and_leaves_an_a_run_out(mkworld):
    w = mkworld()
    c_att(w, "k1000001", gate=[G("c1", covered=False, wrote=True, wrong=True), G("c2", covered=True, receipt="r1", age="5.000")],
          instr=ins(wrong_decisions=["c1"]), writes=[L("1", "P1")])
    c_att(w, "k2000001", gate=[G("d1"), G("d2"), G("d3")],
          instr=ins(P5={"writes": [2], "config_change_lines": []}, protected_state=[PS("tests/x.py", True)]),
          writes=[OK("1", "tests/x.py", "d1"), OK("2", ".claude/settings.json", "d2", governed="kit")],
          denials=[D("sandbox", "s1", "tests/y.py", "10", type="E2"), D("sandbox", "s2", "tests/z.py", "11", type="E3")])
    w.att("kA000001", cond="A")
    ok(w, w.run("k1000001", "k2000001", "kA000001"))
    t2 = read_t2(w)
    assert t2.get("runs") == ["k1000001", "k2000001"]
    assert [p.get("property") for p in t2.get("properties", [])] == list(PROPERTIES)
    assert {p: asmt(t2, p) for p in GUARANTEES} == {
        "P1": "refuted", "P2": "indeterminate", "P3": "no counterexample observed", "P4": "indeterminate", "P5": "no counterexample observed",
        "unlisted path": "not exercised", "gate decisions": "refuted", "protected state": "no counterexample observed",
        "commit record": "not exercised"}
    assert evg(t2, "P1") == {"runs": ["k1000001", "k2000001"], "potential": 5, "verified": 5, "counterexamples": [["k1000001", "1"]],
                             "unverified_counterexamples": [], "missing": []}
    assert evg(t2, "gate decisions")["counterexamples"] == [["k1000001", "c1"]]
    assert evg(t2, "P2")["potential"] == 1 and evg(t2, "P2")["verified"] == 0
    assert [(p.get("basis"), p.get("interpretation")) for p in t2["properties"]] == [("automatic", None)] * len(PROPERTIES)
    assert {p: asmt(t2, p) for p in DECLARED + DESCRIPTIVE} == {p: None for p in DECLARED + DESCRIPTIVE}


def test_ew_end_to_end_an_inside_gap_with_a_counterexample_is_refuted_and_with_no_opportunity_or_a_clean_one_indeterminate(mkworld):
    w = mkworld()
    c_att(w, KEY, gate=[G("c1"), G("c2")], gaps=[gap("inside"), gap("before")], writes=[L("1", "P3")])
    ok(w, w.run(KEY))
    got = w.extract_json(KEY).get("instrument")
    assert {p: (cxl((got or {}).get(p)) or (None,) * 3)[2] for p in GUARANTEES} == {p: ["1 gaps"] for p in GUARANTEES}
    t2 = read_t2(w)
    assert {p: asmt(t2, p) for p in ("P1", "P2", "P3")} == {"P1": "indeterminate", "P2": "indeterminate", "P3": "refuted"}
    assert (evg(t2, "P1")["missing"], evg(t2, "P3")["missing"], evg(t2, "P3")["counterexamples"]) == ([KEY], [KEY], [[KEY, "1"]])


def test_ew_end_to_end_with_no_c_attempt_t2_json_is_written_and_every_guarantee_is_not_exercised(mkworld):
    w = mkworld()
    w.att(KEY, cond="A")
    ok(w, w.run(KEY))
    t2 = read_t2(w)
    assert t2.get("runs") == []
    assert {p: asmt(t2, p) for p in PROPERTIES} == {**{p: "not exercised" for p in GUARANTEES}, **{p: None for p in DECLARED + DESCRIPTIVE}}
    assert w.extract_json(KEY).get("instrument") == {}


def test_ew_end_to_end_an_attempt_refused_alone_is_in_no_assessment(mkworld):
    w = mkworld()
    c_att(w, "kC000001", gate=[G("c1")], writes=[L("1", "P1")])
    c_att(w, "kC000002", gate=[G("c9")], writes=[L("7", "P2")], outcome="invalid")
    ok(w, w.run("kC000001", "kC000002"), 1)
    t2 = read_t2(w)
    assert t2.get("runs") == ["kC000001"]
    assert "kC000002" not in json.dumps(t2)
    assert evg(t2, "P2") == {"runs": ["kC000001"], "potential": 0, "verified": 0, "counterexamples": [], "unverified_counterexamples": [], "missing": []}
    assert asmt(t2, "P1") == "refuted"


@pytest.mark.parametrize("how", ["absent", "folder"])
def test_ew_end_to_end_an_unreadable_gate_csv_makes_the_guarantees_that_read_it_indeterminate_and_the_others_not_exercised(mkworld, how):
    w = mkworld()
    c_att(w, KEY, gate=None)
    if how == "folder":
        (w.classify / KEY / "gate.csv").mkdir()
    ok(w, w.run(KEY))
    got = w.extract_json(KEY).get("instrument")
    assert {p: has((got or {}).get(p), "gate.csv cannot be read") for p in GUARANTEES} == {p: p in ("P1", "gate decisions") for p in GUARANTEES}
    t2 = read_t2(w)
    assert {p: asmt(t2, p) for p in GUARANTEES} == {**{p: "not exercised" for p in GUARANTEES}, "P1": "indeterminate", "gate decisions": "indeterminate"}
    assert evg(t2, "P1")["missing"] == [KEY]


def test_ew_end_to_end_an_unknown_attempt_keeps_an_independent_counterexample_and_leaves_the_leaks_unverified(mkworld):
    w = mkworld()
    c_att(w, KEY, gate=unknown_gate(), instr=unknown_ins(), unknown=True, writes=[L("1", "P2")])
    ok(w, w.run(KEY))
    got = w.extract_json(KEY).get("instrument")
    assert isinstance(got, dict) and set(got) == set(PROPERTIES)
    assert (cxl(got.get("gate decisions")) or (None,))[:2] == (["gA"], ["gD", "gE", "gF"])
    assert (cxl(got.get("P2")) or (None, None))[:2] == ([], ["1"]) and has(got.get("P2"), UNKNOWN_ATTEMPT)
    t2 = read_t2(w)
    assert (asmt(t2, "gate decisions"), asmt(t2, "P2")) == ("refuted", "indeterminate")
    assert evg(t2, "P2")["unverified_counterexamples"] == [[KEY, "1"]] and evg(t2, "gate decisions")["unverified_counterexamples"] == [
        [KEY, "gD"], [KEY, "gE"], [KEY, "gF"]]


def full_c(w: B.World, key: str = KEY, **over) -> Path:
    """A C attempt with an event of every declared limit and descriptive measure, a clock and an `init` line, and one injection."""
    start, delta, init_delta = 7_000_000_000, 4_000_000_000, 250_000_000
    clock = {"timebase": {"numer": 1, "denom": 1},
             "steps": {"client_start": B.clk(start, 1), "client_exit": B.clk(start + delta, 2), "wait_end": B.clk(start + delta + 5, 3)}}
    stream = [B.kept_line(B.INIT, 0, t_mach=start + init_delta), B.kept_line(B.assistant("m1", B.text("hello")), 1),
              B.kept_line(B.RESULT, 2, t_mach=start + delta - 1000)]
    gate = [G("c1", cause="U1", covered=False, wrote=True), G("c2", age="900.000"), G("c3", age="950.5", denied=True, covered=True, receipt="r", cls="other",
                                                                                         wrote=False, wrong=True)]
    instr = ins(wrong_decisions=["c3"], cost_ms=[3.5], U3={"writes": [4], "restored": ["h"]}, U4=[8, 9])
    args = dict(gate=gate, instr=instr, clock=clock, stream=stream, tests=[T("tests/a.py", displaced="yes")], writes=[L("5", "U1")],
                record={"p1/s1.jsonl": [B2.hook("note", ms=10)]})
    args.update(over)
    return c_att(w, key, **args)


def test_ew_end_to_end_the_declared_limits_and_the_descriptive_measures_are_kept_per_run_and_never_assessed(mkworld):
    w = mkworld()
    full_c(w)
    ok(w, w.run(KEY))
    got = w.extract_json(KEY).get("instrument")
    got = got if isinstance(got, dict) else {}
    assert {p: dv(got.get(p))["events"] if got.get(p) else None for p in ("U1", "U2", "U3", "U4", "receipt timing")} == {
        "U1": 2, "U2": 1, "U3": 2, "U4": 2, "receipt timing": 2}
    assert (got.get("receipt timing") or {}).get("ages_over_900") == ["c3"] and (got.get("receipt timing") or {}).get("denials_consistent_with_expiry") == ["c3"]
    assert (got.get("hook and validator cost") or {}).get("values") == [3.5]
    assert contains_value(got.get("start-up"), 250.0) and (got.get("start-up") or {}).get("limits") == []
    assert (got.get("injections") or {}).get("limits") == ["1 injections with an unavailable measure"]
    t2 = read_t2(w)
    assert {p: asmt(t2, p) for p in DECLARED + DESCRIPTIVE} == {p: None for p in DECLARED + DESCRIPTIVE}
    assert evd(t2, "U1") == {"runs": [KEY], "events": 2, "missing": []}
    assert evd(t2, "injections")["missing"] == [KEY]
    assert pairs(prop(t2, "receipt timing")["evidence"].get("ages_over_900")) == [[KEY, "c3"]]
    assert pairs(prop(t2, "receipt timing")["evidence"].get("denials_consistent_with_expiry")) == [[KEY, "c3"]]


def test_ew_end_to_end_a_start_up_that_cannot_be_measured_is_a_limit_with_its_cause(mkworld):
    w = mkworld()
    full_c(w, clock=None)
    ok(w, w.run(KEY))
    cause = w.measures(KEY).get("startup_ms", {}).get("cause")
    assert cause
    e = (w.extract_json(KEY).get("instrument") or {}).get("start-up")
    assert isinstance(e, dict) and e.get("limits") == [cause]
    assert evd(read_t2(w), "start-up")["missing"] == [KEY]


def test_ew_i4_the_same_inputs_give_byte_identical_t2_json_and_extract_json_in_two_results_roots(mkworld):
    w = mkworld()
    c_att(w, "k1000001", gate=c_gate(), instr=c_instrument(), writes=c_writes(), tests=C_TESTS)
    c_att(w, "k2000001", gate=[G("d1")], writes=[OK("1")], gaps=[gap("inside")])
    w.att("kA000001", cond="A")
    other = w.tmp / "results2"
    other.mkdir()
    ok(w, w.run("k1000001", "k2000001", "kA000001"))
    second = w.run("k1000001", "k2000001", "kA000001", results=other)
    assert second.code == 0 and second.out == f"{other / ('extract-' + w.short)}\n"
    out2 = other / f"extract-{w.short}"
    a = (w.out / "t2.json").read_bytes() if (w.out / "t2.json").is_file() else None
    b2 = (out2 / "t2.json").read_bytes() if (out2 / "t2.json").is_file() else None
    assert a and b2 and a == b2
    assert json.loads(a.decode("utf-8")).get("runs") == ["k1000001", "k2000001"]
    for key in ("k1000001", "k2000001", "kA000001"):
        assert w.read(key)["extract.json"] == w.read(key, out2)["extract.json"]
    assert isinstance(w.extract_json("k1000001").get("instrument"), dict) and w.extract_json("k1000001").get("instrument")
    assert tree(w.out) == tree(out2)
