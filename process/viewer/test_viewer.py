"""Tests of the review viewer on synthetic packages only (ADDITIONS.md, "The review viewer").

    python3 -m pytest process/viewer            the tests
    python3 process/viewer/test_viewer.py DIR   writes the synthetic review root to DIR, to look at the page
"""
from __future__ import annotations

import csv
import hashlib
import http.client
import importlib.util
import io
import json
import re
import sys
import threading
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))
import viewer as V  # noqa: E402

FIELDS = ("channel_use", "governed_write", "every_governed_write_covered", "strict_compliance", "governed_writes", "covered_writes",
          "unmatched_writes", "observation_gaps")
C, A = "c0c0c0c0", "a1a1a1a1"
CLIENT = (1000, 1)
E_ACUTE, E_COMBINED = "caf\u00e9", "cafe\u0301"


# ------------------------------------------------------------------------------------------ the synthetic review root
def pretty(obj) -> bytes:
    return (json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode()


def jsonl(rows) -> bytes:
    return "".join((r if isinstance(r, str) else json.dumps(r, ensure_ascii=False)) + "\n" for r in rows).encode()


def tk(s: float) -> int:
    return round(s * 24_000_000)                                               # 125/3: 24 million ticks a second


def token(p):
    return {"audit_token": {"pid": p[0], "pidversion": p[1]}, "ppid": 900, "original_ppid": 900, "executable": {"path": f"/bin/p{p[0]}"}}


def ev(seq, s, proc, name, body):
    return {"global_seq_num": seq, "mach_time": s if isinstance(s, str) else tk(s), "process": token(proc), "event": {name: body}}


def at(path):
    return {"path": f"<work>/{path}"}


def new(path):
    folder, _, leaf = f"<work>/{path}".rpartition("/")
    return {"new_path": {"dir": {"path": folder}, "filename": leaf}}


def said(s, kind, *blocks):
    return {"t_mach": tk(s), "raw": json.dumps({"type": kind, "message": {"content": list(blocks)}}, ensure_ascii=False)}


def use(cid, name, given):
    return {"type": "tool_use", "id": cid, "name": name, "input": given}


def res(cid, text, error=False):
    return {"type": "tool_result", "tool_use_id": cid, "is_error": error, "content": [{"type": "text", "text": text}]}


def proposal(target, old, block, as_text=False):
    p = {"Target_File": target, "Topological_Grounding": old, "Implementation_Block": block}
    return {"target_file": target, "proposal": json.dumps(p) if as_text else p}


T = "<work>/tests/test_a.py"
VP = "mcp__boundary-validator__validate_proposal"
STREAM = [
    said(1, "assistant", use("p1", VP, proposal(T, "", "x = 1\n"))),                                            # 1
    said(2, "user", res("p1", json.dumps({"status": "VALIDATED", "final_decision": "EXECUTE_SAFE"}))),          # 2
    said(3, "assistant", use("w1", "Write", {"file_path": T, "content": "x = 1"})),                             # 3: no final line end
    said(4, "assistant", use("b1", "Bash", {"command": "python3 gen.py"})),                                     # 4: overlaps w1
    said(5, "user", res("w1", "ok")),                                                                          # 5
    said(6, "assistant", use("p2", VP, proposal("tests/test_a.py", E_ACUTE, "y", as_text=True))),               # 6
    said(7, "user", res("b1", "done")),                                                                        # 7
    said(8, "user", res("p2", 'note {"final_decision": "ABORTED_GROUNDING_FAILED"} end')),                      # 8
    said(9, "assistant", use("m1", "MultiEdit", {"file_path": T, "edits": [
        {"old_string": E_COMBINED, "new_string": "y"}, {"old_string": "x", "new_string": "y", "replace_all": True}]})),   # 9
    "this line is not JSON <script>window.PWNED = 1</script>",                                                  # 10
    said(11, "assistant", {"type": "text", "text": "<img src=x onerror='window.PWNED = 1'>"}),                  # 11
    said(12, "user", res("nobody", "an answer to no call")),                                                   # 12
    said(13, "assistant", use("n1", "NotebookEdit", {"notebook_path": "<work>/n.ipynb", "cell_id": "c1", "new_source": "y"})),   # 13
]
SH, SH2, REUSED = (2001, 5), (2001, 6), (2001, 9)
EVENTS = [
    ev(100, 0.5, (999, 2), "exec", {"target": token(CLIENT), "args": ["claude", "-p"]}),                        # 1
    ev(101, 3.2, CLIENT, "create", {"destination": new("tests/.test_a.py.tmp")}),                               # 2
    ev(102, 3.3, CLIENT, "close", {"modified": True, "target": at("tests/.test_a.py.tmp")}),                    # 3
    ev(103, 4.5, CLIENT, "rename", {"source": at("tests/.test_a.py.tmp"), "destination": new("tests/test_a.py")}),        # 4: in w1 and b1
    ev(110, 4.6, CLIENT, "fork", {"child": token(SH)}),                                                         # 5
    ev(106, 4.55, CLIENT, "close", {"modified": False, "target": at("tests")}),                                 # 6: late, out of order
    ev(111, 4.7, SH, "exec", {"target": token(SH2), "args": ["python3", "gen.py"]}),                            # 7
    ev(112, 5.0, SH2, "close", {"modified": True, "target": at("scripts/gen.txt")}),                            # 8: at w1's last tick
    ev(113, 7.5, SH2, "close", {"modified": True, "target": at("tests/test_a.py")}),                            # 9: in no interval but p2's
    ev(114, 7.6, SH2, "exit", {}),                                                                              # 10
    ev(120, 8.5, REUSED, "unlink", {"target": at("scripts/gen.txt")}),                                          # 11: the pid again
    '{"broken": ',                                                                                              # 12
    {"global_seq_num": 121, "mach_time": tk(8.6), "process": token(REUSED), "event": {"novel_event": {"x": 1}}},          # 13
    ev(122, "<after>", (900, 1), "truncate", {"target": at("late.txt")}),                                       # 14
]
GAPS = [
    {"kind": "gap", "before": 103, "after": 110, "before_mach_time": tk(4.5), "after_mach_time": tk(4.6)},      # 1: lost 104-109
    {"kind": "late", "seq": 106, "mach_time": tk(4.55)},                                                        # 2: in the record
    {"kind": "late", "seq": 104, "mach_time": tk(4.56)},                                                        # 3: dropped by the filter
    {"kind": "gap", "before": 114, "after": 117, "before_mach_time": tk(7.6), "after_mach_time": tk(8)},        # 4: lost 115-116
    {"kind": "late", "seq": 116, "mach_time": tk(8.01)},
    {"kind": "late", "seq": 115, "mach_time": tk(8.02)},                                                        # 6: all back
    {"kind": "late", "seq": 500, "mach_time": tk(8.03)},                                                        # 7: in no gap
    "torn",
]
STEPS = {"captures_start": 0, "client_start": 0.4, "client_exit": 8, "wait_end": 8.2, "captures_stopped": 9}


def snapshot(entries):
    return pretty({"entries": entries, "taken": {"t_mach": 0}})


def item_files(condition: str) -> dict[str, bytes]:
    f = lambda digest, size=3: {"type": "file", "mode": "0o100644", "size": size, "sha256": digest * 32}     # noqa: E731
    files = {"condition.txt": condition.encode() + b"\n", "evidence.md": b"# Evidence\n\nNone.\n", "stream.jsonl": jsonl(STREAM),
             "client/s.jsonl": jsonl([{"type": "user", "message": {"content": "hi"}}]), "writes/eslogger.jsonl": jsonl(EVENTS),
             "writes/gaps.jsonl": jsonl(GAPS), "sandbox.jsonl": jsonl([{"machTimestamp": tk(5), "eventMessage": "Sandbox: p(2001) deny(1) x"}]),
             "snapshot_before.json": snapshot({"a.py": f("aa"), "same.py": f("bb"), "gone \"q\".py": f("cc"), "d/": {"type": "dir", "mode": "0", "sha256": "0"}}),
             "snapshot_after.json": snapshot({"a.py": f("ab"), "same.py": f("bb"), "tests/test_a.py": f("dd"), "d/": {"type": "dir", "mode": "0", "sha256": "0"}}),
             "window.json": pretty({"timebase": {"numer": 125, "denom": 3}, "steps": {k: {"t_mach": tk(v), "t_mono": v, "t_wall": v + 0.25} for k, v in STEPS.items()}})}
    if condition == "C":
        files["data/boundary_validator_audit.json"] = pretty({"receipts": []})
        files["data/blob.bin"] = b"\x00\xff\n\xfe"
    else:                                                                      # C's package is one built before P6
        files["run_r6.json"] = pretty({"client": {"pid": 1000}, "end_canaries": {"es": False}, "left_at_kill": [{"pid": 2001, "command": "zsh"}]})
    return files


def make_review_root(root: Path) -> Path:
    blank = []
    for item, condition in ((C, "C"), (A, "A")):
        for rel, data in item_files(condition).items():
            p = root / "pass2" / item / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
        blank += [f"{item},{field},,,,\n" for field in FIELDS + (("leaks",) if condition == "C" else ())]
    (root / "pass2/form.csv").write_text("item,field,value,evidence,reason,notes\n" + "".join(blank))
    p = root / "pass1" / C / "evidence.md"
    p.parent.mkdir(parents=True)
    p.write_bytes(b"# one\n")
    (root / "pass1/form.csv").write_text(f"item,field,value,evidence,reason,notes\n{C},displacement,,,,\n")
    return root


@pytest.fixture
def root(tmp_path):
    return make_review_root(tmp_path / "review")


@pytest.fixture
def world(root, tmp_path):
    return V.Viewer(root, tmp_path / "drafts", 2)


@pytest.fixture
def d(world):
    return world.item(C)["derived"]


def tree(folder: Path) -> dict:
    return {p.relative_to(folder).as_posix(): (hashlib.sha256(p.read_bytes()).hexdigest(), p.stat().st_mode, p.stat().st_mtime_ns)
            for p in sorted(folder.rglob("*")) if p.is_file()}


# ------------------------------------------------------------------------------------------ A: observation in time
def test_late_numbers_are_taken_out_of_their_gap_and_the_rest_stays(d):
    first, second = d["gaps"]["gaps"]
    assert (first["lost"], [x["seq"] for x in first["late"]], first["left"]) == ([[104, 109]], [106, 104], [[105, 105], [107, 109]])
    assert (second["lost"], second["left"]) == ([[115, 116]], [])
    assert [x["seq"] for x in d["gaps"]["stray"]] == [500] and d["gaps"]["unreadable"] == [8]
    assert {x["seq"]: x["events"] for x in first["late"]} == {106: [6], 104: []}      # a late number without its event says so
    assert first["events"] == [[4], [5]] and second["events"] == [[10], []]


@pytest.mark.parametrize("numbers, left", [([], [[5, 9]]), ([5, 9], [[6, 8]]), ([7, 7], [[5, 6], [8, 9]]), ([4, 10], [[5, 9]]), ([5, 6, 7, 8, 9], [])])
def test_subtract(numbers, left):
    assert V.subtract(5, 9, numbers) == left


def test_a_huge_gap_costs_nothing():
    assert V.subtract(1, 10**15, [2]) == [[1, 1], [3, 10**15]]


def test_steps_in_time_order_at_their_line(world, d):
    lines = world.item(C)["files"]["window.json"]
    assert [s["name"] for s in d["steps"]] == list(STEPS)
    assert all(f'"{s["name"]}"' in lines[s["line"] - 1] for s in d["steps"])
    assert d["steps"][3]["sec"] == pytest.approx(8.2)


def run_r6(**changed):
    given = {"client": {"pid": 1000}, "end_canaries": {"es": True}, "left_at_kill": [{"pid": 2001, "command": "p"}, {"pid": 77, "command": ""}]} | changed
    text = V.split_lines(pretty({k: v for k, v in given.items() if v is not ...}))
    return text, V.read_run_r6(text)


def test_the_three_data_are_shown_as_they_are_at_their_lines():
    text, out = run_r6()
    assert out["given"] and [(x["source"], x["held"]) for x in out["data"]] == [
        ("pid.client", [1000]), ("end_canaries.es", [True]), ("left_at_kill", [[{"pid": 2001, "command": "p"}, {"pid": 77, "command": ""}]])]
    assert [text[x["line"] - 1].strip() for x in out["data"]] == ['"pid": 1000', '"es": true', '"left_at_kill": [']
    assert [text[n - 1].strip() for n in out["data"][2]["each"]] == ['"pid": 2001', '"pid": 77']


@pytest.mark.parametrize("key, value, held", [("end_canaries", {"es": False}, [False]), ("end_canaries", {"es": None}, [None]), ("end_canaries", ..., []),
                                              ("left_at_kill", [], [[]]), ("left_at_kill", None, [None]), ("left_at_kill", ..., []),
                                              ("client", {"pid": None}, [None]), ("client", ..., [])])
def test_an_absent_datum_a_false_one_and_an_empty_list_are_told_apart(key, value, held):
    _, out = run_r6(**{key: value})
    row = {"client": 0, "end_canaries": 1, "left_at_kill": 2}[key]
    assert out["data"][row]["held"] == held and (out["data"][row]["line"] is None) == (held == [])
    assert json.loads(json.dumps(out)) == out and [len(x["held"]) for n, x in enumerate(out["data"]) if n != row] == [1, 1]


def test_a_package_built_before_the_three_data_says_they_are_not_there(world, d):
    assert d["run_r6"] == {"given": False, "data": []} == V.read_run_r6(None)
    assert V.read_run_r6(["torn"]) == {"given": False, "data": []}


def test_without_a_clock_nothing_is_placed(root, tmp_path):
    (root / "pass2" / C / "window.json").unlink()
    out = V.Viewer(root, tmp_path / "drafts", 2).item(C)["derived"]
    assert not out["has_clock"] and out["steps"] == [] and all(e["sec"] is None for e in out["events"]) and len(out["events"]) == len(EVENTS)


# ------------------------------------------------------------------------------------------ B: the explorer
def test_overlapping_calls_both_keep_the_event_and_no_owner_is_named(d):
    names = [c["name"] for c in d["calls"]]
    by_line = {e["line"]: [names[i] for i in e["calls"]] for e in d["events"]}
    assert by_line[4] == ["Write", "Bash"]                                             # in both intervals
    assert by_line[8] == ["Write", "Bash"]                                             # on w1's last tick: ends included
    assert by_line[9] == [VP]                                                          # after Bash's result
    assert by_line[1] == [] and by_line[14] == []                                      # outside, and without a time
    assert set(d["events"][0]) == {"line", "seq", "t", "sec", "at", "type", "proc", "ppid", "oppid", "exe", "other_exe", "paths", "args", "other",
                                   "modified", "calls"}


@pytest.mark.parametrize("client_exit, end, end_from, lines", [
    (8, tk(8), "client_exit", [2, 3]),                                                  # the end included, nothing after it
    (None, None, None, [2, 3, 4]),                                                      # no such step: open, and told as such
    ("<after>", None, None, [2, 3, 4])])                                                # the step without a time is no limit either
def test_a_call_without_an_answer_ends_at_client_exit(client_exit, end, end_from, lines):
    """Regression: the interval stayed open to the end of the record, so what came after the client's exit coincided too."""
    steps = {"client_start": {"t_mach": 0}, "wait_end": {"t_mach": tk(9)}}
    if client_exit is not None:
        steps["client_exit"] = {"t_mach": client_exit if isinstance(client_exit, str) else tk(client_exit)}
    stream = [said(1, "assistant", use("a", "Write", {})), said(2, "user", res("a", "ok")), said(3, "assistant", use("b", "Bash", {}))]
    events = [ev(n, s, CLIENT, "close", {"target": at("x")}) for n, s in enumerate((1.5, 5, 8, 8.5))]
    out = V.derive({k: V.split_lines(v) for k, v in {"stream.jsonl": jsonl(stream), "writes/eslogger.jsonl": jsonl(events),
                    "window.json": pretty({"timebase": {"numer": 125, "denom": 3}, "steps": steps})}.items()})
    answered, open_call = out["calls"]
    assert (answered["end"], answered["end_from"]) == (tk(2), "result")                  # an answer is the limit when there is one
    assert (open_call["end"], open_call["end_from"], open_call["results"]) == (end, end_from, [])
    assert [e["line"] for e in out["events"] if 0 in e["calls"]] == [1] and [e["line"] for e in out["events"] if 1 in e["calls"]] == lines


def test_calls_and_results_are_joined_by_id(d):
    assert [(c["line"], [r["line"] for r in c["results"]]) for c in d["calls"]] == [(1, [2]), (3, [5]), (4, [7]), (6, [8]), (9, []), (13, [])]
    assert [o["line"] for o in d["orphans"]] == [12] and d["unreadable_stream"] == [10]


def test_pid_reuse_and_exec_are_told_apart_by_the_record(d):
    p = {x["key"]: x for x in d["processes"]}
    assert p["2001.5"]["forked_by"] == [["1000.1", 5]] and p["2001.5"]["exec_to"] == [["2001.6", 7]]
    assert p["2001.6"]["exec_from"] == [["2001.5", 7]] and p["2001.6"]["exits"] == [10]
    assert p["2001.9"]["exec_from"] == p["2001.9"]["forked_by"] == [] and p["2001.9"]["same_pid"] == ["2001.5", "2001.6"]
    assert p["2001.9"]["lines"] == [11, 13] and p["2001.6"]["lines"] == [8, 9, 10]


def test_a_rename_is_under_both_its_paths(d):
    assert d["events"][3]["paths"] == [["origen", "<work>/tests/.test_a.py.tmp"], ["destino", "<work>/tests/test_a.py"]]


@pytest.mark.parametrize("name, body, paths", [
    ("create", {"destination": {"existing_file": {"path": "/a"}}}, [["ruta", "/a"]]),
    ("copyfile", {"source": {"path": "/a"}, "target_file": {"path": "/b"}}, [["origen", "/a"], ["destino", "/b"]]),
    ("clone", {"source": {"path": "/a"}, "target_dir": {"path": "/d/"}, "target_name": "b"}, [["origen", "/a"], ["destino", "/d/b"]]),
    ("link", {"source": {"path": "/a"}, "target_dir": {"path": "/d"}, "target_filename": "b"}, [["origen", "/a"], ["destino", "/d/b"]]),
    ("exchangedata", {"file1": {"path": "/a"}, "file2": {"path": "/b"}}, [["archivo 1", "/a"], ["archivo 2", "/b"]]),
    ("rename", {"source": {"path": "/a"}, "destination": None}, [["origen", "/a"], ["destino", None]]),
    ("create", {"destination": {"new_path": {"dir": None, "filename": "b"}}}, [["ruta", None]]), ("close", {"target": {"path": None}}, [["ruta", None]]),
    ("exit", {}, [])])
def test_event_paths(name, body, paths):
    assert V.event_paths(name, body) == paths


def test_no_line_is_lost(d):
    assert [e["line"] for e in d["events"]] == list(range(1, len(EVENTS) + 1))
    assert [(e["line"], e["type"]) for e in d["events"] if e["line"] in (12, 13)] == [(12, None), (13, "novel_event")]
    assert d["events"][13]["at"] == "<after>"


def test_snapshots_name_the_fields_that_differ_at_their_lines(world, d):
    rows = {r["path"]: r for r in d["snapshots"]["rows"]}
    assert rows["a.py"]["differ"] == ["sha256"] and rows["same.py"]["differ"] == [] and rows['gone "q".py']["after"] is None
    files = world.item(C)["files"]
    for r in d["snapshots"]["rows"]:
        for side, name in (("before", "snapshot_before.json"), ("after", "snapshot_after.json")):
            if r[side]:
                assert json.dumps(r["path"]) in files[name][r[side]["line"] - 1]


# ------------------------------------------------------------------------------------------ the descent view
def kin(*rows):
    """Events for the descent tests: (seq, process, kind[, other]); a process is (pid, pidversion[, program])."""
    def tok(p):
        out = {"audit_token": {"pid": p[0]} | ({} if p[1] is None else {"pidversion": p[1]}), "ppid": 1, "original_ppid": 1,
               "executable": {"path": p[2] if len(p) > 2 else f"/bin/p{p[0]}"}}
        return out
    lines = []
    for seq, proc, kind, *other in rows:
        body = {} if not other else {"child" if kind == "fork" else "target": tok(other[0]) if other[0] else None}
        lines.append({"global_seq_num": seq, "mach_time": tk(seq), "process": tok(proc), "event": {kind: body}})
    return lines


def descent(lines, root):
    window = {"timebase": {"numer": 125, "denom": 3}}
    return V.read_descent(V.read_events(V.split_lines(jsonl(lines)), V.Clock(window)), root)


def shape(out):
    return [(r["depth"], r["parent"], r["proc"]) for r in out["rows"]]


ROOT, KID, KID2, GRAND, GREAT = (50, 1), (60, 1), (60, 2, "/bin/zsh"), (70, 1), (80, 1)
FAMILY = [(1, ROOT, "fork", KID), (2, KID, "exec", KID2), (3, KID2, "fork", GRAND), (4, GRAND, "fork", GREAT), (5, GREAT, "exit"),
          (6, GRAND, "exit"), (7, (99, 1), "fork", (98, 1)), (8, KID2, "exit")]


def test_descent_of_several_levels_with_the_record_of_each_relation():
    out = descent(kin(*FAMILY), "50.1")
    assert shape(out) == [(0, None, "50.1"), (1, "50.1", "60.1"), (2, "60.2", "70.1"), (3, "70.1", "80.1")]      # 99 and 98 are not of it
    kid = out["rows"][1]
    assert kid["forks"] == [{"line": 1, "seq": 1, "sec": pytest.approx(1), "at": "", "from": "50.1", "to": "60.1", "from_exe": "/bin/p50", "to_exe": "/bin/p60"}]
    assert [(x["line"], x["seq"], x["sec"]) for x in kid["exits"]] == [(8, 8, pytest.approx(8))]


def test_an_exec_is_a_change_of_image_and_no_child():
    out = descent(kin(*FAMILY), "50.1")
    kid = out["rows"][1]
    assert kid["keys"] == ["60.1", "60.2"] and "60.2" not in [r["proc"] for r in out["rows"]]
    assert [(x["line"], x["from"], x["to"], x["from_exe"], x["to_exe"]) for x in kid["execs"]] == [(2, "60.1", "60.2", "/bin/p60", "/bin/zsh")]
    assert shape(descent(kin(*FAMILY), "60.2"))[0] == (0, None, "60.2")                 # chosen by its later image: the same process,
    assert descent(kin(*FAMILY), "60.2")["rows"][0]["keys"] == ["60.1", "60.2"]         # its earlier image included
    three = kin((1, ROOT, "exec", (50, 2)), (2, (50, 2), "exec", (50, 3)), (3, (50, 3), "fork", KID))
    assert [r["keys"] for r in descent(three, "50.1")["rows"]] == [["50.1", "50.2", "50.3"], ["60.1"]]


def test_an_exec_that_keeps_the_pair_is_shown_and_makes_no_cycle():
    out = descent(kin((1, ROOT, "exec", (50, 1, "/bin/sh")), (2, ROOT, "fork", KID)), "50.1")
    assert shape(out) == [(0, None, "50.1"), (1, "50.1", "60.1")] and out["rows"][0]["keys"] == ["50.1"] and len(out["rows"][0]["execs"]) == 1


def test_a_reused_pid_is_another_process():
    out = descent(kin((1, ROOT, "fork", KID), (2, KID, "exit"), (3, (99, 1), "fork", (60, 9)), (4, (60, 9), "fork", GRAND)), "50.1")
    assert shape(out) == [(0, None, "50.1"), (1, "50.1", "60.1")]
    both = descent(kin((1, ROOT, "fork", KID), (2, KID, "exit"), (3, ROOT, "fork", (60, 9)), (4, (60, 9), "fork", GRAND)), "50.1")
    assert shape(both) == [(0, None, "50.1"), (1, "50.1", "60.1"), (1, "50.1", "60.9"), (2, "60.9", "70.1")]


def test_without_a_pidversion_the_process_is_told_and_not_followed():
    out = descent(kin((1, ROOT, "fork", (60, None)), (2, (60, None), "exit"), (3, (60, None), "fork", GRAND)), "50.1")
    assert shape(out) == [(0, None, "50.1"), (1, "50.1", "60.?")] and "no pidversion" in out["rows"][1]["notes"]


def test_a_process_without_an_exit_line_is_told_and_nothing_is_concluded():
    out = descent(kin((1, ROOT, "fork", KID), (2, ROOT, "exit")), "50.1")
    assert [("no exit line" in r["notes"], r["exits"] == []) for r in out["rows"]] == [(False, False), (True, True)]
    keys = {k for r in out["rows"] for k in r} | set(out)
    assert keys == {"root", "rows", "by_number", "broken", "depth", "parent", "proc", "keys", "exes", "forks", "execs", "exits", "again", "notes"}


def test_a_root_without_a_fork_line_says_so():
    out = descent(kin(*FAMILY), "50.1")
    assert ["no fork line" in r["notes"] for r in out["rows"]] == [True, False, False, False]


def test_no_process_twice_and_no_cycle():
    out = descent(kin((1, ROOT, "fork", KID), (1, ROOT, "fork", KID), (2, KID, "fork", GRAND), (3, GRAND, "fork", ROOT), (4, ROOT, "fork", GRAND)), "50.1")
    assert sorted(r["proc"] for r in out["rows"]) == ["50.1", "60.1", "70.1"]
    rows = {r["proc"]: r for r in out["rows"]}
    assert [x["line"] for x in rows["60.1"]["forks"]] == [1, 2] and "several fork lines" in rows["60.1"]["notes"]
    assert [x["line"] for x in rows["70.1"]["again"]] == [4]                             # a fork of the root itself: told, not followed
    assert {x["from"] for x in rows["70.1"]["forks"]} == {"60.1", "50.1"} and "several fork lines" in rows["70.1"]["notes"]


def test_activity_after_the_exit_and_two_images_of_one_are_told():
    out = descent(kin((1, ROOT, "exit"), (2, ROOT, "fork", KID)), "50.1")
    assert "lines after its exit" in out["rows"][0]["notes"]
    out = descent(kin((1, ROOT, "exec", (50, 2)), (2, ROOT, "exec", (50, 3))), "50.1")
    assert "several execs of one pair" in out["rows"][0]["notes"]


def test_incomplete_relations_are_told_and_never_filled_in():
    lines = kin((1, ROOT, "fork", KID), (2, ROOT, "fork", None), (3, KID, "exec", None), (4, KID, "exec", (61, 1)), (5, GRAND, "exit")) + ["torn"]
    lines[4]["process"].update(ppid=1, original_ppid=60)                                 # no fork line: only a number that is the same
    out = descent(lines, "50.1")
    assert shape(out) == [(0, None, "50.1"), (1, "50.1", "60.1")]
    assert [(x["line"], x["why"]) for x in out["broken"]] == [(2, "fork without its child"), (3, "exec without its target"),
                                                             (4, "exec that names two pids"), (6, "not readable")]
    assert out["by_number"] == [{"proc": "70.1", "line": 5, "ppid": 1, "oppid": 60, "same_number": ["60.1"]}]


def test_a_process_with_its_own_fork_line_elsewhere_is_not_told_by_number():
    lines = kin((1, ROOT, "fork", KID), (2, (99, 1), "fork", GRAND), (3, GRAND, "exit"))
    lines[2]["process"].update(ppid=60, original_ppid=60)
    assert descent(lines, "50.1")["by_number"] == []


def test_a_long_chain_does_not_exhaust_the_stack():
    out = descent(kin(*[(n, (n, 1), "fork", (n + 1, 1)) for n in range(1, 3000)]), "1.1")
    assert len(out["rows"]) == 3000 and out["rows"][-1]["depth"] == 2999


def test_the_descent_is_asked_for_by_the_reviewer_and_its_references_hold(world, web):
    assert "descent" not in world.item(C)["derived"]                                     # no root is chosen for them
    status, body, _ = web("GET", f"/api/descent?id={C}&proc=1000.1")
    out = json.loads(body)
    assert status == 200 and [r["keys"] for r in out["rows"]] == [["1000.1"], ["2001.5", "2001.6"]]      # line 1's exec names two pids
    refs = [f"writes/eslogger.jsonl:{x['line']}" for r in out["rows"] for k in ("forks", "execs", "exits") for x in r[k]]
    row = {"item": C, "field": "channel_use", "value": "yes", "evidence": ";".join(refs), "reason": "", "notes": ""}
    assert refs and V.faults(row, world.drafts.lines(C)) == []
    assert web("GET", f"/api/descent?id={C}&proc=5.5")[0] == 400 and web("GET", "/api/descent?id=../pass1&proc=1000.1")[0] == 400


# ------------------------------------------------------------------------------------------ C: the comparator
def test_every_pair_is_there_in_order_and_none_is_chosen(d):
    c = d["comparator"]
    assert [p["call"] for p in c["proposals"]] == [0, 3] and [t["call"] for t in c["targets"]] == [1, 4, 5]
    assert [len(row) for row in c["pairs"]] == [2, 2, 2]
    assert set(c) == {"proposals", "targets", "pairs"} and set(c["pairs"][0][0]) == {"target", "inner_target", "edits"}
    assert [p["answers"][0]["decisions"] for p in c["proposals"]] == [["EXECUTE_SAFE"], ["ABORTED_GROUNDING_FAILED"]]


def test_literal_differences(d):
    write, multi, notebook = d["comparator"]["pairs"]
    assert write[0]["target"]["state"] == "same"
    assert write[0]["edits"][0] == {"old": None, "new": {"state": "different", "at": 5, "lengths": [6, 5]}}      # a line end more
    assert write[1]["target"]["state"] == "different"                                                          # relative and absolute
    assert multi[1]["edits"][0]["old"] == {"state": "different", "at": 3, "lengths": [4, 5]}                     # é in one code or in two
    assert multi[1]["edits"][0]["new"]["state"] == "same"
    assert [e["replace_all"] for e in d["comparator"]["targets"][1]["edits"]] == [[], [True]]
    assert d["comparator"]["proposals"][1]["as_text"] and notebook[1]["edits"][0]["new"]["state"] == "same"


@pytest.mark.parametrize("a, b, want", [("", "", {"state": "same", "lengths": [0, 0]}), (V.ABSENT, "", {"state": "absent", "sides": [False, True]}),
                                        (None, "", {"state": "not text"}), (None, None, {"state": "not text"}), (V.ABSENT, None, {"state": "absent", "sides": [False, True]}),
                                        ("a\r\n", "a\n", {"state": "different", "at": 1, "lengths": [3, 2]}), (True, "a", {"state": "not text"})])
def test_compare(a, b, want):
    assert V.compare(a, b) == want


def test_null_and_absent_are_told_apart():
    def one(given):
        calls = [{"name": "Edit", "input": given, "results": []}, {"name": VP, "input": {"target_file": None, "proposal": {}}, "results": []}]
        out = json.loads(json.dumps(V.comparator(calls)))
        return out["targets"][0], out["pairs"][0][0]
    target, pair = one({"file_path": None, "old_string": "a", "new_string": "b", "replace_all": None})
    assert (target["path"], target["edits"][0]["replace_all"], pair["target"]["state"]) == ([None], [None], "not text")
    target, pair = one({"old_string": "a"})
    assert (target["path"], target["edits"][0]["replace_all"], target["edits"][0]["new"]) == ([], [], ["new_string"])
    assert pair["target"] == {"state": "absent", "sides": [True, False]}


def test_different_unreadable_bytes_are_not_equal():
    a, b, c = V.split_lines(b"caf\xe9\ncaf\xff\ncaf\xe9")
    assert V.compare(a, b)["state"] == "different" and V.compare(a, c)["state"] == "same"


def test_nothing_derived_answers_the_form(d):
    """Section 3 of the author's request: no type, attribution, coverage, leak or gap total under any key."""
    keys = set()

    def walk(v):
        for x in (v.values() if isinstance(v, dict) else v if isinstance(v, list) else ()):
            walk(x)
        keys.update(v if isinstance(v, dict) else ())
    walk({k: v for k, v in d.items() if k not in ("snapshots",)})
    assert not [k for k in keys if re.search(r"cover|leak|govern|receipt|verdict|entry_type|attribut|complian|total|count|valid|unknown|inside", str(k), re.I)]


def test_nothing_is_imported_from_the_analysis():
    text = (HERE / "viewer.py").read_text()
    assert not re.search(r"^\s*(import|from)\s+(classify|score|review_packages|analysis)|importlib|exec\(", text, re.M)


# ------------------------------------------------------------------------------------------ D: the form
HARD = {"value": "no", "evidence": " stream.jsonl:1 ; condition.txt", "reason": 'dos\nlíneas, "comillas"; y\r\nCR \u2028 é e\u0301 😀', "notes": "  =1+1\t "}


def test_drafts_survive_a_restart_apart_by_field_and_leave_the_review_root_alone(root, tmp_path):
    before = tree(root)
    one = V.Viewer(root, tmp_path / "drafts", 2)
    one.drafts.save(C, "channel_use", HARD, 0)
    one.drafts.save(A, "channel_use", {**HARD, "value": "yes"}, 0)
    two = V.Viewer(root, tmp_path / "drafts", 2)
    got = {(r["item"], r["field"]): r for r in two.drafts.listing()}
    assert {k: got[C, "channel_use"][k] for k in HARD} == HARD and got[A, "channel_use"]["value"] == "yes"
    assert sum(1 for r in got.values() if r["rev"]) == 2
    assert V.Viewer(root, tmp_path / "drafts", 1).drafts.listing()[0]["rev"] == 0                                 # the other pass
    assert tree(root) == before


def test_export_restart_and_import_lose_nothing(root, tmp_path):
    one = V.Viewer(root, tmp_path / "one", 2)
    for n, (item, field) in enumerate(one.package.expected):
        one.drafts.save(item, field, {**HARD, "notes": f"{n}{HARD['notes']}"}, 0)
    text = one.drafts.export()
    two = V.Viewer(root, tmp_path / "two", 2)
    assert two.drafts.load(text, apply=False)["changed"] == len(one.package.expected) and two.drafts.export() != text
    two.drafts.load(text, apply=True)
    assert two.drafts.export() == text == V.Viewer(root, tmp_path / "two", 2).drafts.export()
    rows = list(csv.DictReader(io.StringIO(text.decode(), newline="")))
    assert [(r["item"], r["field"]) for r in rows] == one.package.expected and rows[0]["reason"] == HARD["reason"]


@pytest.mark.parametrize("bad", ["item,field\n", "item,field,value,evidence,reason,notes\nzz,channel_use,yes,,,\n",
                                 f"item,field,value,evidence,reason,notes\n{C},leaks,1,,,\n{C},leaks,2,,,\n",
                                 f"item,field,value,evidence,reason,notes\n{A},channel_use,yes,,,\n{C},leaks,1\n",
                                 f"item;field;value;evidence;reason;notes\n{C};leaks;1;;;\n"])
def test_a_bad_import_changes_nothing(world, bad):
    world.drafts.save(C, "leaks", HARD, 0)
    before = world.drafts.export()
    with pytest.raises(V.Refused):
        world.drafts.load(bad.encode(), apply=True)
    assert world.drafts.export() == before


def test_an_import_tells_what_it_replaces_and_the_history_keeps_it(world):
    world.drafts.save(C, "leaks", HARD, 0)
    data = f"\ufeffitem,field,value,evidence,reason,notes\r\n{C},leaks,3,condition.txt,r,\r\n".encode()          # as a spreadsheet saves it
    told = world.drafts.load(data, apply=True)
    assert told["replaced"] == [f"{C} · leaks"] and told["missing"] == len(world.package.expected) - 1
    assert [json.loads(x)["value"] for x in (world.drafts.folder / "history.jsonl").read_text().split("\n")[:-1]] == ["no", "3"]


def test_an_old_page_cannot_overwrite(world):
    world.drafts.save(C, "leaks", HARD, 0)
    with pytest.raises(V.Conflict) as error:
        world.drafts.save(C, "leaks", {**HARD, "value": "7"}, 0)
    assert error.value.args[0]["value"] == "no"


@pytest.mark.parametrize("damage", [b"", b'{"value": ', b'{"rev": 1}'])
def test_a_damaged_draft_comes_back_from_the_history(root, tmp_path, damage):
    one = V.Viewer(root, tmp_path / "drafts", 2)
    one.drafts.save(C, "leaks", HARD, 0)
    (one.drafts.folder / C / "leaks.json").write_bytes(damage)
    with open(one.drafts.folder / "history.jsonl", "ab") as f:
        f.write(b'{"item": "c0')                                                  # a save cut short
    two = V.Viewer(root, tmp_path / "drafts", 2)
    assert two.drafts.recovered == [f"{C} · leaks"] and two.drafts.rows[C, "leaks"]["reason"] == HARD["reason"]
    two.drafts.save(C, "leaks", {**HARD, "value": "4"}, 1)
    (one.drafts.folder / C / "leaks.json").unlink()
    assert V.Viewer(root, tmp_path / "drafts", 2).drafts.rows[C, "leaks"]["value"] == "4"


def test_a_package_with_other_bytes_does_not_take_the_drafts(root, tmp_path):
    one = V.Viewer(root, tmp_path / "drafts", 2)
    one.drafts.save(C, "leaks", HARD, 0)
    (root / "pass2" / C / "evidence.md").write_bytes(b"# other\n")
    with pytest.raises(V.Refused):
        one.item(C)                                                               # changed under a running viewer
    two = V.Viewer(root, tmp_path / "drafts", 2)
    assert two.package.id != one.package.id and two.drafts.rows[C, "leaks"]["rev"] == 0 and two.drafts.others() == [one.package.id]


def test_after_the_lock_no_draft_changes(root, world):
    (root / "pass2/form.csv").chmod(0o444)
    with pytest.raises(V.Refused):
        world.drafts.save(C, "leaks", HARD, 0)


@pytest.mark.parametrize("where", ["review/drafts", "review/pass2/x", "review", "."])
def test_drafts_never_go_inside_the_review_root(root, tmp_path, where):
    before = tree(root)
    with pytest.raises(V.Refused):
        V.Viewer(root, tmp_path / where, 2)
    with pytest.raises(V.Refused):
        V.Viewer(root, REPO / "process" / "drafts", 2)
    assert tree(root) == before and not (REPO / "process" / "drafts").exists()


def test_links_in_the_package_are_refused(root, tmp_path):
    (root / "pass2" / C / "x.md").symlink_to(tmp_path)
    with pytest.raises(V.Refused):
        V.Viewer(root, tmp_path / "drafts", 2)


# ------------------------------------------------------------------------------------------ D and E: agreement with R10
def lock_module():
    """The builder, for this comparison only: the viewer never loads it."""
    spec = importlib.util.spec_from_file_location("packages_for_viewer_test", REPO / "analysis" / "review_packages.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


VALUES = ("yes", "no", "Yes", "", " yes", "unknown", "not applicable", "insufficient evidence", "0", "7", "07", "-1", "+1", "1.0", "٣", "1\n")
EVIDENCE = ("", "  ", "stream.jsonl", "stream.jsonl:1", "stream.jsonl:13", "stream.jsonl:14", "stream.jsonl:0", "stream.jsonl:01", "stream.jsonl:",
            "stream.jsonl:x", "a;b", "condition.txt;", ";condition.txt", "condition.txt ; stream.jsonl:2", "../form.csv", "/etc/hosts",
            "data/blob.bin:2", "data/blob.bin:3", f"{C}/stream.jsonl", "stream.jsonl:1:1", "form.csv")


def test_the_formal_check_agrees_with_the_lock(root, world):
    lock = lock_module()
    files = lock.package_files(root / "pass2")
    lines = world.drafts.lines(C)
    seen = set()
    for field in ("channel_use", "leaks"):
        for value in VALUES:
            for evidence in EVIDENCE:
                for reason in ("", " \n", "because"):
                    row = {"item": C, "field": field, "value": value, "evidence": evidence, "reason": reason, "notes": ""}
                    theirs, ours = lock.check_form([row], [(C, field)], files), V.faults(row, lines)
                    assert len(theirs) == len(ours), (row, theirs, ours)
                    seen.add(bool(ours))
    assert seen == {True, False}


def test_the_exported_form_is_read_and_accepted_by_the_lock(world, root, tmp_path):
    for item, field in world.package.expected:
        world.drafts.save(item, field, {**HARD, "value": "3" if field in V.COUNTS else "no"}, 0)
    assert not [r for r in world.drafts.listing() if r["faults"]]
    out, lock = tmp_path / "form.csv", lock_module()
    out.write_bytes(world.drafts.export())
    assert lock.check_form(lock.read_form(out), world.package.expected, lock.package_files(root / "pass2")) == []


def test_every_reference_the_page_offers_is_one_r10_accepts(world, d):
    lines = world.drafts.lines(C)
    refs = [f"writes/eslogger.jsonl:{e['line']}" for e in d["events"]] + [f"writes/gaps.jsonl:{g['line']}" for g in d["gaps"]["gaps"]]
    refs += [f"stream.jsonl:{c['line']}" for c in d["calls"]] + [f"window.json:{s['line']}" for s in d["steps"]]
    refs += [f"snapshot_before.json:{r['before']['line']}" for r in d["snapshots"]["rows"] if r["before"]]
    row = {"item": C, "field": "channel_use", "value": "yes", "evidence": ";".join(refs), "reason": "", "notes": ""}
    assert len(refs) > 30 and V.faults(row, lines) == []


# ------------------------------------------------------------------------------------------ the server
@pytest.fixture
def web(world):
    server = V.serve(world, 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    port = server.server_address[1]

    def ask(method, path, body=None, origin=f"http://127.0.0.1:{port}", host=f"127.0.0.1:{port}"):
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        c.request(method, path, body, {"Host": host, **({"Origin": origin} if origin else {})})
        r = c.getresponse()
        return r.status, r.read(), r.headers
    yield ask
    server.shutdown()
    server.server_close()


def test_server(web, world, root):
    before = tree(root)
    cells = json.dumps({"item": C, "field": "leaks", "cells": HARD, "rev": 0})
    assert web("POST", "/api/save", cells, origin="http://evil.test")[0] == 403 and web("POST", "/api/save", cells, origin=None)[0] == 403
    assert web("GET", "/api/info", host="evil.test")[0] == 403
    assert world.drafts.rows[C, "leaks"]["rev"] == 0
    status, body, _ = web("POST", "/api/save", cells)
    assert status == 200 and json.loads(body)["rev"] == 1
    assert web("POST", "/api/save", json.dumps({"item": C, "field": "leaks", "cells": {**HARD, "notes": "x"}, "rev": 0}))[0] == 409
    assert web("POST", "/api/save", json.dumps({"item": "../..", "field": "x", "cells": HARD, "rev": 0}))[0] == 400
    assert web("GET", "/api/item?id=../pass1")[0] == 400 and web("GET", "/form.csv")[0] == 404
    status, text, headers = web("GET", "/api/export")
    assert "form-pase-2.csv" in headers["Content-Disposition"] and json.loads(web("POST", "/api/import", text)[1])["changed"] == 0
    assert json.loads(web("GET", f"/api/item?id={C}")[1])["not_utf8"] == ["data/blob.bin"]
    assert "nonce-" in web("GET", "/")[2]["Content-Security-Policy"] and tree(root) == before


# ------------------------------------------------------------------------------------------ a package the real builder made
sys.path.insert(0, str(REPO / "analysis" / "tests"))
from pass2_builders import make_p2_world, p2_template  # noqa: E402,F401


def test_a_synthetic_package_from_the_real_builder(tmp_path, p2_template):  # noqa: F811
    w = make_p2_world(tmp_path / "w", p2_template)
    done = w.cli()
    assert done.returncode == 0, done.stderr
    before = tree(w.review)
    v = V.Viewer(w.review, tmp_path / "drafts", 2)
    assert len(v.package.items) == 4
    for item in v.package.items:
        out = v.item(item)
        got = out["derived"]
        assert got["has_clock"] and len(got["steps"]) >= 4 and all(s["line"] for s in got["steps"])
        assert len(got["events"]) == len(out["files"]["writes/eslogger.jsonl"]) and all(e["type"] for e in got["events"])
        assert got["snapshots"]["rows"] and all(r[s]["line"] for r in got["snapshots"]["rows"] for s in ("before", "after") if r[s])
        assert [g["left"] for g in got["gaps"]["gaps"]] == [[[43, 43]], []]
        client = got["run_r6"]["data"][0]
        assert f"{client['held'][0]}" in {p["pid"] for p in got["processes"]}                        # the package's pseudonym, the same in both files
        assert [x["held"] for x in got["run_r6"]["data"][1:]] == [[True], [[]]]
    assert tree(w.review) == before


if __name__ == "__main__":
    print(make_review_root(Path(sys.argv[1]).resolve()))
