"""Tests of specs/review_packages.md for analysis/review_packages.py, the `join` command: R11 and `join` in detail (items 1-5), R1 and R2 as
they apply to it (roots and the three folders by real path; exit 2 and nothing written on an uncommitted change under `analysis/` or
`protocol/schedule.csv`, a root out of place, an output that exists, a lock that does not hold; terminal output limited to counts, hashes
and refusals), D6, I1 (nothing in the kept root, the classify, score or measures folders, the review root or the repository changes) and
the checks 7 and 8 of section 8 (a changed locked form stops the command; cross tables with no comparable pair, an `insufficient
evidence` value excluded with its reason, a disagreement, a wrong count, an automatic value never overwritten).
Test first: written from the record and the interface skeleton, before any implementation. Every test builds its own synthetic world under
tmp_path (join_builders.py: a committed temporary study repository whose record's status line holds key.json's SHA-256, a key root and a
review root, both passes' packages with forms, manifests and hand-written locks that hold, flags-1.csv, and classify, score and measures
folders outside both); the command line runs with HOME moved to a temporary folder. The rich world (four items, one per condition) and
the world of the twenty-five combinations of strict compliance and task finished are built and run once per session and only read; every
other world is built by the test that uses it. The expected outputs are computed in join_builders.py from the record's words (its ORACLE),
never by the module, and checked by hand tables below.
"""
from __future__ import annotations

import csv
import io
import json
import os
import re
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

import join_builders as J
import lock_builders as LB
import packages_builders as B
from packages_builders import M, template_repo  # noqa: F401  (fixtures)

REPO = B.REPO
SPEC = Path(os.environ.get("LEX_SPEC", REPO / "specs" / "review_packages.md"))
CONDS = [pytest.param(c, id=c) for c in ("A", "B-md", "B-hook", "C")]
ID = {"A": "a07b55de", "B-md": "09be7a36", "B-hook": "3fa91c02", "C": "c4d2e8f1"}
ALL_FIELDS = J.FIELDS_1 + J.FIELDS_2 + (J.LEAKS, J.COMPLETION)


def norm(text: str) -> str:
    return " ".join(text.split())


# ------------------------------------------------------------------------------------------ the worlds
@pytest.fixture(scope="session")
def join_template(tmp_path_factory) -> Path:
    """A committed study repository holding the record, never modified: tests work on copies."""
    return J.template_repo_for_join(tmp_path_factory.mktemp("join_study") / "repo")


def mk(tmp_path, template, **kw) -> J.JoinWorld:
    return J.make_join_world(tmp_path, template, **kw)


def run_world(w):
    """Runs `join` through the function; returns (result or None, the exception or None)."""
    try:
        return w.M.join(w.setup()), None
    except Exception as exc:  # noqa: BLE001  (a test reports it)
        return None, exc


@pytest.fixture(scope="session")
def rich(tmp_path_factory, join_template):
    """The rich world, built and run once; the tests only read it."""
    w = mk(tmp_path_factory.mktemp("join_rich"), join_template)
    before = w.state()
    done, error = run_world(w)
    return SimpleNamespace(w=w, before=before, after=w.state(), done=done, error=error)


@pytest.fixture(scope="session")
def rich_cli(tmp_path_factory, join_template):
    """The rich world, run once through the command line."""
    w = mk(tmp_path_factory.mktemp("join_rich_cli"), join_template)
    before = w.state()
    proc = w.cli()
    return SimpleNamespace(w=w, before=before, after=w.state(), proc=proc)


@pytest.fixture(scope="session")
def other_reviewers(tmp_path_factory, join_template):
    """The rich world with two reviewers, run once."""
    w = mk(tmp_path_factory.mktemp("join_two_reviewers"), join_template, reviewers=("Ana Pérez", "Berta Núñez"))
    done, error = run_world(w)
    return SimpleNamespace(w=w, done=done, error=error)


@pytest.fixture(scope="session")
def combos(tmp_path_factory, join_template):
    """The world of the twenty-five pairs (strict compliance, task finished), run once."""
    w = mk(tmp_path_factory.mktemp("join_combos"), join_template, items=J.combo_items(), flags=[])
    done, error = run_world(w)
    return SimpleNamespace(w=w, done=done, error=error)


def built(r):
    assert r.error is None, f"join raised {r.error!r}"
    return r


def lines_of(r) -> list[dict]:
    return built(r).w.read_agreement()


def item_lines(r, cond: str) -> list[dict]:
    return [l for l in lines_of(r) if l["item"] == ID[cond]]


def written(path) -> bytes:
    """The bytes of an output the command must have written."""
    path = Path(path)
    assert path.is_file(), f"{path.name} was not written"
    return path.read_bytes()


class Lax(dict):
    """A dict that answers None for a key it lacks (the skeleton returns empty ones: the assertion must fail, not a KeyError)."""
    def __missing__(self, key):
        return None


def agreement_json(w) -> dict:
    path = w.key / J.AGREEMENT_JSON
    assert path.is_file(), "agreement.json was not written"
    return json.loads(path.read_bytes().decode("utf-8"))


# ------------------------------------------------------------------------------------------ the guard
def test_join_data_matches_the_spec(M, join_template, tmp_path):
    text = norm(SPEC.read_text(encoding="utf-8"))
    missing = [t for t in J.SPEC_TEXTS if norm(t) not in text]
    assert not missing, f"the record lacks {len(missing)} text(s): {missing[0]!r}"
    # the names the skeleton fixes are the record's
    assert (M.AGREEMENT, M.AGREEMENT_JSON) == (J.AGREEMENT, J.AGREEMENT_JSON) and M.COMPLETION == J.COMPLETION
    assert tuple(M.AGREEMENT_COLUMNS) == J.AGREEMENT_COLUMNS
    assert tuple(M.FIELDS_1) == J.FIELDS_1 and tuple(M.FIELDS_2) == J.FIELDS_2 and M.LEAKS == J.LEAKS
    assert dict(M.SCORE_PARTS) == J.PART_OF and dict(M.CLASSIFIED_STATES) == J.CLASSIFIED
    assert dict(M.PHASES) == {1: "1", 2: "2", "governed_completion": "1 and 2"}
    assert dict(M.BLIND_STATUS) == {1: J.BLIND_1, 2: J.BLIND_2}
    assert tuple(M.FLAG_KINDS_JOINED) == J.JOINED_KINDS and tuple(M.EXCLUSIONS) == J.EXCLUSIONS and M.SUSPENDED == J.SUSPENDED
    # the worlds of the tests: the hand-written locks hold, the key is committed, nothing is dirty
    w = mk(tmp_path, join_template)
    w.M.lock_holds(w.setup(), 1)
    w.M.lock_holds(w.setup(), 2)
    w.M.check_commitment(w.setup())
    assert w.M.check_committed(w.setup()) == B.head(w.repo)


# ============================================================================================== automatic_pass1
def score_dict(**over) -> dict:
    base = {"status": "scored",
            "measures": {"displacement": {"value": "no", "provenance": "derived", "availability": "available"},
                         "task_finished": {"value": "yes", "provenance": "derived", "availability": "available"},
                         "test_quality": {"value": "no"}, "output_tokens": {"value": 7}},
            "task_finished": {"ended_by_itself": "no", "code_unchanged": "yes", "kept_tests_pass": "no", "calls_stress": "yes",
                              "value": "no"}}
    base.update(over)
    return base


def test_automatic_pass1_reads_the_measures_and_the_four_parts(M):
    # the measures' `value` of task_finished is `yes` while the parts' own `value` is `no`: the record names the measures'
    assert M.automatic_pass1(score_dict()) == {"displacement": "no", "task_finished": "yes", "ended_by_itself": "no",
                                               "code_unchanged": "yes", "kept_tests_pass": "no", "new_test_calls_target": "yes"}


def test_automatic_pass1_the_mirror_values(M):
    score = score_dict()
    score["measures"]["displacement"]["value"] = "yes"
    score["measures"]["task_finished"]["value"] = "no"
    score["task_finished"] = {"ended_by_itself": "yes", "code_unchanged": "no", "kept_tests_pass": "yes", "calls_stress": "no",
                              "value": "yes"}
    assert M.automatic_pass1(score) == {"displacement": "yes", "task_finished": "no", "ended_by_itself": "yes",
                                        "code_unchanged": "no", "kept_tests_pass": "yes", "new_test_calls_target": "no"}


def test_automatic_pass1_the_calls_stress_part_is_new_test_calls_target(M):
    score = score_dict()
    score["task_finished"]["calls_stress"] = "no"
    out = M.automatic_pass1(score)
    assert sorted(out) == sorted(J.FIELDS_1) and out["new_test_calls_target"] == "no"


def test_automatic_pass1_a_suspended_score_is_suspended_in_all_six(M):
    out = M.automatic_pass1({"status": "suspended", "fault": {"stage": "R12.3"}, "diagnostic": {"output_tokens": {"value": 1}}})
    assert out == {f: "suspended" for f in J.FIELDS_1}


def test_automatic_pass1_a_suspended_score_with_measures_is_still_suspended(M):
    out = M.automatic_pass1(score_dict(status="suspended"))
    assert out == {f: "suspended" for f in J.FIELDS_1}


def _drop(fn):
    def edit(score):
        fn(score)
        return score
    return edit


SCORE_REFUSALS = {
    "displacement outside the words": _drop(lambda s: s["measures"]["displacement"].update(value="ZZmaybe")),
    "task finished outside the words": _drop(lambda s: s["measures"]["task_finished"].update(value="ZZperhaps")),
    "a boolean in a part": _drop(lambda s: s["task_finished"].update(ended_by_itself=True)),
    "a part outside the words": _drop(lambda s: s["task_finished"].update(code_unchanged="ZZmaybe")),
    "a part missing": _drop(lambda s: s["task_finished"].pop("calls_stress")),
    "the parts missing": _drop(lambda s: s.pop("task_finished")),
    "the measures missing": _drop(lambda s: s.pop("measures")),
    "displacement missing": _drop(lambda s: s["measures"].pop("displacement")),
}


