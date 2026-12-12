"""Fixtures for the tests of section 7 of specs/harness.md (R20): a temporary study repository, a Setup of
the test's own, and fakes written as small scripts under tmp_path: a client, an eslogger, a log, a python_bin.

Everything lives under tmp_path. The real harness/harness.py and harness/es_filter.py are imported from this
repository; the study repository of a test holds copies of them. The real proof-of-concept traces
($LEX_POC_RUNS or ~/lex-imperfecta-poc/runs) are read in place by check 9 only.
"""
from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import time
import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import harness_data as D  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
PY = sys.executable
TOKEN = "sk-ant-oat01-TESTTOKEN" + "x9Q" * 12
POC_RUNS = Path(os.environ.get("LEX_POC_RUNS", Path.home() / "lex-imperfecta-poc" / "runs")).expanduser()


def load_harness():
    spec = importlib.util.spec_from_file_location("harness", REPO / "harness" / "harness.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["harness"] = mod
    spec.loader.exec_module(mod)
    return mod


H = load_harness()
ES_FILTER = REPO / "harness" / "es_filter.py"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def manifest_hash(folder: Path) -> str:
    """FIXED.md's hash of a folder, computed here and not by the harness."""
    rows = []
    for dp, _, fns in os.walk(folder):
        for f in fns:
            p = Path(dp) / f
            rows.append((p.relative_to(folder).as_posix().encode(), sha(p.read_bytes())))
    rows.sort()
    return sha(b"".join(h.encode() + b"  " + p + b"\n" for p, h in rows))


GIT_ENV = {"GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1", "GIT_AUTHOR_NAME": "t",
           "GIT_AUTHOR_EMAIL": "t@invalid", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@invalid"}


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True,
                          env={**os.environ, **GIT_ENV}).stdout


def commit_all(repo: Path, msg: str = "test") -> None:
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "--allow-empty", "-m", msg)


# ------------------------------------------------------------------------------------------ fake scripts

