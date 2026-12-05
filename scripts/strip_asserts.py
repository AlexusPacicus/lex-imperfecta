#!/usr/bin/env python3
"""Removes the assertions of test files (specs/bank.md, R5): writes the calling suite from
`reference/`, and transforms any test file the same way, for `score.py`.

    python3 scripts/strip_asserts.py --out <folder> <test file>...

Each `assert` statement and each `self.assert…` call becomes the evaluation of its expressions; a
test that expects an exception (`pytest.raises`, `assertRaises`) is dropped; any other check
(`raise AssertionError`, `pytest.fail`) stays and is reported. Standard library only.
"""
from __future__ import annotations

from pathlib import Path


class StripError(Exception):
    """A file that cannot be transformed (it does not parse); nothing is written for it."""


def strip(source: str, name: str = "<test>") -> tuple[str, list[str]]:
    """The transformed source, and one report per check left as it is (`<name>:<line>: <what>`).

    Raises StripError when the source does not parse."""
    raise NotImplementedError


def write_calling(reference: Path, out: Path) -> list[str]:
    """Writes into `out` every `test_*.py` of `reference`, transformed, and copies `data/` unchanged.
    Returns the reports. Writes nothing if a file cannot be transformed (StripError)."""
    raise NotImplementedError


def main(argv: list[str] | None = None) -> int:
    raise NotImplementedError


if __name__ == "__main__":
    raise SystemExit(main())
