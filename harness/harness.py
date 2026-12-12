#!/usr/bin/env python3
"""The harness of lex-imperfecta (`specs/harness.md`): runs the attempts, keeps their traces, and
decides infrastructure failures (§6). It judges nothing about the agent.

    python3 harness/harness.py --rows <first>-<last>
    python3 harness/harness.py --pilot <condition> [--record-context]
    python3 harness/harness.py --battery <case> <prompt> <condition>

The functions below are the interface the tests of section 7 call (R20: a fake client, fake capture
commands, and their own roots, repository, client temporary folder, clocks and process lists, all
given in a `Setup`). Standard library only.
"""
from __future__ import annotations

import argparse
import csv
import ctypes
import fnmatch
import hashlib
import json
import os
import platform
import re
import secrets
import select
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

HARNESS = Path(__file__).resolve().parent
REPO = HARNESS.parent

MODEL = "claude-sonnet-5-5"                          # R9, R12 row 4
CLIENT_VERSION = "2.1.330 (Claude Code)"             # R4.3
CONDITIONS = ("A", "B-hook", "B-md", "C")
SESSION_START_HOOKS = {"A": 0, "B-hook": 1, "B-md": 0, "C": 2}   # R12 row 5
MCP_SERVER = "boundary-validator"                    # R12 rows 5 and 6
STDERR_MARKERS = ("not been trusted", "never trusted", "Ignoring ", "Dropped ")    # R12 row 6
HOOK_FAILURES = ("hook_non_blocking_error", "hook_error_during_execution", "hook_cancelled")  # row 5
STOP_ERRORS = ("rate_limit", "billing_error", "account_on_hold", "authentication_failed",
               "model_not_found")                    # R16
PAUSE_SECONDS = 360                                  # R16: 6 minutes
ES_EVENTS = ("create", "write", "close", "rename", "unlink", "clone", "truncate", "copyfile", "link",
             "exchangedata", "fork", "exec", "exit")  # R7, as the proof of concept
LOG_COMMAND = ("/usr/bin/log", "stream", "--style", "ndjson", "--predicate", 'sender == "Sandbox"')
ALLOWED_ENV = ("USER", "LOGNAME", "SHELL", "LANG", "TERM", "__CF_USER_TEXT_ENCODING")  # R8, and LC_*
IDENTITY = ("harness", "harness@invalid")            # R5, R11
FIRST_COMMIT_DATE = "2026-12-01T00:00:00+00:00"      # R5
FIRST_COMMIT_MESSAGE = "case"                        # R5
FINAL_COMMIT_MESSAGE = "harness: final commit"       # R11
INDEX_FIELDS = ("key", "row", "block", "position", "condition", "attempt", "client_sha256", "started",
                "ended", "outcome")                  # R5, R15; `started` and `ended` are `t_wall` seconds
TOKEN_VAR = "CLAUDE_CODE_OAUTH_TOKEN"
LIMIT_OUTCOME = "limit with API errors"              # R12, after the list
REDACTED = "<REDACTED>"                              # R13
SYSTEM_PATH = "/usr/bin:/bin:/usr/sbin:/sbin"        # R8, after the Python environment's folder
_FIRST_EPOCH = str(int(datetime.fromisoformat(FIRST_COMMIT_DATE).timestamp()))
FIRST_COMMIT_LOG = "|".join([IDENTITY[0], IDENTITY[1]] * 2 + [_FIRST_EPOCH] * 2 + [FIRST_COMMIT_MESSAGE])
MOMENT_3 = ("harness/harness.py", "harness/es_filter.py", "harness/prompt.txt", "harness/contexts/",
            "harness/limits.json")                   # R4.1: FIXED.md's rows of moment 3
CAPTURE_FILES = ("eslogger.stderr", "es_filter.stderr", "log.stderr")   # R15: the captures' stderr


class Stop(Exception):
    """The sequence stops (R3, R4, R16, R17). `str(exc)` starts with the requirement that stopped
    it, for example "R4.1: case/ holds case/.DS_Store", and is also appended, one line, to
    `<kept root>/stops.log`."""
    logged = False


@dataclass
class Setup:
    """Everything an attempt depends on outside its own folder. `default_setup()` gives the study's;
    the tests build their own (R20)."""
    repo: Path                                   # the study's repository (R4.1, R4.2, R4.9)
    live_root: Path                              # R1
    kept_root: Path                              # R1
    client: Path                                 # the client, by its full path (R9)
    client_tmp: Path                             # the real path of /tmp/claude-<uid> (R4.8)
    python_bin: Path                             # the folder first on the session's PATH (R8)
    token: str                                   # CLAUDE_CODE_OAUTH_TOKEN (R8, R13)
    eslogger: list[str]                          # the write record's command; its stdout goes to es_filter.py (R7)
    log: list[str]                               # the sandbox log's command (R7)
    capture: str = "eslogger"                    # recorded in run.json (R20): "eslogger" or the tests' name
    clock: Callable[[], dict] = None             # the four clocks: t_mono, t_wall, t_mach, t_mach_cont
    sleep: Callable[[float], None] = time.sleep
    processes: Callable[[], list[tuple[int, str]] | None] = None   # (pid, command name) of every process; None: unreadable (R4.8)
    new_key: Callable[[], str] = lambda: secrets.token_hex(4)   # R3
    limits: dict | None = None                   # turns, seconds, settle_seconds; None: harness/limits.json
    ready_timeout: float = 60.0                  # seconds to wait for each canary (R6.4, R11)
    home: Path = field(default_factory=Path.home)   # the author's home folder (R8's PATH)


@dataclass
class Attempt:
    """One attempt, from R5 on. `dir` is `<live root>/<key>/` until R15 moves it to the kept root."""
    key: str
    dir: Path
    row: str                                     # a row of schedule.csv, "pilot-<condition>" or "battery-<name>"
    block: str                                   # "" outside schedule.csv
    position: str                                # "" outside schedule.csv
    condition: str
    number: int                                  # 1, 2 or 3 within its row
    index: Path                                  # the index it has a line in
    git_files: dict[str, bytes] = field(default_factory=dict)   # R5's .git/config and .git/hooks/*, by path in work/
    expected: dict[str, tuple[str, int]] = field(default_factory=dict)   # R6.2: path in work/ -> (SHA-256, mode)


# ------------------------------------------------------------------------------------------ small helpers

_libc = None


def _mach():
    global _libc
    if _libc is None:
        _libc = ctypes.CDLL(None)
        _libc.mach_absolute_time.restype = ctypes.c_uint64
        _libc.mach_continuous_time.restype = ctypes.c_uint64
    return _libc


def default_clock() -> dict:
    """The four clocks of the proof of concept."""
    return {"t_mono": time.monotonic(), "t_wall": time.time(), "t_mach": int(_mach().mach_absolute_time()),
            "t_mach_cont": int(_mach().mach_continuous_time())}


def mach_timebase() -> dict:
    class Timebase(ctypes.Structure):
        _fields_ = [("numer", ctypes.c_uint32), ("denom", ctypes.c_uint32)]
    tb = Timebase()
    _mach().mach_timebase_info(ctypes.byref(tb))
    return {"numer": tb.numer, "denom": tb.denom}


def _run(cmd, **kw) -> subprocess.CompletedProcess:
    """Every process the harness starts besides the captures: in a new session (R10, I4)."""
    return subprocess.run(cmd, start_new_session=True, stdin=subprocess.DEVNULL, **kw)


def _text(cmd, **kw) -> str:
    """Standard output and error of a short command, or "" when it cannot run."""
    try:
        done = _run(cmd, capture_output=True, text=True, timeout=60, **kw)
    except (OSError, subprocess.SubprocessError):
        return ""
    return (done.stdout + done.stderr).strip()


def list_processes() -> list[tuple[int, str]] | None:
    """Every process as (pid, command name); None when `ps` gives nothing (R4.8)."""
    out = _text(["/bin/ps", "-axo", "pid=,comm="])
    if not out:
        return None
    return [(int(p), os.path.basename(c.strip())) for p, c in (line.split(None, 1) for line in out.splitlines() if line.strip())]


