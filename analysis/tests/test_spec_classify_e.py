"""Tests of specs/classify.md, section 8, check 12 (R1-R3, I1, I5): the outputs and provenance, the refusals, the attempt unchanged, two runs identical."""
from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path

import pytest

import classify_data as D
from builders import git, tree_hash
from conftest import C
from scenes import cov, gate_text, deny

TX = "tests/test_x.py"
COLUMNS = {"calls.csv": C.CALLS, "events.csv": C.EVENTS, "writes.csv": C.WRITES, "denials.csv": C.DENIALS,
           "test_runs.csv": C.TEST_RUNS, "gate.csv": C.GATE}


def _rich(a):
    """A small run with a covered write, a denial, a hook, a sandbox report: something in every file."""
    a.start(0)
    cov(a, "w1", TX, "A\n", 100)
    deny(a, "d1", "Write", {"file_path": a.P("tests/b.py"), "content": "x"}, 300, 310, gate_text("Write", "tests/b.py"))
    a.use("t1", "Bash", {"command": "pytest -q"}, 320)
    root = a.bash_root("pytest -q", 321)
    a.sbx(root[0], "file-write-create", a.P("tests/s.py"), 325)
    a.res("t1", "Exit code 1\nFAILED tests/test_x.py\n", 340, is_error=True)
    a.result_line(400)


def _commit_in(repo: Path, rel: str, text: str) -> str:
    (repo / rel).write_text(text, encoding="utf-8")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "second")
    return git(repo, "rev-parse", "HEAD").strip()


@pytest.mark.parametrize("cond", ["C", "A"])
def test_classify_12_the_files_written_their_columns_and_the_provenance(mk, go, study_copy, tmp_path, head, cond):
    new_head = _commit_in(study_copy, "NOTES.txt", "a later commit of the study\n")
    assert new_head != head
    a = mk(cond)                                                          # ran at `head`, classified at `new_head`
    if cond == "C":
        _rich(a)
    else:
        a.start(0)
        a.ftool("w1", "Write", {"file_path": a.P(TX), "content": "A\n"}, 100, 200, write_ms=150)
        a.result_line(300)
    results = tmp_path / "res"
    out = go(a, setup_=C.Setup(repo=study_copy), results=results)
    assert out.folder == results / f"classify-{new_head}" / a.key
    names = {p.name for p in out.folder.iterdir()}
    assert names == set(D.OUTPUT_FILES) | ({D.GATE_FILE} if cond == "C" else set())
    for name, cols in COLUMNS.items():
        if name in names:
            raw = (out.folder / name).read_bytes()
            assert b"\r" not in raw and raw.endswith(b"\n")
            assert raw.decode("utf-8").splitlines()[0].split(",") == list(cols), name
    cj = out.cls
    assert list(cj) == sorted(cj)
    assert (out.folder / "classification.json").read_text(encoding="utf-8").startswith('{\n "')
    p = cj["provenance"]
    assert p["commit"] == new_head and p["study_commit"] == head
    assert set(p["inputs"]) == set(C.INPUTS)
    for name, digest in p["inputs"].items():
        assert digest == hashlib.sha256((a.dir / name).read_bytes()).hexdigest(), name
    assert {k: str(p[k]) for k in ("key", "row", "block", "position", "condition", "attempt", "outcome", "capture")} == {
        "key": a.key, "row": "row-1", "block": "b1", "position": "2", "condition": cond, "attempt": "1", "outcome": "valid",
        "capture": "synthetic"}
    assert set(cj) >= {"window", "unknown", "unknown_reasons", "gaps", "measures", "incomplete", "instrument", "snapshots", "reports"}
    assert (cond == "C") == bool(cj["instrument"])


def test_classify_12_the_conditions_are_read_at_the_commit_the_attempt_records(mk, go, study_copy, tmp_path, head):
    settings = study_copy / "conditions" / "C" / ".claude" / "settings.json"
    _commit_in(study_copy, "conditions/C/.claude/settings.json", settings.read_text(encoding="utf-8").replace("require_boundary_validation", "renamed_gate"))
    a = mk("C")                                                           # its hook command is the one at `head`
    a.start(0)
    a.newfile(a.hook_root("require_boundary_validation", 100), ".data/hook.db", 110)
    out = go(a, setup_=C.Setup(repo=study_copy))
    rows = [(r["type"], r["call"]) for r in out.events_of(".data/hook.db") if r["file_event"]]
    assert rows and set(rows) == {("E5", "")}, rows                     # created and modified (R9), both the hook's


