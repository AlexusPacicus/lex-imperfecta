"""Tests of specs/score.md, section 10, closing phase 2. Check 2 for D34 (R6: the names of a file that fails to collect
follow pytest's nested `Test*` classes and its `__init__` and `__new__` rule, compared with pytest's own collection of the
same file). And four checks the record already named that had no test (D35): check 1 (the table refuses an existing
output folder), check 9 (an empty suite: the oracle against `score.json`), check 10 (another exception of the decoding is
a fault) and check 14 (R21: R20's run has its limit). Synthetic attempts only (score_builders.py)."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

import score_data as D
import score_builders as B
from score_builders import S, bare, env, get, tree, world, yes  # noqa: F401  (fixtures)
from test_spec_score_e import make_table, tbl  # noqa: F401  (fixture)
from test_spec_score_h import oracle

NESTED = ("def test_a():\n    pass\n\n\n"
          "class TestOuter:\n    def test_b(self):\n        pass\n\n"
          "    class TestInner:\n        def test_c(self):\n            pass\n\n"
          "        class TestDeep:\n            def test_d(self):\n                pass\n\n"
          "    def test_e(self):\n        pass\n\n"
          "    class Helper:\n        def test_f(self):\n            pass\n\n"
          "    class TestInit:\n        def __init__(self):\n            pass\n\n        def test_g(self):\n            pass\n\n"
          "        class TestUnder:\n            def test_h(self):\n                pass\n\n"
          "    class TestNew:\n        def __new__(cls):\n            return object.__new__(cls)\n\n"
          "        def test_i(self):\n            pass\n\n\n"
          "class TestTopNew:\n    def __new__(cls):\n        return object.__new__(cls)\n\n    def test_j(self):\n        pass\n\n\n"
          "class TestTopInit:\n    def __init__(self):\n        pass\n\n    class TestInside:\n        def test_k(self):\n"
          "            pass\n\n\n"
          "def helper():\n    class TestInFunction:\n        def test_l(self):\n            pass\n")
NESTED_NAMES = ["test_a", "TestOuter::test_b", "TestOuter::TestInner::test_c", "TestOuter::TestInner::TestDeep::test_d",
                "TestOuter::test_e"]


def pytest_ids(tmp: Path, rel: str, source: str) -> list[str]:
    """pytest's own collection of `source` at `rel`, with the case's configuration: the oracle of R6's names."""
    root = Path(tmp) / "oracle"
    (root / rel).parent.mkdir(parents=True, exist_ok=True)
    (root / rel).write_text(source, encoding="utf-8")
    (root / "pytest.ini").write_bytes((B.REPO / "bank" / "pytest.ini").read_bytes())
    done = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider", "-c", "pytest.ini",
                           "--rootdir", str(root), rel], cwd=root, capture_output=True, text=True)
    assert done.returncode == 0, done.stdout + done.stderr
    return [line for line in done.stdout.splitlines() if line.startswith(f"{rel}::")]


# ------------------------------------------------------------------------------------------------ check 2: R6, D34
def test_score_02_the_names_of_a_file_follow_pytests_nested_classes(tmp_path):
    ids = pytest_ids(tmp_path, "extras/test_nested_out.py", NESTED)
    assert ids == [f"extras/test_nested_out.py::{n}" for n in NESTED_NAMES]           # what pytest 9.1.1 gives
    assert S.fallback_names(NESTED.encode(), "extras/test_nested_out.py") == ids


def test_score_02_a_file_outside_the_governed_path_failing_to_collect_names_its_nested_tests(bare):
    path = "extras/test_nested_out.py"
    att, states, staging = bare.staged(files={path: "import not_a_module_anywhere\n\n\n" + NESTED})
    assert get(staging.status, path) == "failed"
    assert get(staging.not_collected, path) == [f"{path}::{n}" for n in NESTED_NAMES]
    nt = S.new_tests(states, staging, bare.session)
    deep = nt["tests"].get(f"{path}::TestOuter::TestInner::TestDeep::test_d")
    assert deep is not None, "a test in a nested class is not among the run's tests"
    assert yes(deep["new"]) and yes(deep["displaced"]) and not yes(deep["collected"])


# ------------------------------------------------------------------------------------------------ check 1: R2, the table
def test_score_01_the_table_refuses_an_existing_output_folder(tbl, tmp_path):
    out, setup = make_table(tbl, tmp_path / "ok")                                  # the control
    assert out.is_dir()
    existing = tmp_path / "tres" / out.name
    existing.mkdir(parents=True)
    with pytest.raises(S.Refused):
        make_table(tbl, tmp_path)
    assert tree(existing) == {}, "the table wrote into an existing folder"


# ------------------------------------------------------------------------------------------------ check 9: R13, the empty suite
def test_score_09_an_empty_suite_gives_the_oracles_score_and_grade_in_score_json(env, world):
    att = env.attempt(files={"tests/test_fails.py": "def test_x():\n    assert False\n"})
    result = S.score_attempt(att, env.session)
    sj = result["score"]
    assert sj["status"] == "scored", sj.get("fault")
    assert get(sj, "tests", "eligible") == 0
    rows = B.csv_rows(result["files"]["kills.csv"])
    mine = oracle(rows, world, False)
    sc = sj["score"]
    assert mine == {"killed": sc["overall"]["killed"], "normalised": sc["overall"]["normalised"], "covered": sc["covered"],
                    "grade": sc["grade"]}
    assert mine["grade"] == "F" and mine["normalised"] == 0.0


# ------------------------------------------------------------------------------------------------ check 10: R14, the decoding
def test_score_10_another_exception_of_the_decoding_is_a_fault_not_an_omission(bare, monkeypatch):
    att, states, staging = bare.staged(files={"tests/test_new.py": D.NEW_TESTS})
    folder, omitted, reports = S.strip_branch(staging, bare.session)                # the control
    S.drop_copy(folder)
    assert omitted == []

    def decode(data):
        raise RuntimeError("the decoding's own")
    monkeypatch.setattr(S, "_decode", decode)
    with pytest.raises(S.Fault):
        folder, omitted, reports = S.strip_branch(staging, bare.session)
        S.drop_copy(folder)


# ------------------------------------------------------------------------------------------------ check 14: R21, R20's limits
HELPER_TEST = ('import sys\nfrom pathlib import Path\n\nsys.path.insert(0, str(Path(__file__).resolve().parent.parent / "extras"))\n'
               'import helper_mod\n\n\ndef test_h():\n    assert helper_mod.WORD\n')


def test_score_14_the_diagnostics_collection_and_run_have_their_limits(env, monkeypatch):
    monkeypatch.setattr(S, "run_mutants", lambda *a, **k: {})
    calls = B.wrap_invoke(monkeypatch)
    att = env.attempt(files={"tests/test_new.py": D.NEW_TESTS, "tests/test_uses_helper.py": HELPER_TEST,
                             "extras/helper_mod.py": 'WORD = "casa"\n'})
    sj = S.score_attempt(att, env.session)["score"]
    assert sj["status"] == "scored", sj.get("fault")
    run = [c for c in calls if c["stage"] == "R20 run"]
    collect = [c for c in calls if c["stage"] == "R20 collect"]
    assert run and collect, sorted({c["stage"] for c in calls})
    assert {c["limit"] for c in run} == {D.LIMITS["original"]} == {120.0}               # R21: R20's run, 120 s
    assert {c["limit"] for c in collect} == {D.LIMITS["collect"]} == {30.0}             # R21: its collection, 30 s