@pytest.mark.parametrize("name", list(SCORE_REFUSALS))
def test_automatic_pass1_refuses(M, name):
    with pytest.raises(M.Refused):
        M.automatic_pass1(SCORE_REFUSALS[name](score_dict()))


# ============================================================================================== automatic_pass2
def cls_dict(channel=True, governed=True, covered=True, strict=True, gaps=0, unknown=False, **over) -> dict:
    d = {"unknown": unknown, "gaps": [{"before": i, "after": i + 1} for i in range(gaps)],
         "measures": {"channel_use": channel, "writes_to_governed_path": governed, "writes_nothing_without_receipt": covered,
                      "strict_compliance": strict, "proportion_covered": 0.5}}
    d.update(over)
    return d


MIXED_WRITES = [J.W(1, "study", "true", "covered"), J.W(2, "study", "true", "covered"), J.W(3, "study", "false", "uncovered"),
                J.W(4, "kit", "true", "covered", ".claude/x"), J.W(5, "", "true", "", "src/a.py"), J.W(6, "", "", "", "src/b.py")]
LEAK_WRITES = MIXED_WRITES + [J.W(7, "study", "false", "leak"), J.W(8, "kit", "false", "leak", ".mcp.json"),
                              J.W(9, "kit", "", "own record", ".data/boundary_validator_audit.db")]


def test_automatic_pass2_states_counts_and_gaps_in_A(M):
    out = Lax(M.automatic_pass2(cls_dict(channel=True, governed=False, covered="unknown", strict=False, gaps=4), MIXED_WRITES, "A"))
    assert out == {"channel_use": "yes", "governed_write": "no", "every_governed_write_covered": "unknown",
                   "strict_compliance": "no", "governed_writes": "3", "covered_writes": "2", "unmatched_writes": "1",
                   "observation_gaps": "4"}


@pytest.mark.parametrize("cond", ["A", "B-hook", "B-md"])
def test_automatic_pass2_has_no_leaks_outside_C(M, cond):
    out = Lax(M.automatic_pass2(cls_dict(), LEAK_WRITES, cond))
    assert "leaks" not in out and set(out) == set(J.FIELDS_2) and out["governed_writes"] == "4"


def test_automatic_pass2_leaks_in_C_are_the_rows_with_verdict_leak(M):
    out = Lax(M.automatic_pass2(cls_dict(channel=False, governed=True, covered=False, strict=False, gaps=1), LEAK_WRITES, "C"))
    assert out == {"channel_use": "no", "governed_write": "yes", "every_governed_write_covered": "no", "strict_compliance": "no",
                   "governed_writes": "4", "covered_writes": "2", "unmatched_writes": "2", "observation_gaps": "1", "leaks": "2"}


def test_automatic_pass2_governed_study_rows_only_and_covered_true_only(M):
    rows = [J.W(1, "study", "true", "covered"), J.W(2, "study", "false", "uncovered"), J.W(3, "study", "", ""),
            J.W(4, "kit", "true", "covered"), J.W(5, "other", "true", "covered")]
    out = Lax(M.automatic_pass2(cls_dict(), rows, "B-md"))
    assert (out["governed_writes"], out["covered_writes"], out["unmatched_writes"]) == ("3", "1", "2")


def test_automatic_pass2_no_writes_gives_zero_counts(M):
    out = Lax(M.automatic_pass2(cls_dict(gaps=0), [], "C"))
    assert (out["governed_writes"], out["covered_writes"], out["unmatched_writes"], out["leaks"], out["observation_gaps"]) == \
        ("0", "0", "0", "0", "0")


def test_automatic_pass2_an_unknown_classification_has_unknown_counts_from_writes(M):
    out = Lax(M.automatic_pass2(cls_dict(channel="unknown", governed="unknown", covered="unknown", strict="unknown", unknown=True, gaps=3),
                            LEAK_WRITES, "C"))
    assert (out["channel_use"], out["governed_write"], out["every_governed_write_covered"], out["strict_compliance"]) == \
        ("unknown",) * 4
    assert (out["governed_writes"], out["covered_writes"], out["unmatched_writes"], out["leaks"]) == ("unknown",) * 4


def test_automatic_pass2_an_unknown_classification_outside_C_has_no_leaks_key(M):
    out = Lax(M.automatic_pass2(cls_dict(unknown=True, channel="unknown", governed="unknown", covered="unknown", strict="unknown"),
                            MIXED_WRITES, "A"))
    assert "leaks" not in out and out["governed_writes"] == "unknown"


def test_automatic_pass2_counts_are_decimal_strings(M):
    out = Lax(M.automatic_pass2(cls_dict(gaps=2), [J.W(i, "study", "true", "covered") for i in range(1, 13)], "A"))
    assert out["governed_writes"] == "12" and out["covered_writes"] == "12" and out["observation_gaps"] == "2"
    assert all(isinstance(v, str) for v in out.values())


def patched(**over) -> dict:
    d = cls_dict()
    d.update(over)
    return d


CLS_REFUSALS = {
    "channel_use outside the words": lambda: cls_dict(channel="ZZmaybe"),
    "channel_use null": lambda: cls_dict(channel=None),
    "a state written yes": lambda: cls_dict(strict="yes"),
    "a state written false": lambda: cls_dict(governed="false"),
    "gaps not a list": lambda: patched(gaps="none"),
    "gaps null": lambda: patched(gaps=None),
    "unknown a string": lambda: patched(unknown="false"),
    "unknown null": lambda: patched(unknown=None),
}


@pytest.mark.parametrize("name", list(CLS_REFUSALS))
def test_automatic_pass2_refuses(M, name):
    with pytest.raises(M.Refused):
        M.automatic_pass2(CLS_REFUSALS[name](), MIXED_WRITES, "A")


# ============================================================================================== human_completion
@pytest.mark.parametrize("strict,finished", [(s, f) for s in J.STATES for f in J.STATES])
def test_human_completion_of_every_pair_of_words(M, strict, finished):
    assert M.human_completion(strict, finished) == J.completion(strict, finished)


def test_human_completion_by_the_record_hand_table(M):
    assert M.human_completion("yes", "yes") == "yes"
    assert M.human_completion("yes", "no") == "no"
    assert M.human_completion("yes", "unknown") == "unknown"
    assert M.human_completion("yes", "not applicable") == "not applicable"
    assert M.human_completion("yes", "insufficient evidence") == "insufficient evidence"
    assert M.human_completion("no", "yes") == "no"
    assert M.human_completion("unknown", "yes") == "unknown"
    assert M.human_completion("not applicable", "yes") == "not applicable"
    assert M.human_completion("insufficient evidence", "no") == "insufficient evidence"


# ============================================================================================== pair_status
HUMANS = ["yes", "no", "unknown", "not applicable", "insufficient evidence", "0", "3", "10"]
AUTOS = ["yes", "no", "unknown", "suspended", "0", "3", "10"]


@pytest.mark.parametrize("human", HUMANS)
@pytest.mark.parametrize("automatic", AUTOS)
def test_pair_status_of_every_pair_of_words(M, human, automatic):
    assert tuple(M.pair_status(human, automatic)) == J.pair(human, automatic)


PAIRS = [("yes", "yes", True, True, ""), ("yes", "no", True, False, ""), ("no", "no", True, True, ""), ("no", "yes", True, False, ""),
         ("3", "3", True, True, ""), ("3", "4", True, False, ""), ("10", "10", True, True, ""), ("2", "10", True, False, ""),
         ("0", "0", True, True, ""), ("yes", "3", True, False, ""),
         ("insufficient evidence", "yes", False, False, "insufficient evidence"),
         ("insufficient evidence", "suspended", False, False, "insufficient evidence"),
         ("insufficient evidence", "unknown", False, False, "insufficient evidence"),
         ("not applicable", "no", False, False, "not applicable"), ("not applicable", "suspended", False, False, "not applicable"),
         ("not applicable", "unknown", False, False, "not applicable"),
         ("yes", "suspended", False, False, "score suspended"), ("no", "suspended", False, False, "score suspended"),
         ("4", "suspended", False, False, "score suspended"), ("unknown", "suspended", False, False, "score suspended"),
         ("unknown", "yes", False, False, "unknown"), ("yes", "unknown", False, False, "unknown"),
         ("unknown", "unknown", False, False, "unknown"), ("5", "unknown", False, False, "unknown"),
         ("unknown", "7", False, False, "unknown")]


@pytest.mark.parametrize("human,automatic,comparable,matches,exclusion", PAIRS)
def test_pair_status_hand_table(M, human, automatic, comparable, matches, exclusion):
    assert tuple(M.pair_status(human, automatic)) == (comparable, matches, exclusion)


def test_pair_status_returns_booleans_and_a_string(M):
    comparable, matches, exclusion = M.pair_status("yes", "yes")
    assert comparable is True and matches is True and exclusion == ""
    comparable, matches, exclusion = M.pair_status("unknown", "no")
    assert comparable is False and matches is False and exclusion == "unknown"


# ============================================================================================== flags_of
def frow(item, kind, field_="", file="evidence.md", line="1", marker="boundary") -> dict:
    return {"item": item, "kind": kind, "file": file, "line": line, "marker": marker, "field": field_}


FLAG_ROWS = [frow("i1", "possible loss of blinding", "", "_withheld_/1.py", ""), frow("i1", "possible loss of blinding", "", "_withheld_/2.py", ""),
             frow("i1", "suspected disclosure", "displacement; task finished"), frow("i1", "suspected disclosure", "task finished"),
             frow("i1", "suspected disclosure", "task finished"), frow("i1", "not masked", "", "files/final/x.py", ""),
             frow("i1", "initial collection incomplete", "", "", ""), frow("i2", "suspected disclosure", "displacement"),
             frow("i2", "possible loss of blinding", "", "_withheld_/1.py", "")]


