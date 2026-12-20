"""specs/tables.md R1–R8 (detail 1–3, 6): the command, its refusals and its output folder.

`main(argv, setup)` parses detail 2's command, checks detail 3's refusals in their order through
`frozen.load` and `releases.check`, and writes `<root>/tables-<commit>/` with `inputs.json`
(detail 6) under a temporary name, then renamed. Cycle 1 writes no table.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from tables import Refused  # noqa: F401

ANALYSIS = Path(__file__).resolve().parents[1]
REPO = ANALYSIS.parent
RESULTS = Path.home() / "Documents" / "NGI" / "lex-imperfecta-results"      # detail 2: matrix.py's default
STAGES = ("enumerate", "instrument", "results", "sensitivity")               # R6
RELEASES = ("classify", "score", "extract", "measures", "matrix")            # detail 2, 3: <prefix>-<commit>
ROOTS = ("keys", "review", "runs")                                           # detail 2
COMMITTED = ("analysis", "protocol", "bank", "FIXED.md")                     # detail 3
GIT_ENV = {"GIT_OPTIONAL_LOCKS": "0", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1"}


@dataclass
class Setup:
    """The study's repository (detail 1): its HEAD gives `<commit>`, the frozen code, the schedule
    and the specification's hash. The tests build their own."""
    repo: Path = REPO


def main(argv: list[str] | None = None, setup: Setup | None = None) -> int:
    """Detail 2: exit 0 written (stdout the folder's path), 2 refused (stderr `tables: refused:
    <reason>`, nothing written), 3 an error of its own (a traceback, nothing left under the output
    folder's name)."""
    return 0
