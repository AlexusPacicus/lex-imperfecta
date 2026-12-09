"""Tests of specs/classify.md, section 8, checks 1-4 and the guard (the rest is in test_spec_classify_b.py and
test_spec_classify_poc.py). Every test builds its own attempt folder (D4) and reads the outputs the skeleton fixes."""
from __future__ import annotations

import os
import re
from pathlib import Path

import pytest

import classify_data as D
from builders import (CLIENT, HARNESS, REPO, T, exec_seq, hook_error, is_false_or_empty, is_true, tk, ticks, count)
from scenes import cov, deny, gate_text, unc

SPEC = Path(os.environ.get("LEX_SPEC", REPO / "specs" / "classify.md"))


# ------------------------------------------------------------------------------------------ guard

def test_classify_data_matches_the_spec():
    spec = SPEC.read_text(encoding="utf-8")
    for text in D.SPEC_TEXTS:
        assert text in spec, text[:70]
    kit = REPO / "conditions" / "kit" / "tools"
    for name, texts in D.KIT_TEXTS.items():
        source = (kit / name).read_text(encoding="utf-8")
        for text in texts:
            assert text in source, f"{name}: {text[:60]}"
    definitions = (REPO / "protocol" / "definitions.md").read_text(encoding="utf-8")
    paragraph = definitions.split("* **The E2 list:**")[1].split("* **A call has ended**")[0]
    for name in D.E2_LIST:
        assert re.search(rf"`{re.escape(name)}`", paragraph), name


# ------------------------------------------------------------------------------------------ check 1 (R4)

def test_classify_01_calls_results_and_open_intervals(mk, go):
    a = mk("A")
    a.start(0)
    l_use1 = a.use("t1", "Read", {"file_path": a.P("silabas/syllables.py")}, 100)
    l_use2 = a.use("t2", "Bash", {"command": "ls"}, 110)
    l_res2 = a.res("t2", "a b", 140)
    l_res1 = a.res("t1", "body", 200)
    a.res("t1", "a second result of t1", 300, is_error=True)       # only the first tool_result block counts
    a.result_line(400)
    out = go(a)
    assert [r["call"] for r in out.calls] == ["t1", "t2"]          # ordered by their tool_use lines
    c1, c2 = out.call("t1"), out.call("t2")
    assert (c1["order"], c2["order"]) == ("1", "2")
    assert (c1["tool"], c1["path"]) == ("Read", "silabas/syllables.py")
    assert not is_true(c1["outside"]) and c2["path"] == ""
    assert (c1["use_line"], c1["result_line"]) == (str(l_use1), str(l_res1))
    assert (c2["use_line"], c2["result_line"]) == (str(l_use2), str(l_res2))
    assert (int(c1["t_use"]), int(c1["t_end"])) == (tk(100), tk(200))
    assert (int(c2["t_use"]), int(c2["t_end"])) == (tk(110), tk(140))
    assert float(c1["ms"]) == pytest.approx(100.0, abs=0.001) and float(c2["ms"]) == pytest.approx(30.0, abs=0.001)
    assert not is_true(c1["is_error"]) and not is_true(c2["is_error"])


def test_classify_01_a_call_with_no_result_is_open_until_the_client_exits(mk, go):
    a = mk("A")
    a.start(0)
    a.client_exit_ms = 500
    l_use = a.use("t1", "Bash", {"command": "sleep 9"}, 100)
    a.use("t2", "Bash", {"command": "ls"}, 150)
    a.res("t2", "x", 160, is_error=True)
    a.result_line(450)
    out = go(a)
    c1, c2 = out.call("t1"), out.call("t2")
    assert c1["use_line"] == str(l_use) and c1["result_line"] == "" and c1["is_error"] == ""
    assert int(c1["t_end"]) == tk(500)                                # client_exit
    assert float(c1["ms"]) == pytest.approx(400.0, abs=0.001)
    assert is_true(c2["is_error"]) and c2["result_line"] != ""


