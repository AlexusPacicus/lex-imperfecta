"""specs/tables.md R26, M7, M8 and "Cycle 3 in detail" items 5–8: the exact McNemar p and the
Fay–Lumbard interval (as exact2x2's mcnemarExactDP), standard library only."""
from __future__ import annotations

import math
from fractions import Fraction

ALPHA = 0.00625                                                              # item 6: (1 − 0.9875)/2
REJECT = Fraction(1, 80)                                                     # item 5
EDGES = (-0.31, 0.0, 0.31)                                                   # item 7
LEVELS = range(7)                                                            # item 7, M8: k = 0…6
PANELS_K0 = 8                                                                # item 7
STATUSES = ("converged", "not converged", "at an edge", "closed form")       # item 7
MOVE = 1e-10                                                                 # item 7, M8
NEAR = 1e-9                                                                  # item 7, M8
AT = 1e-12                                                                   # item 7, M8
EPS = 2.0 ** -52


def exact_p(b: int, c: int):
    """Item 5: the exact central p as a Fraction."""
    s = b + c
    if s == 0:
        return Fraction(1)
    tail = sum(math.comb(s, j) for j in range(min(b, c) + 1))
    return min(Fraction(1), Fraction(2 * tail, 2 ** s))


def incbeta(y: float, a: int, b: int) -> float:
    """Item 6: I_y(a, b) for whole a, b ≥ 1, y clipped to [0, 1], by the finite binomial sum."""
    if y <= 0.0:
        return 0.0
    if y >= 1.0:
        return 1.0
    n = a + b - 1
    return math.fsum(math.comb(n, j) * y ** j * (1.0 - y) ** (n - j) for j in range(a, n + 1))


def density(t: float, a: int, b: int) -> float:
    """Item 6: the beta density f(t; a, b) for whole a, b ≥ 1."""
    if t < 0.0 or t > 1.0:
        return 0.0
    scale = math.factorial(a + b - 1) / (math.factorial(a - 1) * math.factorial(b - 1))
    return scale * t ** (a - 1) * (1.0 - t) ** (b - 1)


def _legendre(n: int, x: float) -> tuple[float, float]:
    p0, p1 = 1.0, x
    for k in range(2, n + 1):
        p0, p1 = p1, ((2 * k - 1) * x * p1 - (k - 1) * p0) / k
    return p1, n * (x * p1 - p0) / (x * x - 1.0)


def _nodes(n: int = 16) -> tuple[tuple[float, ...], tuple[float, ...]]:
    xs, ws = [], []
    for i in range(1, n + 1):
        x = math.cos(math.pi * (i - 0.25) / (n + 0.5))
        for _ in range(100):
            p, dp = _legendre(n, x)
            step = p / dp
            x -= step
            if abs(step) <= 1e-15:
                break
        _, dp = _legendre(n, x)
        xs.append(x)
        ws.append(2.0 / ((1.0 - x * x) * dp * dp))
    order = sorted(range(n), key=lambda i: xs[i])
    return tuple(xs[i] for i in order), tuple(ws[i] for i in order)


_GL = _nodes()


def gauss_legendre() -> tuple[tuple[float, ...], tuple[float, ...]]:
    """Item 7: the 16 nodes and weights on [−1, 1]."""
    return _GL


def _integral(fn, lo: float, k: int) -> float:
    if lo >= 1.0:
        return 0.0
    panels = PANELS_K0 * 2 ** k
    width = (1.0 - lo) / panels
    xs, ws = _GL
    total = []
    for p in range(panels):
        a = lo + p * width
        mid, half = a + width / 2, width / 2
        total.extend(w * half * fn(mid + half * x) for x, w in zip(xs, ws))
    return math.fsum(total)


def tail(delta: float, m: int, b: int, c: int, side: str, k: int) -> float:
    """Item 6: P_U(Δ) (side "upper") or P_L(Δ) (side "lower") at level k."""
    s = b + c
    d = delta
    if side == "upper":
        if d == 0:
            return 1.0 - incbeta(0.5, b + 1, s - b)
        if d > 0:
            if s == m:
                return 1.0 - incbeta(0.5 + d / 2, b + 1, s - b)
            if b == s:
                return 1.0 - incbeta(d, s + 1, m - s)
            return _integral(lambda t: (1.0 - incbeta(0.5 + d / (2 * t), b + 1, s - b)) * density(t, s + 1, m - s), d, k)
        if b == s:
            return 1.0
        return incbeta(-d, s, m - s + 1) + _integral(
            lambda t: (1.0 - incbeta(0.5 + d / (2 * t), b + 1, s - b)) * density(t, s, m - s + 1), -d, k)
    if d == 0:
        return incbeta(0.5, b, s - b + 1)
    if d > 0:
        if b == 0:
            return 1.0
        return incbeta(d, s, m - s + 1) + _integral(
            lambda t: incbeta(0.5 + d / (2 * t), b, s - b + 1) * density(t, s, m - s + 1), d, k)
    if s == m:
        return incbeta(0.5 + d / 2, b, s - b + 1)
    if b == 0:
        return 1.0 - incbeta(-d, s + 1, m - s)
    return _integral(lambda t: incbeta(0.5 + d / (2 * t), b, s - b + 1) * density(t, s + 1, m - s), -d, k)


