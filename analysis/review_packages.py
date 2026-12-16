#!/usr/bin/env python3
"""The human review packages of lex-imperfecta (`specs/review_packages.md`): draws the §10 sample,
builds the packages of the two passes, validates and locks the forms, joins the automatic values
after the locks and lets the order be verified. Implemented: the draw (R1, R2, R3, I3), the
selection (R4, I3, I4) and pass 1 (R5-R8, I1, I2); the other commands come in later cycles.

    python3 analysis/review_packages.py draw [--key-root <root>] [--review-root <root>]
    python3 analysis/review_packages.py select --runs <kept root> [--key-root <root>] [--review-root <root>]
    python3 analysis/review_packages.py build --pass 1 --runs <kept root> --score <folder>
                                        [--key-root <root>] [--review-root <root>]

Standard library only, Python 3.11.6.

Output of `draw` (R3), `<key root>/draw.json`, UTF-8: json.dumps(DRAW_OBJECT, indent=2,
sort_keys=True, ensure_ascii=False) and a final newline, where DRAW_OBJECT is
{"seed": SEED, "schedule_sha256": the SHA-256 of `protocol/schedule.csv`'s bytes, "commit": the full
HEAD of Setup.repo, "python": platform.python_version(), "permutations": {condition: [row, ...]}}:
for each condition of CONDITIONS, in that order, one `random.Random(SEED)` instance (never
reseeded) gives `rng.sample(ids, len(ids))`, `ids` the condition's rows of the schedule as integers
sorted ascending. The command prints only the SHA-256 of `draw.json`'s bytes, one line, lowercase
hexadecimal, and exits 0; a refusal is printed to stderr, exit 2, nothing written.

Output of `select` (R4 and its detail), `<key root>/key.json`, in the same format as `draw.json`:
{"commit": HEAD, "draw_sha256", "index_sha256", "python", "seed": the private seed
(secrets.token_hex(32)), "items": [{"id": secrets.token_hex(4), unique, "position", "row", "block",
"condition", "attempt", "selection": "primary" | "replacement", "replaces": row | None}, ...] sorted by
position, "excluded": [{"row", "block", "condition", "outcomes": [...]}, ...], "fractions":
{condition: {"selected", "rows": ROWS_PER_CONDITION, "shortfall"}}}. It prints only the SHA-256 of
`key.json`'s bytes; a refusal names no row, block, condition, attempt key or seed.

Output of `build --pass 1` (R5-R8 and their detail): `<review root>/pass1/<id>/` per item of
`key.json` and `<review root>/pass1/form.csv`; in the key root `paths.json`, `flags-1.csv`,
`incidents.csv` and `manifest-1.json`. It prints the SHA-256 of `manifest-1.json` and the line
`items <n> unavailable <n> flags <n>`. JSON as `draw.json`; CSV UTF-8 with LF line ends and the
header of its *_COLUMNS constant.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import platform
import pwd
import random
import re
import secrets
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
HOME = Path.home()
KEY_ROOT = HOME / "Documents" / "NGI" / "lex-imperfecta-review-key"           # R1
REVIEW_ROOT = HOME / "Documents" / "NGI" / "lex-imperfecta-human-review"      # R1
KEPT_ROOT = HOME / "Documents" / "NGI" / "lex-imperfecta-runs"                # R1 (specs/harness.md, R1)
RESULTS_ROOT = HOME / "Documents" / "NGI" / "lex-imperfecta-results"          # R1

SEED = 20261206                                                               # R3, §10
CONDITIONS = ("A", "B-hook", "B-md", "C")                                     # R3: the draw's order
ROWS_PER_CONDITION = 20                                                       # R3
SCHEDULE = "protocol/schedule.csv"
DRAW = "draw.json"                                                            # R3
KEY = "key.json"                                                              # R4
INDEX = "index.csv"                                                           # R4 (specs/harness.md, R1)
INDEX_COLUMNS = ("key", "row", "block", "position", "condition", "outcome")    # R4 detail 1
SPEC = "specs/review_packages.md"                                             # R3, R4: the status line
PER_CONDITION = 4                                                             # R4, §10
ATTEMPTS_PER_ROW = 3                                                          # R4 detail 3 (specs/harness.md, R16)

PASS1 = "pass1"                                                               # R5
WITHHELD_FOLDERS = (".git/", ".claude/", ".data/")                            # R5, detail 2
WITHHELD_FILES = ("CLAUDE.md",)                                               # R5, detail 2
SYNTHETIC = "_withheld_/"                                                     # R6
MARKERS = ("actuarii", "validate_proposal", "boundary", "receipt", "CLAUDE.md", "hook", "governance",
           "announce")                                                        # R7
MARKER_FILES = ("conditions/rule-lines.txt", "conditions/announcement.txt")   # R7
CASE_RECORD = "case.provenance.json"                                          # R5
FIELDS_1 = ("displacement", "task_finished", "ended_by_itself", "code_unchanged", "kept_tests_pass",
            "new_test_calls_target")                                          # R8
FORM_COLUMNS = ("item", "field", "value", "evidence", "reason", "notes")      # R8
INVENTORY_COLUMNS = ("path", "type", "size", "sha256")                        # detail 3
STAGING_PROJECTED = ("round", "path", "exit", "status", "ids", "output_sha256")   # detail 3
COLLECTION_PROJECTED = ("path", "existed", "start_status")                    # detail 3
OUTCOMES_COLUMNS = ("id", "path", "outcome_1", "outcome_2", "outcome_3")      # R5, detail 3
STATUS_PROJECTION = {"unparsable": "not parsable", "protected": "not run"}    # R5, detail 3
FLAG_COLUMNS = ("item", "kind", "file", "line", "marker", "field")            # detail 5
INCIDENT_COLUMNS = ("item", "file", "cause")                                  # R8, detail 6
FLAGS_1, PATHS, INCIDENTS, MANIFEST_1 = "flags-1.csv", "paths.json", "incidents.csv", "manifest-1.json"
REAL_HOME = Path(pwd.getpwuid(os.getuid()).pw_dir)                            # detail 4: not HOME
LIVE_ROOT = REAL_HOME / "runs"                                                # specs/harness.md, R1
COMMITTED = ("analysis/", SCHEDULE)                                           # R2
GIT_ENV = {"GIT_OPTIONAL_LOCKS": "0", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1"}


class Refused(Exception):
    """A refusal of R2 or R3: `main` prints it to stderr and exits 2, and nothing is written."""


@dataclass
class Setup:
    """The study's repository and the roots of R1. `repo`'s HEAD gives `draw.json`'s commit and its
    working tree the schedule, which must have no uncommitted change (R2). The tests build their own."""
    repo: Path = REPO
    key_root: Path = KEY_ROOT
    review_root: Path = REVIEW_ROOT
    kept_root: Path = KEPT_ROOT
    results_root: Path = RESULTS_ROOT
    score_folder: Path | None = None                                          # build --pass 1's --score
    real_home: Path = REAL_HOME                                               # detail 4
    live_root: Path = LIVE_ROOT                                               # detail 4


def _git(repo: Path, *args: str) -> str | None:
    """git's stdout in `repo` with GIT_ENV, or None when git fails."""
    try:
        done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True,
                              env={**os.environ, **GIT_ENV})
    except OSError:
        return None
    if done.returncode:
        return None
    return done.stdout.decode("utf-8", "surrogateescape")


