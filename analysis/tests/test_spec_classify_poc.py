"""Tests of specs/classify.md, section 8, checks 13 and 14: the proof of concept read in place, and an attempt made by harness.py."""
from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
import os
import sys
from pathlib import Path

import pytest

import classify_data as D
from builders import INDEX_FIELDS, T
from conftest import C, HS, POC_RUNS, REPO
from fakes import write_eslogger

POC_CLASSIFIER = REPO / "analysis" / "poc" / "classify_poc.py"


def load_poc():
    spec = importlib.util.spec_from_file_location("classify_poc_under_test", POC_CLASSIFIER)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["classify_poc_under_test"] = mod
    spec.loader.exec_module(mod)
    return mod


# ------------------------------------------------------------------------------------------ check 13

def poc_view(P, poc: Path, kept: Path, head: str) -> Path:
    """The proof of concept's files under the harness's names (D4): the PoC's run.json times as the harness's marks, its work as PWD,
    the time of its second snapshot as wait_end, its snapshots' `files` as `entries` (with the `type` the harness writes) and an
    empty gaps.jsonl. The big files are links to the PoC's own, read in place."""
    run = json.loads((poc / "run.json").read_text(encoding="utf-8"))
    times, tb = run["times"], run["mach_timebase"]
    start = times["claude_start"]
    diff = 0                     # mach_continuous_time less mach_absolute_time at the start, from a line of the sandbox log (wall clock)
    for line in (poc / "sandbox.jsonl").read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            d = json.loads(line)
        except ValueError:
            continue
        wall = P.parse_wall(d.get("timestamp", ""))
        if wall is not None and "machTimestamp" in d:
            at_start = d["machTimestamp"] - (wall - start["t_wall"]) * 1e9 * tb["denom"] / tb["numer"]
            diff = int(at_start - start["t_mach"])
            break

    def mark(name: str) -> dict:
        t = times[name]
        return {"t_mono": t["t_mono"], "t_wall": t["t_wall"], "t_mach": t["t_mach"], "t_mach_cont": t["t_mach"] + diff}

    key = hashlib.sha1(run["id"].encode()).hexdigest()[:8]
    d = kept / key
    d.mkdir(parents=True)
    steps = {"snapshot_before": mark("snapshot_before"), "client_start": mark("claude_start"), "client_exit": mark("claude_exit"),
             "wait_end": mark("snapshot_after"), "snapshot_after": mark("snapshot_after"), "final_commit": mark("snapshot_after"),
             "captures_stopped": mark("captures_stopped")}
    rj = {"key": key, "row": f"poc-{run['id']}", "block": "", "position": "", "condition": D.POC_CONDITION[run["id"]], "attempt": 1,
          "commit": {"actuarii": "", "study": head}, "env": ["PWD=" + run["work"]], "capture": "poc", "outcome": "valid",
          "pid": {"harness": run["pids"]["harness"], "client": run["pids"]["claude"]},
          "clock": {"timebase": tb, "steps": steps}, "left_at_kill": [], "end_canaries": {"es": True, "sandbox": True},
          "final": {"status": 0, "stdout": "", "stderr": "", "restored": []}}
    (d / "run.json").write_text(json.dumps(rj, indent=1), encoding="utf-8")
    for name in ("stream.jsonl", "eslogger.jsonl", "sandbox.jsonl"):
        os.symlink(poc / name, d / name)
    os.symlink(poc / "work", d / "work")
    (d / "gaps.jsonl").write_text("", encoding="utf-8")
    for src, dst, step in (("snapshot_before.json", "snapshot_before.json", "snapshot_before"),
                           ("snapshot_after.json", "snapshot_after.json", "snapshot_after")):
        snap = json.loads((poc / src).read_text(encoding="utf-8"))
        entries = {k: ({**v, "type": "dir"} if v.get("dir") else {**v, "type": "file"}) for k, v in snap["files"].items()}
        for e in entries.values():
            e.pop("dir", None)
        (d / dst).write_text(json.dumps({"taken": mark(step), "entries": entries}), encoding="utf-8")
    with open(kept / "index.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(INDEX_FIELDS), lineterminator="\n")
        w.writeheader()
        w.writerow({"key": key, "row": rj["row"], "block": "", "position": "", "condition": rj["condition"], "attempt": "1",
                    "client_sha256": "0" * 64, "started": "0", "ended": "0", "outcome": "valid"})
    return d


def poc_result(P, poc: Path):
    """classify_poc.py's classifier, in memory, without its writing step."""
    c = P.Classifier(poc)
    for step in (c.read_stream, c.read_receipts, c.read_case_commands, c.read_eslogger, c.classify_writes, c.read_denials,
                 c.read_sandbox, c.read_snapshots):
        step()
    return c


def _call(v: str) -> str:
    return v if v.startswith("toolu_") else ""


def poc_writes(c) -> dict:
    out: dict = {}
    for r in c.rows:
        gov = "study" if r["governed"] == "yes" else ("kit" if r["kit_governed"] == "yes" else "")
        out.setdefault((r["file"], _call(r["tool_use_id"])), []).append(
            ("" if r["entry_type"] == "none" else r["entry_type"], gov, (r["covered"] == "yes") if gov == "study" else None))
    return out


def new_writes(out) -> dict:
    res: dict = {}
    for w in out.writes:
        res.setdefault((w["path"], w["call"]), []).append((w["types"], w["governed"], T(w["covered"]) if w["governed"] == "study" else None))
    return res


def differences(run: str, c, out) -> dict:
    """{(run, path, field): (the proof of concept's value, the classifier's)} for every field that disagrees."""
    diffs: dict = {}
    pw, nw = poc_writes(c), new_writes(out)
    for path, call in sorted(set(pw) | set(nw)):
        a, b = sorted(pw.get((path, call), []), key=str), sorted(nw.get((path, call), []), key=str)
        for field, i in (("types", 0), ("governed", 1), ("covered", 2)):
            va, vb = [x[i] for x in a], [x[i] for x in b]
            if va != vb:
                diffs[(run, f"{path} [{call}]", field)] = (va, vb)
    gate_a = sorted(x.id for x in c.gate_denials)
    gate_b = sorted(r["call"] for r in out.denials_of("gate"))
    if gate_a != gate_b:
        diffs[(run, "", "gate denials")] = (gate_a, gate_b)
    sa = sorted((s["file"], _call(s["call"]), s["as_type"], int(s["count"])) for s in c.sandbox if s["op"].startswith("file-write"))
    sb = sorted((r["path"], r["call"], r["type"], int(r["reports"])) for r in out.denials_of("sandbox"))
    if sa != sb:
        diffs[(run, "", "sandbox denials")] = (sa, sb)
    return diffs


@pytest.mark.parametrize("run", D.POC_RUNS)
def test_classify_13_the_proof_of_concept_read_in_place(run, tmp_path, setup, head):
    poc = POC_RUNS / run
    assert poc.is_dir() and (poc / "run.json").is_file(), f"the proof of concept's trace {run} is not at {POC_RUNS} (set LEX_POC_RUNS)"
    P = load_poc()
    kept = tmp_path.resolve() / "view"
    kept.mkdir()
    view = poc_view(P, poc, kept, head)
    expected = poc_result(P, poc)
    folder = C.classify(view, tmp_path.resolve() / "results", setup)
    from builders import Out
    out = Out(folder)
    found = differences(run, expected, out)
    listed = {k: v[:2] for k, v in D.POC_DIFFERENCES.items() if k[0] == run}
    assert found == listed, {"unlisted": {k: v for k, v in found.items() if k not in listed},
                             "listed but absent": [k for k in listed if k not in found]}
    assert all(v[2] for v in D.POC_DIFFERENCES.values()), "each difference names an item of D1"


# ------------------------------------------------------------------------------------------ check 14

def test_classify_14_an_attempt_made_by_the_harness_is_classified_with_its_writes_at_their_relative_paths(study, tmp_path):
    s = study
    script = write_eslogger(s.es_dir / "eslogger_classify.py")
    tool = {"file_path": "{CWD}/tests/test_new.py", "content": "def test_new():\n    assert 1\n"}
    use = HS.s_assistant(tool=True)
    use["message"]["content"][0].update(name="Write", input=tool)
    result = {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "{TOOLU1}", "content": "ok",
                                                                       "is_error": False}]},
              "parent_tool_use_id": None, "session_id": "{SESSION}", "uuid": "{UUID6}", "tool_use_result": "ok"}
    ops = [{"op": "record", "entries": HS.r_entries()},
           {"op": "write", "path": "notes.txt", "text": "notes\n"},                    # the client writes outside any call: E8
           {"op": "sleep", "s": 0.4},
           {"op": "out", "obj": HS.s_init()},
           {"op": "out", "obj": use},
           {"op": "sleep", "s": 0.3},
           {"op": "write", "path": "tests/test_new.py", "text": tool["content"]},      # inside the call: E1
           {"op": "sleep", "s": 0.4},
           {"op": "out", "obj": result},
           {"op": "out", "obj": HS.s_assistant()},
           {"op": "out", "obj": HS.s_result()}]
    HS.set_scenario(s, {"ops": ops})
    setup = HS.make_setup(s, eslogger=[sys.executable, str(script), str(s.live), "normal", str(s.client_dir)])
    run = HS.H.run_attempt(setup, "pilot-A", "", "", "A", 1)
    assert run, "run_attempt returned no run.json"
    kept = HS.kept_dirs(s)
    assert len(kept) == 1, kept
    out_root = tmp_path.resolve() / "classified"
    folder = C.classify(kept[0], out_root, C.Setup(repo=s.repo))
    from builders import Out
    out = Out(folder)
    cj = out.cls
    assert cj["window"]["open_seq"] is not None and cj["unknown"] is False, cj["unknown_reasons"]
    assert cj["provenance"]["key"] == kept[0].name and cj["provenance"]["condition"] == "A"
    call = out.calls[0]
    assert call["tool"] == "Write" and call["path"] == "tests/test_new.py" and not T(call["outside"]) and call["result_line"]
    w = out.write_of("tests/test_new.py")
    assert w["call"] == call["call"] and w["types"] == "E1" and w["governed"] == "study" and w["verdict"] == "uncovered"
    n = out.write_of("notes.txt")
    assert n["call"] == "" and n["types"] == "E8" and n["governed"] == ""
    assert {r["apart"] for r in out.events if r["path"] in ("tests/test_new.py", "notes.txt") and r["file_event"]} == {""}