def _closed(m: int, b: int, c: int, side: str):
    s = b + c
    if s == 0:
        v = 1.0 - ALPHA ** (1.0 / m)
        return -v if side == "lower" else v
    if s == m and side == "lower" and b == 0:
        return -1.0
    if s == m and side == "upper" and b == s:
        return 1.0
    return None


def _brent(f, a: float, b: float, tol: float) -> float:
    """Brent (1973) zero in [a, b], f(a)·f(b) ≤ 0, as R's uniroot (zeroin)."""
    fa, fb = f(a), f(b)
    if fa == 0:
        return a
    if fb == 0:
        return b
    c, fc = a, fa
    d = e = b - a
    for _ in range(1000):
        if (fb > 0) == (fc > 0):
            c, fc = a, fa
            d = e = b - a
        if abs(fc) < abs(fb):
            a, b, c = b, c, b
            fa, fb, fc = fb, fc, fb
        tol1 = 2 * EPS * abs(b) + 0.5 * tol
        xm = 0.5 * (c - b)
        if abs(xm) <= tol1 or fb == 0:
            return b
        if abs(e) >= tol1 and abs(fa) > abs(fb):
            s = fb / fa
            if a == c:
                p, q = 2 * xm * s, 1 - s
            else:
                q, r = fa / fc, fb / fc
                p = s * (2 * xm * q * (q - r) - (b - a) * (r - 1))
                q = (q - 1) * (r - 1) * (s - 1)
            if p > 0:
                q = -q
            p = abs(p)
            if 2 * p < min(3 * xm * q - abs(tol1 * q), abs(e * q)):
                e, d = d, p / q
            else:
                d = e = xm
        else:
            d = e = xm
        a, fa = b, fb
        b += d if abs(d) > tol1 else (tol1 if xm > 0 else -tol1)
        fb = f(b)
    return b


def endpoint(m: int, b: int, c: int, side: str, k: int) -> float:
    """Item 7: the limit of `side` at level k (Brent on [−1, 1]), or its closed form."""
    closed = _closed(m, b, c, side)
    if closed is not None:
        return closed
    tol = max(1e-10 * 10.0 ** (-k), 4 * EPS)
    return _brent(lambda d: tail(d, m, b, c, side, k) - ALPHA, -1.0, 1.0, tol)


def _positions(v: float) -> tuple[str, ...]:
    return tuple("below" if v < e else ("at" if v == e else "above") for e in EDGES)


def _ladder(compute) -> dict:
    """M8 on any function of k (tests may give a stub)."""
    values = [compute(0)]
    target = None
    for k in range(1, 7):
        values.append(compute(k))
        prev, now = values[-2], values[-1]
        if target is None:
            if abs(now - prev) <= MOVE and _positions(now) == _positions(prev):
                if any(abs(now - e) <= NEAR for e in EDGES):
                    target = k + 2
                else:
                    target = k
        else:
            if _positions(now) != _positions(prev) or abs(now - prev) > MOVE:
                target = None
                continue
        if target is not None and k >= target:
            break
    k = len(values) - 1
    value, change = values[-1], abs(values[-1] - values[-2])
    converged = target is not None and k >= target
    if not converged:
        status = "not converged"
    elif any(abs(value - e) <= AT for e in EDGES):
        status = "at an edge"
    else:
        status = "converged"
    return {"value": value, "levels": k, "last_change": change, "status": status}


def limit(m: int, b: int, c: int, side: str) -> dict:
    """Item 7: {"value", "levels", "last_change", "status"} for one limit, over M8's ladder."""
    closed = _closed(m, b, c, side)
    if closed is not None:
        status = "at an edge" if any(abs(closed - e) <= AT for e in EDGES) else "closed form"
        return {"value": closed, "levels": 0, "last_change": 0.0, "status": status}
    return _ladder(lambda k: endpoint(m, b, c, side, k))


def fay_lumbard(m: int, b: int, c: int) -> dict:
    """Items 6–7: {"lower": limit(...), "upper": limit(...)}."""
    return {"lower": limit(m, b, c, "lower"), "upper": limit(m, b, c, "upper")}


def zero_position(lower: float, upper: float) -> str:
    """Item 8: "negative", "positive" or "includes zero"."""
    return "negative" if upper < 0 else ("positive" if lower > 0 else "includes zero")


def band_position(lower: float, upper: float) -> str:
    """Item 8: "strictly inside", "wholly below", "wholly above" or "touches or crosses"."""
    delta = 0.31
    if -delta < lower and upper < delta:
        return "strictly inside"
    if upper < -delta:
        return "wholly below"
    if lower > delta:
        return "wholly above"
    return "touches or crosses"
