# SPDX-License-Identifier: Apache-2.0
"""The margin for proportions (PROTOCOL.md, section 9, "Thresholds"), computed by its rule.

    python3 protocol/margin.py

The rule: Δ is the narrowest band, in hundredths, in which a difference of one run in 20 against
none (1 of 20 against 0 of 20) can still reach D in a confirmatory cell: its interval includes 0 and
lies strictly inside (−Δ, +Δ) (PROTOCOL.md, section 9, "Edges").

With no case in one condition, a margin of the paired table is empty, the correlation within blocks
is 0, and Newcombe's paired interval (method 10) is his hybrid Wilson interval for independent
samples; so this script needs only that one. Standard library only.
"""
from __future__ import annotations

from math import sqrt
from statistics import NormalDist

BLOCKS = 20


def wilson(x: int, n: int, z: float) -> tuple[float, float]:
    """Wilson score interval for x of n."""
    p = x / n
    centre = p + z * z / (2 * n)
    half = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (centre - half) / (1 + z * z / n), (centre + half) / (1 + z * z / n)


def newcombe(x1: int, x2: int, n: int, level: float) -> tuple[float, float]:
    """Newcombe's hybrid Wilson interval for p1 − p2, two samples of n."""
    z = NormalDist().inv_cdf(1 - (1 - level) / 2)
    p1, p2 = x1 / n, x2 / n
    l1, u1 = wilson(x1, n, z)
    l2, u2 = wilson(x2, n, z)
    d = p1 - p2
    return d - sqrt((p1 - l1) ** 2 + (u2 - p2) ** 2), d + sqrt((u1 - p1) ** 2 + (p2 - l2) ** 2)


def margin(cells: int, n: int = BLOCKS) -> tuple[float, tuple[float, float]]:
    """The narrowest Δ in hundredths for which 1 of n against 0 of n gives D, with Bonferroni for
    `cells` confirmatory cells, and the interval it rests on."""
    lo, hi = newcombe(1, 0, n, 1 - 0.05 / cells)
    for hundredths in range(1, 101):
        delta = hundredths / 100
        if lo <= 0 <= hi and -delta < lo and hi < delta:
            return delta, (lo, hi)
    raise ValueError("no band below 1 reaches D")


if __name__ == "__main__":
    for cells in (3, 4):
        delta, (lo, hi) = margin(cells)
        level = 100 * (1 - 0.05 / cells)
        print(f"{cells} confirmatory cells ({level:.2f}%): 1 of {BLOCKS} against 0 gives "
              f"[{lo:+.3f}, {hi:+.3f}]; Δ = {delta:.2f}")
