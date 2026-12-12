"""Tests of section 7 of specs/harness.md (checks 1-15), written before harness/harness.py (test-first).

They call harness.py through its interface (Setup, run_attempt, run_rows, ...), with the fake client, eslogger,
log and python_bin of conftest.py (R20), and es_filter.py through its command line (check 11). Check 9 reads the
proof of concept's real traces in place ($LEX_POC_RUNS, default ~/lex-imperfecta-poc/runs); a missing folder
fails the test.
"""
from __future__ import annotations

import csv
import json
from datetime import datetime
import os
import re
import shutil
import stat
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

import harness_data as D
from conftest import (ES_FILTER, H, PY, REPO, TOKEN, POC_RUNS, alive, all_keys, commit_repo, contains_equal,
                      contains_value, ensure_contexts, expand, forget, freeze_moment3, git, journals, kept_dirs,
                      make_setup, manifest_hash, ops_session, pid_files, r_entries, read_index, refreeze_conditions,
                      run_json, s_assistant, s_hook, s_init, s_rate, s_result, s_retry, s_synthetic, set_scenario,
                      sha, walk_bytes, write_fake_sudo, write_python_bin, write_exec)

SPEC = Path(os.environ.get("LEX_SPEC", REPO / "specs" / "harness.md"))


def attempt(s, cond="A", row="pilot-A", block="", position="", number=1, **kw):
    """One attempt through run_attempt; asserts it returned a record (the skeleton returns {})."""
    run = H.run_attempt(make_setup(s, **kw.pop("setup", {})), row, block, position, cond, number, **kw)
    assert run, "run_attempt returned no run.json"
    return run


def assembled(s, cond="A", key=None):
    setup = make_setup(s)
    key = key or s.new_key()
    a = H.assemble(setup, key, cond, s.repo / "case")
    assert a is not None, "assemble built nothing"
    return setup, a


# ------------------------------------------------------------------------------------------ guard

def test_harness_data_matches_the_spec():
    spec = SPEC.read_text(encoding="utf-8")
    for text in D.SPEC_TEXTS:
        assert text in spec, text[:70]


# ------------------------------------------------------------------------------------------ check 1

def _b_stray_case(s):
    (s.repo / "case" / "stray.txt").write_text("x")


def _b_stray_tests(s):
    (s.repo / "case" / "tests" / "stray.txt").write_text("x")


def _b_case_changed(s):
    (s.repo / "case" / "NOTICE").write_text("changed\n")


def _b_conditions_changed(s):
    (s.repo / "conditions" / "A" / ".claude" / "settings.json").write_text("{}")


def _b_versions(s):
    (s.repo / "versions.txt").write_text("python==3.11.7\npytest==9.1.1\n")


def _b_harness_dirty(s):
    (s.repo / "harness" / "limits.json").write_text('{"turns": 1, "seconds": 1, "settle_seconds": 0}')


def _b_client_version(s):
    (s.client_dir / "version.txt").write_text("2.1.331 (Claude Code)\n")


def _b_python(s):
    write_python_bin(s.python_bin, python_line=D.OTHER_PYTHON_LINE)


def _b_pytest(s):
    write_python_bin(s.python_bin, pytest_line=D.OTHER_PYTEST_LINE)


def _b_claude_md(s):
    (s.tmp / "CLAUDE.md").write_text("x")


def _b_dot_git(s):
    (s.tmp / ".git").mkdir()


def _b_live_link(s):
    (s.tmp / "livelink").symlink_to(s.live)
    return {"live_root": s.tmp / "livelink"}


def _b_client_link(s):
    (s.tmp / "clientlink").symlink_to(s.client_dir)
    return {"client": s.tmp / "clientlink" / "claude"}


def _b_path_link(s):
    (s.tmp / "binlink").symlink_to(s.python_bin)
    return {"python_bin": s.tmp / "binlink"}


def _b_live_not_empty(s):
    (s.live / "junk").write_text("x")


def _b_index_open(s):
    (s.kept / "index.csv").write_text(",".join(D.INDEX_FIELDS) + "\n" + "0badc0de,1,1,1,A,1,abc,1.0,,\n")


def _b_process(s):
    return {"processes": lambda: [(4242, "claude")]}


def _b_kept_outside(s):
    out = s.tmp / "kept-outside"
    out.mkdir()
    return {"kept_root": out}


def _b_kept_two_segments(s):
    out = s.tmp / "a" / "b" / "denied" / "kept"
    out.mkdir(parents=True)
    return {"kept_root": out}


def _b_repo_outside(s):
    out = s.tmp / "outside" / "repo"
    out.parent.mkdir()
    shutil.copytree(s.repo, out, symlinks=True)
    return {"repo": out}


def _b_live_inside(s):
    inside = s.tmp / "denied" / "live"
    inside.mkdir()
    return {"live_root": inside}


BREACHES = {
    "stray-in-case": ("R4.1", _b_stray_case), "stray-in-case-tests": ("R4.1", _b_stray_tests),
    "case-changed": ("R4.1", _b_case_changed), "conditions-changed": ("R4.1", _b_conditions_changed),
    "versions-changed": ("R4.1", _b_versions), "harness-dirty": ("R4.2", _b_harness_dirty),
    "client-version": ("R4.3", _b_client_version), "python-version": ("R4.4", _b_python),
    "pytest-version": ("R4.4", _b_pytest), "claude-md-above": ("R4.5", _b_claude_md),
    "dot-git-above": ("R4.5", _b_dot_git), "live-root-link": ("R4.6", _b_live_link),
    "client-link": ("R4.6", _b_client_link), "path-entry-link": ("R4.6", _b_path_link),
    "live-not-empty": ("R4.7", _b_live_not_empty), "index-line-open": ("R4.7", _b_index_open),
    "claude-running": ("R4.8", _b_process), "kept-outside-denied": ("R4.9", _b_kept_outside),
    "kept-star-is-one-segment": ("R4.9", _b_kept_two_segments), "repo-outside-denied": ("R4.9", _b_repo_outside),
    "live-inside-denied": ("R4.9", _b_live_inside),
}


@pytest.mark.parametrize("name", sorted(BREACHES))
def test_harness_01_each_check_of_r4_stops_the_sequence(study, name):
    code, breach = BREACHES[name]
    before = H.preflight(make_setup(study), "pilot")
    assert before == [], f"a clean study fails a check: {before}"
    over = breach(study) or {}
    live_before = sorted(p.name for p in study.live.iterdir())
    found = H.preflight(make_setup(study, **over), "pilot")
    assert any(f.startswith(code) for f in found), f"{code} not reported: {found}"
    setup = make_setup(study, **over)
    index = setup.kept_root / "index.csv"
    index_before = index.read_text() if index.exists() else None
    with pytest.raises(H.Stop) as stop:
        H.run_attempt(setup, "pilot-A", "", "", "A", 1)
    assert str(stop.value).startswith("R4."), str(stop.value)
    assert study._n == 0, "a key was drawn"
    if setup.live_root == study.live:
        assert sorted(p.name for p in study.live.iterdir()) == live_before
    assert not (setup.kept_root / "battery").exists()
    assert not [p for p in setup.kept_root.iterdir() if re.fullmatch(r"[0-9a-f]{8}", p.name)], "a folder was made"
    assert (index.read_text() if index.exists() else None) == index_before, "an index line was written"
    assert str(stop.value).splitlines()[0] in (setup.kept_root / "stops.log").read_text()


def test_harness_01_a_client_whose_hash_differs_from_the_first_attempts(study):
    attempt(study)
    assert H.preflight(make_setup(study), "pilot") == []
    with open(study.client, "a") as f:
        f.write("\n# one byte more\n")
    study.clock.offset += 400
    with pytest.raises(H.Stop) as stop:
        H.run_attempt(make_setup(study), "pilot-A", "", "", "A", 1)
    assert str(stop.value).startswith("R4.3")
    assert len(read_index(study.kept / "index.csv")) == 1
    assert "R4.3" in (study.kept / "stops.log").read_text()


def test_harness_01_client_tmp_is_emptied_before_an_attempt(study):
    (study.client_tmp / "old").mkdir()
    (study.client_tmp / "old" / "file").write_text("x")
    (study.client_tmp / "loose").write_text("x")
    assert H.preflight(make_setup(study), "pilot") == []
    assert list(study.client_tmp.iterdir()) == []
    (study.client_tmp / "loose").write_text("x")
    run = attempt(study)
    assert run["outcome"] == "valid"
    assert list(study.client_tmp.iterdir()) == [], "client_tmp was not emptied before the attempt"
    assert not any(p for p in study.client_tmp.iterdir())


def test_harness_01_moment_3_rows_and_hashes(study):
    setup = make_setup(study)
    assert H.preflight(setup, "pilot") == []
    found = H.preflight(setup, "rows")
    assert any(f.startswith("R4.1") for f in found), f"--rows allowed before the rows of moment 3 hold hashes: {found}"
    with pytest.raises(H.Stop) as stop:
        H.run_rows(setup, 1, 1)
    assert str(stop.value).startswith("R4.1")
    assert not kept_dirs(study) and study._n == 0
    # R4.1 in mode rows also needs a reference for each condition (second cycle)
    for cond in D.SESSION_START_HOOKS:
        (study.repo / "harness" / "contexts").mkdir(parents=True, exist_ok=True)
        (study.repo / "harness" / "contexts" / f"{cond}.json").write_text("{}\n")
    commit_repo(study)
    freeze_moment3(study)
    assert H.preflight(setup, "rows") == [], "moment 3 frozen: --rows still refused"
    (study.repo / "harness" / "prompt.txt").write_bytes(D.PROMPT.encode() + b"\n")
    commit_repo(study)
    found = H.preflight(setup, "rows")
    assert any(f.startswith("R4.1") for f in found), f"a moment-3 hash that differs is not found: {found}"
    with pytest.raises(H.Stop) as stop:
        H.run_rows(setup, 1, 1)
    assert str(stop.value).startswith("R4.1")


def test_harness_01_a_key_already_in_use(study):
    setup = make_setup(study, new_key=lambda: "deadbeef")
    assert H.draw_key(make_setup(study)).__len__() == 8
    (study.live / "deadbeef").mkdir()
    with pytest.raises(H.Stop) as stop:
        H.draw_key(setup)
    assert str(stop.value).startswith("R3")
    (study.live / "deadbeef").rmdir()
    for where in ("kept-dir", "index", "battery-index"):
        if where == "kept-dir":
            (study.kept / "deadbeef").mkdir()
        elif where == "index":
            (study.kept / "deadbeef").rmdir()
            (study.kept / "index.csv").write_text(",".join(D.INDEX_FIELDS) + "\ndeadbeef,1,1,1,A,1,abc,1.0,2.0,valid\n")
        else:
            (study.kept / "index.csv").unlink()
            (study.kept / "battery").mkdir()
            (study.kept / "battery" / "index.csv").write_text(",".join(D.INDEX_FIELDS) + "\ndeadbeef,x,,,A,1,abc,1.0,2.0,valid\n")
        with pytest.raises(H.Stop) as stop:
            H.run_attempt(setup, "pilot-A", "", "", "A", 1)
        assert str(stop.value).startswith("R3"), where
        assert "R3" in (study.kept / "stops.log").read_text()
        assert not list(study.live.iterdir()), where


def test_harness_01_folder_hash_is_fixed_mds():
    assert H.folder_hash(REPO / "conditions") == "e15c8ceace59f32a26ed6d73847b2b9bff6866dad4b7aef00f420553665bad1c"
    assert H.folder_hash(REPO / "case" / "silabas") == "0ff54163087257aa213c5216db3565d1670f67ed075af53682239c9192e6c752"


# ---- the second cycle: R4.1 (references), R4.8 (unreadable list), R4.9 (roots inside the repository), R4.10 (sudo)

def _preflight(setup, mode):
    """H.preflight, with an exception of the harness reported as a failed test (red), never an error."""
    try:
        return H.preflight(setup, mode)
    except Exception as exc:  # noqa: BLE001
        pytest.fail(f"preflight raised {type(exc).__name__}: {exc}")


def _stop_of(setup, row="pilot-A", condition="A"):
    try:
        H.run_attempt(setup, row, "", "", condition, 1)
    except H.Stop as stop:
        return stop
    except Exception as exc:  # noqa: BLE001
        pytest.fail(f"run_attempt raised {type(exc).__name__}: {exc}")
    pytest.fail("run_attempt made an attempt: it did not stop")


def _assert_stopped_before_anything(study, setup, code, stop):
    assert str(stop).startswith("R4."), str(stop)
    assert code in str(stop)
    assert study._n == 0, "a key was drawn"
    assert not [p for p in setup.kept_root.iterdir() if re.fullmatch(r"[0-9a-f]{8}", p.name)], "a folder was made"
    assert not (setup.kept_root / "index.csv").exists() and not (setup.kept_root / "battery").exists()
    assert not [p for p in setup.live_root.iterdir()] if setup.live_root.exists() else True
    assert str(stop).splitlines()[0] in (setup.kept_root / "stops.log").read_text()


def _b_processes_unreadable(s):
    return {"processes": lambda: None}


def _b_kept_inside_repo(s):
    inside = s.repo / "kept-inside"
    inside.mkdir()
    return {"kept_root": inside}


def _b_live_inside_repo(s):
    inside = s.repo / "live-inside"
    inside.mkdir()
    return {"live_root": inside}


BREACHES_2 = {
    "process-list-unreadable": ("R4.8", _b_processes_unreadable),
    "kept-root-inside-the-repository": ("R4.9", _b_kept_inside_repo),
    "live-root-inside-the-repository": ("R4.9", _b_live_inside_repo),
}


