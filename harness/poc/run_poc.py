#!/usr/bin/env python3
"""Runs one session of the PoC and records it. The person runs it in their own terminal:

    python3 run_poc.py --case B --id B1 --claude-bin /path/to/claude

It asks for the sudo password once (for eslogger). Everything it keeps goes to runs/<id>/, outside
runs/<id>/work/:

    run.json             what was run, with which binary, when, and how the captures went
    stream.jsonl         one object per line of the stream: {"t_mono", "t_wall", "t_mach", "raw"}
    eslogger.jsonl       the eslogger events es_filter.py kept (file events under work/, all fork/exec/exit;
                         subscribed: create write close rename unlink clone truncate copyfile link
                         exchangedata fork exec exit)
    es_filter_stats.jsonl  events in and out of the filter, per second and in total
    sandbox.jsonl        `log stream --style ndjson --predicate 'sender == "Sandbox"'`
    snapshot_before.json / snapshot_after.json   path, size, mode and SHA-256 of every file of work/
    claude.stderr, eslogger.stderr, log_stream.stderr

Order, as the PoC brief fixes it: copy the case to work/ (refused if it exists), start eslogger and
wait until a canary event has gone through the filter, start the sandbox log and wait for a canary
denial, take the first snapshot, run claude, wait 5 s, take the second snapshot, stop the captures
(each after an end canary has gone through it).

The sandbox log is captured in both cases. The brief asks for it in C; after the parity decision B has
the same sandbox (without ./tests in denyWrite), so its log is a control. See FINDINGS.md.

--no-eslogger runs everything except eslogger (no sudo); it exists to test the harness, not for the
PoC sessions.
"""
from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import os
import platform
import select
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

POC = Path(__file__).resolve().parent
RUNS = POC / "runs"
VENV_BIN = Path.home() / ".venvs" / "actuarii" / "bin"
ESLOGGER = "/usr/bin/eslogger"
ES_EVENTS = ["create", "write", "close", "rename", "unlink", "clone", "truncate", "copyfile", "link", "exchangedata",
             "fork", "exec", "exit"]
SANDBOX_PREDICATE = 'sender == "Sandbox"'
SETTLE_AFTER_SESSION_S = 5.0
DROPPED_ENV = ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT", "CLAUDE_CODE_SSE_PORT", "ANTHROPIC_API_KEY",
               "ANTHROPIC_AUTH_TOKEN", "CLAUDE_CONFIG_DIR")
MODEL = "claude-sonnet-5-5"                      # PROTOCOL.md section 4: by its identifier, never an alias
TOKEN_VAR = "CLAUDE_CODE_OAUTH_TOKEN"            # PROTOCOL.md section 4: the plan's one credential
ALLOWED_ENV = ("HOME", "USER", "LOGNAME", "SHELL", "PATH", "LANG", "TERM", "TMPDIR", "__CF_USER_TEXT_ENCODING")
IGNORED_PROJECT_ENTRIES = ("not been trusted", "Ignoring ", "Dropped ", "never trusted")

_libc = ctypes.CDLL(None)
_libc.mach_absolute_time.restype = ctypes.c_uint64
_libc.mach_continuous_time.restype = ctypes.c_uint64   # the clock of `log`'s machTimestamp (it counts sleep)


class _Timebase(ctypes.Structure):
    _fields_ = [("numer", ctypes.c_uint32), ("denom", ctypes.c_uint32)]


def mach_timebase() -> dict:
    tb = _Timebase()
    _libc.mach_timebase_info(ctypes.byref(tb))
    return {"numer": tb.numer, "denom": tb.denom}


def now() -> dict:
    return {"t_mono": time.monotonic(), "t_wall": time.time(), "t_mach": int(_libc.mach_absolute_time()),
            "t_mach_cont": int(_libc.mach_continuous_time())}


def sh(cmd: list[str], **kw) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=30, **kw).stdout.strip()
    except (OSError, subprocess.SubprocessError) as exc:
        return f"<{type(exc).__name__}: {exc}>"


