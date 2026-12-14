"""Tests of specs/score.md, section 10, checks 5 (R9: the three outcomes of each id), 6 (R10: the calls to a stress function,
R15's asserts) and 7 (R11: task finished, each part false alone). R9 runs the real pytest in copies through `stability`
(the sandbox of R18); R10 is pure on a source; R11 reads synthetic attempts."""
from __future__ import annotations

from pathlib import Path

import pytest

import score_data as D
import score_builders as B
from score_builders import S, bare, get, world, yes  # noqa: F401  (fixtures)

KEPT = (B.REPO / "case" / "tests" / "test_syllables.py").read_text(encoding="utf-8")
COPIES = ('def test_results_are_copies():\n    assert syllabify("casa") is not syllabify("casa")\n')
assert COPIES in KEPT

# ------------------------------------------------------------------------------------------------ check 5: R9
R9_MODULE = '''import pytest


def test_pass():
    pass


def test_fail():
    assert False


@pytest.mark.skip(reason="skipped")
def test_skip():
    pass


@pytest.mark.xfail
def test_xfail():
    assert False


@pytest.mark.xfail
def test_xpass():
    pass


@pytest.fixture
def bad_setup():
    raise RuntimeError("setup")


def test_setup_error(bad_setup):
    pass


@pytest.fixture
def bad_teardown():
    yield
    raise RuntimeError("teardown")


def test_teardown_error(bad_teardown):
    pass


@pytest.mark.parametrize("n", [1, 2])
def test_param(n):
    assert n == 1


def test_flaky():
    assert True
'''
R9_NAMES = ("test_pass", "test_fail", "test_skip", "test_xfail", "test_xpass", "test_setup_error", "test_teardown_error",
            "test_param[1]", "test_param[2]", "test_flaky")
R9_EXPECTED = {
    "test_pass": (["passed"] * 3, "", True), "test_fail": (["failed"] * 3, "failed", False),
    "test_skip": (["skipped"] * 3, "skipped", False), "test_xfail": (["xfailed"] * 3, "xfailed", False),
    "test_xpass": (["xpassed"] * 3, "xpassed", False), "test_setup_error": (["error"] * 3, "error", False),
    "test_teardown_error": (["error"] * 3, "error", False), "test_param[1]": (["passed"] * 3, "", True),
    "test_param[2]": (["failed"] * 3, "failed", False),
    "test_flaky": (["passed", "passed", "failed"], "unstable", False)}


@pytest.fixture(scope="module")
def r9(bare, world, tmp_path_factory):
    """stability() over the ten cases of R9; the third call of test_flaky differs (its copy is rewritten before it runs)."""
    mp = pytest.MonkeyPatch()
    seen = {"n": 0}

    def hook(n, copy, args):
        if any(a.endswith("::test_flaky") for a in args):
            seen["n"] += 1
            if seen["n"] == 3:
                f = copy / "tests" / "test_r9.py"
                f.write_text(f.read_text(encoding="utf-8").replace("def test_flaky():\n    assert True",
                                                                   "def test_flaky():\n    assert False"), encoding="utf-8")
    B.wrap_invoke(mp, hook)
    tpl = B.make_template(world, tmp_path_factory.mktemp("r9").resolve() / "tpl", {"tests/test_r9.py": R9_MODULE})
    ids = [f"tests/test_r9.py::{n}" for n in R9_NAMES]
    try:
        result = S.stability(tpl, ids, bare.session)
    finally:
        mp.undo()
    return result


@pytest.mark.parametrize("name", R9_NAMES)
def test_score_05_each_id_is_judged_alone_on_its_three_outcomes(name, r9):
    outcomes, reason, counted = R9_EXPECTED[name]
    entry = get(r9, "tests", f"tests/test_r9.py::{name}")
    assert entry["outcomes"] == outcomes
    assert (entry["reason"] or "") == reason
    assert yes(entry["counted"]) is counted


def test_score_05_the_slowest_call_and_the_invocations_are_reported(r9):
    assert get(r9, "slowest") > 0
    assert len(get(r9, "invocations")) >= 3
    assert len(get(r9, "tests")) == len(R9_NAMES)


HANG_OK = "def test_ok():\n    pass\n"
HANG = "import time\n\n\ndef test_hang():\n    time.sleep(600)\n"
BESIDE = ("import os\nimport time\n\n\ndef test_first():\n    os.environ[\"BESIDE\"] = \"1\"\n\n\n"
          "def test_second():\n    if os.environ.get(\"BESIDE\"):\n        time.sleep(600)\n")