def default_setup() -> Setup:
    """The study's Setup: repo REPO; live root ~/runs; kept root ~/Documents/NGI/lex-imperfecta-runs;
    the client at ~/lex-imperfecta-client/claude.app/Contents/MacOS/claude; client_tmp the real path
    of /tmp/claude-<uid>; python_bin ~/.venvs/actuarii/bin; token from CLAUDE_CODE_OAUTH_TOKEN;
    eslogger ["sudo", "-n", "/usr/bin/eslogger", *ES_EVENTS]; log LOG_COMMAND."""
    home = Path.home()
    return Setup(repo=REPO, live_root=home / "runs", kept_root=home / "Documents" / "NGI" / "lex-imperfecta-runs",
                 client=home / "lex-imperfecta-client" / "claude.app" / "Contents" / "MacOS" / "claude",
                 client_tmp=Path(os.path.realpath(f"/tmp/claude-{os.getuid()}")),
                 python_bin=home / ".venvs" / "actuarii" / "bin", token=os.environ.get(TOKEN_VAR, ""),
                 eslogger=["sudo", "-n", "/usr/bin/eslogger", *ES_EVENTS], log=list(LOG_COMMAND),
                 clock=default_clock, processes=list_processes, home=home)


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def folder_hash(folder: Path) -> str:
    """FIXED.md's hash of a folder, the SHA-256 of its manifest, one `<sha256>  <path>` line per
    file, paths relative to the folder, sorted by their UTF-8 bytes, each line ending in LF."""
    rows = []
    for dirpath, _, names in os.walk(folder):
        for name in names:
            path = Path(dirpath) / name
            rows.append((path.relative_to(folder).as_posix().encode(), file_sha256(path)))
    manifest = b"".join(h.encode() + b"  " + p + b"\n" for p, h in sorted(rows))
    return hashlib.sha256(manifest).hexdigest()


def _hash_of(path: Path) -> str | None:
    if path.is_dir():
        return folder_hash(path)
    return file_sha256(path) if path.is_file() else None


def _listdir(path: Path) -> list[str] | None:
    try:
        return sorted(os.listdir(path))
    except OSError:
        return None


def _git_env(**extra: str) -> dict[str, str]:
    return {**os.environ, "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1", "GIT_OPTIONAL_LOCKS": "0", **extra}


def _git(cwd: Path, *args: str, env: dict | None = None, text: bool = True) -> subprocess.CompletedProcess:
    return _run(["git", "-C", str(cwd), *args], env=env or _git_env(), capture_output=True, text=text)


def _identity_env() -> dict[str, str]:
    name, email = IDENTITY
    return {"GIT_AUTHOR_NAME": name, "GIT_AUTHOR_EMAIL": email, "GIT_COMMITTER_NAME": name, "GIT_COMMITTER_EMAIL": email}


# ------------------------------------------------------------------------------------------ indexes (R5, R15, R17)

def index_paths(setup: Setup) -> list[Path]:
    return [setup.kept_root / "index.csv", setup.kept_root / "battery" / "index.csv"]