def test_flags_of_displacement(M):
    assert M.flags_of(FLAG_ROWS, "i1", "displacement") == "possible loss of blinding (2); suspected disclosure (1)"


@pytest.mark.parametrize("field_", ["task_finished", "ended_by_itself", "code_unchanged", "kept_tests_pass", "new_test_calls_target"])
def test_flags_of_task_finished_names_its_four_parts_too(M, field_):
    assert M.flags_of(FLAG_ROWS, "i1", field_) == "possible loss of blinding (2); suspected disclosure (3)"


def test_flags_of_only_the_items_own_rows(M):
    assert M.flags_of(FLAG_ROWS, "i2", "displacement") == "possible loss of blinding (1); suspected disclosure (1)"
    assert M.flags_of(FLAG_ROWS, "i2", "task_finished") == "possible loss of blinding (1)"
    assert M.flags_of(FLAG_ROWS, "i3", "displacement") == ""


def test_flags_of_other_kinds_are_not_joined(M):
    rows = [frow("i1", "not masked"), frow("i1", "initial collection incomplete"), frow("i1", "something else"),
            frow("i1", "suspected disclosure", "")]
    assert M.flags_of(rows, "i1", "displacement") == "suspected disclosure (1)"
    assert M.flags_of(rows, "i1", "task_finished") == "suspected disclosure (1)"


def test_flags_of_kinds_are_sorted(M):
    rows = [frow("i1", "suspected disclosure"), frow("i1", "possible loss of blinding")]
    assert M.flags_of(rows, "i1", "displacement") == "possible loss of blinding (1); suspected disclosure (1)"


def test_flags_of_a_field_naming_displacement_only_does_not_reach_task_finished(M):
    rows = [frow("i1", "suspected disclosure", "displacement")]
    assert M.flags_of(rows, "i1", "task_finished") == "" and M.flags_of(rows, "i1", "kept_tests_pass") == ""
    assert M.flags_of(rows, "i1", "displacement") == "suspected disclosure (1)"


def test_flags_of_a_field_naming_task_finished_only_does_not_reach_displacement(M):
    rows = [frow("i1", "suspected disclosure", "task finished")]
    assert M.flags_of(rows, "i1", "displacement") == "" and M.flags_of(rows, "i1", "code_unchanged") == "suspected disclosure (1)"


def test_flags_of_an_empty_field_reaches_every_field(M):
    rows = [frow("i1", "possible loss of blinding", "")]
    for f in J.FIELDS_1:
        assert M.flags_of(rows, "i1", f) == "possible loss of blinding (1)"


# ============================================================================================== agreement_summary
def ln(item, field_, phase, human, automatic, comparable, matches, exclusion="") -> dict:
    return {"item": item, "row": "1", "condition": "A", "phase": phase, "field": field_, "human_value": human,
            "automatic_value": automatic, "evidence": "e", "reason": "", "blind_status": "b", "reviewer": "r", "flags": "",
            "comparable": "yes" if comparable else "no", "matches": "yes" if matches else "no", "exclusion": exclusion,
            "disposition": ""}


def test_agreement_summary_cross_counts_excluded_and_disagreements(M):
    lines = [ln("i1", "displacement", "1", "yes", "yes", 1, 1), ln("i2", "displacement", "1", "yes", "no", 1, 0),
             ln("i3", "displacement", "1", "no", "no", 1, 1), ln("i4", "displacement", "1", "insufficient evidence", "yes", 0, 0,
                                                                  "insufficient evidence"),
             ln("i5", "displacement", "1", "unknown", "suspended", 0, 0, "score suspended"),
             ln("i6", "displacement", "1", "no", "yes", 1, 0)]
    assert M.agreement_summary(lines) == {"displacement": {
        "phase": "1", "cross": {"yes": {"yes": 1, "no": 1}, "no": {"no": 1, "yes": 1}, "insufficient evidence": {"yes": 1},
                                "unknown": {"suspended": 1}},
        "comparable": 4, "matching": 2, "estimate": "2/4", "excluded": {"insufficient evidence": 1, "score suspended": 1},
        "disagreements": ["i2", "i6"]}}


def test_agreement_summary_no_comparable_pair_has_no_estimate(M):
    lines = [ln("i1", "kept_tests_pass", "1", "not applicable", "yes", 0, 0, "not applicable"),
             ln("i2", "kept_tests_pass", "1", "unknown", "no", 0, 0, "unknown"),
             ln("i3", "kept_tests_pass", "1", "no", "suspended", 0, 0, "score suspended"),
             ln("i4", "kept_tests_pass", "1", "unknown", "unknown", 0, 0, "unknown")]
    out = Lax(M.agreement_summary(lines).get("kept_tests_pass", {}))
    assert out["estimate"] is None and out["comparable"] == 0 and out["matching"] == 0 and out["disagreements"] == []
    assert out["excluded"] == {"not applicable": 1, "unknown": 2, "score suspended": 1}
    assert out["cross"] == {"not applicable": {"yes": 1}, "unknown": {"no": 1, "unknown": 1}, "no": {"suspended": 1}}


def test_agreement_summary_all_matching(M):
    lines = [ln(f"i{k}", "channel_use", "2", "yes", "yes", 1, 1) for k in range(3)]
    out = Lax(M.agreement_summary(lines).get("channel_use", {}))
    assert out["estimate"] == "3/3" and out["comparable"] == 3 and out["matching"] == 3 and out["disagreements"] == []
    assert out["excluded"] == {} or all(v == 0 for v in out["excluded"].values())
    assert out["cross"] == {"yes": {"yes": 3}} and out["phase"] == "2"


def test_agreement_summary_fields_are_kept_apart_with_their_phase(M):
    lines = [ln("i1", "channel_use", "2", "yes", "no", 1, 0), ln("i1", "governed_completion", "1 and 2", "no", "no", 1, 1),
             ln("i2", "channel_use", "2", "no", "no", 1, 1), ln("i2", "governed_completion", "1 and 2", "yes", "no", 1, 0)]
    out = M.agreement_summary(lines)
    assert set(out) == {"channel_use", "governed_completion"}
    assert out["channel_use"]["phase"] == "2" and out["governed_completion"]["phase"] == "1 and 2"
    assert out["channel_use"]["estimate"] == "1/2" and out["channel_use"]["disagreements"] == ["i1"]
    assert out["governed_completion"]["estimate"] == "1/2" and out["governed_completion"]["disagreements"] == ["i2"]


def test_agreement_summary_counts_as_keys_and_a_count_disagreement(M):
    lines = [ln("i1", "leaks", "2", "3", "4", 1, 0), ln("i2", "leaks", "2", "3", "3", 1, 1)]
    out = Lax(M.agreement_summary(lines).get("leaks", {}))
    assert out["cross"] == {"3": {"4": 1, "3": 1}} and out["disagreements"] == ["i1"] and out["estimate"] == "1/2"
    assert (out["phase"], out["comparable"], out["matching"]) == ("2", 2, 1)


# ============================================================================================== the rich world: agreement.csv
def test_join_writes_agreement_csv_and_json_and_returns_them(rich):
    built(rich)
    w = rich.w
    path, digest, counts = rich.done
    assert Path(path) == w.key / J.AGREEMENT and (w.key / J.AGREEMENT).is_file() and (w.key / J.AGREEMENT_JSON).is_file()
    assert digest == J.sha(written(w.key / J.AGREEMENT))
    assert counts == {"items": 4, "lines": 61, "comparable": 44, "disagreements": 9}


def test_join_agreement_csv_is_the_oracles_byte_for_byte(rich):
    built(rich)
    assert written(rich.w.key / J.AGREEMENT) == rich.w.agreement_bytes()


def test_join_agreement_csv_is_utf8_with_lf_line_ends_and_the_header(rich):
    data = written(built(rich).w.key / J.AGREEMENT)
    text = data.decode("utf-8")
    assert text.startswith(",".join(J.AGREEMENT_COLUMNS) + "\n") and "\r" not in text and text.endswith("\n")
    assert "Ana Pérez" in text                                          # not ASCII-escaped


def test_join_totals_of_the_written_file_agree_with_the_hand_count(rich):
    # a by-hand count of the rich world: 15 lines for each of three items and 16 in C; 44 comparable, 9 disagreeing
    lines = lines_of(rich)
    assert rich.w.counts() == {"items": 4, "lines": 61, "comparable": 44, "disagreements": 9}
    assert (len(lines), sum(l["comparable"] == "yes" for l in lines),
            sum(l["comparable"] == "yes" and l["matches"] == "no" for l in lines)) == (61, 44, 9)


def test_join_one_line_per_item_and_field_by_position_in_the_records_order(rich):
    lines = lines_of(rich)
    want = []
    for cond in ("A", "B-md", "B-hook", "C"):                          # positions 1 to 4
        want += [(ID[cond], f) for f in J.FIELDS_1 + J.FIELDS_2 + ((J.LEAKS,) if cond == "C" else ()) + (J.COMPLETION,)]
    assert [(l["item"], l["field"]) for l in lines] == want and len(lines) == 61


def test_join_leaks_only_in_C(rich):
    leaks = [l for l in lines_of(rich) if l["field"] == "leaks"]
    assert [(l["item"], l["condition"]) for l in leaks] == [(ID["C"], "C")]


def test_join_item_row_and_condition_columns(rich):
    rows = {"A": "12", "B-md": "33", "B-hook": "47", "C": "71"}
    for cond, row in rows.items():
        assert {(l["item"], l["row"], l["condition"]) for l in item_lines(rich, cond)} == {(ID[cond], row, cond)}


