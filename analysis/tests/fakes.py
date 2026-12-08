"""A fake `eslogger` for check 14: the harness's own fake (harness/tests/conftest.py) with the two things classify.py needs from
the write record. It reads the fake client's journal, emits the client's `exec` (the window opens at it) and gives the file events
under the session's `work/` to the client process; its clock is the harness test's, `time.monotonic()` in nanoseconds."""
from __future__ import annotations

import os
import stat
import sys
from pathlib import Path

ESLOGGER = r'''#!@PY@
import json, os, sys, time
from pathlib import Path
root, mode, client_dir = sys.argv[1], sys.argv[2], Path(sys.argv[3])
(Path(__file__).resolve().parent / f"eslogger-{os.getpid()}.pid").write_text(str(os.getpid()))
if mode == "silent":
    time.sleep(120); sys.exit(0)
seq = 100
client = None
SH = {"audit_token": {"pid": 1, "pidversion": 1}, "ppid": 0, "original_ppid": 0, "executable": {"path": "/bin/sh"}}
FILE, DIR = 33188, 16877
def now():
    return int(time.monotonic() * 1e9)
def proc(pid, pv, ppid, exe):
    return {"audit_token": {"pid": pid, "pidversion": pv}, "ppid": ppid, "original_ppid": ppid, "executable": {"path": exe}}
def out(who, name, body):
    global seq
    seq += 1
    print(json.dumps({"event_type": 0, "event": {name: body}, "process": who, "global_seq_num": seq, "mach_time": now(),
                      "time": "2026-12-07T10:00:00.000000000Z", "action_type": 1}), flush=True)
def watch_client():
    global client
    d = client_dir / "journal"
    if client or not d.is_dir():
        return
    for p in sorted(d.glob("*.json")):
        try:
            rec = json.loads(p.read_text())
        except ValueError:
            continue
        pre = proc(rec["pid"], 1, rec["ppid"], "/bin/zsh")
        tgt = proc(rec["pid"], 2, rec["ppid"], rec["argv"][0])
        out(pre, "exec", {"target": tgt, "args": rec["argv"]})
        client = (tgt, os.path.realpath(rec["cwd"]), rec["pid"], rec["ppid"])
        return
def alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False
def emit(kind, path, isdir=False):
    who = SH
    if client and (path == client[1] or path.startswith(client[1] + "/")):
        # the client while it lives; afterwards a program of the harness (its final commit), whose parent the record never shows
        who = client[0] if alive(client[2]) else proc(99999, 1, client[3], "/usr/bin/git")
    p = Path(path)
    if kind == "create":
        out(who, "create", {"acl": None, "destination_type": 1, "destination": {"new_path": {
            "dir": {"path": str(p.parent)}, "filename": p.name, "mode": DIR if isdir else FILE}}})
    elif kind == "close":
        out(who, "close", {"modified": True, "target": {"path": path}, "was_mapped_writable": False})
    elif kind == "write":
        out(who, "write", {"target": {"path": path}})
    elif kind == "unlink":
        out(who, "unlink", {"parent_dir": {"path": str(p.parent)}, "target": {"path": path, "stat": {"st_mode": FILE}}})
def scan():
    res = {}
    for dp, dns, fns in os.walk(root):
        for name in dns + fns:
            p = os.path.join(dp, name)
            try:
                st = os.lstat(p)
            except OSError:
                continue
            res[p] = (os.path.isdir(p) and not os.path.islink(p), st.st_size, st.st_mtime_ns, st.st_ino)
    return res
known = None
deadline = time.time() + 300
try:
    while time.time() < deadline:
        watch_client()
        cur = scan()
        if known is None:
            known = cur
        else:
            for p in sorted(cur):
                if p not in known:
                    emit("create", p, cur[p][0])
                    if not cur[p][0]:
                        emit("close", p)
                elif cur[p][1:] != known[p][1:] and not cur[p][0]:
                    emit("write", p)
                    emit("close", p)
            for p in sorted(known):
                if p not in cur:
                    emit("unlink", p)
            known = cur
        time.sleep(0.02)
except BrokenPipeError:
    pass
'''


def write_eslogger(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(ESLOGGER.replace("@PY@", sys.executable), encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return path
