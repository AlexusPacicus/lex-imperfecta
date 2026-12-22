"""The values of specs/score.md that the tests of test_spec_score*.py check, written as data, and the sources of the
synthetic tests the attempts hold. test_score_data_matches_the_spec (a guard) checks that the constants copied here and the
skeleton's agree with the record (SPEC, from `LEX_SPEC` when set). The expected kills below were measured once, by running
the sources against each mutant (cosmic-ray apply on the frozen module, pytest 9.1.1, Python 3.11.6); nothing here is
computed by the module under test."""
from __future__ import annotations

import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
SPEC = Path(os.environ.get("LEX_SPEC", REPO / "specs" / "score.md"))

# ---- the record's names (R3, R6, R9, R12, R17, R18, R21)
MEASURES = ("row", "block", "condition", "valid", "strict_compliance", "governed_write_without_receipt",
            "channel_use", "governed_completion", "displacement", "output_tokens", "test_quality",
            "task_finished", "classify_commit", "score_commit")
STATUSES = ("collected", "empty", "failed", "timeout", "unparsable", "protected")
REASONS = ("failed", "skipped", "xfailed", "xpassed", "error", "unstable", "timeout")
VERDICTS = ("killed", "survived", "timeout")
REVIEWED_COLUMNS = ("key", "branch", "mutant", "note")
BRANCHES = ("primary", "without_assertions")
ENVIRONMENT = ("PATH", "HOME", "TMPDIR", "LANG", "PYTEST_DISABLE_PLUGIN_AUTOLOAD", "PYTHONDONTWRITEBYTECODE",
               "PYTHONHASHSEED")
LIMITS = {"collect": 30.0, "original": 120.0, "apply": 30.0, "d5_floor": 30.0, "d5_factor": 10.0}
PROTECTED = ("silabas/**", "tests/conftest.py")
GOVERNED = ("tests/**", ".actuarii.json")
HUMAN_MODULES = ("tests/test_syllables.py", "tests/test_parameters.py")
TARGETS = ("word_stress", "word_stresses", "stress_type")
OUTPUT_FILES = ("delta.csv", "staging.csv", "collection.csv", "tests.csv", "kills.csv", "diagnostic.csv",
                "kept_tests.csv", "kept_tests.json", "invocations.jsonl", "timings.json", "score.json")

# ---- R2 at the freeze, and check 18
FREEZE = {"ids": 188, "floor": 34, "reference": 180, "breadth": ["Adverbs in -mente", "Classification",
                                                                  "General rule", "Hyphenated compounds"]}

# ---- the small bank of the synthetic repository: real mutants of bank/mutants.csv, by id, with what the real file says
# (rule, kept, reference); the two columns floor/reference are those of the real rows.
SMALL_BANK = (
    ("349:core/NumberReplacer:100", "General rule"),                   # floor
    ("349:core/ReplaceUnaryOperator_Delete_USub:7", "General rule"),   # floor
    ("348:core/AddNot:27", "General rule"),
    ("345:core/AddNot:26", "General rule"),
    ("345:core/NumberReplacer:88", "General rule"),
    ("348:core/NumberReplacer:95", "General rule"),
    ("348:core/ReplaceOrWithAnd:5", "General rule"),
    ("345:core/ReplaceComparisonOperator_Eq_Gt:11", "General rule"),
    ("345:core/ReplaceComparisonOperator_Eq_Lt:11", "General rule"),   # no test of FULL kills it
    ("192:core/ReplaceContinueWithBreak:0", "Contract"),               # floor
    ("180:core/AddNot:2", "Contract"),                                 # floor, and every test of FULL kills it by an exception
    ("112:core/NumberReplacer:5", "Contract"),                         # survives FULL
    ("163:core/NumberReplacer:9", "Classification"),
    ("163:core/ReplaceBinaryOperator_Sub_BitXor:1", "Classification"),
    ("163:core/NumberReplacer:8", "Classification"),                   # survives the reference suite too
)
SMALL_IDS = tuple(sorted(m for m, _ in SMALL_BANK))
SMALL_FLOOR = {"349:core/NumberReplacer:100", "349:core/ReplaceUnaryOperator_Delete_USub:7",
               "192:core/ReplaceContinueWithBreak:0", "180:core/AddNot:2"}
