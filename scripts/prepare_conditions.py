#!/usr/bin/env python3
"""Prepares the four conditions of specs/conditions.md: copies the kit the author installed, builds the
templates of A, B-hook, B-md and C, takes the rule lines from C's announcement, checks "Part by part",
and prints the hash of `conditions/`.

    python3 scripts/prepare_conditions.py --installed <folder> --actuarii <clone> [--root <folder>]

It never runs Actuarii's installer. Stops with `SystemExit` and a non-zero code, writing nothing, on any
failure. Standard library only.

Interface (Engineering):
- `conditions/` holds `kit/`, `A/`, `B-hook/`, `B-md/`, `C/`, `rule-lines.txt`, `announcement.txt` and
  `provenance.json`; C's git hooks are in `C/git-hooks/`;
- `check_*` functions stop (`SystemExit`) on a failure; `parity` returns the breaches of R7, empty
  when there are none.
"""
from __future__ import annotations

from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
ACTUARII_PIN = "73eaf2b4a79cb9ceef63d6c5b717f48d233c9bf6"
CONDITIONS = ("A", "B-hook", "B-md", "C")
REMOVED_DENY = ("Bash(rm *)", "Bash(python3 -c *)", "Bash(python3 -m *)")
ADDED_DENY = ("Task", "Agent")
TOKENS = ("sk-ant-", "ghp_", "github_pat_")


def check_installed(installed: Path, actuarii: Path) -> None:
    """R2.1-R2.3: the installed folder's history and tree, the kit files against 73eaf2b, and the
    generated files against what the installer makes."""
    raise NotImplementedError


def check_study_repository(root: Path) -> None:
    """R2.4: no uncommitted change and no git hook but git's samples in the study's repository."""
    raise NotImplementedError


def check_clean(paths: list[Path], home: Path) -> None:
    """R2.5: no file holds `home` or a token of `TOKENS`, and none is a symbolic link."""
    raise NotImplementedError


def settings(installed: dict) -> tuple[dict, dict]:
    """R4: (the common settings, C's settings) from the installer's `.claude/settings.json`."""
    raise NotImplementedError


def cut_rule_lines(announcement: str) -> str:
    """R6: the announcement's lines from the first to the first whose stripped text is `tests/**`, each
    ending in LF. Stops when there is no such line."""
    raise NotImplementedError


def announce(folder: Path) -> str:
    """R6: runs the kit's announcement hook in a folder assembled as C, as the client runs it."""
    raise NotImplementedError


def parity(conditions: Path) -> list[str]:
    """R7: the breaches of "Part by part" in a `conditions/` folder."""
    raise NotImplementedError


def prepare(installed: Path, actuarii: Path, root: Path = REPO, *, check_committed: bool = True) -> str:
    """R1-R8: writes `root/conditions/`, prints and returns its hash."""
    raise NotImplementedError


def main(argv: list[str] | None = None) -> int:
    raise NotImplementedError


if __name__ == "__main__":
    raise SystemExit(main())
