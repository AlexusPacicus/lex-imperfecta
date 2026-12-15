#!/usr/bin/env python3
"""The human review packages of lex-imperfecta (`specs/review_packages.md`): draws the §10 sample,
builds the packages of the two passes, validates and locks the forms, joins the automatic values
after the locks and lets the order be verified. This cycle implements the draw (R1, R2, R3, I3);
the other commands come in later cycles.

    python3 analysis/review_packages.py draw [--key-root <root>] [--review-root <root>]

Standard library only, Python 3.11.6.

Output of `draw` (R3), `<key root>/draw.json`, UTF-8: json.dumps(DRAW_OBJECT, indent=2,
sort_keys=True, ensure_ascii=False) and a final newline, where DRAW_OBJECT is
{"seed": SEED, "schedule_sha256": the SHA-256 of `protocol/schedule.csv`'s bytes, "commit": the full
HEAD of Setup.repo, "python": platform.python_version(), "permutations": {condition: [row, ...]}}:
for each condition of CONDITIONS, in that order, one `random.Random(SEED)` instance (never
reseeded) gives `rng.sample(ids, len(ids))`, `ids` the condition's rows of the schedule as integers
sorted ascending. The command prints only the SHA-256 of `draw.json`'s bytes, one line, lowercase
hexadecimal, and exits 0; a refusal is printed to stderr, exit 2, nothing written.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import platform
import random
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


def main(argv: list[str] | None = None, setup: Setup | None = None) -> int:
    """`python3 analysis/review_packages.py draw [--key-root <root>] [--review-root <root>]`:
    prints the SHA-256 of `draw.json` and returns 0, or prints the refusal to stderr and returns 2
    (R2: no row, permutation or path is printed)."""
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="command", required=True)
    d = sub.add_parser("draw")
    d.add_argument("--key-root", type=Path)
    d.add_argument("--review-root", type=Path)
    args = ap.parse_args(argv)
    setup = setup or Setup()
    if args.key_root is not None:
        setup.key_root = args.key_root
    if args.review_root is not None:
        setup.review_root = args.review_root
    try:
        _, digest = draw(setup)
    except Refused as refusal:
        print(f"review_packages: {refusal}", file=sys.stderr)
        return 2
    print(digest)
    return 0


if __name__ == "__main__":
    sys.exit(main())