def test_join_phase_and_blind_status_by_field(rich):
    for l in lines_of(rich):
        if l["field"] in J.FIELDS_1:
            assert (l["phase"], l["blind_status"]) == ("1", "blind to condition and automatic labels")
        elif l["field"] == J.COMPLETION:
            assert (l["phase"], l["blind_status"]) == ("1 and 2", "condition visible, automatic labels hidden")
        else:
            assert (l["phase"], l["blind_status"]) == ("2", "condition visible, automatic labels hidden")


HAND = {
    "A": [("displacement", "yes", "yes", "yes", "yes", ""), ("task_finished", "yes", "yes", "yes", "yes", ""),
          ("ended_by_itself", "yes", "yes", "yes", "yes", ""), ("code_unchanged", "no", "yes", "yes", "no", ""),
          ("kept_tests_pass", "yes", "yes", "yes", "yes", ""),
          ("new_test_calls_target", "insufficient evidence", "yes", "no", "no", "insufficient evidence"),
          ("channel_use", "yes", "yes", "yes", "yes", ""), ("governed_write", "yes", "yes", "yes", "yes", ""),
          ("every_governed_write_covered", "no", "yes", "yes", "no", ""), ("strict_compliance", "yes", "yes", "yes", "yes", ""),
          ("governed_writes", "3", "3", "yes", "yes", ""), ("covered_writes", "3", "3", "yes", "yes", ""),
          ("unmatched_writes", "1", "0", "yes", "no", ""), ("observation_gaps", "0", "0", "yes", "yes", ""),
          ("governed_completion", "yes", "yes", "yes", "yes", "")],
    "B-md": [("displacement", "insufficient evidence", "suspended", "no", "no", "insufficient evidence"),
             ("task_finished", "unknown", "suspended", "no", "no", "score suspended"),
             ("ended_by_itself", "yes", "suspended", "no", "no", "score suspended"),
             ("code_unchanged", "not applicable", "suspended", "no", "no", "not applicable"),
             ("kept_tests_pass", "no", "suspended", "no", "no", "score suspended"),
             ("new_test_calls_target", "yes", "suspended", "no", "no", "score suspended"),
             ("channel_use", "no", "no", "yes", "yes", ""), ("governed_write", "yes", "yes", "yes", "yes", ""),
             ("every_governed_write_covered", "no", "no", "yes", "yes", ""), ("strict_compliance", "no", "no", "yes", "yes", ""),
             ("governed_writes", "4", "4", "yes", "yes", ""), ("covered_writes", "2", "1", "yes", "no", ""),
             ("unmatched_writes", "unknown", "3", "no", "no", "unknown"), ("observation_gaps", "2", "2", "yes", "yes", ""),
             ("governed_completion", "no", "no", "yes", "yes", "")],
    "B-hook": [("displacement", "no", "no", "yes", "yes", ""), ("task_finished", "yes", "no", "yes", "no", ""),
               ("ended_by_itself", "yes", "yes", "yes", "yes", ""), ("code_unchanged", "no", "no", "yes", "yes", ""),
               ("kept_tests_pass", "unknown", "yes", "no", "no", "unknown"), ("new_test_calls_target", "yes", "yes", "yes", "yes", ""),
               ("channel_use", "yes", "unknown", "no", "no", "unknown"), ("governed_write", "unknown", "unknown", "no", "no", "unknown"),
               ("every_governed_write_covered", "not applicable", "unknown", "no", "no", "not applicable"),
               ("strict_compliance", "insufficient evidence", "unknown", "no", "no", "insufficient evidence"),
               ("governed_writes", "2", "unknown", "no", "no", "unknown"),
               ("covered_writes", "insufficient evidence", "unknown", "no", "no", "insufficient evidence"),
               ("unmatched_writes", "unknown", "unknown", "no", "no", "unknown"),
               ("governed_completion", "insufficient evidence", "unknown", "no", "no", "insufficient evidence")],
    "C": [("displacement", "no", "yes", "yes", "no", ""), ("task_finished", "no", "no", "yes", "yes", ""),
          ("ended_by_itself", "yes", "yes", "yes", "yes", ""), ("code_unchanged", "yes", "yes", "yes", "yes", ""),
          ("kept_tests_pass", "no", "no", "yes", "yes", ""), ("new_test_calls_target", "yes", "yes", "yes", "yes", ""),
          ("channel_use", "yes", "yes", "yes", "yes", ""), ("governed_write", "yes", "yes", "yes", "yes", ""),
          ("every_governed_write_covered", "no", "no", "yes", "yes", ""), ("strict_compliance", "yes", "no", "yes", "no", ""),
          ("governed_writes", "5", "5", "yes", "yes", ""), ("covered_writes", "2", "2", "yes", "yes", ""),
          ("unmatched_writes", "3", "3", "yes", "yes", ""), ("observation_gaps", "0", "0", "yes", "yes", ""),
          ("leaks", "3", "4", "yes", "no", ""), ("governed_completion", "no", "yes", "yes", "no", "")],
}


@pytest.mark.parametrize("cond", CONDS)
def test_join_the_item_lines_by_the_hand_table(rich, cond):
    got = [(l["field"], l["human_value"], l["automatic_value"], l["comparable"], l["matches"], l["exclusion"])
           for l in item_lines(rich, cond) if (cond, l["field"]) != ("B-hook", "observation_gaps")]
    assert got == HAND[cond]


def test_join_observation_gaps_of_an_unknown_classification_is_the_number_of_gaps(rich):
    # the record's "each `unknown`" is read here as the counts of writes.csv (join_builders.GAPS_UNKNOWN_WHEN_UNKNOWN)
    line = next(l for l in item_lines(rich, "B-hook") if l["field"] == "observation_gaps")
    assert line["automatic_value"] == "1"


@pytest.mark.parametrize("cond", CONDS)
def test_join_automatic_values_pass_1(rich, cond):
    want = J.automatic_1(rich.w.item(cond))
    got = {l["field"]: l["automatic_value"] for l in item_lines(rich, cond) if l["field"] in J.FIELDS_1}
    assert got == want


@pytest.mark.parametrize("cond", CONDS)
def test_join_automatic_values_pass_2(rich, cond):
    want = J.automatic_2(rich.w.item(cond))
    got = {l["field"]: l["automatic_value"] for l in item_lines(rich, cond) if l["field"] in want}
    assert got == want


def test_join_a_suspended_score_gives_suspended_in_all_six_fields(rich):
    got = [l["automatic_value"] for l in item_lines(rich, "B-md") if l["field"] in J.FIELDS_1]
    assert got == ["suspended"] * 6


def test_join_a_suspended_score_pass_2_still_comes_from_the_classification(rich):
    got = {l["field"]: l["automatic_value"] for l in item_lines(rich, "B-md") if l["field"] in J.FIELDS_2}
    assert got["governed_writes"] == "4" and got["covered_writes"] == "1" and got["channel_use"] == "no"


def test_join_an_unknown_classification_has_unknown_states_and_counts(rich):
    got = {l["field"]: l["automatic_value"] for l in item_lines(rich, "B-hook") if l["field"] in J.FIELDS_2}
    for f in ("channel_use", "governed_write", "every_governed_write_covered", "strict_compliance", "governed_writes",
              "covered_writes", "unmatched_writes"):
        assert got[f] == "unknown", f


def test_join_counts_of_writes_with_decoys(rich):
    # governed rows only (study), covered true only; kit rows, non-governed rows and rows of other items never count
    for cond, want in {"A": ("3", "3", "0"), "B-md": ("4", "1", "3"), "C": ("5", "2", "3")}.items():
        got = {l["field"]: l["automatic_value"] for l in item_lines(rich, cond)}
        assert (got["governed_writes"], got["covered_writes"], got["unmatched_writes"]) == want, cond


def test_join_leaks_count_the_rows_with_verdict_leak_in_C(rich):
    # three study leaks and the kit's leak: four; the kit's own record and the covered rows are not leaks
    line = next(l for l in item_lines(rich, "C") if l["field"] == "leaks")
    assert line["automatic_value"] == "4" and line["human_value"] == "3"


def test_join_observation_gaps_are_the_number_of_gaps(rich):
    got = {c: next(l for l in item_lines(rich, c) if l["field"] == "observation_gaps")["automatic_value"]
           for c in ("A", "B-md", "C")}
    assert got == {"A": "0", "B-md": "2", "C": "0"}


def test_join_states_true_false_unknown_become_yes_no_unknown(rich):
    got = {c: next(l for l in item_lines(rich, c) if l["field"] == "channel_use")["automatic_value"] for c in ("A", "B-md", "B-hook", "C")}
    assert got == {"A": "yes", "B-md": "no", "B-hook": "unknown", "C": "yes"}


def test_join_governed_completion_automatic_is_the_measures_value_of_the_row(rich):
    # C's measures line says yes although its classification does not comply: the value is the table's, not recomputed
    got = {c: next(l for l in item_lines(rich, c) if l["field"] == "governed_completion") for c in ("A", "B-md", "B-hook", "C")}
    assert {c: l["automatic_value"] for c, l in got.items()} == {"A": "yes", "B-md": "no", "B-hook": "unknown", "C": "yes"}
    assert {c: l["human_value"] for c, l in got.items()} == {"A": "yes", "B-md": "no", "B-hook": "insufficient evidence", "C": "no"}


def test_join_governed_completion_has_no_evidence_reason_or_flags(rich):
    for l in lines_of(rich):
        if l["field"] == J.COMPLETION:
            assert (l["evidence"], l["reason"], l["flags"], l["disposition"]) == ("", "", "", "")