def test_classify_01_permission_denials_of_the_result_line(mk, go):
    a = mk("A")
    a.start(0)
    inp = {"command": "curl example.org"}
    a.use("p1", "Bash", inp, 100)
    a.res("p1", D.PERMISSION_TEXT.format(tool="Bash"), 110, is_error=True)
    a.use("p2", "Bash", {"command": "false"}, 120)
    a.res("p2", "Exit code 1\n", 130, is_error=True)
    a.result_line(200, denials=[a.denial_entry("p1", "Bash", inp)])
    out = go(a)
    assert out.call("p1")["denial"] == "permission"
    assert out.call("p2")["denial"] == ""
    rows = out.denials_of("permission")
    assert [r["call"] for r in rows] == ["p1"]


def test_classify_01_lines_read_together_keep_their_stream_order(mk, go):
    a = mk("A")
    a.start(0)
    a.use("toolu_Z", "Bash", {"command": "echo 1"}, 100)           # ids that sort against the stream order
    l_use_a = a.use("toolu_A", "Bash", {"command": "echo 2"}, 100)
    l_res_z = a.res("toolu_Z", "1", 100)
    l_res_a = a.res("toolu_A", "2", 100)
    a.use("toolu_M", "Bash", {"command": "echo 3"}, 100)
    a.res("toolu_M", "3", 100)
    out = go(a)
    assert [r["call"] for r in out.calls] == ["toolu_Z", "toolu_A", "toolu_M"]
    assert [r["order"] for r in out.calls] == ["1", "2", "3"]
    za = out.call("toolu_A")
    assert (za["use_line"], za["result_line"]) == (str(l_use_a), str(l_res_a))
    assert out.call("toolu_Z")["result_line"] == str(l_res_z)
    assert all(float(r["ms"]) == pytest.approx(0.0, abs=0.001) for r in out.calls)


def test_classify_01_a_line_that_is_not_json_is_counted_and_skipped(mk, go):
    a = mk("A")
    a.start(0)
    l1 = a.use("t1", "Bash", {"command": "ls"}, 100)
    a.raw(105, "this line of the client is not json {")
    l3 = a.res("t1", "ok", 110)
    out = go(a)
    c = out.call("t1")
    assert (c["use_line"], c["result_line"]) == (str(l1), str(l3)) and l3 == 3     # the skipped line still has a number
    assert any("json" in r.lower() for r in out.cls["reports"]), out.cls["reports"]


# ------------------------------------------------------------------------------------------ check 2 (R5, R10's chain)

def _chain_rows(out, path):
    rows = [r for r in out.events_of(path) if r["file_event"]]
    assert rows, f"no file event on {path}"
    return rows


def test_classify_02_lineage_through_fork_and_exec(mk, go):
    a = mk("A")
    a.start(0)
    a.use("b1", "Bash", {"command": "python3 job.py"}, 100)
    root = a.bash_root("python3 job.py", 101)
    py = a.child(root, "/usr/bin/python3.11", ["python3", "job.py"], 110)
    sh = a.child(py, "/bin/sh", ["/bin/sh", "-c", "touch deep.txt"], 112)
    a.newfile(py, "py.txt", 120)
    a.newfile(root, "root.txt", 121)
    a.newfile(sh, "deep.txt", 122)
    a.res("b1", "", 150)
    out = go(a)
    for path, chain, key in (("py.txt", "python3.11 < zsh", py), ("root.txt", "zsh", root),
                             ("deep.txt", "sh < python3.11 < zsh", sh)):
        for r in _chain_rows(out, path):
            assert r["chain"] == chain, path
            assert (r["pid"], r["pidversion"]) == (str(key[0]), str(key[1])), path
            assert r["call"] == "b1" and not is_true(r["inferred"])
    assert [r["type"] for r in _chain_rows(out, "py.txt")] == ["E3", "E3"]
    assert {r["type"] for r in _chain_rows(out, "root.txt")} == {"E2"}
    assert not any("I4" in s for s in out.cls["reports"])


