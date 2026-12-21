"""specs/tables.md R19 and "Cycle 4 in detail" item 6: T7."""
from __future__ import annotations

T7_COLUMNS = ("level", "decision_date", "field", "phase", "comparable", "matching", "estimate", "percent", "excluded",
              "disagreements")                                              # item 6
T7_CROSS_COLUMNS = ("level", "decision_date", "field", "human", "automatic", "count")      # item 6
T7_SAMPLE_COLUMNS = ("level", "decision_date", "position", "id", "row", "block", "condition", "phase", "blind_status",
                     "reviewer")                                            # item 6


def check(agreement_rows: list[dict], agreement_json: dict, verification: dict, lock_sha256: dict) -> None:
    """Item 6: raises Refused ("agreement" or "verification")."""
    return None


def t7(agreement_rows: list[dict], agreement_json: dict, verification: dict, label) -> dict[str, list[dict]]:
    """Item 6: {"t7.csv", "t7_cross.csv", "t7_disagreements.csv", "t7_sample.csv": rows};
    t7_disagreements.csv keeps agreement.csv's own columns after `level` and `decision_date`."""
    return {}