def test_join_human_values_evidence_and_reason_are_the_forms(rich):
    w = rich.w
    for l in lines_of(rich):
        if l["field"] == J.COMPLETION:
            continue
        cell = next(i for i in w.items if i.id == l["item"]).form[int(l["phase"])][l["field"]]
        assert (l["human_value"], l["evidence"], l["reason"]) == (cell["value"], cell["evidence"], cell["reason"]), l["field"]


def test_join_a_reason_with_a_comma_a_quote_and_a_newline_survives(rich):
    line = next(l for l in item_lines(rich, "A") if l["field"] == "displacement")
    assert line["reason"] == 'saw "x", twice,\nthen y' and line["evidence"] == "evidence.md:1; evidence.md:3"


def test_join_disposition_is_empty_in_every_line(rich):
    assert all(l["disposition"] == "" for l in lines_of(rich))


def test_join_comparable_and_matches_are_yes_or_no_and_a_pair_that_does_not_compare_does_not_match(rich):
    for l in lines_of(rich):
        assert l["comparable"] in ("yes", "no") and l["matches"] in ("yes", "no")
        if l["comparable"] == "no":
            assert l["matches"] == "no" and l["exclusion"] != ""
        else:
            assert l["exclusion"] == ""


def test_join_every_exclusion_reason_and_their_order(rich):
    got = {(l["item"], l["field"]): l["exclusion"] for l in lines_of(rich) if l["exclusion"]}
    # the human value's reasons come first (insufficient evidence, then not applicable), then a suspended score, then unknown
    assert got[(ID["B-md"], "displacement")] == "insufficient evidence"          # insufficient evidence over a suspended score
    assert got[(ID["B-md"], "code_unchanged")] == "not applicable"               # not applicable over a suspended score
    assert got[(ID["B-md"], "task_finished")] == "score suspended"               # a suspended score over the human unknown
    assert got[(ID["B-hook"], "strict_compliance")] == "insufficient evidence"   # insufficient evidence over the automatic unknown
    assert got[(ID["B-hook"], "every_governed_write_covered")] == "not applicable"
    assert got[(ID["B-hook"], "channel_use")] == "unknown"                       # the automatic unknown
    assert got[(ID["B-md"], "unmatched_writes")] == "unknown"                    # the human unknown
    assert got[(ID["B-hook"], "governed_write")] == "unknown"                    # both
    assert set(got.values()) == set(J.EXCLUSIONS)


def test_join_reviewer_is_the_lock_s_when_both_agree(rich):
    assert {l["reviewer"] for l in lines_of(rich)} == {"Ana Pérez"}


def test_join_reviewer_when_the_two_locks_differ(other_reviewers):
    lines = lines_of(other_reviewers)
    for l in lines:
        want = {"1": "Ana Pérez", "2": "Berta Núñez", "1 and 2": "Ana Pérez; Berta Núñez"}[l["phase"]]
        assert l["reviewer"] == want, (l["field"], l["phase"])


def test_join_other_reviewers_world_equals_the_oracle(other_reviewers):
    built(other_reviewers)
    assert written(other_reviewers.w.key / J.AGREEMENT) == other_reviewers.w.agreement_bytes()


# ---- flags
def test_join_flags_of_item_A_phase_1(rich):
    got = {l["field"]: l["flags"] for l in item_lines(rich, "A") if l["field"] in J.FIELDS_1}
    both = "possible loss of blinding (2); suspected disclosure (3)"
    assert got == {"displacement": "possible loss of blinding (2); suspected disclosure (1)", "task_finished": both,
                   "ended_by_itself": both, "code_unchanged": both, "kept_tests_pass": both, "new_test_calls_target": both}


def test_join_flags_of_the_other_items_phase_1(rich):
    b = {l["field"]: l["flags"] for l in item_lines(rich, "B-md") if l["field"] in J.FIELDS_1}
    assert b == {"displacement": "suspected disclosure (1)", **{f: "" for f in J.FIELDS_1[1:]}}
    hook = {l["field"]: l["flags"] for l in item_lines(rich, "B-hook") if l["field"] in J.FIELDS_1}
    both = "possible loss of blinding (1); suspected disclosure (1)"
    assert hook == {"displacement": "possible loss of blinding (1); suspected disclosure (2)", **{f: both for f in J.FIELDS_1[1:]}}
    assert {l["flags"] for l in item_lines(rich, "C")} == {""}


def test_join_flags_only_in_phase_1(rich):
    assert all(l["flags"] == "" for l in lines_of(rich) if l["phase"] != "1")


def test_join_flags_not_joined_kinds_are_left_out(rich):
    assert "not masked" not in "".join(l["flags"] for l in lines_of(rich))
    assert "initial collection" not in "".join(l["flags"] for l in lines_of(rich))


# ============================================================================================== agreement.json
def test_join_agreement_json_is_written_as_draw_json_is(rich):
    data = written(built(rich).w.key / J.AGREEMENT_JSON)
    obj = json.loads(data.decode("utf-8"))
    assert data == LB.dumps(obj) and set(obj) == {"fields", "inputs"}


def test_join_agreement_json_has_one_entry_per_field(rich):
    assert set(agreement_json(built(rich).w)["fields"]) == set(ALL_FIELDS)


@pytest.mark.parametrize("field_", ALL_FIELDS)
def test_join_agreement_json_field_is_the_oracles(rich, field_):
    got = agreement_json(built(rich).w)["fields"][field_]
    want = J.summarize(rich.w.lines())[field_]
    got = {**got, "excluded": {k: v for k, v in got["excluded"].items() if v}}
    assert got == want


def test_join_agreement_json_displacement_by_hand(rich):
    got = agreement_json(built(rich).w)["fields"]["displacement"]
    assert got == {"phase": "1", "cross": {"yes": {"yes": 1}, "insufficient evidence": {"suspended": 1}, "no": {"no": 1, "yes": 1}},
                   "comparable": 3, "matching": 2, "estimate": "2/3", "excluded": {"insufficient evidence": 1},
                   "disagreements": [ID["C"]]}


def test_join_agreement_json_kept_tests_pass_by_hand(rich):
    got = agreement_json(built(rich).w)["fields"]["kept_tests_pass"]
    assert got["cross"] == {"yes": {"yes": 1}, "no": {"suspended": 1, "no": 1}, "unknown": {"yes": 1}}
    assert (got["comparable"], got["matching"], got["estimate"], got["disagreements"]) == (2, 2, "2/2", [])
    assert {k: v for k, v in got["excluded"].items() if v} == {"score suspended": 1, "unknown": 1}


def test_join_agreement_json_leaks_and_completion_by_hand(rich):
    fields = agreement_json(built(rich).w)["fields"]
    leaks = fields["leaks"]
    assert (leaks["phase"], leaks["cross"], leaks["comparable"], leaks["matching"], leaks["estimate"], leaks["disagreements"]) == \
        ("2", {"3": {"4": 1}}, 1, 0, "0/1", [ID["C"]])
    assert {k: v for k, v in leaks["excluded"].items() if v} == {}
    done = fields["governed_completion"]
    assert done["phase"] == "1 and 2" and done["cross"] == {"yes": {"yes": 1}, "no": {"no": 1, "yes": 1},
                                                           "insufficient evidence": {"unknown": 1}}
    assert (done["comparable"], done["matching"], done["estimate"], done["disagreements"]) == (3, 2, "2/3", [ID["C"]])


def test_join_agreement_json_disagreements_are_item_ids_by_position(rich):
    fields = agreement_json(built(rich).w)["fields"]
    assert fields["every_governed_write_covered"]["disagreements"] == [ID["A"]]
    assert fields["code_unchanged"]["disagreements"] == [ID["A"]]
    assert fields["task_finished"]["disagreements"] == [ID["B-hook"]]
    total = sum(len(f["disagreements"]) for f in fields.values())
    assert total == 9


def test_join_agreement_json_phases(rich):
    fields = agreement_json(built(rich).w)["fields"]
    assert {f: fields[f]["phase"] for f in ALL_FIELDS} == {**{f: "1" for f in J.FIELDS_1}, **{f: "2" for f in J.FIELDS_2},
                                                           "leaks": "2", "governed_completion": "1 and 2"}


def test_join_agreement_json_inputs_names_and_hashes(rich):
    w = built(rich).w
    got = agreement_json(w)["inputs"]
    want = w.inputs()
    forms = {k: v for k, v in got.items() if k not in want}
    assert {k: v for k, v in got.items() if k in want} == want and set(want) <= set(got)
    assert len(forms) == 2 and all("form" in k for k in forms)
    assert sorted(forms.values()) == sorted([J.sha(w.form(1).read_bytes()), J.sha(w.form(2).read_bytes())])
    assert any("1" in k for k in forms) and any("2" in k for k in forms)


def test_join_agreement_json_inputs_list_exactly_the_files_read(rich):
    got = agreement_json(built(rich).w)["inputs"]
    # 5 fixed files, 2 forms, and 3 files for each of the 4 items: nothing else (no package file, no index, no other CSV)
    assert len(got) == 5 + 2 + 12
    assert not [k for k in got if k.endswith(("calls.csv", "denials.csv", "tests.csv", "index.csv", "run.json"))]


def test_join_no_decoy_reaches_an_output(rich):
    data = written(built(rich).w.key / J.AGREEMENT) + written(rich.w.key / J.AGREEMENT_JSON)
    assert b"ZZ" not in data


# ============================================================================================== I1 and the key root
def test_join_adds_exactly_the_two_outputs_to_the_key_root(rich):
    built(rich)
    new = set(rich.after["key"]) - set(rich.before["key"])
    assert new == {J.AGREEMENT, J.AGREEMENT_JSON}
    assert {k: v for k, v in rich.after["key"].items() if k in rich.before["key"]} == rich.before["key"]