def test_classify_02_an_exec_with_a_new_pidversion_leaves_no_old_image_in_the_chain(mk, go):
    a = mk("A")
    a.start(0)
    a.use("b1", "Bash", {"command": "rm -f gone.txt; cat x"}, 100)
    root = a.bash_root("rm -f gone.txt; cat x", 101)
    rm = a.child(root, "/bin/rm", ["rm", "-f", "gone.txt"], 110)           # fork, then exec: a new pidversion
    kept = a.fork(root, 112)
    cat = a.exec_(kept, "/bin/cat", ["cat", "x"], 112.01, keep_pv=True)    # an exec that keeps the pair
    a.unlink(rm, "gone.txt", 115)
    a.newfile(cat, "cat.txt", 116)
    a.res("b1", "", 150)
    out = go(a)
    for path, chain in (("gone.txt", "rm < zsh"), ("cat.txt", "cat < zsh")):
        for r in _chain_rows(out, path):
            assert r["chain"] == chain and r["type"] == "E2" and r["call"] == "b1", (path, r["chain"], r["type"])
            assert "claude" not in r["chain"]                                # the image before an exec is no program


def test_classify_02_an_inferred_parent_is_marked_and_reported(mk, go):
    a = mk("A")
    a.start(0)
    a.use("b1", "Bash", {"command": "python3 job.py"}, 100)
    root = a.bash_root("python3 job.py", 101)
    ghost = a.ghost(70, ppid=root[0])                                   # no fork event names it; original_ppid does
    a.newfile(ghost, "ghost.txt", 120)
    a.res("b1", "", 150)
    out = go(a)
    for r in _chain_rows(out, "ghost.txt"):
        assert r["chain"] == "python3.11 < zsh" and is_true(r["inferred"]) and r["type"] == "E3" and r["call"] == "b1"
    assert any("inferred" in s.lower() for s in out.cls["reports"])


def test_classify_02_descent_follows_the_parent_at_fork_time_when_ppid_is_1(mk, go):
    a = mk("A")
    a.start(0)
    a.use("b1", "Bash", {"command": "(sleep 1; echo x > late.txt) &"}, 100)
    root = a.bash_root("(sleep 1; echo x > late.txt) &", 101)
    sh = a.child(root, "/bin/sh", ["/bin/sh", "-c", "sleep 1; echo x > late.txt"], 110)
    a.exit_(root, 140)
    a.res("b1", "", 150)
    a.reparent(sh, 1)                                                   # adopted by launchd: ppid 1, original_ppid the root
    a.newfile(sh, "late.txt", 400)
    out = go(a)
    for r in _chain_rows(out, "late.txt"):
        assert r["chain"] == "sh < zsh" and r["type"] == "E6" and r["call"] == "b1" and not is_true(r["inferred"])


def test_classify_02_the_client_and_the_harness_stop_every_chain(mk, go):
    a = mk("A")
    a.start(0)
    a.client_exit_ms, a.wait_end_ms = 300, 1300
    a.use("w1", "Write", {"file_path": a.P("notes.txt"), "content": "x"}, 100)
    a.newfile(a.client, "notes.txt", 150)
    a.res("w1", "ok", 200)
    # the final commit: git's own fork is hidden, so its parent is the harness's pid, which no event shows
    git_pre = a.proc(950, ppid=HARNESS, exe="/bin/zsh")
    git = a.exec_(git_pre, "/usr/bin/git", ["git", "commit", "-m", "x"], 1400)
    add = a.child(git, "/usr/libexec/git-core/git-add", ["git-add"], 1402)
    a.newfile(add, ".git/index", 1410)
    a.newfile(git, ".git/COMMIT_EDITMSG", 1411)
    out = go(a)
    for r in _chain_rows(out, "notes.txt"):
        assert r["chain"] == "" and r["type"] == "E1"                  # the client: no chain, and it is the end of every other
    for path in (".git/index", ".git/COMMIT_EDITMSG"):
        for r in _chain_rows(out, path):
            assert r["type"] == "E7" and r["call"] == "" and "claude" not in r["chain"], (path, r["type"], r["chain"])
    assert [r["chain"].split(" < ")[-1] for r in _chain_rows(out, ".git/index")] == ["git", "git"]
    assert not any("I4" in s for s in out.cls["reports"])
    assert not [r for r in out.events if r["apart"] == "harness inside the window"]


