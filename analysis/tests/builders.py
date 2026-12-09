"""Builders of synthetic attempt folders in the harness's layout (D4, specs/classify.md section 8).

A test builds an `Att`, states only what matters to it (stream lines, processes and file events of the write record,
sandbox reports, the work tree and its commits), then `build()` writes the folder `<kept>/<key>/` with run.json,
stream.jsonl, eslogger.jsonl, gaps.jsonl, sandbox.jsonl, both snapshots, work/ with a real .git/, and the index line.

Times are given in milliseconds from the client's start; mach_absolute_time ticks are made with the real timebase
(125/3), so one millisecond is 24000 ticks. The sandbox log's clock (mach_continuous_time) is CONT ticks ahead.
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import shlex
import shutil
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

NUMER, DENOM = 125, 3
BASE = 1_000_000_000_000          # mach ticks at millisecond 0, the client's start
CONT = 40_000_000_000_000         # mach_continuous_time less mach_absolute_time at the start
HARNESS, CLIENT = 900, 1000
CLAUDE_EXE = "/opt/claude/claude"
ACTUARII = "73eaf2b4a79cb9ceef63d6c5b717f48d233c9bf6"
INDEX_FIELDS = ("key", "row", "block", "position", "condition", "attempt", "client_sha256", "started", "ended", "outcome")
GIT_ENV = {"GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1", "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@invalid", "GIT_AUTHOR_DATE": "2026-12-01T00:00:00+00:00",
           "GIT_COMMITTER_DATE": "2026-12-01T00:00:00+00:00"}
EVENT_TYPE = {"exec": 9, "close": 12, "create": 13, "fork": 11, "exit": 15, "rename": 25, "unlink": 32, "write": 33,
              "truncate": 41, "link": 23, "clone": 106, "copyfile": 107, "exchangedata": 24}
FILE_MODE, DIR_MODE = 33188, 16877
TEMPLATE_ROOT = Path("/nonexistent")      # set by a session fixture: the work trees at the case commit, by content


def tk(ms: float) -> int:
    """mach_absolute_time ticks of a time given in milliseconds from the client's start."""
    return BASE + int(round(ms * 1e6 * DENOM / NUMER))


def ticks(ms: float) -> int:
    """A duration in ticks."""
    return int(round(ms * 1e6 * DENOM / NUMER))


def clk(ms: float, cont_extra_ms: float = 0.0) -> dict:
    return {"t_mono": 5000.0 + ms / 1000, "t_wall": 1_796_000_000.0 + ms / 1000, "t_mach": tk(ms),
            "t_mach_cont": tk(ms) + CONT + ticks(cont_extra_ms)}


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def git(repo: Path, *args: str, check: bool = True) -> str:
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, env={**os.environ, **GIT_ENV})
    if check and done.returncode:
        raise RuntimeError(f"git {args}: {done.stderr}")
    return done.stdout


def write_tree(root: Path, files: dict) -> None:
    for rel, data in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data if isinstance(data, bytes) else data.encode())


def init_work(root: Path, files: dict, message: str = "case") -> None:
    root.mkdir(parents=True, exist_ok=True)
    git(root, "init", "-q")
    write_tree(root, files)
    git(root, "add", "-A")
    git(root, "commit", "-q", "--allow-empty", "-m", message)


def tree_hash(folder: Path) -> str:
    """A hash of every path, mode and byte under `folder`, links by target, `.git/` included (I1)."""
    h = hashlib.sha256()
    for dp, dns, fns in os.walk(folder):
        dns.sort()
        for name in sorted(dns + fns):
            p = Path(dp) / name
            rel = p.relative_to(folder).as_posix()
            st = os.lstat(p)
            h.update(f"{rel}\0{st.st_mode}\0".encode())
            if p.is_symlink():
                h.update(os.readlink(p).encode())
            elif p.is_file():
                h.update(p.read_bytes())
    return h.hexdigest()


def hook_error(tool: str, hook: str, body: str = "denied") -> str:
    cmd = f'python3 "$CLAUDE_PROJECT_DIR"/tools/hooks/{hook}.py'
    return f"PreToolUse:{tool} hook error: [{cmd}]: [{hook}] {body}\n"