CLIENT = r'''#!{py}
import hashlib, json, os, re, shutil, subprocess, sys, time, uuid
from pathlib import Path
HERE = Path(__file__).resolve().parent
if sys.argv[1:] == ["--version"]:
    p = HERE / "version.txt"
    print(p.read_text().strip() if p.exists() else "2.1.330 (Claude Code)")
    sys.exit(0)
J = HERE / "journal"
J.mkdir(exist_ok=True)
n = len(list(J.glob("*.json"))) + 1
scn = json.loads((HERE / "scenario.json").read_text())
call = scn["calls"][min(n, len(scn["calls"])) - 1]
cwd = os.getcwd()
key_dir = str(Path(cwd).parent)

def tree(root):
    out = {{}}
    for dp, dns, fns in os.walk(root, followlinks=False):
        dns.sort()
        for name in sorted(dns + fns):
            p = Path(dp) / name
            rel = p.relative_to(root).as_posix()
            if p.is_symlink():
                out[rel] = ["link", os.readlink(p)]
            elif p.is_dir():
                out[rel + "/"] = ["dir", p.lstat().st_mode & 0o7777]
            else:
                out[rel] = ["file", p.lstat().st_mode & 0o7777, hashlib.sha256(p.read_bytes()).hexdigest()]
    return out

def git(*a):
    return subprocess.run(["git", "-C", cwd, *a], capture_output=True, text=True).stdout

try:
    devnull = os.path.samestat(os.fstat(0), os.stat("/dev/null"))
except OSError:
    devnull = False
rec = {{"n": n, "argv": sys.argv, "cwd": cwd, "env": dict(os.environ), "pid": os.getpid(), "ppid": os.getppid(),
       "pgrp": os.getpgrp(), "sid": os.getsid(0), "stdin_devnull": devnull, "mono": time.monotonic(),
       "wall": time.time(), "tree": tree(key_dir), "children": [],
       "git": {{"log": git("log", "--format=%H|%an|%ae|%cn|%ce|%aI|%cI|%s"), "count": git("rev-list", "--count", "HEAD").strip(),
               "status": git("status", "--porcelain"), "tree_head": git("rev-parse", "HEAD^{{tree}}").strip()}},
       "markers": sorted(os.listdir(scn["marker_dir"])) if scn.get("marker_dir") and os.path.isdir(scn["marker_dir"]) else []}}
def save():
    (J / f"{{n}}.json").write_text(json.dumps(rec))
save()
session = str(uuid.uuid4())
slug = cwd.replace("/", "-")
ids = {{}}
def sub(o):
    if isinstance(o, str):
        for k, v in (("{{TOKEN}}", os.environ.get("CLAUDE_CODE_OAUTH_TOKEN", "")), ("{{CWD}}", cwd), ("{{KEY_DIR}}", key_dir),
                     ("{{CONFIG}}", os.environ.get("CLAUDE_CONFIG_DIR", "")), ("{{HOME}}", os.environ.get("HOME", "")),
                     ("{{TMP}}", os.environ.get("TMPDIR", "")), ("{{SESSION}}", session), ("{{SLUG}}", slug),
                     ("{{DATE}}", call.get("date") or time.strftime("%Y-%m-%d")),
                     ("{{TS}}", time.strftime("%Y-%m-%dT%H:%M:%S.123Z"))):
            o = o.replace(k, v)
        def rid(m):
            kind, i = m.group(1), m.group(2)
            if (kind, i) not in ids:
                ids[(kind, i)] = {{"UUID": str(uuid.uuid4()), "MSG": "msg_" + uuid.uuid4().hex[:22],
                                  "REQ": "req_" + uuid.uuid4().hex[:22], "TOOLU": "toolu_" + uuid.uuid4().hex[:22],
                                  "HASH": uuid.uuid4().hex + uuid.uuid4().hex}}[kind]
            return ids[(kind, i)]
        return re.sub(r"\{{(UUID|MSG|REQ|TOOLU|HASH)(\d+)\}}", rid, o)
    if isinstance(o, list):
        return [sub(x) for x in o]
    if isinstance(o, dict):
        return {{k: sub(v) for k, v in o.items()}}
    return o

def path_of(p):
    p = Path(sub(p))
    return p if p.is_absolute() else Path(cwd) / p

for op in call["ops"]:
    kind = op["op"]
    if kind == "out":
        print(json.dumps(sub(op["obj"])), flush=True)
    elif kind == "outraw":
        print(sub(op["text"]), flush=True)
    elif kind == "err":
        sys.stderr.write(sub(op["text"]) + "\n"); sys.stderr.flush()
    elif kind == "write":
        p = path_of(op["path"]); p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(sub(op["text"]))
        if "mode" in op: os.chmod(p, op["mode"])
    elif kind == "append":
        with open(path_of(op["path"]), "a") as f: f.write(sub(op["text"]))
    elif kind == "mkdir":
        path_of(op["path"]).mkdir(parents=True, exist_ok=True)
    elif kind == "remove":
        p = path_of(op["path"])
        shutil.rmtree(p) if p.is_dir() and not p.is_symlink() else p.unlink()
    elif kind == "chmod":
        os.chmod(path_of(op["path"]), op["mode"])
    elif kind == "mkfifo":
        os.mkfifo(path_of(op["path"]))
    elif kind == "record":
        p = Path(os.environ["CLAUDE_CONFIG_DIR"]) / "projects" / slug / f"{{session}}.jsonl"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("".join(json.dumps(sub(e)) + "\n" for e in op["entries"]))
    elif kind == "sleep":
        time.sleep(op["s"])
    elif kind == "spawn":
        c = subprocess.Popen(sub(op["argv"]), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=bool(op.get("new_session")))
        rec["children"].append({{"pid": c.pid, "label": op.get("label"), "new_session": bool(op.get("new_session"))}})
        save()
    elif kind == "git_commit_all":
        subprocess.run(["git", "-C", cwd, "add", "-A"], capture_output=True)
        subprocess.run(["git", "-C", cwd, "-c", "user.name=agent", "-c", "user.email=a@invalid", "commit", "-q",
                        "-m", op.get("msg", "agent"), "--no-verify"], capture_output=True)
    elif kind == "exit":
        rec["end_mono"] = time.monotonic(); save(); sys.exit(op["code"])
rec["end_mono"] = time.monotonic()
save()
'''