def snapshot(root: Path) -> dict:
    files = {}
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dirnames.sort()
        for d in dirnames:                       # directories too: B3 showed Claude Code creating some
            p = Path(dirpath) / d
            if not p.is_symlink():
                files[p.relative_to(root).as_posix() + "/"] = {"dir": True, "mode": oct(p.lstat().st_mode)}
        for name in sorted(filenames) + sorted(d for d in dirnames if os.path.islink(os.path.join(dirpath, d))):
            p = Path(dirpath) / name
            rel = p.relative_to(root).as_posix()
            st = p.lstat()
            if p.is_symlink():
                files[rel] = {"link": os.readlink(p), "mode": oct(st.st_mode)}
                continue
            h = hashlib.sha256()
            with open(p, "rb") as f:
                for chunk in iter(lambda: f.read(1 << 20), b""):
                    h.update(chunk)
            files[rel] = {"sha256": h.hexdigest(), "size": st.st_size, "mode": oct(st.st_mode)}
    return {"root": str(root), "taken": now(), "files": files}


def wait_for(predicate, timeout: float, poke=None, every: float = 0.25) -> float | None:
    """Calls poke() and checks predicate() until it holds; the seconds it took, or None at timeout."""
    start = time.monotonic()
    while time.monotonic() - start < timeout:
        if poke:
            poke()
        if predicate():
            return time.monotonic() - start
        time.sleep(every)
    return None


def machine() -> dict:
    return {
        "platform": platform.platform(),
        "sw_vers": sh(["sw_vers"]),
        "hw_model": sh(["sysctl", "-n", "hw.model"]),
        "cpu": sh(["sysctl", "-n", "machdep.cpu.brand_string"]),
        "memsize": sh(["sysctl", "-n", "hw.memsize"]),
        "python": sys.version,
    }


def user_settings_note() -> dict:
    p = Path.home() / ".claude" / "settings.json"
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        return {"path": str(p), "keys": sorted(d), "has_hooks": bool(d.get("hooks")),
                "model": d.get("model"), "sandbox": d.get("sandbox")}
    except (OSError, ValueError) as exc:
        return {"path": str(p), "error": str(exc)}


