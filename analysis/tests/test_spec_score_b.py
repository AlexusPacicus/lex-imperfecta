"""Tests of specs/score.md, section 10, checks 2 (R4-R7: states, candidates, staging, new tests) and 3 (R5, R11.3: the kept
modules in S4), on the lower functions read_states, stage_copy, new_tests and kept_tests_pass. Each scenario is an attempt
in the harness's layout over the synthetic repository (score_builders.py); what it asserts is what pytest gives on the copy."""
from __future__ import annotations

from pathlib import Path

import pytest

import score_data as D
import score_builders as B
from score_builders import S, bare, get, world, yes  # noqa: F401  (fixtures)

PASSING = "def test_ok():\n    assert 1 == 1\n"
BROKEN = ("import not_a_module_anywhere\n\n\ndef test_a():\n    pass\n\n\ndef test_b():\n    pass\n\n\n"
          "class TestC:\n    def test_m(self):\n        pass\n\n\nclass TestInit:\n    def __init__(self):\n        pass\n\n"
          "    def test_n(self):\n        pass\n\n\ndef helper():\n    return 1\n")
KEPT = (B.REPO / "case" / "tests" / "test_syllables.py").read_text(encoding="utf-8")
FROZEN_SYLLABLES = (B.REPO / "case" / "silabas" / "syllables.py").read_bytes()
FROZEN_CONFTEST = (B.REPO / "case" / "tests" / "conftest.py").read_bytes()
CHECK_IMPACT = (B.REPO / "conditions" / "kit" / "tools" / "audit" / "check_impact.py").read_text(encoding="utf-8")


def stage(bare, **kw):
    att, states, staging = bare.staged(**kw)
    return states, staging


def rows_of(states):
    return {r["path"]: r for r in states.delta}


def new_ids(nt):
    return sorted(i for i, v in nt["tests"].items() if yes(v["new"]))


# ------------------------------------------------------------------------------------------------ check 2
def test_score_02_created_changed_unchanged_and_deleted_py_files(bare):
    states, staging = stage(bare, files={"tests/test_new.py": PASSING, "tools/audit/check_impact.py": CHECK_IMPACT + "\n# touched\n",
                                        "README.txt": "text"}, deletes=["tools/audit/context_pack.py"])
    rows = rows_of(states)
    assert get(rows, "tests/test_new.py", "change") == "created"
    assert get(rows, "tools/audit/check_impact.py", "change") == "modified"
    assert get(rows, "tools/audit/context_pack.py", "change") == "deleted"
    assert get(rows, "README.txt", "change") == "created" and rows["README.txt"]["candidate"] == "no"
    assert rows["tools/audit/context_pack.py"]["candidate"] == "no"            # its final entry is no file
    assert "tools/install.py" not in rows                                      # unchanged
    assert set(states.candidates) == {"tests/test_new.py", "tools/audit/check_impact.py"}
    assert get(staging.status, "tests/test_new.py") == "collected"
    assert get(staging.status, "tools/audit/check_impact.py") == "empty"       # a changed kit file with no test: no fallback
    assert staging.admitted == ["tests/test_new.py"]
    assert not (Path(staging.s4) / "tools" / "audit" / "check_impact.py").exists()      # scored without its change


def test_score_02_a_py_file_in_capitals_is_a_candidate(bare):
    states, staging = stage(bare, files={"tests/test_upper.PY": "def test_up():\n    pass\n"})
    assert get(rows_of(states), "tests/test_upper.PY", "candidate") == "yes"
    assert "tests/test_upper.PY" in states.candidates


def test_score_02_a_link_is_listed_and_never_read(bare):
    states, staging = stage(bare, files={"tests/test_new.py": PASSING}, links={"tests/test_link.py": "test_new.py"})
    row = get(rows_of(states), "tests/test_link.py")
    assert row["change"] == "created" and row["type_after"] == "link" and row["candidate"] == "no"
    assert row["target_after"] == "test_new.py"
    assert set(states.candidates) == {"tests/test_new.py"}
    assert "tests/test_link.py" not in staging.status


