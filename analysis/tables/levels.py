"""specs/tables.md R7 and M14 (detail 7): the evidence level and decision date of each indicator."""
from __future__ import annotations

LEVELS = ("confirmatory", "preregistered exploratory", "post-registration exploratory",
          "instrument diagnostic")                                           # R7

_C, _P, _X, _I = LEVELS
REGISTRY: dict[str, tuple[str, str | None, str]] = {                        # detail 7, M14
    "H1": (_C, None, "v1.0"), "H2": (_C, None, "v1.0"), "H3": (_C, None, "v1.0"), "H4": (_C, None, "v1.0"),
    "matrix_cells": (_P, None, "v1.0"), "T4": (_P, None, "v1.0"), "T5": (_P, None, "v1.0"),
    "T5_grades": (_P, None, "v1.0"), "T6": (_P, None, "v1.0"), "visible_bytes": (_P, None, "v1.0"),
    "visible_bytes_split": (_X, "2026-12-15", "142bc03"),
    "R4_ratios": (_X, "2026-12-15", "142bc03"),
    "displacement_crosses": (_X, "2026-12-14", "142bc03"),
    "gq_crosses": (_X, "2026-12-14", "142bc03"),
    "displacement_intensity": (_X, "2026-12-14", "142bc03"),
    "missing_data_bounds": (_X, "2026-12-14", "142bc03"),
    "enumeration_16_18_20": (_X, "2026-12-14", "142bc03"),
    "enumeration_17_19": (_X, "2026-12-20", "c3370f3"),
    "mutant_profiles": (_X, "2026-12-20", "c3370f3"),
    "T5_retained_changed": (_X, "2026-12-21", "7a165a4"),                    # cycle 6 item 7
    "mcnemar_fay_lumbard": (_X, "2026-12-18", "c3370f3"),
    "E_leaks": (_P, None, "v1.0"),
    "E_crosses": (_X, "2026-12-14", "142bc03"),
    "E_coverage": (_I, None, "v1.0"),
    "T1": (_I, "2026-12-14", "142bc03"), "T2": (_I, "2026-12-14", "142bc03"),
    "T5_validity": (_I, "2026-12-14", "142bc03"), "T7": (_I, "2026-12-14", "142bc03"),
    "F3": (_P, None, "v1.0"),                                                # cycle 4 item 1: §13
}


def label(indicator: str) -> dict:
    """Detail 7: {"level", "decision_date"} of a registered indicator, the date "" unless the level
    is post-registration exploratory; KeyError for an indicator not registered."""
    level, date, _ = REGISTRY[indicator]
    return {"level": level, "decision_date": date if level == _X else ""}