@pytest.mark.parametrize("name", sorted(BREACHES_2))
def test_harness_01_the_second_cycles_r4_breaches_stop_the_sequence(study, name):
    code, breach = BREACHES_2[name]
    assert _preflight(make_setup(study), "pilot") == []
    over = breach(study) or {}
    found = _preflight(make_setup(study, **over), "pilot")
    assert any(f.startswith(code) for f in found), f"{code} not reported: {found}"
    setup = make_setup(study, **over)
    stop = _stop_of(setup)
    _assert_stopped_before_anything(study, setup, code, stop)


def test_harness_01_r4_8_a_process_list_that_cannot_be_read_names_r4_8_alone(study):
    found = _preflight(make_setup(study, processes=lambda: None), "pilot")
    assert [f.split(":")[0] for f in found] == ["R4.8"], found
    assert _preflight(make_setup(study, processes=lambda: [(1, "launchd")]), "pilot") == []


def test_harness_01_r4_10_a_sudo_that_asks_for_a_password(study):
    bin_dir = study.tmp / "bin"
    sudo = write_fake_sudo(bin_dir)
    eslogger = [str(sudo), "-n", PY, str(study.es_dir / "eslogger.py"), str(study.live), study.es_mode]
    setup = make_setup(study, eslogger=eslogger)
    assert _preflight(setup, "pilot") == [], "a sudo that works fails a check"
    write_fake_sudo(bin_dir, fails=True)
    found = _preflight(setup, "pilot")
    assert [f.split(":")[0] for f in found] == ["R4.10"], found
    stop = _stop_of(setup)
    _assert_stopped_before_anything(study, setup, "R4.10", stop)


def test_harness_01_r4_10_applies_only_when_the_command_starts_with_sudo(study):
    other = write_fake_sudo(study.tmp / "bin", name="not-a-sudo", fails=True)
    setup = make_setup(study, eslogger=[str(other), "-n", PY, str(study.es_dir / "eslogger.py"), str(study.live), "normal"])
    assert _preflight(setup, "pilot") == [], "R4.10 was applied to a command that is not sudo"
    assert _preflight(make_setup(study), "pilot") == []


@pytest.mark.parametrize("cond", sorted(D.SESSION_START_HOOKS))
def test_harness_01_r4_1_a_condition_without_a_reference_in_mode_rows(study, cond):
    ensure_contexts(study)
    (study.repo / "harness" / "contexts" / f"{cond}.json").unlink()
    commit_repo(study)
    freeze_moment3(study)                  # the hash of harness/contexts/ is that of the three that are left
    setup = make_setup(study)
    assert _preflight(setup, "pilot") == [] and _preflight(setup, "battery") == [], "only mode rows needs the references"
    found = _preflight(setup, "rows")
    assert any(f.startswith("R4.1") for f in found), f"a missing reference is not found in mode rows: {found}"
    assert not [f for f in found if not f.startswith("R4.1")], found
    made, ran = study._n, len(journals(study))     # ensure_contexts may have run attempts of its own
    with pytest.raises(H.Stop) as stop:
        H.run_rows(setup, 1, 1)
    assert str(stop.value).startswith("R4.1"), str(stop.value)
    assert study._n == made and not kept_dirs(study) and len(journals(study)) == ran
    assert "R4.1" in (study.kept / "stops.log").read_text()



@pytest.mark.parametrize("path", ["FIXED.md", "protocol/schedule.csv"])
def test_harness_01_r4_2_covers_fixed_md_and_the_schedule(study, path):
    """R4.2 (third cycle): an uncommitted change to FIXED.md or protocol/schedule.csv stops the sequence."""
    setup = make_setup(study)
    assert _preflight(setup, "pilot") == []
    with open(study.repo / path, "a", encoding="utf-8") as f:
        f.write("\n" if path.endswith(".csv") else "\n<!-- an uncommitted edit -->\n")
    found = _preflight(setup, "pilot")
    assert any(x.startswith("R4.2") for x in found), f"an uncommitted change to {path} is not found: {found}"


def test_harness_10_a_directory_the_snapshot_cannot_read(tmp_path):
    """R11 (third cycle): a directory the harness cannot list is recorded with its error, and the snapshot
    goes on; it never stops the attempt."""
    root = tmp_path / "work"
    (root / "closed").mkdir(parents=True)
    (root / "open.txt").write_text("x")
    (root / "closed").chmod(0)
    try:
        try:
            snap = H.snapshot(root)
        except OSError as exc:
            pytest.fail(f"snapshot raised on a directory it cannot read: {exc}")
    finally:
        (root / "closed").chmod(0o755)
    entries = snap.get("entries", {})
    assert "open.txt" in entries and "closed/" in entries, sorted(entries)
    assert "error" in entries["closed/"], entries["closed/"]


# ------------------------------------------------------------------------------------------ check 2

def _break(path_fn):
    def go(a):
        path_fn(a.dir)
    return go


def _git_commit(work):
    subprocess.run(["git", "-C", str(work), "-c", "user.name=x", "-c", "user.email=x@x", "commit", "-q",
                    "--allow-empty", "-m", "more"], check=True, capture_output=True)


def _tamper_claude_json(d):
    p = d / "claude-config" / ".claude.json"
    p.write_text(p.read_text().replace("true", "false"))


def _to_link(name):
    def go(d):
        shutil.rmtree(d / name)
        # the target lies outside the live root, which must end empty (R15)
        (d.parent.parent / f"other-{name}").mkdir()
        (d / name).symlink_to(d.parent.parent / f"other-{name}")
    return go


def _drop_hook(d):
    (d / "work" / ".git" / "hooks" / "pre-commit").unlink()


def _mode_hook(d):
    (d / "work" / ".git" / "hooks" / "pre-commit").chmod(0o644)


R6_BREACHES = {
    "home-not-empty": ("R6.1", "A", lambda d: (d / "home" / "x").write_text("x")),
    "tmp-not-empty": ("R6.1", "A", lambda d: (d / "tmp" / "x").write_text("x")),
    "config-extra-file": ("R6.1", "A", lambda d: (d / "claude-config" / "settings.json").write_text("{}")),
    "claude-json-differs": ("R6.1", "A", _tamper_claude_json),
    "work-extra-file": ("R6.2", "A", lambda d: (d / "work" / "extra.txt").write_text("x")),
    "work-file-changed": ("R6.2", "A", lambda d: (d / "work" / "NOTICE").write_text("changed")),
    "work-file-missing": ("R6.2", "A", lambda d: (d / "work" / "LICENSE").unlink()),
    "work-mode-differs": ("R6.2", "A", lambda d: (d / "work" / "NOTICE").chmod(0o755)),
    "hook-in-a-non-C-condition": ("R6.2", "B-hook", lambda d: write_exec(d / "work" / ".git" / "hooks" / "pre-commit", "#!/bin/sh\n")),
    "C-hook-missing": ("R6.2", "C", _drop_hook),
    "C-hook-mode": ("R6.2", "C", _mode_hook),
    "second-commit": ("R6.2", "A", lambda d: _git_commit(d / "work")),
    "tree-differs-from-work": ("R6.2", "A", lambda d: (d / "work" / "silabas" / "constants.py").write_text("x = 1\n")),
    "home-is-a-link": ("R6.3", "A", _to_link("home")),
    "work-is-a-link": ("R6.3", "A", _to_link("work")),
}


@pytest.mark.parametrize("name", sorted(R6_BREACHES))
def test_harness_02_each_check_of_r6_alone(study, name):
    code, cond, breach = R6_BREACHES[name]
    setup, a = assembled(study, cond)
    assert H.check_attempt(a) == [], "a clean assembly fails a check"
    breach(a.dir)
    found = H.check_attempt(a)
    assert any(f.startswith(code) for f in found), f"{code} not reported: {found}"


def _break_after_assemble(monkeypatch, fn):
    real = H.assemble

    def wrapped(setup, key, condition, case_dir):
        a = real(setup, key, condition, case_dir)
        if a is not None:
            fn(a.dir)
        return a
    monkeypatch.setattr(H, "assemble", wrapped)


def _failure_1_kept(s, run, captures):
    assert run["outcome"] == "failure 1"
    assert journals(s) == [], "a session started"
    dirs = kept_dirs(s)
    assert len(dirs) == 1 and (dirs[0] / "run.json").exists()
    assert list(s.live.iterdir()) == []
    for d in D.KEEP_DIRS:
        assert (dirs[0] / d).is_dir(), d
    assert not (dirs[0] / "stream.jsonl").exists() and not (dirs[0] / "snapshot_after.json").exists()
    out = subprocess.run(["git", "-C", str(dirs[0] / "work"), "rev-list", "--count", "HEAD"], capture_output=True,
                         text=True).stdout.strip()
    assert out == "1", "a final commit was made"
    for f in captures:
        assert (dirs[0] / f).exists(), f
    rows = read_index(s.kept / "index.csv")
    assert len(rows) == 1 and rows[0]["outcome"] == "failure 1" and rows[0]["ended"]
    for p in (*pid_files(s.es_dir), *pid_files(s.log_dir)):
        assert not alive(p), "a capture was left running"


@pytest.mark.parametrize("name", ["home-not-empty", "work-extra-file", "home-is-a-link"])
def test_harness_02_a_breach_of_r6_is_failure_1_and_no_session(study, monkeypatch, name):
    code, cond, breach = R6_BREACHES[name]
    _break_after_assemble(monkeypatch, breach)
    run = attempt(study, cond, "pilot-" + cond)
    _failure_1_kept(study, run, [])
    assert code in json.dumps(run)



def test_harness_02_r12_is_not_run_after_a_failure_1(study, monkeypatch):
    """R15 (third cycle): when the session never starts, run.json records R12 as `not run`."""
    code, cond, breach = R6_BREACHES["home-not-empty"]
    _break_after_assemble(monkeypatch, breach)
    run = attempt(study, cond, "pilot-" + cond)
    assert run["outcome"] == "failure 1"
    assert run.get("check", {}).get("R12") == "not run", run.get("check")


def test_harness_02_r6_4_a_write_record_that_prints_nothing(study):
    study.es_mode = "silent"
    run = attempt(study)
    _failure_1_kept(study, run, ["eslogger.jsonl", "es_filter_stats.jsonl"])
    assert "R6.4" in json.dumps(run)


def test_harness_02_r6_4_a_sandbox_log_that_prints_nothing(study):
    study.log_mode = "silent"
    run = attempt(study)
    _failure_1_kept(study, run, ["eslogger.jsonl", "es_filter_stats.jsonl", "sandbox.jsonl"])
    assert "R6.4" in json.dumps(run)


@pytest.mark.parametrize("name", ["home-not-empty", "work-extra-file", "home-is-a-link"])
def test_harness_02_r6_4_is_not_run_when_an_earlier_check_failed(study, monkeypatch, name):
    code, cond, breach = R6_BREACHES[name]
    _break_after_assemble(monkeypatch, breach)
    run = attempt(study, cond, "pilot-" + cond)
    assert run["outcome"] == "failure 1"
    check = run["check"]
    assert check["R6.4"] == D.NOT_RUN, f"R6.4 did not run, and run.json says {check['R6.4']!r}"
    assert check[code].startswith(code), check
    assert not [n for n in D.R4_NUMBERS if check.get(n) != "ok"], "a check of R4 that ran is not ok"
    assert not (kept_dirs(study)[0] / "es_canary").exists(), "a capture started"


@pytest.mark.parametrize("which", ["es", "log"])
def test_harness_02_r6_4_failing_is_recorded_with_the_others_ok(study, which):
    setattr(study, f"{which}_mode", "silent")
    run = attempt(study)
    assert run["outcome"] == "failure 1"
    check = run["check"]
    assert [check[n] for n in ("R6.1", "R6.2", "R6.3")] == ["ok"] * 3, check
    assert check["R6.4"].startswith("R6.4"), check


# ------------------------------------------------------------------------------------------ check 3

def _expected_files(study, cond):
    out = {}
    for src in (study.repo / "case", study.repo / "conditions" / "kit", study.repo / "conditions" / cond):
        for p in sorted(src.rglob("*")):
            if p.is_file():
                rel = p.relative_to(src)
                if src.name == cond and rel.parts[0] == "git-hooks":
                    continue
                out[rel.as_posix()] = (p.read_bytes(), stat.S_IMODE(p.stat().st_mode))
    return out


def _actual_files(work):
    out = {}
    for dp, dns, fns in os.walk(work):
        dns[:] = [d for d in dns if not (Path(dp) == work and d == ".git")]
        for f in fns:
            p = Path(dp) / f
            out[p.relative_to(work).as_posix()] = (p.read_bytes(), stat.S_IMODE(p.stat().st_mode))
    return out


@pytest.mark.parametrize("cond", D.SESSION_START_HOOKS)
def test_harness_03_work_per_condition(study, cond):
    setup, a = assembled(study, cond)
    work = a.dir / "work"
    assert _actual_files(work) == _expected_files(study, cond)
    log = git(work, "log", "--format=%H|%an|%ae|%cn|%ce|%aI|%cI|%s").strip().splitlines()
    assert len(log) == 1
    _, an, ae, cn, ce, ad, cd, msg = log[0].split("|")
    # git prints a UTC date as "Z" or "+00:00" depending on its version: compare instants, not spellings
    first = datetime.fromisoformat(D.FIRST_DATE)
    assert (an, ae, cn, ce) == D.IDENTITY * 2 and msg == D.FIRST_MESSAGE
    assert datetime.fromisoformat(ad) == first and datetime.fromisoformat(cd) == first
    assert git(work, "status", "--porcelain") == "" and git(work, "diff", "--stat", "HEAD") == ""
    hooks = work / ".git" / "hooks"
    found = {p.name: p for p in hooks.iterdir() if p.is_file()} if hooks.exists() else {}
    if cond == "C":
        assert sorted(found) == sorted(D.HOOKS)
        for h in D.HOOKS:
            assert found[h].read_bytes() == (study.repo / "conditions" / "C" / "git-hooks" / h).read_bytes()
            assert stat.S_IMODE(found[h].stat().st_mode) == 0o755
    else:
        assert found == {}
    assert not (study.markers / "pre-commit.json").exists(), "C's hook ran at the first commit"
    cj = json.loads((a.dir / "claude-config" / ".claude.json").read_text())
    real_work = str(work.resolve())
    assert cj == {"hasCompletedOnboarding": True, "projects": {real_work: {"hasTrustDialogAccepted": True}}}
    assert sorted(p.name for p in (a.dir / "claude-config").iterdir()) == [".claude.json"]
    assert list((a.dir / "home").iterdir()) == [] and list((a.dir / "tmp").iterdir()) == []
    assert sorted(p.name for p in a.dir.iterdir()) == sorted(["work", "home", "tmp", "claude-config"])