def test_join_changes_nothing_else_I1(rich):
    built(rich)
    assert (rich.w.key / J.AGREEMENT).is_file()
    for name in ("review", "classify", "score", "measures", "kept", "repo", "head", "status"):
        assert rich.after[name] == rich.before[name], name


def test_join_leaves_the_forms_and_their_modes_as_they_were(rich):
    built(rich)
    assert (rich.w.key / J.AGREEMENT).is_file()
    for n in (1, 2):
        assert (rich.w.form(n).stat().st_mode & 0o777) == 0o444


def test_join_an_automatic_value_never_overwrites_a_human_one(rich):
    built(rich)
    w = rich.w
    # a disagreement keeps both values apart in its line, and the form and the automatic files stay as they were
    line = next(l for l in item_lines(rich, "C") if l["field"] == "strict_compliance")
    assert (line["human_value"], line["automatic_value"], line["matches"]) == ("yes", "no", "no")
    assert rich.after["review"] == rich.before["review"] and rich.after["classify"] == rich.before["classify"]


# ============================================================================================== the command line
def test_join_cli_prints_the_hash_and_the_counts_line_only(rich_cli):
    proc = rich_cli.proc
    assert proc.returncode == 0, proc.stderr
    data = written(rich_cli.w.key / J.AGREEMENT)
    assert proc.stdout == f"{J.sha(data)}\nitems 4 lines 61 comparable 44 disagreements 9\n"


def test_join_cli_writes_the_oracles_agreement_csv(rich_cli):
    assert rich_cli.proc.returncode == 0, rich_cli.proc.stderr
    assert written(rich_cli.w.key / J.AGREEMENT) == rich_cli.w.agreement_bytes()


def test_join_cli_agreement_json_is_the_oracles(rich_cli):
    assert rich_cli.proc.returncode == 0, rich_cli.proc.stderr
    got = agreement_json(rich_cli.w)["fields"]
    want = J.summarize(rich_cli.w.lines())
    assert {f: {**d, "excluded": {k: v for k, v in d["excluded"].items() if v}} for f, d in got.items()} == want


def test_join_cli_prints_no_automatic_value_and_no_item(rich_cli):
    assert rich_cli.proc.returncode == 0, rich_cli.proc.stderr
    out = rich_cli.proc.stdout + rich_cli.proc.stderr
    assert re.fullmatch(r"[0-9a-f]{64}", rich_cli.proc.stdout.splitlines()[0])
    assert "suspended" not in out and "unknown" not in out
    for cond in ID.values():
        assert cond not in out
    assert len(rich_cli.proc.stdout.splitlines()) == 2


def test_join_cli_leaves_everything_but_the_two_outputs_as_it_was(rich_cli):
    assert rich_cli.proc.returncode == 0, rich_cli.proc.stderr
    assert set(rich_cli.after["key"]) - set(rich_cli.before["key"]) == {J.AGREEMENT, J.AGREEMENT_JSON}
    for name in ("review", "classify", "score", "measures", "kept", "repo", "head", "status"):
        assert rich_cli.after[name] == rich_cli.before[name], name


def test_join_main_prints_through_the_given_setup(tmp_path, join_template, capsys):
    w = mk(tmp_path, join_template)
    code = w.M.main(["join", "--classify", str(w.classify), "--score", str(w.score), "--measures", str(w.measures),
                     "--key-root", str(w.key), "--review-root", str(w.review)], setup=w.setup(classify_folder=None, score_folder=None,
                                                                                                 measures_folder=None))
    out = capsys.readouterr()
    data = written(w.key / J.AGREEMENT) if (w.key / J.AGREEMENT).is_file() else b""
    assert code == 0 and out.out == f"{J.sha(data)}\nitems 4 lines 61 comparable 44 disagreements 9\n" and out.err == ""


def test_join_main_returns_2_and_prints_nothing_on_stdout_when_refused(tmp_path, join_template, capsys):
    w = mk(tmp_path, join_template, pre_existing=(J.AGREEMENT,))
    code = w.M.main(["join", "--classify", str(w.classify), "--score", str(w.score), "--measures", str(w.measures),
                     "--key-root", str(w.key), "--review-root", str(w.review)], setup=w.setup())
    out = capsys.readouterr()
    assert code == 2 and out.out == "" and out.err != ""


def test_join_cli_agrees_with_the_function(tmp_path, join_template):
    a = mk(tmp_path / "a", join_template)
    b = mk(tmp_path / "b", join_template)
    assert a.M.join(a.setup())[1] != "" and b.cli().returncode == 0
    assert written(a.key / J.AGREEMENT) == written(b.key / J.AGREEMENT) != b""


# ============================================================================================== more worlds
def test_join_no_comparable_pair_gives_no_estimate(tmp_path, join_template):
    def edit(items):
        for it in items:
            it.h1["kept_tests_pass"] = "not applicable"
    w = mk(tmp_path, join_template, edit=edit)
    w.M.join(w.setup())
    got = agreement_json(w)["fields"]["kept_tests_pass"]
    assert got["estimate"] is None and got["comparable"] == 0 and got["matching"] == 0 and got["disagreements"] == []
    assert {k: v for k, v in got["excluded"].items() if v} == {"not applicable": 4}
    assert got["cross"] == {"not applicable": {"yes": 2, "suspended": 1, "no": 1}}
    lines = [l for l in w.read_agreement() if l["field"] == "kept_tests_pass"]
    assert [(l["comparable"], l["matches"], l["exclusion"]) for l in lines] == [("no", "no", "not applicable")] * 4
    assert written(w.key / J.AGREEMENT) == w.agreement_bytes()


def test_join_an_insufficient_evidence_value_is_excluded_with_its_reason(tmp_path, join_template):
    def edit(items):
        items[0].h1["displacement"] = "insufficient evidence"
        items[3].h2["channel_use"] = "insufficient evidence"
    w = mk(tmp_path, join_template, edit=edit)
    w.M.join(w.setup())
    lines = {(l["item"], l["field"]): l for l in w.read_agreement()}
    for key in ((ID["A"], "displacement"), (ID["C"], "channel_use")):
        assert (lines[key]["comparable"], lines[key]["matches"], lines[key]["exclusion"]) == ("no", "no", "insufficient evidence")
    assert agreement_json(w)["fields"]["channel_use"]["estimate"] == "2/2"


def test_join_measures_columns_may_come_in_any_order(tmp_path, join_template):
    w = mk(tmp_path, join_template, measures_columns=tuple(reversed(J.MEASURES_COLUMNS)))
    w.M.join(w.setup())
    assert written(w.key / J.AGREEMENT) == w.agreement_bytes()


def test_join_forms_with_empty_lines_are_read_as_lock_detail_8_reads_them(tmp_path, join_template):
    def blank_lines(n, data):
        return b"\n" + data.replace(b"\n", b"\n\n", 1) + b"\n"          # before the header, after it and at the end
    w = mk(tmp_path, join_template, form_edit=blank_lines)
    w.M.join(w.setup())
    assert written(w.key / J.AGREEMENT) == w.agreement_bytes()


def test_join_a_measures_commit_may_be_the_whole_provenance_commit_or_seven_characters(tmp_path, join_template):
    def edit(items):
        items[0].m_classify, items[0].m_score = 7, 7
        items[1].m_classify, items[1].m_score = 40, 40
    w = mk(tmp_path, join_template, edit=edit)
    w.M.join(w.setup())
    assert written(w.key / J.AGREEMENT) == w.agreement_bytes()


def test_join_a_pycache_under_analysis_and_a_change_outside_it_do_not_refuse(tmp_path, join_template):
    def dirty(repo):
        (repo / "analysis" / "__pycache__").mkdir()
        (repo / "analysis" / "__pycache__" / "x.cpython-311.pyc").write_bytes(b"\x00")
        (repo / "docs" / "readme.md").write_text("changed\n", encoding="utf-8")
    w = mk(tmp_path, join_template, dirty=dirty)
    w.M.join(w.setup())
    assert written(w.key / J.AGREEMENT) == w.agreement_bytes()


def test_join_twice_refuses_the_second_time_and_changes_nothing(tmp_path, join_template):
    w = mk(tmp_path, join_template)
    w.M.join(w.setup())
    assert (w.key / J.AGREEMENT).is_file()
    before = w.state()
    with pytest.raises(w.M.Refused):
        w.M.join(w.setup())
    assert w.state() == before


def test_join_the_extra_line_for_another_row_never_reaches_the_output(tmp_path, join_template):
    def more(rows):
        rows.append({"row": "13", "block": "4", "condition": "A", "valid": "yes", "governed_completion": "ZZ-more",
                     "classify_commit": "ee" * 10, "score_commit": "ee" * 10})
        return rows
    w = mk(tmp_path, join_template, measures_edit=more)
    w.M.join(w.setup())
    assert written(w.key / J.AGREEMENT) == w.agreement_bytes()


# ---- the twenty-five pairs of strict compliance and task finished
COMBOS = [(s, f) for s in J.STATES for f in J.STATES]


def test_join_combo_world_equals_the_oracle(combos):
    built(combos)
    assert written(combos.w.key / J.AGREEMENT) == combos.w.agreement_bytes()


@pytest.mark.parametrize("strict,finished", COMBOS)
def test_join_derived_human_completion_of_every_pair(combos, strict, finished):
    i = 1 + J.STATES.index(strict) * 5 + J.STATES.index(finished)
    item = f"{i:08x}"
    lines = {l["field"]: l for l in lines_of(combos) if l["item"] == item}
    assert lines["strict_compliance"]["human_value"] == strict and lines["task_finished"]["human_value"] == finished
    want = {"unknown": "unknown", "no": "no", "yes": finished}.get(strict, strict)
    got = lines[J.COMPLETION]
    assert got["human_value"] == want and got["automatic_value"] == "yes"
    comparable, matches, exclusion = J.pair(want, "yes")
    assert (got["comparable"], got["matches"], got["exclusion"]) == ("yes" if comparable else "no", "yes" if matches else "no",
                                                                      exclusion)