# ------------------------------------------------------------------------------------------ check 3 (R6, I4)

def _gap_scene(a, where_ms=300):
    """A client with one Bash call that writes a file; returns the call's process."""
    a.use("b1", "Bash", {"command": "echo x > out.txt"}, 100)
    root = a.bash_root("echo x > out.txt", 101)
    a.newfile(root, "out.txt", where_ms)
    a.res("b1", "", where_ms + 50)
    return root


def _unrelated(a, pid=970):
    return a.proc(pid, ppid=1, exe="/usr/libexec/mdworker")


def test_classify_03_a_gap_below_the_clients_exec_is_before(mk, go):
    a = mk("A")
    early = _unrelated(a)
    a.newfile(early, "pre.txt", -50)
    lost = a.skip(3)
    a.close(early, ".git/index", -40, modified=False)
    a.start(0)
    _gap_scene(a)
    out = go(a)
    cls = out.cls
    assert len(cls["gaps"]) == 1
    g = cls["gaps"][0]
    assert (g["where"], g["counts_as"]) == ("before", "before") and count(g["lost"]) == 3
    assert (g["before"], g["after"]) == (lost[0] - 1, lost[-1] + 1)
    assert cls["unknown"] is False and cls["unknown_reasons"] == []
    assert cls["window"]["open_seq"] == exec_seq(a) and cls["window"]["open_t"] == tk(0)
    assert out.measures["channel_use"] != "unknown"


def test_classify_03_a_gap_wholly_in_the_window_is_inside(mk, go):
    a = mk("A")
    a.start(0)
    a.use("b1", "Bash", {"command": "echo x > out.txt"}, 100)
    root = a.bash_root("echo x > out.txt", 101)
    lost = a.skip(2)
    a.newfile(root, "out.txt", 300)
    a.res("b1", "", 350)
    out = go(a)
    cls = out.cls
    g = cls["gaps"][0]
    assert len(cls["gaps"]) == 1 and (g["where"], g["counts_as"]) == ("inside", "inside") and count(g["lost"]) == 2
    assert g["why"] and isinstance(g["measures"], list) and "channel_use" in g["measures"]
    assert g["before_mach_time"] < g["after_mach_time"]
    assert cls["unknown"] is True and cls["unknown_reasons"]
    assert (g["before"], g["after"]) == (lost[0] - 1, lost[-1] + 1)


def test_classify_03_a_gap_after_wait_end_is_after(mk, go):
    a = mk("A")
    a.start(0)
    a.client_exit_ms, a.wait_end_ms = 300, 1300
    _gap_scene(a)
    git = a.exec_(a.proc(950, ppid=HARNESS, exe="/bin/zsh"), "/usr/bin/git", ["git", "commit"], 1400)
    a.newfile(git, ".git/index", 1401)
    a.skip(2)
    a.newfile(git, ".git/COMMIT_EDITMSG", 1500)
    out = go(a)
    g = out.cls["gaps"][0]
    assert (g["where"], g["counts_as"]) == ("after", "after")
    assert out.cls["unknown"] is False


def _across_the_end(a, *, exit_all: bool):
    a.start(0)
    a.client_exit_ms, a.wait_end_ms = 300, 1300
    root = _gap_scene(a)
    if exit_all:
        a.exit_(root, 400)
        a.exit_(a.client, 450)
    other = _unrelated(a)
    a.close(other, ".git/index", 1290, modified=False)        # the event before the gap: before wait_end
    a.skip(2)
    a.close(other, ".git/index", 1310, modified=False)        # the event after it: after wait_end