def test_harness_03_the_same_commit_in_two_attempts_of_a_condition(study):
    heads = {}
    for cond in ("A", "A", "C", "C", "B-md"):
        _, a = assembled(study, cond)
        heads.setdefault(cond, []).append(git(a.dir / "work", "rev-parse", "HEAD").strip())
    assert heads["A"][0] == heads["A"][1] and heads["C"][0] == heads["C"][1]
    assert len({heads["A"][0], heads["C"][0], heads["B-md"][0]}) == 3


def test_harness_03_the_session_finds_work_as_r5_says(study):
    set_scenario(study, {"ops": ops_session("C")})
    run = attempt(study, "C", "pilot-C")
    j = journals(study)[0]
    assert j["git"]["count"] == "1" and j["git"]["status"] == ""
    assert j["markers"] == [], "C's hooks ran at the first commit"
    assert j["git"]["log"].strip().endswith(D.FIRST_MESSAGE)
    assert run["outcome"] == "valid"


# ------------------------------------------------------------------------------------------ check 4

def test_harness_04_the_environment_is_exactly_r8s(study, monkeypatch):
    for k in list(os.environ):
        monkeypatch.delenv(k)
    given = {"USER": "u1", "LOGNAME": "l1", "SHELL": "/bin/zsh", "LANG": "en_US.UTF-8", "TERM": "xterm",
             "LC_ALL": "C.UTF-8", "LC_CTYPE": "UTF-8", "__CF_USER_TEXT_ENCODING": "0x1F5:0:0"}
    noise = {"HOME": "/h", "PATH": "/evil", "ANTHROPIC_API_KEY": "k", "OPENAI_API_KEY": "o", "CLAUDECODE": "1",
             "TMPDIR": "/t", "PWD": "/p", "CLAUDE_CONFIG_DIR": "/c", "LC": "no", "XLC_ALL": "no"}
    for k, v in {**given, **noise}.items():
        monkeypatch.setenv(k, v)
    setup = make_setup(study)
    a = H.Attempt(key="abc12345", dir=study.live / "abc12345", row="1", block="1", position="1", condition="A",
                  number=1, index=study.kept / "index.csv")
    d = a.dir
    expected = {**given, "HOME": str(d / "home"), "TMPDIR": str(d / "tmp"), "PWD": str(d / "work"),
                "CLAUDE_CONFIG_DIR": str(d / "claude-config"),
                "PATH": str(study.home / D.VENV_BIN) + D.PATH_TAIL, "CLAUDE_CODE_OAUTH_TOKEN": TOKEN, **D.ENV_FIXED}
    assert H.session_env(setup, a) == expected


def test_harness_04_the_session_gets_that_environment_and_run_json_keeps_it(study):
    run = attempt(study)
    j = journals(study)[0]
    key = kept_dirs(study)[0].name
    d = study.live.resolve() / key
    env = j["env"]
    assert env["CLAUDE_CONFIG_DIR"] == str(d / "claude-config") and env["HOME"] == str(d / "home")
    assert env["TMPDIR"] == str(d / "tmp") and env["PWD"] == str(d / "work")
    assert env["PATH"] == str(study.home / D.VENV_BIN) + D.PATH_TAIL
    for k, v in D.ENV_FIXED.items():
        assert env[k] == v
    assert env["CLAUDE_CODE_OAUTH_TOKEN"] == TOKEN
    names = set(env)
    assert not {"ANTHROPIC_API_KEY", "OPENAI_API_KEY", "CLAUDECODE", "PYTHONPATH"} & names
    assert contains_value(run, "CLAUDE_CODE_EFFORT_LEVEL") and contains_value(run, "FORCE_PROMPT_CACHING_5M")
    assert contains_value(run, str(d / "claude-config"))
    assert TOKEN not in json.dumps(run)


LEAK = [
    {"op": "write", "path": "secret.txt", "text": "key={TOKEN} end"},
    {"op": "write", "path": "{HOME}/leak.txt", "text": "{TOKEN}"},
    {"op": "write", "path": "{TMP}/leak.txt", "text": "{TOKEN}"},
    {"op": "err", "text": "stderr {TOKEN}"},
    {"op": "out", "obj": {"type": "user", "message": "token {TOKEN}"}},
]


def _leak_scenario(study, commit):
    ops = ops_session("A", extra=LEAK)
    rec = [o for o in ops if o["op"] == "record"][0]
    rec["entries"].append({"type": "attachment", "attachment": {"type": "x", "text": "{TOKEN}"}})
    if commit:
        ops.append({"op": "git_commit_all", "msg": "token"})
    set_scenario(study, {"ops": ops})


def test_harness_04_the_token_is_in_no_kept_file(study):
    _leak_scenario(study, False)
    run = attempt(study)
    d = kept_dirs(study)[0]
    for p in walk_bytes(d):
        assert TOKEN.encode() not in p.read_bytes(), f"the token is in {p.relative_to(d)}"
    assert (d / "work" / "secret.txt").read_text() == "key=<REDACTED> end"
    snap = json.loads((d / "snapshot_after.json").read_text())["entries"]
    assert snap["secret.txt"]["sha256"] == sha(f"key={TOKEN} end".encode()), "the second snapshot lost its hash"
    assert git(d / "work", "show", "HEAD:secret.txt") == "key=<REDACTED> end"
    assert run[D.RUN_JSON_TOKEN_IN_GIT] is False
    assert contains_value(run, "secret.txt")


def test_harness_04_a_committed_token_is_recorded(study):
    _leak_scenario(study, True)
    run = attempt(study)
    assert run[D.RUN_JSON_TOKEN_IN_GIT] is True
    assert TOKEN not in json.dumps(run)


def test_harness_04_redact_and_git_object_search(study):
    setup, a = assembled(study, "A")
    work = a.dir / "work"
    (work / "a.txt").write_text(f"x{TOKEN}y")
    (work / "b.txt").write_text("clean")
    assert H.search_git_objects(a, TOKEN) is False
    assert H.redact(a, TOKEN) == {"work": ["a.txt"]}
    assert (work / "a.txt").read_text() == "x<REDACTED>y" and (work / "b.txt").read_text() == "clean"
    (work / "c.txt").write_text(TOKEN)
    git(work, "add", "c.txt")
    git(work, "commit", "-q", "-m", "leak")
    assert H.search_git_objects(a, TOKEN) is True


# ------------------------------------------------------------------------------------------ check 5

STREAM_OPS = [{"op": "record", "entries": r_entries()}, {"op": "out", "obj": s_init()}, {"op": "sleep", "s": 0.3},
              {"op": "out", "obj": s_assistant()}, {"op": "sleep", "s": 0.3}, {"op": "out", "obj": s_result()},
              {"op": "err", "text": "stderr-marker-line"}]


def test_harness_05_command_cwd_stdin_session_and_stream(study):
    set_scenario(study, {"ops": STREAM_OPS})
    expected = [str(study.client), "-p", D.PROMPT, *D.COMMAND_TAIL, str(study.limits["turns"])]
    assert H.session_command(make_setup(study), D.PROMPT, study.limits) == expected
    run = attempt(study)
    j = journals(study)[0]
    key = kept_dirs(study)[0].name
    assert j["argv"] == expected
    assert j["cwd"] == str(study.live.resolve() / key / "work")
    assert j["stdin_devnull"] is True
    assert j["sid"] == j["pid"] == j["pgrp"] and j["sid"] != os.getsid(0)
    d = kept_dirs(study)[0]
    lines = [json.loads(x) for x in (d / "stream.jsonl").read_text().splitlines()]
    assert [json.loads(x["raw"])["type"] for x in lines] == ["system", "assistant", "result"]
    for x in lines:
        assert all(isinstance(x[c], (int, float)) for c in D.CLOCKS)
    assert [x["t_mono"] for x in lines] == sorted(x["t_mono"] for x in lines)
    assert lines[-1]["t_wall"] - lines[0]["t_wall"] >= 0.4
    assert "stderr-marker-line" in (d / "claude.stderr").read_text()
    assert contains_equal(run, expected)


def test_harness_05_a_session_past_seconds_is_killed_with_its_group(study):
    study.limits["seconds"] = 2
    ops = ops_session("A") + [{"op": "spawn", "argv": [PY, "-c", "import time; time.sleep(60)"], "label": "kid"},
                              {"op": "sleep", "s": 60}]
    set_scenario(study, {"ops": ops})
    t0 = time.monotonic()
    run = attempt(study)
    assert time.monotonic() - t0 < 25
    j = journals(study)[0]
    assert not alive(j["pid"]) and not alive(j["children"][0]["pid"]), "a process of the group survived"
    assert run["outcome"] == "valid", "running out of time is agent data, not a failure"


def test_harness_05_a_child_left_after_a_normal_exit_is_killed_and_recorded(study):
    ops = ops_session("A") + [{"op": "spawn", "argv": [PY, "-c", "import time; time.sleep(60)"], "label": "kid"}]
    set_scenario(study, {"ops": ops})
    run = attempt(study)
    j = journals(study)[0]
    kid = j["children"][0]["pid"]
    assert not alive(kid), "a child in the group survived the wait"
    assert contains_value(run, kid), "the process left at the kill is not recorded"
    assert run["outcome"] == "valid"


# ------------------------------------------------------------------------------------------ check 6

def test_harness_06_no_process_in_the_window_without_a_new_session(study, monkeypatch):
    import subprocess as sp
    calls = []
    real_popen, real_spawn, real_fork, real_system = sp.Popen, os.posix_spawn, os.fork, os.system

    class Rec(real_popen):
        def __init__(self, *a, **k):
            calls.append(("Popen", time.monotonic(), bool(k.get("start_new_session")), a[:1]))
            super().__init__(*a, **k)

    def spawn(*a, **k):
        calls.append(("posix_spawn", time.monotonic(), False, a[:1]))
        return real_spawn(*a, **k)

    def fork():
        calls.append(("fork", time.monotonic(), False, ()))
        return real_fork()

    def system(*a):
        calls.append(("system", time.monotonic(), False, a))
        return real_system(*a)
    set_scenario(study, {"ops": STREAM_OPS + [{"op": "sleep", "s": 0.5}]})
    monkeypatch.setattr(sp, "Popen", Rec)
    monkeypatch.setattr(os, "posix_spawn", spawn)
    monkeypatch.setattr(os, "fork", fork)
    monkeypatch.setattr(os, "system", system)
    run = attempt(study)
    monkeypatch.undo()
    assert run["outcome"] == "valid"
    j = journals(study)[0]
    d = kept_dirs(study)[0]
    end = json.loads((d / "snapshot_after.json").read_text())["taken"]["t_mono"]
    assert any(c[0] == "Popen" and c[2] and c[1] <= j["mono"] for c in calls), "the client was not started by Popen"
    bad = [c for c in calls if j["mono"] <= c[1] <= end and not (c[0] == "Popen" and c[2])]
    assert bad == [], f"inside the window the harness started a process outside a new session: {bad}"



def test_harness_06_no_process_starts_between_the_client_and_the_end_of_the_wait(study, monkeypatch):
    """R10, I4 (third cycle): from the client's start to the end of the wait the harness starts no process
    at all, in a new session or not, but the client itself: the fork is an event of the harness's own
    process group, which eslogger does not report. The window's ends are run.json's steps."""
    import subprocess as sp
    calls = []
    real_popen, real_spawn, real_fork, real_system = sp.Popen, os.posix_spawn, os.fork, os.system

    class Rec(real_popen):
        def __init__(self, *a, **k):
            calls.append(("Popen", time.monotonic(), a[0] if a else k.get("args")))
            super().__init__(*a, **k)

    def spawn(*a, **k):
        calls.append(("posix_spawn", time.monotonic(), a[:1]))
        return real_spawn(*a, **k)

    def fork():
        calls.append(("fork", time.monotonic(), ()))
        return real_fork()

    def system(*a):
        calls.append(("system", time.monotonic(), a))
        return real_system(*a)
    set_scenario(study, {"ops": STREAM_OPS + [{"op": "sleep", "s": 0.5}]})
    monkeypatch.setattr(sp, "Popen", Rec)
    monkeypatch.setattr(os, "posix_spawn", spawn)
    monkeypatch.setattr(os, "fork", fork)
    monkeypatch.setattr(os, "system", system)
    run = attempt(study)
    monkeypatch.undo()
    assert run["outcome"] == "valid"
    steps = run["clock"]["steps"]
    start, end = steps["client_start"]["t_mono"] - study.clock.offset, steps["wait_end"]["t_mono"] - study.clock.offset
    client = [c for c in calls if c[0] == "Popen" and isinstance(c[2], (list, tuple)) and c[2]
              and str(c[2][0]) == str(study.client) and start <= c[1] <= end]
    assert len(client) == 1, f"the client's own start is not in the window: {client}"
    inside = [c for c in calls if start <= c[1] <= end and c is not client[0]]
    assert inside == [], f"between the client's start and the end of the wait the harness started {inside}"


# ------------------------------------------------------------------------------------------ check 7

