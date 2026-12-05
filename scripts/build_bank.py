#!/usr/bin/env python3
"""Builds the bank of mutants of specs/bank.md, in two passes.

    python3 scripts/build_bank.py --measure [--root <folder>] [--cosmic-ray <bin>] [--workers N]
    python3 scripts/build_bank.py --freeze [--root <folder>]

`--root` is the study's repository (default): it holds `case/`, `reference/`, `FIXED.md`,
`versions.txt` and the hand-written inputs `bank/rules.csv`, `bank/cosmic-ray.toml` and
`bank/pytest.ini`; the author writes `bank/review.csv` between the passes. Stops with `SystemExit`
and a non-zero code, writing nothing, on any failure of section 3. Standard library only, besides
the cosmic-ray executable (generating and applying mutants) and pytest (running the suites).

Interface (Engineering):
- a mutant's id is `<line>:<operator>:<occurrence>`, as cosmic-ray names and numbers them;
- `bank/mutants.csv` columns: `id,line,rule,operator,occurrence,kept,reference,calling,kept_calling,
  killers,fate,reason,class`. Each suite's outcome is `killed`, `survived` or `timeout`; `killers` is
  the SHA-256 of the sorted node ids of the reference suite that fail, one per line (empty when
  none); `fate`, `reason` and `class` are empty after `--measure` and filled by `--freeze`. Fates:
  `bank`, `timeout`, `equivalent`, `calling`. `class` is the id of the class's first mutant, for
  every mutant whose fate is `bank` and that the reference kills;
- `bank/review.csv` columns: `id,fate,reason`, fate `equivalent` or `timeout`.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SUITES = ("kept", "reference", "calling", "kept_calling")
RULES = ("General rule", "Adverbs in -mente", "Classification", "Hyphenated compounds", "Contract")
TIMEOUT = 30.0


@dataclass(frozen=True)
class Mutant:
    id: str
    line: int
    rule: str
    operator: str
    occurrence: int


def read_rules(path: Path) -> list[tuple[int, int, str]]:
    """`bank/rules.csv` as (first, last, rule) rows."""
    raise NotImplementedError


def check_inputs(root: Path, *, check_committed: bool = True) -> dict[str, str]:
    """R2: stops unless `case/` and `reference/` have their FIXED.md hashes, Python and pytest are
    those of `versions.txt`, cosmic-ray is 8.9.0, and `scripts/` has no uncommitted change. Returns
    the hashes of the inputs."""
    raise NotImplementedError


def enumerate_mutants(root: Path, cosmic_ray: str) -> list[Mutant]:
    """R1: the mutants cosmic-ray makes with `bank/cosmic-ray.toml` on the lines of `bank/rules.csv`,
    sorted by id."""
    raise NotImplementedError


def layout(root: Path, dest: Path) -> Path:
    """R4: a fresh copy at `dest` laid out as `silabas/`, `tests/`, `reference/`, `calling/`, each test
    folder with its own `data/`, and `pytest.ini` from `bank/`. Returns `dest`."""
    raise NotImplementedError


def run_suite(tree: Path, suite: str, timeout: float = TIMEOUT) -> tuple[str, list[str]]:
    """R3, R4: runs one suite of `SUITES` in a laid-out copy; returns its outcome and the node ids
    that fail."""
    raise NotImplementedError


def clean(rows: list[dict], review: dict[str, tuple[str, str]]) -> list[dict]:
    """R6: fills `fate`, `reason` and `class` of the measured rows, given `bank/review.csv` as
    {id: (fate, reason)}. Stops if a timed-out mutant is not confirmed, or if the review names a
    mutant that does not exist, or names as equivalent a mutant the reference kills."""
    raise NotImplementedError


def counts(rows: list[dict]) -> dict:
    """R7, R8: on the cleaned rows, per rule and overall: mutants, floor, reference, calling, the same
    with one mutant per class, and whether each rule enters the breadth count. Stops if the
    separation fails overall, or if kept+calling kills other than the floor."""
    raise NotImplementedError


def measure(root: Path = REPO, *, cosmic_ray: str | None = None, workers: int = 4,
            check_committed: bool = True, timeout: float = TIMEOUT) -> list[dict]:
    """First pass (R9): writes `bank/mutants.csv` and `bank/timings.json`, prints what the author
    reviews. Returns the rows."""
    raise NotImplementedError


def freeze(root: Path = REPO, *, check_committed: bool = True) -> dict[str, str]:
    """Second pass (R9, R10): cleans with `bank/review.csv`, rewrites `bank/mutants.csv`, writes
    `bank/bank.json`, and prints and returns the eight hashes of section 3."""
    raise NotImplementedError


def main(argv: list[str] | None = None) -> int:
    raise NotImplementedError


if __name__ == "__main__":
    raise SystemExit(main())