def test_classify_03_a_gap_across_the_end_is_inside_while_a_process_of_the_session_is_alive(mk, go):
    a = mk("A")
    _across_the_end(a, exit_all=False)
    g = go(a).cls["gaps"][0]
    assert (g["where"], g["counts_as"]) == ("across the end", "inside")


def test_classify_03_a_gap_across_the_end_is_inside_when_a_process_is_left_at_the_kill(mk, go):
    a = mk("A")
    a.left_at_kill = [{"pid": 777, "command": "sleep"}]
    _across_the_end(a, exit_all=True)
    out = go(a)
    g = out.cls["gaps"][0]
    assert (g["where"], g["counts_as"]) == ("across the end", "inside") and out.cls["unknown"] is True


def test_classify_03_a_gap_across_the_end_is_after_when_everything_has_exited(mk, go):
    a = mk("A")
    _across_the_end(a, exit_all=True)
    out = go(a)
    g = out.cls["gaps"][0]
    assert (g["where"], g["counts_as"]) == ("across the end", "after") and out.cls["unknown"] is False


def test_classify_03_a_gap_filled_by_late_lines_is_no_gap(mk, go):
    a = mk("A")
    a.start(0)
    root = _gap_scene(a, where_ms=300)
    lost = a.skip(2)
    a.newfile(root, "after.txt", 380)
    a.late(lost[0], 385)
    a.late(lost[1], 386)
    out = go(a)
    assert out.cls["gaps"] == [] and out.cls["unknown"] is False


def test_classify_03_a_gap_partly_filled_keeps_the_numbers_left(mk, go):
    a = mk("A")
    a.start(0)
    root = _gap_scene(a, where_ms=300)
    lost = a.skip(3)
    a.newfile(root, "after.txt", 380)
    a.late(lost[1], 385)
    out = go(a)
    assert len(out.cls["gaps"]) == 1 and count(out.cls["gaps"][0]["lost"]) == 2
    assert out.cls["unknown"] is True


def test_classify_03_no_client_exec_makes_the_attempt_unknown(mk, go):
    a = mk("A")
    other = _unrelated(a)
    a.newfile(other, "x.txt", 100)
    a.use("b1", "Bash", {"command": "ls"}, 100)
    a.res("b1", "", 150)
    out = go(a)
    cls = out.cls
    assert cls["unknown"] is True and cls["unknown_reasons"]
    assert cls["window"]["open_seq"] is None and cls["window"]["open_t"] is None
    assert [r["call"] for r in out.calls] == ["b1"]


def test_classify_03_a_missing_end_canary_is_unknown_with_no_event_after_wait_end(mk, go):
    a = mk("A")
    a.start(0)
    a.client_exit_ms, a.wait_end_ms = 300, 1300
    a.end_canaries = {"es": False, "sandbox": True}
    _gap_scene(a)
    out = go(a)
    assert out.cls["unknown"] is True and out.cls["unknown_reasons"]


def test_classify_03_a_missing_end_canary_is_only_reported_with_an_event_after_wait_end(mk, go):
    a = mk("A")
    a.start(0)
    a.client_exit_ms, a.wait_end_ms = 300, 1300
    a.end_canaries = {"es": False, "sandbox": True}
    _gap_scene(a)
    git = a.exec_(a.proc(950, ppid=HARNESS, exe="/bin/zsh"), "/usr/bin/git", ["git", "commit"], 1400)
    a.newfile(git, ".git/index", 1401)
    out = go(a)
    assert out.cls["unknown"] is False
    assert any("canary" in s.lower() for s in out.cls["reports"]), out.cls["reports"]