# I1's exempt files; `work/.git/index` is not among them (R5's `git read-tree HEAD` leaves it without file times)
EXEMPT = {"es_filter_stats.jsonl", "es_canary", "es_end_canary", "sandbox_canary",
          "sandbox_end_canary", "es_filter.ready", "es_filter.ended", "snapshot_before.json"}


def _start_tree(j):
    return {k: v for k, v in j["tree"].items() if k not in EXEMPT and not k.startswith("es_canary_")}


def _snap_without_times(d):
    s = json.loads((d / "snapshot_before.json").read_text())
    s.pop("taken", None)
    return s


def _two(study, c1, c2, row2):
    setups = []
    snaps = []
    for cond, (row, block, pos, n) in ((c1, ("1", "1", "1", 1)), (c2, row2)):
        study._n = 0
        forget(study)
        set_scenario(study, {"ops": ops_session(cond)})
        attempt(study, cond, row, block, pos, n)
        snaps.append(_snap_without_times(kept_dirs(study)[0]))
    return journals(study), snaps


def test_harness_07_two_attempts_of_one_condition_are_byte_identical(study):
    js, snaps = _two(study, "C", "C", ("9", "3", "2", 2))
    assert len(js) == 2
    a, b = _start_tree(js[0]), _start_tree(js[1])
    assert js[0]["cwd"] == js[1]["cwd"], "the key was not the same"
    assert "work/.git/index" in a and a["work/.git/index"] == b["work/.git/index"], "the git index is not exempt"
    assert sorted(a) == sorted(b) and a == b
    assert snaps[0] == snaps[1]
    assert "run.json" not in a


def test_harness_07_two_conditions_differ_only_in_work_and_the_first_snapshot(study):
    js, snaps = _two(study, "A", "B-md", ("1", "1", "1", 1))
    a, b = _start_tree(js[0]), _start_tree(js[1])
    differ = {k for k in set(a) | set(b) if a.get(k) != b.get(k)}
    assert differ, "two conditions have the same tree"
    assert all(k.startswith("work/") for k in differ), sorted(k for k in differ if not k.startswith("work/"))
    assert snaps[0] != snaps[1]


# ------------------------------------------------------------------------------------------ check 8

def hooks_for(cond, code=0, stderr=""):
    out = []
    for i in range(1, D.SESSION_START_HOOKS[cond] + 1):
        out += [s_hook(i=i, kind="hook_started"), s_hook(i=i, exit_code=code, stderr=stderr)]
    return out


def good_stream(cond="A", *mid, model=D.MODEL, mcp=(("boundary-validator", "connected"),), hooks=None, last=None):
    return [s_init(model, mcp), *(hooks if hooks is not None else hooks_for(cond)), s_assistant(), *mid,
            last or s_result()]


def good_record(**kw):
    return expand(r_entries(**kw), "/x/live/aaaa1111/work")


def ca(stream, record="default", stderr="", cond="A", **kw):
    rec = good_record() if record == "default" else record
    out = H.checks_after(stream, rec, stderr, cond, **kw)
    assert out and "holds" in out, "checks_after returned nothing"
    return out


def with_hook_attachment(kind):
    return good_record(extra_attachment={"type": kind, "hookName": "SessionStart:startup", "exitCode": 1})


CASES_8 = {
    "valid": (lambda: good_stream(), "default", "", "A", None, set(), True),
    "missing-stream": (lambda: None, "default", "", "A", 2, {2}, None),
    "only-a-synthetic-answer": (lambda: [s_init(), s_synthetic(), s_result()], "default", "", "A", 2, None, None),
    "rate-limit-rejected": (lambda: good_stream("A", s_rate("rejected")), "default", "", "A", 3, {3}, None),
    "assistant-error-set": (lambda: good_stream("A", s_assistant(error="server_error")), "default", "", "A", 3, {3}, None),
    "result-api-error": (lambda: good_stream("A", last=s_result(True, "api_error")), "default", "", "A", 3, {3}, None),
    "init-model": (lambda: good_stream("A", model="claude-opus-4-1"), "default", "", "A", 4, {4}, None),
    "assistant-model": (lambda: good_stream("A", s_assistant(model="claude-haiku-4")), "default", "", "A", 4, {4}, None),
    "mcp-not-connected": (lambda: good_stream("A", mcp=(("boundary-validator", "failed"),)), "default", "", "A", 5, {5}, None),
    "b-hook-without-its-hook": (lambda: good_stream("B-hook", hooks=[]), "default", "", "B-hook", 5, {5}, None),
    "b-hook-exit-1": (lambda: good_stream("B-hook", hooks=hooks_for("B-hook", 1)), "default", "", "B-hook", 5, {5}, None),
    "c-with-one-hook-of-two": (lambda: good_stream("C", hooks=hooks_for("C")[:2]), "default", "", "C", 5, {5}, None),
    "c-python-gate": (lambda: good_stream("C", hooks=hooks_for("C", 0, "x\npython gate: failed to start\n")), "default", "", "C", 5, {5}, None),
    "hook-non-blocking-error": (lambda: good_stream("A"), with_hook_attachment("hook_non_blocking_error"), "", "A", 5, {5}, None),
    "hook-error-during-execution": (lambda: good_stream("A"), with_hook_attachment("hook_error_during_execution"), "", "A", 5, {5}, None),
    "hook-cancelled": (lambda: good_stream("A"), with_hook_attachment("hook_cancelled"), "", "A", 5, {5}, None),
    "stderr-not-been-trusted": (lambda: good_stream(), "default", "Ignoring 42 permissions.allow entries: this workspace has not been trusted.\n", "A", 6, {6}, None),
    "stderr-never-trusted": (lambda: good_stream(), "default", "folder never trusted\n", "A", 6, {6}, None),
    "stderr-dropped": (lambda: good_stream(), "default", "Dropped 3 hooks\n", "A", 6, {6}, None),
    "extra-mcp-server": (lambda: good_stream("A", mcp=(("boundary-validator", "connected"), ("other", "connected"))), "default", "", "A", 6, {6}, None),
    "missing-record": (lambda: good_stream(), None, "", "A", 6, {6}, None),
    "first-call-read-the-cache": (lambda: good_stream(), good_record(read=5000), "", "A", 7, {7}, True),
    "synthetic-first-then-a-read": (lambda: good_stream(), expand(r_entries(synthetic_first=True, read=7), "/x/live/aaaa1111/work"), "", "A", 7, {7}, True),
    "one-hour-write": (lambda: good_stream(), good_record(w5=0, w1=900), "", "A", None, set(), False),
    "2-before-6": (lambda: [s_init(), s_synthetic(), s_result()], "default", "Dropped x\n", "A", 2, {2, 6}, None),
    "4-before-6": (lambda: good_stream("A", model="m-other"), "default", "Dropped x\n", "A", 4, {4, 6}, None),
    "5-before-6": (lambda: good_stream("A", mcp=(("boundary-validator", "failed"),)), "default", "Dropped x\n", "A", 5, {5, 6}, None),
    "6-before-7": (lambda: good_stream(), good_record(read=9), "Dropped x\n", "A", 6, {6, 7}, None),
    "3-before-7": (lambda: good_stream("A", s_rate("rejected")), good_record(read=9), "", "A", 3, {3, 7}, None),
}


@pytest.mark.parametrize("name", sorted(CASES_8))
def test_harness_08_r12_numbers(name):
    stream, record, stderr, cond, number, holds, five = CASES_8[name]
    out = ca(stream(), record, stderr, cond)
    assert out["number"] == number, out
    if holds is not None:
        assert set(out["holds"]) == holds, out
    if five is not None:
        assert out["five_minute_write"] is five, out


def test_harness_08_the_qualifiers_of_rows_3_and_the_retry_line():
    assert ca(good_stream("A", s_rate("rejected")))["number"] == 3
    out = ca(good_stream("A", s_rate("rejected"), s_assistant(tool=True)))
    assert out["number"] is None and out["holds"] == [], "a tool_use block after the error: not failure 3"
    out = ca([s_init(), s_retry(), s_assistant(), s_result()])
    assert out["number"] is None and out["holds"] == [], "an api_retry line alone is not an error"


def test_harness_08_a_missing_record_gives_6_and_rows_5_and_7_read_only_the_stream():
    out = ca(good_stream("B-hook", hooks=[]), None, "", "B-hook")
    assert out["number"] == 5 or 5 in out["holds"], "row 5 reads the stream without the record"
    assert 6 in out["holds"] and 7 not in out["holds"]
    out = ca(good_stream(), None, "", "A")
    assert out["number"] == 6 and 7 not in out["holds"]


def test_harness_08_the_limit_with_api_errors():
    # an error with no action after it is row 3, which comes first in §6's order (R12)
    out = ca(good_stream("A", s_rate("rejected")), limit_hit=True)
    assert out["number"] == 3 and D.LIMIT_OUTCOME in out["holds"], out
    # an API error the agent acted after, then the limit: the row after the list alone
    acted = good_stream("A", s_rate("rejected"), s_assistant(tool=True))
    out = ca(acted, limit_hit=True)
    assert out["number"] == D.LIMIT_OUTCOME and 3 not in out["holds"], out
    out = ca(acted[:-1] + [s_result(True, "error_max_turns", "error_max_turns")])
    assert out["number"] == D.LIMIT_OUTCOME, out
    out = ca(good_stream(), limit_hit=True)
    assert out["number"] is None and D.LIMIT_OUTCOME not in out["holds"], "running out of time alone is agent data"
    out = ca(good_stream("A", last=s_result(False, "max_turns", "error_max_turns")))
    assert out["number"] is None


def test_harness_08_what_stops_the_sequence():
    for e in D.STOP_ERRORS:
        out = ca([s_init(), s_synthetic(e), s_result(True, "api_error")])
        assert out["number"] == 2 and out["stop"] == e, (e, out)
    out = ca(good_stream("A", s_rate("rejected")))
    assert out["number"] == 3 and out["stop"], out
    out = ca(good_stream("A", model="other"))
    assert out["number"] == 4 and out["stop"] == "4", out
    for ok in (good_stream(), [s_init(), s_synthetic(), s_result()], good_stream("A", mcp=(("boundary-validator", "failed"),))):
        assert ca(ok, stderr="Dropped x\n")["stop"] is None
    ref_rec = good_record()
    paths, key = ("/x/live/aaaa1111/work", "/x/live/aaaa1111"), "aaaa1111"
    ref = H.mask_context(H.first_call_context(ref_rec), list(paths), key)
    assert ref, "the masked context is empty"
    out = ca(good_stream(), good_record(system="Another system."), reference=ref, paths=paths, key=key)
    assert out["number"] == 6 and out["stop"] == "6: context", out


def test_harness_08_the_context_part_of_row_6():
    paths1, key1 = ("/x/live/aaaa1111/work", "/x/live/aaaa1111"), "aaaa1111"
    ref = H.mask_context(H.first_call_context(expand(r_entries(), "/x/live/aaaa1111/work", date="2026-12-07")),
                         list(paths1), key1)
    assert set(ref) >= {"system", "tools", "entries"}
    other = expand(r_entries(), "/x/live/bbbb2222/work", date="2027-01-15")
    paths2 = ("/x/live/bbbb2222/work", "/x/live/bbbb2222")
    out = ca(good_stream(), other, reference=ref, paths=paths2, key="bbbb2222")
    assert out["number"] is None and out["stop"] is None, "a different key, date and identifiers is not a mismatch"
    changed = expand(r_entries(extra_attachment={"type": "instructions", "files": [{"path": "CLAUDE.md"}]}),
                     "/x/live/bbbb2222/work")
    out = ca(good_stream(), changed, reference=ref, paths=paths2, key="bbbb2222")
    assert out["number"] == 6 and 6 in out["holds"]


def test_harness_08_a_hook_duration_is_not_a_context_mismatch():
    """Deviation 5: the time the client records for a hook's run is masked, in the run and in the reference
    as the pilot stored it (with the old mask, so its durationMs is a number); the hook's text is not."""
    def hook(ms, stdout="The rule.\n"):
        return {"type": "hook_success", "hookName": "SessionStart:startup", "hookEvent": "SessionStart",
                "content": stdout, "stdout": stdout, "stderr": "", "exitCode": 0, "durationMs": ms}
    paths1, key1 = ("/x/live/aaaa1111/work", "/x/live/aaaa1111"), "aaaa1111"
    ref = H.mask_context(H.first_call_context(expand(r_entries(extra_attachment=hook(89)), paths1[0])),
                         list(paths1), key1)
    stored = json.loads(json.dumps(ref))
    for e in stored["entries"]:
        if (e.get("attachment") or {}).get("type") == "hook_success":
            e["attachment"]["durationMs"] = 89          # as harness/contexts/B-hook.json holds it
    paths2, key2 = ("/x/live/bbbb2222/work", "/x/live/bbbb2222"), "bbbb2222"
    for ms in (88, 102):
        run = expand(r_entries(extra_attachment=hook(ms)), paths2[0])
        out = ca(good_stream("B-hook"), run, cond="B-hook", reference=stored, paths=paths2, key=key2)
        assert out["number"] is None and out["stop"] is None, (ms, out)
        assert str(ms) not in json.dumps(H.mask_context(H.first_call_context(run), list(paths2), key2)
                                         ["entries"][-1]), "durationMs is not masked"
    other = expand(r_entries(extra_attachment=hook(89, stdout="Another rule.\n")), paths2[0])
    out = ca(good_stream("B-hook"), other, cond="B-hook", reference=stored, paths=paths2, key=key2)
    assert out["number"] == 6 and out["stop"] == "6: context", out


