"""specs/tables.md R26, M7, M8 and "Cycle 3 in detail" items 5–8: the exact McNemar p and the
Fay–Lumbard interval (as exact2x2's mcnemarExactDP), standard library only."""
from __future__ import annotations

ALPHA = 0.00625                                                              # item 6: (1 − 0.9875)/2
REJECT = None                                                                # item 5: Fraction(1, 80)
EDGES = (-0.31, 0.0, 0.31)                                                   # item 7
LEVELS = range(7)                                                            # item 7, M8: k = 0…6
PANELS_K0 = 8                                                                # item 7
STATUSES = ("converged", "not converged", "at an edge", "closed form")       # item 7


def exact_p(b: int, c: int):
    """Item 5: the exact central p as a Fraction."""
    return None


def incbeta(y: float, a: int, b: int) -> float:
    """Item 6: I_y(a, b) for whole a, b ≥ 1, y clipped to [0, 1], by the finite binomial sum."""
    return 0.0


def density(t: float, a: int, b: int) -> float:
    """Item 6: the beta density f(t; a, b) for whole a, b ≥ 1."""
    return 0.0


def gauss_legendre() -> tuple[tuple[float, ...], tuple[float, ...]]:
    """Item 7: the 16 nodes and weights on [−1, 1]."""
    return (), ()


def tail(delta: float, m: int, b: int, c: int, side: str, k: int) -> float:
    """Item 6: P_U(Δ) (side "upper") or P_L(Δ) (side "lower") at level k."""
    return 0.0


def endpoint(m: int, b: int, c: int, side: str, k: int) -> float:
    """Item 7: the limit of `side` at level k (Brent on [−1, 1]), or its closed form."""
    return 0.0


def limit(m: int, b: int, c: int, side: str) -> dict:
    """Item 7: {"value", "levels", "last_change", "status"} for one limit, over M8's ladder."""
    return {}


def fay_lumbard(m: int, b: int, c: int) -> dict:
    """Items 6–7: {"lower": limit(...), "upper": limit(...)}."""
    return {}


def zero_position(lower: float, upper: float) -> str:
    """Item 8: "negative", "positive" or "includes zero"."""
    return ""


def band_position(lower: float, upper: float) -> str:
    """Item 8: "strictly inside", "wholly below", "wholly above" or "touches or crosses"."""
    return ""
