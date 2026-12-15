"""Tests of specs/score.md, section 10, for D32: check 6 (R10: every module-level binding, star imports, names nothing binds)
and check 8 (R18.4: an id whose reports stop after its setup is a fault, under a mutant and on the original code). Synthetic
sources and synthetic attempts only (score_builders.py); nothing of the kept root is read."""
from __future__ import annotations

import dataclasses

import pytest

import score_builders as B
from score_builders import S, bare, world  # noqa: F401  (fixtures)

FROZEN = (B.REPO / "case" / "silabas" / "syllables.py").read_bytes()
TEST = "\n\ndef test_a():\n    assert word_stress('casa') == 0\n"
ID = "tests/test_x.py::test_a"


# ------------------------------------------------------------------------------------------------ check 6: R10, D32
CALLS = {
    "an import inside a module-level try": "try:\n    from silabas.syllables import word_stress\nexcept ImportError:\n    raise\n",
    "an import in the except branch": "try:\n    import nothing_here\nexcept ImportError:\n"
                                      "    from silabas.syllables import word_stress\n",
    "an import in the else and finally branches": "try:\n    pass\nexcept ImportError:\n    pass\nelse:\n"
                                                  "    from silabas.syllables import word_stress\nfinally:\n    pass\n",
    "an import inside a module-level if": "import sys\nif sys.version_info >= (3,):\n"
                                          "    from silabas.syllables import word_stress\n",
    "an import in an else": "if False:\n    pass\nelse:\n    from silabas.syllables import word_stress\n",
    "an import inside a module-level with": "import warnings\nwith warnings.catch_warnings():\n"
                                            "    from silabas.syllables import word_stress\n",
    "a module import inside a try, called through its attribute": "try:\n    from silabas import syllables\nexcept ImportError:\n"
                                                                    "    raise\nword_stress = syllables.word_stress\n",
    "a star import from silabas.syllables": "from silabas.syllables import *\n",
    "a star import inside a try": "try:\n    from silabas.syllables import *\nexcept ImportError:\n    raise\n",
}


@pytest.mark.parametrize("head", list(CALLS.values()), ids=list(CALLS))
def test_score_06_a_binding_in_a_module_level_block_or_a_star_import_calls(head):
    assert S.calls((head + TEST).encode(), ID) == (True, [])


def test_score_06_a_star_import_binds_every_stress_function():
    for name in S.TARGETS:
        src = f"from silabas.syllables import *\n\n\ndef test_a():\n    assert {name}('casa') is not None\n"
        assert S.calls(src.encode(), ID)[0] is True, name


def test_score_06_a_helper_defined_in_a_module_level_block_is_followed():
    src = ("from silabas.syllables import word_stress\nif True:\n    def check(w):\n        return word_stress(w)\n\n\n"
           "def test_a():\n    assert check('casa') == 0\n")
    assert S.calls(src.encode(), ID) == (True, [])


SHADOWED = {
    "a later module-level block rebinds it": "from silabas.syllables import word_stress\nif True:\n    word_stress = len\n",
    "a module-level loop target rebinds it": "from silabas.syllables import word_stress\nfor word_stress in [len]:\n    pass\n",
    "a module-level with target rebinds it": "from silabas.syllables import word_stress\nimport contextlib\n"
                                             "with contextlib.nullcontext(len) as word_stress:\n    pass\n",
}


@pytest.mark.parametrize("head", list(SHADOWED.values()), ids=list(SHADOWED))
def test_score_06_a_module_level_block_that_rebinds_the_name_shadows_it(head):
    assert S.calls((head + TEST).encode(), ID)[0] is False


UNBOUND = {
    "a name nothing binds": "",
    "a star import from another module": "from os.path import *\n",
    "a star import from silabas, which exports none of the three": "from silabas import *\n",
}


@pytest.mark.parametrize("head", list(UNBOUND.values()), ids=list(UNBOUND))
def test_score_06_a_name_nothing_binds_is_no_call_and_is_listed(head):
    found, notes = S.calls((head + TEST).encode(), ID)
    assert found is False
    assert any("word_stress" in n for n in notes), notes


def test_score_06_a_shadowing_parameter_is_still_no_note():
    """The control: a binding the record resolves (a parameter shadows the name) is no unresolved mention."""
    src = "def test_a(word_stress):\n    assert word_stress('casa') == 0\n"
    assert S.calls(src.encode(), ID) == (False, [])


# ------------------------------------------------------------------------------------------------ check 8: R18.4, D32
def reports(*phases, nodeid=ID):
    return [{"kind": "start", "nodeid": nodeid}] + [
        {"kind": "report", "nodeid": nodeid, "when": w, "outcome": o, "wasxfail": None} for w, o in phases]


@pytest.mark.parametrize("phases", [[("setup", "passed")], [("setup", "passed"), ("call", "passed")],
                                    [("setup", "passed"), ("call", "failed")]],
                         ids=["no call report", "no teardown report after a pass", "no teardown report after a failure"])
def test_score_08_an_id_whose_reports_stop_before_its_teardown_is_a_fault(phases):
    inv = S.Invocation(stage="R9", argv=[], limit=60.0, exit=1, reports=reports(*phases))
    with pytest.raises(S.Fault):
        S.outcomes(inv, [ID])


@pytest.mark.parametrize("phases, expected", [
    ([("setup", "passed")], "timeout"),
    ([("setup", "failed"), ("teardown", "passed")], "error"),
    ([("setup", "skipped"), ("teardown", "passed")], "skipped"),
    ([("setup", "passed"), ("call", "failed"), ("teardown", "passed")], "failed"),
], ids=["timed out", "setup failed", "setup skipped", "complete"])
def test_score_08_the_controls_keep_their_outcome(phases, expected):
    inv = S.Invocation(stage="R9", argv=[], limit=60.0, exit=None if expected == "timeout" else 1,
                       timed_out=expected == "timeout", reports=reports(*phases))
    assert S.outcomes(inv, [ID]) == {ID: expected}


EXITING = '''import os
import silabas.syllables as s


def test_one():
    assert s.syllabify("casa") == ["ca", "sa"]


def test_last():
    if getattr(s, "MUTATED", "") == "exit":
        os._exit(1)
    assert s.word_stress("casa") == 0
'''
EXITING_IDS = ["tests/test_exit.py::test_one", "tests/test_exit.py::test_last"]


def test_score_08_an_id_ending_its_process_under_a_mutant_is_a_fault_not_a_kill(bare, world, tmp_path):
    tpl = B.make_template(world, tmp_path / "tpl", {"tests/test_exit.py": EXITING})
    control = S.run_mutants(tpl, EXITING_IDS, dataclasses.replace(bare.session, mutated={"1:s:ok": FROZEN + b"\n"}), 60.0)
    assert control["1:s:ok"]["first"] == "survived"
    with pytest.raises(S.Fault):
        S.run_mutants(tpl, EXITING_IDS,
                      dataclasses.replace(bare.session, mutated={"2:s:exit": FROZEN + b'\nMUTATED = "exit"\n'}), 60.0)


def test_score_08_an_id_ending_its_process_on_the_original_code_is_a_fault_not_an_excluded_error(bare, world, tmp_path):
    tpl = B.make_template(world, tmp_path / "tpl", {"tests/test_exit.py": EXITING.replace(
        'if getattr(s, "MUTATED", "") == "exit":', "if True:")})
    with pytest.raises(S.Fault):
        S.stability(tpl, EXITING_IDS, bare.session)
