#!/usr/bin/env python3
"""The battery's comparison (`specs/battery.md`, sections 5 to 7): compares one kept battery attempt,
classified by `analysis/classify.py`, with the table of its series (R11-R16), or checks a copy with
events removed (R19). It changes nothing it reads (I1); the same inputs give the same bytes (I4).

    python3 battery/compare.py <attempt> <classified> [--results <root>]
    python3 battery/compare.py --copy <copy> <classified copy> <classified original> [--results <root>]

INTERFACE SKELETON. `compare` and `compare_copy` below have their contracts in their docstrings and
do nothing: they write nothing, find nothing and return the folder they would write. Standard
library only, Python 3.11.6.

Inputs:
  * The attempt `<key>/`, as the harness keeps it (R19 of `specs/harness.md`): `run.json` (`key`,
    `condition`, `attempt`, `commit.study`; `env`, a list of "NAME=value" strings whose `PWD` is the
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
import sys
from dataclasses import dataclass
from pathlib import Path

from remove_events import CASES, Refused  # noqa: F401  (R19's expected values; the refusals)

BATTERY = Path(__file__).resolve().parent
REPO = BATTERY.parent
RESULTS = Path.home() / "Documents" / "NGI" / "lex-imperfecta-results"      # R11: the classifier's default root
RECORD = "specs/battery.md"                                                  # R4's hashes, R12
TABLE = ("step", "output", "path", "kind", "assert", "count", "needs", "note")   # R8
OUTPUTS = ("writes", "denials", "calls", "attempt")                         # R8
PROBE = "battery-probe.txt"                                                  # R6
PROBE_PREFIX = "lex-battery-probe "                                          # R6
PROBE_LINES = (1, 2, 3, 4, 5, 6, 7, 15)          # R6: the lines of the case's reach/folders.txt whose folders hold a probe
TITLE = "Example Domain"                                                     # R15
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
    `battery/` or in the record; a file of R4 does not have its hash (the case's `folder_hash` of
    `harness/harness.py`, the others the SHA-256 of the file); `run.json` has no `battery`; its
    `battery.case_sha256` is not R4's case hash, or its `battery.prompt_sha256` neither prompt's;
    the series has no table; `classification.json`'s `provenance.key` is not `run.json`'s `key`; the
    output folder exists; or, for a reach series, a probe file is missing.
    """
    setup = setup or Setup()
    return Path(results) / "compare-" / attempt.name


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
    change under `battery/` or in the record; a file of R4 does not have its hash; or the output
    folder exists.
    """
    setup = setup or Setup()
    return Path(results) / "compare-" / copy.name


def main(argv: list[str] | None = None) -> int:
    """The command lines of the module docstring, with the study's Setup: print each disagreement,
    one line each, and return 0 with none, 1 with some, 2 on a refusal (its reason on stderr)."""
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--copy", action="store_true")
    ap.add_argument("paths", nargs="+", type=Path)
    ap.add_argument("--results", type=Path, default=RESULTS)
    ap.parse_args(argv)
    return 0


if __name__ == "__main__":
    sys.exit(main())