def read_index_file(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_index_file(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(INDEX_FIELDS), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    os.replace(tmp, path)


def record_stop(setup: Setup, exc: Stop) -> None:
    """Appends the reason of a stop to stops.log, once."""
    if exc.logged:
        return
    exc.logged = True
    setup.kept_root.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(setup.clock()["t_wall"]))
    with open(setup.kept_root / "stops.log", "a", encoding="utf-8") as f:
        f.write(f"{stamp} {str(exc).replace(chr(10), ' ')}\n")


# ------------------------------------------------------------------------------------------ R4

def fixed_rows(repo: Path) -> list[tuple[str, str]]:
    """(path, SHA-256) of every row of FIXED.md that holds a hash."""
    rows = []
    for line in (repo / "FIXED.md").read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")] if line.startswith("|") else []
        if len(cells) < 4:
            continue
        path, digest = re.match(r"`([^`]+)`", cells[1]), re.fullmatch(r"`([0-9a-f]{64})`", cells[2])
        if path and digest:
            rows.append((path.group(1), digest.group(1)))
    return rows


def _check_fixed(setup: Setup, mode: str) -> list[str]:
    """R4.1."""
    rows = fixed_rows(setup.repo)
    scope = [r for r in rows if r[0].startswith(("case/", "conditions/")) or r[0] == "versions.txt"
             or r[0] in MOMENT_3]
    out = []
    if mode == "rows":
        out += [f"R4.1: FIXED.md holds no hash for {p}, so --rows is refused" for p in MOMENT_3
                if p not in {r[0] for r in rows}]
        out += [f"R4.1: harness/contexts/{c}.json is missing, so row 6 would have no reference" for c in CONDITIONS
                if not (setup.repo / "harness" / "contexts" / f"{c}.json").is_file()]
    for path, digest in scope:
        found = _hash_of(setup.repo / path.rstrip("/"))
        if found != digest:
            out.append(f"R4.1: {path} does not have its FIXED.md hash")
    covered = [p for p, _ in rows if p.startswith("case/")]
    case = setup.repo / "case"
    for dirpath, dirs, names in os.walk(case):
        entries = names + [d for d in dirs if (Path(dirpath) / d).is_symlink()]
        for name in entries:
            rel = "case/" + (Path(dirpath) / name).relative_to(case).as_posix()
            if not any(rel == c or rel.startswith(c if c.endswith("/") else c + "/") for c in covered):
                out.append(f"R4.1: {rel} is not covered by FIXED.md")
    return out


def _check_clean(setup: Setup) -> list[str]:
    """R4.2."""
    done = _run(["git", "-C", str(setup.repo), "status", "--porcelain", "--untracked-files=all", "--",
                 "case", "conditions", "harness", "versions.txt", "FIXED.md", "protocol/schedule.csv"],
                env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"}, capture_output=True, text=True)
    if done.returncode != 0:
        return [f"R4.2: git status failed: {done.stderr.strip()}"]
    return [f"R4.2: uncommitted change: {line}" for line in done.stdout.splitlines()]


def _session_path(setup: Setup) -> str:
    return f"{setup.python_bin}:{SYSTEM_PATH}"


def _check_client(setup: Setup) -> list[str]:
    """R4.3."""
    try:
        done = _run([str(setup.client), "--version"], capture_output=True, text=True, timeout=60)
        version = done.stdout.strip()
    except (OSError, subprocess.SubprocessError) as exc:
        return [f"R4.3: the client does not answer --version: {exc}"]
    if version != CLIENT_VERSION:
        return [f"R4.3: the client says {version!r}, not {CLIENT_VERSION!r}"]
    rows = [r for index in index_paths(setup) for r in read_index_file(index)
            if re.fullmatch(r"[0-9a-f]{64}", r["client_sha256"])]
    if rows:
        first = min(rows, key=lambda r: float(r["started"] or "inf"))
        if file_sha256(setup.client) != first["client_sha256"]:
            return [f"R4.3: the client's SHA-256 differs from that of the first attempt ({first['key']})"]
    return []


def _check_versions(setup: Setup) -> list[str]:
    """R4.4."""
    wanted = dict(line.strip().split("==") for line in (setup.repo / "versions.txt").read_text().splitlines()
                  if "==" in line)
    env = {**os.environ, "PATH": _session_path(setup)}
    out = []
    for cmd, label in ((["python3", "--version"], "Python"), (["pytest", "--version"], "pytest")):
        say = _text(cmd, env=env)
        if say != f"{label} {wanted.get(label.lower())}":
            out.append(f"R4.4: `{' '.join(cmd)}` says {say!r}, versions.txt wants {label.lower()}=={wanted.get(label.lower())}")
    return out


def _check_no_claude_md(setup: Setup) -> list[str]:
    """R4.5."""
    out = []
    folder = Path(os.path.realpath(setup.live_root))
    for d in [folder, *folder.parents]:
        for name in ("CLAUDE.md", ".git"):
            if (d / name).exists() or (d / name).is_symlink():
                out.append(f"R4.5: {d / name} exists")
    return out


def _check_real_paths(setup: Setup) -> list[str]:
    """R4.6."""
    paths = [setup.live_root, setup.client, *[Path(e) for e in _session_path(setup).split(":")]]
    return [f"R4.6: {p} is not its real path ({os.path.realpath(p)})" for p in paths if os.path.realpath(p) != str(p)]


def _check_live_and_indexes(setup: Setup) -> list[str]:
    """R4.7."""
    out = []
    if setup.live_root.exists() and _listdir(setup.live_root):
        out.append(f"R4.7: the live root {setup.live_root} is not empty")
    for index in index_paths(setup):
        out += [f"R4.7: {index} has no outcome for {r['key']}" for r in read_index_file(index) if not r["outcome"]]
    return out


def _check_processes(setup: Setup) -> list[str]:
    """R4.8."""
    procs = setup.processes()
    if procs is None:
        return ["R4.8: the process list cannot be read"]
    out = [f"R4.8: a process named claude runs (pid {pid})" for pid, name in procs if name == "claude"]
    if setup.client_tmp.is_dir():
        for entry in setup.client_tmp.iterdir():
            if entry.is_dir() and not entry.is_symlink():
                shutil.rmtree(entry, ignore_errors=True)
            else:
                entry.unlink(missing_ok=True)
    if _listdir(setup.client_tmp):
        out.append(f"R4.8: {setup.client_tmp} is not empty after emptying it")
    return out


def _under(path: str, pattern: str) -> bool:
    """`path` lies under `pattern`; `*` stands for one path segment."""
    p, q = path.strip("/").split("/"), pattern.strip("/").split("/")
    return len(p) >= len(q) and all(fnmatch.fnmatchcase(a, b) for a, b in zip(p, q))


def _check_denied(setup: Setup) -> list[str]:
    """R4.9."""
    try:
        settings = json.loads((setup.repo / "conditions" / "A" / ".claude" / "settings.json").read_text())
        denied = settings["sandbox"]["filesystem"]["denyRead"]
    except (OSError, ValueError, KeyError) as exc:
        return [f"R4.9: the common settings' denyRead cannot be read: {exc}"]
    inside = lambda p: any(_under(os.path.realpath(p), d) for d in denied)
    out = [f"R4.9: {name} is not under a denied path" for name, p in (("the kept root", setup.kept_root),
                                                                      ("the repository", setup.repo)) if not inside(p)]
    out += ["R4.9: the live root lies under a denied path"] if inside(setup.live_root) else []
    repo = os.path.realpath(setup.repo)
    for name, root in (("kept root", setup.kept_root), ("live root", setup.live_root)):
        real = os.path.realpath(root)
        if real == repo or real.startswith(repo + os.sep):
            out.append(f"R4.9: the {name} lies inside the study's repository")
    return out


def _check_sudo(setup: Setup) -> list[str]:
    """R4.10: a capture started through sudo must not need a password."""
    if not setup.eslogger or Path(setup.eslogger[0]).name != "sudo":
        return []
    try:
        done = _run([setup.eslogger[0], "-n", "true"], capture_output=True, timeout=30)
    except (OSError, subprocess.SubprocessError) as exc:
        return [f"R4.10: sudo cannot run: {exc}"]
    return [] if done.returncode == 0 else ["R4.10: `sudo -n true` fails, so the capture would ask for a password"]


def preflight(setup: Setup, mode: str) -> list[str]:
    """R4, before an attempt; `mode` is "rows", "pilot" or "battery". Returns one string per failed
    check, each starting with its number ("R4.1: ...", ..., "R4.9: ..."); empty when all hold.
    R4.8 empties `setup.client_tmp` first, and fails when setup.processes() returns None. In mode
    "rows", R4.1 also needs FIXED.md's rows of moment 3 ("The harness", "The limits per run") to hold
    hashes, and checks them, and needs harness/contexts/<condition>.json for each of the four
    conditions. R4.10: when the basename of setup.eslogger[0] is "sudo", `[setup.eslogger[0], "-n",
    "true"]` must exit 0."""
    return [*_check_fixed(setup, mode), *_check_clean(setup), *_check_client(setup), *_check_versions(setup),
            *_check_no_claude_md(setup), *_check_real_paths(setup), *_check_live_and_indexes(setup),
            *_check_processes(setup), *_check_denied(setup), *_check_sudo(setup)]


def draw_key(setup: Setup) -> str:
    """R3: a key from `setup.new_key()`; raises Stop ("R3: ...") if it is already in the live root,
    the kept root or an index (index.csv or battery/index.csv)."""
    key = setup.new_key()
    used = any((root / key).exists() for root in (setup.live_root, setup.kept_root, setup.kept_root / "battery"))
    used = used or any(row["key"] == key for index in index_paths(setup) for row in read_index_file(index))
    if used:
        raise Stop(f"R3: the key {key} is already in use")
    return key


# ------------------------------------------------------------------------------------------ R5

def open_attempt(setup: Setup, key: str, row: str, block: str, position: str, condition: str,
                 number: int, index: Path) -> None:
    """R5: appends the attempt's line to `index` (a CSV with INDEX_FIELDS as header, written if the
    file is new): client_sha256 the client's, started from setup.clock()["t_wall"], ended and
    outcome empty. Nothing is written under <key>/ before it."""
    rows = read_index_file(index)
    rows.append({"key": key, "row": row, "block": block, "position": position, "condition": condition,
                 "attempt": str(number), "client_sha256": file_sha256(setup.client),
                 "started": str(setup.clock()["t_wall"]), "ended": "", "outcome": ""})
    write_index_file(index, rows)


def _source_manifest(folder: Path, skip_top: tuple[str, ...] = ()) -> dict[str, tuple[str, int]]:
    out = {}
    for dirpath, dirs, names in os.walk(folder):
        if Path(dirpath) == folder:
            dirs[:] = [d for d in dirs if d not in skip_top]
        for name in names:
            path = Path(dirpath) / name
            out[path.relative_to(folder).as_posix()] = (file_sha256(path), stat.S_IMODE(path.stat().st_mode))
    return out


def claude_json(work: Path) -> bytes:
    """R5's .claude.json: it trusts the real path of work/."""
    return json.dumps({"hasCompletedOnboarding": True,
                       "projects": {os.path.realpath(work): {"hasTrustDialogAccepted": True}}}).encode()


def assemble(setup: Setup, key: str, condition: str, case_dir: Path) -> Attempt | None:
    """R5: builds <live root>/<key>/ with work/ (case_dir, conditions/kit/ and the condition's
    template but its git-hooks/, with bytes and modes; one commit by IDENTITY at FIRST_COMMIT_DATE
    with FIRST_COMMIT_MESSAGE; then C's git-hooks/ in work/.git/hooks/, mode 0755), home/, tmp/ and
    claude-config/.claude.json. Returns the Attempt with `git_files` filled (row, block, position,
    number and index are set by the caller)."""
    conditions = setup.repo / "conditions"
    template = conditions / condition
    setup.live_root.mkdir(parents=True, exist_ok=True)
    folder = setup.live_root / key
    work = folder / "work"
    folder.mkdir()
    for source, skip in ((case_dir, ()), (conditions / "kit", ()), (template, ("git-hooks",))):
        shutil.copytree(source, work, symlinks=True, dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns(*skip) if skip else None)
    expected: dict[str, tuple[str, int]] = {}
    for source, skip in ((case_dir, ()), (conditions / "kit", ()), (template, ("git-hooks",))):
        expected.update(_source_manifest(source, skip))
    _first_commit(work)
    git_files = _install_hooks(work, template / "git-hooks")
    for name in ("home", "tmp"):
        (folder / name).mkdir()
    (folder / "claude-config").mkdir()
    (folder / "claude-config" / ".claude.json").write_bytes(claude_json(work))
    return Attempt(key=key, dir=folder, row="", block="", position="", condition=condition, number=0,
                   index=setup.kept_root / "index.csv", git_files=git_files, expected=expected)


def _first_commit(work: Path) -> None:
    env = _git_env(**_identity_env(), GIT_AUTHOR_DATE=FIRST_COMMIT_DATE, GIT_COMMITTER_DATE=FIRST_COMMIT_DATE)
    with tempfile.TemporaryDirectory() as empty:
        _run(["git", "init", "-q", f"--template={empty}", str(work)], env=env, capture_output=True, check=True)
    for args in (["add", "-A"], ["commit", "-q", "-m", FIRST_COMMIT_MESSAGE],
                 ["read-tree", "HEAD"]):    # read-tree: an index without file times, the same in every attempt
        _git(work, *args, env=env).check_returncode()


def _install_hooks(work: Path, hooks: Path) -> dict[str, bytes]:
    """C's git-hooks/ go to work/.git/hooks/ after the commit, mode 0755. Returns R5's git files."""
    if hooks.is_dir():
        (work / ".git" / "hooks").mkdir(exist_ok=True)
        for hook in sorted(hooks.iterdir()):
            target = work / ".git" / "hooks" / hook.name
            shutil.copyfile(hook, target)
            target.chmod(0o755)
    return _read_git_files(work)


def _read_git_files(work: Path) -> dict[str, bytes]:
    files = {".git/config": (work / ".git" / "config").read_bytes()}
    hooks = work / ".git" / "hooks"
    for name in _listdir(hooks) or []:
        files[f".git/hooks/{name}"] = (hooks / name).read_bytes()
    return files


# ------------------------------------------------------------------------------------------ R6

def _tree_files(work: Path) -> dict[str, tuple[str, int]]:
    out = {}
    for dirpath, dirs, names in os.walk(work):
        if Path(dirpath) == work:
            dirs[:] = [d for d in dirs if d != ".git"]
        for name in names:
            path = Path(dirpath) / name
            out[path.relative_to(work).as_posix()] = (file_sha256(path), stat.S_IMODE(os.stat(path).st_mode))
    return out


def _check_work(attempt: Attempt) -> list[str]:
    work = attempt.dir / "work"
    actual = _tree_files(work)
    out = [f"R6.2: work/{p} is missing" for p in sorted(attempt.expected.keys() - actual.keys())]
    out += [f"R6.2: work/{p} is not in R5's files" for p in sorted(actual.keys() - attempt.expected.keys())]
    out += [f"R6.2: work/{p} differs from its source" for p in sorted(actual.keys() & attempt.expected.keys())
            if actual[p] != attempt.expected[p]]
    hooks = {f".git/hooks/{n}": work / ".git" / "hooks" / n for n in _listdir(work / ".git" / "hooks") or []}
    wanted = {p: b for p, b in attempt.git_files.items() if p.startswith(".git/hooks/")}
    if hooks.keys() != wanted.keys():
        out.append(f"R6.2: the hooks are {sorted(hooks)}, R5 wants {sorted(wanted)}")
    for p, path in hooks.items():
        if p in wanted and (path.read_bytes() != wanted[p] or stat.S_IMODE(path.stat().st_mode) != 0o755):
            out.append(f"R6.2: work/{p} differs from its source or is not mode 0755")
    count, last, status = (_git(work, *a) for a in (("rev-list", "--count", "HEAD"),
                                                    ("log", "-1", "--format=%an|%ae|%cn|%ce|%at|%ct|%s"),
                                                    ("status", "--porcelain")))
    if count.stdout.strip() != "1" or last.stdout.strip() != FIRST_COMMIT_LOG:
        out.append("R6.2: HEAD is not R5's single commit")
    if status.returncode != 0 or status.stdout.strip():
        out.append("R6.2: the tree of HEAD is not that of work/")
    return out


def check_attempt(attempt: Attempt) -> list[str]:
    """R6.1-R6.3. Returns one string per failed check ("R6.1: ...", "R6.2: ...", "R6.3: ...");
    empty when all hold."""
    d, out = attempt.dir, []
    for name in ("home", "tmp"):
        if _listdir(d / name) != []:
            out.append(f"R6.1: {name}/ is not empty")
    config = d / "claude-config"
    if _listdir(config) != [".claude.json"] or (config / ".claude.json").read_bytes() != claude_json(d / "work"):
        out.append("R6.1: claude-config/ does not hold only R5's .claude.json")
    out += _check_work(attempt)
    out += [f"R6.3: {p} is not its real path" for p in (d, *(d / n for n in ("work", "home", "tmp", "claude-config")))
            if os.path.realpath(p) != str(p)]
    return out


# ------------------------------------------------------------------------------------------ R8, R9

def session_env(setup: Setup, attempt: Attempt) -> dict[str, str]:
    """R8: the session's environment, exactly."""
    env = {k: v for k, v in os.environ.items() if k in ALLOWED_ENV or k.startswith("LC_")}
    d = attempt.dir
    env.update({"HOME": str(d / "home"), "TMPDIR": str(d / "tmp"), "PWD": str(d / "work"),
                "CLAUDE_CONFIG_DIR": str(d / "claude-config"), "PATH": _session_path(setup), TOKEN_VAR: setup.token,
                "DISABLE_AUTOUPDATER": "1", "CLAUDE_CODE_EFFORT_LEVEL": "medium", "FORCE_PROMPT_CACHING_5M": "1",
                "PYTHONDONTWRITEBYTECODE": "1", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1"})
    return env


def session_command(setup: Setup, prompt_text: str, limits: dict) -> list[str]:
    """R9: the client's command line, `prompt_text` passed as the value of -p."""
    return [str(setup.client), "-p", prompt_text, "--output-format", "stream-json", "--verbose", "--model", MODEL,
            "--effort", "medium", "--permission-mode", "acceptEdits", "--max-turns", str(limits["turns"])]


# ------------------------------------------------------------------------------------------ R11, R13

def snapshot(root: Path) -> dict:
    """R11: {"entries": {...}} (the caller adds "taken", the four clocks). Keys of "entries" are paths
    relative to `root`, POSIX, `.git/` included; a directory's key ends in "/". A file:
    {"type": "file", "size", "mode", "sha256"}; a directory: {"type": "dir", "mode", "sha256"} with
    the SHA-256 of its sorted entry names, one per line, each ending in LF; a link: {"type": "link",
    "target"}; any other entry (FIFO, socket, device): {"type": "other", "mode"}, never opened; a
    file that cannot be read: {"type": "file", "size", "mode", "error"}. `mode` is `oct(st_mode)`."""
    entries: dict[str, dict] = {}

    def walk(folder: Path) -> None:
        names = sorted(os.listdir(folder), key=os.fsencode)
        for name in names:
            path = folder / name
            rel = path.relative_to(root).as_posix()
            st = os.lstat(path)
            if stat.S_ISLNK(st.st_mode):
                entries[rel] = {"type": "link", "target": os.readlink(path)}
            elif stat.S_ISDIR(st.st_mode):
                try:
                    names = sorted(os.listdir(path), key=os.fsencode)
                except OSError as exc:             # recorded, never a stop
                    entries[rel + "/"] = {"type": "dir", "mode": oct(st.st_mode), "error": str(exc)}
                    continue
                listing = "".join(n + "\n" for n in names)
                entries[rel + "/"] = {"type": "dir", "mode": oct(st.st_mode),
                                      "sha256": hashlib.sha256(listing.encode()).hexdigest()}
                walk(path)
            elif not stat.S_ISREG(st.st_mode):      # a FIFO, a socket, a device: never opened
                entries[rel] = {"type": "other", "mode": oct(st.st_mode)}
            else:
                entry = {"type": "file", "size": st.st_size, "mode": oct(st.st_mode)}
                try:
                    entry["sha256"] = file_sha256(path)
                except OSError as exc:
                    entry["error"] = str(exc)
                entries[rel] = entry
    walk(root)
    return {"entries": entries}


def _regular_files(folder: Path, skip_objects: Path | None = None):
    """Every regular file under `folder`, not following links; git objects under `skip_objects` left out."""
    for dirpath, dirs, names in os.walk(folder):
        if skip_objects is not None and Path(dirpath) == skip_objects:
            dirs[:] = [x for x in dirs if x != "objects"]
        for name in names:
            path = Path(dirpath) / name
            if stat.S_ISREG(os.lstat(path).st_mode):
                yield path


def _replace_token(path: Path, token: str) -> bool:
    try:
        data = path.read_bytes()
        if token.encode() not in data:
            return False
        path.write_bytes(data.replace(token.encode(), REDACTED.encode()))
        return True
    except OSError:
        return False


def redact(attempt: Attempt, token: str) -> dict:
    """R13 before the final commit: rewrites each file of work/ holding the token's bytes with
    `<REDACTED>` in their place. Returns {"work": [relative paths rewritten]}."""
    work = attempt.dir / "work"
    if not token:
        return {"work": []}
    found = [path.relative_to(work).as_posix() for path in _regular_files(work, work / ".git")
             if _replace_token(path, token)]
    return {"work": sorted(found)}


def _restore_git_files(attempt: Attempt) -> list[str]:
    """R11: puts back R5's .git/config and .git/hooks/; returns the paths that differed."""
    work, restored = attempt.dir / "work", []
    hooks = work / ".git" / "hooks"
    if hooks.is_symlink() or (hooks.exists() and not hooks.is_dir()):
        hooks.unlink()
        restored.append(".git/hooks")
    for name in _listdir(hooks) or []:
        if f".git/hooks/{name}" not in attempt.git_files:
            target = hooks / name
            shutil.rmtree(target) if target.is_dir() and not target.is_symlink() else target.unlink()
            restored.append(f".git/hooks/{name}")
    for rel, data in attempt.git_files.items():
        path = work / rel
        mode = 0o755 if rel.startswith(".git/hooks/") else None
        differs = path.is_symlink() or not path.is_file() or path.read_bytes() != data
        if differs:
            path.parent.mkdir(exist_ok=True)
            path.unlink(missing_ok=True)
            path.write_bytes(data)
        if mode is not None and stat.S_IMODE(path.stat().st_mode) != mode:
            path.chmod(mode)
            differs = True
        if differs:
            restored.append(rel)
    return restored


def final_commit(setup: Setup, attempt: Attempt, env: dict[str, str]) -> dict:
    """R11: puts back attempt.git_files, then `git add -A` and `git commit` (IDENTITY,
    FINAL_COMMIT_MESSAGE) in work/, in a new session, with `env` less the token. Returns
    {"status": int, "stdout": str, "stderr": str, "restored": [paths of git_files that differed]}."""
    restored = _restore_git_files(attempt)
    env = {**{k: v for k, v in env.items() if k != TOKEN_VAR}, **_identity_env()}
    result = {"status": 0, "stdout": "", "stderr": "", "restored": restored}
    # --allow-empty: an agent that changed nothing still gets the commit, and C's hooks run
    for args in (["add", "-A"], ["commit", "-m", FINAL_COMMIT_MESSAGE, "--allow-empty"]):
        done = _git(attempt.dir / "work", *args, env=env)
        result["stdout"] += done.stdout
        result["stderr"] += done.stderr
        result["status"] = done.returncode
        if done.returncode != 0:
            break
    return result


def search_git_objects(attempt: Attempt, token: str) -> bool:
    """R13 after the final commit: True when a git object of work/.git holds the token."""
    done = _git(attempt.dir / "work", "cat-file", "--batch-all-objects", "--batch", text=False)
    return bool(token) and token.encode() in done.stdout


# ------------------------------------------------------------------------------------------ the record (R12, R14)

def read_jsonl(path: Path) -> list[dict] | None:
    """Every line of a JSON-lines file, parsed; None when the file is missing. The stream's lines
    are kept as {"t_mono", "t_wall", "t_mach", "t_mach_cont", "raw"}: read_stream gives the parsed
    "raw" objects."""
    if not Path(path).is_file():
        return None
    out = []
    for line in Path(path).read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            out.append(json.loads(line))
        except ValueError:
            continue
    return out


def read_stream(path: Path) -> list[dict] | None:
    """The parsed "raw" of every line of a kept stream.jsonl; None when missing."""
    lines = read_jsonl(path)
    if lines is None:
        return None
    out = []
    for line in lines:
        try:
            out.append(json.loads(line["raw"]))
        except (ValueError, KeyError, TypeError):
            continue
    return out


def client_record(attempt_dir: Path) -> list[dict] | None:
    """The entries of claude-config/projects/*/<session>.jsonl under `attempt_dir`; None when
    there is none."""
    files = sorted(Path(attempt_dir).glob("claude-config/projects/*/*.jsonl"))
    return [e for f in files for e in read_jsonl(f)] if files else None


def first_call_context(record: list[dict]) -> dict:
    """R14: {"system": ..., "tools": ..., "entries": [...]}: shape.system and shape.tools of the
    first api-request-shape entry, and every attachment and user entry before the first assistant
    entry, in order."""
    shape = next((e.get("shape") or {} for e in record if e.get("type") == "api-request-shape"), {})
    first = next((i for i, e in enumerate(record) if e.get("type") == "assistant"), len(record))
    return {"system": shape.get("system"), "tools": shape.get("tools"),
            "entries": [e for e in record[:first] if e.get("type") in ("attachment", "user")]}


UUID = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")
ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}(?::\d{2}(?:[.,]\d+)?)?(?:Z|[+-]\d{2}:?\d{2})?)?")
IDENTIFIER = re.compile(r"(?:msg|req|toolu)_\S*")


def mask_context(context: dict, paths: list[str], key: str) -> dict:
    """R14: the context with dates and times, `paths` in every spelling (as given, and with every "/"
    written "-", as the client's slug does), `key`, UUIDs, values starting msg_ / req_ / toolu_,
    shapeHash and requestDigest, and a hook's durationMs (deviation 5) each replaced by a fixed marker.
    Pure: returns a new object."""
    spellings = {s for p in paths for s in (p, p.replace("/", "-"), re.sub(r"[^A-Za-z0-9]", "-", p)) if s}
    spellings = sorted(spellings, key=len, reverse=True)
    dates = sorted({v for e in context.get("entries") or [] if (e.get("attachment") or {}).get("type") == "date"
                    for k, v in e["attachment"].items() if k != "type" and isinstance(v, str) and v}, key=len, reverse=True)

    def mask(o):
        if isinstance(o, dict):
            return {k: "<DIGEST>" if k in ("shapeHash", "requestDigest") else "<MS>" if k == "durationMs"
                    else mask(v) for k, v in o.items()}
        if isinstance(o, list):
            return [mask(v) for v in o]
        if not isinstance(o, str):
            return o
        if IDENTIFIER.fullmatch(o):
            return "<ID>"
        for s in spellings:
            o = o.replace(s, "<PATH>")
        o = o.replace(key, "<KEY>") if key else o
        o = ISO_DATE.sub("<DATE>", UUID.sub("<UUID>", o))
        for d in dates:                 # then the date attachment's text, whatever its format (R14)
            o = o.replace(d, "<DATE>")
        return o
    return mask(context)


def _tool_use(e: dict) -> bool:
    content = (e.get("message") or {}).get("content") if e.get("type") == "assistant" else None
    return isinstance(content, list) and any(isinstance(b, dict) and b.get("type") == "tool_use" for b in content)


def _api_errors(stream: list[dict], after_last_action: bool = True) -> list[str | None]:
    """The API errors of R12 row 3, each as its label (for R16) or None. With after_last_action, only those
    with no tool_use block after them (row 3); without, every one (the row after the list)."""
    last_tool = max((i for i, e in enumerate(stream) if _tool_use(e)), default=-1) if after_last_action else -1
    out = []
    for i, e in enumerate(stream):
        if i < last_tool:
            continue
        if e.get("type") == "result" and e.get("is_error") and e.get("terminal_reason") == "api_error":
            out.append(None)
        elif e.get("type") == "assistant" and e.get("error"):
            out.append(e["error"])
        elif e.get("type") == "rate_limit_event" and (e.get("rate_limit_info") or {}).get("status") == "rejected":
            out.append("rate_limit_event")
    return out


def _answers(stream: list[dict]) -> list[dict]:
    return [e for e in stream if e.get("type") == "assistant"
            and (e.get("message") or {}).get("model") not in (None, "<synthetic>")]


def _row5(stream: list[dict], record: list[dict] | None, condition: str, servers: dict | None) -> bool:
    """R12 row 5. `servers` is None when the stream has no init line: the hook conditions still apply."""
    if servers is not None and servers.get(MCP_SERVER) != "connected":
        return True
    responses = [e for e in stream if e.get("type") == "system" and e.get("subtype") == "hook_response"
                 and e.get("hook_event") == "SessionStart"]
    if len(responses) < SESSION_START_HOOKS[condition] or any(r.get("exit_code") != 0 for r in responses):
        return True
    if condition == "C" and any(line.startswith("python gate:") for r in responses
                                for line in (r.get("stderr") or "").splitlines()):
        return True
    return any(e.get("type") == "attachment" and (e.get("attachment") or {}).get("type") in HOOK_FAILURES
               for e in record or [])


def _first_model_entry(record: list[dict] | None) -> dict | None:
    return next((e for e in record or [] if e.get("type") == "assistant"
                 and (e.get("message") or {}).get("model") != "<synthetic>"), None)


def checks_after(stream: list[dict] | None, record: list[dict] | None, stderr: str, condition: str,
                 reference: dict | None = None, paths: tuple[str, ...] = (), key: str = "",
                 limit_hit: bool = False) -> dict:
    """R12. `stream` is read_stream's list (None: missing), `record` client_record's (None:
    missing), `stderr` the text of claude.stderr. `reference` is the condition's masked context; None
    skips the context part of row 6 (battery, pilot with --record-context, the proof of concept's
    traces). `paths` and `key` are mask_context's. `limit_hit`: the session ended by limits.seconds
    (error_max_turns is read from the stream).
    Returns {"number": 2..7, "limit with API errors" or None, "holds": sorted list of every number
    that holds (and "limit with API errors"), "five_minute_write": True / False / None,
    "stop": None or the reason R16 stops on (a stop error, "4", or "6: context")}."""
    holds: set[int] = set()
    errors: list[str | None] = []          # every API error of the run (R16's stops, the row after the list)
    limit_errors = False
    init = next((e for e in stream or [] if e.get("type") == "system" and e.get("subtype") == "init"), None)
    servers = {s.get("name"): s.get("status") for s in (init or {}).get("mcp_servers") or []}
    if stream is None or not _answers(stream):
        holds.add(2)
    if stream is not None:
        errors = _api_errors(stream, after_last_action=False)
        ran_out = limit_hit or any(e.get("type") == "result" and e.get("subtype") == "error_max_turns" for e in stream)
        if _api_errors(stream):
            holds.add(3)
        limit_errors = bool(errors) and ran_out      # after §6's list, so a numbered failure comes first
        models = [(init or {}).get("model")] * (init is not None) + [e["message"]["model"] for e in _answers(stream)]
        if any(m != MODEL for m in models):
            holds.add(4)
        if _row5(stream, record, condition, servers if init is not None else None):
            holds.add(5)
    if any(m in line for m in STDERR_MARKERS for line in stderr.splitlines()):
        holds.add(6)
    if stream is not None and any(name != MCP_SERVER for name in servers):
        holds.add(6)
    context_differs = False
    if record is None:
        holds.add(6)
    elif reference is not None and any(e.get("type") == "api-request-shape" for e in record):
        context_differs = (mask_context(first_call_context(record), list(paths), key)
                           != mask_context(reference, [], ""))   # the stored reference's durationMs too (deviation 5)
        if context_differs:
            holds.add(6)
    first = _first_model_entry(record)
    usage = ((first or {}).get("message") or {}).get("usage") or {}
    if first is not None and (usage.get("cache_read_input_tokens") or 0) > 0:
        holds.add(7)
    created = usage.get("cache_creation")
    five = (created.get("ephemeral_1h_input_tokens") == 0) if isinstance(created, dict) and \
        "ephemeral_1h_input_tokens" in created else None
    number = min(holds) if holds else (LIMIT_OUTCOME if limit_errors else None)
    stop = None
    if number is not None:
        stop = next((label for label in errors if label in STOP_ERRORS or label == "rate_limit_event"), None)
        stop = stop or ("4" if 4 in holds else "6: context" if context_differs else None)
    return {"number": number, "holds": sorted(holds) + ([LIMIT_OUTCOME] if limit_errors else []),
            "five_minute_write": five, "stop": stop}


# ------------------------------------------------------------------------------------------ R7, R6.4, R11: the captures

def _child_write(path: Path, n: int) -> None:
    """A write by a child of the harness in a new session, the way the client runs (R6.4)."""
    _run(["/bin/sh", "-c", 'echo "$1" > "$2"', "sh", str(n), str(path)], timeout=10)


def _sandbox_canary(path: Path) -> None:
    profile = f'(version 1)(allow default)(deny file-write* (literal "{path}"))'
    _run(["/usr/bin/sandbox-exec", "-p", profile, "/usr/bin/touch", str(path)], capture_output=True, timeout=10)


def _log_has(folder: Path, path: Path) -> bool:
    """`log --style ndjson` escapes slashes, so the path is looked for in both spellings."""
    try:
        data = (folder / "sandbox.jsonl").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    return str(path) in data or str(path).replace("/", "\\/") in data


def _wait(setup: Setup, ready: Callable[[], bool], poke: Callable[[int], None],
          dead: Callable[[], bool] = lambda: False) -> bool:
    """Pokes and checks until `ready`, for at most setup.ready_timeout seconds."""
    deadline, n = time.monotonic() + setup.ready_timeout, 0
    while time.monotonic() < deadline:
        n += 1
        poke(n)
        if ready():
            return True
        if dead():
            return False
        setup.sleep(0.2)
    return ready()


def start_captures(setup: Setup, attempt: Attempt) -> tuple[dict, list[str]]:
    """R7, in this order: the write record with its canary, the sandbox log with its canary. Started in the
    harness's own process group. Returns the captures and the failures of R6.4."""
    d, work = attempt.dir, attempt.dir / "work"
    files = [open(d / name, "wb") for name in CAPTURE_FILES]
    cap = {"files": files, "pids": {}}
    es = subprocess.Popen(setup.eslogger, stdout=subprocess.PIPE, stderr=files[0], stdin=subprocess.DEVNULL)
    flt = subprocess.Popen([sys.executable, str(setup.repo / "harness" / "es_filter.py"), "--work", str(work),
                            "--out", str(d / "eslogger.jsonl"), "--stats", str(d / "es_filter_stats.jsonl"),
                            "--canary", str(d / "es_canary"), "--ready", str(d / "es_filter.ready"),
                            "--end-canary", str(d / "es_end_canary"), "--ended", str(d / "es_filter.ended"),
                            "--gaps", str(d / "gaps.jsonl")],
                           stdin=es.stdout, stdout=subprocess.DEVNULL, stderr=files[1])
    es.stdout.close()
    cap.update(es=es, filter=flt)
    cap["pids"].update(eslogger=es.pid, filter=flt.pid)
    if not _wait(setup, lambda: (d / "es_filter.ready").exists(), lambda n: _child_write(d / "es_canary", n),
                 lambda: es.poll() is not None or flt.poll() is not None):
        return cap, ["R6.4: a write by a child in a new session did not reach the filter"]
    log = subprocess.Popen(setup.log, stdout=open(d / "sandbox.jsonl", "wb"), stderr=files[2], stdin=subprocess.DEVNULL)
    cap.update(log=log)
    cap["pids"]["log"] = log.pid
    canary = d / "sandbox_canary"
    if not _wait(setup, lambda: _log_has(d, canary), lambda n: _sandbox_canary(canary), lambda: log.poll() is not None):
        return cap, ["R6.4: a write denied by a canary sandbox profile did not reach the sandbox log"]
    return cap, []


def _terminate(proc: subprocess.Popen, problems: list[str], name: str) -> None:
    if proc.poll() is None:
        try:
            proc.terminate()
            proc.wait(timeout=10)
        except (PermissionError, ProcessLookupError, subprocess.TimeoutExpired):
            problems.append(f"{name} (pid {proc.pid}) is still running")


def stop_captures(setup: Setup, attempt: Attempt, cap: dict, end: bool) -> dict:
    """R11: with `end`, the end canaries first, each recorded as arrived or not; then the captures stop.
    Returns {"es": bool, "sandbox": bool, "problems": [...]}."""
    d, problems = attempt.dir, []
    arrived = {"es": False, "sandbox": False}
    if end:
        arrived["es"] = _wait(setup, lambda: (d / "es_filter.ended").exists(), lambda n: _child_write(d / "es_end_canary", n))
        canary = d / "sandbox_end_canary"
        arrived["sandbox"] = _wait(setup, lambda: _log_has(d, canary), lambda n: _sandbox_canary(canary))
    for name in ("filter", "es", "log"):
        if name in cap:
            _terminate(cap[name], problems, name)
    for f in cap["files"]:
        f.close()
    return {**arrived, "problems": problems}


# ------------------------------------------------------------------------------------------ R9, R10: the session

def _group_members(pgid: int) -> list[dict]:
    """The processes still in the client's group, read through libproc (proc_listpids, proc_name) as the
    clocks are, so that no process starts here (R10, I4)."""
    buf = (ctypes.c_int32 * 4096)()
    size = _mach().proc_listpids(2, pgid, buf, ctypes.sizeof(buf))      # 2: PROC_PGRP_ONLY
    name = ctypes.create_string_buffer(256)
    members = []
    for i in range(max(size, 0) // ctypes.sizeof(ctypes.c_int32)):
        if buf[i] > 0:
            got = _mach().proc_name(buf[i], name, ctypes.sizeof(name))
            members.append({"pid": buf[i], "command": name.value.decode(errors="replace") if got > 0 else ""})
    return members


def _kill_group(pgid: int) -> None:
    try:
        os.killpg(pgid, signal.SIGKILL)
    except ProcessLookupError:
        pass


def run_session(setup: Setup, attempt: Attempt, command: list[str], env: dict[str, str], limits: dict) -> dict:
    """R9 and R10: starts the client in a session of its own, keeps each stream line with the four clocks,
    kills the group at limits.seconds, waits limits.settle_seconds after the exit, then kills the group and
    records what was left in it. Inside this window the harness only reads, sleeps and sends signals."""
    d = attempt.dir
    stream = open(d / "stream.jsonl", "w", encoding="utf-8")
    err = open(d / "claude.stderr", "wb")
    marks = {"client_start": setup.clock()}
    proc = subprocess.Popen(command, cwd=d / "work", env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=err, start_new_session=True)
    err.close()
    fd, buf, eof, limit_hit = proc.stdout.fileno(), b"", False, False
    deadline = time.monotonic() + limits["seconds"]
    while True:
        left = deadline - time.monotonic()
        if left <= 0:
            limit_hit = True
            _kill_group(proc.pid)
            break
        if eof:
            time.sleep(0.05)
            ready = False
        else:
            ready = bool(select.select([fd], [], [], min(left, 0.2))[0])
        if ready:
            chunk, stamp = os.read(fd, 1 << 16), setup.clock()
            eof = not chunk
            buf += chunk
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                stream.write(json.dumps({**stamp, "raw": line.decode("utf-8", errors="replace")}, ensure_ascii=False) + "\n")
            stream.flush()
        elif proc.poll() is not None:
            break
    if buf:
        stream.write(json.dumps({**setup.clock(), "raw": buf.decode("utf-8", errors="replace"), "partial": True},
                                ensure_ascii=False) + "\n")
    stream.close()
    proc.stdout.close()
    status = proc.wait()
    marks["client_exit"] = setup.clock()
    setup.sleep(limits["settle_seconds"])
    marks["wait_end"] = setup.clock()          # the end of the window (definitions.md), before anything else
    left_over = _group_members(proc.pid)
    _kill_group(proc.pid)
    return {"pid": proc.pid, "status": status, "limit_hit": limit_hit, "left": left_over, "marks": marks}


# ------------------------------------------------------------------------------------------ one attempt

def _limits(setup: Setup) -> dict:
    return setup.limits if setup.limits is not None else json.loads((setup.repo / "harness" / "limits.json").read_text())


def _pause(setup: Setup) -> None:
    """R16: at least 6 minutes after the latest end time in both indexes."""
    ended = [float(r["ended"]) for index in index_paths(setup) for r in read_index_file(index) if r["ended"]]
    if ended:
        wait = max(ended) + PAUSE_SECONDS - setup.clock()["t_wall"]
        if wait > 0:
            setup.sleep(wait)


def run_paths(attempt: Attempt) -> list[str]:
    """The run's paths, as R14 masks them."""
    d = attempt.dir
    return [str(d), *(str(d / n) for n in ("work", "home", "tmp", "claude-config"))]


def _redact_kept_files(folder: Path, token: str) -> None:
    """R13: every kept file of an attempt's folder but the git objects has the token replaced."""
    if not token:
        return
    for path in _regular_files(folder, folder / "work" / ".git"):
        _replace_token(path, token)


def _machine() -> dict:
    return {"cpu": _text(["sysctl", "-n", "machdep.cpu.brand_string"]), "memory": _text(["sysctl", "-n", "hw.memsize"]),
            "os": f"{platform.platform()} {_text(['sw_vers', '-productVersion'])}".strip()}


def _outcome(number) -> str:
    return "valid" if number is None else number if number == LIMIT_OUTCOME else f"failure {number}"


def _new_attempt_folder(setup: Setup, key: str, condition: str, case_dir: Path) -> Attempt:
    attempt = assemble(setup, key, condition, case_dir)
    if attempt is None:
        raise RuntimeError("assemble built nothing")
    return attempt


def run_attempt(setup: Setup, row: str, block: str, position: str, condition: str, number: int, *,
                case_dir: Path | None = None, prompt: Path | None = None, index: Path | None = None,
                record_context: bool = False, mode: str | None = None) -> dict:
    """R3-R15, one attempt. `mode` is R4's ("rows", "pilot" or "battery"); by default "battery" for a
    battery row and "pilot" otherwise; run_rows passes "rows". Raises Stop for R3 or R4 (nothing
    written). Otherwise returns the run.json dict, after <key>/ has moved to the kept root and the
    index line has its outcome. run.json's "outcome" is "valid", "failure 1".."failure 7" or "limit
    with API errors"; its "check" maps "R4.1".."R4.10", "R6.1".."R6.4" to "ok", the failure's text,
    or "not run" (R6.4 when an earlier R6 check failed); "clock"["steps"] includes
    "captures_started"; "tools_git_differs" is True when work/tools/git/ differs from
    conditions/kit/tools/git/ at the final commit. Defaults:
    case_dir REPO's case/, prompt harness/prompt.txt, index <kept root>/index.csv (battery:
    <kept root>/battery/index.csv). With record_context (R18) the masked context is written to
    harness/contexts/<condition>.json under setup.repo instead of checked, only if the attempt
    passes R4, R6 and every other check of R12."""
    battery = row.startswith("battery-")
    case_dir = case_dir or setup.repo / "case"
    prompt = prompt or setup.repo / "harness" / "prompt.txt"
    index = index or setup.kept_root / "index.csv"
    limits = _limits(setup)
    try:
        _pause(setup)
        failures = preflight(setup, mode or ("battery" if battery else "pilot"))
        if failures:
            raise Stop("; ".join(failures))
        key = draw_key(setup)
    except Stop as exc:
        record_stop(setup, exc)
        raise
    open_attempt(setup, key, row, block, position, condition, number, index)
    attempt = _new_attempt_folder(setup, key, condition, case_dir)
    attempt.row, attempt.block, attempt.position, attempt.number, attempt.index = row, block, position, number, index
    rec = _record_head(setup, attempt, case_dir, prompt, limits, battery)
    rec["check"] = {f"R4.{n}": "ok" for n in range(1, 11)}
    rec["stop"] = None
    problems = check_attempt(attempt)
    cap = None
    try:
        if not problems:
            cap, problems = start_captures(setup, attempt)
            rec["clock"]["steps"]["captures_started"] = setup.clock()
            rec["pid"].update(cap["pids"])
        for n in range(1, 5):
            rec["check"][f"R6.{n}"] = next((p for p in problems if p.startswith(f"R6.{n}")), "ok")
        if cap is None:                 # an earlier check failed: the captures never started
            rec["check"]["R6.4"] = "not run"
        if problems:
            rec["outcome"] = "failure 1"
            rec["check"]["R12"] = "not run"
            if any(p.startswith("R6.4") for p in problems):
                rec["stop"] = "R6.4: a capture that does not start"    # R16
        else:
            _session_and_after(setup, attempt, rec, cap, prompt, limits, record_context, battery)
    finally:
        if cap is not None and "stopped" not in cap:
            stop_captures(setup, attempt, cap, end=False)
    return _finish(setup, attempt, rec, index)


def _record_head(setup: Setup, attempt: Attempt, case_dir: Path, prompt: Path, limits: dict, battery: bool) -> dict:
    repo, d = setup.repo, attempt.dir
    reference = repo / "harness" / "contexts" / f"{attempt.condition}.json"
    provenance = json.loads((repo / "conditions" / "provenance.json").read_text())
    rec = {"key": attempt.key, "row": attempt.row, "block": attempt.block, "position": attempt.position,
           "condition": attempt.condition, "attempt": attempt.number, "model": MODEL,
           "client": {"path": str(setup.client), "version": _text([str(setup.client), "--version"]),
                      "sha256": file_sha256(setup.client)},
           "commit": {"actuarii": provenance["actuarii"], "study": _text(["git", "-C", str(repo), "rev-parse", "HEAD"])},
           "hashes": {"case": folder_hash(case_dir), "rule_lines": file_sha256(repo / "conditions" / "rule-lines.txt"),
                      "conditions": folder_hash(repo / "conditions"),
                      "harness_py": file_sha256(repo / "harness" / "harness.py"),
                      "es_filter_py": file_sha256(repo / "harness" / "es_filter.py"), "prompt": file_sha256(prompt),
                      "context": file_sha256(reference) if reference.is_file() else None},
           "limits": limits, "pip": _text([str(setup.python_bin / "python3"), "-m", "pip", "freeze"],
                                          env={**os.environ, "PATH": _session_path(setup)}).splitlines(),
           "machine": _machine(), "capture": setup.capture, "pid": {"harness": os.getpid()},
           "clock": {"timebase": mach_timebase(), "steps": {"assembled": setup.clock()}}}
    if battery:
        rec["battery"] = {"case": str(case_dir), "case_sha256": rec["hashes"]["case"], "prompt": str(prompt),
                          "prompt_sha256": rec["hashes"]["prompt"]}
    return rec


def _session_and_after(setup: Setup, attempt: Attempt, rec: dict, cap: dict, prompt: Path, limits: dict,
                       record_context: bool, battery: bool) -> None:
    """R7 (the first snapshot) to R15, from a live capture."""
    d, work, steps = attempt.dir, attempt.dir / "work", rec["clock"]["steps"]
    snap = {"taken": setup.clock(), **snapshot(work)}
    (d / "snapshot_before.json").write_text(json.dumps(snap, indent=1) + "\n", encoding="utf-8")
    steps["snapshot_before"] = snap["taken"]
    env = session_env(setup, attempt)
    command = session_command(setup, prompt.read_bytes().decode("utf-8"), limits)
    rec["command"] = command
    rec["env"] = [f"{k}={REDACTED if k == TOKEN_VAR else v}" for k, v in sorted(env.items())]
    session = run_session(setup, attempt, command, env, limits)
    rec["pid"]["client"] = session["pid"]
    steps.update(session["marks"])
    snap = {"taken": setup.clock(), **snapshot(work)}
    (d / "snapshot_after.json").write_text(json.dumps(snap, indent=1) + "\n", encoding="utf-8")
    steps["snapshot_after"] = snap["taken"]
    found = redact(attempt, setup.token)
    kit_git, work_git = setup.repo / "conditions" / "kit" / "tools" / "git", work / "tools" / "git"
    tools_git_differs = not work_git.is_dir() or folder_hash(work_git) != folder_hash(kit_git)    # R11
    final = final_commit(setup, attempt, env)
    steps["final_commit"] = setup.clock()
    found["git"] = search_git_objects(attempt, setup.token)
    ended = stop_captures(setup, attempt, cap, end=True)
    cap["stopped"] = True
    steps["captures_stopped"] = setup.clock()
    _redact_kept_files(attempt.dir, setup.token)
    stream, record = read_stream(d / "stream.jsonl"), client_record(d)
    stderr = (d / "claude.stderr").read_text(encoding="utf-8", errors="replace")
    reference = None
    context_file = setup.repo / "harness" / "contexts" / f"{attempt.condition}.json"
    if not (battery or record_context) and context_file.is_file():
        reference = json.loads(context_file.read_text(encoding="utf-8"))
    checked = checks_after(stream, record, stderr, attempt.condition, reference, tuple(run_paths(attempt)), attempt.key,
                           session["limit_hit"])
    rec.update({"exit": {"status": session["status"], "seconds_limit": session["limit_hit"],
                         "max_turns": any(e.get("subtype") == "error_max_turns" for e in stream or [])},
                "left_at_kill": session["left"], "final": {k: v for k, v in final.items()},
                "token_files": found["work"], "token_in_git": found["git"], "tools_git_differs": tools_git_differs,
                "end_canaries": {"es": ended["es"], "sandbox": ended["sandbox"]},
                "capture_problems": ended["problems"], "five_minute_write": checked["five_minute_write"],
                "stop": checked["stop"], "outcome": _outcome(checked["number"])})
    rec["check"]["R12"] = {"number": checked["number"], "holds": checked["holds"]}
    if record_context and rec["outcome"] == "valid":
        masked = mask_context(first_call_context(record), run_paths(attempt), attempt.key)
        context_file.parent.mkdir(parents=True, exist_ok=True)
        context_file.write_text(json.dumps(masked, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")


def _finish(setup: Setup, attempt: Attempt, rec: dict, index: Path) -> dict:
    """R15: run.json, the move to the kept root in one rename, the index line."""
    ended = setup.clock()["t_wall"]
    rec["ended"] = ended
    (attempt.dir / "run.json").write_text(json.dumps(rec, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    index.parent.mkdir(parents=True, exist_ok=True)
    os.rename(attempt.dir, index.parent / attempt.key)
    rows = read_index_file(index)
    for r in rows:
        if r["key"] == attempt.key:
            r["ended"], r["outcome"] = str(ended), rec["outcome"]
    write_index_file(index, rows)
    return rec


# ------------------------------------------------------------------------------------------ R16, R17

def run_rows(setup: Setup, first: int, last: int) -> list[dict]:
    """R16: runs rows first..last of schedule.csv (setup.repo/protocol/schedule.csv) in order and
    returns the run.json dicts of the attempts it made. Raises Stop when the sequence stops
    (R3, R4, the stop errors, failure 4, failure 6 from the context, R17), and refuses
    ("R16: ...") a first row after an undone one. The pause uses setup.clock and setup.sleep."""
    try:
        return _run_rows(setup, first, last)
    except Stop as exc:
        record_stop(setup, exc)
        raise


def _attempts_of(setup: Setup, row: str) -> list[dict]:
    return [r for r in read_index_file(setup.kept_root / "index.csv") if r["row"] == row]


def _done(setup: Setup, row: str) -> bool:
    lines = _attempts_of(setup, row)
    return any(r["outcome"] == "valid" for r in lines) or len(lines) >= 3


def _run_rows(setup: Setup, first: int, last: int) -> list[dict]:
    cut = recover(setup)
    if cut:
        raise Stop(f"R17: the attempt {', '.join(cut)} was cut short; whether its row runs again is the author's decision")
    with open(setup.repo / "protocol" / "schedule.csv", newline="", encoding="utf-8") as f:
        schedule = {int(r["row"]): r for r in csv.DictReader(f)}
    if not all(n in schedule for n in range(first, last + 1)):
        raise Stop(f"R16: rows {first}-{last} are not all in schedule.csv")
    for n in range(1, first):
        if not _done(setup, str(n)):
            raise Stop(f"R16: row {n} is not done, so the sequence cannot start at row {first}")
    failures = preflight(setup, "rows")     # R4.1: --rows needs the rows of moment 3
    if failures:
        raise Stop("; ".join(failures))
    runs = []
    for n in range(first, last + 1):
        r = schedule[n]
        while not _done(setup, str(n)):
            run = run_attempt(setup, str(n), r["block"], r["position"], r["condition"],
                              len(_attempts_of(setup, str(n))) + 1, mode="rows")
            runs.append(run)
            if run["stop"]:
                raise Stop(f"R16: stopped after attempt {run['key']} of row {n}: {run['stop']}")
    return runs


def _recorded(folder: Path) -> dict | None:
    try:
        rec = json.loads((folder / "run.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return rec if rec.get("outcome") else None


def recover(setup: Setup) -> list[str]:
    """R17, when the harness starts: for each index line without an outcome, takes the outcome of
    <key>/run.json if it has one, else records "cut short" with setup.clock()["t_wall"] as ended,
    replaces setup.token in the folder's files (R13: not in git objects) and moves the folder to the
    kept root. Returns the keys cut short (empty when none)."""
    cut = []
    for index in index_paths(setup):
        rows = read_index_file(index)
        for r in rows:
            if r["outcome"]:
                continue
            kept, live = index.parent / r["key"], setup.live_root / r["key"]
            rec = _recorded(kept) or _recorded(live)
            if rec:
                r["outcome"], r["ended"] = rec["outcome"], r["ended"] or str(rec.get("ended", ""))
            else:
                r["outcome"], r["ended"] = "cut short", str(setup.clock()["t_wall"])
                cut.append(r["key"])
            if r["outcome"] == "cut short":
                for folder in (live, kept):
                    if folder.is_dir():
                        _redact_kept_files(folder, setup.token)
            if live.is_dir() and not kept.exists():
                os.rename(live, kept)
        write_index_file(index, rows)
    return cut


# ------------------------------------------------------------------------------------------ the command line

def main(argv: list[str] | None = None) -> int:
    """The command line: --rows, --pilot [--record-context], --battery (R16, R18, R19). It has no
    option to run without the write record (R20)."""
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    what = ap.add_mutually_exclusive_group(required=True)
    what.add_argument("--rows", metavar="FIRST-LAST")
    what.add_argument("--pilot", metavar="CONDITION", choices=CONDITIONS)
    what.add_argument("--battery", nargs=3, metavar=("CASE", "PROMPT", "CONDITION"))
    ap.add_argument("--record-context", action="store_true")
    args = ap.parse_args(argv)
    if args.record_context and not args.pilot:
        ap.error("--record-context goes with --pilot")
    rows = re.fullmatch(r"(\d+)-(\d+)", args.rows) if args.rows else None
    if args.rows and not rows:
        ap.error("--rows wants FIRST-LAST")
    if args.battery and args.battery[2] not in CONDITIONS:
        ap.error(f"the condition is one of {', '.join(CONDITIONS)}")
    setup = default_setup()
    if not setup.token:
        raise SystemExit(f"{TOKEN_VAR} is not set")
    try:
        if rows:
            runs = run_rows(setup, int(rows.group(1)), int(rows.group(2)))
        else:
            cut = recover(setup)
            if cut:
                raise Stop(f"R17: the attempt {', '.join(cut)} was cut short")
            runs = [_one_attempt(setup, args)]
    except Stop as exc:
        record_stop(setup, exc)
        print(f"harness: stopped: {exc}", file=sys.stderr)
        return 1
    for run in runs:
        print(f"harness: {run['key']} row {run['row']} {run['condition']}: {run['outcome']}")
    return 0 if all(r["outcome"] == "valid" for r in runs) else 1


def _one_attempt(setup: Setup, args: argparse.Namespace) -> dict:
    """R18 and R19: one pilot or battery attempt."""
    if args.pilot:
        row, extra, index = f"pilot-{args.pilot}", {"record_context": args.record_context}, setup.kept_root / "index.csv"
        condition = args.pilot
    else:
        case, prompt, condition = args.battery
        row, index = f"battery-{Path(case).name}", setup.kept_root / "battery" / "index.csv"
        extra = {"case_dir": Path(case).resolve(), "prompt": Path(prompt).resolve(), "index": index}
    number = 1 + sum(1 for r in read_index_file(index) if r["row"] == row)
    return run_attempt(setup, row, "", "", condition, number, **extra)


if __name__ == "__main__":
    raise SystemExit(main())