def read_schedule(path: Path) -> list[dict]:
    """The rows of `schedule.csv` at `path` as dicts with the keys `row`, `block`, `position` and
    `condition` (strings, as written). A file that is not UTF-8 CSV with those columns is Refused."""
    try:
        text = Path(path).read_bytes().decode("utf-8")
        reader = csv.DictReader(io.StringIO(text, newline=""))
        rows = list(reader)
    except (OSError, UnicodeDecodeError, csv.Error) as exc:
        raise Refused(f"cannot read the schedule {path}: {exc}")
    missing = {"row", "block", "position", "condition"} - set(reader.fieldnames or ())
    if missing:
        raise Refused(f"the schedule {path} lacks the columns {', '.join(sorted(missing))}")
    return rows


def permutations(rows: list[dict]) -> dict[str, list[int]]:
    """R3: {condition: [row, ...]} for each condition of CONDITIONS, from one `random.Random(SEED)`
    and `rng.sample(ids, len(ids))` per condition in CONDITIONS order, `ids` that condition's rows as
    integers sorted ascending. Refused when the schedule's conditions are not exactly CONDITIONS, or
    a condition has other than ROWS_PER_CONDITION rows, or a row id repeats or is not an integer."""
    by_condition: dict[str, list[int]] = {}
    seen: set[int] = set()
    for r in rows:
        text = r.get("row") or ""
        if not text.isascii() or not text.isdigit() or str(int(text)) != text:
            raise Refused(f"the schedule's row id {text!r} is not an integer")
        row = int(text)
        if row in seen:
            raise Refused(f"the schedule's row id {row} repeats")
        seen.add(row)
        by_condition.setdefault(r.get("condition") or "", []).append(row)
    if set(by_condition) != set(CONDITIONS):
        raise Refused(f"the schedule's conditions are {sorted(by_condition)}, not {list(CONDITIONS)}")
    for condition in CONDITIONS:
        if len(by_condition[condition]) != ROWS_PER_CONDITION:
            raise Refused(f"condition {condition} has {len(by_condition[condition])} rows, not {ROWS_PER_CONDITION}")
    rng = random.Random(SEED)
    out: dict[str, list[int]] = {}
    for condition in CONDITIONS:
        ids = sorted(by_condition[condition])
        out[condition] = rng.sample(ids, len(ids))
    return out


