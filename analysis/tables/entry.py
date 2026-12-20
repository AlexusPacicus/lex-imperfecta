"""specs/tables.md R1–R8 (detail 1–3, 6): the command, its refusals and its output folder.

`main(argv, setup)` parses detail 2's command, checks detail 3's refusals in their order through
`frozen.load` and `releases.check`, and writes `<root>/tables-<commit>/` with `inputs.json`
(detail 6) under a temporary name, then renamed. Cycle 1 writes no table.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import sys
import tempfile
import traceback
from dataclasses import dataclass
from pathlib import Path

from tables import Refused
from tables import frozen, releases
from tables.frozen import git, head_file, sha256

ANALYSIS = Path(__file__).resolve().parents[1]
REPO = ANALYSIS.parent
RESULTS = Path.home() / "Documents" / "NGI" / "lex-imperfecta-results"      # detail 2: matrix.py's default
STAGES = ("enumerate", "instrument", "results", "sensitivity")               # R6
RELEASES = releases.RELEASES                                                 # detail 2, 3: <prefix>-<commit>
ROOTS = releases.ROOTS                                                       # detail 2
COMMITTED = ("analysis", "protocol", "bank", "FIXED.md")                     # detail 3
GIT_ENV = frozen.GIT_ENV
SPEC = "specs/tables.md"


@dataclass
class Setup:
    """The study's repository (detail 1): its HEAD gives `<commit>`, the frozen code, the schedule
    and the specification's hash. The tests build their own."""
    repo: Path = REPO


def _parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="tables", description="The companion tables of lex-imperfecta "
                                                             "(specs/tables.md).")
    stages = ap.add_subparsers(dest="stage", required=True)
    stages.add_parser("enumerate").add_argument("--results", type=Path, default=RESULTS)
    for stage in STAGES[1:]:
        p = stages.add_parser(stage)
        for name in RELEASES + ROOTS:
            p.add_argument(f"--{name}", type=Path, required=True)
        p.add_argument("--results", type=Path, default=RESULTS)
    return ap


def main(argv: list[str] | None = None, setup: Setup | None = None) -> int:
    """Detail 2: exit 0 written (stdout the folder's path), 2 refused (stderr `tables: refused:
    <reason>`, nothing written), 3 an error of its own (a traceback, nothing left under the output
    folder's name)."""
    args = _parser().parse_args(argv)
    try:
        folder = run(args, setup or Setup())
    except Refused as exc:
        print(f"tables: refused: {exc}", file=sys.stderr)
        return 2
    except Exception:                               # noqa: BLE001 - detail 2: exit 3
        traceback.print_exc()
        return 3
    print(folder)
    return 0


def run(args, setup: Setup) -> Path:
    """Detail 3's refusals in order, then detail 6's folder; returns the folder."""
    repo = Path(setup.repo)
    head = git(repo, "rev-parse", "--verify", "HEAD^{commit}")
    if head.returncode != 0:
        raise Refused(f"no commit in {repo}")
    head = head.stdout.decode().strip()
    short = git(repo, "rev-parse", "--short=7", "HEAD").stdout.decode().strip()
    status = git(repo, "status", "--porcelain=v1", "-z", "--untracked-files=all", "--", *COMMITTED)
    if status.returncode != 0:
        raise Refused(f"git status failed in {repo}")
    for entry in status.stdout.decode("utf-8", "replace").split("\0"):
        if entry.strip() and "__pycache__" not in entry[3:].split("/"):
            raise Refused(f"uncommitted change under {', '.join(COMMITTED)} in {repo}: {entry[3:]}")
    matrix, info = frozen.load(repo)

    results = Path(args.results)
    root = results.resolve()
    given = [repo] + [Path(getattr(args, name)) for name in RELEASES + ROOTS if hasattr(args, name)]
    for other in given:
        other = other.resolve()
        if root == other or other in root.parents:
            raise Refused(f"the results root {results} is or lies inside {other}")
    folder = results / f"tables-{short}"
    if folder.exists() or folder.is_symlink():
        raise Refused(f"{folder} exists; outputs are never overwritten")

    spec = head_file(repo, SPEC)
    files = dict(info["files"])
    if spec is not None:
        files[f"S1/{SPEC}"] = sha256(spec)
    checked = {"releases": {}, "files": {}, "segment": None}
    if args.stage != "enumerate":
        checked = releases.check(setup, args, matrix)
    files.update(checked["files"])
    inputs = {"stage": args.stage, "commit": head, "python": platform.python_version(),
              "spec_sha256": None if spec is None else sha256(spec),
              "matrix_sha256": info["matrix_sha256"], "margin_sha256": info["margin_sha256"],
              "segment": checked["segment"], "releases": checked["releases"], "files": dict(sorted(files.items()))}
    outputs = {"inputs.json": (json.dumps(inputs, indent=1, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")}

    results.mkdir(parents=True, exist_ok=True)
    temporary = Path(tempfile.mkdtemp(prefix=f".tables-{short}-", dir=results))
    try:
        for name, data in outputs.items():
            (temporary / name).write_bytes(data)
        if folder.exists() or folder.is_symlink():
            raise Refused(f"{folder} exists; outputs are never overwritten")
        os.rename(temporary, folder)
    except BaseException:
        shutil.rmtree(temporary, ignore_errors=True)
        raise
    return folder
