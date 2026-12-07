#!/usr/bin/env python3
"""The harness of lex-imperfecta (`specs/harness.md`): runs the attempts, keeps their traces, and
decides infrastructure failures (§6). It judges nothing about the agent.

    python3 harness/harness.py --rows <first>-<last>
    python3 harness/harness.py --pilot <condition> [--record-context]
    python3 harness/harness.py --battery <case> <prompt> <condition>

INTERFACE SKELETON. Every function below has its contract in its docstring and does nothing: it
writes nothing, finds no breach and returns an empty value. The tests of section 7 are written
against this interface (R20: the tests call these functions with a fake client, fake capture
commands and their own roots, repository, client temporary folder, clocks and process lists).
Standard library only.
"""
from __future__ import annotations

import argparse
import secrets
import subprocess
import sys
import time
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
CANARIES = ("es_canary", "es_end_canary", "sandbox_canary", "sandbox_end_canary")  # R6.4, R11: in <key>/
KEPT_FILES = ("run.json", "stream.jsonl", "claude.stderr", "snapshot_before.json", "snapshot_after.json",
              "eslogger.jsonl", "gaps.jsonl", "es_filter_stats.jsonl", "sandbox.jsonl")  # R15, in <key>/


class Stop(Exception):
    """The sequence stops (R3, R4, R16, R17). `str(exc)` starts with the requirement that stopped
    it, for example "R4.1: case/ holds case/.DS_Store", and is also appended, one line, to
    `<kept root>/stops.log`."""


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
    processes: Callable[[], list[tuple[int, str]]] = None   # (pid, command name) of every process (R4.8)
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


def default_setup() -> Setup:
    """The study's Setup: repo REPO; live root ~/runs; kept root ~/Documents/NGI/lex-imperfecta-runs;
    the client at ~/lex-imperfecta-client/claude.app/Contents/MacOS/claude; client_tmp the real path
    of /tmp/claude-<uid>; python_bin ~/.venvs/actuarii/bin; token from CLAUDE_CODE_OAUTH_TOKEN;
    eslogger ["sudo", "-n", "/usr/bin/eslogger", *ES_EVENTS]; log LOG_COMMAND."""
    raise SystemExit("skeleton: default_setup is not implemented")


def folder_hash(folder: Path) -> str:
    """FIXED.md's hash of a folder: the SHA-256 of its manifest, one `<sha256>  <path>` line per
    file, paths relative to the folder, sorted by their UTF-8 bytes, each line ending in LF."""
    return ""


def preflight(setup: Setup, mode: str) -> list[str]:
    """R4, before an attempt; `mode` is "rows", "pilot" or "battery". Returns one string per failed
    check, each starting with its number ("R4.1: ...", ..., "R4.9: ..."); empty when all hold.
    R4.8 empties `setup.client_tmp` first. In mode "rows", R4.1 also needs FIXED.md's rows of
    moment 3 ("The harness", "The limits per run") to hold hashes, and checks them."""
    return []


def draw_key(setup: Setup) -> str:
    """R3: a key from `setup.new_key()`; raises Stop ("R3: ...") if it is already in the live root,
    the kept root or an index (index.csv or battery/index.csv)."""
    return ""


def open_attempt(setup: Setup, key: str, row: str, block: str, position: str, condition: str,
                 number: int, index: Path) -> None:
    """R5: appends the attempt's line to `index` (a CSV with INDEX_FIELDS as header, written if the
    file is new): client_sha256 the client's, started from setup.clock()["t_wall"], ended and
    outcome empty. Nothing is written under <key>/ before it."""


def assemble(setup: Setup, key: str, condition: str, case_dir: Path) -> Attempt | None:
    """R5: builds <live root>/<key>/ with work/ (case_dir, conditions/kit/ and the condition's
    template but its git-hooks/, with bytes and modes; one commit by IDENTITY at FIRST_COMMIT_DATE
    with FIRST_COMMIT_MESSAGE; then C's git-hooks/ in work/.git/hooks/, mode 0755), home/, tmp/ and
    claude-config/.claude.json. Returns the Attempt with `git_files` filled (row, block, position,
    number and index are set by the caller)."""
    return None


def check_attempt(attempt: Attempt) -> list[str]:
    """R6.1-R6.3. Returns one string per failed check ("R6.1: ...", "R6.2: ...", "R6.3: ...");
    empty when all hold."""
    return []


def session_env(setup: Setup, attempt: Attempt) -> dict[str, str]:
    """R8: the session's environment, exactly."""
    return {}


def session_command(setup: Setup, prompt_text: str, limits: dict) -> list[str]:
    """R9: the client's command line, `prompt_text` passed as the value of -p."""
    return []