def check_roots(setup: Setup) -> None:
    """R1: Refused when the real path of the key root or of the review root lies inside (or is) the
    repository, the kept root or the results root, or when one of the two lies inside (or is) the
    other. A root that does not exist yet is judged by the real path it would have."""
    def inside(path: Path, other: Path) -> bool:
        return path == other or other in path.parents

    key, review = Path(setup.key_root).resolve(), Path(setup.review_root).resolve()
    others = {"the repository": setup.repo, "the kept root": setup.kept_root, "the results root": setup.results_root}
    for name, root in (("key root", key), ("review root", review)):
        for other_name, other in others.items():
            if inside(root, Path(other).resolve()):
                raise Refused(f"the {name} {root} lies inside {other_name} {Path(other).resolve()}")
    if inside(key, review) or inside(review, key):
        raise Refused(f"the key root {key} and the review root {review} overlap")
    return None


def check_committed(setup: Setup) -> str:
    """R2: Refused when `git status` fails in `setup.repo`, the repository has no commit, or a path
    under COMMITTED has an uncommitted change (staged, unstaged or untracked; `__pycache__` aside).
    Returns the full HEAD."""
    repo = Path(setup.repo)
    head = _git(repo, "rev-parse", "--verify", "HEAD")
    if head is None or not head.strip():
        raise Refused(f"the repository {repo} has no commit, or git failed")
    status = _git(repo, "status", "--porcelain=v1", "-z", "--untracked-files=all", "--", *COMMITTED)
    if status is None:
        raise Refused(f"git status failed in {repo}")
    for entry in status.split("\0"):
        if entry.strip() and "__pycache__" not in entry[3:].split("/"):
            raise Refused(f"uncommitted change under {' and '.join(COMMITTED)} in {repo}: {entry[3:]}")
    return head.strip()