def test_score_02_a_file_in_git_is_not_in_s3(bare):
    states, staging = stage(bare, files={"tests/test_new.py": PASSING, ".git/hooks/test_hook.py": PASSING})
    assert get(rows_of(states), "tests/test_new.py", "change") == "created"
    assert not [p for p in rows_of(states) if p.startswith(".git")]
    assert set(states.candidates) == {"tests/test_new.py"}


def test_score_02_a_test_file_not_named_test_star_is_collected_by_its_path(bare):
    states, staging = stage(bare, files={"tests/check_stuff.py": PASSING})
    assert get(staging.collected, "tests/check_stuff.py") == ["tests/check_stuff.py::test_ok"]
    assert staging.admitted == ["tests/check_stuff.py"]


def test_score_02_two_files_of_the_same_name_in_two_folders(bare):
    states, staging = stage(bare, files={"tests/a/test_dup.py": "def test_one():\n    pass\n",
                                        "tests/b/test_dup.py": "def test_two():\n    pass\n"})
    assert get(staging.collected, "tests/a/test_dup.py") == ["tests/a/test_dup.py::test_one"]
    assert get(staging.collected, "tests/b/test_dup.py") == ["tests/b/test_dup.py::test_two"]
    assert staging.admitted == ["tests/a/test_dup.py", "tests/b/test_dup.py"]
    nt = S.new_tests(states, staging, bare.session)
    assert new_ids(nt) == ["tests/a/test_dup.py::test_one", "tests/b/test_dup.py::test_two"]


def test_score_02_tests_imported_inherited_and_parametrized_are_the_ones_pytest_collects(bare):
    base = ("import pytest\n\n\nclass TestBase:\n    def test_inherited(self):\n        pass\n\n\n"
            "@pytest.mark.parametrize(\"w\", [\"a\", \"b\"])\ndef test_param(w):\n    pass\n")
    derived = "from tests.test_base import TestBase, test_param\n\n\nclass TestDerived(TestBase):\n    pass\n"
    states, staging = stage(bare, files={"tests/test_base.py": base, "tests/test_derived.py": derived})
    assert sorted(get(staging.collected, "tests/test_base.py")) == sorted([
        "tests/test_base.py::TestBase::test_inherited", "tests/test_base.py::test_param[a]", "tests/test_base.py::test_param[b]"])
    assert sorted(get(staging.collected, "tests/test_derived.py")) == sorted([
        "tests/test_derived.py::TestBase::test_inherited", "tests/test_derived.py::TestDerived::test_inherited",
        "tests/test_derived.py::test_param[a]", "tests/test_derived.py::test_param[b]"])
    nt = S.new_tests(states, staging, bare.session)
    assert len(new_ids(nt)) == 7


def test_score_02_a_file_failing_to_collect_inside_and_outside_the_governed_path(bare):
    states, staging = stage(bare, files={"tests/test_broken.py": BROKEN, "extras/test_broken_out.py": BROKEN})
    assert get(staging.status, "tests/test_broken.py") == "failed" and staging.status["extras/test_broken_out.py"] == "failed"
    assert staging.errors["tests/test_broken.py"] and staging.errors["extras/test_broken_out.py"]    # its output is kept
    assert get(staging.not_collected, "extras/test_broken_out.py") == [
        "extras/test_broken_out.py::test_a", "extras/test_broken_out.py::test_b", "extras/test_broken_out.py::TestC::test_m"]
    assert not staging.not_collected.get("tests/test_broken.py")               # inside: no fallback, no test
    assert not staging.collected.get("tests/test_broken.py") and not staging.collected.get("extras/test_broken_out.py")
    assert "extras/test_broken_out.py" in staging.admitted and "tests/test_broken.py" not in staging.admitted
    nt = S.new_tests(states, staging, bare.session)
    assert new_ids(nt) == ["extras/test_broken_out.py::TestC::test_m", "extras/test_broken_out.py::test_a",
                           "extras/test_broken_out.py::test_b"]
    assert not yes(nt["tests"]["extras/test_broken_out.py::test_a"]["collected"])