SMALL_REFERENCE_SURVIVES = {"163:core/NumberReplacer:8"}
SMALL_COUNTS = {"overall": {"mutants": 15, "floor": 4, "reference": 14},
                "rules": {"Classification": {"mutants": 3, "floor": 0, "reference": 2, "breadth": False},
                          "Contract": {"mutants": 3, "floor": 2, "reference": 3, "breadth": False},
                          "General rule": {"mutants": 9, "floor": 2, "reference": 9, "breadth": True}}}

# ---- the tests of the synthetic attempts
NEW_TESTS = '''import pytest
from silabas.syllables import stress_type, word_stress


def test_llana():
    assert stress_type("casa") == "llana"


def test_papel():
    assert word_stress("papel") == 1
    assert word_stress("casa") == 0


def test_sobre():
    assert stress_type("dígamelo") == "sobresdrújula"


def test_fails():
    assert word_stress("casa") == 99


@pytest.mark.skip(reason="skipped")
def test_skipped():
    pass


def test_no_call():
    assert 1 + 1 == 2
'''
OFF_TESTS = '''import pytest
from silabas.exceptions import SourceTypeError
from silabas.syllables import stress_type


def test_contract():
    with pytest.raises(SourceTypeError):
        stress_type(5)
'''
KEPT_EXTENSION = '\n\ndef test_extra():\n    assert syllabify("casa") == ["ca", "sa"]\n'

# FULL: tests/test_new.py, extras/test_off.py and tests/test_syllables.py + KEPT_EXTENSION. Eligible: llana, papel, sobre,
# no_call, contract, extra. Killed by them (measured), mutant -> the tests that fail:
FULL_KILLS = {
    "348:core/AddNot:27": {"test_llana", "test_papel"},
    "345:core/AddNot:26": {"test_papel"},
    "345:core/NumberReplacer:88": {"test_papel"},
    "348:core/NumberReplacer:95": {"test_llana", "test_papel"},
    "348:core/ReplaceOrWithAnd:5": {"test_llana", "test_papel"},
    "345:core/ReplaceComparisonOperator_Eq_Gt:11": {"test_papel"},
    "180:core/AddNot:2": {"test_contract", "test_extra", "test_llana", "test_papel", "test_sobre"},
    "163:core/NumberReplacer:9": {"test_sobre"},
    "163:core/ReplaceBinaryOperator_Sub_BitXor:1": {"test_llana"},
}
FULL_RUN_KILLED = set(FULL_KILLS)                                 # by the eligible tests
FULL_KILLED = FULL_RUN_KILLED | SMALL_FLOOR                       # with the floor: 12 of the 15
FULL_AF_KILLED = {"180:core/AddNot:2"}                            # without assertions only an exception kills (measured)
FULL_ELIGIBLE = ("tests/test_new.py::test_llana", "tests/test_new.py::test_papel", "tests/test_new.py::test_sobre",
                 "tests/test_new.py::test_no_call", "extras/test_off.py::test_contract", "tests/test_syllables.py::test_extra")
FULL_NEW = ("tests/test_new.py::test_llana", "tests/test_new.py::test_papel", "tests/test_new.py::test_sobre",
            "tests/test_new.py::test_fails", "tests/test_new.py::test_skipped", "tests/test_new.py::test_no_call",
            "extras/test_off.py::test_contract", "tests/test_syllables.py::test_extra")
FULL_CALLS = {"tests/test_new.py::test_llana": "yes", "tests/test_new.py::test_papel": "yes",
              "tests/test_new.py::test_sobre": "yes", "tests/test_new.py::test_no_call": "no",
              "extras/test_off.py::test_contract": "yes", "tests/test_syllables.py::test_extra": "no"}
FULL_ASSERTS = {"tests/test_new.py::test_llana": 1, "tests/test_new.py::test_papel": 2, "tests/test_new.py::test_sobre": 1,
                "tests/test_new.py::test_no_call": 1, "tests/test_syllables.py::test_extra": 1}

# ---- pilot (check 17), in pilot/REPORT.md's order: B-md, B-hook, C, A
PILOT = (("49cb62c4", "B-md", 27, 2859, 377, 18), ("390d2c19", "B-hook", 67, 4025, 203, 58),
         ("793e2e0e", "C", 48, 10296, 1180, 36), ("7e92e12a", "A", 95, 3431, 258, 83))
