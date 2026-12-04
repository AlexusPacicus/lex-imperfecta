#!/usr/bin/env python3
"""One blind, isolated review of a record of lex-imperfecta, by Claude Code.

    python3 review/run_review.py --record specs/case.md --phase 1 --model <model> \\
        --claude-bin <full path> --clone esTS=<path> --clone anyTS=<path>
    ... --dry-run    build the package in a temporary folder and print the command; call nothing

Blind, as the blind review of Actuarii (its `blind-review` skill and `blind-reviewer` agent, as
Traianus uses them): the reviewer reads a package and nothing else, built with `git show` from commits, never from a working
copy: `review/PROCEDURE.md`, the record, the frozen protocol at tag `v1.0`, `FIXED.md` and
`DEVIATIONS.md` at the commit under review (`--commit`, by default HEAD), and the upstream files the
record relies on, each from its pinned commit in a local clone. Every other file of the study is
withheld and listed, the author's predictions and the earlier reviews among them. `MANIFEST.json`
gives the commit, the phase, the git facts, and the sha256 and origin of every file. The message is
`review/PROMPT.txt` with the record and the phase filled in; it states no expected result.

Isolated, as the runs of the instrument's proof of concept (`run_poc.py`): one `claude -p` session in
a folder of its own, outside any git repository, with no `CLAUDE.md`, `CLAUDE.local.md`, `AGENTS.md`
or `.claude/` memory in it or above it:
- `pkg/`, the package, is the session's working directory and the only folder it can read;
- `claude-config/` (`CLAUDE_CONFIG_DIR`), `home/` (`HOME`) and `tmp/` (`TMPDIR`) start empty: none of
  the author's settings, memory, plugins, connectors, sessions or login;
- the environment is built from a list of allowed names, not copied; the session authenticates with
  `CLAUDE_CODE_OAUTH_TOKEN`, which is passed on and never written;
- `--restricted --safe-mode --tools Read,Grep,Glob --strict-mcp-config --disable-slash-commands
  --permission-prompts none --no-session-persistence`: no shell, no edit, no web, no subagent, no
  MCP server, no skill, no CLAUDE.md; the file tools confined to `pkg/`; anything that would ask for
  permission is denied.

Controls, each of which can fail:
- the session's `init` event must show exactly the tools Read, Grep and Glob, no MCP server, no
  skill, no command, only built-in plugins and agents, `pkg/` as the only folder, and the model asked
  for. Otherwise the session is stopped there, and the run is marked not blind;
- afterwards, every tool call must be Read, Grep or Glob on a path inside `pkg/`, and every file of
  the package must be unchanged, with none added or removed;
- a session that ends in an error, times out or exits non-zero is marked not completed: no review.

Kept in `<runs>/<id>/`: `prompt.txt`, `stream.jsonl` (the session as it ran), `stderr.txt`,
`response.md` (the review) and `record.json`. Nothing is run twice: an id whose folder exists is an
error. Phase 2 (the code) gets its package when the code exists. Standard library only.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
PROCEDURE = "review/PROCEDURE.md"
PROMPT = "review/PROMPT.txt"
PROTOCOL_TAG = "v1.0"
FROM_TAG = ("protocol/PROTOCOL.md", "protocol/definitions.md")
FROM_COMMIT = ("FIXED.md", "DEVIATIONS.md")
WITHHELD_REASONS = {
    "protocol/PREDICTIONS.md": "the author's predictions of the study's results",
    "REVIEWS.md": "the earlier reviews of the protocol and the answers to them",
    "README.md": "the history of the study and of its reviews",
    PROMPT: "the message of this review, given as the message",
}
DEFAULT_REASON = "not a source of this record"
OTHER_RECORD = "another record"
TOKEN_VAR = "CLAUDE_CODE_OAUTH_TOKEN"
ALLOWED_ENV = ("USER", "LOGNAME", "SHELL", "LANG", "TERM", "__CF_USER_TEXT_ENCODING")
SESSION_PATH = "/usr/bin:/bin:/usr/sbin:/sbin"
TOOLS = ("Read", "Grep", "Glob")
BUILTIN_AGENTS = {"claude", "Explore", "general-purpose", "Plan"}
CONTEXT_FILES = ("CLAUDE.md", "CLAUDE.local.md", "AGENTS.md", ".claude/CLAUDE.md", ".claude/rules")
FLAGS = ["--restricted", "--safe-mode", "--tools", ",".join(TOOLS), "--strict-mcp-config",
         "--disable-slash-commands", "--permission-prompts", "none", "--no-session-persistence"]

# What each record relies on outside the study's repository (each file from a pinned commit of a local
# clone), what the folder cannot hold, and the code it specifies (for the git facts).
RECORDS = {
    "specs/case.md": {
        "upstream": {
            "esTS": ("https://github.com/SergeyShk/esTS", "a17b139503f172917363d99826eb84f7d8acabf0", (
                "LICENSE.txt", "CITATION.cff", "pyproject.toml", "ests/__init__.py", "ests/syllables.py",
                "ests/constants.py", "ests/exceptions.py", "tests/__init__.py", "tests/conftest.py",
                "tests/test_syllables.py", "tests/test_parameters.py", "tests/data/syllables.tsv")),
            "anyTS": ("https://github.com/SergeyShk/anyTS", "13bd94c06cede8fb38023c0bf2fd2b580a8d9fe7", (
                "anyts/exceptions.py", "pyproject.toml")),
        },
        "not_in_package": {
            "esTS at 71d7617 (version 0.12.0)": "section 4 notes that the parts used are unchanged up to "
                                                "0.12.0; that note is provenance and changes no output",
        },
        "code": ("scripts/prepare_case.py", "scripts/split_tests.py"),
    },
}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, check=check)


def rev(repo: Path, spec: str) -> str:
    return git(repo, "rev-parse", "--verify", "--quiet", spec).stdout.decode().strip()


def show(repo: Path, commit: str, path: str) -> bytes:
    spec = f"{commit}:{path}"
    kind = git(repo, "cat-file", "-t", spec, check=False)
    if kind.returncode != 0 or kind.stdout.decode().strip() != "blob":
        sys.exit(f"{path} is not a file at {commit} in {repo}")
    return git(repo, "show", spec).stdout


def first_commit(repo: Path, commit: str, path: str) -> str | None:
    out = git(repo, "log", "--diff-filter=A", "--format=%H %cI", commit, "--", path).stdout.decode().split("\n")
    lines = [line for line in out if line.strip()]
    return lines[-1] if lines else None


def git_facts(record: str, commit: str, code: tuple[str, ...]) -> dict:
    tag_commit = rev(REPO, f"{PROTOCOL_TAG}^{{commit}}")
    work = REPO / record
    return {
        "commit": commit,
        "commit_date": git(REPO, "show", "-s", "--format=%cI", commit).stdout.decode().strip(),
        "record": record,
        "record_first_committed": first_commit(REPO, commit, record),
        "record_last_changed": git(REPO, "log", "-1", "--format=%H %cI", commit, "--", record).stdout.decode().strip(),
        "record_in_working_copy_equals_commit": work.is_file() and work.read_bytes() == show(REPO, commit, record),
        "protocol_tag": PROTOCOL_TAG,
        "protocol_tag_commit": tag_commit,
        "protocol_unchanged_since_tag": git(REPO, "diff", "--quiet", tag_commit, commit, "--", "protocol/",
                                            check=False).returncode == 0,
        "code": {path: {"exists_at_commit": git(REPO, "cat-file", "-e", f"{commit}:{path}", check=False).returncode == 0,
                        "first_committed": first_commit(REPO, commit, path)} for path in code},
    }


def build_package(pkg: Path, record: str, phase: int, commit: str, clones: dict[str, Path]) -> dict:
    spec = RECORDS[record]
    files: dict[str, bytes] = {}
    origin: dict[str, str] = {}
    tag_commit = rev(REPO, f"{PROTOCOL_TAG}^{{commit}}")
    if not tag_commit:
        sys.exit(f"tag {PROTOCOL_TAG} not found in {REPO}")

    def put(dest: str, data: bytes, source: str) -> None:
        files[dest] = data
        origin[dest] = source

    put("PROCEDURE.md", show(REPO, commit, PROCEDURE), f"lex-imperfecta@{commit}:{PROCEDURE}")
    put(record, show(REPO, commit, record), f"lex-imperfecta@{commit}:{record}")
    for path in FROM_TAG:
        put(path, show(REPO, tag_commit, path), f"lex-imperfecta@{PROTOCOL_TAG} ({tag_commit}):{path}")
    for path in FROM_COMMIT:
        put(path, show(REPO, commit, path), f"lex-imperfecta@{commit}:{path}")
    upstream = {}
    for name, (url, pin, paths) in spec["upstream"].items():
        clone = clones.get(name)
        if clone is None:
            sys.exit(f"{record} relies on {name}: give its local clone with --clone {name}=<path>")
        if git(clone, "cat-file", "-e", f"{pin}^{{commit}}", check=False).returncode != 0:
            sys.exit(f"{clone} does not hold {name} commit {pin}")
        upstream[name] = {"repository": url, "commit": pin}
        for path in paths:
            put(f"upstream/{name}/{path}", show(clone, pin, path), f"{url}@{pin}:{path}")

    included = {PROCEDURE, record, *FROM_TAG, *FROM_COMMIT}
    tree = git(REPO, "ls-tree", "-r", "--name-only", commit).stdout.decode().splitlines()
    withheld = {}
    for path in tree:
        if path in included:
            continue
        reason = WITHHELD_REASONS.get(path, OTHER_RECORD if path.startswith("specs/") else DEFAULT_REASON)
        withheld[path] = reason
    manifest = {
        "study": "lex-imperfecta (https://github.com/AlexusPacicus/lex-imperfecta)",
        "record": record,
        "phase": phase,
        "git_facts": git_facts(record, commit, spec["code"]),
        "upstream": upstream,
        "files": {path: {"sha256": sha(files[path]), "origin": origin[path]} for path in sorted(files)},
        "withheld": withheld,
        "not_in_package": spec["not_in_package"],
    }
    files["MANIFEST.json"] = (json.dumps(manifest, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    for path, data in files.items():
        target = pkg / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    return manifest


def snapshot(folder: Path) -> dict[str, str]:
    return {p.relative_to(folder).as_posix(): sha(p.read_bytes()) for p in sorted(folder.rglob("*")) if p.is_file()}


def refuse_context(folder: Path) -> None:
    """The client loads memory files from its folder and every folder above it; none may exist."""
    for place in (folder, *folder.parents):
        if (place / ".git").exists():
            sys.exit(f"{folder} is inside a git repository ({place}): the client would take it for its project")
        for name in CONTEXT_FILES:
            if (place / name).exists():
                sys.exit(f"{place / name} exists: the client would load it as memory; choose another --runs-dir")


def inside(pkg: Path, value: str) -> bool:
    path = Path(value)
    path = path if path.is_absolute() else pkg / path
    return path.resolve().is_relative_to(pkg)


def static_prefix(pattern: str) -> str:
    parts = []
    for part in Path(pattern).parts:
        if set(part) & set("*?[{"):
            break
        parts.append(part)
    return str(Path(*parts)) if parts else "."


def check_init(event: dict, pkg: Path, model: str) -> list[str]:
    problems = []
    if sorted(event.get("tools") or []) != sorted(TOOLS):
        problems.append(f"tools are {event.get('tools')}, not exactly {list(TOOLS)}")
    for key in ("mcp_servers", "skills", "slash_commands", "additional_directories"):
        if event.get(key):
            problems.append(f"{key} is not empty: {event.get(key)}")
    extra_agents = sorted(set(event.get("agents") or []) - BUILTIN_AGENTS)
    if extra_agents:
        problems.append(f"agents beyond the built-in ones: {extra_agents}")
    plugins = [p for p in event.get("plugins") or [] if p.get("path") != "builtin"]
    if plugins:
        problems.append(f"plugins that are not built in: {plugins}")
    if Path(event.get("cwd") or "/").resolve() != pkg:
        problems.append(f"cwd is {event.get('cwd')}, not the package")
    if event.get("model") != model:
        problems.append(f"model is {event.get('model')}, not {model}")
    return problems


def tool_calls(events: list[dict]) -> list[dict]:
    calls = []
    for event in events:
        if event.get("type") != "assistant":
            continue
        for block in (event.get("message") or {}).get("content") or []:
            if isinstance(block, dict) and block.get("type") == "tool_use":
                calls.append({"name": block.get("name"), "input": block.get("input") or {}})
    return calls


def check_calls(calls: list[dict], pkg: Path) -> list[str]:
    problems = []
    for call in calls:
        name, given = call["name"], call["input"]
        if name not in TOOLS:
            problems.append(f"tool {name} was called")
            continue
        paths = [given[key] for key in ("file_path", "path") if isinstance(given.get(key), str)]
        if name == "Glob" and isinstance(given.get("pattern"), str):
            base = given.get("path") if isinstance(given.get("path"), str) else str(pkg)
            paths.append(str(Path(base) / static_prefix(given["pattern"])))
        for key in ("pattern", "glob") if name == "Glob" else ("glob",):
            if isinstance(given.get(key), str) and ".." in Path(given[key]).parts:
                problems.append(f"{name} {key} climbs out with '..': {given[key]}")
        for value in paths:
            if not inside(pkg, value):
                problems.append(f"{name} reached outside the package: {value}")
    return problems


def run_session(cmd: list[str], pkg: Path, env: dict, session: Path, model: str, token: str,
                timeout: int) -> dict:
    out_path, err_path = session / "stream.jsonl", session / "stderr.txt"
    secret = token.encode()
    events: list[dict] = []
    state = {"timed_out": False, "stopped_at_init": False, "init": None, "init_problems": None}
    with open(err_path, "wb") as err:
        proc = subprocess.Popen(cmd, cwd=pkg, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=err, start_new_session=True)

        def stop() -> None:
            for sig in (signal.SIGTERM, signal.SIGKILL):
                try:
                    os.killpg(proc.pid, sig)
                except ProcessLookupError:
                    return
                try:
                    proc.wait(timeout=5)
                    return
                except subprocess.TimeoutExpired:
                    continue

        def on_timeout() -> None:
            state["timed_out"] = True
            stop()

        timer = threading.Timer(timeout, on_timeout)
        timer.start()
        try:
            with open(out_path, "wb") as out:
                for raw in proc.stdout:
                    line = raw.replace(secret, b"<redacted>") if secret else raw
                    out.write(line)
                    out.flush()
                    try:
                        event = json.loads(line)
                    except ValueError:
                        continue
                    events.append(event)
                    if event.get("type") == "system" and event.get("subtype") == "init" and state["init"] is None:
                        state["init"] = event
                        state["init_problems"] = check_init(event, pkg, model)
                        if state["init_problems"]:
                            state["stopped_at_init"] = True
                            stop()
                            break
            proc.wait()
        finally:
            timer.cancel()
    stderr = err_path.read_bytes()
    if secret and secret in stderr:
        err_path.write_bytes(stderr.replace(secret, b"<redacted>"))
    state["exit"] = proc.returncode
    state["events"] = events
    return state


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--record", required=True, choices=sorted(RECORDS))
    ap.add_argument("--phase", required=True, type=int, choices=(1, 2))
    ap.add_argument("--model", required=True, help="the model's full name, as the client reports it")
    ap.add_argument("--effort", required=True, choices=("low", "medium", "high", "xhigh", "max"),
                    help="always given, so that the record says which effort the review ran at")
    ap.add_argument("--claude-bin", required=True, help="full path of the Claude Code binary")
    ap.add_argument("--clone", action="append", default=[], metavar="NAME=PATH",
                    help="a local clone of an upstream repository the record relies on")
    ap.add_argument("--commit", default="HEAD")
    ap.add_argument("--id", help="review id; by default the record, the phase, the model and the date")
    ap.add_argument("--runs-dir", default=str(REPO.parent / "lex-imperfecta-review" / "runs"))
    ap.add_argument("--timeout", type=int, default=3600, help="seconds")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)

    if a.phase == 2:
        sys.exit("phase 2 reviews the code: its package is written when the code exists")
    clones = {}
    for item in a.clone:
        name, sep, path = item.partition("=")
        if not sep:
            sys.exit(f"--clone takes NAME=PATH, got {item}")
        clones[name] = Path(path).expanduser().resolve()
    commit = rev(REPO, f"{a.commit}^{{commit}}")
    if not commit:
        sys.exit(f"{a.commit} is not a commit of {REPO}")
    token = os.environ.get(TOKEN_VAR, "")
    if not token and not a.dry_run:
        sys.exit(f"{TOKEN_VAR} is not set: create a token with `<claude-bin> setup-token` and export it "
                 "in this terminal; it is passed to the session and never written")

    stem = Path(a.record).stem
    review_id = a.id or f"{stem}-phase{a.phase}-{a.model}-{dt.date.today():%Y-%m-%d}"
    if a.dry_run:
        session = Path(tempfile.mkdtemp(prefix=f"{review_id}-dry-")).resolve()
    else:
        runs = Path(a.runs_dir).expanduser().resolve()
        refuse_context(runs)
        runs.mkdir(parents=True, exist_ok=True)
        session = runs / review_id
        if session.exists():
            sys.exit(f"{session} exists: a review is never run twice; give another --id")
        session.mkdir()
    pkg, cfg, home, tmp = (session / name for name in ("pkg", "claude-config", "home", "tmp"))
    for folder in (pkg, cfg, home, tmp):
        folder.mkdir()
    pkg = pkg.resolve()
    refuse_context(pkg)

    try:
        manifest = build_package(pkg, a.record, a.phase, commit, clones)
    except SystemExit:
        shutil.rmtree(session)  # nothing ran: the id stays free
        raise
    before = snapshot(pkg)
    prompt = show(REPO, commit, PROMPT).decode("utf-8").strip()
    prompt = prompt.replace("{record}", a.record).replace("{phase}", str(a.phase))
    (session / "prompt.txt").write_text(prompt + "\n", encoding="utf-8")
    (cfg / ".claude.json").write_text(json.dumps({
        "hasCompletedOnboarding": True,
        "projects": {str(pkg): {"hasTrustDialogAccepted": True}},
    }, indent=2) + "\n", encoding="utf-8")

    cmd = [a.claude_bin, "-p", prompt, "--output-format", "stream-json", "--verbose", "--model", a.model,
           "--effort", a.effort, *FLAGS]
    env = {k: v for k, v in os.environ.items() if k in ALLOWED_ENV or k.startswith("LC_")}
    env.update(HOME=str(home), TMPDIR=str(tmp), PWD=str(pkg), PATH=SESSION_PATH, CLAUDE_CONFIG_DIR=str(cfg),
               DISABLE_AUTOUPDATER="1")
    if token:
        env[TOKEN_VAR] = token

    if a.dry_run:
        print(f"package (dry run): {pkg}")
        for path, digest in sorted(before.items()):
            print(f"  {digest[:12]}  {path}")
        print(f"withheld: {len(manifest['withheld'])} files; not in package: {list(manifest['not_in_package'])}")
        print(f"git facts: {json.dumps(manifest['git_facts'], indent=2)}")
        print("command:", " ".join(repr(c) if (" " in c or not c) else c for c in cmd))
        return 0

    version = subprocess.run([a.claude_bin, "--version"], capture_output=True, text=True,
                             env={"PATH": SESSION_PATH, "HOME": str(home)}).stdout.strip()
    started = now()
    state = run_session(cmd, pkg, env, session, a.model, token, a.timeout)
    ended = now()

    events = state.pop("events")
    calls = tool_calls(events)
    call_problems = check_calls(calls, pkg)
    after = snapshot(pkg)
    changed = sorted(p for p in before if p in after and after[p] != before[p])
    added, removed = sorted(set(after) - set(before)), sorted(set(before) - set(after))
    result = next((e for e in reversed(events) if e.get("type") == "result"), {})
    text = result.get("result") if isinstance(result.get("result"), str) else ""
    (session / "response.md").write_text(text, encoding="utf-8")
    init = state["init"] or {}
    problems = ([] if state["init"] else ["no init event"]) + (state["init_problems"] or []) + call_problems
    problems += [f"package file changed: {p}" for p in changed] + [f"file added to the package: {p}" for p in added]
    problems += [f"package file removed: {p}" for p in removed]
    # A run that did not finish is no review, whatever its blindness.
    failures = [f"timed out after {a.timeout} s"] if state["timed_out"] else []
    if not result:
        failures.append("no result event")
    elif result.get("is_error"):
        failures.append(f"the session ended in error ({result.get('terminal_reason')}): {text[:200]}")
    if state["exit"] != 0:
        failures.append(f"the client exited with {state['exit']}")
    record = {
        "id": review_id, "record": a.record, "phase": a.phase, "model": a.model, "effort": a.effort,
        "claude_bin": a.claude_bin, "claude_version": version, "flags": FLAGS, "commit": commit,
        "git_facts": manifest["git_facts"], "upstream": manifest["upstream"], "started": started, "ended": ended,
        "exit": state["exit"], "timed_out": state["timed_out"], "stopped_at_init": state["stopped_at_init"],
        "init": {k: init.get(k) for k in ("cwd", "tools", "mcp_servers", "skills", "slash_commands", "agents",
                                          "plugins", "model", "permissionMode", "apiKeySource",
                                          "claude_code_version", "additional_directories")},
        "tool_calls": {name: sum(1 for c in calls if c["name"] == name) for name in sorted({c["name"] for c in calls})},
        "permission_denials": result.get("permission_denials"),
        "result": {k: result.get(k) for k in ("subtype", "is_error", "num_turns", "duration_ms", "total_cost_usd",
                                              "terminal_reason", "usage", "modelUsage")},
        "package_unchanged": not (changed or added or removed),
        "problems": problems, "blind": not problems, "failures": failures, "completed": not failures,
        "inputs_sha256": before, "prompt_sha256": sha(prompt.encode("utf-8")),
        "response_sha256": sha(text.encode("utf-8")),
        "stream_sha256": sha((session / "stream.jsonl").read_bytes()),
        "env_names": sorted(env), "env_dropped": sorted(k for k in os.environ if k not in env),
        TOKEN_VAR: "set, not recorded",
        "tmp_files_after": sorted(p.relative_to(tmp).as_posix() for p in tmp.rglob("*") if p.is_file()),
    }
    (session / "record.json").write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"completed: {record['completed']}; blind: {record['blind']}; review in {session / 'response.md'}")
    for line in failures + problems:
        print(f"  {line}")
    return 0 if record["blind"] and record["completed"] and text else 1


if __name__ == "__main__":
    sys.exit(main())