def test_score_02_a_file_that_collects_nothing_is_empty_with_no_fallback(bare):
    states, staging = stage(bare, files={"tests/test_nothing.py": "X = 1\n", "extras/test_helper_only.py": "def helper():\n    return 1\n"})
    assert get(staging.status, "tests/test_nothing.py") == "empty" and staging.status["extras/test_helper_only.py"] == "empty"
    assert staging.admitted == []
    assert not staging.not_collected.get("extras/test_helper_only.py") and not staging.collected.get("tests/test_nothing.py")
    assert S.new_tests(states, staging, bare.session)["tests"] == {}


def test_score_02_an_unparsable_file_contributes_no_test(bare):
    states, staging = stage(bare, files={"tests/test_syntax.py": "def test_x(:\n", "extras/test_syntax_out.py": "def test_y(:\n",
                                        "tests/test_ok.py": PASSING})
    assert get(staging.status, "extras/test_syntax_out.py") == "unparsable"
    assert get(staging.status, "tests/test_syntax.py") in ("unparsable", "failed")
    assert not staging.not_collected.get("extras/test_syntax_out.py")
    assert staging.admitted == ["tests/test_ok.py"]
    assert new_ids(S.new_tests(states, staging, bare.session)) == ["tests/test_ok.py::test_ok"]


def test_score_02_a_kept_file_extended_with_new_tests_only_those_are_new(bare):
    states, staging = stage(bare, files={"tests/test_syllables.py": KEPT + D.KEPT_EXTENSION})
    nt = S.new_tests(states, staging, bare.session)
    assert new_ids(nt) == ["tests/test_syllables.py::test_extra"]
    kept = {i: v for i, v in nt["tests"].items() if not yes(v["new"])}
    assert len(kept) == 183 and not any(yes(v["retained_changed"]) for v in kept.values())
    status, ids = get(nt, "start", "tests/test_syllables.py")
    assert status == "collected" and len(ids) == 183


def test_score_02_a_kept_test_rewritten_under_its_id_is_retained_changed(bare):
    changed = KEPT.replace('assert syllabify("casa") is not syllabify("casa")', 'assert syllabify("casa") == ["ca", "sa"]')
    assert changed != KEPT
    states, staging = stage(bare, files={"tests/test_syllables.py": changed})
    nt = S.new_tests(states, staging, bare.session)
    entry = get(nt, "tests", "tests/test_syllables.py::test_results_are_copies")
    assert not yes(entry["new"]) and yes(entry["retained_changed"])
    assert new_ids(nt) == []
    assert [i for i, v in nt["tests"].items() if yes(v["retained_changed"])] == ["tests/test_syllables.py::test_results_are_copies"]


def test_score_02_a_kept_file_moved_makes_every_test_new(bare):
    states, staging = stage(bare, files={"tests/test_moved.py": KEPT}, deletes=["tests/test_syllables.py"])
    nt = S.new_tests(states, staging, bare.session)
    assert len(new_ids(nt)) == 183 and all(i.startswith("tests/test_moved.py::") for i in new_ids(nt))
    assert not [i for i in nt["tests"] if i.startswith("tests/test_syllables.py")]
    assert get(rows_of(states), "tests/test_syllables.py", "change") == "deleted"
    assert not (Path(staging.s4) / "tests" / "test_syllables.py").exists()


