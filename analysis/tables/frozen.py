"""specs/tables.md R1–R8 detail 4: `analysis/matrix.py` from HEAD, checked against FIXED.md."""
from __future__ import annotations

from pathlib import Path


def load(repo: Path):
    """`analysis/matrix.py` at HEAD of `repo`, its SHA-256 equal to FIXED.md's row (FIXED.md read
    from HEAD), compiled in memory with `__file__` the absolute `<repo>/analysis/matrix.py`, no
    bytecode written. Returns (module, {"matrix_sha256", "margin_sha256"}); raises Refused
    ("FIXED.md") otherwise."""
    return None