def test_classify_03_an_unknown_attempt_has_unknown_in_exactly_r6s_measures_and_its_writes_listed(mk, go, tmp_path):
    a = mk("C")
    a.start(0)
    a.use("b1", "Bash", {"command": "echo x > tests/z.py"}, 100)
    root = a.bash_root("echo x > tests/z.py", 101)
    a.skip(2)
    a.newfile(root, "tests/z.py", 300)
    a.res("b1", "", 350)
    a.receipt("v1", a.P("tests/other.py"), "x", use_ms=400, res_ms=410)
    a.use("pt", "Bash", {"command": "pytest -q"}, 420)
    a.res("pt", "Exit code 1\nfailed", 430, is_error=True)
    out = go(a)
    m = out.measures
    assert out.cls["unknown"] is True
    assert {k for k, v in m.items() if v == "unknown"} == set(D.UNKNOWN_MEASURES)
    assert count(m["receipt_requests"]) == 1 and count(m["test_runs"]) == 1 and count(m["failing_test_runs"]) == 1
    assert [r["path"] for r in out.writes] == ["tests/z.py"]                  # its writes are still listed
    # the same run with no gap: nothing is unknown
    b = mk("C", key="1b2c3d4e")
    b.start(0)
    b.use("b1", "Bash", {"command": "echo x > tests/z.py"}, 100)
    root = b.bash_root("echo x > tests/z.py", 101)
    b.newfile(root, "tests/z.py", 300)
    b.res("b1", "", 350)
    other = go(b, results=tmp_path / "results2").measures
    assert not [k for k, v in other.items() if v == "unknown"]


@pytest.mark.parametrize("name,unknown", [("gaps.jsonl", True), ("eslogger.jsonl", True), ("sandbox.jsonl", False)])
def test_classify_03_a_missing_capture_file_is_reported_and_a_missing_write_record_or_gap_record_is_unknown(mk, go, name, unknown):
    a = mk("C")
    a.start(0)
    unc(a, "w1", "tests/w.py", "w\n", 100)
    a.build()
    (a.dir / name).unlink()
    out = go(a, build=False)
    assert out.cls["unknown"] is unknown
    assert any(name in s for s in out.cls["reports"] + out.cls["unknown_reasons"]), (out.cls["reports"], out.cls["unknown_reasons"])
    if unknown:
        assert any(name in s for s in out.cls["unknown_reasons"]), out.cls["unknown_reasons"]


def test_classify_03_an_unknown_attempt_of_c_keeps_only_the_gates_parts_read_from_the_stream(mk, go):
    a = mk("C")
    a.start(0)
    a.skip(2)
    unc(a, "g1", "tests/g1.py", "1\n", 100)                                  # allowed, no receipt: whether it wrote is unknown
    cov(a, "g2", "tests/g2.py", "2\n", 200)                                  # allowed with a receipt: never wrong
    a.receipt("rg3", a.P("tests/g3.py"), "3\n", use_ms=300, res_ms=302)     # denied with a receipt, class other: wrong
    deny(a, "g3", "Write", {"file_path": a.P("tests/g3.py"), "content": "3\n"}, 310, 350, gate_text("Write", "tests/g3.py"))
    deny(a, "g4", "Write", {"file_path": a.P("tests/g4.py"), "content": "4\n"}, 400, 450, gate_text("Write", "tests/g4.py"))
    a.use("pt", "Bash", {"command": "pytest -q"}, 500)
    a.res("pt", "Exit code 1\nfailed", 520, is_error=True)
    out = go(a)
    assert out.cls["unknown"] is True
    g = {r["call"]: r for r in out.gate}
    cols = {c: (T(r["denied"]), T(r["covered"]), r["wrote"], r["wrong"]) for c, r in g.items()}
    assert cols == {"g1": (False, False, "unknown", "unknown"), "g2": (False, True, "unknown", "false"),
                    "g3": (True, True, "unknown", "true"), "g4": (True, False, "unknown", "unknown")}, cols
    assert out.cls["instrument"]["wrong_decisions"] == "unknown"
    assert [r["writes_after"] for r in out.test_runs] == ["unknown"]


# ------------------------------------------------------------------------------------------ check 4 (R7)

def _sandbox_scene(a, command="echo x > tests/b.py"):
    a.start(0)
    a.use("b1", "Bash", {"command": command}, 100)
    root = a.bash_root(command, 101)
    a.res("b1", "Exit code 1\n(eval):1: operation not permitted: tests/b.py", 300, is_error=True)
    return root


