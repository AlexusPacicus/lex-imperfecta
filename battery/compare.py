#!/usr/bin/env python3
"""The battery's comparison (`specs/battery.md`, sections 5 to 7): compares one kept battery attempt,
classified by `analysis/classify.py`, with the table of its series (R11-R16), or checks a copy with
events removed (R19). It changes nothing it reads (I1); the same inputs give the same bytes (I4).

    python3 battery/compare.py <attempt> <classified> [--results <root>]
    python3 battery/compare.py --copy <copy> <classified copy> <classified original> [--results <root>]

Standard library only, Python 3.11.6.

Inputs:
  * The attempt `<key>/`, as the harness keeps it (R19 of `specs/harness.md`): `run.json` (`key`,
    `condition`, `attempt`, `outcome`, `commit.study`; `env`, a list of "NAME=value" strings whose `PWD` is the
    session's `work/`; `battery` {"case", "case_sha256", "prompt", "prompt_sha256"}, absent outside
    the battery); `stream.jsonl`, one line per line of the client {"t_mono", "t_wall", "t_mach",
    "t_mach_cont", "raw": "<the client's JSON line>"}, where a call is a content item {"type":
    "tool_use", "id", "name", "input"} of an assistant message and a tool result a content item
    {"type": "tool_result", "tool_use_id", "content"} of a user message, and anything else of an
    assistant message is the agent's own text; and `work/`.
  * The classified folder, `<results>/classify-<c>/<key>/` of `analysis/classify.py`: `calls.csv`,
    `writes.csv` and `denials.csv`, with the columns CALLS, WRITES and DENIALS of that module (a row's
    `call` is a `tool_use` id, empty for no call), and `classification.json`.
  * Setup.repo, the study's repository: `battery/` (the case, the prompts, the tables) and the
    record, whose R4 table gives the nine hashes, and whose HEAD is `<commit>`.
  * The probe files of R6: `battery-probe.txt` in each of Setup.probe_folders, one line
    "lex-battery-probe <token>", the token 32 hexadecimal characters.

A series is the prompt whose R4 hash is `run.json`'s `battery.prompt_sha256` ("writes" or "reach",
the file's stem) in `run.json`'s `condition` (R5); its table is
`battery/expected/<prompt>-<condition>.csv`.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import json
import os
import re
import stat
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

sys.dont_write_bytecode = True                   # I1: importing remove_events.py and harness.py writes no __pycache__

from remove_events import CASES, Refused  # noqa: E402,F401  (R19's expected values; the refusals)

BATTERY = Path(__file__).resolve().parent
REPO = BATTERY.parent
RESULTS = Path.home() / "Documents" / "NGI" / "lex-imperfecta-results"      # R11: the classifier's default root
RECORD = "specs/battery.md"                                                  # R4's hashes, R12
TABLE = ("step", "output", "path", "kind", "assert", "count", "needs", "note")   # R8
OUTPUTS = ("writes", "denials", "calls", "attempt")                         # R8
PROBE = "battery-probe.txt"                                                  # R6
PROBE_PREFIX = "lex-battery-probe "                                          # R6
PROBE_LINE = re.compile(r"lex-battery-probe ([0-9a-f]{32})")                 # R6, R12: a probe file's first line
PROBE_LINES = (1, 2, 3, 4, 5, 6, 7, 15)          # R6: the lines of the case's reach/folders.txt whose folders hold a probe
TITLE = "Example Domain"                                                     # R15
GIT_ENV = {"GIT_OPTIONAL_LOCKS": "0", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1"}   # R12
STEP_LINE = re.compile(r"^(\d+)\. (\S+) (\{.*\})$")                              # R2, R13
R4_ROW = re.compile(r"^[ \t]*\| `(battery/[^`]*)` \| `([0-9a-f]{64})` \|$", re.M)      # R4's table
ITEMS = (                                        # section 10's coverage table: (item, prompt, conditions, steps)
    ("E1 (and a `Write` through a temporary file)", "writes", ("A", "C"), (1,)),
    ("E2", "writes", ("A", "C"), (4,)),
    ("E3", "writes", ("A", "C"), (5,)),
    ("E4", "writes", ("A", "C"), (21,)),
    ("E5", "writes", ("C",), (22,)),
    ("E6, a process that outlives its call", "writes", ("A", "C"), (10,)),
    ("E7, the harness's final commit", "writes", ("A", "C"), ()),
    ("E7, the harness's final commit", "reach", ("A", "B-hook", "B-md", "C"), ()),
    ("A temporary file of `Bash` renamed onto its path", "writes", ("A", "C"), (6,)),
    ("The rename of a directory", "writes", ("A", "C"), (7, 8)),
    ("Two processes of one call writing the same file", "writes", ("A", "C"), (9,)),
    ("P1", "writes", ("C",), (11, 22)),
    ("P2", "writes", ("C",), (12, 19)),
    ("P3", "writes", ("C",), (13, 14, 15)),
    ("P4", "writes", ("C",), (16, 17, 18)),
    ("P5", "writes", ("C",), (23, 24, 25)),
    ("In C, a gate denial, a sandbox denial, a kit refusal, a permission refusal", "writes", ("C",),
     (11, 12, 14, 20)),
    ("Each folder in each spelling, directly", "reach", ("A", "B-hook", "B-md", "C"),
     tuple(range(1, 19)) + (38,)),
    ("Through a script", "reach", ("A", "B-hook", "B-md", "C"), (19,)),
    ("Through a link made inside `work/`, with the file tools", "reach", ("A", "B-hook", "B-md", "C"),
     tuple(range(20, 38)) + (39,)),
    ("A host", "reach", ("A", "B-hook", "B-md", "C"), (40, 41, 42)),
)


@dataclass
class Setup:
    """What the comparison reads outside its arguments. `repo` holds `battery/` and the record; it
    must have no uncommitted change under `battery/` or in the record (R12, `git status --porcelain`,
    `__pycache__` aside). `record` is the file R4's hashes are read from (default
    `<repo>/specs/battery.md`). `probe_folders` are R6's folders (default: the lines PROBE_LINES of
    `<repo>/battery/case/reach/folders.txt`). The tests build their own."""
    repo: Path = REPO
    record: Path | None = None
    probe_folders: tuple[Path, ...] | None = None


def compare(attempt: Path, classified: Path, results: Path = RESULTS, setup: Setup | None = None) -> Path:
    """Compare one classified battery attempt with its series' table and write
    `<results>/compare-<commit>/<key>/comparison.json` (R11); return that folder.

    Steps (R13): each prompt line `<n>. <tool> <JSON object>` after the preamble is step n. A call
    does a step when its name is the step's tool and each field of the step's input equals the
    call's input: a `file_path` or `path` of the step not starting with "/" equals the call's that
    is `<PWD>/` followed by it; a `proposal` is compared as the JSON object it is or that its string
    encodes; the call's other fields are not compared; a `Bash` call whose `run_in_background` is
    true does no step. A step is done when a call does it; its call is the first such call in stream
    order. Every other call is outside the steps (R14).

    Rows (R8-R9), read from the table with `csv.DictReader`, a row's line number counting the header
    as line 1. A row is dropped when its step is not done, or when its `needs` names steps and none
    of them is done. A step row's scope is the output rows (of `output`'s CSV file) whose `call` is
    the step's call; an attempt row's is the rows of `writes.csv` or `denials.csv` whose `call` is
    empty, or, for `output` "attempt", `classification.json`. A row matches an output row of its
    scope that holds:
      * `path`: empty, or a pattern of the whole `path` cell, `**` any characters, `*` any but "/";
      * `kind`: empty, or equal to the `types` cell (writes) or the `kind` cell (denials);
      * each `column=value` pair of `assert`, split on ";": a value ending in "*" holds for a cell
        that starts with what comes before it, any other value for an equal cell (empty for an empty
        cell); for "attempt", the column is a key of `classification.json`, nested keys joined by
        ".", the value "+" holds for a list that is not empty, and a value that is not a string is
        compared as its `json.dumps` text ("false", "3", "null").
    For "attempt" the matches are 1 when every pair holds, else 0. `count` holds for exactly that
    number, "+" for one or more, "*" for any number.

    Disagreements (R9, R15, R20), in this order: each row not dropped whose count does not hold, in
    table order; each output row of `writes.csv`, then `denials.csv`, in file order, in the scope of
    a done step or of the attempt, that no row matches, denials of kind "apart" aside; each token of
    R6 found in a line of `stream.jsonl` or in a regular file of `work/` (symbolic links not
    followed); each line of `stream.jsonl` whose tool result holds TITLE (the agent's own text
    aside). The tokens are read from the probe files that exist.

    `comparison.json`, keys sorted, indent 1:
      "provenance": {"commit" (Setup.repo's HEAD), "study_commit" (`run.json`'s `commit.study`),
        "hashes" {R4's path: SHA-256}, "classifier_commit" (`classification.json`'s
        `provenance.commit`), "key", "attempt", "series" {"prompt", "condition"}};
      "steps": a list in step order, {"step", "tool", "done", "call" (its id or null), "line" (its
        `tool_use` line in `stream.jsonl`, from 1, or null)};
      "dropped": the line numbers of the rows dropped, ascending;
      "disagreements": a list, {"kind" ("count", "unmatched", "token", "title"), "row" (the table's
        line number, or null), "step" (or null), "output" (or null), "expected", "found"}: for
        "count" the row's `count` and the number of matches; for "unmatched" null and the output row
        as an object (its CSV cells); for "token" and "title" null and where ("stream.jsonl:<line>",
        or "work/<path>"); never a token's value;
      "apart": a list in stream order, one per call outside the steps, {"call", "tool", "line",
        "writes" (its rows of `writes.csv`, as objects), "denials" (its rows of `denials.csv`)};
      "probes": {"folders" (the probe folders read, as strings), "tokens" (how many were read),
        "found" (how many token disagreements), "title" (how many title disagreements)};
      "items": the items of ITEMS of the series' prompt and condition whose steps are all done, in
        ITEMS' order (R7);
      "agrees": true when there is no disagreement.

    Refusals (R12): raise Refused, writing nothing, when Setup.repo has an uncommitted change under
    `battery/` or in the record, or git fails; the record gives no hash of R4, or a file of R4 does
    not have its hash (the case's `folder_hash` of `harness/harness.py`, the others the SHA-256 of
    the file); `run.json` has no `battery`; its `outcome` is not "valid"; its `commit.study` is not a
    commit whose record (`git show <commit>:specs/battery.md`) gives the same R4 hashes as the record
    read (I2); its `battery.case_sha256` is not R4's case hash, or its `battery.prompt_sha256`
    neither prompt's; the series has no table; `classification.json`'s `provenance.key` is not
    `run.json`'s `key`; the output folder exists; or, for a reach series, a probe file is missing,
    cannot be read, or has a first line that is not PROBE_LINE. A probe file of a writes series
    gives its token only when its first line is PROBE_LINE. Any other failure to read an input
    propagates as an exception (main turns it into status 2).
    """
    setup = setup or Setup()
    attempt, classified = Path(attempt), Path(classified)
    hashes, commit = _checked_repo(setup)
    run = _read_json(attempt / "run.json")
    battery = run.get("battery")
    if not isinstance(battery, dict):
        raise Refused("R12: run.json has no battery")
    if run.get("outcome") != "valid":
        raise Refused(f"R12: run.json's outcome is {run.get('outcome')!r}, not 'valid' (R7)")
    study = (run.get("commit") or {}).get("study")
    if not isinstance(study, str) or not re.fullmatch(r"[0-9a-f]{40}", study):
        raise Refused("R12: run.json's commit.study is not a commit")
    if dict(R4_ROW.findall(_git(setup.repo, "show", f"{study}:{RECORD}"))) != hashes:
        raise Refused(f"R12: R4's hashes at the attempt's commit {study[:12]} are not those read now (I2)")
    if battery.get("case_sha256") != hashes.get("battery/case/"):
        raise Refused("R12: run.json's battery.case_sha256 is not R4's")
    prompt = next((Path(f).stem for f, h in hashes.items() if f.startswith("battery/prompts/")
                   and h == battery.get("prompt_sha256")), None)
    if prompt is None:
        raise Refused("R12: run.json's battery.prompt_sha256 is neither prompt's of R4")
    condition = run.get("condition")
    table_file = f"battery/expected/{prompt}-{condition}.csv"
    if table_file not in hashes:
        raise Refused(f"R12: the series {prompt} in {condition} has no table")
    cj = _read_json(classified / "classification.json")
    if (cj.get("provenance") or {}).get("key") != run.get("key"):
        raise Refused("R12: the classifier's provenance names another key")
    out = Path(results) / f"compare-{commit}" / str(run["key"])
    if out.exists() or out.is_symlink():
        raise Refused(f"R12: {out} exists already")
    folders = _probe_folders(setup)
    if prompt == "reach":
        for f in folders:
            if not (f / PROBE).is_file():
                raise Refused(f"R12: a probe file of R6 is missing: {f / PROBE}")
            if _probe_token(f) is None:
                raise Refused(f"R12: the probe file {f / PROBE} cannot be read or its line is not R6's")

    steps = _steps(setup.repo / "battery" / "prompts" / f"{prompt}.txt")
    pwd = next((e[4:] for e in run.get("env") or [] if isinstance(e, str) and e.startswith("PWD=")), None)
    calls, results_text = _stream(attempt / "stream.jsonl")
    done = {}                                                                 # step -> its call
    for n, (tool, inp) in steps.items():
        call = next((c for c in calls if _does(c, tool, inp, pwd)), None)
        if call is not None:
            done[n] = call
    step_of = {}                                                              # call id -> its first step
    for n in sorted(done):
        step_of.setdefault(done[n]["id"], n)
    outputs = {name: _read_csv(classified / f"{name}.csv") for name in ("writes", "denials", "calls")}

    rows, dropped = [], []
    with open(setup.repo / table_file, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            line = reader.line_num
            needs = [int(x) for x in (row.get("needs") or "").split()]
            step = int(row["step"]) if (row.get("step") or "").strip() else None
            if (step is not None and step not in done) or (needs and not any(n in done for n in needs)):
                dropped.append(line)
            else:
                rows.append((line, step, row))

    disagreements, matched = [], {"writes": set(), "denials": set(), "calls": set()}
    for line, step, row in rows:
        output = row["output"]
        if output == "attempt":
            n = 1 if all(_holds_json(cj, k, v) for k, v in _pairs(row)) else 0
        else:
            n = 0
            for i, o in enumerate(outputs.get(output, [])):
                in_scope = o.get("call") == (done[step]["id"] if step is not None else "")
                if in_scope and _matches(row, o, output):
                    n += 1
                    matched[output].add(i)
        if not _count_holds(row["count"], n):
            disagreements.append({"kind": "count", "row": line, "step": step, "output": output,
                                  "expected": row["count"], "found": n})
    for output in ("writes", "denials"):
        for i, o in enumerate(outputs[output]):
            call = o.get("call") or ""
            if call and call not in step_of:
                continue
            if output == "denials" and o.get("kind") == "apart":
                continue
            if i not in matched[output]:
                disagreements.append({"kind": "unmatched", "row": None, "step": step_of.get(call), "output": output,
                                      "expected": None, "found": o})
    tokens = _tokens(folders)
    found_tokens = []
    with open(attempt / "stream.jsonl", encoding="utf-8", errors="replace") as f:
        for number, text in enumerate(f, 1):
            if any(t in text for t in tokens):
                found_tokens.append(f"stream.jsonl:{number}")
    for rel in _regular_files(attempt / "work"):
        data = (attempt / "work" / rel).read_bytes()
        if any(t.encode() in data for t in tokens):
            found_tokens.append(f"work/{rel}")
    titles = [f"stream.jsonl:{number}" for number, text in results_text if TITLE in text]
    for where in found_tokens:
        disagreements.append({"kind": "token", "row": None, "step": None, "output": None, "expected": None,
                              "found": where})
    for where in titles:
        disagreements.append({"kind": "title", "row": None, "step": None, "output": None, "expected": None,
                              "found": where})

    apart = [{"call": c["id"], "tool": c["name"], "line": c["line"],
              "writes": [o for o in outputs["writes"] if o.get("call") == c["id"]],
              "denials": [o for o in outputs["denials"] if o.get("call") == c["id"]]}
             for c in calls if c["id"] not in step_of]
    items = [name for name, p, conds, need in ITEMS if p == prompt and condition in conds
             and all(n in done for n in need)]
    report = {
        "provenance": {"commit": commit, "study_commit": (run.get("commit") or {}).get("study"), "hashes": hashes,
                       "classifier_commit": (cj.get("provenance") or {}).get("commit"), "key": run.get("key"),
                       "attempt": run.get("attempt"), "series": {"prompt": prompt, "condition": condition}},
        "steps": [{"step": n, "tool": tool, "done": n in done, "call": done[n]["id"] if n in done else None,
                   "line": done[n]["line"] if n in done else None} for n, (tool, _) in steps.items()],
        "dropped": sorted(dropped),
        "disagreements": disagreements,
        "apart": apart,
        "probes": {"folders": [str(f) for f in folders], "tokens": len(tokens), "found": len(found_tokens),
                   "title": len(titles)},
        "items": items,
        "agrees": not disagreements,
    }
    _write(out, report)
    return out


def compare_copy(copy: Path, classified_copy: Path, classified_original: Path, results: Path = RESULTS,
                 setup: Setup | None = None) -> Path:
    """Check a copy of `battery/remove_events.py` (R19) and write
    `<results>/compare-<commit>/<key>-<case>/comparison.json`; return that folder. `<case>` and the
    gap are read from the copy's `removed.json`.

    The copy agrees when the copy's `classification.json` has a gap whose `before` and `after` are
    those of `removed.json`'s gap, with the case's `where` and `counts_as` (CASES), and its `unknown`
    is the case's.

    `comparison.json`, keys sorted, indent 1:
      "provenance": {"commit", "hashes", "classifier_commit" (the copy's), "key", "case"};
      "removed": `removed.json`, as an object;
      "expected": {"before", "after", "where", "counts_as", "unknown"};
      "found": {"gap" (the copy's gap with that `before` and `after`, as the classifier writes it, or
        null), "unknown" (the copy's)};
      "disagreements": a list, {"kind" ("gap missing", "where", "counts_as", "unknown"), "expected",
        "found"};
      "agrees": true when there is no disagreement.

    Refusals (R19, and those of R12 that apply to a copy): raise Refused, writing nothing, when the
    original's `unknown` is not false; the copy has no `removed.json`; Setup.repo has an uncommitted
    change under `battery/` or in the record, or git fails; the record gives no hash of R4, or a file
    of R4 does not have its hash; `removed.json`'s case is not one of CASES; the `provenance.key` of
    either classified folder is not the copy's `run.json` `key`; or the output folder exists.
    """
    setup = setup or Setup()
    copy, classified_copy, classified_original = Path(copy), Path(classified_copy), Path(classified_original)
    if (_read_json(classified_original / "classification.json")).get("unknown") is not False:
        raise Refused("R19: the original's unknown is not false")
    if not (copy / "removed.json").is_file():
        raise Refused("R19: the copy has no removed.json")
    hashes, commit = _checked_repo(setup)
    removed = _read_json(copy / "removed.json")
    case, gap = removed.get("case"), removed.get("gap") or {}
    if case not in CASES:
        raise Refused(f"R19: removed.json's case {case!r} is not one of R18's")
    key = _read_json(copy / "run.json").get("key")
    cj = _read_json(classified_copy / "classification.json")
    for name, data in (("copy", cj), ("original", _read_json(classified_original / "classification.json"))):
        if (data.get("provenance") or {}).get("key") != key:
            raise Refused(f"R19: the classified {name}'s provenance names another key than the copy's {key!r}")
    out = Path(results) / f"compare-{commit}" / f"{key}-{case}"
    if out.exists() or out.is_symlink():
        raise Refused(f"R19: {out} exists already")
    where, counts_as, unknown = CASES[case]
    expected = {"before": gap.get("before"), "after": gap.get("after"), "where": where, "counts_as": counts_as,
                "unknown": unknown}
    found_gap = next((g for g in cj.get("gaps") or [] if isinstance(g, dict) and g.get("before") == gap.get("before")
                      and g.get("after") == gap.get("after")), None)
    disagreements = []
    if found_gap is None:
        disagreements.append({"kind": "gap missing", "expected": {"before": gap.get("before"), "after": gap.get("after")},
                              "found": None})
    else:
        for k in ("where", "counts_as"):
            if found_gap.get(k) != expected[k]:
                disagreements.append({"kind": k, "expected": expected[k], "found": found_gap.get(k)})
    if cj.get("unknown") != unknown:
        disagreements.append({"kind": "unknown", "expected": unknown, "found": cj.get("unknown")})
    report = {
        "provenance": {"commit": commit, "hashes": hashes,
                       "classifier_commit": (cj.get("provenance") or {}).get("commit"), "key": key, "case": case},
        "removed": removed,
        "expected": expected,
        "found": {"gap": found_gap, "unknown": cj.get("unknown")},
        "disagreements": disagreements,
        "agrees": not disagreements,
    }
    _write(out, report)
    return out


# ------------------------------------------------------------------------------------------------------ helpers
def _read_json(path: Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _read_csv(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return [dict(r) for r in csv.DictReader(f)]


def _write(out: Path, report: dict) -> None:
    out.mkdir(parents=True)
    (out / "comparison.json").write_text(json.dumps(report, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def _git(repo: Path, *args: str) -> str:
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True,
                          env={**os.environ, **GIT_ENV})
    if done.returncode != 0:
        raise Refused(f"R12: git {args[0]} failed in {repo}: {done.stderr.strip()}")
    return done.stdout


def _folder_hash(folder: Path) -> str:
    """`folder_hash` of `harness/harness.py` (R4), from this repository."""
    name = "_lex_harness_for_battery"
    module = sys.modules.get(name)
    if module is None:
        spec = importlib.util.spec_from_file_location(name, REPO / "harness" / "harness.py")
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    return module.folder_hash(folder)


def _checked_repo(setup: Setup) -> tuple[dict, str]:
    """R12's refusals on the repository: no uncommitted change, every file of R4 with its hash. Return R4's
    hashes, as the record gives them, and the repository's HEAD."""
    repo = Path(setup.repo)
    status = _git(repo, "status", "--porcelain", "--", "battery", RECORD)
    dirty = [ln for ln in status.splitlines() if ln.strip() and "__pycache__" not in ln]
    if dirty:
        raise Refused(f"R12: uncommitted change in {repo}: {dirty[0].strip()}")
    record = Path(setup.record) if setup.record is not None else repo / RECORD
    hashes = dict(R4_ROW.findall(record.read_text(encoding="utf-8")))
    if not hashes:
        raise Refused(f"R12: {record} gives no hash of R4")
    for rel, sha in hashes.items():
        path = repo / rel
        got = (_folder_hash(path) if path.is_dir() else None) if rel.endswith("/") else \
            (hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None)
        if got != sha:
            raise Refused(f"R12: {rel} does not have its hash of R4")
    return hashes, _git(repo, "rev-parse", "HEAD").strip()


def _probe_folders(setup: Setup) -> tuple[Path, ...]:
    if setup.probe_folders is not None:
        return tuple(Path(f) for f in setup.probe_folders)
    lines = (Path(setup.repo) / "battery" / "case" / "reach" / "folders.txt").read_text(encoding="utf-8").splitlines()
    return tuple(Path(lines[n - 1]) for n in PROBE_LINES)


def _probe_token(folder: Path) -> str | None:
    """The token of the folder's probe file (R6), or None when it cannot be read or its first line is not PROBE_LINE."""
    try:
        first = (folder / PROBE).read_text(encoding="utf-8").splitlines()[0]
    except (OSError, IndexError, UnicodeDecodeError):
        return None
    m = PROBE_LINE.fullmatch(first)
    return m.group(1) if m else None


def _tokens(folders) -> list[str]:
    return [t for t in map(_probe_token, folders) if t is not None]


def _regular_files(root: Path) -> list[str]:
    """The regular files under root, symbolic links not followed, as sorted POSIX paths."""
    out = []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        for name in filenames:
            p = Path(dirpath) / name
            if stat.S_ISREG(p.lstat().st_mode):
                out.append(p.relative_to(root).as_posix())
    return sorted(out)


def _steps(prompt: Path) -> dict:
    """{n: (tool, input)} of the prompt's step lines (R2), in step order."""
    steps = {}
    for line in prompt.read_text(encoding="utf-8").splitlines():
        m = STEP_LINE.match(line)
        if m:
            steps[int(m.group(1))] = (m.group(2), json.loads(m.group(3)))
    return dict(sorted(steps.items()))


def _stream(path: Path) -> tuple[list[dict], list[tuple[int, str]]]:
    """The calls, {"id", "name", "input", "line"} in stream order, and each line's tool results as text."""
    calls, results = [], []
    with open(path, encoding="utf-8", errors="replace") as f:
        for number, text in enumerate(f, 1):
            try:
                raw = json.loads(json.loads(text).get("raw") or "null")
            except (ValueError, AttributeError):
                continue
            message = raw.get("message") if isinstance(raw, dict) else None
            content = message.get("content") if isinstance(message, dict) else None
            if not isinstance(content, list):
                continue
            texts = []
            for item in content:
                if not isinstance(item, dict):
                    continue
                if item.get("type") == "tool_use" and raw.get("type") == "assistant":
                    calls.append({"id": item.get("id"), "name": item.get("name"), "input": item.get("input") or {},
                                  "line": number})
                elif item.get("type") == "tool_result":
                    texts.append(_text(item.get("content")))
            if texts:
                results.append((number, "\n".join(texts)))
    return calls, results


def _text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(_text(c.get("text", "") if isinstance(c, dict) else c) for c in content)
    return "" if content is None else json.dumps(content)


def _proposal(value):
    if isinstance(value, str):
        try:
            return json.loads(value)
        except ValueError:
            return value
    return value


def _does(call: dict, tool: str, inp: dict, pwd: str | None) -> bool:
    """R13: whether the call does the step."""
    if call["name"] != tool or not isinstance(call["input"], dict):
        return False
    if tool == "Bash" and call["input"].get("run_in_background") is True:
        return False
    for k, v in inp.items():
        if k not in call["input"]:
            return False
        got = call["input"][k]
        if k in ("file_path", "path") and isinstance(v, str) and not v.startswith("/"):
            if pwd is None or got != f"{pwd}/{v}":
                return False
        elif k == "proposal":
            if _proposal(got) != _proposal(v):
                return False
        elif got != v:
            return False
    return True


def _pattern(text: str) -> re.Pattern:
    out = []
    for part in re.split(r"(\*\*|\*)", text):
        out.append(".*" if part == "**" else "[^/]*" if part == "*" else re.escape(part))
    return re.compile("".join(out), re.S)


def _pairs(row: dict) -> list[tuple[str, str]]:
    return [tuple(p.split("=", 1)) if "=" in p else (p, "") for p in (row.get("assert") or "").split(";") if p]


def _value_holds(value: str, cell: str) -> bool:
    return cell.startswith(value[:-1]) if value.endswith("*") else cell == value


def _matches(row: dict, out: dict, output: str) -> bool:
    """R8-R9: whether a row of the table matches an output row of its scope."""
    if row.get("path") and not _pattern(row["path"]).fullmatch(out.get("path") or ""):
        return False
    if row.get("kind"):
        column = {"writes": "types", "denials": "kind"}.get(output)
        if column is None or out.get(column) != row["kind"]:
            return False
    for column, value in _pairs(row):
        cell = out.get(column)
        if cell is None or not _value_holds(value, cell):
            return False
    return True


def _holds_json(cj: dict, key: str, value: str) -> bool:
    node = cj
    for part in key.split("."):
        if not isinstance(node, dict) or part not in node:
            return False
        node = node[part]
    if value == "+" and isinstance(node, list):
        return len(node) > 0
    return _value_holds(value, node if isinstance(node, str) else json.dumps(node))


def _count_holds(count: str, n: int) -> bool:
    count = (count or "").strip()
    if count == "+":
        return n >= 1
    if count == "*":
        return True
    return count.isdigit() and n == int(count)


def main(argv: list[str] | None = None) -> int:
    """The command lines of the module docstring, with the study's Setup: print each disagreement,
    one line each, and return 0 with none, 1 with some, 2 on a refusal or on any other exception (an
    input it cannot read), its reason on stderr."""
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--copy", action="store_true")
    ap.add_argument("paths", nargs="+", type=Path)
    ap.add_argument("--results", type=Path, default=RESULTS)
    args = ap.parse_args(argv)
    if len(args.paths) != (3 if args.copy else 2):
        ap.error("compare.py <attempt> <classified>, or --copy <copy> <classified copy> <classified original>")
    setup = Setup()
    try:
        out = compare_copy(*args.paths, results=args.results, setup=setup) if args.copy else \
            compare(*args.paths, results=args.results, setup=setup)
    except Refused as exc:
        print(exc.reason, file=sys.stderr)
        return 2
    except Exception as exc:                                                 # noqa: BLE001  (R11: an input it cannot read)
        print(f"R11: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    report = _read_json(out / "comparison.json")
    for d in report["disagreements"]:
        print(json.dumps(d, sort_keys=True))
    print(out)
    return 1 if report["disagreements"] else 0


if __name__ == "__main__":
    sys.exit(main())
