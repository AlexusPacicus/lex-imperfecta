"""Prepares the code under test (specs/case.md). SKELETON for the red phase: the interface only;
it writes nothing, so each test of section 7 fails in its own assertion."""
from __future__ import annotations

from pathlib import Path

PIN = "a17b139503f172917363d99826eb84f7d8acabf0"


def prepare(ests: Path, root: Path, *, force: bool = False, commit: str = PIN,
            check_committed: bool = True) -> dict[str, str]:
    return {}