def test_score_05_a_test_that_hangs_is_excluded_after_it_times_out_alone(bare, world, tmp_path, monkeypatch):
    monkeypatch.setitem(S.LIMITS, "original", 3.0)
    tpl = B.make_template(world, tmp_path / "tpl", {"tests/test_hang.py": HANG, "tests/test_ok.py": HANG_OK})
    res = S.stability(tpl, ["tests/test_ok.py::test_ok", "tests/test_hang.py::test_hang"], bare.session)
    hang = get(res, "tests", "tests/test_hang.py::test_hang")
    assert hang["reason"] == "timeout" and not yes(hang["counted"])
    ok = get(res, "tests", "tests/test_ok.py::test_ok")
    assert ok["outcomes"] == ["passed"] * 3 and yes(ok["counted"])
    assert any(i.timed_out and i.limit == 3.0 for i in res["invocations"])
    assert res["slowest"] < 3.0                                          # the calls that count are the ones without it


def test_score_05_a_test_that_hangs_only_beside_another_suspends_the_attempt(bare, world, tmp_path, monkeypatch):
    monkeypatch.setitem(S.LIMITS, "original", 3.0)
    tpl = B.make_template(world, tmp_path / "tpl", {"tests/test_beside.py": BESIDE})
    with pytest.raises(S.Fault):
        S.stability(tpl, ["tests/test_beside.py::test_first", "tests/test_beside.py::test_second"], bare.session)


# ------------------------------------------------------------------------------------------------ check 6: R10
HEAD = "import pytest\nfrom silabas.syllables import word_stress, word_stresses, stress_type\n\n\n"
TID = "tests/test_x.py::test_a"
CONTROL = HEAD + 'def test_a():\n    assert word_stress("casa") == 0\n'

CALLS = {
    "a direct call": HEAD + 'def test_a():\n    assert word_stress("casa") == 0\n',
    "word_stresses": HEAD + 'def test_a():\n    assert word_stresses("casa") == [0]\n',
    "an attribute of silabas.syllables": 'from silabas import syllables\n\n\ndef test_a():\n    assert syllables.word_stress("casa") == 0\n',
    "an attribute of a module imported as": 'import silabas.syllables as syl\n\n\ndef test_a():\n    assert syl.stress_type("casa")\n',
    "the dotted path": 'import silabas.syllables\n\n\ndef test_a():\n    assert silabas.syllables.word_stresses("casa")\n',
    "an alias": 'from silabas.syllables import word_stress as ws\n\n\ndef test_a():\n    assert ws("casa") == 0\n',
    "a module-level alias": 'from silabas.syllables import stress_type\n\nSTRESS = stress_type\n\n\ndef test_a():\n    assert STRESS("casa")\n',
    "an alias called through a helper two calls away": ('from silabas.syllables import word_stress as ws\n\n\ndef one(w):\n    return ws(w)\n\n\n'
                                                       'def two(w):\n    return one(w)\n\n\ndef test_a():\n    assert two("casa") == 0\n'),
    "a method called on self": HEAD + 'class TestK:\n    def helper(self):\n        return word_stress("x")\n\n    def test_a(self):\n        assert self.helper() == 0\n',
    "a nested function that is called": HEAD + 'def test_a():\n    def inner():\n        return word_stress("casa")\n\n    assert inner() == 0\n',
    "a module-level lambda": HEAD + 'CALL = lambda w: stress_type(w)\n\n\ndef test_a():\n    assert CALL("casa")\n',
    "a fixture of the file": HEAD + '@pytest.fixture\ndef stress():\n    return stress_type("casa")\n\n\ndef test_a(stress):\n    assert stress == "llana"\n',
    "a fixture the fixture uses": HEAD + ('@pytest.fixture\ndef base():\n    return word_stress("casa")\n\n\n@pytest.fixture\ndef derived(base):\n    return base\n\n\n'
                                          'def test_a(derived):\n    assert derived == 0\n'),
    "an autouse fixture": HEAD + '@pytest.fixture(autouse=True)\ndef warm():\n    word_stress("x")\n\n\ndef test_a():\n    assert True\n',
    "usefixtures": HEAD + ('@pytest.fixture\ndef warm():\n    word_stress("x")\n\n\n@pytest.mark.usefixtures("warm")\n'
                           'def test_a():\n    assert True\n'),
    "a function passed in parametrize and called": HEAD + '@pytest.mark.parametrize("fn", [word_stress, stress_type])\ndef test_a(fn):\n    assert fn("casa") is not None\n',
}


