"""specs/tables.md R24–R26 and "Cycle 3 in detail" items 1–4, 8–9: the configuration enumeration,
the missing-data bounds and the supplementary table."""
from __future__ import annotations

ENUMERATION_COLUMNS = ("level", "decision_date", "applies_to", "m", "a", "b", "c", "d", "kind", "estimate",
                       "lower", "upper", "letter", "sign")                   # item 2
COUNT_COLUMNS = ("level", "decision_date", "applies_to", "m", "letter", "sign", "count")   # item 2
BOUNDS_COLUMNS = ("level", "decision_date", "id", "comparison", "column", "eligible_pairs", "complete_pairs",
                  "official_m", "official_letter", "first_free", "first_fixed", "second_free", "second_fixed",
                  "lower_bound", "upper_bound", "cause", "sign_inversion", "zero_reachable", "invalid_blocks",
                  "invalid_count")                                           # item 3
SUPPLEMENTARY_COLUMNS = ("level", "decision_date", "id", "first", "second", "outcome", "m", "n_cause", "a", "b", "c",
                         "d", "estimate", "primary_lower", "primary_upper", "primary_letter", "supplementary_lower",
                         "supplementary_upper", "p", "rejects", "primary_zero", "primary_band",
                         "supplementary_zero", "supplementary_band", "zero_disagreement", "band_disagreement",
                         "checks", "lower_status", "upper_status")          # item 9
IDS = ("H1", "H2", "H4")                                                     # M3, binary_sensitivity §1


def enumeration(matrix, label) -> list[dict]:
    """Item 2: enumeration.csv's rows, m = 16…20."""
    return []


def enumeration_counts(rows: list[dict], label) -> list[dict]:
    """Item 2: enumeration_counts.csv's rows from enumeration.csv's."""
    return []


def bounds(measures: list[dict], schedule: list[dict], cells: list[dict], matrix, label) -> list[dict]:
    """Item 3: bounds.csv's rows, H1, H2, H4."""
    return []


def reconstruct(cell: dict, pairs: list[dict], schedule: list[dict], matrix) -> dict:
    """Item 4: {"m", "a", "b", "c", "d"} from the cell's pairs.csv rows, checked against the cell;
    raises Refused ("binary_sensitivity R2")."""
    return {}


def supplementary(cells: list[dict], pairs: list[dict], schedule: list[dict], matrix, label) -> tuple[list, dict]:
    """Items 4–9: (supplementary.csv's rows, inputs.json's "integration")."""
    return [], {}