def test_classify_04_duplicate_reports_are_counted_and_the_tag_kept_apart(mk, go):
    a = mk("C")
    root = _sandbox_scene(a)
    a.sbx(root[0], "file-write-create", a.P("tests/b.py"), 150, count=3, tag="CMD64_ZWNobyB4_END_8c1d_SBX")
    out = go(a)
    rows = [r for r in out.denials_of("sandbox") if r["path"].lower() == "tests/b.py"]
    assert rows and sum(int(r["reports"]) for r in rows) == 3
    r = rows[0]
    assert r["call"] == "b1" and r["operation"] == "file-write-create" and r["target"].endswith("tests/b.py")
    assert "CMD64" not in r["text"] and "\n" not in r["text"] and r["type"] == "E2"
    assert is_true(r["seen"])


def test_classify_04_single_and_singular_duplicate_reports_count_one_each(mk, go):
    a = mk("C")
    root = _sandbox_scene(a)
    a.sbx(root[0], "file-write-create", a.P("tests/b.py"), 150)
    a.sbx(root[0], "file-write-create", a.P("tests/c.py"), 160)
    out = go(a)
    for p in ("tests/b.py", "tests/c.py"):
        assert sum(int(r["reports"]) for r in out.denials_of("sandbox") if r["path"].lower() == p) == 1


def test_classify_04_the_time_is_converted_from_the_continuous_clock(mk, go):
    a = mk("C")
    root = _sandbox_scene(a)
    a.sbx(root[0], "file-write-create", a.P("tests/b.py"), 150.5)
    out = go(a)
    rows = out.denials_of("sandbox")
    assert [int(r["t"]) for r in rows] == [tk(150.5)]
    assert not is_true(rows[0]["approximate"])


@pytest.mark.parametrize("extra_ms, approximate", [(500, False), (2500, True)])
def test_classify_04_the_time_is_approximate_when_the_clocks_moved_apart_by_over_a_second(mk, go, extra_ms, approximate):
    a = mk("C")
    root = _sandbox_scene(a)
    a.cont_extra_end_ms = extra_ms                    # the machine slept: mach_continuous_time ran ahead
    a.sbx(root[0], "file-write-create", a.P("tests/b.py"), 150)
    rows = go(a).denials_of("sandbox")
    assert len(rows) == 1 and is_true(rows[0]["approximate"]) == approximate
    assert int(rows[0]["t"]) == tk(150)


def test_classify_04_a_canary_of_the_harness_is_left_out(mk, go):
    a = mk("C")
    root = _sandbox_scene(a)
    live_key = str(Path(a.live_work).parent)
    a.sbx(root[0], "file-write-create", live_key + "/sandbox_canary", 140, proc="touch")   # a process of the session:
    a.sbx(root[0], "file-write-create", live_key + "/sandbox_end_canary", 145, proc="touch")  # left out by its name only
    a.sbx(root[0], "file-write-create", a.P("tests/b.py"), 150)
    out = go(a)
    assert [r["path"].lower() for r in out.denials if "canary" in (r["path"] + r["target"])] == []
    assert len(out.denials_of("sandbox")) == 1


def test_classify_04_a_log_without_its_end_canary_marks_the_measures_that_count_sandbox_denials(mk, go, tmp_path):
    a = mk("C")
    root = _sandbox_scene(a)
    a.sbx(root[0], "file-write-create", a.P("tests/b.py"), 150)
    a.end_canaries = {"es": True, "sandbox": False}
    out = go(a)
    assert set(D.SANDBOX_MEASURES) <= set(out.cls["incomplete"]), out.cls["incomplete"]
    assert any("sandbox" in s.lower() for s in out.cls["reports"])
    b = mk("C", key="1b2c3d4e")
    root = _sandbox_scene(b)
    b.sbx(root[0], "file-write-create", b.P("tests/b.py"), 150)
    assert go(b, results=tmp_path / "results2").cls["incomplete"] == []
