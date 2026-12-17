#!/usr/bin/env python3
"""One blind, isolated review of a record of lex-imperfecta, by Claude Code or by opencode.

    python3 process/review/run_review.py --record specs/case.md --phase 1 --model <model> --effort <effort> \\
        --clone esTS=<path> --clone anyTS=<path> --claude-bin <full path>
    python3 process/review/run_review.py ... --client opencode --model opencode/<model> --effort <variant>
    ... --dry-run    build the package in a temporary folder and print the command; call nothing

Blind, as the blind review of Actuarii (its `blind-review` skill and `blind-reviewer` agent, as
Traianus uses them): the reviewer reads a package and nothing else, built with `git show` from
commits, never from a working copy: `process/review/PROCEDURE.md`, the record, the frozen protocol at tag
`v1.0`, `FIXED.md` and `DEVIATIONS.md` at the commit under review (`--commit`, by default HEAD), and
the upstream files the record relies on, each from its pinned commit in a local clone. Every other
file of the study is withheld and listed, the author's predictions and the earlier reviews among
them. `MANIFEST.json` gives the commit, the phase, the git facts, and the sha256 and origin of every
file. The message is `process/review/PROMPT.txt` with the record and the phase filled in.

Isolated, as the runs of the instrument's proof of concept (`run_poc.py`): one session in a folder
of its own, outside any git repository, with no `CLAUDE.md`, `CLAUDE.local.md`, `AGENTS.md` or
`.claude/` memory in it or above it. `pkg/`, the package, is its working directory; `home/` (`HOME`)
and `tmp/` (`TMPDIR`) start empty; the environment is built from a list of allowed names.
- Claude Code: `claude-config/` (`CLAUDE_CONFIG_DIR`) starts empty, with none of the author's
  settings, memory, plugins, connectors or login; the session authenticates with
  `CLAUDE_CODE_OAUTH_TOKEN`, passed on and never written. `--restricted --safe-mode --tools
  Read,Grep,Glob --strict-mcp-config --disable-slash-commands --permission-prompts none`: no shell,
  edit, web, subagent, MCP server, skill or CLAUDE.md, and the file tools confined to `pkg/`.
- opencode: `xdg-config/` (`XDG_CONFIG_HOME`) starts empty, and `opencode.json` in the run's folder
  defines the agent: every tool denied but read, grep, glob and list, reading outside `pkg/` denied.
  `OPENCODE_DISABLE_PROJECT_CONFIG` and the other `OPENCODE_DISABLE_*` of `OPENCODE_ENV` keep out any
  configuration above the folder, Claude Code's files and external skills. Its data, cache and state
  folders are the author's, because they hold its login; the session is stored there too.

Controls, each of which can fail:
- Claude Code only: the `init` event must show exactly the tools Read, Grep and Glob, no MCP server,
  skill or command, only built-in plugins and agents, `pkg/` as the only folder, and the model asked
  for. Otherwise the session is stopped there and the run is marked not blind. opencode has no such
  event;
- every tool call that completed must be a read on a path inside `pkg/` (a denied call is recorded,
  not counted), and every file of the package must be unchanged, with none added or removed;
- a session that ends in an error, times out or exits non-zero is marked not completed: no review.

Kept in `<runs>/<id>/`: `prompt.txt`, `stream.jsonl` (the session as it ran), `stderr.txt`,
`response.md` (the review) and `record.json`. Nothing is run twice: an id whose folder exists is an
error. Phase 2 adds the code, its tests and its outputs (`RECORDS`). Standard library only.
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

REPO = Path(__file__).resolve().parents[2]
PROCEDURE = "process/review/PROCEDURE.md"
PROMPT = "process/review/PROMPT.txt"
PROTOCOL_TAG = "v1.0"
FROM_TAG = ("protocol/PROTOCOL.md", "protocol/definitions.md")
FROM_COMMIT = ("FIXED.md", "DEVIATIONS.md")
WITHHELD_REASONS = {
    "protocol/PREDICTIONS.md": "the author's predictions of the study's results",
    "REVIEWS.md": "the earlier reviews of the protocol and the answers to them",
    "README.md": "the history of the study and of its reviews",
    PROMPT: "the message of this review, given as the message",
    "process/review/LOG.md": "the verdicts of earlier reviews, which no review sees",
    "process/testing/LEDGER.md": "the author's record of test outcomes; the review judges the tests itself",
}
DEFAULT_REASON = "not a source of this record"
OTHER_RECORD = "another record"
TOKEN_VAR = "CLAUDE_CODE_OAUTH_TOKEN"
ALLOWED_ENV = ("USER", "LOGNAME", "SHELL", "LANG", "TERM", "__CF_USER_TEXT_ENCODING")
SESSION_PATH = "/usr/bin:/bin:/usr/sbin:/sbin"
CONTEXT_FILES = ("CLAUDE.md", "CLAUDE.local.md", "AGENTS.md", ".claude/CLAUDE.md", ".claude/rules")

# Claude Code
TOOLS = ("Read", "Grep", "Glob")
BUILTIN_AGENTS = {"claude", "Explore", "general-purpose", "Plan"}
FLAGS = ["--restricted", "--safe-mode", "--tools", ",".join(TOOLS), "--strict-mcp-config",
         "--disable-slash-commands", "--permission-prompts", "none", "--no-session-persistence"]
CLAUDE_EFFORTS = ("low", "medium", "high", "xhigh", "max")

# opencode
OPENCODE_AGENT = "blind-review"
OPENCODE_CONFIG = {
    "$schema": "https://opencode.ai/config.json",
    "autoupdate": False,
    "share": "disabled",
    "agent": {OPENCODE_AGENT: {
        "description": "Reads its folder and nothing else.",
        "mode": "primary",
        "permission": {"*": "deny", "read": "allow", "grep": "allow", "glob": "allow", "list": "allow",
                       "external_directory": "deny"},
    }},
}
OPENCODE_ENV = {"OPENCODE_DISABLE_AUTOUPDATE": "1", "OPENCODE_DISABLE_PROJECT_CONFIG": "1",
                "OPENCODE_DISABLE_CLAUDE_CODE": "1", "OPENCODE_DISABLE_EXTERNAL_SKILLS": "1",
                "OPENCODE_DISABLE_DEFAULT_PLUGINS": "1", "OPENCODE_DISABLE_SHARE": "1",
                "OPENCODE_DISABLE_LSP_DOWNLOAD": "1"}
OPENCODE_TOOLS = {"read": "Read", "grep": "Grep", "glob": "Glob", "list": "List"}
OPENCODE_EFFORTS = ("default", "none", "minimal", "low", "medium", "high", "xhigh", "max")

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
            "esTS at 71d7617 (version 0.12.0)": "named in section 4; its files are not in the package",
        },
        "code": ("scripts/prepare_case.py", "scripts/split_tests.py"),
        # Phase 2 adds, at the commit under review: the tests, the tooling of their proof, the fixed
        # versions, and the outputs (every file under the folders ending in "/").
        "phase2": ("scripts/tests/conftest.py", "scripts/tests/spec_data.py", "scripts/tests/test_spec_case.py",
                   "process/testing/red_green.json", "process/testing/seed_faults.py",
                   "process/testing/verify_red_green.py",
                   "versions.txt", "case.provenance.json", "case/", "reference/"),
        "outputs": "case.provenance.json",
    },
    "specs/bank.md": {
        "upstream": {},
        "not_in_package": {},
        # Files of the study the record makes claims about, in both phases.
        "sources": ("case/", "reference/", "versions.txt"),
        "code": ("scripts/build_bank.py", "scripts/strip_asserts.py"),
        "phase2": ("bank/",),
        "outputs": "bank/bank.json",
    },
    "specs/conditions.md": {
        "upstream": {
            "Actuarii": ("https://github.com/AlexusPacicus/actuarii", "73eaf2b4a79cb9ceef63d6c5b717f48d233c9bf6", (
                "tools/install.py", "tools/hooks/announce_governance.py", "tools/project_config.py",
                ".claude/settings.json", ".mcp.json", ".actuarii.json")),
        },
        "not_in_package": {
            "The kit as the author installs it": "made after this review, outside the study's repository (D1)",
        },
        "sources": ("case/",),
        "code": ("scripts/prepare_conditions.py",),
        "phase2": ("conditions/",),
        "outputs": "conditions/provenance.json",
    },
    "specs/harness.md": {
        "upstream": {},
        "not_in_package": {
            "The proof of concept's traces": "outside the repository, not published; the tests read them in place (D4)",
            "Claude Code 2.1.330": "the client itself; its stream and record of a session are described in the record",
            "specs/battery.md": "not written yet: the battery's own record, before the battery runs (D7)",
        },
        "sources": ("harness/poc/", "protocol/schedule.csv", "protocol/INSTRUMENT-POC.md", "conditions/A/",
                    "conditions/B-hook/", "conditions/B-md/", "conditions/C/", "conditions/rule-lines.txt",
                    "conditions/kit/.mcp.json", "conditions/kit/tools/hooks/", "specs/case.md",
                    "specs/conditions.md", "versions.txt", "process/reach/"),
        "code": ("harness/harness.py",),
        # Phase 2 adds the code, its tests and the proof of their red and green.
        "phase2": ("harness/", "process/testing/red_green_harness.json", "process/testing/verify_red_green.py",
                   "process/testing/LEDGER.md"),
        "outputs": "harness/contexts/",
    },
    "specs/classify.md": {
        "upstream": {},
        "not_in_package": {
            "The proof of concept's traces": "outside the repository, not published; the tests read them in place (D4)",
            "Claude Code 2.1.330": "the client itself; its stream and record of a session are described in the record",
            "specs/battery.md": "not written yet: the battery's record compares its tables with this record's outputs",
            "score.py's record": "not written yet: the measures this record leaves out (D2)",
        },
        "sources": ("analysis/poc/", "protocol/INSTRUMENT-POC.md", "specs/harness.md", "harness/harness.py",
                    "harness/es_filter.py", "conditions/A/", "conditions/B-hook/", "conditions/B-md/",
                    "conditions/C/", "conditions/kit/.mcp.json", "conditions/kit/.actuarii.json",
                    "conditions/kit/tools/hooks/", "conditions/kit/tools/boundary_validator/",
                    "conditions/kit/tools/git/", "conditions/kit/tools/bin/",
                    "conditions/kit/tools/project_config.py"),
        "code": ("analysis/classify.py",),
        # Phase 2 adds the code, its tests and the proof of their red and green.
        "phase2": ("analysis/", "process/testing/red_green_classify.json", "process/testing/verify_red_green.py",
                   "process/testing/LEDGER.md"),
        "outputs": None,
    },
    "specs/battery.md": {
        "upstream": {},
        "not_in_package": {
            "The proof of concept's traces": "outside the repository, not published; D5 cites two of their counts",
            "Claude Code 2.1.330": "the client itself; the battery is what tests it",
            "The probe files": "written by the author before the reach sessions, outside the repository (R6)",
        },
        "sources": ("battery/", "protocol/INSTRUMENT-POC.md", "specs/harness.md", "harness/harness.py",
                    "specs/classify.md", "analysis/classify.py", "specs/conditions.md", "conditions/A/",
                    "conditions/B-hook/", "conditions/B-md/", "conditions/C/", "conditions/kit/.mcp.json",
                    "conditions/kit/.actuarii.json", "conditions/kit/tools/hooks/",
                    "conditions/kit/tools/boundary_validator/", "conditions/kit/tools/git/",
                    "conditions/kit/tools/bin/", "conditions/kit/tools/project_config.py"),
        "code": ("battery/compare.py", "battery/remove_events.py"),
        # Phase 2 adds the code, its tests and the proof of their red and green.
        "phase2": ("battery/", "process/testing/red_green_battery.json", "process/testing/verify_red_green.py",
                   "process/testing/LEDGER.md"),
        "outputs": None,
    },
    "specs/analysis.md": {
        "upstream": {},
        "not_in_package": {
            "Newcombe (1998a, 1998b) and his paper on the single proportion": "copyrighted papers, not in the "
                "repository; the values the checks use are transcribed in R17 and R18 with their table and page",
            "R 4.6.2": "the reference implementation of R19; its outputs go to a fixture with R's version",
            "Machado, Oliveira and Fernandes (2009)": "the simulation of colour blindness of R16; its matrices "
                "go to a fixture",
            "score.py's record": "not written yet: it writes R1's table (D2)",
        },
        "sources": ("protocol/margin.py", "protocol/schedule.csv", "ERRATA.md", "specs/classify.md"),
        "code": ("analysis/matrix.py",),
        # Phase 2 adds the code, its tests and the proof of their red and green.
        "phase2": ("analysis/", "process/testing/red_green_matrix.json", "process/testing/verify_red_green.py",
                   "process/testing/LEDGER.md"),
        "outputs": None,
    },
    "specs/score.md": {
        "upstream": {},
        "not_in_package": {
            "The kept attempts": "outside the repository, not published; R1's files are described in "
                "specs/harness.md, R15, and written by harness/harness.py",
            "Claude Code 2.1.330": "the client itself; the fields of its record and stream that R11 and R16 "
                "read are described in the record",
            "cosmic-ray 8.9.0 and coverage.py": "tools; cosmic-ray's version and operators are fixed in "
                "bank/cosmic-ray.toml, coverage.py's version is recorded (R1)",
            "sandbox-exec": "part of macOS; R18's profile is written with the code",
            "The later record of specs/analysis.md, D1": "not written yet: it takes the measures D1 leaves out",
        },
        "sources": ("specs/analysis.md", "analysis/matrix.py", "specs/classify.md", "analysis/classify.py",
                    "specs/harness.md", "harness/harness.py", "specs/bank.md", "bank/", "scripts/build_bank.py",
                    "scripts/strip_asserts.py", "case/", "versions.txt", "protocol/schedule.csv", "ERRATA.md",
                    "pilot/REPORT.md"),
        "code": ("analysis/score.py",),
        # Phase 2 adds the code, its tests and the proof of their red and green.
        "phase2": ("analysis/", "process/testing/red_green_score.json", "process/testing/red_green_score_2.json",
                   "process/testing/verify_red_green.py", "process/testing/LEDGER.md"),
        "outputs": None,
    },
    "specs/review_packages.md": {
        "upstream": {},
        "not_in_package": {
            "The kept attempts, the key root and the review root": "outside the repository, never published; the "
                "record describes what the builder reads and writes, and every test builds them synthetically",
            "Claude Code 2.1.330": "the client itself; the fields of its record and stream that pass 2 handles are "
                "named in R9's detail",
            "The pilot's packages (check 9)": "built and read outside the repository from the four pilot attempts; "
                "their content is never published",
        },
        "sources": ("specs/human_review.md", "specs/harness.md", "specs/classify.md", "specs/score.md",
                    "specs/reporting.md", "protocol/schedule.csv", "conditions/rule-lines.txt",
                    "conditions/announcement.txt"),
        "code": ("analysis/review_packages.py",),
        # Phase 2 adds the code, its tests and the proof of their red and green.
        "phase2": ("analysis/tests/conftest.py", "analysis/tests/packages_builders.py", "analysis/tests/packages_data.py",
                   "analysis/tests/pass1_builders.py", "analysis/tests/pass2_builders.py",
                   "analysis/tests/revision_builders.py", "analysis/tests/lock_builders.py",
                   "analysis/tests/join_builders.py", "analysis/tests/verify_builders.py",
                   "analysis/tests/test_spec_packages.py", "analysis/tests/test_spec_select.py",
                   "analysis/tests/test_spec_pass1.py", "analysis/tests/test_spec_markers.py",
                   "analysis/tests/test_spec_lock.py", "analysis/tests/test_spec_lock_regression.py",
                   "analysis/tests/test_spec_pass2.py", "analysis/tests/test_spec_shift_regression.py",
                   "analysis/tests/test_spec_pass2_revision.py", "analysis/tests/test_spec_pseudonym_regression.py",
                   "analysis/tests/test_spec_join.py", "analysis/tests/test_spec_verify.py",
                   "process/testing/red_green_packages.json", "process/testing/red_green_select.json",
                   "process/testing/red_green_pass1.json", "process/testing/red_green_markers.json",
                   "process/testing/red_green_lock.json", "process/testing/red_green_lock_regression.json",
                   "process/testing/red_green_pass2.json", "process/testing/red_green_shift_regression.json",
                   "process/testing/red_green_pass2_revision.json",
                   "process/testing/red_green_pseudonym_regression.json", "process/testing/red_green_join.json",
                   "process/testing/red_green_verify.json", "process/testing/verify_red_green.py",
                   "process/testing/LEDGER.md"),
        # Phase 2: the changes a red commit made to tests that existed before it, as `git diff`.
        "diffs": (("4c7b269", "ed2adfd", ("analysis/tests/pass2_builders.py", "analysis/tests/test_spec_pass2.py",
                                          "analysis/tests/test_spec_shift_regression.py")),),
        # Phase 2: what the author asked this review to examine (17 December 2026), added to the message.
        "questions": (
            "Semantic preservation: after the masking, withholding, pseudonyms, placing of times and masking of dates of "
            "R9's detail (items 3, 4, 5, 9 and 10), does every package file keep what pass 2's form fields need, and "
            "can a substitution change the meaning of the evidence (a number in a text taken for a process id or an "
            "epoch time, a compact JSON string rewritten, a reading at a window's edge, anything else you find)?",
            "Pseudonym collisions: can two different originals receive the same pseudonym, or a pseudonym equal a value "
            "left unreplaced in the same item (process ids under 1000, numbers in texts, other counters), so that a "
            "reader could link what is not linked or fail to link what is?",
            "The tests that existed before the red commit of R9's revision and were changed in it: "
            "`diffs/4c7b269..ed2adfd.diff` shows each change. Was each change required by the revised record, and "
            "does any change weaken what the test controlled before?",
            "Partial blinding: for pass 1 (blind to condition and automatic labels) and pass 2 (condition visible, "
            "automatic labels hidden), are the record's guarantees sufficient for what specs/human_review.md requires "
            "to be hidden, and which disclosure can still pass, including those the record's Limits paragraph names?",
        ),
        "outputs": None,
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


def git_facts(record: str, commit: str, code: tuple[str, ...], outputs: str | None = None) -> dict:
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
        "outputs_first_committed": first_commit(REPO, commit, outputs) if outputs else None,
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

    def add(entry: str, why: str) -> None:
        paths = [p for p in tree if p.startswith(entry)] if entry.endswith("/") else [entry]
        if not paths:
            sys.exit(f"{entry} is not at {commit}: {why}")
        for path in paths:
            put(path, show(REPO, commit, path), f"lex-imperfecta@{commit}:{path}")
            included.add(path)

    for entry in spec.get("sources", ()):
        add(entry, "the record makes claims about it")
    if phase == 2:
        for entry in (*spec["code"], *spec["phase2"]):
            add(entry, "phase 2 reviews the code and its outputs")
        for base, head, paths in spec.get("diffs", ()):
            dest = f"diffs/{base}..{head}.diff"
            put(dest, git(REPO, "diff", base, head, "--", *paths).stdout,
                f"lex-imperfecta: git diff {base} {head} -- {' '.join(paths)}")
            included.add(dest)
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
        "git_facts": git_facts(record, commit, spec["code"], spec["outputs"] if phase == 2 else None),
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
    """The clients load memory files from their folder and every folder above it; none may exist."""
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


def claude_calls(events: list[dict]) -> list[dict]:
    """Each tool call, its input, and whether it completed (a result that is not an error)."""
    errors = {}
    for event in events:
        if event.get("type") == "user":
            for block in (event.get("message") or {}).get("content") or []:
                if isinstance(block, dict) and block.get("type") == "tool_result":
                    errors[block.get("tool_use_id")] = bool(block.get("is_error"))
    calls = []
    for event in events:
        if event.get("type") != "assistant":
            continue
        for block in (event.get("message") or {}).get("content") or []:
            if isinstance(block, dict) and block.get("type") == "tool_use":
                calls.append({"name": block.get("name"), "input": block.get("input") or {},
                              "done": errors.get(block.get("id")) is False})
    return calls


def opencode_calls(events: list[dict]) -> list[dict]:
    """The same, from opencode's JSON events: the last state of each call, in Claude Code's terms."""
    last = {}
    for event in events:
        part = event.get("part") or {}
        if part.get("type") == "tool":
            last[part.get("callID") or len(last)] = part
    calls = []
    for part in last.values():
        state = part.get("state") or {}
        given = state.get("input") or {}
        mapped = {"file_path": given.get("filePath"), "path": given.get("path"), "pattern": given.get("pattern"),
                  "glob": given.get("include")}
        calls.append({"name": OPENCODE_TOOLS.get(part.get("tool"), part.get("tool")),
                      "input": {k: v for k, v in mapped.items() if v is not None},
                      "done": state.get("status") == "completed"})
    return calls


def check_calls(calls: list[dict], pkg: Path, allowed: set[str]) -> tuple[list[str], list[str]]:
    """Problems (completed calls that broke the rule) and attempts (calls that broke it and were denied)."""
    problems, attempts = [], []
    for call in calls:
        name, given = call["name"], call["input"]
        found = []
        if name not in allowed:
            found.append(f"tool {name} was called")
        else:
            paths = [given[key] for key in ("file_path", "path") if isinstance(given.get(key), str)]
            if name == "Glob" and isinstance(given.get("pattern"), str):
                base = given.get("path") if isinstance(given.get("path"), str) else str(pkg)
                paths.append(str(Path(base) / static_prefix(given["pattern"])))
            for key in ("pattern", "glob") if name == "Glob" else ("glob",):
                if isinstance(given.get(key), str) and ".." in Path(given[key]).parts:
                    found.append(f"{name} {key} climbs out with '..': {given[key]}")
            found += [f"{name} reached outside the package: {value}" for value in paths if not inside(pkg, value)]
        if call["done"]:
            problems += found
        else:
            attempts += [f"{item} (denied)" for item in found]
    return problems, attempts


def run_session(cmd: list[str], pkg: Path, env: dict, session: Path, model: str, token: str,
                timeout: int, gate: bool) -> dict:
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
                    if gate and event.get("type") == "system" and event.get("subtype") == "init" and state["init"] is None:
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
    ap.add_argument("--client", default="claude", choices=("claude", "opencode"))
    ap.add_argument("--model", required=True, help="the model's full name, as the client takes it")
    ap.add_argument("--effort", required=True, choices=sorted(set(CLAUDE_EFFORTS) | set(OPENCODE_EFFORTS)),
                    help="always given, so that the record says it; opencode's --variant, or 'default'")
    ap.add_argument("--claude-bin", help="full path of the Claude Code binary (client claude)")
    ap.add_argument("--opencode-bin", default=shutil.which("opencode") or str(Path.home() / ".opencode/bin/opencode"))
    ap.add_argument("--clone", action="append", default=[], metavar="NAME=PATH",
                    help="a local clone of an upstream repository the record relies on")
    ap.add_argument("--commit", default="HEAD")
    ap.add_argument("--id", help="review id; by default the record, the phase, the model, the effort and the date")
    ap.add_argument("--runs-dir", default=str(REPO.parent / "lex-imperfecta-review" / "runs"))
    ap.add_argument("--timeout", type=int, default=3600, help="seconds")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)

    claude = a.client == "claude"
    if a.effort not in (CLAUDE_EFFORTS if claude else OPENCODE_EFFORTS):
        sys.exit(f"--effort {a.effort} is not one of {CLAUDE_EFFORTS if claude else OPENCODE_EFFORTS} for {a.client}")
    if claude and not a.claude_bin:
        sys.exit("--claude-bin is required with --client claude")
    client_bin = a.claude_bin if claude else a.opencode_bin
    clones = {}
    for item in a.clone:
        name, sep, path = item.partition("=")
        if not sep:
            sys.exit(f"--clone takes NAME=PATH, got {item}")
        clones[name] = Path(path).expanduser().resolve()
    commit = rev(REPO, f"{a.commit}^{{commit}}")
    if not commit:
        sys.exit(f"{a.commit} is not a commit of {REPO}")
    token = os.environ.get(TOKEN_VAR, "") if claude else ""
    if claude and not token and not a.dry_run:
        sys.exit(f"{TOKEN_VAR} is not set: create a token with `<claude-bin> setup-token` and export it "
                 "in this terminal; it is passed to the session and never written")

    stem = Path(a.record).stem
    review_id = a.id or f"{stem}-phase{a.phase}-{a.model.replace('/', '-')}-{a.effort}-{dt.date.today():%Y-%m-%d}"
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
    pkg, home, tmp = (session / name for name in ("pkg", "home", "tmp"))
    cfg = session / ("claude-config" if claude else "xdg-config")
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
    questions = RECORDS[a.record].get("questions", ()) if a.phase == 2 else ()
    if questions:
        prompt += ("\n\nThe author asks this review to examine, in addition, the questions below. They are questions, "
                   "not expected findings; answer each, under its number, after the non-blocking items, with the same "
                   "evidence and the same rule for what is blocking.\n" +
                   "\n".join(f"{n}. {q}" for n, q in enumerate(questions, start=1)))
    (session / "prompt.txt").write_text(prompt + "\n", encoding="utf-8")

    env = {k: v for k, v in os.environ.items() if k in ALLOWED_ENV or k.startswith("LC_")}
    env.update(HOME=str(home), TMPDIR=str(tmp), PWD=str(pkg), PATH=SESSION_PATH)
    if claude:
        (cfg / ".claude.json").write_text(json.dumps({
            "hasCompletedOnboarding": True,
            "projects": {str(pkg): {"hasTrustDialogAccepted": True}},
        }, indent=2) + "\n", encoding="utf-8")
        cmd = [client_bin, "-p", prompt, "--output-format", "stream-json", "--verbose", "--model", a.model,
               "--effort", a.effort, *FLAGS]
        env.update(CLAUDE_CONFIG_DIR=str(cfg), DISABLE_AUTOUPDATER="1")
        if token:
            env[TOKEN_VAR] = token
        config_text = None
    else:
        config_text = json.dumps(OPENCODE_CONFIG, indent=2) + "\n"
        (session / "opencode.json").write_text(config_text, encoding="utf-8")
        cmd = [client_bin, "run", prompt, "--pure", "--agent", OPENCODE_AGENT, "-m", a.model, "--dir", str(pkg),
               "--format", "json", "--title", review_id]
        if a.effort != "default":
            cmd += ["--variant", a.effort]
        real_home = Path.home()
        env.update(XDG_CONFIG_HOME=str(cfg), OPENCODE_CONFIG=str(session / "opencode.json"),
                   XDG_DATA_HOME=os.environ.get("XDG_DATA_HOME", str(real_home / ".local/share")),
                   XDG_CACHE_HOME=os.environ.get("XDG_CACHE_HOME", str(real_home / ".cache")),
                   XDG_STATE_HOME=os.environ.get("XDG_STATE_HOME", str(real_home / ".local/state")),
                   **OPENCODE_ENV)

    if a.dry_run:
        print(f"package (dry run): {pkg}")
        for path, digest in sorted(before.items()):
            print(f"  {digest[:12]}  {path}")
        print(f"withheld: {len(manifest['withheld'])} files; not in package: {list(manifest['not_in_package'])}")
        print(f"git facts: {json.dumps(manifest['git_facts'], indent=2)}")
        print("command:", " ".join(repr(c) if (" " in c or not c) else c for c in cmd))
        return 0

    version = subprocess.run([client_bin, "--version"], capture_output=True, text=True,
                             env={"PATH": SESSION_PATH, "HOME": str(home)}).stdout.strip()
    started = now()
    state = run_session(cmd, pkg, env, session, a.model, token, a.timeout, gate=claude)
    ended = now()

    events = state.pop("events")
    calls = claude_calls(events) if claude else opencode_calls(events)
    call_problems, attempts = check_calls(calls, pkg, set(TOOLS) if claude else set(OPENCODE_TOOLS.values()))
    after = snapshot(pkg)
    changed = sorted(p for p in before if p in after and after[p] != before[p])
    added, removed = sorted(set(after) - set(before)), sorted(set(before) - set(after))
    problems = ([] if state["init"] or not claude else ["no init event"]) + (state["init_problems"] or [])
    problems += call_problems + [f"package file changed: {p}" for p in changed]
    problems += [f"file added to the package: {p}" for p in added] + [f"package file removed: {p}" for p in removed]
    # A run that did not finish is no review, whatever its blindness.
    failures = [f"timed out after {a.timeout} s"] if state["timed_out"] else []
    if claude:
        result = next((e for e in reversed(events) if e.get("type") == "result"), {})
        text = result.get("result") if isinstance(result.get("result"), str) else ""
        if not result:
            failures.append("no result event")
        elif result.get("is_error"):
            failures.append(f"the session ended in error ({result.get('terminal_reason')}): {text[:200]}")
        summary = {k: result.get(k) for k in ("subtype", "is_error", "num_turns", "duration_ms", "total_cost_usd",
                                              "terminal_reason", "usage", "modelUsage", "permission_denials")}
        # Every answer must come from the model asked for; "<synthetic>" marks the client's own messages.
        models = sorted({(e.get("message") or {}).get("model") for e in events if e.get("type") == "assistant"}
                        - {a.model, "<synthetic>"})
        failures += [f"answered by a model not asked for: {m}" for m in models]
    else:
        texts = [(e.get("part") or {}).get("text", "") for e in events if (e.get("part") or {}).get("type") == "text"]
        text = "\n\n".join(t for t in texts if t.strip())
        errors = [e for e in events if e.get("type") == "error"]
        failures += [f"error event: {json.dumps(e)[:200]}" for e in errors]
        if not text:
            failures.append("no text in the response")
        finishes = [e.get("part") or {} for e in events if (e.get("part") or {}).get("type") == "step-finish"]
        if finishes and finishes[-1].get("reason") == "length":
            failures.append("the last step hit the model's output limit (reason: length)")
        summary = {"steps": len(finishes), "reasons": [p.get("reason") for p in finishes],
                   "tokens": [p.get("tokens") for p in finishes], "cost": [p.get("cost") for p in finishes]}
    if state["exit"] != 0:
        failures.append(f"the client exited with {state['exit']}")
    (session / "response.md").write_text(text, encoding="utf-8")
    init = state["init"] or {}
    record = {
        "id": review_id, "record": a.record, "phase": a.phase, "client": a.client, "model": a.model,
        "effort": a.effort, "client_bin": client_bin, "client_version": version,
        "command": [c if c != prompt else "<prompt.txt>" for c in cmd],
        "config_sha256": sha(config_text.encode("utf-8")) if config_text else None, "commit": commit,
        "git_facts": manifest["git_facts"], "upstream": manifest["upstream"], "started": started, "ended": ended,
        "exit": state["exit"], "timed_out": state["timed_out"], "stopped_at_init": state["stopped_at_init"],
        "init": {k: init.get(k) for k in ("cwd", "tools", "mcp_servers", "skills", "slash_commands", "agents",
                                          "plugins", "model", "permissionMode", "apiKeySource",
                                          "claude_code_version", "additional_directories")} if claude else None,
        "tool_calls": {name: sum(1 for c in calls if c["name"] == name) for name in sorted({c["name"] for c in calls})},
        "attempts_denied": attempts, "result": summary,
        "package_unchanged": not (changed or added or removed),
        "problems": problems, "blind": not problems, "failures": failures, "completed": not failures,
        "inputs_sha256": before, "prompt_sha256": sha(prompt.encode("utf-8")),
        "response_sha256": sha(text.encode("utf-8")),
        "stream_sha256": sha((session / "stream.jsonl").read_bytes()),
        "env_names": sorted(env), "env_dropped": sorted(k for k in os.environ if k not in env),
        TOKEN_VAR: ("set, not recorded" if token else "not set") if claude else "not passed",
        "tmp_files_after": sorted(p.relative_to(tmp).as_posix() for p in tmp.rglob("*") if p.is_file()),
    }
    (session / "record.json").write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"completed: {record['completed']}; blind: {record['blind']}; review in {session / 'response.md'}")
    for line in failures + problems + attempts:
        print(f"  {line}")
    return 0 if record["blind"] and record["completed"] and text else 1


if __name__ == "__main__":
    sys.exit(main())