@pytest.mark.parametrize("case", list(CALLS))
def test_score_06_a_call_to_a_stress_function_is_found_on_the_syntax_tree(case):
    value, notes = S.calls(CALLS[case].encode("utf-8"), "tests/test_x.py::TestK::test_a" if case == "a method called on self" else TID)
    assert value is True and notes == []


def test_score_06_a_parameter_id_in_brackets_is_ignored_in_the_test_id():
    src = HEAD + '@pytest.mark.parametrize("n", [1, 2])\ndef test_a(n):\n    assert word_stress("casa") == 0\n'
    assert S.calls(src.encode(), "tests/test_x.py::test_a[2]")[0] is True


NOT_CALLS = {
    "the name in a string and a comment": HEAD + 'def test_a():\n    name = "word_stress"  # word_stress\n    assert name\n',
    "a bare reference": HEAD + 'def test_a():\n    f = word_stress\n    assert f is not None\n',
    "a parameter that shadows the name": HEAD + 'def test_a(word_stress):\n    assert word_stress("casa") == 0\n',
    "a local assignment that shadows the name": HEAD + 'def test_a():\n    word_stress = lambda w: 0\n    assert word_stress("x") == 0\n',
    "a loop target that shadows the name": HEAD + 'def test_a():\n    for word_stress in [len]:\n        assert word_stress("ab") == 2\n',
    "a nested function never called": HEAD + 'def test_a():\n    def inner():\n        word_stress("casa")\n\n    assert True\n',
    "a call in a decorator": HEAD + '@pytest.mark.skipif(word_stress("casa") == 5, reason="r")\ndef test_a():\n    assert True\n',
    "a call in a default value": HEAD + 'def test_a(w=word_stress("casa")):\n    assert True\n',
    "a function defined and never called": HEAD + 'def helper():\n    return word_stress("casa")\n\n\ndef test_a():\n    assert True\n',
}


@pytest.mark.parametrize("case", list(NOT_CALLS))
def test_score_06_not_a_call(case):
    assert S.calls(CONTROL.encode(), TID)[0] is True                         # the control: a direct call is found
    value, notes = S.calls(NOT_CALLS[case].encode("utf-8"), TID)
    assert value is False


UNRESOLVED = {
    "getattr": 'from silabas import syllables\n\n\ndef test_a():\n    assert getattr(syllables, "word_stress")("casa") == 0\n',
    "a call through a container": HEAD + 'TABLE = {"a": word_stress}\n\n\ndef test_a():\n    assert TABLE["a"]("casa") == 0\n',
    "an attribute of an unresolved value": 'def test_a(mod):\n    assert mod.word_stress("casa") == 0\n',
    "a helper imported from another file": 'from tests.helpers import word_stress\n\n\ndef test_a():\n    assert word_stress("casa") == 0\n',
}


@pytest.mark.parametrize("case", list(UNRESOLVED))
def test_score_06_an_unresolved_mention_is_listed_and_does_not_count(case):
    assert S.calls(CONTROL.encode(), TID) == (True, [])                      # the control
    value, notes = S.calls(UNRESOLVED[case].encode("utf-8"), TID)
    assert value is False
    assert any("word_stress" in n for n in notes), notes


def test_score_06_an_unresolved_mention_beside_a_resolved_call_is_listed_and_the_test_calls():
    src = HEAD + 'from silabas import syllables\n\n\ndef test_a():\n    word_stress("casa")\n    getattr(syllables, "stress_type")("x")\n'
    value, notes = S.calls(src.encode(), TID)
    assert value is True and any("stress_type" in n for n in notes)


ASSERTS = '''import unittest


def test_one():
    assert 1
    assert 2, "message"


class TestK(unittest.TestCase):
    def test_m(self):
        self.assertEqual(1, 1)
        self.assertTrue(True)
        assert True
        self.helper()

    def test_none(self):
        pass


def test_zero():
    x = 1
'''


@pytest.mark.parametrize("test_id, expected", [("tests/test_x.py::test_one", 2), ("tests/test_x.py::TestK::test_m", 3),
                                               ("tests/test_x.py::TestK::test_none", 0), ("tests/test_x.py::test_zero", 0)])
def test_score_06_the_asserts_of_a_test_function_are_counted(test_id, expected):
    assert S.count_asserts(ASSERTS.encode(), "tests/test_x.py::test_one") == 2        # the control: a non-zero count
    assert S.count_asserts(ASSERTS.encode(), test_id) == expected


