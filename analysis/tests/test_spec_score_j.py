"""Tests of specs/score.md, section 10, for D33: check 1 (R2: an attempt whose files cannot be read is refused alone; R3: an
error of the command exits 3), check 8 (R12.1: a mutant that changes a line besides its own stops the session) and check 14
(R22: an exception of the evaluator while it scores an attempt suspends it). Synthetic attempts and a fake cosmic-ray only
(score_builders.py); nothing of the kept root is read."""
from __future__ import annotations

import dataclasses
import sys
from pathlib import Path

import pytest

import score_builders as B
from score_builders import S, bare, env, world  # noqa: F401  (fixtures)
from test_spec_score_h import _main_setup


# ------------------------------------------------------------------------------------------------ check 1: R2, R3, D33
@pytest.mark.parametrize("what", ["a folder", "a file"])
def test_score_01_an_attempt_whose_files_cannot_be_read_is_refused_alone(what, env):
    att = env.attempt(files={"tests/test_cheap.py": "X = 1\n"})
    S.read_states(att, env.session)                                                # the control
    target = att / "work" / ("tests" if what == "a folder" else "tests/test_cheap.py")
    mode = target.stat().st_mode
    target.chmod(0)
    try:
        with pytest.raises(S.Refused):
            S.read_states(att, env.session)
    except OSError as exc:
        pytest.fail(f"an error escaped where the record refuses the attempt alone: {exc!r}")
    finally:
        target.chmod(mode)


def test_score_01_an_error_of_the_command_itself_exits_3(env, tmp_path, monkeypatch):
    att = env.attempt(files={"tests/test_cheap.py": "X = 1\n"})
    setup = _main_setup(env, tmp_path, monkeypatch)

    def broken(attempts, setup_):
        raise RuntimeError("an error of the command")
    monkeypatch.setattr(S, "score", broken)
    try:
        code = S.main([str(att), "--results", str(setup.results), "--runs", str(env.kept)])
    except RuntimeError:
        pytest.fail("the error escaped main, so Python exits 1, the code of an attempt refused alone")
    assert code == 3


# ------------------------------------------------------------------------------------------------ check 8: R12.1, D33
FAKE = """#!{python}
import sys
from pathlib import Path
path = Path(sys.argv[2])
lines = path.read_text(encoding="utf-8").splitlines(True)
for n in sys.argv[3].split("-")[1:]:
    k = int(n) - 1
    lines[k] = lines[k].rstrip("\\n") + "  # m\\n"
path.write_text("".join(lines), encoding="utf-8")
"""


def fake_cosmic_ray(tmp_path) -> Path:
    path = tmp_path / "fake-cosmic-ray"
    path.write_text(FAKE.format(python=sys.executable), encoding="utf-8")
    path.chmod(0o755)
    return path


def test_score_08_a_mutant_that_changes_its_line_and_another_stops_the_session(bare, tmp_path):
    setup = dataclasses.replace(bare.setup, cosmic_ray=fake_cosmic_ray(tmp_path))
    assert sorted(S.mutate(setup, ["23:lines-23:0"])) == ["23:lines-23:0"]          # the control: its line alone
    with pytest.raises(S.Refused):
        S.mutate(setup, ["23:lines-70:0"])                                           # another line alone (as before)
    with pytest.raises(S.Refused):
        S.mutate(setup, ["23:lines-23-70:0"])


# ------------------------------------------------------------------------------------------------ check 14: R22, D33
@pytest.mark.parametrize("stage", ["new_tests", "tokens"])
def test_score_14_an_exception_of_the_evaluator_suspends_the_attempt(stage, env, monkeypatch):
    def broken(*args, **kw):
        raise RuntimeError(f"an error of {stage}")
    monkeypatch.setattr(S, stage, broken)
    att = env.attempt(files={"tests/test_cheap.py": "X = 1\n"})
    try:
        result = S.score_attempt(att, env.session)
    except RuntimeError as exc:
        pytest.fail(f"the exception escaped the attempt's scoring: {exc!r}")
    sj = result["score"]
    assert sj["status"] == "suspended"
    assert sj["fault"]["rule"] == "R22"
    assert stage in sj["fault"]["reason"]
    assert "measures" not in sj