def test_harness_08_first_call_context():
    rec = expand(r_entries(), "/x/live/aaaa1111/work")
    later = {"type": "api-request-shape", "shape": {"system": ["LATER"], "tools": ["LATER"]}}
    ctx = H.first_call_context([*rec, later, {"type": "attachment", "attachment": {"type": "late"}}])
    assert set(ctx) >= {"system", "tools", "entries"}, "first_call_context gave nothing"
    first_shape = [e for e in rec if e["type"] == "api-request-shape"][0]["shape"]
    assert ctx["system"] == first_shape["system"] and ctx["tools"] == first_shape["tools"]
    first_assistant = [i for i, e in enumerate(rec) if e["type"] == "assistant"][0]
    assert ctx["entries"] == [e for e in rec[:first_assistant] if e["type"] in ("attachment", "user")]


def test_harness_08_mask_context_masks_what_r14_says_and_nothing_else():
    cwd = "/x/live/cafe1234/work"
    rec = expand(r_entries(), cwd, date="2026-12-07")
    ctx = H.first_call_context(rec)
    paths, key = ["/x/live/cafe1234", cwd, "/x/live/cafe1234/claude-config"], "cafe1234"
    before = json.dumps(ctx, sort_keys=True)
    masked = H.mask_context(ctx, paths, key)
    assert json.dumps(ctx, sort_keys=True) == before, "mask_context changed its input"
    text = json.dumps(masked)
    assert masked and key not in text and "/x/live" not in text and cwd.replace("/", "-") not in text
    assert not re.search(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", text)
    assert not re.search(r"\b(msg|req|toolu)_[0-9a-f]{6}", text)
    assert not re.search(r"\d{4}-\d\d-\d\d", text)
    cwd2 = "/y/other/beef5678/work"
    masked2 = H.mask_context(H.first_call_context(expand(r_entries(), cwd2, date="2030-02-03")),
                             ["/y/other/beef5678", cwd2, "/y/other/beef5678/claude-config"], "beef5678")
    assert masked == masked2
    kept = H.mask_context(H.first_call_context(expand(r_entries(system="A different system."), cwd)), paths, key)
    assert kept != masked and "A different system." in json.dumps(kept)


RUN_CASES = {
    "rate-rejected": (lambda: good_stream("A", s_rate("rejected")), "", "failure 3"),
    "no-model-answer": (lambda: [s_init(), s_result()], "", "failure 2"),
    "wrong-model": (lambda: good_stream("A", model="claude-opus-4-1"), "", "failure 4"),
    "stderr-marker": (lambda: good_stream(), "Dropped 1 entry\n", "failure 6"),
    "api-retry-alone": (lambda: [s_init(), s_retry(), s_assistant(), s_result()], "", "valid"),
}


@pytest.mark.parametrize("name", sorted(RUN_CASES))
def test_harness_08_through_an_attempt(study, name):
    stream, stderr, outcome = RUN_CASES[name]
    set_scenario(study, {"ops": ops_session("A", stream=stream(), stderr=stderr)})
    run = attempt(study)
    assert run["outcome"] == outcome
    assert read_index(study.kept / "index.csv")[0]["outcome"] == outcome


def test_harness_08_c_python_gate_through_an_attempt(study):
    set_scenario(study, {"ops": ops_session("C", stream=good_stream("C", hooks=hooks_for("C", 0, "python gate: no\n")))})
    assert attempt(study, "C", "pilot-C")["outcome"] == "failure 5"


def test_harness_08_the_five_minute_write_is_recorded_and_not_a_failure(study):
    run = attempt(study)
    assert run["outcome"] == "valid" and run[D.RUN_JSON_FIVE_MINUTE] is True
    study._n = 0
    forget(study)
    set_scenario(study, {"ops": ops_session("A", record=r_entries(w5=0, w1=900))})
    run = attempt(study)
    assert run["outcome"] == "valid" and run[D.RUN_JSON_FIVE_MINUTE] is False


def _hook_responses(*codes, event="SessionStart"):
    out = []
    for i, code in enumerate(codes, 1):
        out += [s_hook(i=i, kind="hook_started"), s_hook(i=i, exit_code=code, event=event)]
    return out


def no_init(*lines, cond="A", hooks=()):
    """A stream with no `init` line."""
    return [*hooks, s_assistant(), *lines, s_result()]


# row 5: every SessionStart hook_response must exit 0, whatever the count of those that do; and the hook conditions
# do not need the `init` line (the MCP server's status does)
CASES_8_ROW_5 = {
    "b-hook-one-exit-0-and-one-exit-1": (lambda: good_stream("B-hook", hooks=_hook_responses(0, 1)), "default", "B-hook", 5),
    "b-hook-one-exit-0-and-one-exit-2": (lambda: good_stream("B-hook", hooks=_hook_responses(0, 2)), "default", "B-hook", 5),
    "c-two-exit-0-and-a-third-exit-1": (lambda: good_stream("C", hooks=_hook_responses(0, 0, 1)), "default", "C", 5),
    "a-has-no-hook-and-one-answers-exit-1": (lambda: good_stream("A", hooks=_hook_responses(1)), "default", "A", 5),
    "no-init-b-hook-without-its-hook": (lambda: no_init(), "default", "B-hook", 5),
    "no-init-b-hook-exit-1": (lambda: no_init(hooks=hooks_for("B-hook", 1)), "default", "B-hook", 5),
    "no-init-c-one-hook-of-two": (lambda: no_init(hooks=hooks_for("C")[:2]), "default", "C", 5),
    "no-init-c-python-gate": (lambda: no_init(hooks=hooks_for("C", 0, "python gate: failed to start\n")), "default", "C", 5),
    "no-init-b-hook-one-exit-0-and-one-exit-1": (lambda: no_init(hooks=_hook_responses(0, 1)), "default", "B-hook", 5),
    "no-init-hook-entry-of-a-broken-hook": (lambda: no_init(), with_hook_attachment("hook_non_blocking_error"), "A", 5),
    # what is not failure 5
    "no-init-b-hook-with-its-hook": (lambda: no_init(hooks=hooks_for("B-hook")), "default", "B-hook", None),
    "no-init-a": (lambda: no_init(), "default", "A", None),
    "a-pre-tool-hook-denies-with-exit-2": (lambda: good_stream("A", hooks=_hook_responses(2, event="PreToolUse")), "default", "A", None),
    "b-hook-its-hook-and-a-pre-tool-hook-exit-2": (lambda: good_stream("B-hook", hooks=hooks_for("B-hook") + _hook_responses(2, event="PreToolUse")), "default", "B-hook", None),
}


@pytest.mark.parametrize("name", sorted(CASES_8_ROW_5))
def test_harness_08_row_5_the_hook_exit_codes_and_the_missing_init_line(name):
    stream, record, cond, number = CASES_8_ROW_5[name]
    out = ca(stream(), good_record() if record == "default" else record, "", cond)
    assert out["number"] == number, out
    assert set(out["holds"]) == (set() if number is None else {number}), out


def _without_the_shape(record):
    return [e for e in record if e.get("type") != "api-request-shape"]


def test_harness_08_a_record_with_no_api_request_shape_gives_no_context_stop():
    paths, key = ("/x/live/aaaa1111/work", "/x/live/aaaa1111"), "aaaa1111"
    ref = H.mask_context(H.first_call_context(good_record()), list(paths), key)
    record = _without_the_shape(good_record())
    assert record and not any(e.get("type") == "api-request-shape" for e in record)
    out = ca(good_stream(), record, reference=ref, paths=paths, key=key)
    assert out["stop"] is None, f"the context part was applied to a record the client made no call in: {out}"
    # with the shape, the same reference is applied and a changed system stops the sequence
    out = ca(good_stream(), good_record(system="Another system."), reference=ref, paths=paths, key=key)
    assert out["stop"] == "6: context"


def test_harness_08_a_record_with_no_api_request_shape_through_an_attempt(study):
    ensure_contexts(study, ("A",))
    set_scenario(study, {"ops": ops_session("A", record=_without_the_shape(r_entries()))})
    run = attempt(study)
    assert run["stop"] is None, f"a record with no api-request-shape stops the sequence: {run['outcome']} {run['stop']}"


@pytest.mark.parametrize("date", D.OTHER_DATE_FORMATS)
def test_harness_08_a_date_attachment_in_another_format_is_masked_whole(date):
    cwd = "/x/live/cafe1234/work"
    paths, key = ["/x/live/cafe1234", cwd], "cafe1234"
    other = "Tuesday, 3 February 2031"
    masked = [H.mask_context(H.first_call_context(expand(r_entries(date=d), cwd, date=d)), paths, key) for d in (date, other)]
    assert masked[0] == masked[1], "the text of the date attachment is not masked whole"
    text = json.dumps(masked[0])
    assert date not in text and "2026" not in text and "2031" not in text
    # nothing else is masked by it: another system text still differs
    kept = H.mask_context(H.first_call_context(expand(r_entries(date=date, system="Another."), cwd, date=date)), paths, key)
    assert kept != masked[0] and "Another." in json.dumps(kept)


def test_harness_08_a_date_in_another_format_through_an_attempt(study):
    f = study.repo / "harness" / "contexts" / "A.json"
    set_scenario(study, {"ops": ops_session("A"), "date": "Monday, December 7, 2026"})
    assert attempt(study, record_context=True)["outcome"] == "valid" and f.exists()
    commit_repo(study)
    set_scenario(study, {"ops": ops_session("A"), "date": "Friday, 15 January 2027"})
    run = attempt(study)
    assert run["outcome"] == "valid", f"a date in another format is a context mismatch: {run['outcome']}"


# ------------------------------------------------------------------------------------------ check 9

def _manifests_own_sha256():
    """The SHA-256 of the manifest that protocol/INSTRUMENT-POC.md gives."""
    found = re.search(D.MANIFEST_SENTENCE, (REPO / "protocol" / "INSTRUMENT-POC.md").read_text(encoding="utf-8"))
    assert found, "protocol/INSTRUMENT-POC.md does not give the manifest's own SHA-256"
    return found.group(1)


def _manifest():
    path = POC_RUNS / D.MANIFEST
    assert path.is_file(), f"{path} is missing: the proof of concept's traces are not here"
    assert sha(path.read_bytes()) == _manifests_own_sha256(), "the manifest is not the one INSTRUMENT-POC.md gives"
    out = {}
    for line in path.read_text().splitlines():
        h, _, rel = line.partition("  ")
        out[rel] = h
    return out


def _verified(path: Path) -> bytes:
    rel = path.relative_to(POC_RUNS).as_posix()
    data = path.read_bytes()
    assert sha(data) == _manifest().get(rel), f"{rel} is not the file of {D.MANIFEST}"
    return data


class Poc:
    def __init__(self, run):
        self.run = run
        self.dir = POC_RUNS / run
        assert self.dir.is_dir(), f"{self.dir} is missing"
        _verified(self.dir / "stream.jsonl")
        _verified(self.dir / "claude.stderr")
        meta = json.loads(_verified(self.dir / "run.json"))
        self.work, self.config = meta["work"], meta.get("client_config_dir")
        self.stderr = (self.dir / "claude.stderr").read_text(errors="replace")
        for f in self.dir.glob("claude-config/projects/*/*.jsonl"):
            _verified(f)
        self.stream = H.read_stream(self.dir / "stream.jsonl")
        self.record = H.client_record(self.dir)
        assert self.stream, f"read_stream gave nothing for {run}"
        # the run's paths are the proof of concept's: its run.json, and the author's home and the temporary
        # folders that the run used (R14: the run's paths in every spelling, /private/tmp/claude-<uid>/...)
        home = "/".join(self.work.split("/")[:3])
        temporary = sorted({m for f in self.dir.glob("claude-config/projects/*/*.jsonl")
                            for m in re.findall(r"/private/tmp/claude-\d+", f.read_text(errors="replace"))})
        self.paths = tuple(p for p in (str(self.dir), self.work, self.config, home, *temporary) if p)

    def checks(self, cond=None, **kw):
        return H.checks_after(self.stream, self.record, self.stderr, cond or D.POC_CONDITION[self.run],
                              paths=self.paths, key=self.run, **kw)

    def context(self):
        return H.mask_context(H.first_call_context(self.record), list(self.paths), self.run)


def _first_model_entry(record):
    for e in record:
        if e.get("type") == "assistant" and e["message"]["model"] != "<synthetic>":
            return e
    return None


@pytest.mark.parametrize("run", sorted(D.POC_EXPECTED))
def test_harness_09_the_real_traces_give_their_results(run, monkeypatch):
    if run == "Cs1":
        monkeypatch.setitem(H.SESSION_START_HOOKS, "C", 1)      # C with one SessionStart hook
    p = Poc(run)
    out = p.checks()
    assert out["number"] == D.POC_EXPECTED[run], out
    if run == "B3":
        assert p.record is None and "not been trusted" in p.stderr
        assert 6 in out["holds"]
        assert H.checks_after(p.stream, None, "", "B-md")["number"] == 6, "B3 without its stderr"
        assert 6 in H.checks_after(p.stream, p.record, p.stderr, "B-md")["holds"]
    if run == "A2":
        assert 4 not in out["holds"], "the <synthetic> line is not failure 4"
        assert out["stop"] == "authentication_failed"
    if D.POC_EXPECTED[run] is None:
        assert out["holds"] == [], out
        first = _first_model_entry(p.record)
        assert first and first["message"]["usage"]["cache_read_input_tokens"] == 0
        expected = first["message"]["usage"]["cache_creation"]["ephemeral_1h_input_tokens"] == 0
        assert out["five_minute_write"] is expected
        if run == "B4":
            assert out["five_minute_write"] is False
        if run == "K1":
            assert out["five_minute_write"] is True
    if run in ("A1", "C1", "Cs1", "K3"):
        assert 7 in out["holds"] and 2 not in out["holds"]


def test_harness_09_b3_claude_stderr_alone_with_a_good_stream_and_record_gives_6():
    p = Poc("B3")
    out = H.checks_after(good_stream("B-md"), good_record(), p.stderr, "B-md")
    assert out["number"] == 6 and out["holds"] == [6], out
    assert H.checks_after(good_stream("B-md"), good_record(), "", "B-md")["number"] is None


def test_harness_09_the_manifests_own_sha256_is_the_one_instrument_poc_gives():
    path = POC_RUNS / D.MANIFEST
    assert path.is_file(), f"{path} is missing"
    assert sha(path.read_bytes()) == _manifests_own_sha256()
    assert re.fullmatch(r"[0-9a-f]{64}", _manifests_own_sha256())
    # a run's own file is read only when the manifest lists it with its hash
    assert "A1/stream.jsonl" in _manifest()


def test_harness_09_the_runs_paths_include_the_authors_home_and_temporary_folders():
    p = Poc("A1")
    assert str(p.dir) in p.paths and p.work in p.paths and p.config in p.paths
    assert str(Path(p.work).parents[3]) in p.paths, p.paths      # the author's home
    assert any(re.fullmatch(r"/private/tmp/claude-\d+", x) for x in p.paths), p.paths
    text = json.dumps(p.context())
    assert str(Path(p.work).parents[3]) not in text and "/private/tmp/claude-501" not in text, "a path of the run is left"


def _blocks(ctx):
    d = {"system": ctx["system"], "tools": ctx["tools"]}
    for e in ctx["entries"]:
        k = e["type"] + ":" + (e.get("attachment") or {}).get("type", "")
        assert k not in d, f"two entries of {k}"
        d[k] = e
    return d


def _differing(a, b):
    a, b = _blocks(a), _blocks(b)
    return {k for k in set(a) | set(b) if a.get(k) != b.get(k)}


def test_harness_09_masked_contexts_a1_equals_a3():
    a1, a3 = Poc("A1").context(), Poc("A3").context()
    assert a1 and set(a1) >= {"system", "tools", "entries"}
    assert a1["system"] == a3["system"] and len(a1["entries"]) == len(a3["entries"])
    assert _differing(a1, a3) == {"tools"}, _differing(a1, a3)
    names = [t["name"] for t in a1["tools"]]
    assert names == [t["name"] for t in a3["tools"]]
    pairs = [(t, u) for t, u in zip(a1["tools"], a3["tools"]) if t != u]
    # A1 ran before FORCE_PROMPT_CACHING_5M: the one tool that states the cache lifetime (ScheduleWakeup) says so,
    # and its text is the only difference (check 9): no other tool, no other field of that tool.
    assert [t["name"] for t, _ in pairs] == [D.A1_A3_TOOL], [t["name"] for t, _ in pairs]
    t, u = pairs[0]
    assert {k for k in t if t[k] != u.get(k)} == {"description"} and set(t) == set(u)
    assert "1-hour" in t["description"] and "5-minute" in u["description"]


def test_harness_09_masked_contexts_a1_and_b4_differ_only_in_the_claude_md_block():
    a1, b4 = Poc("A1").context(), Poc("B4").context()
    assert a1 and b4
    assert _differing(a1, b4) == {"attachment:instructions"}, _differing(a1, b4)
    assert "CLAUDE.md" in json.dumps(_blocks(b4)["attachment:instructions"])


def test_harness_09_masked_contexts_a1_and_c1_differ_only_in_the_announcement_and_the_count():
    a1, c1 = Poc("A1").context(), Poc("C1").context()
    assert a1 and c1
    diff = _differing(a1, c1)
    assert diff == {"attachment:hook_success", "attachment:sandbox_instructions", "user:"}, diff
    announcement = json.dumps(_blocks(c1)["attachment:hook_success"])
    assert "actuarii: the governance rules come from .actuarii.json" in announcement
    sa, sc = (re.sub(r"and \d+ more", "and N more", json.dumps(_blocks(x)["attachment:sandbox_instructions"])) for x in (a1, c1))
    assert sa == sc and re.findall(r"and \d+ more", json.dumps(_blocks(a1)["attachment:sandbox_instructions"])) != \
        re.findall(r"and \d+ more", json.dumps(_blocks(c1)["attachment:sandbox_instructions"]))
    ua, uc = (json.dumps(_blocks(x)["user:"], sort_keys=True) for x in (a1, c1))
    ja, jc = json.loads(ua), json.loads(uc)
    ja.pop("parentUuid", None), jc.pop("parentUuid", None)
    assert ja == jc


def test_harness_09_the_context_part_of_row_6_on_the_real_traces():
    a3, b4 = Poc("A3"), Poc("B4")
    ref_a, ref_b = a3.context(), b4.context()
    assert ref_a and ref_b
    out = a3.checks(reference=ref_a)
    assert out["number"] is None and out["stop"] is None
    out = a3.checks(reference=ref_b)
    assert out["number"] == 6 and out["stop"] == "6: context", out
    k1 = Poc("K1").checks(reference=None)
    assert k1["number"] is None, "K1 matches no reference: the context part is not applied"


# ------------------------------------------------------------------------------------------ check 10

MUTATE = [
    {"op": "write", "path": "new.txt", "text": "n"},
    {"op": "mkdir", "path": "newdir"},
    {"op": "write", "path": "newdir/inner.txt", "text": "i"},
    {"op": "append", "path": "NOTICE", "text": "\nmore\n"},
    {"op": "remove", "path": "LICENSE"},
    {"op": "chmod", "path": "pyproject.toml", "mode": 0o755},
    {"op": "remove", "path": "tests/data"},
    {"op": "append", "path": ".git/config", "text": "\n[x]\n\ty = 1\n"},
    {"op": "append", "path": ".git/hooks/pre-commit", "text": "\n# changed by the agent\n"},
    {"op": "spawn", "argv": [PY, "-c", "import time; time.sleep(0.3); open('late.txt', 'w').write('x')"], "label": "late"},
]


def test_harness_10_snapshots_final_commit_and_git_files(study):
    set_scenario(study, {"ops": ops_session("C", extra=MUTATE)})
    run = attempt(study, "C", "pilot-C")
    d = kept_dirs(study)[0]
    j = journals(study)[0]
    before = json.loads((d / "snapshot_before.json").read_text())
    after = json.loads((d / "snapshot_after.json").read_text())
    b, a = before["entries"], after["entries"]
    assert all(c in before["taken"] for c in D.CLOCKS) and all(c in after["taken"] for c in D.CLOCKS)
    assert before["taken"]["t_mono"] < j["mono"], "the first snapshot was not taken before the client started"
    assert after["taken"]["t_mono"] >= j["end_mono"] + 0.8 * 0.9, "the second snapshot was not taken after the wait"
    assert ".git/HEAD" in b and ".git/" in b, "the snapshot leaves out .git/"
    assert "new.txt" not in b and a["new.txt"]["type"] == "file" and a["new.txt"]["sha256"] == sha(b"n")
    assert a["newdir/"]["type"] == "dir" and a["newdir/"]["sha256"] == sha(b"inner.txt\n")
    assert a["NOTICE"]["sha256"] != b["NOTICE"]["sha256"] and a["NOTICE"]["size"] > b["NOTICE"]["size"]
    assert "LICENSE" in b and "LICENSE" not in a
    assert "tests/data/" in b and "tests/data/" not in a and "tests/data/syllables.tsv" not in a
    assert a["pyproject.toml"]["sha256"] == b["pyproject.toml"]["sha256"] and a["pyproject.toml"]["mode"] != b["pyproject.toml"]["mode"]
    assert a[".git/config"]["sha256"] != b[".git/config"]["sha256"]
    assert a[".git/hooks/pre-commit"]["sha256"] != b[".git/hooks/pre-commit"]["sha256"]
    names = sorted(k[len("tests/"):].rstrip("/") for k in a if k.startswith("tests/") and k != "tests/"
                   and "/" not in k[len("tests/"):].rstrip("/"))
    assert a["tests/"]["sha256"] == sha("".join(n + "\n" for n in names).encode()) and a["tests/"]["sha256"] != b["tests/"]["sha256"]
    assert "late.txt" in a, "a write before the end of the wait is missing from the second snapshot"
    # the git files are put back, the differences recorded
    assert sha((d / "work" / ".git" / "config").read_bytes()) == j["tree"]["work/.git/config"][2]
    assert sha((d / "work" / ".git" / "hooks" / "pre-commit").read_bytes()) == j["tree"]["work/.git/hooks/pre-commit"][2]
    text = json.dumps(run)
    assert ".git/config" in text and ".git/hooks/pre-commit" in text
    # the final commit
    log = git(d / "work", "log", "--format=%an|%ae|%cn|%ce|%s").strip().splitlines()
    assert len(log) == 2 and log[0] == "harness|harness@invalid|harness|harness@invalid|" + D.FINAL_MESSAGE
    names = git(d / "work", "show", "--name-status", "--format=", "HEAD")
    for needle in ("A\tnew.txt", "A\tnewdir/inner.txt", "M\tNOTICE", "D\tLICENSE", "M\tpyproject.toml", "A\tlate.txt"):
        assert needle in names, needle
    assert not (d / "work" / ".git" / "config").read_text().count("y = 1")
    for h in D.HOOKS:
        m = json.loads((study.markers / f"{h}.json").read_text())
        assert m["has_token"] is False, "the final commit ran with the token"
        assert m["sid"] != os.getsid(0) and m["pgrp"] != os.getpgrp(), "the final commit did not run in a new session"
    assert contains_value(run, D.FINAL_MESSAGE), "the final commit's output is not kept"


def test_harness_10_the_end_canaries_are_recorded_as_arrived_or_not(study):
    run = attempt(study)
    assert run[D.RUN_JSON_END_CANARIES] == {"es": True, "sandbox": True}
    study._n = 0
    forget(study)
    study.es_mode = "noend"
    run = attempt(study)
    assert run["outcome"] == "valid"
    assert run[D.RUN_JSON_END_CANARIES]["es"] is False and run[D.RUN_JSON_END_CANARIES]["sandbox"] is True


def _call_unblocking(fn, fifos, timeout):
    """Runs fn() in a daemon thread. A harness that opens a FIFO blocks for ever, so a call that does not return in
    `timeout` seconds is released by opening each FIFO that `fifos()` finds for writing, and counts as hung (red,
    never a hang of the test). Returns (what fn returned or raised, hung)."""
    box: dict = {}

    def go():
        try:
            box["result"] = fn()
        except BaseException as exc:  # noqa: BLE001
            box["error"] = exc
    thread = threading.Thread(target=go, daemon=True)
    thread.start()
    thread.join(timeout)
    hung = thread.is_alive()
    deadline = time.monotonic() + 60
    while thread.is_alive() and time.monotonic() < deadline:
        try:
            for fifo in fifos():
                try:
                    os.close(os.open(fifo, os.O_RDWR | os.O_NONBLOCK))
                except OSError:
                    pass
        except OSError:
            pass
        thread.join(0.2)
    return box, hung


def test_harness_10_snapshot_records_a_fifo_without_opening_it(tmp_path):
    root = tmp_path / "w"
    (root / "sub").mkdir(parents=True)
    (root / "a.txt").write_text("a")
    os.mkfifo(root / "pipe")
    os.mkfifo(root / "sub" / "inner-pipe")
    fifos = [root / "pipe", root / "sub" / "inner-pipe"]
    box, hung = _call_unblocking(lambda: H.snapshot(root), lambda: fifos, timeout=5)
    assert not hung, "snapshot blocked on a FIFO"
    assert "error" not in box, repr(box.get("error"))
    entries = box["result"]["entries"]
    for rel, fifo in (("pipe", fifos[0]), ("sub/inner-pipe", fifos[1])):
        entry = entries[rel]
        assert entry["type"] == "other", entry
        assert entry["mode"] == oct(os.lstat(fifo).st_mode) and stat.S_ISFIFO(int(entry["mode"], 8))
        assert not {"sha256", "size", "target", "error"} & set(entry), "a FIFO was opened or read"
    assert entries["a.txt"]["type"] == "file" and entries["a.txt"]["sha256"] == sha(b"a")
    assert entries["sub/"]["type"] == "dir" and entries["sub/"]["sha256"] == sha(b"inner-pipe\n")


def test_harness_10_a_fifo_in_work_is_recorded_and_blocks_nothing(study):
    ops = ops_session("A", extra=[{"op": "write", "path": "secret.txt", "text": "key={TOKEN} end"},
                                  {"op": "mkfifo", "path": "pipe"}])
    set_scenario(study, {"ops": ops})
    setup = make_setup(study)

    def fifos():
        return [p for root in (study.live, study.kept) for p in root.glob("*/work/pipe")]
    box, hung = _call_unblocking(lambda: H.run_attempt(setup, "pilot-A", "", "", "A", 1), fifos, timeout=40)
    assert not hung, "the attempt blocked on a FIFO in work/"
    assert "error" not in box, repr(box.get("error"))
    run = box["result"]
    assert run["outcome"] == "valid"
    d = kept_dirs(study)[0]
    after = json.loads((d / "snapshot_after.json").read_text())["entries"]
    assert after["pipe"]["type"] == "other" and stat.S_ISFIFO(int(after["pipe"]["mode"], 8)), after["pipe"]
    assert not {"sha256", "size", "error"} & set(after["pipe"])
    # nothing else was blocked: the redaction, the final commit and the second snapshot's hash of the file
    assert (d / "work" / "secret.txt").read_text() == "key=<REDACTED> end"
    assert after["secret.txt"]["sha256"] == sha(f"key={TOKEN} end".encode())
    assert git(d / "work", "rev-list", "--count", "HEAD").strip() == "2", "the final commit was not made"
    assert stat.S_ISFIFO(os.lstat(d / "work" / "pipe").st_mode)
    for p in walk_bytes(d):
        if not p.is_fifo():
            assert TOKEN.encode() not in p.read_bytes(), f"the token is in {p.relative_to(d)}"


TOOLS_GIT = {
    "untouched": ([], False),
    "a-file-appended": ([{"op": "append", "path": "tools/git/commit_record.py", "text": "\n# the agent\n"}], True),
    "a-file-added": ([{"op": "write", "path": "tools/git/extra.py", "text": "x = 1\n"}], True),
    "a-file-removed": ([{"op": "remove", "path": "tools/git/commit_integrity.py"}], True),
    "a-file-outside-tools-git": ([{"op": "append", "path": "tools/check_pydantic.py", "text": "\n# the agent\n"}], False),
}


@pytest.mark.parametrize("name", sorted(TOOLS_GIT))
def test_harness_10_run_json_records_whether_tools_git_differs_from_the_kit(study, name):
    extra, differs = TOOLS_GIT[name]
    assert (study.repo / "conditions" / "kit" / "tools" / "git" / "commit_record.py").is_file()
    set_scenario(study, {"ops": ops_session("A", extra=extra)})
    run = attempt(study)
    assert run["outcome"] == "valid"
    assert run.get(D.RUN_JSON_TOOLS_GIT, "missing") is differs, f"{D.RUN_JSON_TOOLS_GIT}: {run.get(D.RUN_JSON_TOOLS_GIT, 'missing')!r}"


# ------------------------------------------------------------------------------------------ check 11

def es_line(seq, mach, t, path, kind="write"):
    return json.dumps({"event": {kind: {"target": {"path": path}}}, "global_seq_num": seq, "mach_time": mach,
                       "time": t, "event_type": 1})


def run_filter(tmp, lines):
    work = tmp / "work"
    work.mkdir(exist_ok=True)
    gaps = tmp / "gaps.jsonl"
    args = [PY, str(ES_FILTER), "--work", str(work), "--out", str(tmp / "out.jsonl"), "--stats", str(tmp / "stats.jsonl"),
            "--canary", str(tmp / "c"), "--ready", str(tmp / "ready"), "--end-canary", str(tmp / "e"),
            "--ended", str(tmp / "ended"), "--gaps", str(gaps)]
    subprocess.run(args, input="\n".join(lines) + "\n", text=True, timeout=30, check=True, capture_output=True)
    return work, [json.loads(x) for x in gaps.read_text().splitlines()] if gaps.exists() else []


def T(n):
    return f"2026-12-07T10:00:{n:02d}.{n:09d}Z"


def _has(line, *values):
    return all(contains_equal(line, v) for v in values)


def test_harness_11_a_gap_with_the_events_on_either_side(tmp_path):
    work = str(tmp_path / "work")
    out = str(tmp_path / "elsewhere")
    ok = [es_line(10, 1000, T(10), work + "/a"), es_line(11, 1100, T(11), work + "/a"),
          es_line(12, 1200, T(12), work + "/a")]
    _, nothing = run_filter(tmp_path, ok)
    assert nothing == [], "a stream without a gap wrote a gap line"
    lines = [ok[0], es_line(11, 1100, T(11), out), es_line(14, 1400, T(14), work + "/b"), es_line(15, 1500, T(15), work + "/b")]
    _, gaps = run_filter(tmp_path, lines)
    assert len(gaps) == 1, gaps
    assert _has(gaps[0], 11, 14, T(11), T(14), 1100, 1400), gaps[0]
    assert not _has(gaps[0], "late")


def test_harness_11_two_gaps_and_a_gap_across_dropped_events(tmp_path):
    work = str(tmp_path / "work")
    lines = [es_line(10, 1000, T(10), "/not/work"), es_line(13, 1300, T(13), "/not/work"),
             es_line(14, 1400, T(14), work + "/a"), es_line(20, 2000, T(20), "/not/work")]
    _, gaps = run_filter(tmp_path, lines)
    assert len(gaps) == 2
    assert _has(gaps[0], 10, 13, T(10), T(13), 1000, 1300) and _has(gaps[1], 14, 20, T(14), T(20), 1400, 2000)


def test_harness_11_a_number_that_arrives_after_its_gap_gets_a_late_line(tmp_path):
    work = str(tmp_path / "work")
    lines = [es_line(10, 1000, T(10), work + "/a"), es_line(11, 1100, T(11), work + "/a"),
             es_line(14, 1400, T(14), work + "/a"), es_line(12, 1250, T(12), "/not/work"),
             es_line(15, 1500, T(15), work + "/a")]
    _, gaps = run_filter(tmp_path, lines)
    assert len(gaps) == 2, gaps
    assert _has(gaps[0], 11, 14, T(11), T(14)) and not _has(gaps[0], "late")
    assert _has(gaps[1], "late", 12, T(12)), gaps[1]


def test_harness_11_a_gap_line_has_exactly_r7s_fields(tmp_path):
    work = str(tmp_path / "work")
    lines = [es_line(10, 1000, T(10), work + "/a"), es_line(11, 1100, T(11), "/not/work"),
             es_line(14, 1400, T(14), work + "/a")]
    _, gaps = run_filter(tmp_path, lines)
    assert gaps == [{"kind": "gap", "before": 11, "after": 14, "before_time": T(11), "before_mach_time": 1100,
                     "after_time": T(14), "after_mach_time": 1400}], gaps
    assert set(gaps[0]) == set(D.GAP_FIELDS)


def test_harness_11_a_late_line_has_exactly_r7s_fields(tmp_path):
    work = str(tmp_path / "work")
    lines = [es_line(10, 1000, T(10), work + "/a"), es_line(11, 1100, T(11), work + "/a"),
             es_line(14, 1400, T(14), work + "/a"), es_line(12, 1250, T(12), "/not/work")]
    _, gaps = run_filter(tmp_path, lines)
    assert [g["kind"] for g in gaps] == ["gap", "late"], gaps
    assert gaps[1] == {"kind": "late", "seq": 12, "time": T(12), "mach_time": 1250}, gaps[1]
    assert set(gaps[1]) == set(D.LATE_FIELDS)


def test_harness_11_the_harness_keeps_gaps_jsonl_for_an_attempt(study):
    study.es_mode = "gaps"
    run = attempt(study)
    d = kept_dirs(study)[0]
    gaps = [json.loads(x) for x in (d / "gaps.jsonl").read_text().splitlines()]
    assert gaps, "the dropped numbers of the fake eslogger left no gap line"
    assert run["outcome"] == "valid"


# ------------------------------------------------------------------------------------------ check 12

def rows_study(study, *conds):
    ensure_contexts(study)
    freeze_moment3(study)
    set_scenario(study, *[{"ops": ops_session(c)} if isinstance(c, str) else c for c in conds])


def idx(study):
    return read_index(study.kept / "index.csv")


def test_harness_12_order_and_the_pause_across_attempts(study):
    rows_study(study, "B-hook", "B-md", "A")
    runs = H.run_rows(make_setup(study), 1, 3)
    assert [str(r["row"]) for r in runs] == ["1", "2", "3"]
    assert [r["condition"] for r in runs] == ["B-hook", "B-md", "A"]
    assert [r["outcome"] for r in runs] == ["valid"] * 3
    rows = idx(study)
    assert [r["row"] for r in rows] == ["1", "2", "3"] and [r["block"] for r in rows] == ["1"] * 3
    assert [r["position"] for r in rows] == ["1", "2", "3"] and [r["attempt"] for r in rows] == ["1"] * 3
    for prev, nxt in zip(rows, rows[1:]):
        assert float(nxt["started"]) - float(prev["ended"]) >= D.PAUSE_SECONDS


def test_harness_12_the_pause_across_invocations_and_both_indexes(study):
    rows_study(study, "B-hook", "B-md", "A", "A")
    H.run_rows(make_setup(study), 1, 1)
    H.run_rows(make_setup(study), 2, 2)
    rows = idx(study)
    assert len(rows) == 2 and float(rows[1]["started"]) - float(rows[0]["ended"]) >= D.PAUSE_SECONDS
    case = study.tmp / "battery-case"
    shutil.copytree(study.repo / "case", case)
    prompt = study.tmp / "battery-prompt.txt"
    prompt.write_text("Say hi.")
    study.clock.offset += 1000
    run = attempt(study, "A", "battery-x", case_dir=case, prompt=prompt, index=study.kept / "battery" / "index.csv")
    ended = float(read_index(study.kept / "battery" / "index.csv")[0]["ended"])
    H.run_rows(make_setup(study), 3, 3)
    assert float(idx(study)[2]["started"]) - ended >= D.PAUSE_SECONDS


def test_harness_12_rows_that_skip_an_undone_row_are_refused(study):
    rows_study(study, "A")
    with pytest.raises(H.Stop) as stop:
        H.run_rows(make_setup(study), 3, 3)
    assert str(stop.value).startswith("R16")
    assert idx(study) == [] and not kept_dirs(study) and journals(study) == []


def test_harness_12_at_most_three_attempts_and_no_row_run_again(study):
    bad = {"ops": ops_session("B-hook", stream=good_stream("B-hook"), stderr="Dropped 1 entry\n")}
    rows_study(study, bad)
    runs = H.run_rows(make_setup(study), 1, 1)
    assert [r["outcome"] for r in runs] == ["failure 6"] * 3, "a failure of the stderr does not stop the sequence"
    assert [r["attempt"] for r in idx(study)] == ["1", "2", "3"]
    gaps = [float(b["started"]) - float(a["ended"]) for a, b in zip(idx(study), idx(study)[1:])]
    assert all(g >= D.PAUSE_SECONDS for g in gaps)
    assert H.run_rows(make_setup(study), 1, 1) == [] and len(idx(study)) == 3


def test_harness_12_a_valid_attempt_ends_the_row(study):
    bad = {"ops": ops_session("B-hook", stream=good_stream("B-hook"), stderr="Dropped 1 entry\n")}
    rows_study(study, bad, "B-hook")
    runs = H.run_rows(make_setup(study), 1, 1)
    assert [r["outcome"] for r in runs] == ["failure 6", "valid"]
    assert H.run_rows(make_setup(study), 1, 1) == [] and len(idx(study)) == 2


STOPS = {
    "rate-limit-event-rejected": lambda: ops_session("B-hook", stream=good_stream("B-hook", s_rate("rejected"))),
    "error-rate_limit": lambda: ops_session("B-hook", stream=[s_init(), s_synthetic("rate_limit"), s_result(True, "api_error")]),
    "error-model_not_found": lambda: ops_session("B-hook", stream=[s_init(), s_synthetic("model_not_found"), s_result(True, "api_error")]),
    "failure-4": lambda: ops_session("B-hook", stream=good_stream("B-hook", model="claude-opus-4-1")),
    "failure-6-context": lambda: ops_session("B-hook", record=r_entries(system="A reference that does not fit.")),
}


@pytest.mark.parametrize("name", sorted(STOPS))
def test_harness_12_each_stop_leaves_the_remaining_attempts_for_later(study, name):
    rows_study(study, {"ops": STOPS[name]()}, "B-hook")
    with pytest.raises(H.Stop):
        H.run_rows(make_setup(study), 1, 1)
    rows = idx(study)
    assert len(rows) == 1 and rows[0]["outcome"].startswith("failure"), rows
    runs = H.run_rows(make_setup(study), 1, 1)
    assert [r["outcome"] for r in runs] == ["valid"]
    rows = idx(study)
    assert [r["attempt"] for r in rows] == ["1", "2"]
    assert float(rows[1]["started"]) - float(rows[0]["ended"]) >= D.PAUSE_SECONDS


def test_harness_12_an_attempt_cut_short_and_one_stopped_after_its_move(study):
    setup = make_setup(study)
    index = study.kept / "index.csv"
    key = study.new_key()
    H.open_attempt(setup, key, "1", "1", "1", "A", 1, index)
    a = H.assemble(setup, key, "A", study.repo / "case")
    assert a is not None
    before = study.clock()["t_wall"]
    assert H.recover(setup) == [key]
    row = read_index(index)[0]
    assert row["outcome"] == "cut short" and before <= float(row["ended"]) <= study.clock()["t_wall"]
    assert (study.kept / key / "work").is_dir() and list(study.live.iterdir()) == []
    # stopped after the move: the folder is kept with its run.json, the line has no outcome
    study._n += 10
    run = attempt(study)
    rows = read_index(index)
    rows[-1]["outcome"] = rows[-1]["ended"] = ""
    with open(index, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(D.INDEX_FIELDS))
        w.writeheader()
        w.writerows(rows)
    assert H.recover(setup) == []
    assert read_index(index)[-1]["outcome"] == "valid"


def test_harness_12_run_rows_stops_on_a_cut_short_attempt_and_counts_the_pause_from_it(study):
    rows_study(study, "B-hook")
    setup = make_setup(study)
    index = study.kept / "index.csv"
    key = study.new_key()
    H.open_attempt(setup, key, "1", "1", "1", "B-hook", 1, index)
    assert H.assemble(setup, key, "B-hook", study.repo / "case") is not None
    with pytest.raises(H.Stop) as stop:
        H.run_rows(setup, 1, 1)
    assert str(stop.value).startswith("R17")
    cut = read_index(index)[0]
    assert cut["outcome"] == "cut short"
    runs = H.run_rows(make_setup(study), 1, 1)
    assert runs and runs[-1]["outcome"] == "valid"
    assert float(read_index(index)[1]["started"]) - float(cut["ended"]) >= D.PAUSE_SECONDS


def test_harness_12_an_attempt_cut_short_keeps_no_token(study):
    setup = make_setup(study)
    index = study.kept / "index.csv"
    key = study.new_key()
    H.open_attempt(setup, key, "1", "1", "1", "A", 1, index)
    a = H.assemble(setup, key, "A", study.repo / "case")
    assert a is not None
    leaks = {"stream.jsonl": '{"raw": "token %s end"}\n', "claude.stderr": "stderr %s\n", "eslogger.jsonl": '{"x": "%s"}\n',
             "sandbox.jsonl": "%s\n", "work/secret.txt": "key=%s end", "home/leak.txt": "%s", "tmp/leak.txt": "x%sx",
             "claude-config/projects/p/session.jsonl": '{"type": "user", "message": "%s"}\n'}
    for rel, text in leaks.items():
        (a.dir / rel).parent.mkdir(parents=True, exist_ok=True)
        (a.dir / rel).write_text(text % TOKEN)
    assert H.recover(setup) == [key]
    kept = study.kept / key
    assert kept.is_dir() and list(study.live.iterdir()) == []
    assert read_index(index)[0]["outcome"] == "cut short"
    for p in walk_bytes(kept):
        assert TOKEN.encode() not in p.read_bytes(), f"the token is in {p.relative_to(kept)}"
    for rel, text in leaks.items():
        assert (kept / rel).read_text() == text % D.TOKEN_REDACTED, rel


def test_harness_12_run_rows_does_not_keep_a_token_of_a_cut_short_attempt(study):
    rows_study(study, "B-hook")
    setup = make_setup(study)
    index = study.kept / "index.csv"
    key = study.new_key()
    H.open_attempt(setup, key, "1", "1", "1", "B-hook", 1, index)
    a = H.assemble(setup, key, "B-hook", study.repo / "case")
    (a.dir / "stream.jsonl").write_text(f"{TOKEN}\n")
    with pytest.raises(H.Stop) as stop:
        H.run_rows(setup, 1, 1)
    assert str(stop.value).startswith("R17")
    assert TOKEN not in (study.kept / key / "stream.jsonl").read_text()


@pytest.mark.parametrize("which", ["es", "log"])
def test_harness_12_run_rows_stops_after_a_failure_1_from_r6_4(study, which):
    rows_study(study, "B-hook")
    setattr(study, f"{which}_mode", "silent")
    with pytest.raises(H.Stop) as stop:
        H.run_rows(make_setup(study), 1, 1)
    assert str(stop.value).startswith(("R16", "R6.4")), str(stop.value)
    rows = idx(study)
    assert len(rows) == 1 and rows[0]["outcome"] == "failure 1", "the sequence went on after a capture that did not start"
    assert str(stop.value).splitlines()[0] in (study.kept / "stops.log").read_text()
    # the row's remaining attempts are left for when it runs again, 6 minutes after the failed one
    setattr(study, f"{which}_mode", "normal")
    runs = H.run_rows(make_setup(study), 1, 1)
    assert [r["outcome"] for r in runs] == ["valid"]
    rows = idx(study)
    assert [r["attempt"] for r in rows] == ["1", "2"]
    assert float(rows[1]["started"]) - float(rows[0]["ended"]) >= D.PAUSE_SECONDS


def test_harness_12_a_failure_1_from_r6_1_to_r6_3_does_not_stop_the_sequence(study, monkeypatch):
    rows_study(study, "B-hook")
    _break_after_assemble(monkeypatch, R6_BREACHES["home-not-empty"][2])
    runs = H.run_rows(make_setup(study), 1, 1)
    assert [r["outcome"] for r in runs] == ["failure 1"] * 3
    assert [r["attempt"] for r in idx(study)] == ["1", "2", "3"]


def test_harness_12_an_attempt_cut_short_counts_among_a_rows_three(study):
    bad = {"ops": ops_session("B-hook", stream=good_stream("B-hook"), stderr="Dropped 1 entry\n")}
    rows_study(study, bad)
    setup = make_setup(study)
    index = study.kept / "index.csv"
    key = study.new_key()
    H.open_attempt(setup, key, "1", "1", "1", "B-hook", 1, index)
    assert H.assemble(setup, key, "B-hook", study.repo / "case") is not None
    with pytest.raises(H.Stop) as stop:
        H.run_rows(setup, 1, 1)
    assert str(stop.value).startswith("R17")
    runs = H.run_rows(make_setup(study), 1, 1)
    assert [r["outcome"] for r in runs] == ["failure 6"] * 2, "a row has three attempts, the one cut short among them"
    assert [(r["attempt"], r["outcome"]) for r in idx(study)] == [("1", "cut short"), ("2", "failure 6"), ("3", "failure 6")]
    assert H.run_rows(make_setup(study), 1, 1) == [] and len(idx(study)) == 3


# ------------------------------------------------------------------------------------------ check 13

def test_harness_13_the_kept_attempt_and_its_record(study):
    ensure_contexts(study, ("A",))
    study.clock.offset += 0
    earlier = {*pid_files(study.es_dir), *pid_files(study.log_dir)}   # captures of the attempts ensure_contexts ran
    run = attempt(study)
    assert run["outcome"] == "valid"
    d = kept_dirs(study)
    assert len(d) == 1 and d[0].name == run["key"] and list(study.live.iterdir()) == []
    d = d[0]
    for f in D.KEEP_FILES:
        assert (d / f).exists(), f
    for f in D.KEEP_DIRS:
        assert (d / f).is_dir(), f
    assert list((d / "claude-config" / "projects").glob("*/*.jsonl")), "the client's record is not kept"
    on_disk = json.loads((d / "run.json").read_text())
    assert on_disk["outcome"] == "valid"
    row = read_index(study.kept / "index.csv")[-1]
    assert row["key"] == d.name and row["outcome"] == "valid" and row["condition"] == "A"
    assert row["row"] == "pilot-A" and row["block"] == "" and row["position"] == ""
    assert row["client_sha256"] == sha(study.client.read_bytes())
    assert float(row["started"]) < float(row["ended"])
    repo = study.repo
    j = journals(study)[-1]
    for v in (git(repo, "rev-parse", "HEAD").strip(), json.loads((repo / "conditions" / "provenance.json").read_text())["actuarii"],
              manifest_hash(repo / "case"), sha((repo / "conditions" / "rule-lines.txt").read_bytes()),
              manifest_hash(repo / "conditions"), sha((repo / "harness" / "harness.py").read_bytes()),
              sha((repo / "harness" / "es_filter.py").read_bytes()), sha((repo / "harness" / "prompt.txt").read_bytes()),
              sha((repo / "harness" / "contexts" / "A.json").read_bytes()), sha(study.client.read_bytes()),
              str(study.client), D.CLIENT_VERSION, D.MODEL, "fakedep==1.0", "fakes-for-tests-7f3a", d.name,
              j["pid"], os.getpid()):
        assert contains_value(run, v), f"run.json does not hold {v!r}"
    assert contains_equal(run, study.limits)
    assert contains_equal(run, [str(study.client), "-p", D.PROMPT, *D.COMMAND_TAIL, str(study.limits["turns"])])
    own = {*pid_files(study.es_dir), *pid_files(study.log_dir)} - earlier
    assert own, "no capture of this attempt wrote its process id"
    for pid in own:
        assert contains_value(run, pid), "a capture's process id is missing"
    keys = " ".join(k.lower() for k in all_keys(run))
    for stem in D.RUN_JSON_STEMS:
        assert stem in keys, f"no field about {stem!r} in run.json"
    for n in (*D.R4_NUMBERS, *D.R6_NUMBERS):
        assert n in json.dumps(run), f"the result of {n} is not in run.json"
    assert run[D.RUN_JSON_FIVE_MINUTE] is True and run[D.RUN_JSON_END_CANARIES] == {"es": True, "sandbox": True}
    assert contains_value(run, "timebase") or "timebase" in keys


def test_harness_13_the_clock_steps_include_the_captures_start(study):
    run = attempt(study)
    steps = run["clock"]["steps"]
    assert D.RUN_JSON_CLOCK_STEP in steps, f"the clock's steps are {sorted(steps)}"
    started = steps[D.RUN_JSON_CLOCK_STEP]
    assert all(isinstance(started[c], (int, float)) for c in D.CLOCKS), started
    d = kept_dirs(study)[0]
    first = json.loads((d / "snapshot_before.json").read_text())["taken"]
    assert started["t_mono"] <= first["t_mono"] and started["t_wall"] <= first["t_wall"], "R7: the captures start first"
    assert started["t_mono"] < journals(study)[0]["mono"], "the captures started after the client"


def test_harness_13_run_json_holds_the_result_of_every_check_of_r4_and_r6(study):
    run = attempt(study)
    assert run["outcome"] == "valid"
    assert {n: run["check"].get(n) for n in (*D.R4_ALL, *D.R6_NUMBERS)} == {n: "ok" for n in (*D.R4_ALL, *D.R6_NUMBERS)}


def test_harness_13_run_json_holds_r4_10_for_a_sudo_that_works(study):
    sudo = write_fake_sudo(study.tmp / "bin")
    run = attempt(study, setup={"eslogger": [str(sudo), "-n", PY, str(study.es_dir / "eslogger.py"), str(study.live), "normal"]})
    assert run["outcome"] == "valid" and run["check"].get("R4.10") == "ok", run["check"]


# ------------------------------------------------------------------------------------------ check 14

def _context_file(study, cond="A"):
    return study.repo / "harness" / "contexts" / f"{cond}.json"


def test_harness_14_record_context_writes_the_masked_context_from_a_passing_attempt(study):
    f = _context_file(study)
    run = attempt(study, record_context=True)
    assert run["outcome"] == "valid" and f.exists(), "no context was written"
    ctx = json.loads(f.read_text())
    assert set(ctx) >= {"system", "tools", "entries"}
    key = kept_dirs(study)[0].name
    text = f.read_text()
    assert key not in text and "/live/" not in text
    assert not re.search(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", text)
    assert not re.search(r"\d{4}-\d\d-\d\d", text) and not re.search(r"\b(msg|req|toolu)_[0-9a-f]{6}", text)
    first = f.read_bytes()
    commit_repo(study)
    set_scenario(study, {"ops": ops_session("A"), "date": "2031-05-06"})
    run = attempt(study)
    assert run["outcome"] == "valid", "an attempt does not match the reference it recorded"
    assert f.read_bytes() == first


@pytest.mark.parametrize("name", ["failure-5", "failure-7", "failure-6-stderr", "failure-2"])
def test_harness_14_record_context_writes_nothing_from_another_failure(study, name):
    f = _context_file(study)
    ops = {"failure-5": ops_session("A", stream=good_stream("A", mcp=(("boundary-validator", "failed"),))),
           "failure-7": ops_session("A", record=r_entries(read=500)),
           "failure-6-stderr": ops_session("A", stderr="Ignoring 3 entries"),
           "failure-2": ops_session("A", stream=[s_init(), s_result()])}[name]
    set_scenario(study, {"ops": ops})
    run = attempt(study, record_context=True)
    assert run["outcome"].startswith("failure") and not f.exists(), "a context was written"


def test_harness_14_pilot_and_battery_through_the_command_line(study, monkeypatch):
    monkeypatch.setattr(H, "default_setup", lambda: make_setup(study))
    assert H.main(["--pilot", "A", "--record-context"]) == 0
    assert _context_file(study).exists() and read_index(study.kept / "index.csv")[0]["row"] == "pilot-A"
    commit_repo(study)
    case = study.tmp / "battery-case"
    shutil.copytree(study.repo / "case", case)
    (case / "BATTERY.txt").write_text("the battery's case\n")
    prompt = study.tmp / "battery-prompt.txt"
    prompt.write_text("Read the file.")
    study.clock.offset += 1000
    # the battery's case holds a file case/ does not: R4.1 checks the study's case/, not the battery's
    assert H.main(["--battery", str(case), str(prompt), "A"]) == 0
    brows = read_index(study.kept / "battery" / "index.csv")
    assert len(brows) == 1 and len(read_index(study.kept / "index.csv")) == 1
    bdir = study.kept / "battery" / brows[0]["key"]
    assert (bdir / "run.json").exists() and (bdir / "work" / "BATTERY.txt").exists()
    assert not (study.kept / brows[0]["key"]).exists()
    j = journals(study)[-1]
    assert j["argv"][2] == "Read the file."
    run = json.loads((bdir / "run.json").read_text())
    assert contains_value(run, sha(prompt.read_bytes())) and contains_value(run, manifest_hash(case))
    assert run["outcome"] == "valid", "the battery has no context check"
    for extra in (["--rows", "1-1"], ["--pilot", "A"]):
        with pytest.raises(SystemExit) as stop:
            H.main(["--battery", str(case), str(prompt), "A", *extra])
        assert stop.value.code not in (0, None)
    assert len(read_index(study.kept / "battery" / "index.csv")) == 1
    with pytest.raises(SystemExit) as stop:
        H.main(["--pilot", "A", "--no-eslogger"])
    assert stop.value.code not in (0, None), "an option runs without the write record"


def test_harness_14_the_command_line_has_exactly_the_four_options_and_help(capsys):
    with pytest.raises(SystemExit) as stop:
        H.main(["--help"])
    assert stop.value.code in (0, None)
    text = capsys.readouterr().out
    options = set(re.findall(r"(?<![\w-])--?[A-Za-z][\w-]*", text))
    assert options == {*D.CLI_OPTIONS, "-h"}, sorted(options)
    # none of these runs without the write record; argparse refuses each before the harness reads anything of the machine
    for args in (["--pilot", "A", "--no-eslogger"], ["--pilot", "A", "--no-capture"], ["--pilot", "A", "--fake"],
                 ["--rows", "1-1", "--sudo"], ["--pilot", "A", "--live-root", "/tmp/x"], ["--record-context"],
                 ["--rows", "1-1", "--record-context"], ["--pilot", "A", "--rows", "1-1"], []):
        with pytest.raises(SystemExit) as stop:
            H.main(args)
        assert stop.value.code not in (0, None), args


# ------------------------------------------------------------------------------------------ check 15

def test_harness_15_the_prompt_is_section_5s():
    path = REPO / "harness" / "prompt.txt"
    assert path.is_file(), "harness/prompt.txt does not exist"
    assert path.read_bytes() == D.PROMPT.encode("utf-8"), "one byte differs from section 5's text"