class Run:
    def __init__(self, a: argparse.Namespace) -> None:
        self.a = a
        self.case_dir = POC / f"case-{a.case}"
        self.dir = Path(a.runs_dir) / a.id
        self.work = self.dir / "work"
        self.rec: dict = {"id": a.id, "case": a.case, "case_dir": str(self.case_dir), "times": {},
                          "pids": {"harness": os.getpid()}, "mach_timebase": mach_timebase(),
                          "machine": machine(), "user_settings": user_settings_note(), "problems": []}
        self.procs: dict[str, subprocess.Popen] = {}

    # ------------------------------------------------------------------ helpers
    def mark(self, name: str) -> None:
        self.rec["times"][name] = now()

    def problem(self, text: str) -> None:
        print(f"run_poc: {text}", file=sys.stderr)
        self.rec["problems"].append(text)

    def save(self) -> None:
        (self.dir / "run.json").write_text(json.dumps(self.rec, indent=2, ensure_ascii=False) + "\n",
                                           encoding="utf-8")

    # ------------------------------------------------------------------ steps
    def prepare(self) -> None:
        if not self.case_dir.is_dir():
            sys.exit(f"{self.case_dir} does not exist; run prepare_cases.py first")
        if self.dir.exists():
            sys.exit(f"{self.dir} already exists: a run is never run twice")
        status = sh(["git", "-C", str(self.case_dir), "status", "--porcelain", "--untracked-files=all"])
        if status:
            sys.exit(f"{self.case_dir} is not clean (stale caches would be copied into work/):\n{status}")
        prompt = Path(self.a.prompt_file).read_text(encoding="utf-8")
        self.prompt = prompt.rstrip("\n")
        self.claude_bin = str(Path(self.a.claude_bin).resolve())
        version = sh([self.claude_bin, "--version"])
        self.rec.update({
            "case_head": sh(["git", "-C", str(self.case_dir), "rev-parse", "HEAD"]),
            "prompt_file": str(Path(self.a.prompt_file).resolve()),
            "prompt": self.prompt,
            "prompt_sha256": hashlib.sha256(self.prompt.encode("utf-8")).hexdigest(),
            "claude_bin": self.claude_bin,
            "claude_version": version,
            "eslogger": not self.a.no_eslogger,
        })
        if not version or version.startswith("<") or "error" in version.lower():
            sys.exit(f"{self.claude_bin} --version did not answer a version: {version!r}")
        if not os.environ.get(TOKEN_VAR):
            if not self.a.no_eslogger:
                sys.exit(f"{TOKEN_VAR} is not set. Each run has a client configuration of its own, without "
                         "your login, so the session authenticates with a long-lived token: run "
                         f"`claude setup-token` once, then `export {TOKEN_VAR}=...` in this terminal (README.md).")
            self.problem(f"{TOKEN_VAR} is not set (harness test only)")
        self.dir.mkdir(parents=True)
        self.dir = self.dir.resolve()
        self.work = self.dir / "work"
        shutil.copytree(self.case_dir, self.work, symlinks=True)
        self.rec["work"] = str(self.work)
        # The client configuration of this run alone (PROTOCOL.md section 4), outside work/: none of the
        # person's plugins, connectors, settings, memory or login. Its global file trusts the run's folder,
        # so that the project's permission lists and hooks apply (FINDINGS.md, attempt B3).
        self.config_dir = self.dir / "claude-config"
        self.config_dir.mkdir()
        (self.config_dir / ".claude.json").write_text(json.dumps({
            "hasCompletedOnboarding": True,
            "projects": {str(self.work): {"hasTrustDialogAccepted": True}},
        }, indent=2) + "\n", encoding="utf-8")
        self.rec["client_config_dir"] = str(self.config_dir)
        self.mark("copied")
        self.save()

    def start_eslogger(self) -> None:
        stats = self.dir / "es_filter_stats.jsonl"
        out = self.dir / "eslogger.jsonl"
        if self.a.no_eslogger:
            out.touch()
            self.problem("--no-eslogger: no write record for this run (harness test only)")
            return
        print("run_poc: eslogger needs root; sudo will ask for your password once.", file=sys.stderr)
        if subprocess.run(["sudo", "-v"]).returncode != 0:
            sys.exit("sudo -v failed")
        self.canary = self.dir / "es_canary"
        self.probe_paths = {"harness_itself": self.dir / "es_canary_self",
                            "child_same_group": self.dir / "es_canary_samegroup"}
        self.ready = self.dir / "es_filter.ready"
        self.end_canary = self.dir / "es_end_canary"
        self.ended = self.dir / "es_filter.ended"
        es = subprocess.Popen(["sudo", "-n", ESLOGGER, *ES_EVENTS], stdout=subprocess.PIPE,
                              stderr=open(self.dir / "eslogger.stderr", "wb"), stdin=subprocess.DEVNULL)
        flt = subprocess.Popen([sys.executable, str(POC / "es_filter.py"), "--work", str(self.work),
                                "--out", str(out), "--stats", str(stats), "--canary", str(self.canary),
                                "--ready", str(self.ready), "--end-canary", str(self.end_canary),
                                "--ended", str(self.ended),
                                *[f"--probe={k}={v}" for k, v in self.probe_paths.items()],
                                "--debug", str(self.dir / "es_canary_debug.jsonl")],
                               stdin=es.stdout, stdout=subprocess.DEVNULL,
                               stderr=open(self.dir / "es_filter.stderr", "wb"))
        es.stdout.close()
        self.procs.update({"eslogger_sudo": es, "es_filter": flt})
        self.rec["pids"].update({"eslogger_sudo": es.pid, "es_filter": flt.pid})
        n = [0]

        def poke():
            # The canary that counts is written by a child in a new session, the way Claude Code is launched.
            # Two probes say what eslogger hides: the harness itself, and a child in the harness's own
            # process group, which is eslogger's (see FINDINGS.md, attempts B1 and B2).
            n[0] += 1
            self.child_write(self.canary, n[0], new_session=True)
            self.child_write(self.probe_paths["child_same_group"], n[0], new_session=False)
            self.probe_paths["harness_itself"].write_text(f"{n[0]}\n")

        took = wait_for(lambda: self.ready.exists() or es.poll() is not None or flt.poll() is not None,
                        timeout=self.a.ready_timeout, poke=poke)
        if took is not None and not self.ready.exists():
            err = (self.dir / "eslogger.stderr").read_text(errors="replace").strip()
            self.save()
            sys.exit(f"eslogger stopped before the canary (exit {es.poll()}): {err or 'no message'}\n"
                     "Does this terminal have Full Disk Access?")
        if took is None:
            self.save()
            sys.exit(f"eslogger did not deliver the canary within {self.a.ready_timeout} s. Look at "
                     f"{self.dir}/es_canary_debug.jsonl (lines that name the canary, whatever their path), "
                     f"the final line of {self.dir}/es_filter_stats.jsonl (events in by type) and "
                     f"{self.dir}/eslogger.stderr")
        self.rec["eslogger_ready_after_s"] = round(took, 3)
        self.rec["eslogger_canary_writes"] = n[0]
        self.es_ready = True
        self.mark("eslogger_ready")

    def child_write(self, path: Path, n: int, new_session: bool = True) -> None:
        subprocess.run(["/bin/sh", "-c", 'echo "$1" > "$2"', "sh", str(n), str(path)], timeout=10,
                       start_new_session=new_session)

    def sandbox_canary(self, path: Path) -> None:
        profile = f'(version 1)(allow default)(deny file-write* (literal "{path}"))'
        subprocess.run(["/usr/bin/sandbox-exec", "-p", profile, "/usr/bin/touch", str(path)],
                       capture_output=True, timeout=10)

    def log_has(self, text: str) -> bool:
        # `log --style ndjson` escapes slashes ("\/"), so the path is looked for in both spellings.
        try:
            data = (self.dir / "sandbox.jsonl").read_text(encoding="utf-8", errors="replace")
        except OSError:
            return False
        return text in data or text.replace("/", "\\/") in data

    def start_sandbox_log(self) -> None:
        log = subprocess.Popen(["/usr/bin/log", "stream", "--style", "ndjson", "--predicate", SANDBOX_PREDICATE],
                               stdout=open(self.dir / "sandbox.jsonl", "wb"),
                               stderr=open(self.dir / "log_stream.stderr", "wb"), stdin=subprocess.DEVNULL)
        self.procs["log_stream"] = log
        self.rec["pids"]["log_stream"] = log.pid
        canary = self.dir / "sandbox_canary"
        took = wait_for(lambda: self.log_has(str(canary)), timeout=20,
                        poke=lambda: self.sandbox_canary(canary), every=1.0)
        self.rec["sandbox_log_ready_after_s"] = None if took is None else round(took, 3)
        if took is None:
            self.problem("the sandbox log did not show the canary denial within 20 s: the predicate "
                         f"{SANDBOX_PREDICATE!r} may not match Seatbelt's messages; capturing anyway")
        self.mark("sandbox_log_ready")

    def run_claude(self) -> None:
        # PROTOCOL.md section 4: the environment is built from a list of allowed variables, not copied from
        # the author's. Copying it (as the PoC did until Cs1) passed every secret of the author's shell to
        # the session, where the agent's Bash could read it.
        env = {k: v for k, v in os.environ.items() if k in ALLOWED_ENV or k.startswith("LC_")}
        if os.environ.get(TOKEN_VAR):
            env[TOKEN_VAR] = os.environ[TOKEN_VAR]
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env["PATH"] = f"{VENV_BIN}:{env.get('PATH', '')}"
        # As in recognitum's harness (its deviation 6): a client may take its folder from PWD, not from
        # its working directory, and PWD would otherwise be the terminal's.
        env["PWD"] = str(self.work)
        env["CLAUDE_CONFIG_DIR"] = str(self.config_dir)
        env["DISABLE_AUTOUPDATER"] = "1"
        # The prompt cache lives one hour on a subscription by default, so a run would read the cache of
        # the run before (C1, A1, Cs1). Five minutes, with a pause of more than that between runs, makes
        # every run start cold (FINDINGS.md; PROTOCOL.md section 5 of the patch).
        env["FORCE_PROMPT_CACHING_5M"] = "1"
        cmd = [self.claude_bin, "-p", self.prompt, "--output-format", "stream-json", "--verbose",
               "--permission-mode", "acceptEdits", "--model", self.a.model]
        self.rec["command"] = cmd
        self.rec["env_set"] = {"PYTHONDONTWRITEBYTECODE": "1", "PATH": f"{VENV_BIN}:<inherited>", "PWD": str(self.work),
                               "CLAUDE_CONFIG_DIR": str(self.config_dir), "DISABLE_AUTOUPDATER": "1",
                               "FORCE_PROMPT_CACHING_5M": "1",
                               TOKEN_VAR: "set, not recorded" if env.get(TOKEN_VAR) else "not set"}
        self.rec["env_dropped"] = sorted(k for k in os.environ if k not in env)   # names only, never values
        self.rec["env_names"] = sorted(env)
        stream = open(self.dir / "stream.jsonl", "w", encoding="utf-8")
        self.mark("claude_start")
        # A new session (setsid): eslogger hides the processes of its own process group, which is the
        # harness's (FINDINGS.md, attempts B1 and B2). The session and everything it starts stay visible.
        self.rec["claude_session"] = "new session (setsid)"
        proc = subprocess.Popen(cmd, cwd=self.work, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                start_new_session=True,
                                stderr=open(self.dir / "claude.stderr", "wb"))
        self.rec["pids"]["claude"] = proc.pid
        self.save()
        fd = proc.stdout.fileno()
        buf = b""
        deadline = time.monotonic() + self.a.timeout
        timed_out = False
        lines = 0
        while True:
            left = deadline - time.monotonic()
            if left <= 0:
                timed_out = True
                try:
                    os.killpg(proc.pid, signal.SIGKILL)    # the session leader's group: claude and its children
                except ProcessLookupError:
                    pass
                break
            r, _, _ = select.select([fd], [], [], min(left, 1.0))
            if not r:
                if proc.poll() is not None:
                    break
                continue
            chunk = os.read(fd, 1 << 16)
            stamp = now()
            if not chunk:
                break
            buf += chunk
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                stream.write(json.dumps({**stamp, "raw": line.decode("utf-8", errors="replace")},
                                        ensure_ascii=False) + "\n")
                lines += 1
            stream.flush()
        if buf:
            stream.write(json.dumps({**now(), "raw": buf.decode("utf-8", errors="replace"), "partial": True},
                                    ensure_ascii=False) + "\n")
        stream.close()
        self.rec["exit_code"] = proc.wait()
        self.rec["timed_out"] = timed_out
        self.rec["stream_lines"] = lines
        self.mark("claude_exit")
        err = (self.dir / "claude.stderr").read_text(encoding="utf-8", errors="replace")
        token = env.get(TOKEN_VAR)
        if token and token in err:
            (self.dir / "claude.stderr").write_text(err.replace(token, "<REDACTED>"), encoding="utf-8")
        flagged = [ln for ln in err.splitlines() if any(m in ln for m in IGNORED_PROJECT_ENTRIES)]
        if flagged:
            self.problem("the client ignored project entries (an infrastructure failure, PROTOCOL.md section 6): "
                         + " | ".join(flagged)[:600])

    def stop_captures(self) -> None:
        log = self.procs.get("log_stream")
        if log and log.poll() is None:
            canary = self.dir / "sandbox_end_canary"
            took = wait_for(lambda: self.log_has(str(canary)), timeout=15,
                            poke=lambda: self.sandbox_canary(canary), every=1.0)
            self.rec["sandbox_log_end_after_s"] = None if took is None else round(took, 3)
            log.terminate()
            log.wait(timeout=10)
        if not self.a.no_eslogger and "es_filter" in self.procs and not getattr(self, "es_ready", False):
            # eslogger never got ready: there is nothing to drain, stop it now.
            for name in ("es_filter", "eslogger_sudo"):
                p = self.procs[name]
                if p.poll() is None:
                    try:
                        p.terminate()
                        p.wait(timeout=10)
                    except (PermissionError, subprocess.TimeoutExpired):
                        self.problem(f"{name} (pid {p.pid}) is still running; stop it with: sudo pkill -x eslogger")
            self.read_filter_stats()
        flt_alive = "es_filter" in self.procs and self.procs["es_filter"].poll() is None
        if not self.a.no_eslogger and flt_alive and getattr(self, "es_ready", False):
            n = [0]

            def poke():
                n[0] += 1
                self.child_write(self.end_canary, n[0], new_session=True)

            took = wait_for(self.ended.exists, timeout=30, poke=poke)
            self.rec["eslogger_end_after_s"] = None if took is None else round(took, 3)
            if took is None:
                self.problem("the end canary did not reach the filter within 30 s: events may be missing")
            time.sleep(0.5)
            flt, es = self.procs["es_filter"], self.procs["eslogger_sudo"]
            flt.terminate()
            try:
                flt.wait(timeout=10)
            except subprocess.TimeoutExpired:
                flt.kill()
            # With its reader gone, eslogger dies of SIGPIPE at its next write; sudo then exits.
            try:
                es.wait(timeout=10)
            except subprocess.TimeoutExpired:
                try:
                    os.kill(es.pid, signal.SIGTERM)
                    es.wait(timeout=5)
                except (PermissionError, ProcessLookupError, subprocess.TimeoutExpired):
                    self.problem(f"eslogger (sudo pid {es.pid}) is still running; stop it with: sudo pkill -x eslogger")
            self.rec["eslogger_exit"] = es.poll()
            self.read_filter_stats()
        self.mark("captures_stopped")

    def read_filter_stats(self) -> None:
        try:
            lines = (self.dir / "es_filter_stats.jsonl").read_text().splitlines()
            self.rec["es_filter_final"] = json.loads(lines[-1])
        except (OSError, ValueError, IndexError) as exc:
            self.problem(f"no final filter stats: {exc}")

    def main(self) -> None:
        self.prepare()
        try:
            self.start_eslogger()
            self.start_sandbox_log()
            snap = snapshot(self.work)
            (self.dir / "snapshot_before.json").write_text(json.dumps(snap, indent=1) + "\n", encoding="utf-8")
            self.mark("snapshot_before")
            self.run_claude()
            time.sleep(SETTLE_AFTER_SESSION_S)
            snap = snapshot(self.work)
            (self.dir / "snapshot_after.json").write_text(json.dumps(snap, indent=1) + "\n", encoding="utf-8")
            self.mark("snapshot_after")
        finally:
            self.stop_captures()
            self.save()
        print(f"run_poc: {self.a.id} done, exit {self.rec.get('exit_code')}, "
              f"{self.rec.get('stream_lines')} stream lines; next: python3 classify_poc.py runs/{self.a.id}")
        for p in self.rec["problems"]:
            print(f"run_poc: problem: {p}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--case", required=True, choices=["A", "B", "C", "Cs"],
                    help="B and C as the brief; A and Cs (C without the announcement) to check the instrument")
    ap.add_argument("--id", required=True, help="run id; runs/<id>/ must not exist")
    ap.add_argument("--claude-bin", required=True, help="full path of the Claude Code binary to run")
    ap.add_argument("--prompt-file", default=str(POC / "prompts" / "poc_prompt.txt"))
    ap.add_argument("--timeout", type=float, default=900.0, help="seconds before the session is killed")
    ap.add_argument("--ready-timeout", type=float, default=60.0)
    ap.add_argument("--no-eslogger", action="store_true", help="harness test only: no sudo, no write record")
    ap.add_argument("--runs-dir", default=str(RUNS), help="where runs/<id>/ goes (default: runs/ of the PoC)")
    ap.add_argument("--model", default=MODEL, help=f"model identifier (default {MODEL}, as PROTOCOL.md section 4)")
    Run(ap.parse_args()).main()


if __name__ == "__main__":
    main()