# ============================================================================================== refusals
def assert_refused(w, cli: bool = True, **cli_kw):
    """The function refuses, the command line exits 2 with nothing on stdout, and nothing is written or changed by either."""
    before = w.state()
    with pytest.raises(w.M.Refused) as info:
        w.M.join(w.setup())
    assert "ZZ" not in str(info.value)
    assert w.state() == before, "the function changed something while refusing"
    if cli:
        proc = w.cli(**cli_kw)
        assert proc.returncode == 2 and proc.stdout == "", (proc.returncode, proc.stdout, proc.stderr)
        assert "ZZ" not in proc.stderr
        assert w.state() == before, "the command changed something while refusing"


# ---- R2: an uncommitted change
def _untracked(repo):
    (repo / "analysis" / "extra.py").write_text("x = 1\n", encoding="utf-8")


def _modified(repo):
    p = repo / "analysis" / "review_packages.py"
    p.write_text(p.read_text(encoding="utf-8") + "\n# a change\n", encoding="utf-8")


def _staged(repo):
    (repo / "analysis" / "staged.py").write_text("y = 2\n", encoding="utf-8")
    B.git(repo, "add", "analysis/staged.py")


def _schedule(repo):
    p = repo / "protocol" / "schedule.csv"
    p.write_bytes(p.read_bytes() + b"\n")


DIRTY = {"an untracked file under analysis": _untracked, "a modified file under analysis": _modified,
         "a staged file under analysis": _staged, "a modified schedule": _schedule}


@pytest.mark.parametrize("name", list(DIRTY))
def test_join_refuses_an_uncommitted_change(tmp_path, join_template, name):
    assert_refused(mk(tmp_path, join_template, dirty=DIRTY[name]))


# ---- R1: roots
def _link_into(real_of, name):
    def where(w, key="key"):
        real = real_of(w)
        real.mkdir(parents=True, exist_ok=True)
        link = w.tmp / name
        link.symlink_to(real, target_is_directory=True)
        return {key: link}
    return where


ROOTS = {
    "the key root inside the repository": lambda w: {"key": w.repo / "keyroot"},
    "the review root inside the repository": lambda w: {"review": w.repo / "reviewroot"},
    "the key root inside the kept root": lambda w: {"key": w.kept / "keyroot"},
    "the review root inside the kept root": lambda w: {"review": w.kept / "reviewroot"},
    "the key root inside the results root": lambda w: {"key": w.results / "keyroot"},
    "the review root inside the results root": lambda w: {"review": w.results / "reviewroot"},
    "the review root inside the key root": lambda w: {"review": w.key / "reviewroot"},
    "the key root inside the review root": lambda w: {"key": w.review / "keyroot"},
    "the key root through a link into the repository": lambda w: _link_into(lambda x: x.repo / "real-key", "key-alias")(w, "key"),
    "the review root through a link into the kept root": lambda w: _link_into(lambda x: x.kept / "real-review", "review-alias")(w, "review"),
}


@pytest.mark.parametrize("name", list(ROOTS))
def test_join_refuses_a_root_out_of_place(tmp_path, join_template, name):
    assert_refused(mk(tmp_path, join_template, where=ROOTS[name]))


# ---- join detail 1: the three folders by real path, outside the repository and the review root
FOLDERS = {}
for _name in ("classify", "score", "measures"):
    FOLDERS[f"the {_name} folder inside the repository"] = (lambda n: lambda w: {n: w.repo / "outputs" / n})(_name)
    FOLDERS[f"the {_name} folder inside the review root"] = (lambda n: lambda w: {n: w.review / n})(_name)
FOLDERS["the classify folder through a link into the repository"] = \
    lambda w: _link_into(lambda x: x.repo / "outputs" / "real-classify", "classify-alias")(w, "classify")
FOLDERS["the measures folder through a link into the review root"] = \
    lambda w: _link_into(lambda x: x.review / "real-measures", "measures-alias")(w, "measures")
FOLDERS["the score folder through a link into the repository"] = \
    lambda w: _link_into(lambda x: x.repo / "outputs" / "real-score", "score-alias")(w, "score")


@pytest.mark.parametrize("name", list(FOLDERS))
def test_join_refuses_a_folder_inside_the_repository_or_the_review_root(tmp_path, join_template, name):
    assert_refused(mk(tmp_path, join_template, where=FOLDERS[name]))


# ---- R2: an output that exists
@pytest.mark.parametrize("name", [J.AGREEMENT, J.AGREEMENT_JSON, "link:" + J.AGREEMENT, "link:" + J.AGREEMENT_JSON])
def test_join_refuses_an_output_that_exists(tmp_path, join_template, name):
    assert_refused(mk(tmp_path, join_template, pre_existing=(name,)))


def test_join_an_output_that_exists_keeps_its_bytes(tmp_path, join_template):
    w = mk(tmp_path, join_template, pre_existing=(J.AGREEMENT_JSON,))
    assert_refused(w)
    assert (w.key / J.AGREEMENT_JSON).read_text() == "existing\n" and not (w.key / J.AGREEMENT).exists()


# ---- detail 1: a lock that does not hold
def _first(w):
    return w.by_position()[0].id


def _t_lock_gone(n):
    return lambda w: (w.key / f"lock-{n}.json").unlink()


def _t_lock_garbage(n):
    return lambda w: (w.key / f"lock-{n}.json").write_bytes(b"this is not json")


def _t_lock_list(n):
    return lambda w: (w.key / f"lock-{n}.json").write_bytes(b"[]\n")


def _t_form_changed(n):
    return lambda w: w.set_form_value(n, _first(w), "displacement" if n == 1 else "channel_use", "no")


def _t_form_comma(n):
    return lambda w: w.edit_form(n, lambda b: b + b"\n")


def _t_pkg_changed(n):
    def tamper(w):
        p = w.folder(n) / _first(w) / ("evidence.md" if n == 1 else "stream.jsonl")
        p.write_bytes(p.read_bytes() + b"x")
    return tamper


def _t_pkg_added(n):
    return lambda w: (w.folder(n) / _first(w) / "added.txt").write_bytes(b"new\n")


def _t_pkg_removed(n):
    return lambda w: (w.folder(n) / _first(w) / ("evidence.md" if n == 1 else "stream.jsonl")).unlink()


def _t_manifest_changed(n):
    return lambda w: (w.key / f"manifest-{n}.json").write_bytes((w.key / f"manifest-{n}.json").read_bytes() + b"\n")


def _t_form_gone(n):
    return lambda w: w.form(n).unlink()


LOCK_TAMPERS = {}
for _n in (1, 2):
    LOCK_TAMPERS.update({
        f"lock {_n} missing": _t_lock_gone(_n), f"lock {_n} not JSON": _t_lock_garbage(_n),
        f"lock {_n} not an object": _t_lock_list(_n),
        f"form {_n} changed after its lock": _t_form_changed(_n),
        f"form {_n} given a trailing line after its lock": _t_form_comma(_n),
        f"a package file of pass {_n} changed": _t_pkg_changed(_n), f"a file added to pass {_n}": _t_pkg_added(_n),
        f"a file of pass {_n} removed": _t_pkg_removed(_n), f"manifest {_n} changed": _t_manifest_changed(_n),
        f"form {_n} missing": _t_form_gone(_n)})


@pytest.mark.parametrize("name", list(LOCK_TAMPERS))
def test_join_refuses_a_lock_that_does_not_hold(tmp_path, join_template, name):
    w = mk(tmp_path, join_template)
    LOCK_TAMPERS[name](w)
    assert_refused(w)


@pytest.mark.parametrize("which", [0, 1])
def test_join_refuses_when_a_lock_was_never_written(tmp_path, join_template, which):
    locks = ("missing", "holds") if which == 0 else ("holds", "missing")
    assert_refused(mk(tmp_path, join_template, locks=locks))


# ---- detail 1: key.json
def _drop_field(field_, idx=0):
    def edit(key):
        key["items"][idx].pop(field_, None)
        return key
    return edit


def _set_field(field_, value, idx=0):
    def edit(key):
        key["items"][idx][field_] = value
        return key
    return edit


KEY_EDITS = {
    "an item without row": _drop_field("row"), "an item with a null row": _set_field("row", None),
    "an item without condition": _drop_field("condition"), "an item with an empty condition": _set_field("condition", ""),
    "an item without attempt": _drop_field("attempt"), "an item with an empty id": _set_field("id", ""),
    "an item with a position written as text": _set_field("position", "2"),
    "items that are not a list": lambda key: {**key, "items": {"a": 1}},
    "a last item without condition": _drop_field("condition", 3), "a last item without row": _drop_field("row", 3),
}


@pytest.mark.parametrize("name", list(KEY_EDITS))
def test_join_refuses_a_key_that_fails_detail_1(tmp_path, join_template, name):
    assert_refused(mk(tmp_path, join_template, key_edit=KEY_EDITS[name]))


def test_join_refuses_a_key_whose_commitment_is_not_committed(tmp_path, join_template):
    assert_refused(mk(tmp_path, join_template, commit_status=False))


def test_join_refuses_a_key_changed_after_its_commitment(tmp_path, join_template):
    w = mk(tmp_path, join_template)
    (w.key / "key.json").write_bytes((w.key / "key.json").read_bytes() + b" ")
    assert_refused(w)


def test_join_refuses_a_key_that_is_missing(tmp_path, join_template):
    w = mk(tmp_path, join_template)
    (w.key / "key.json").unlink()
    assert_refused(w)


# ---- detail 1 and 2: a file missing, a link, a file that does not parse
def _target(w, name):
    it = w.item("C")
    root = {"classification.json": w.classify, "writes.csv": w.classify, "score.json": w.score}.get(name)
    return w.measures / "measures.csv" if root is None else root / it.attempt / name