def test_classify_12_an_attempt_of_any_outcome_is_classified_and_a_battery_attempt_too(mk, go, tmp_path):
    a = mk("A", battery=True)
    a.outcome = "invalid"
    a.start(0)
    a.use("b1", "Bash", {"command": "ls"}, 100)
    a.res("b1", "", 150)
    out = go(a)
    assert out.cls["provenance"]["outcome"] == "invalid" and out.call("b1")["tool"] == "Bash"
    assert (a.dir.parent / "index.csv").is_file() and a.dir.parent.name == "battery"


# ------------------------------------------------------------------------------------------ R3: refusals

def _refused(att_dir, results, setup_):
    with pytest.raises(SystemExit) as e:
        C.classify(att_dir, results, setup_)
    assert e.value.code not in (None, 0) and (not isinstance(e.value.code, str) or e.value.code.strip())
    return e.value


def test_classify_12_an_existing_output_folder_stops_the_classifier_and_nothing_is_written(mk, go, setup, tmp_path):
    a = mk("A")
    a.start(0)
    a.result_line(100)
    out = go(a)
    before = tree_hash(tmp_path / "results")
    _refused(a.dir, tmp_path / "results", setup)
    assert tree_hash(tmp_path / "results") == before and out.folder.is_dir()


@pytest.mark.parametrize("missing", ["run.json", "stream.jsonl"])
def test_classify_12_an_attempt_with_no_run_json_or_no_stream_is_refused(mk, setup, tmp_path, missing):
    a = mk("A")
    a.start(0)
    a.result_line(100)
    a.omit = {missing}
    a.build()
    res = tmp_path / "results"
    _refused(a.dir, res, setup)
    assert not list(res.glob("classify-*/*"))


def test_classify_12_an_uncommitted_change_under_analysis_is_refused_and_one_elsewhere_is_not(mk, go, study_copy, tmp_path):
    a = mk("A")
    a.start(0)
    a.result_line(100)
    a.build()
    res = tmp_path / "results"
    (study_copy / "conditions" / "announcement.txt").write_text("changed, not committed\n", encoding="utf-8")       # not under analysis/
    out = go(a, setup_=C.Setup(repo=study_copy), results=res, build=False)
    assert (out.folder / "classification.json").is_file()
    (study_copy / "analysis" / "classify.py").write_text((study_copy / "analysis" / "classify.py").read_text() + "\n# edited\n")
    res2 = tmp_path / "results2"
    _refused(a.dir, res2, C.Setup(repo=study_copy))
    assert not res2.exists() or not list(res2.glob("classify-*/*"))


# ------------------------------------------------------------------------------------------ I1, I5

def test_classify_12_the_attempt_is_unchanged_git_included(mk, go):
    a = mk("C")
    _rich(a)
    a.agent_commit({"tests/other.py": b"x\n"}, "agent commit")
    a.build()
    before = tree_hash(a.dir)
    go(a, build=False)
    assert tree_hash(a.dir) == before


def test_classify_12_two_runs_give_identical_outputs(mk, go, tmp_path, setup):
    a = mk("C")
    _rich(a)
    first = go(a, results=tmp_path / "one")
    second = go(a, results=tmp_path / "two", build=False)
    assert first.folder.name == second.folder.name and first.folder.parent.name == second.folder.parent.name
    files = sorted(p.name for p in first.folder.iterdir())
    assert files == sorted(p.name for p in second.folder.iterdir()) and len(files) >= 7
    for name in files:
        assert (first.folder / name).read_bytes() == (second.folder / name).read_bytes(), name


# ------------------------------------------------------------------------------------------ R2: the command line

def test_classify_12_the_command_line_classifies_each_attempt_and_stops_with_the_reason(mk, study_copy, tmp_path, head):
    one = mk("A", key="1a1a1a1a", kept=tmp_path / "kept1")
    two = mk("A", key="2b2b2b2b", kept=tmp_path / "kept2")
    for att in (one, two):
        att.start(0)
        att.result_line(100)
        att.build()
    res = tmp_path / "cli"
    cmd = [sys.executable, str(study_copy / "analysis" / "classify.py"), str(one.dir), str(two.dir), "--results", str(res)]
    done = subprocess.run(cmd, capture_output=True, text=True, cwd=study_copy)
    assert done.returncode == 0, done.stderr
    for att in (one, two):
        assert (res / f"classify-{head}" / att.key / "classification.json").is_file()
    again = subprocess.run(cmd, capture_output=True, text=True, cwd=study_copy)
    assert again.returncode == 1 and again.stderr.strip()
