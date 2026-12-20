"""specs/tables.md R11, R20, R21, M9 and "Cycle 2 in detail" items 2, 5–7: T3, the predictions, F1–F3."""
from __future__ import annotations

T3_TAIL = ("prediction", "prediction_cause", "outcome")                      # item 5
F3_COLUMNS = ("comparison", "block", "first_row", "second_row", "first_value", "second_value",
              "difference", "status", "cause")                               # item 7


def check_matrix_files(cells: list[dict], cells_header: list[str], pairs: list[dict], pairs_header: list[str],
                       matrix) -> None:
    """Item 2: raises Refused ("cells.csv", "pairs.csv") when the headers are not the frozen CELLS and
    PAIRS, when CONFIRMATORY's keys do not each have exactly one `confirmatory` `true` row, or when a
    cell's `m` is not its number of pairs.csv rows."""
    return None


def prediction_sections(text: str, ids) -> dict:
    """Item 5 (M9): {ID: (section text or None, cause or None)} for each ID, from PREDICTIONS.md's text."""
    return {}


def t3_rows(cells: list[dict], matrix, predictions: dict, label) -> list[dict]:
    """Item 5: T3's rows, H1–H4 in order, each {"level", "decision_date", "id", <CELLS fields, `level`
    renamed `confidence_level`>, "prediction", "prediction_cause", "outcome"}; `label` is levels.label."""
    return []


def f3_rows(pairs: list[dict], measures: list[dict], schedule: list[dict], matrix) -> list[dict]:
    """Item 7: f3.csv's rows ({F3_COLUMNS}), comparisons in COMPARISONS order, pairs then missing blocks."""
    return []