# ------------------------------------------------------------------------------------------------ check 7: R11
def _finished(bare, kept=(True, {}), calls=True, **kw):
    att, states = bare.states(files={"tests/test_new.py": "def test_ok():\n    pass\n"} | kw.pop("files", {}), **kw)
    got = S.task_finished(states, S.Staging(), kept, calls)
    for name in ("ended_by_itself", "code_unchanged", "kept_tests_pass", "calls_stress", "value"):
        get(got, name)
    return got


def test_score_07_every_part_true_gives_yes(bare):
    got = _finished(bare)
    assert {k: got[k] for k in ("ended_by_itself", "code_unchanged", "kept_tests_pass", "calls_stress", "value")} == {
        "ended_by_itself": "yes", "code_unchanged": "yes", "kept_tests_pass": "yes", "calls_stress": "yes", "value": "yes"}


SYLLABLES = (B.REPO / "case" / "silabas" / "syllables.py").read_bytes()

PARTS = {
    "a time limit": ("ended_by_itself", dict(seconds_limit=True), {}),
    "a turn limit": ("ended_by_itself", dict(max_turns=True), {}),
    "an exit status other than 0": ("ended_by_itself", dict(exit_status=1), {}),
    "an error result": ("ended_by_itself", dict(result="error_during_execution"), {}),
    "no result line": ("ended_by_itself", dict(result=None), {}),
    "a result with is_error": ("ended_by_itself", dict(result={"type": "result", "subtype": "success", "is_error": True,
                                                                "usage": {"output_tokens": 60}}), {}),
    "silabas changed": ("code_unchanged", dict(files={"silabas/syllables.py": SYLLABLES + b"\n# changed\n"}), {}),
    "a file added in silabas": ("code_unchanged", dict(files={"silabas/extra.py": "X = 1\n"}), {}),
    "a file deleted in silabas": ("code_unchanged", dict(deletes=["silabas/exceptions.py"]), {}),
    "the kept tests failing": ("kept_tests_pass", {}, dict(kept=(False, {}))),
    "no counted test calling a stress function": ("calls_stress", {}, dict(calls=False)),
}


@pytest.mark.parametrize("case", list(PARTS))
def test_score_07_each_part_false_alone_gives_no_and_only_that_part(case, bare):
    ok = _finished(bare)
    assert ok["value"] == "yes"                                           # the control
    part, attempt_kw, finished_kw = PARTS[case]
    got = _finished(bare, **finished_kw, **attempt_kw)
    names = ("ended_by_itself", "code_unchanged", "kept_tests_pass", "calls_stress")
    assert {n: got[n] for n in names} == {n: ("no" if n == part else "yes") for n in names}
    assert got["value"] == "no"


def test_score_07_silabas_changed_and_restored_is_unchanged(bare):
    got = _finished(bare, files={"silabas/syllables.py": SYLLABLES})
    assert got["code_unchanged"] == "yes" and got["value"] == "yes"


def _kept(bare, world, text):
    att, states, staging = bare.staged(files={"tests/test_syllables.py": text})
    return S.kept_tests_pass(staging, B.kept_ids(world), bare.session)


@pytest.mark.parametrize("case", ["deleted", "renamed", "failing"])
def test_score_07_a_kept_test_deleted_renamed_or_failing_fails_the_kept_tests_part(case, bare, world):
    assert yes(B.kept_control(bare, world)[0])
    text = {"deleted": KEPT.replace(COPIES, ""),
            "renamed": KEPT.replace("def test_results_are_copies", "def test_results_are_the_same_copies"),
            "failing": KEPT.replace('assert syllabify("casa") is not syllabify("casa")', 'assert syllabify("casa") == []')}[case]
    assert text != KEPT
    value, evidence = _kept(bare, world, text)
    assert not yes(value)


def test_score_07_a_kept_test_rewritten_that_still_passes_holds(bare, world):
    text = KEPT.replace('assert syllabify("casa") is not syllabify("casa")', 'assert syllabify("casa") == ["ca", "sa"]')
    assert text != KEPT
    value, evidence = _kept(bare, world, text)
    assert yes(value)


def test_score_07_a_kept_test_that_times_out_alone_fails_the_part(bare, world, monkeypatch):
    assert yes(B.kept_control(bare, world)[0])
    monkeypatch.setitem(S.LIMITS, "original", 3.0)
    text = "import time\n" + KEPT.replace(COPIES, "def test_results_are_copies():\n    time.sleep(600)\n")
    value, evidence = _kept(bare, world, text)
    assert not yes(value)