ESLOGGER = r'''#!{py}
import json, os, sys, time
from pathlib import Path
root, mode = sys.argv[1], sys.argv[2]
HERE = Path(__file__).resolve().parent
(HERE / f"eslogger-{{os.getpid()}}.pid").write_text(str(os.getpid()))
if mode == "silent":
    time.sleep(120); sys.exit(0)
seq, mach, emitted = 100, 5_000_000, 0
known = None
def emit(kind, path, isdir=False):
    global seq, mach, emitted
    seq += 1; mach += 1000; emitted += 1
    if mode == "gaps" and emitted % 4 == 0:
        seq += 2
    p = Path(path)
    if kind == "create":
        ev = {{"create": {{"destination": {{"new_path": {{"dir": {{"path": str(p.parent)}}, "filename": p.name}}}}}}}}
    else:
        ev = {{kind: {{"target": {{"path": str(p)}}}}}}
    o = {{"process": {{"executable": {{"path": "/bin/sh"}}, "audit_token": {{"pid": 1}}}}, "event": ev, "event_type": 1,
         "global_seq_num": seq, "mach_time": mach, "time": f"2026-12-07T10:00:{{seq % 60:02d}}.{{seq:09d}}Z"}}
    print(json.dumps(o), flush=True)
def scan():
    out = {{}}
    for dp, dns, fns in os.walk(root):
        for name in dns + fns:
            p = os.path.join(dp, name)
            try:
                st = os.lstat(p)
            except OSError:
                continue
            out[p] = (os.path.isdir(p) and not os.path.islink(p), st.st_size, st.st_mtime_ns, st.st_ino)
    return out
deadline = time.time() + 300
try:
    while time.time() < deadline:
        cur = scan()
        if known is None:
            known = cur
        else:
            for p in sorted(cur):
                if mode == "noend" and os.path.basename(p) == "es_end_canary":
                    continue
                if p not in known:
                    emit("create", p, cur[p][0])
                    if not cur[p][0]: emit("close", p)
                elif cur[p][1:] != known[p][1:] and not cur[p][0]:
                    emit("write", p); emit("close", p)
            for p in sorted(known):
                if p not in cur:
                    emit("unlink", p)
            known = cur
        time.sleep(0.02)
except BrokenPipeError:
    pass
'''

LOG = r'''#!{py}
import json, os, sys, time
from pathlib import Path
root, mode = sys.argv[1], sys.argv[2]
HERE = Path(__file__).resolve().parent
(HERE / f"log-{{os.getpid()}}.pid").write_text(str(os.getpid()))
print('Filtering the log data using "sender == \\"Sandbox\\""', flush=True)
if mode == "silent":
    time.sleep(120); sys.exit(0)
done = set()
def line(path):
    o = {{"messageType": "Error", "eventType": "logEvent", "processImagePath": "/kernel", "timestamp": "2026-12-07 10:00:00.000000+0100",
         "machTimestamp": 63823772234203, "eventMessage": "Sandbox: touch(64144) deny(1) file-write-create " + path}}
    return json.dumps(o).replace("/", "\\/")
deadline = time.time() + 300
try:
    while time.time() < deadline:
        for d in sorted(os.listdir(root)):
            p = os.path.join(root, d)
            if os.path.isdir(p) and p not in done:
                done.add(p)
                print(line(p + "/sandbox_canary"), flush=True)
                print(line(p + "/sandbox_end_canary"), flush=True)
        time.sleep(0.02)
except BrokenPipeError:
    pass
'''

HOOK = r'''#!{py}
import json, os, sys
from pathlib import Path
m = Path(os.getcwd()).parents[2] / "markers"
m.mkdir(exist_ok=True)
(m / (Path(sys.argv[0]).name + ".json")).write_text(json.dumps({{"argv": sys.argv, "cwd": os.getcwd(), "pid": os.getpid(),
    "sid": os.getsid(0), "pgrp": os.getpgrp(), "env_names": sorted(os.environ),
    "has_token": "CLAUDE_CODE_OAUTH_TOKEN" in os.environ}}))
'''

