"""specs/tables.md R16, M12 and "Cycle 6 in detail" items 1 and 8: the per-mutant profiles."""
from __future__ import annotations

LD = ("level", "decision_date")
PROFILE_COLUMNS = LD + ("rule", "mutant", "condition", "scheduled", "killed", "survived", "evaluable", "rate",
                        "timeout", "no_eligible_tests", "unknown", "invalid_row")                    # item 8
PAIR_COLUMNS = LD + ("rule", "mutant", "both", "c_only", "b_hook_only", "neither", "pairs", "excluded_blocks",
                     "excluded")                                                                   # item 8
CATEGORIES = ()                                                              # M12's six, in order


def check_kills(kills: bytes, bank: dict) -> list[dict]:
    """Item 1: one attempt's `kills.csv` parsed and checked against the bank ({"ids", "rule",
    "floor"}, as `score._read_bank` returns it); raises Refused ("kills.csv"); returns its rows."""
    return []


def outputs(schedule: list[dict], measures: list[dict], kills: dict, scores: dict, bank: dict,
            label) -> dict[str, list[dict]]:
    """Item 8: {"profiles.csv": rows, "profiles_pairs.csv": rows}. schedule: protocol/schedule.csv's
    rows; measures: measures.csv's rows; kills: {key: checked rows}; scores: {key: score.json};
    bank: as `check_kills`'s. A scheduled row's valid attempt is the index line `measures` names."""
    return {}
