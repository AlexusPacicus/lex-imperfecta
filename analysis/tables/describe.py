"""specs/tables.md R8, I4 and reporting's "Descriptive conventions" (detail 8)."""
from __future__ import annotations

from fractions import Fraction

UNAVAILABLE = "unavailable"
UNDEFINED = "undefined"
NOT_APPLICABLE = "not applicable"
UNKNOWN = "unknown"
MARKERS = (UNAVAILABLE, UNDEFINED, NOT_APPLICABLE, UNKNOWN)


def quantile(values, p):
    """Detail 8: linear interpolation at zero-based rank (n − 1)p on the sorted values, exact."""
    xs = sorted(Fraction(v) for v in values)
    if not xs:
        raise ValueError("a quantile needs at least one value")
    h = (len(xs) - 1) * Fraction(p)
    low = int(h)                                    # h ≥ 0: the floor
    if low + 1 >= len(xs):
        return xs[low]
    return xs[low] + (h - low) * (xs[low + 1] - xs[low])


def numeric(values) -> dict:
    """Detail 8: {"n", "missing", "median", "q1", "q3", "min", "max"}; None is missing; the five
    statistics UNAVAILABLE when no value is known."""
    known = [v for v in values if v is not None]
    out = {"n": len(known), "missing": len(values) - len(known)}
    if not known:
        return {**out, **{k: UNAVAILABLE for k in ("median", "q1", "q3", "min", "max")}}
    xs = sorted(Fraction(v) for v in known)
    return {**out, "median": quantile(xs, Fraction(1, 2)), "q1": quantile(xs, Fraction(1, 4)),
            "q3": quantile(xs, Fraction(3, 4)), "min": xs[0], "max": xs[-1]}


def median_range(values) -> dict:
    """Detail 8: as `numeric` without "q1" and "q3"."""
    out = numeric(values)
    del out["q1"], out["q3"]
    return out


def binary(values) -> dict:
    """Detail 8: {"positive", "known", "unknown"} over "yes", "no", "unknown" and None (unknown)."""
    values = list(values)
    return {"positive": sum(v == "yes" for v in values), "known": sum(v in ("yes", "no") for v in values),
            "unknown": sum(v is None or v == UNKNOWN for v in values)}


def ratio(num, den):
    """Detail 8: Fraction(num, den), UNDEFINED when den is 0."""
    return UNDEFINED if den == 0 else Fraction(num) / Fraction(den)


def text(value) -> str:
    """Detail 8: a CSV field: None "", a marker as it is, an int or whole Fraction its digits, another
    Fraction repr(float(value))."""
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, bool):
        raise TypeError("a boolean is no CSV field here")
    if isinstance(value, int):
        return str(value)
    value = Fraction(value)
    return str(value.numerator) if value.denominator == 1 else repr(float(value))