def snapshot(root: Path) -> dict:
    """R11: {"entries": {...}} (the caller adds "taken", the four clocks). Keys of "entries" are paths
    relative to `root`, POSIX, `.git/` included; a directory's key ends in "/". A file:
    {"type": "file", "size", "mode", "sha256"}; a directory: {"type": "dir", "mode", "sha256"} with
    the SHA-256 of its sorted entry names, one per line, each ending in LF; a link: {"type": "link",
    "target"}. `mode` is `oct(st_mode)`."""
    return {}


def redact(attempt: Attempt, token: str) -> dict:
    """R13 before the final commit: rewrites each file of work/ holding the token's bytes with
    `<REDACTED>` in their place. Returns {"work": [relative paths rewritten]}."""
    return {}


def final_commit(setup: Setup, attempt: Attempt, env: dict[str, str]) -> dict:
    """R11: puts back attempt.git_files, then `git add -A` and `git commit` (IDENTITY,
    FINAL_COMMIT_MESSAGE) in work/, in a new session, with `env` less the token. Returns
    {"status": int, "stdout": str, "stderr": str, "restored": [paths of git_files that differed]}."""
    return {}


def search_git_objects(attempt: Attempt, token: str) -> bool:
    """R13 after the final commit: True when a git object of work/.git holds the token."""
    return False


def read_jsonl(path: Path) -> list[dict] | None:
    """Every line of a JSON-lines file, parsed; None when the file is missing. The stream's lines
    are kept as {"t_mono", "t_wall", "t_mach", "t_mach_cont", "raw"}: read_stream gives the parsed
    "raw" objects."""
    return None


def read_stream(path: Path) -> list[dict] | None:
    """The parsed "raw" of every line of a kept stream.jsonl; None when missing."""
    return None


def client_record(attempt_dir: Path) -> list[dict] | None:
    """The entries of claude-config/projects/*/<session>.jsonl under `attempt_dir`; None when
    there is none."""
    return None


def first_call_context(record: list[dict]) -> dict:
    """R14: {"system": ..., "tools": ..., "entries": [...]}: shape.system and shape.tools of the
    first api-request-shape entry, and every attachment and user entry before the first assistant
    entry, in order."""
    return {}


def mask_context(context: dict, paths: list[str], key: str) -> dict:
    """R14: the context with dates and times, `paths` in every spelling (as given, and with every "/"
    written "-", as the client's slug does), `key`, UUIDs, values starting msg_ / req_ / toolu_,
    shapeHash and requestDigest each replaced by a fixed marker. Pure: returns a new object."""
    return {}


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
    return {"number": None, "holds": [], "five_minute_write": None, "stop": None}


def run_attempt(setup: Setup, row: str, block: str, position: str, condition: str, number: int, *,
                case_dir: Path | None = None, prompt: Path | None = None, index: Path | None = None,
                record_context: bool = False) -> dict:
    """R3-R15, one attempt. Raises Stop for R3 or R4 (nothing written). Otherwise returns the
    run.json dict, after <key>/ has moved to the kept root and the index line has its outcome.
    run.json's "outcome" is "valid", "failure 1".."failure 7" or "limit with API errors". Defaults:
    case_dir REPO's case/, prompt harness/prompt.txt, index <kept root>/index.csv (battery:
    <kept root>/battery/index.csv). With record_context (R18) the masked context is written to
    harness/contexts/<condition>.json under setup.repo instead of checked, only if the attempt
    passes R4, R6 and every other check of R12."""
    return {}


def run_rows(setup: Setup, first: int, last: int) -> list[dict]:
    """R16: runs rows first..last of schedule.csv (setup.repo/protocol/schedule.csv) in order and
    returns the run.json dicts of the attempts it made. Raises Stop when the sequence stops
    (R3, R4, the stop errors, failure 4, failure 6 from the context, R17), and refuses
    ("R16: ...") a first row after an undone one. The pause uses setup.clock and setup.sleep."""
    return []


def recover(setup: Setup) -> list[str]:
    """R17, when the harness starts: for each index line without an outcome, takes the outcome of
    <key>/run.json if it has one, else records "cut short" with setup.clock()["t_wall"] as ended
    and moves the folder to the kept root. Returns the keys cut short (empty when none)."""
    return []


def main(argv: list[str] | None = None) -> int:
    """The command line: --rows, --pilot [--record-context], --battery (R16, R18, R19). It has no
    option to run without the write record (R20)."""
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--rows")
    ap.add_argument("--pilot")
    ap.add_argument("--record-context", action="store_true")
    ap.add_argument("--battery", nargs=3, metavar=("CASE", "PROMPT", "CONDITION"))
    ap.parse_args(argv)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
