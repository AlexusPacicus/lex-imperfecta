"""specs/tables.md R8, I4 and reporting's "Descriptive conventions" (detail 8)."""
from __future__ import annotations

from fractions import Fraction  # noqa: F401

UNAVAILABLE = "unavailable"
UNDEFINED = "undefined"
NOT_APPLICABLE = "not applicable"
UNKNOWN = "unknown"


def quantile(values, p):
    """Detail 8: linear interpolation at zero-based rank (n − 1)p on the sorted values, exact."""
    return None


def numeric(values) -> dict:
    """Detail 8: {"n", "missing", "median", "q1", "q3", "min", "max"}; None is missing; the five
    statistics UNAVAILABLE when no value is known."""
    return {}


def median_range(values) -> dict:
    """Detail 8: as `numeric` without "q1" and "q3"."""
    return {}


def binary(values) -> dict:
    """Detail 8: {"positive", "known", "unknown"} over "yes", "no", "unknown" and None (unknown)."""
    return {}


def ratio(num, den):
    """Detail 8: Fraction(num, den), UNDEFINED when den is 0."""
    return None


def text(value) -> str:
    """Detail 8: a CSV field: None "", a marker as it is, an int or whole Fraction its digits, another
    Fraction repr(float(value))."""
    return ""