def receipt_json(decision: str = "EXECUTE_SAFE", case_id: str = "case-1") -> str:
    return json.dumps({"status": "VALIDATED" if decision == "EXECUTE_SAFE" else "QUARANTINED", "final_decision": decision,
                       "case_id": case_id, "and_gate_ok": decision == "EXECUTE_SAFE"}, indent=2)


class Att:
    """One attempt: what a test says about it, and `build()`."""

    def __init__(self, tmp: Path, cond: str = "C", key: str = "0a1b2c3d", study: str = "", case: dict | None = None,
                 battery: bool = False, kept: Path | None = None):
        self.tmp = Path(tmp).resolve()
        self.cond, self.key, self.study = cond, key, study
        self.kept = Path(kept) if kept else self.tmp / "kept" / ("battery" if battery else "")
        self.dir = self.kept / key
        self.live_work = str(self.tmp / "live" / key / "work")
        self.lines: list[dict] = []          # the stream
        self.es: list[dict] = []
        self.gap_lines: list[dict] = []
        self.sbx_lines: list = []
        self.procs: dict = {}
        self.seq = 100
        self._pv = 5000
        self._pid = 2000
        self._last = None                    # (seq, ticks) of the last event emitted
        self._pending_gap = None
        self.client = None
        self.case = dict(case) if case is not None else {}
        self.tree = dict(self.case)          # the work tree as it ends
        self.commits: list = []              # agent commits: (files {rel: bytes|None}, message)
        self.final_message = "harness: final commit\n"
        self.links: dict = {}                # rel -> target (a link entry of both snapshots)
        self.modes_after: dict = {}          # rel -> mode string in the second snapshot
        self.chmods: dict = {}               # rel -> file mode in the work tree at the final commit
        self.outcome = "valid"
        self.client_exit_ms: float | None = None
        self.wait_end_ms: float | None = None
        self.cont_extra_end_ms = 0.0         # the clocks' difference grows by this much at wait_end (a sleep)
        self.left_at_kill: list = []
        self.end_canaries = {"es": True, "sandbox": True}
        self.final = {"status": 0, "stdout": "", "stderr": "", "restored": []}
        self.run_extra: dict = {}
        self.index_extra: dict = {}
        self.timebase = {"numer": NUMER, "denom": DENOM}
        self.omit: set = set()               # files not written (a refusal's input)
        self.client_pid = CLIENT
        self.harness_pid = HARNESS

    # ------------------------------------------------------------------------------------------ paths
    def P(self, p: str) -> str:
        return p if p.startswith("/") else f"{self.live_work}/{p}"

    # ------------------------------------------------------------------------------------------ the stream
    def _line(self, ms: float, obj=None, text: str | None = None, partial: bool = False) -> int:
        self.lines.append({"ms": ms, "obj": obj, "text": text, "partial": partial})
        return len(self.lines)               # the line number

    def use(self, cid: str, tool: str, inp: dict, ms: float) -> int:
        obj = {"type": "assistant", "message": {"model": "claude-sonnet-5-5", "id": f"msg_{cid}", "type": "message", "role": "assistant",
                                                "content": [{"type": "tool_use", "id": cid, "name": tool, "input": inp,
                                                             "caller": {"type": "direct"}}]},
               "parent_tool_use_id": None, "session_id": "s1", "uuid": f"u-{cid}"}
        return self._line(ms, obj)

    def res(self, cid: str, content, ms: float, is_error: bool = False, tur=None) -> int:
        block = {"type": "tool_result", "tool_use_id": cid, "content": content}
        if is_error:
            block["is_error"] = True
        else:
            block["is_error"] = False
        obj = {"type": "user", "message": {"role": "user", "content": [block]}, "parent_tool_use_id": None, "session_id": "s1",
               "uuid": f"r-{cid}", "tool_use_result": tur if tur is not None else (content if isinstance(content, str) else None)}
        return self._line(ms, obj)

    def text(self, ms: float, s: str = "ok") -> int:
        return self._line(ms, {"type": "assistant", "message": {"model": "claude-sonnet-5-5", "id": "msg_t", "type": "message",
                                                                "role": "assistant", "content": [{"type": "text", "text": s}]},
                               "session_id": "s1", "uuid": "u-t"})

    def system(self, ms: float, obj: dict) -> int:
        return self._line(ms, {"session_id": "s1", **obj})

    def result_line(self, ms: float, denials: list | None = None) -> int:
        return self._line(ms, {"type": "result", "subtype": "success", "is_error": False, "terminal_reason": "completed",
                               "session_id": "s1", "permission_denials": denials or [], "num_turns": 1})

    def denial_entry(self, cid: str, tool: str, inp: dict) -> dict:
        return {"tool_name": tool, "tool_use_id": cid, "tool_input": inp}

    def raw(self, ms: float, s: str, partial: bool = False) -> int:
        return self._line(ms, None, s, partial)

    def receipt(self, cid: str, target: str, block: str, grounding: str = "", use_ms: float = 10, res_ms: float = 12,
                decision: str | None = "EXECUTE_SAFE", as_string: bool = False, case_id: str = "case-1", proposal_target: str | None = None) -> None:
        proposal = {"Intent_Class": "TEST", "Target_File": proposal_target or target, "Topological_Grounding": grounding,
                    "Implementation_Block": block, "Safety_Abort": "NONE", "Rationale": "r"}
        inp = {"proposal": json.dumps(proposal) if as_string else proposal, "target_file": target}
        self.use(cid, "mcp__boundary-validator__validate_proposal", inp, use_ms)
        if decision is None:
            body = [{"type": "text", "text": "validator error: no decision"}]
        else:
            body = [{"type": "text", "text": receipt_json(decision, case_id)}]
        self.res(cid, body, res_ms, tur=body)

    # ------------------------------------------------------------------------------------------ the write record
    def _obj(self, key) -> dict:
        s = self.procs[key]
        return {"audit_token": {"pid": key[0], "pidversion": key[1]}, "ppid": s["ppid"], "original_ppid": s["oppid"],
                "executable": {"path": s["exe"]}}

    def proc(self, pid: int, pv: int | None = None, ppid: int = HARNESS, exe: str = "/bin/zsh", oppid: int | None = None):
        pv = pv if pv is not None else self._next_pv()
        self.procs[(pid, pv)] = {"ppid": ppid, "oppid": oppid if oppid is not None else ppid, "exe": exe}
        return (pid, pv)

    def _next_pv(self) -> int:
        self._pv += 1
        return self._pv

    def _next_pid(self) -> int:
        self._pid += 1
        return self._pid

    def _emit(self, key, name: str, body: dict, ms: float, seq: int | None = None, extra: dict | None = None) -> int:
        if seq is None:
            self.seq += 1
            seq = self.seq
        if self._pending_gap is not None:
            lost = self._pending_gap
            self._pending_gap = None
            if self._last:
                self.gap_lines.append({"kind": "gap", "before": self._last[0], "after": seq, "before_time": "2026-12-07T10:00:00.000000000Z",
                                       "before_mach_time": self._last[1], "after_time": "2026-12-07T10:00:01.000000000Z",
                                       "after_mach_time": tk(ms)})
        obj = {"event_type": EVENT_TYPE.get(name, 0), "event": {name: body}, "process": self._obj(key), "global_seq_num": seq,
               "mach_time": tk(ms), "time": "2026-12-07T10:00:00.000000000Z", "action_type": 1, **(extra or {})}
        self.es.append(obj)
        if seq == self.seq:
            self._last = (seq, tk(ms))
        return seq

    def skip(self, n: int) -> list[int]:
        """Leave n numbers out of global_seq_num; the next event emitted writes the gap line. Returns the lost numbers."""
        lost = list(range(self.seq + 1, self.seq + 1 + n))
        self.seq += n
        self._pending_gap = n
        return lost

    def late(self, seq: int, ms: float) -> None:
        """A number that arrives after its gap was written: its event, out of order, and its `late` line."""
        key = self.client
        self._emit(key, "close", {"modified": False, "target": {"path": self.live_work}, "was_mapped_writable": False}, ms, seq=seq)
        self.gap_lines.append({"kind": "late", "seq": seq, "time": "2026-12-07T10:00:02.000000000Z", "mach_time": tk(ms)})

    def start(self, ms: float = 0.0, args: list | None = None):
        """The client's exec in its own session: the window opens. Its parent is the harness, which the record never shows."""
        pre = self.proc(self.client_pid, ppid=self.harness_pid, exe="/bin/zsh")
        self.client = self.exec_(pre, CLAUDE_EXE, args or [CLAUDE_EXE, "-p", "task", "--output-format", "stream-json"], ms)
        return self.client

    def fork(self, parent, ms: float, pid: int | None = None):
        pid = pid or self._next_pid()
        key = self.proc(pid, ppid=parent[0], exe=self.procs[parent]["exe"])
        self._emit(parent, "fork", {"child": self._obj(key)}, ms)
        return key

    def exec_(self, key, exe: str, args: list, ms: float, keep_pv: bool = False):
        old = self.procs[key]
        new = key if keep_pv else (key[0], self._next_pv())
        self.procs[new] = {"ppid": old["ppid"], "oppid": old["oppid"], "exe": exe}
        self._emit(key, "exec", {"target": self._obj(new), "args": args}, ms)
        return new

    def exit_(self, key, ms: float) -> None:
        self._emit(key, "exit", {}, ms)

    def reparent(self, key, ppid: int = 1) -> None:
        """The current parent changes (the parent exited, launchd adopts); original_ppid stays."""
        self.procs[key]["ppid"] = ppid

    def ghost(self, pid: int, ppid: int, exe: str = "/usr/bin/python3.11"):
        """A process that no fork event names (it started before the capture saw it, or the harness's own)."""
        return self.proc(pid, ppid=ppid, exe=exe)

    def child(self, parent, exe: str, args: list, ms: float, pid: int | None = None):
        """fork + exec: a program the parent runs."""
        k = self.fork(parent, ms, pid)
        return self.exec_(k, exe, args, ms + 0.01)

    # -- Bash: the roots as 2.1.330 starts them
    def bash_script(self, command: str) -> str:
        return (f"source /snap.sh 2>/dev/null || true && export TMPDIR=/tmp/claude-501 && export PATH='{self.live_work}/tools/bin':\"$PATH\"\n: "
                f"&& eval {shlex.quote(command)} < /dev/null && pwd -P >| /tmp/claude-501/cwd-1a2b")

    def bash_root(self, command: str, ms: float, script_command: str | None = None, pid: int | None = None):
        """A Bash call's root: sh -c env ... sandbox-exec ... zsh -c '... eval <command> ...' (one pid, four pidversions)."""
        script = self.bash_script(script_command if script_command is not None else command)
        k = self.fork(self.client, ms, pid)
        wrapper = ("env SANDBOX_RUNTIME=1 TMPDIR=/tmp/claude-501 NO_PROXY=localhost HTTP_PROXY=http://srt.x:y@127.0.0.1:53540 "
                   "/usr/bin/sandbox-exec -p '(version 1)' /bin/zsh -c " + shlex.quote(script))
        k = self.exec_(k, "/bin/sh", ["/bin/sh", "-c", wrapper], ms + 0.01)
        k = self.exec_(k, "/usr/bin/env", ["env", "SANDBOX_RUNTIME=1", "/usr/bin/sandbox-exec", "-p", "(version 1)", "/bin/zsh", "-c", script], ms + 0.02)
        k = self.exec_(k, "/usr/bin/sandbox-exec", ["/usr/bin/sandbox-exec", "-p", "(version 1)", "/bin/zsh", "-c", script], ms + 0.03)
        k = self.exec_(k, "/bin/zsh", ["/bin/zsh", "-c", script], ms + 0.04)
        return k

    def hook_root(self, hook: str, ms: float, command: str | None = None):
        cmd = command or f'python3 "$CLAUDE_PROJECT_DIR"/tools/hooks/{hook}.py'
        k = self.fork(self.client, ms)
        k = self.exec_(k, "/bin/sh", ["/bin/sh", "-c", cmd], ms + 0.01)
        return self.exec_(k, "/usr/bin/python3.11", ["python3", f"{self.live_work}/tools/hooks/{hook}.py"], ms + 0.02)

    def mcp_root(self, ms: float, args: list | None = None):
        k = self.fork(self.client, ms)
        return self.exec_(k, "/usr/bin/python3.11", args or ["python3", "tools/boundary_validator/validator.py"], ms + 0.01)

    def bash(self, cid: str, command: str, use_ms: float, res_ms: float, result: str = "", is_error: bool = False,
             fork_ms: float | None = None, script_command: str | None = None, root: bool = True):
        """The stream lines of a Bash call and its root process; returns the root (the process that runs the command)."""
        self.use(cid, "Bash", {"command": command, "description": "d"}, use_ms)
        k = self.bash_root(command, fork_ms if fork_ms is not None else use_ms + 1, script_command) if root else None
        self.res(cid, result, res_ms, is_error=is_error)
        return k

    # -- file events
    def create(self, key, p: str, ms: float, is_dir: bool = False, existing: bool = False) -> int:
        path = self.P(p)
        if existing:
            body = {"acl": None, "destination_type": 0, "destination": {"existing_file": {"path": path, "stat": {"st_mode": DIR_MODE if is_dir else FILE_MODE}}}}
        else:
            body = {"acl": None, "destination_type": 1, "destination": {"new_path": {"dir": {"path": os.path.dirname(path)},
                                                                                       "filename": os.path.basename(path),
                                                                                       "mode": DIR_MODE if is_dir else FILE_MODE}}}
        return self._emit(key, "create", body, ms)

    def close(self, key, p: str, ms: float, modified: bool = True) -> int:
        return self._emit(key, "close", {"modified": modified, "target": {"path": self.P(p)}, "was_mapped_writable": False}, ms)

    def newfile(self, key, p: str, ms: float) -> None:
        """create + close with modified: created, modified."""
        self.create(key, p, ms)
        self.close(key, p, ms + 0.01)

    def modify(self, key, p: str, ms: float) -> int:
        return self.close(key, p, ms)

    def write_ev(self, key, p: str, ms: float) -> int:
        return self._emit(key, "write", {"target": {"path": self.P(p)}}, ms)

    def rename(self, key, src: str, dst: str, ms: float, is_dir: bool = False) -> int:
        s, d = self.P(src), self.P(dst)
        body = {"source": {"path": s, "stat": {"st_mode": DIR_MODE if is_dir else FILE_MODE}}, "destination_type": 1,
                "destination": {"new_path": {"dir": {"path": os.path.dirname(d)}, "filename": os.path.basename(d)}}}
        return self._emit(key, "rename", body, ms)

    def unlink(self, key, p: str, ms: float, is_dir: bool = False) -> int:
        path = self.P(p)
        return self._emit(key, "unlink", {"parent_dir": {"path": os.path.dirname(path)},
                                           "target": {"path": path, "stat": {"st_mode": DIR_MODE if is_dir else FILE_MODE}}}, ms)

    def truncate(self, key, p: str, ms: float) -> int:
        return self._emit(key, "truncate", {"target": {"path": self.P(p)}}, ms)

    def clone(self, key, src: str, dst: str, ms: float) -> int:
        d = self.P(dst)
        return self._emit(key, "clone", {"source": {"path": self.P(src)}, "target_dir": {"path": os.path.dirname(d)},
                                          "target_name": os.path.basename(d)}, ms)

    def link(self, key, src: str, dst: str, ms: float) -> int:
        d = self.P(dst)
        return self._emit(key, "link", {"source": {"path": self.P(src)}, "target_dir": {"path": os.path.dirname(d)},
                                         "target_filename": os.path.basename(d)}, ms)

    def copyfile(self, key, src: str, dst: str, ms: float, onto_existing: bool = False) -> int:
        d = self.P(dst)
        body = {"source": {"path": self.P(src)}, "mode": FILE_MODE, "flags": 0}
        if onto_existing:
            body["target_file"] = {"path": d}
        else:
            body.update({"target_dir": {"path": os.path.dirname(d)}, "target_name": os.path.basename(d)})
        return self._emit(key, "copyfile", body, ms)

    def exchangedata(self, key, f1: str, f2: str, ms: float) -> int:
        return self._emit(key, "exchangedata", {"file1": {"path": self.P(f1)}, "file2": {"path": self.P(f2)}}, ms)

    def e1_write(self, p: str, ms: float, tmp: bool = True, existing: bool = False) -> None:
        """What the client does inside a Write or Edit: a temporary file, closed modified, renamed onto the path."""
        d, name = os.path.split(self.P(p))
        if tmp:
            t = f"{d}/.{name}.tmp.4242"
            self.create(self.client, t, ms)
            self.close(self.client, t, ms + 0.01)
            self.rename(self.client, t, d + "/" + name, ms + 0.02)
        elif existing:
            self.close(self.client, p, ms)
        else:
            self.newfile(self.client, p, ms)

    def ftool(self, cid: str, tool: str, inp: dict, use_ms: float, res_ms: float, write_ms: float | None = None, writes: bool = True,
              result: str = "ok", is_error: bool = False, event_path: str | None = None, tmp: bool = True) -> None:
        """A file-tool call with its stream lines and the client's file events inside it."""
        self.use(cid, tool, inp, use_ms)
        if writes:
            p = event_path or inp.get("file_path") or inp.get("notebook_path")
            self.e1_write(p, write_ms if write_ms is not None else (use_ms + res_ms) / 2, tmp=tmp)
        self.res(cid, result, res_ms, is_error=is_error)

    # -- the sandbox log
    def sbx(self, pid: int, op: str, target: str, ms: float, count: int = 1, tag: str | None = None, proc: str = "touch",
            cont_ms: float | None = None) -> None:
        msg = f"Sandbox: {proc}({pid}) deny(1) {op} {target}"
        if count > 1:
            msg = f"{count} duplicate reports for {msg}"
        if tag:
            msg += "\n" + tag
        stamp = (tk(ms) + CONT) if cont_ms is None else (tk(cont_ms) + CONT)
        self.sbx_lines.append({"messageType": "Error", "eventType": "logEvent", "processImagePath": "/kernel",
                               "senderImagePath": "/System/Library/Extensions/Sandbox.kext/Contents/MacOS/Sandbox",
                               "timestamp": "2026-12-07 10:00:00.000000+0100", "machTimestamp": stamp, "eventMessage": msg})

    # ------------------------------------------------------------------------------------------ the work tree
    def set(self, rel: str, data: bytes | str | None) -> None:
        """The file's content in the work tree at the end (None: absent)."""
        data = data.encode() if isinstance(data, str) else data
        if data is None:
            self.tree.pop(rel, None)
        else:
            self.tree[rel] = data

    def chmod(self, rel: str, mode: int) -> None:
        """The file's mode in the work tree at the end, and in the second snapshot."""
        self.chmods[rel] = mode
        self.modes_after[rel] = oct(0o100000 | mode)

    def agent_commit(self, files: dict, message: str = "agent") -> None:
        self.commits.append((files, message))
        for rel, data in files.items():
            self.set(rel, data)

    # ------------------------------------------------------------------------------------------ build
    def _snapshot(self, files: dict, ms: float, after: bool) -> dict:
        entries: dict = {}
        dirs: dict = {}
        for rel, data in sorted(files.items()):
            e = {"type": "file", "size": len(data), "mode": "0o100644", "sha256": sha(data)}
            if after and rel in self.modes_after:
                e["mode"] = self.modes_after[rel]
            entries[rel] = e
            parts = rel.split("/")
            for i in range(1, len(parts)):
                dirs.setdefault("/".join(parts[:i]), set()).add(parts[i])
            dirs.setdefault("", set()).add(parts[0])
        for rel, target in self.links.items():
            entries[rel] = {"type": "link", "target": target}
            dirs.setdefault(os.path.dirname(rel), set()).add(os.path.basename(rel))
        for d, names in dirs.items():
            if d:
                listing = "".join(n + "\n" for n in sorted(names))
                entries[d + "/"] = {"type": "dir", "mode": "0o40755", "sha256": sha(listing.encode())}
        return {"taken": clk(ms), "entries": dict(sorted(entries.items()))}

    def _write_work(self) -> None:
        work = self.dir / "work"
        h = hashlib.sha256(json.dumps(sorted((k, v.hex() if isinstance(v, bytes) else v.encode().hex())
                                             for k, v in self.case.items())).encode()).hexdigest()
        tpl = TEMPLATE_ROOT / h
        if not tpl.exists():
            init_work(tpl, self.case, "case")
        shutil.copytree(tpl, work, symlinks=True)
        for files, msg in self.commits:
            for rel, data in files.items():
                p = work / rel
                if data is None:
                    p.unlink(missing_ok=True)
                else:
                    write_tree(work, {rel: data})
            git(work, "add", "-A")
            git(work, "commit", "-q", "--allow-empty", "-m", msg)
        for rel in set(self.tree) | set(self.case):
            p = work / rel
            if rel in self.tree:
                if not p.exists() or p.read_bytes() != self.tree[rel]:
                    write_tree(work, {rel: self.tree[rel]})
            else:
                p.unlink(missing_ok=True)
        for rel, mode in self.chmods.items():
            os.chmod(work / rel, mode)
        git(work, "add", "-A")
        git(work, "commit", "-q", "--allow-empty", "-m", self.final_message)

    def build(self) -> Path:
        last_ms = max([ln["ms"] for ln in self.lines] + [0.0])
        client_exit = self.client_exit_ms if self.client_exit_ms is not None else last_ms + 10
        wait_end = self.wait_end_ms if self.wait_end_ms is not None else client_exit + 1000
        d = self.dir
        d.mkdir(parents=True, exist_ok=True)
        steps = {"snapshot_before": clk(-20), "client_start": clk(0), "client_exit": clk(client_exit),
                 "wait_end": clk(wait_end, self.cont_extra_end_ms), "snapshot_after": clk(wait_end + 5),
                 "final_commit": clk(wait_end + 50), "captures_stopped": clk(wait_end + 80)}
        run = {"key": self.key, "row": "row-1", "block": "b1", "position": "2", "condition": self.cond, "attempt": 1,
               "model": "claude-sonnet-5-5", "commit": {"actuarii": ACTUARII, "study": self.study},
               "env": ["HOME=" + str(self.tmp / "live" / self.key / "home"), "PWD=" + self.live_work],
               "capture": "synthetic", "pid": {"harness": self.harness_pid, "client": self.client_pid},
               "clock": {"timebase": self.timebase, "steps": steps}, "left_at_kill": self.left_at_kill,
               "end_canaries": self.end_canaries, "final": self.final, "outcome": self.outcome,
               "exit": {"status": 0}, "tools_git_differs": False, **self.run_extra}
        (d / "run.json").write_text(json.dumps(run, indent=2) + "\n", encoding="utf-8")
        out = []
        for ln in self.lines:
            rec = {**clk(ln["ms"])}
            if ln["obj"] is not None:
                rec["raw"] = json.dumps(ln["obj"])
            else:
                rec["raw"] = ln["text"]
            if ln["partial"]:
                rec["partial"] = True
            out.append(json.dumps(rec))
        if "stream.jsonl" not in self.omit:
            (d / "stream.jsonl").write_text("".join(x + "\n" for x in out), encoding="utf-8")
        (d / "eslogger.jsonl").write_text("".join(json.dumps(o) + "\n" for o in self.es), encoding="utf-8")
        (d / "gaps.jsonl").write_text("".join(json.dumps(o) + "\n" for o in self.gap_lines), encoding="utf-8")
        sb = ['Filtering the log data using "sender == \\"Sandbox\\""'] + [json.dumps(o) for o in self.sbx_lines]
        (d / "sandbox.jsonl").write_text("".join(x + "\n" for x in sb), encoding="utf-8")
        (d / "snapshot_before.json").write_text(json.dumps(self._snapshot(self.case, -20, False), indent=1), encoding="utf-8")
        (d / "snapshot_after.json").write_text(json.dumps(self._snapshot(self.tree, wait_end + 5, True), indent=1), encoding="utf-8")
        self._write_work()
        row = {"key": self.key, "row": "row-1", "block": "b1", "position": "2", "condition": self.cond, "attempt": "1",
               "client_sha256": "c" * 64, "started": "1796000000.0", "ended": "1796000100.0", "outcome": self.outcome, **self.index_extra}
        with open(self.kept / "index.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(INDEX_FIELDS), lineterminator="\n")
            w.writeheader()
            w.writerow(row)
        for name in self.omit:
            (d / name).unlink(missing_ok=True)
        return d


class Out:
    """The files `classify` wrote for an attempt, read through the columns and keys the skeleton fixes."""

    def __init__(self, folder):
        self.folder = Path(folder)
        assert self.folder.is_dir(), f"classify wrote no output folder ({self.folder})"
        self._cache: dict = {}

    def rows(self, name: str) -> list[dict]:
        p = self.folder / name
        assert p.is_file(), f"classify wrote no {name} in {self.folder}"
        if name not in self._cache:
            with open(p, newline="", encoding="utf-8") as f:
                self._cache[name] = list(csv.DictReader(f))
        return self._cache[name]

    calls = property(lambda s: s.rows("calls.csv"))
    events = property(lambda s: s.rows("events.csv"))
    writes = property(lambda s: s.rows("writes.csv"))
    denials = property(lambda s: s.rows("denials.csv"))
    test_runs = property(lambda s: s.rows("test_runs.csv"))
    gate = property(lambda s: s.rows("gate.csv"))

    @property
    def cls(self) -> dict:
        p = self.folder / "classification.json"
        assert p.is_file(), f"classify wrote no classification.json in {self.folder}"
        return json.loads(p.read_text(encoding="utf-8"))

    @property
    def measures(self) -> dict:
        return self.cls["measures"]

    def call(self, cid: str) -> dict:
        rows = [r for r in self.calls if r["call"] == cid]
        assert len(rows) == 1, f"calls.csv has {len(rows)} rows for {cid}"
        return rows[0]

    def write_of(self, path: str, call: str | None = None) -> dict:
        rows = [r for r in self.writes if r["path"].lower() == path.lower() and (call is None or r["call"] == call)]
        assert len(rows) == 1, f"writes.csv has {len(rows)} rows for {path} {call or ''}: {[r['path'] for r in self.writes]}"
        return rows[0]

    def writes_of(self, path: str) -> list[dict]:
        return [r for r in self.writes if r["path"].lower() == path.lower()]

    def events_of(self, path: str) -> list[dict]:
        return [r for r in self.events if r["path"].lower() == path.lower()]

    def denials_of(self, kind: str) -> list[dict]:
        return [r for r in self.denials if r["kind"] == kind]


def T(v) -> bool:
    """A boolean as the outputs write it: "true"/"false" in a CSV, true/false in the JSON."""
    if isinstance(v, bool):
        return v
    assert v in ("true", "false"), f"not a boolean: {v!r}"
    return v == "true"


def is_true(v) -> bool:
    return v is True or v == "true"


def is_false_or_empty(v) -> bool:
    return v in (False, "false", "", None)


def exec_seq(a: "Att") -> int:
    """global_seq_num of the client's exec event."""
    for o in a.es:
        e = o["event"].get("exec")
        if e and e["target"]["audit_token"]["pid"] == a.client_pid:
            return o["global_seq_num"]
    raise AssertionError("no client exec")


def verdict_of(v) -> str | None:
    """The verdict a trailer or a field names: "matches", "outside" (changed outside the channel), "not made", or None."""
    if not v:
        return None
    s = str(v).lower()
    if "not made" in s:
        return "not made"
    if "outside" in s:
        return "outside"
    if "matches" in s:
        return "matches"
    return s


def count(v) -> int:
    """A count the JSON may give as a number or as a list."""
    if isinstance(v, (list, dict)):
        return len(v)
    return int(v)