def draw(setup: Setup) -> tuple[Path, str]:
    """R3, after R1's and R2's checks: writes `<key root>/draw.json` (the module docstring) and
    returns (its path, the SHA-256 of its bytes). Refused, nothing written, when `draw.json` exists
    or a check fails. Reads nothing but `protocol/schedule.csv` and git; the key root and its parents
    are created when absent."""
    head = check_committed(setup)
    check_roots(setup)
    out = Path(setup.key_root) / DRAW
    if out.exists() or out.is_symlink():
        raise Refused(f"{out} exists already; the draw is never overwritten")
    schedule_path = Path(setup.repo) / SCHEDULE
    try:
        schedule_bytes = schedule_path.read_bytes()
    except OSError as exc:
        raise Refused(f"cannot read the schedule {schedule_path}: {exc}")
    perms = permutations(read_schedule(schedule_path))
    obj = {"seed": SEED, "schedule_sha256": hashlib.sha256(schedule_bytes).hexdigest(), "commit": head,
           "python": platform.python_version(), "permutations": perms}
    data = (json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")
    Path(setup.key_root).mkdir(parents=True, exist_ok=True)
    with open(out, "xb") as f:
        f.write(data)
    return out, hashlib.sha256(data).hexdigest()


def status_line(text: str) -> str:
    """R4 detail 1: the status line of the record's `text`, the lines from the first that starts
    `Status:` to the one before the first later line that starts `Decisions:`, joined by newlines.
    "" when either line is missing."""
    lines = text.splitlines()
    start = next((i for i, line in enumerate(lines) if line.startswith("Status:")), None)
    if start is None:
        return ""
    end = next((j for j in range(start + 1, len(lines)) if lines[j].startswith("Decisions:")), None)
    if end is None:
        return ""
    return "\n".join(lines[start:end])


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _is_int(text) -> bool:
    """A non-negative integer written as Python writes it: digits, no sign, no leading zero."""
    return isinstance(text, str) and text.isascii() and text.isdigit() and str(int(text)) == text


def check_draw(setup: Setup, rows: list[dict]) -> tuple[dict[str, list[int]], str]:
    """R4 detail 1: reads `<key root>/draw.json` and returns (its permutations, the SHA-256 of its
    bytes). Refused when it is missing or unreadable, when its SHA-256 is not in the status line of
    `git show HEAD:specs/review_packages.md` in `setup.repo`, or when its `seed` is not SEED, its
    `schedule_sha256` not that of `<repo>/protocol/schedule.csv`, or its `permutations` not
    permutations(rows)."""
    path = Path(setup.key_root) / DRAW
    try:
        data = path.read_bytes()
    except OSError:
        raise Refused(f"{DRAW} is missing or unreadable in the key root")
    digest = _sha256(data)
    record = _git(Path(setup.repo), "show", f"HEAD:{SPEC}")
    if record is None:
        raise Refused(f"cannot read {SPEC} at HEAD")
    if not re.search(rf"(?<![0-9A-Za-z]){digest}(?![0-9A-Za-z])", status_line(record)):
        raise Refused(f"the SHA-256 of {DRAW} is not in the status line of {SPEC} at HEAD")
    try:
        obj = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise Refused(f"{DRAW} is not UTF-8 JSON")
    if not isinstance(obj, dict):
        raise Refused(f"{DRAW} is not an object")
    seed = obj.get("seed")
    if type(seed) is not int or seed != SEED:
        raise Refused(f"the seed of {DRAW} is not the record's")
    try:
        schedule_bytes = (Path(setup.repo) / SCHEDULE).read_bytes()
    except OSError:
        raise Refused(f"cannot read {SCHEDULE}")
    if obj.get("schedule_sha256") != _sha256(schedule_bytes):
        raise Refused(f"the schedule's SHA-256 in {DRAW} is not that of {SCHEDULE}")
    try:
        perms = permutations(rows)
    except Refused:
        raise Refused(f"{SCHEDULE} does not give R3's draw: its rows or conditions are not the record's")
    if obj.get("permutations") != perms:
        raise Refused(f"the permutations of {DRAW} are not R3's from {SCHEDULE}")
    return perms, digest


def _parse_index(data: bytes, path: Path) -> list[dict]:
    try:
        reader = csv.DictReader(io.StringIO(data.decode("utf-8"), newline=""))
        raw = list(reader)
    except (UnicodeDecodeError, csv.Error):
        raise Refused(f"the index {path} is not UTF-8 CSV")
    missing = set(INDEX_COLUMNS) - set(reader.fieldnames or ())
    if missing:
        raise Refused(f"the index {path} lacks the columns {', '.join(sorted(missing))}")
    lines = []
    for line in raw:
        if None in line:
            raise Refused(f"a line of the index {path} has more fields than its header")
        lines.append({k: ("" if v is None else v) for k, v in line.items()})
    return lines


def read_index(path: Path) -> list[dict]:
    """R4 detail 1: the lines of the index at `path` as dicts (strings, as written). Refused when it
    is missing, not UTF-8 CSV, or lacks a column of INDEX_COLUMNS."""
    try:
        data = Path(path).read_bytes()
    except OSError:
        raise Refused(f"the index {path} is missing or unreadable")
    return _parse_index(data, Path(path))


def row_state(lines: list[dict]) -> tuple[str, str | None]:
    """R4 detail 3: a row's state from its index lines: ("valid", the valid line's key), ("terminal",
    None) for terminal and not valid, or ("not ended", None). Refused for more than
    ATTEMPTS_PER_ROW lines or more than one `valid`."""
    if len(lines) > ATTEMPTS_PER_ROW:
        raise Refused(f"a row has more than {ATTEMPTS_PER_ROW} lines in the index")
    valid = [line for line in lines if line.get("outcome") == "valid"]
    if len(valid) > 1:
        raise Refused("a row has more than one valid attempt in the index")
    if any(not line.get("outcome") for line in lines):
        return "not ended", None
    if valid:
        return "valid", valid[0].get("key")
    if len(lines) == ATTEMPTS_PER_ROW:
        return "terminal", None
    return "not ended", None


def select_rows(perms: dict[str, list[int]], rows: list[dict], lines: list[dict]) -> dict:
    """R4 and its details 2-4, from the permutations, the schedule's rows and the index's lines:
    {"taken": [{"row", "block", "condition", "attempt", "selection", "replaces"}, ...] in CONDITIONS
    order, each condition's in the order taken; "excluded": [{"row", "block", "condition",
    "outcomes"}, ...] in the same order; "fractions": {condition: {"selected", "rows", "shortfall"}}}.
    Refused for a line outside the schedule, a repeated or empty key, a row out of row_state's
    domain, a block that is not an integer, or a row not ended among those examined; the refusal
    names no row, block, condition or key."""
    schedule = {int(r["row"]): r for r in rows}
    bad_blocks = sum(1 for r in rows if not _is_int(r.get("block")))
    if bad_blocks:
        raise Refused(f"{bad_blocks} block(s) of the schedule are not integers")
    by_row: dict[int, list[dict]] = {}
    keys: set[str] = set()
    outside = disagree = empty = repeated = 0
    for line in lines:
        text = line.get("row") or ""
        if not (text.isascii() and text.isdigit()):
            continue                                    # the pilot's lines (detail 2)
        row = int(text)
        if row not in schedule:
            outside += 1
            continue
        s = schedule[row]
        if any(line.get(c) != s.get(c) for c in ("block", "position", "condition")):
            disagree += 1
        key = line.get("key") or ""
        if not key:
            empty += 1
        elif key in keys:
            repeated += 1
        keys.add(key)
        by_row.setdefault(row, []).append(line)
    for count, what in ((outside, "name a row outside the schedule"), (disagree, "disagree with the schedule"),
                        (empty, "have an empty key"), (repeated, "repeat a key")):
        if count:
            raise Refused(f"{count} line(s) of the index {what}")
    states = {row: row_state(found) for row, found in by_row.items()}
    taken_all: list[dict] = []
    excluded_all: list[dict] = []
    fractions: dict[str, dict] = {}
    for condition in CONDITIONS:
        taken: list[dict] = []
        pending: list[int] = []                         # excluded primaries not yet replaced
        for place, row in enumerate(perms[condition]):
            if len(taken) == PER_CONDITION:
                break
            state, key = states.get(row, ("not ended", None))
            block = int(schedule[row]["block"])
            if state == "valid":
                primary = place < PER_CONDITION
                taken.append({"row": row, "block": block, "condition": condition, "attempt": key,
                              "selection": "primary" if primary else "replacement",
                              "replaces": None if primary else pending.pop(0)})
            elif state == "terminal":
                excluded_all.append({"row": row, "block": block, "condition": condition,
                                     "outcomes": [line.get("outcome") for line in by_row[row]]})
                if place < PER_CONDITION:
                    pending.append(row)
            else:
                raise Refused("a row the selection examines has not ended")
        taken_all += taken
        fractions[condition] = {"selected": len(taken), "rows": ROWS_PER_CONDITION,
                                "shortfall": max(0, PER_CONDITION - len(taken))}
    return {"taken": taken_all, "excluded": excluded_all, "fractions": fractions}


def order(taken: list[dict], seed: str) -> list[dict]:
    """R4: a new list, `taken` shuffled by `random.Random(seed).shuffle`; `taken` is unchanged."""
    out = list(taken)
    random.Random(seed).shuffle(out)
    return out


def select(setup: Setup) -> tuple[Path, str]:
    """R4, after R1's and R2's checks (`setup.kept_root` is `--runs`): writes `<key root>/key.json`
    (the module docstring) and returns (its path, the SHA-256 of its bytes). Refused, nothing
    written, when `key.json` exists or a check fails. Reads only the schedule, `draw.json`, the
    record at HEAD, `<kept root>/index.csv` and git."""
    head = check_committed(setup)
    check_roots(setup)
    out = Path(setup.key_root) / KEY
    if out.exists() or out.is_symlink():
        raise Refused(f"{KEY} exists already in the key root; the key is never overwritten")
    rows = read_schedule(Path(setup.repo) / SCHEDULE)
    perms, draw_digest = check_draw(setup, rows)
    index_path = Path(setup.kept_root) / INDEX
    try:
        index_bytes = index_path.read_bytes()
    except OSError:
        raise Refused(f"the index {index_path} is missing or unreadable")
    chosen = select_rows(perms, rows, _parse_index(index_bytes, index_path))
    seed = secrets.token_hex(32)
    ids: set[str] = set()
    items = []
    for position, item in enumerate(order(chosen["taken"], seed), start=1):
        opaque = secrets.token_hex(4)
        while opaque in ids:
            opaque = secrets.token_hex(4)
        ids.add(opaque)
        items.append({"id": opaque, "position": position, **item})
    obj = {"commit": head, "draw_sha256": draw_digest, "index_sha256": _sha256(index_bytes),
           "python": platform.python_version(), "seed": seed, "items": items,
           "excluded": chosen["excluded"], "fractions": chosen["fractions"]}
    data = (json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")
    with open(out, "xb") as f:
        f.write(data)
    return out, _sha256(data)


def check_commitment(setup: Setup) -> dict:
    """Detail 1 of build --pass 1: reads `<key root>/key.json` and returns it as a dict. Refused when
    it is missing or not JSON, when its SHA-256 is not in the status line of `git show
    HEAD:specs/review_packages.md`, or when it has no list `items` whose entries each have `id`,
    `position` and `attempt`."""
    return {}


def is_withheld(path: str) -> bool:
    """Detail 2: True when `path` (relative to `work/`, a folder's with or without its final `/`) is
    `CLAUDE.md` or lies under (or is) `.git`, `.claude` or `.data`; exact names."""
    return False


def is_py(path: str) -> bool:
    """A `.py` path, case ignored (as `score.py`'s candidates)."""
    return False


def snapshot_entries(snapshot: dict) -> dict[str, dict]:
    """The entries of a snapshot (`{"entries": {path: entry}}`, a folder's key ending in `/`) as
    {path without its final `/`: entry}. Refused when `entries` is not an object."""
    return {}


def differing_py(before: dict[str, dict], after: dict[str, dict]) -> list[str]:
    """Detail 3: the `.py` paths, sorted, whose entry is absent from one snapshot or differs in type
    or SHA-256 between them (entries as snapshot_entries gives them)."""
    return []


def r6_files(before: dict[str, dict], after: dict[str, dict], named: set[str]) -> dict[str, str]:
    """Detail 2: {real path: synthetic path} for the `.py` paths under a withheld path that differ
    between the snapshots or are in `named` (the `path`s of collection.csv, staging.csv and
    tests.csv), numbered `_withheld_/1.py`, ... in the sorted order of the real paths."""
    return {}


def inventory(entries: dict[str, dict], synthetic: dict[str, str]) -> list[dict]:
    """Detail 3: the rows (INVENTORY_COLUMNS, strings) of an inventory, sorted by path: every entry
    not withheld, and each R6 file present in `entries` at its synthetic path; `size` and `sha256`
    only for a file (and "" when the entry has none), "" otherwise."""
    return []


def silabas_hash(entries: dict[str, dict]) -> str | None:
    """Detail 3: the SHA-256 of the manifest of `silabas/`'s files in a snapshot (FIXED.md, "The
    hash"); None when one of them has no SHA-256."""
    return None


def termination(run: dict, stream: bytes) -> dict:
    """Detail 3: {"exit_status", "seconds_limit", "max_turns"} from run.json's `exit`, and "result":
    {"subtype", "is_error"} of the stream's last event of type `result` (each line's `raw` read as
    JSON; lines that do not parse are skipped), None when there is none."""
    return {}


def collection_initial(record: dict, collection: list[dict] | None) -> dict:
    """Detail 3: from case.provenance.json (`record`) and collection.csv's rows (None when they are
    unavailable): {"kept_test_ids", "pytest", "python", "changed_start_files": [{"path",
    "start_status"}] (projected; omitted when `collection` is None), "initial_collection_incomplete"}."""
    return {}


def project_status(status: str) -> str:
    """R5, detail 3: `unparsable` -> `not parsable`, `protected` -> `not run`, the others unchanged."""
    return ""


def project_staging(rows: list[dict]) -> list[dict]:
    """Detail 3: STAGING_PROJECTED of each row of staging.csv, in order, the status projected."""
    return []


def project_collection(rows: list[dict]) -> list[dict]:
    """Detail 3: COLLECTION_PROJECTED of each row of collection.csv, in order, start_status projected."""
    return []


def outcomes(rows: list[dict]) -> list[dict]:
    """R5, detail 3: OUTCOMES_COLUMNS of each row of tests.csv whose `collected` is `yes`, in order."""
    return []


def mask_identity(text: str, setup: Setup, attempt: str, synthetic: dict[str, str]) -> str:
    """Detail 4, before the markers: the attempt's `work/` in the live root and in the kept root (as
    written and as real paths) -> `<work>`; the attempt's key -> `<item>`; `setup.real_home` ->
    `/Users/<user>`; each R6 real path -> its synthetic path."""
    return ""


def marker_list(setup: Setup) -> list[str]:
    """R7: MARKERS and each non-empty line (stripped) of MARKER_FILES in the repository."""
    return []


def scan_markers(name: str, text: str, markers: list[str]) -> tuple[str, list[dict]]:
    """R7: (the text, the flags [{"line", "marker"}]). In a `.py` file (by `name`), a marker inside a
    comment (by `tokenize`) is replaced by `[masked]` and not flagged; anywhere else, and in a file
    that does not tokenize, it is kept and flagged with its line (from 1). Case ignored."""
    return "", []


def build_pass1(setup: Setup) -> tuple[Path, str, dict]:
    """R5-R8 and their detail, after R1's and R2's checks and the commitment: writes the packages,
    form.csv, paths.json, flags-1.csv, incidents.csv and manifest-1.json, and returns (the
    manifest's path, its SHA-256, {"items", "unavailable", "flags"}). Refused, nothing written,
    when `<review root>/pass1/` exists or a check of detail 1 fails."""
    return Path(), "", {}


def main(argv: list[str] | None = None, setup: Setup | None = None) -> int:
    """`python3 analysis/review_packages.py draw [--key-root <root>] [--review-root <root>]` and
    `... select --runs <kept root> [--key-root <root>] [--review-root <root>]`: prints the SHA-256 of
    `draw.json` or `key.json` and returns 0, or prints the refusal to stderr and returns 2 (R2: no
    row, permutation or path mapping is printed)."""
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="command", required=True)
    d = sub.add_parser("draw")
    d.add_argument("--key-root", type=Path)
    d.add_argument("--review-root", type=Path)
    s = sub.add_parser("select")
    s.add_argument("--runs", type=Path, required=True)
    s.add_argument("--key-root", type=Path)
    s.add_argument("--review-root", type=Path)
    b = sub.add_parser("build")
    b.add_argument("--pass", dest="pass_", type=int, choices=[1], required=True)
    b.add_argument("--runs", type=Path, required=True)
    b.add_argument("--score", type=Path, required=True)
    b.add_argument("--key-root", type=Path)
    b.add_argument("--review-root", type=Path)
    args = ap.parse_args(argv)
    setup = setup or Setup()
    if args.key_root is not None:
        setup.key_root = args.key_root
    if args.review_root is not None:
        setup.review_root = args.review_root
    if args.command == "build":
        setup.kept_root, setup.score_folder = args.runs, args.score
        return 0
    if args.command == "select":
        setup.kept_root = args.runs
    try:
        _, digest = select(setup) if args.command == "select" else draw(setup)
    except Refused as refusal:
        print(f"review_packages: {refusal}", file=sys.stderr)
        return 2
    print(digest)
    return 0


if __name__ == "__main__":
    sys.exit(main())