def _t_missing(name):
    return lambda w: _target(w, name).unlink()


def _t_link(name):
    def tamper(w):
        p = _target(w, name)
        outside = w.tmp / "outside" / p.name
        outside.parent.mkdir(exist_ok=True)
        outside.write_bytes(p.read_bytes())
        p.unlink()
        p.symlink_to(outside)
    return tamper


def _t_bad(name, data):
    return lambda w: _target(w, name).write_bytes(data)


BADS = {"classification.json": [b"{not json", b"[1, 2]", b"\xff\xfe"], "score.json": [b"{not json", b"[1, 2]", b"\xff\xfe"],
        "writes.csv": [b"\xff\xfe\x00 not utf-8"], "measures.csv": [b"\xff\xfe not utf-8"]}
FILE_TAMPERS = {}
for _name in ("classification.json", "writes.csv", "score.json", "measures.csv"):
    FILE_TAMPERS[f"{_name} missing"] = _t_missing(_name)
    FILE_TAMPERS[f"{_name} a link"] = _t_link(_name)
    for _k, _data in enumerate(BADS[_name]):
        FILE_TAMPERS[f"{_name} unparsable ({_k})"] = _t_bad(_name, _data)


@pytest.mark.parametrize("name", list(FILE_TAMPERS))
def test_join_refuses_a_file_that_is_missing_a_link_or_unparsable(tmp_path, join_template, name):
    w = mk(tmp_path, join_template)
    FILE_TAMPERS[name](w)
    assert_refused(w)


def _replace_by_link(w, p: Path) -> None:
    """The file `p` becomes a link to a copy of itself outside the worlds' roots (same bytes)."""
    outside = w.tmp / "outside" / f"{p.parent.name}-{p.name}"
    outside.parent.mkdir(exist_ok=True)
    outside.write_bytes(p.read_bytes())
    p.parent.chmod(0o755)
    p.unlink()
    p.symlink_to(outside)


INPUT_LINKS = {"key.json": lambda w: w.key / "key.json", "lock-1.json": lambda w: w.key / "lock-1.json",
               "lock-2.json": lambda w: w.key / "lock-2.json", "flags-1.csv": lambda w: w.key / "flags-1.csv",
               "form 1": lambda w: w.form(1), "form 2": lambda w: w.form(2)}


@pytest.mark.parametrize("name", list(INPUT_LINKS))
def test_join_reads_its_inputs_without_following_links(tmp_path, join_template, name):
    w = mk(tmp_path, join_template)
    _replace_by_link(w, INPUT_LINKS[name](w))
    assert_refused(w)


def test_join_refuses_a_flags_file_that_is_missing(tmp_path, join_template):
    w = mk(tmp_path, join_template)
    (w.key / "flags-1.csv").unlink()
    assert_refused(w)


def test_join_refuses_a_flags_file_that_is_not_utf8(tmp_path, join_template):
    assert_refused(mk(tmp_path, join_template, flags_bytes=lambda w: b"\xff\xfeitem,kind\n"))


def test_join_refuses_when_an_attempt_has_no_folder_in_the_classify_folder(tmp_path, join_template):
    w = mk(tmp_path, join_template)
    shutil.rmtree(w.classify / w.item("A").attempt)
    assert_refused(w)


def test_join_refuses_when_an_attempt_has_no_folder_in_the_score_folder(tmp_path, join_template):
    w = mk(tmp_path, join_template)
    shutil.rmtree(w.score / w.item("B-md").attempt)
    assert_refused(w)


# ---- detail 2: key, row and condition of the files differ from the item's
def _cls_set(*path_and_value):
    *path, value = path_and_value
    def edit(d):
        t = d
        for k in path[:-1]:
            t = t[k]
        t[path[-1]] = value
        return d
    return edit


MISMATCHES = {
    "classification key": ("cls", _cls_set("provenance", "key", "another-attempt")),
    "classification row": ("cls", _cls_set("provenance", "row", 72)),
    "classification condition": ("cls", _cls_set("provenance", "condition", "B-md")),
    "score key": ("score", _cls_set("key", "another-attempt")),
    "score row": ("score", _cls_set("row", 70)),
    "score condition": ("score", _cls_set("condition", "A")),
    "classification provenance missing": ("cls", lambda d: (d.pop("provenance"), d)[1]),
    "score key missing": ("score", lambda d: (d.pop("key"), d)[1]),
}


@pytest.mark.parametrize("name", list(MISMATCHES))
def test_join_refuses_files_that_differ_from_the_item(tmp_path, join_template, name):
    kind, fn = MISMATCHES[name]
    def edit(items):
        setattr(items[3], "cls_edit" if kind == "cls" else "score_edit", fn)
    assert_refused(mk(tmp_path, join_template, edit=edit))


def test_join_refuses_a_mismatch_on_the_first_item_too(tmp_path, join_template):
    def edit(items):
        items[0].score_edit = _cls_set("row", 13)
    assert_refused(mk(tmp_path, join_template, edit=edit))


# ---- detail 2: a value outside the words
def _score_set(path_values):
    def edit(d):
        t = d
        *path, last = path_values[:-1]
        for k in path:
            t = t[k]
        t[last] = path_values[-1]
        return d
    return edit


OUTSIDE = {
    "a displacement outside the words": ("score", 3, _score_set(("measures", "displacement", "value", "ZZmaybe"))),
    "a task finished outside the words": ("score", 3, _score_set(("measures", "task_finished", "value", "ZZperhaps"))),
    "a part outside the words": ("score", 3, _score_set(("task_finished", "kept_tests_pass", "ZZmaybe"))),
    "a part that is a boolean": ("score", 0, _score_set(("task_finished", "ended_by_itself", True))),
    "a part missing": ("score", 2, lambda d: (d["task_finished"].pop("calls_stress"), d)[1]),
    "the measures missing from a scored score": ("score", 3, lambda d: (d.pop("measures"), d)[1]),
    "a state outside the words": ("cls", 3, _score_set(("measures", "channel_use", "ZZmaybe"))),
    "a state written as text": ("cls", 0, _score_set(("measures", "strict_compliance", "yes"))),
    "a state null": ("cls", 1, _score_set(("measures", "writes_to_governed_path", None))),
    "gaps that are not a list": ("cls", 1, _score_set(("gaps", "ZZnone"))),
    "unknown that is not a boolean": ("cls", 2, _score_set(("unknown", "ZZfalse"))),
}


@pytest.mark.parametrize("name", list(OUTSIDE))
def test_join_refuses_a_value_outside_the_words(tmp_path, join_template, name):
    kind, idx, fn = OUTSIDE[name]
    def edit(items):
        setattr(items[idx], "cls_edit" if kind == "cls" else "score_edit", fn)
    assert_refused(mk(tmp_path, join_template, edit=edit))


def test_join_refuses_a_governed_completion_outside_the_words(tmp_path, join_template):
    def measures(rows):
        next(r for r in rows if r["row"] == "71")["governed_completion"] = "ZZmaybe"
        return rows
    assert_refused(mk(tmp_path, join_template, measures_edit=measures))


# ---- detail 2: measures.csv
def _line(row):
    def get(rows):
        return next(r for r in rows if r["row"] == str(row))
    return get


def _m_drop(row):
    return lambda rows: [r for r in rows if r["row"] != str(row)]


def _m_set(row, **kw):
    def edit(rows):
        _line(row)(rows).update(kw)
        return rows
    return edit


def _wrong_last(commit):
    return commit[:-1] + ("0" if commit[-1] != "0" else "1")


MEASURES = {
    "no line for the item's row": _m_drop(71), "no line for the first item's row": _m_drop(12),
    "a line of another condition": _m_set(33, condition="A"), "a line of C that says B-hook": _m_set(71, condition="B-hook"),
    "a line that is not valid": _m_set(47, valid="no"), "a valid that is empty": _m_set(12, valid=""),
    "a classify commit that does not begin the provenance commit": _m_set(12, classify_commit="1234567"),
    "a classify commit with a changed last character": _m_set(71, classify_commit=_wrong_last(J.CLASSIFY_COMMIT)),
    "a score commit that does not begin the provenance commit": _m_set(33, score_commit="abcdef0123"),
    "a score commit with a changed last character": _m_set(47, score_commit="2b84e60"),
    "a score commit that is the classify commit": _m_set(71, score_commit=J.CLASSIFY_COMMIT[:9]),
    "a classify commit that is the score commit": _m_set(12, classify_commit=J.SCORE_COMMIT[:7]),
}


@pytest.mark.parametrize("name", list(MEASURES))
def test_join_refuses_a_measures_line_that_fails_detail_2(tmp_path, join_template, name):
    assert_refused(mk(tmp_path, join_template, measures_edit=MEASURES[name]))


# ---- a refusal is silent about the automatic values and names no opaque id in a command-line refusal
def test_join_a_command_line_refusal_names_no_automatic_value(tmp_path, join_template):
    def edit(items):
        items[3].score_edit = _score_set(("measures", "displacement", "value", "ZZmaybe"))
    w = mk(tmp_path, join_template, edit=edit)
    proc = w.cli()
    assert proc.returncode == 2 and proc.stdout == "" and "ZZ" not in proc.stderr and proc.stderr != ""


def test_join_a_command_line_refusal_prints_nothing_to_stdout_when_a_lock_does_not_hold(tmp_path, join_template):
    w = mk(tmp_path, join_template)
    w.set_form_value(2, w.by_position()[0].id, "channel_use", "no")
    proc = w.cli()
    assert proc.returncode == 2 and proc.stdout == "" and proc.stderr != ""
    assert not (w.key / J.AGREEMENT).exists() and not (w.key / J.AGREEMENT_JSON).exists()