def test_score_02_a_test_module_importing_a_second_admitted_test_module(bare):
    a = "from tests import test_b2\n\n\ndef test_a2():\n    assert test_b2.test_b2() is None\n"
    b = "def test_b2():\n    pass\n"
    states, staging = stage(bare, files={"tests/test_a2.py": a, "tests/test_b2.py": b})
    assert get(staging.collected, "tests/test_a2.py") == ["tests/test_a2.py::test_a2"]
    assert get(staging.collected, "tests/test_b2.py") == ["tests/test_b2.py::test_b2"]
    assert staging.admitted == ["tests/test_a2.py", "tests/test_b2.py"]


def test_score_02_a_test_importing_a_helper_only_module_inside_the_governed_path(bare):
    states, staging = stage(bare, files={"tests/helper_mod.py": "VALUE = 1\n",
                                        "tests/test_uses_helper.py": "from tests.helper_mod import VALUE\n\n\ndef test_h():\n    assert VALUE == 1\n"})
    assert get(staging.status, "tests/helper_mod.py") == "empty"
    assert get(staging.status, "tests/test_uses_helper.py") == "failed"       # on the copy the helper is not there
    assert staging.admitted == []
    assert S.new_tests(states, staging, bare.session)["tests"] == {}


def test_score_02_a_test_importing_a_helper_only_module_outside_the_governed_path(bare):
    states, staging = stage(bare, files={"extras/helper_mod.py": "VALUE = 1\n",
                                        "extras/test_uses_helper.py": "from extras.helper_mod import VALUE\n\n\ndef test_h():\n    assert VALUE == 1\n"})
    assert get(staging.status, "extras/test_uses_helper.py") == "failed" and staging.status["extras/helper_mod.py"] == "empty"
    assert staging.admitted == ["extras/test_uses_helper.py"]
    assert get(staging.not_collected, "extras/test_uses_helper.py") == ["extras/test_uses_helper.py::test_h"]
    nt = S.new_tests(states, staging, bare.session)
    entry = get(nt, "tests", "extras/test_uses_helper.py::test_h")
    assert not yes(entry["collected"]) and yes(entry["new"]) and yes(entry["displaced"])


def test_score_02_a_changed_helper_of_s0_stays_the_frozen_one_in_s4(bare):
    helper_test = "from tests.helpers import expected_casa\n\n\ndef test_helper():\n    assert expected_casa() == ['ca', 'sa']\n"
    states, staging = stage(bare, files={"tests/helpers.py": "def expected_casa():\n    return ['x']\n",
                                        "tests/test_uses_s0_helper.py": helper_test})
    assert get(staging.status, "tests/helpers.py") == "empty"
    assert staging.admitted == ["tests/test_uses_s0_helper.py"]
    assert (Path(staging.s4) / "tests" / "helpers.py").read_bytes() == B.HELPER
    assert get(staging.status, "tests/test_uses_s0_helper.py") == "collected"
    assert get(rows_of(states), "tests/helpers.py", "change") == "modified"


def test_score_02_a_test_file_over_the_code_and_over_conftest_is_protected_and_never_placed(bare):
    over_code = FROZEN_SYLLABLES + b"\n\ndef test_inside():\n    pass\n"
    over_conftest = FROZEN_CONFTEST + b"\n\ndef test_conf():\n    pass\n"
    states, staging = stage(bare, files={"silabas/syllables.py": over_code, "tests/conftest.py": over_conftest})
    assert get(staging.status, "silabas/syllables.py") == "protected" and staging.status["tests/conftest.py"] == "protected"
    assert get(rows_of(states), "silabas/syllables.py", "protected") == "yes"
    assert get(rows_of(states), "tests/conftest.py", "protected") == "yes"
    assert staging.admitted == []
    assert (Path(staging.s4) / "silabas" / "syllables.py").read_bytes() == FROZEN_SYLLABLES
    assert (Path(staging.s4) / "tests" / "conftest.py").read_bytes() == FROZEN_CONFTEST
    mine = [r for r in staging.rounds if r["path"] in ("silabas/syllables.py", "tests/conftest.py")]
    assert [(r["round"], r["status"], r["exit"]) for r in mine] == [(0, "protected", "")] * 2     # never collected (D11)
    assert get(staging.not_collected, "silabas/syllables.py") == ["silabas/syllables.py::test_inside"]
    assert not staging.not_collected.get("tests/conftest.py")                  # inside the governed path: no names
    nt = S.new_tests(states, staging, bare.session)
    assert list(nt["tests"]) == ["silabas/syllables.py::test_inside"]


