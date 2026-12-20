"""specs/tables.md R7 and M14 (detail 7): the evidence level and decision date of each indicator."""
from __future__ import annotations

LEVELS = ("confirmatory", "preregistered exploratory", "post-registration exploratory",
          "instrument diagnostic")                                           # R7

REGISTRY: dict[str, tuple[str, str | None, str]] = {}                       # detail 7


def label(indicator: str) -> dict:
    """Detail 7: {"level", "decision_date"} of a registered indicator, the date "" unless the level
    is post-registration exploratory; KeyError for an indicator not registered."""
    return {}