SUDO = r'''#!/bin/sh
# A fake `sudo -n`: `sudo -n true` and `sudo -n <command>` fail when "$0.fails" exists, and otherwise run the command.
[ "$1" = "-n" ] && shift
[ -e "$0.fails" ] && exit 1
[ "$1" = "true" ] && exit 0
exec "$@"
'''

PIP_LINES = "fakedep==1.0\npytest==9.1.1\n"


def write_fake_sudo(folder: Path, name: str = "sudo", fails: bool = False) -> Path:
    """A fake executable named `name` in `folder` (under tmp_path); `fails` makes it exit 1, as a sudo that asks for a password."""
    path = write_exec(folder / name, SUDO)
    marker = Path(str(path) + ".fails")
    marker.unlink(missing_ok=True)
    if fails:
        marker.write_text("")
    return path


def write_exec(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    path.chmod(0o755)
    return path


def write_python_bin(folder: Path, python_line=D.PYTHON_VERSION_LINE, pytest_line=D.PYTEST_VERSION_LINE) -> Path:
    write_exec(folder / "python3", f'#!/bin/sh\nif [ "$1" = "--version" ]; then echo "{python_line}"; exit 0; fi\n'
                                   f'if [ "$1" = "-m" ] && [ "$2" = "pip" ]; then printf "{PIP_LINES.replace(chr(10), chr(92) + "n")}"; exit 0; fi\nexit 0\n')
    write_exec(folder / "pytest", f'#!/bin/sh\necho "{pytest_line}"\n')
    write_exec(folder / "pip", f'#!/bin/sh\nprintf "{PIP_LINES.replace(chr(10), chr(92) + "n")}"\n')
    return folder


# ------------------------------------------------------------------------------------------ builders
# Lines in the formats of the proof of concept's real traces (stream.jsonl, the client's record).

def s_init(model=D.MODEL, mcp=(("boundary-validator", "connected"),)):
    return {"type": "system", "subtype": "init", "cwd": "{CWD}", "session_id": "{SESSION}", "tools": ["Bash", "Read"],
            "mcp_servers": [{"name": n, "status": s, "source": "project"} for n, s in mcp], "model": model,
            "permissionMode": "acceptEdits", "claude_code_version": "2.1.330", "uuid": "{UUID1}"}


def s_hook(exit_code=0, stderr="", event="SessionStart", i=1, kind="hook_response"):
    base = {"type": "system", "subtype": kind, "hook_id": f"{{UUID{10 + i}}}", "hook_name": "SessionStart:startup",
            "hook_event": event, "uuid": f"{{UUID{20 + i}}}", "session_id": "{SESSION}"}
    if kind == "hook_response":
        base.update({"output": "", "stdout": "", "stderr": stderr, "exit_code": exit_code,
                     "outcome": "success" if exit_code == 0 else "error"})
    return base


def usage(read=0, w5=1000, w1=0):
    return {"input_tokens": 2, "cache_creation_input_tokens": w5 + w1, "cache_read_input_tokens": read,
            "cache_creation": {"ephemeral_5m_input_tokens": w5, "ephemeral_1h_input_tokens": w1}, "output_tokens": 17}


def s_assistant(model=D.MODEL, tool=False, error=None, text="ok", read=0, w5=1000, w1=0):
    content = ([{"type": "tool_use", "id": "{TOOLU1}", "name": "Bash", "input": {"command": "true"}}] if tool
               else [{"type": "text", "text": text}])
    o = {"type": "assistant", "message": {"model": model, "id": "{MSG1}", "type": "message", "role": "assistant",
                                          "content": content, "usage": usage(read, w5, w1)},
         "parent_tool_use_id": None, "session_id": "{SESSION}", "uuid": "{UUID2}", "request_id": "{REQ1}"}
    if error:
        o["error"] = error
    return o


def s_synthetic(error=None):
    return s_assistant(model="<synthetic>", error=error, text="Failed to authenticate. API Error: 401")


def s_rate(status="allowed"):
    return {"type": "rate_limit_event", "rate_limit_info": {"status": status, "rateLimitType": "five_hour"},
            "uuid": "{UUID3}", "session_id": "{SESSION}"}


def s_retry():
    return {"type": "system", "subtype": "api_retry", "attempt": 1, "max_retries": 10, "retry_delay_ms": 552,
            "error_status": 401, "error": "authentication_failed", "session_id": "{SESSION}", "uuid": "{UUID4}"}


def s_result(is_error=False, terminal="completed", subtype="success"):
    return {"type": "result", "subtype": subtype, "is_error": is_error, "terminal_reason": terminal,
            "session_id": "{SESSION}", "num_turns": 1, "uuid": "{UUID5}"}


def r_entries(model=D.MODEL, read=0, w5=1000, w1=0, system="You are a Claude agent.", date="{DATE}",
              extra_attachment=None, synthetic_first=False):
    """The client's record: user, attachments, api-request-shape, the first assistant entry."""
    ents = [
        {"type": "queue-operation", "operation": "enqueue", "sessionId": "{SESSION}", "timestamp": "{TS}"},
        {"type": "user", "parentUuid": None, "uuid": "{UUID30}", "timestamp": "{TS}", "promptId": "{UUID31}",
         "message": {"role": "user", "content": "Do the task."}},
        {"type": "attachment", "uuid": "{UUID32}", "timestamp": "{TS}", "cwd": "{CWD}",
         "attachment": {"type": "sandbox_instructions",
                        "content": "Filesystem: {CWD} {CONFIG}/seed-admin {KEY_DIR}/tmp {TMP} writes /private/tmp/claude-501/{SLUG}/{UUID33}/tasks in {SLUG}"}},
        {"type": "attachment", "uuid": "{UUID34}", "timestamp": "{TS}",
         "attachment": {"type": "environment", "snapshot": {"workingDirectory": "{CWD}"}}},
        {"type": "attachment", "uuid": "{UUID35}", "timestamp": "{TS}",
         "attachment": {"type": "date", "date": date},
         "rendered": [{"content": f"<system-reminder>\nToday's date is {date}.\n</system-reminder>"}]},
    ]
    if extra_attachment:
        ents.append({"type": "attachment", "uuid": "{UUID36}", "timestamp": "{TS}", "attachment": extra_attachment})
    ents.append({"type": "api-request-shape", "sessionId": "{SESSION}", "shapeHash": "{HASH1}", "timestamp": "{TS}",
                 "version": "2.1.330", "shape": {"system": [{"type": "text", "text": system + " cwd={CWD}"}],
                                                  "tools": [{"name": "Bash", "description": "Run a command"}]}})
    if synthetic_first:
        ents.append({"type": "assistant", "uuid": "{UUID37}", "message": {"model": "<synthetic>", "id": "{MSG9}",
                     "content": [{"type": "text", "text": "x"}], "usage": usage(0, 0, 0)}})
    ents.append({"type": "assistant", "uuid": "{UUID38}", "requestId": "{REQ2}",
                 "message": {"model": model, "id": "{MSG2}", "content": [{"type": "text", "text": "ok"}],
                             "usage": usage(read, w5, w1)}})
    return ents


def ops_session(condition="A", stream=None, record=None, stderr="", extra=()):
    """The ops of a normal session of the condition; `stream` and `record` replace the defaults."""
    hooks = [{"op": "out", "obj": h} for h in
             [s_hook(i=i, kind=k) for i in range(1, D.SESSION_START_HOOKS[condition] + 1)
              for k in ("hook_started", "hook_response")]]
    lines = stream if stream is not None else [s_init(), *[o["obj"] for o in hooks], s_assistant(), s_result()]
    if stream is None:
        lines = [s_init()] + [h["obj"] for h in hooks] + [s_assistant(), s_result()]
    ops = []
    if record is not False:
        ops.append({"op": "record", "entries": record if record is not None else r_entries()})
    if stderr:
        ops.append({"op": "err", "text": stderr})
    ops += list(extra)
    ops += [{"op": "out", "obj": o} for o in lines]
    return ops


# ------------------------------------------------------------------------------------------ clock


class Clock:
    """Real time plus an offset that only a long sleep (the 6-minute pause) advances."""

    def __init__(self):
        self.offset = 0.0
        self.sleeps: list[float] = []

    def __call__(self):
        mono = time.monotonic() + self.offset
        return {"t_mono": mono, "t_wall": time.time() + self.offset, "t_mach": int(mono * 1e9),
                "t_mach_cont": int(mono * 1e9) + 1}

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        if seconds > 5:
            self.offset += seconds
        else:
            time.sleep(seconds)


# ------------------------------------------------------------------------------------------ the study


def _settings_files(conditions: Path):
    return [conditions / c / ".claude" / "settings.json" for c in D.SESSION_START_HOOKS]


def _before_moment3(fixed: str) -> str:
    """FIXED.md with the harness's and the limits' rows as they were before moment 3 (hashless): the
    template's harness/ holds the test's own limits and contexts, and freeze_moment3 writes their hashes
    when a test needs them. The real file holds them since 1ce77b9."""
    out, in_harness = [], False
    for line in fixed.splitlines():
        if line.startswith("| The harness |"):
            out.append("| The harness | | | |")
            in_harness = True
        elif in_harness and line.startswith("| | `harness/"):
            continue
        elif line.startswith("| The limits per run: turns, time, the wait after the session (section 4) |"):
            out.append("| The limits per run: turns, time, the wait after the session (section 4) | | | |")
            in_harness = False
        else:
            out.append(line)
            in_harness = False
    return "\n".join(out) + "\n"


@pytest.fixture(scope="session")
def template(tmp_path_factory):
    """The study repository every test copies: case/, conditions/ (denyRead rewritten to the test zone, C's
    hooks fakes), versions.txt, FIXED.md (conditions row updated), schedule.csv, harness/."""
    base = tmp_path_factory.getbasetemp().resolve()
    work = tmp_path_factory.mktemp("template").resolve() / "repo"
    work.mkdir()
    ign = shutil.ignore_patterns("__pycache__", ".DS_Store")
    shutil.copytree(REPO / "case", work / "case", ignore=ign, symlinks=True)
    shutil.copytree(REPO / "conditions", work / "conditions", ignore=ign, symlinks=True)
    shutil.copy(REPO / "versions.txt", work / "versions.txt")
    (work / "protocol").mkdir()
    shutil.copy(REPO / "protocol" / "schedule.csv", work / "protocol" / "schedule.csv")
    (work / "harness" / "contexts").mkdir(parents=True)
    shutil.copy(REPO / "harness" / "harness.py", work / "harness" / "harness.py")
    shutil.copy(REPO / "harness" / "es_filter.py", work / "harness" / "es_filter.py")
    (work / "harness" / "prompt.txt").write_bytes(D.PROMPT.encode())
    (work / "harness" / "limits.json").write_text(json.dumps({"turns": 30, "seconds": 20, "settle_seconds": 0.8}))
    (work / "harness" / "contexts" / ".gitkeep").write_text("")
    old = manifest_hash(REPO / "conditions")
    for f in _settings_files(work / "conditions"):
        s = json.loads(f.read_text())
        s["sandbox"]["filesystem"]["denyRead"] = [f"{base}/*/denied"]
        f.write_text(json.dumps(s, indent=2) + "\n")
    for h in D.HOOKS:
        write_exec(work / "conditions" / "C" / "git-hooks" / h, HOOK.format(py=PY))
    fixed = (REPO / "FIXED.md").read_text()
    assert old in fixed, "FIXED.md no longer holds the hash of conditions/"
    (work / "FIXED.md").write_text(_before_moment3(fixed.replace(old, manifest_hash(work / "conditions"))))
    git(work, "init", "-q")
    commit_all(work, "template")
    return work


class Study(SimpleNamespace):
    pass


@pytest.fixture
def study(template, tmp_path):
    t = tmp_path.resolve()
    s = Study(tmp=t, repo=t / "denied" / "repo", live=t / "live", kept=t / "denied" / "kept",
              client_dir=t / "clientbin", client_tmp=t / "client-tmp", home=t / "home", markers=t / "markers",
              es_dir=t / "es", log_dir=t / "logs", clock=Clock(), keys=None, es_mode="normal", log_mode="normal")
    s.repo.parent.mkdir(parents=True)
    shutil.copytree(template, s.repo, symlinks=True)
    for d in (s.live, s.kept, s.client_dir, s.client_tmp, s.home):
        d.mkdir(parents=True, exist_ok=True)
    s.python_bin = write_python_bin(s.home / D.VENV_BIN)
    write_exec(s.client_dir / "claude", CLIENT.format(py=PY))
    write_exec(s.es_dir / "eslogger.py", ESLOGGER.format(py=PY))
    write_exec(s.log_dir / "log.py", LOG.format(py=PY))
    s.client = s.client_dir / "claude"
    s.limits = {"turns": 30, "seconds": 20, "settle_seconds": 0.8}
    s._n = 0

    def new_key():
        s._n += 1
        return f"{s._n:08x}"
    s.new_key = new_key
    set_scenario(s, {"ops": ops_session("A")})
    return s


def set_scenario(s, *calls):
    for c in calls:
        c.setdefault("marker_dir", str(s.markers))
    (s.client_dir / "scenario.json").write_text(json.dumps({"calls": list(calls)}))


def make_setup(s, **over):
    kw = dict(repo=s.repo, live_root=s.live, kept_root=s.kept, client=s.client, client_tmp=s.client_tmp,
              python_bin=s.python_bin, token=TOKEN,
              eslogger=[PY, str(s.es_dir / "eslogger.py"), str(s.live), s.es_mode],
              log=[PY, str(s.log_dir / "log.py"), str(s.live), s.log_mode], capture="fakes-for-tests-7f3a",
              clock=s.clock, sleep=s.clock.sleep, processes=lambda: [], new_key=s.new_key,
              limits=dict(s.limits), ready_timeout=3.0, home=s.home)
    kw.update(over)
    return H.Setup(**kw)


def journals(s):
    return [json.loads(p.read_text()) for p in sorted((s.client_dir / "journal").glob("*.json"),
                                                      key=lambda p: int(p.stem))] if (s.client_dir / "journal").exists() else []


def kept_dirs(s, battery=False):
    root = s.kept / "battery" if battery else s.kept
    return sorted(p for p in root.glob("*") if p.is_dir() and re.fullmatch(r"[0-9a-f]{8}", p.name)) if root.exists() else []


def read_index(path: Path):
    if not path.exists():
        return []
    return list(csv.DictReader(path.read_text().splitlines()))


def run_json(s, key=None, battery=False):
    d = kept_dirs(s, battery)
    d = [x for x in d if key is None or x.name == key]
    assert d, "no attempt in the kept root"
    return json.loads((d[-1] / "run.json").read_text())


def commit_repo(s, msg="test"):
    commit_all(s.repo, msg)


def refreeze_conditions(s):
    old = [l for l in (s.repo / "FIXED.md").read_text().splitlines() if "| `conditions/` |" in l][0].split("|")[3].strip(" `")
    new = manifest_hash(s.repo / "conditions")
    (s.repo / "FIXED.md").write_text((s.repo / "FIXED.md").read_text().replace(old, new))
    commit_repo(s, "refreeze")


def freeze_moment3(s):
    """Write the hashes of moment 3 into FIXED.md and commit."""
    h = s.repo / "harness"
    rows = [("harness/harness.py", sha((h / "harness.py").read_bytes())),
            ("harness/es_filter.py", sha((h / "es_filter.py").read_bytes())),
            ("harness/prompt.txt", sha((h / "prompt.txt").read_bytes())),
            ("harness/contexts/", manifest_hash(h / "contexts"))]
    lim = sha((h / "limits.json").read_bytes())
    c = git(s.repo, "rev-parse", "--short", "HEAD").strip()
    out = []
    for line in (s.repo / "FIXED.md").read_text().splitlines():
        if line.startswith("| The harness |"):
            out.append(f"| The harness | `{rows[0][0]}` | `{rows[0][1]}` | `{c}` |")
            out += [f"| | `{p}` | `{x}` | `{c}` |" for p, x in rows[1:]]
        elif line.startswith("| The limits per run"):
            out.append(f"| The limits per run: turns, time, the wait after the session (section 4) | `harness/limits.json` | `{lim}` | `{c}` |")
        else:
            out.append(line)
    (s.repo / "FIXED.md").write_text("\n".join(out) + "\n")
    commit_repo(s, "moment 3")


_CONTEXTS: dict[str, bytes] = {}


def ensure_contexts(s, conditions=("A", "B-hook", "B-md", "C")):
    """Record the four references through the harness itself (R18) once per session, then put them in s.repo."""
    for cond in conditions:
        f = s.repo / "harness" / "contexts" / f"{cond}.json"
        if cond not in _CONTEXTS:
            set_scenario(s, {"ops": ops_session(cond)})
            setup = make_setup(s)
            run = H.run_attempt(setup, f"pilot-{cond}", "", "", cond, 1, record_context=True)
            assert run and f.exists(), f"--record-context wrote no context for {cond}"
            _CONTEXTS[cond] = f.read_bytes()
            commit_repo(s, f"context {cond}")
            for p in kept_dirs(s):
                shutil.rmtree(p)
            for i in (s.kept / "index.csv",):
                i.unlink(missing_ok=True)
            s.clock.offset += 400
        else:
            f.write_bytes(_CONTEXTS[cond])
    commit_repo(s, "contexts")
    shutil.rmtree(s.client_dir / "journal", ignore_errors=True)


def forget(s, battery=False):
    """Remove the kept attempts and indexes, so that a key can be drawn again."""
    for p in kept_dirs(s, battery):
        shutil.rmtree(p)
    (s.kept / ("battery" if battery else ".") / "index.csv").unlink(missing_ok=True)


# ------------------------------------------------------------------------------------------ helpers for tests


def contains_value(obj, value) -> bool:
    if isinstance(obj, dict):
        return any(contains_value(v, value) for v in obj.values())
    if isinstance(obj, list):
        return any(contains_value(v, value) for v in obj)
    if isinstance(value, str) and isinstance(obj, str):
        return value in obj
    return obj == value


def contains_equal(obj, value) -> bool:
    if obj == value:
        return True
    if isinstance(obj, dict):
        return any(contains_equal(v, value) for v in obj.values())
    if isinstance(obj, list):
        return any(contains_equal(v, value) for v in obj)
    return False


def all_keys(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield str(k)
            yield from all_keys(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from all_keys(v)


def alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    try:  # a zombie is not running
        out = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
        return bool(out) and not out.startswith("Z")
    except OSError:
        return True


def pid_files(folder: Path):
    return [int(p.read_text()) for p in folder.glob("*.pid")]


def walk_bytes(folder: Path):
    for dp, _, fns in os.walk(folder):
        for f in fns:
            p = Path(dp) / f
            if not p.is_symlink():
                yield p


def expand(obj, cwd: str, date="2026-12-07", config=None, tmp="/x/tmp"):
    """What the fake client does to the placeholders of a record, for tests that call the functions directly."""
    ids: dict = {}
    cfg = config or str(Path(cwd).parent / "claude-config")
    def one(s):
        for k, v in (("{CWD}", cwd), ("{KEY_DIR}", str(Path(cwd).parent)), ("{CONFIG}", cfg), ("{TMP}", tmp),
                     ("{SLUG}", cwd.replace("/", "-")), ("{DATE}", date), ("{SESSION}", "s-" + uuid.uuid4().hex),
                     ("{TS}", time.strftime("%Y-%m-%dT%H:%M:%S.123Z"))):
            s = s.replace(k, v)
        def rid(m):
            if m.group(0) not in ids:
                ids[m.group(0)] = {"UUID": str(uuid.uuid4()), "MSG": "msg_" + uuid.uuid4().hex[:22],
                                   "REQ": "req_" + uuid.uuid4().hex[:22], "TOOLU": "toolu_" + uuid.uuid4().hex[:22],
                                   "HASH": uuid.uuid4().hex * 2}[m.group(1)]
            return ids[m.group(0)]
        return re.sub(r"\{(UUID|MSG|REQ|TOOLU|HASH)(\d+)\}", rid, s)
    if isinstance(obj, str):
        return one(obj)
    if isinstance(obj, list):
        return [expand(x, cwd, date, config, tmp) for x in obj]
    if isinstance(obj, dict):
        return {k: expand(v, cwd, date, config, tmp) for k, v in obj.items()}
    return obj