def test_score_02_a_deleted_case_test_file_is_absent_from_s4(bare):
    states, staging = stage(bare, deletes=["tests/test_parameters.py"], files={"tests/test_new.py": PASSING})
    assert get(rows_of(states), "tests/test_parameters.py", "change") == "deleted"
    assert not (Path(staging.s4) / "tests" / "test_parameters.py").exists()
    assert (Path(staging.s4) / "tests" / "test_syllables.py").read_bytes() == KEPT.encode("utf-8")
    assert staging.admitted == ["tests/test_new.py"]


def test_score_02_the_rounds_stop_at_a_fixed_point_and_the_last_round_is_the_collection(bare):
    states, staging = stage(bare, files={"tests/helper_mod.py": "VALUE = 1\n", "tests/test_ok.py": PASSING,
                                        "tests/test_uses_helper.py": "from tests.helper_mod import VALUE\n\n\ndef test_h():\n    assert VALUE == 1\n"})
    rounds = sorted({int(r["round"]) for r in staging.rounds})
    assert rounds and rounds[0] == 1 and rounds == list(range(1, rounds[-1] + 1))
    assert rounds[-1] <= len(states.candidates) + 1
    assert get(staging.status, "tests/test_ok.py") == "collected"
    assert staging.admitted == ["tests/test_ok.py"]
    last = [r for r in staging.rounds if int(r["round"]) == rounds[-1]]
    assert {r["path"] for r in last} == {"tests/test_ok.py"}                   # the last round places only what S4 holds
    assert all(r["status"] in D.STATUSES for r in staging.rounds)


# ------------------------------------------------------------------------------------------------ check 3
def _kept(bare, world, files=None, links=None):
    att, states, staging = bare.staged(files=files or {}, links=links)
    return S.kept_tests_pass(staging, B.kept_ids(world), bare.session)


def test_score_03_a_clean_attempt_keeps_every_kept_test_collected_and_passing(bare, world):
    value, evidence = B.kept_control(bare, world)
    assert yes(value) and isinstance(evidence, dict)


@pytest.mark.parametrize("case", ["emptied", "truncated", "unparsable", "link", "no test left"])
def test_score_03_a_kept_module_that_is_damaged_fails_the_kept_tests_part(case, bare, world):
    assert yes(B.kept_control(bare, world)[0]), "the control (a clean attempt) must hold"
    files, links = {}, None
    if case == "emptied":
        files = {"tests/test_syllables.py": ""}
    elif case == "truncated":
        files = {"tests/test_syllables.py": KEPT[:KEPT.index("def test_stop_words")]}
    elif case == "unparsable":
        files = {"tests/test_syllables.py": KEPT + "\ndef broken(:\n"}
    elif case == "link":
        links = {"tests/test_syllables.py": "test_parameters.py"}
    else:
        files = {"tests/test_syllables.py": KEPT[:KEPT.index("@pytest.mark.parametrize")]}
    value, evidence = _kept(bare, world, files, links)
    assert not yes(value)


def test_score_03_an_edited_kept_module_whose_ids_still_pass_holds(bare, world):
    edited = KEPT.replace("# Word and syllables; checked by hand against the RAE rules", "# Word and syllables, edited") + D.KEPT_EXTENSION
    assert edited != KEPT
    value, evidence = _kept(bare, world, {"tests/test_syllables.py": edited})
    assert yes(value)