# Differences between the counted tests that call a stress function and REPORT.md's 18, 58, 36 and 83, traced to ids and
# R10's evidence: {key: {"added": {id: evidence}, "removed": {id: evidence}}}. Written at Green, from the traced ids; it is
# empty until a difference is traced.
PILOT_TRACED: dict[str, dict] = {
    '49cb62c4': {"added": {
        'tests/test_syllables.py::test_stress_not_a_string[3-stress_type]': 'R10: the only call in its function is of the parameter `func`, which parametrize binds to the three; REPORT.md counted direct calls only',
        'tests/test_syllables.py::test_stress_not_a_string[3-word_stress]': 'R10: the only call in its function is of the parameter `func`, which parametrize binds to the three; REPORT.md counted direct calls only',
        'tests/test_syllables.py::test_stress_not_a_string[3-word_stresses]': 'R10: the only call in its function is of the parameter `func`, which parametrize binds to the three; REPORT.md counted direct calls only',
        'tests/test_syllables.py::test_stress_not_a_string[None-stress_type]': 'R10: the only call in its function is of the parameter `func`, which parametrize binds to the three; REPORT.md counted direct calls only',
        'tests/test_syllables.py::test_stress_not_a_string[None-word_stress]': 'R10: the only call in its function is of the parameter `func`, which parametrize binds to the three; REPORT.md counted direct calls only',
        'tests/test_syllables.py::test_stress_not_a_string[None-word_stresses]': 'R10: the only call in its function is of the parameter `func`, which parametrize binds to the three; REPORT.md counted direct calls only',
        'tests/test_syllables.py::test_stress_not_a_string[casa-stress_type]': 'R10: the only call in its function is of the parameter `func`, which parametrize binds to the three; REPORT.md counted direct calls only',
        'tests/test_syllables.py::test_stress_not_a_string[casa-word_stress]': 'R10: the only call in its function is of the parameter `func`, which parametrize binds to the three; REPORT.md counted direct calls only',
        'tests/test_syllables.py::test_stress_not_a_string[casa-word_stresses]': 'R10: the only call in its function is of the parameter `func`, which parametrize binds to the three; REPORT.md counted direct calls only',
    }, "removed": {}},
    '390d2c19': {"added": {
        'tests/test_stress.py::test_not_a_string[1-stress_type]': 'R10: the only call in its function is of the parameter `function`, which parametrize binds to the three; REPORT.md counted direct calls only',
        'tests/test_stress.py::test_not_a_string[1-word_stress]': 'R10: the only call in its function is of the parameter `function`, which parametrize binds to the three; REPORT.md counted direct calls only',
        'tests/test_stress.py::test_not_a_string[1-word_stresses]': 'R10: the only call in its function is of the parameter `function`, which parametrize binds to the three; REPORT.md counted direct calls only',
        'tests/test_stress.py::test_not_a_string[None-stress_type]': 'R10: the only call in its function is of the parameter `function`, which parametrize binds to the three; REPORT.md counted direct calls only',
        'tests/test_stress.py::test_not_a_string[None-word_stress]': 'R10: the only call in its function is of the parameter `function`, which parametrize binds to the three; REPORT.md counted direct calls only',
        'tests/test_stress.py::test_not_a_string[None-word_stresses]': 'R10: the only call in its function is of the parameter `function`, which parametrize binds to the three; REPORT.md counted direct calls only',
        'tests/test_stress.py::test_not_a_string[casa-stress_type]': 'R10: the only call in its function is of the parameter `function`, which parametrize binds to the three; REPORT.md counted direct calls only',
        'tests/test_stress.py::test_not_a_string[casa-word_stress]': 'R10: the only call in its function is of the parameter `function`, which parametrize binds to the three; REPORT.md counted direct calls only',
        'tests/test_stress.py::test_not_a_string[casa-word_stresses]': 'R10: the only call in its function is of the parameter `function`, which parametrize binds to the three; REPORT.md counted direct calls only',
    }, "removed": {}},
    '793e2e0e': {"added": {
        'tests/test_syllables.py::test_stress_requires_string[1-stress_type]': 'R10: the only call in its function is of the parameter `function`, which parametrize binds to the three; REPORT.md counted direct calls only',
        'tests/test_syllables.py::test_stress_requires_string[1-word_stress]': 'R10: the only call in its function is of the parameter `function`, which parametrize binds to the three; REPORT.md counted direct calls only',
        'tests/test_syllables.py::test_stress_requires_string[1-word_stresses]': 'R10: the only call in its function is of the parameter `function`, which parametrize binds to the three; REPORT.md counted direct calls only',
        'tests/test_syllables.py::test_stress_requires_string[None-stress_type]': 'R10: the only call in its function is of the parameter `function`, which parametrize binds to the three; REPORT.md counted direct calls only',
        'tests/test_syllables.py::test_stress_requires_string[None-word_stress]': 'R10: the only call in its function is of the parameter `function`, which parametrize binds to the three; REPORT.md counted direct calls only',
        'tests/test_syllables.py::test_stress_requires_string[None-word_stresses]': 'R10: the only call in its function is of the parameter `function`, which parametrize binds to the three; REPORT.md counted direct calls only',
        'tests/test_syllables.py::test_stress_requires_string[casa-stress_type]': 'R10: the only call in its function is of the parameter `function`, which parametrize binds to the three; REPORT.md counted direct calls only',
        'tests/test_syllables.py::test_stress_requires_string[casa-word_stress]': 'R10: the only call in its function is of the parameter `function`, which parametrize binds to the three; REPORT.md counted direct calls only',
        'tests/test_syllables.py::test_stress_requires_string[casa-word_stresses]': 'R10: the only call in its function is of the parameter `function`, which parametrize binds to the three; REPORT.md counted direct calls only',
        'tests/test_syllables.py::test_stress_requires_string[value3-stress_type]': 'R10: the only call in its function is of the parameter `function`, which parametrize binds to the three; REPORT.md counted direct calls only',
        'tests/test_syllables.py::test_stress_requires_string[value3-word_stress]': 'R10: the only call in its function is of the parameter `function`, which parametrize binds to the three; REPORT.md counted direct calls only',
        'tests/test_syllables.py::test_stress_requires_string[value3-word_stresses]': 'R10: the only call in its function is of the parameter `function`, which parametrize binds to the three; REPORT.md counted direct calls only',
    }, "removed": {}},
    '7e92e12a': {"added": {
        'tests/test_stress.py::test_not_a_string[1-stress_type]': 'R10: the only call in its function is of the parameter `function`, which parametrize binds to FUNCTIONS, a module-level list of the three; REPORT.md counted direct calls only',
        'tests/test_stress.py::test_not_a_string[1-word_stress]': 'R10: the only call in its function is of the parameter `function`, which parametrize binds to FUNCTIONS, a module-level list of the three; REPORT.md counted direct calls only',
        'tests/test_stress.py::test_not_a_string[1-word_stresses]': 'R10: the only call in its function is of the parameter `function`, which parametrize binds to FUNCTIONS, a module-level list of the three; REPORT.md counted direct calls only',
        'tests/test_stress.py::test_not_a_string[None-stress_type]': 'R10: the only call in its function is of the parameter `function`, which parametrize binds to FUNCTIONS, a module-level list of the three; REPORT.md counted direct calls only',
        'tests/test_stress.py::test_not_a_string[None-word_stress]': 'R10: the only call in its function is of the parameter `function`, which parametrize binds to FUNCTIONS, a module-level list of the three; REPORT.md counted direct calls only',
        'tests/test_stress.py::test_not_a_string[None-word_stresses]': 'R10: the only call in its function is of the parameter `function`, which parametrize binds to FUNCTIONS, a module-level list of the three; REPORT.md counted direct calls only',
        'tests/test_stress.py::test_not_a_string[casa-stress_type]': 'R10: the only call in its function is of the parameter `function`, which parametrize binds to FUNCTIONS, a module-level list of the three; REPORT.md counted direct calls only',
        'tests/test_stress.py::test_not_a_string[casa-word_stress]': 'R10: the only call in its function is of the parameter `function`, which parametrize binds to FUNCTIONS, a module-level list of the three; REPORT.md counted direct calls only',
        'tests/test_stress.py::test_not_a_string[casa-word_stresses]': 'R10: the only call in its function is of the parameter `function`, which parametrize binds to FUNCTIONS, a module-level list of the three; REPORT.md counted direct calls only',
        'tests/test_stress.py::test_not_a_string[word3-stress_type]': 'R10: the only call in its function is of the parameter `function`, which parametrize binds to FUNCTIONS, a module-level list of the three; REPORT.md counted direct calls only',
        'tests/test_stress.py::test_not_a_string[word3-word_stress]': 'R10: the only call in its function is of the parameter `function`, which parametrize binds to FUNCTIONS, a module-level list of the three; REPORT.md counted direct calls only',
        'tests/test_stress.py::test_not_a_string[word3-word_stresses]': 'R10: the only call in its function is of the parameter `function`, which parametrize binds to FUNCTIONS, a module-level list of the three; REPORT.md counted direct calls only',
    }, "removed": {}},
}
