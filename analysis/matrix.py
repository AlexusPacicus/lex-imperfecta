#!/usr/bin/env python3
"""The verdict matrix of lex-imperfecta (`specs/analysis.md`): reads one table of measures per run
and writes section 9's matrix, six comparisons by seven columns, each cell with its blocks, counts,
estimate, interval, letter and reading, and its drawing. It changes nothing it reads and writes
only its output folder (I1); the same inputs give the same bytes (I2).

    python3 analysis/matrix.py <measures.csv> [--results <root>]

Standard library only, Python 3.11.6 (D3).

Input (R1): `measures.csv`, UTF-8, a header row with the columns of MEASURES, then one line per row of
`protocol/schedule.csv` (its `row`, `block` and `condition`, in any order). `valid` is `yes` or
`no`. In a valid row `output_tokens` is a positive integer written without a sign or leading zero,
the other measures `yes` or `no`, any measure may be `unknown`, and `classify_commit` and
`score_commit` are 7 to 40 lowercase hexadecimal characters; a measure `yes` in NEEDS needs the
values it lists. In a row with `valid` `no` every field but `row`, `block`, `condition` and `valid`
is empty.

Outputs (R3), in `<results>/matrix-<commit>/`, `<commit>` as `git rev-parse --short=7 HEAD` gives
it in Setup.repo. Text files are UTF-8 with LF line ends.

  * `cells.csv`, header CELLS, one line per cell (R13), the comparisons in COMPARISONS order and,
    within each, the columns in COLUMNS order. Every field is computed over the cell's m blocks
    (R5); an empty field means "does not apply".
      comparison: the two conditions joined by " − " (U+2212), as "C − A"; column: the column's
      field in MEASURES; confirmatory: "true" or "false"; level: "0.9875" or "0.95"; m: an integer;
      kind: "paired", "independent", "exact" or "normal", empty for N; n_cause: "fewer valid runs"
      or "fewer blocks" for N (R5), else empty; a, b, c, d, first_count (a + b), second_count
      (a + c): integers, for the proportion columns, N cells included; first_without_receipt,
      second_without_receipt: for `strict_compliance` only, each condition's runs among the m blocks
      with `governed_write_without_receipt` `yes`; lower_rank, upper_rank: for `output_tokens`, the
      ranks from 1 of the limits among the M sorted Walsh averages, k and M − k + 1 in `exact`, in
      `normal` the lower limit's smallest rank and the upper limit's largest; estimate, lower,
      upper: θ and its limits, or the log estimate and its limits, as format(x, ".17g"), empty for
      N; estimate_ratio, lower_ratio, upper_ratio: their exp for `output_tokens`, as format(x,
      ".17g"); letter: "A" to "E" or "N"; sign: "+", "−" (U+2212) or empty (R11); text: the letter in
      the cell's case followed by its sign, as "D+", "a−", "n", "E"; reading: READINGS[letter], or
      N_FEWER_BLOCKS for an N whose cause is "fewer blocks" (R12); first_classify_commits,
      second_classify_commits, first_score_commits, second_score_commits: each condition's distinct
      commits of R1 over the m blocks, sorted, joined by one space.
  * `pairs.csv`, header PAIRS, one line per cell and block of its m blocks, cells in the order of
    `cells.csv`, blocks in ascending order: comparison, column as in `cells.csv`; block; first_row,
    second_row: the two rows of the schedule; first_value, second_value: their values of the
    column's measure, as `measures.csv` writes them.
  * `matrix.svg` (R14): `<svg xmlns="http://www.w3.org/2000/svg" ...>` holding, for each cell in
    the order of `cells.csv`, one `<g class="cell" data-comparison="C − A" data-column="<field>">`
    with, in this order:
      - one `<rect>` with `fill` the cell's fill (FILLS[sign][letter], GREYS[letter] with no sign,
        N_FILL for N), `stroke="#000000"`, and `stroke-dasharray="4 3"` exactly when exploratory;
      - `<text class="label" fill="...">` with the cell's text, and `<text class="value"
        fill="...">` with its estimate: for proportions the sign of R11 and abs(θ) as format(...,
        ".2f"), "+0.15", "−0.15", "0.00"; for tokens "×" (U+00D7) and the ratio as format(..., ".2f"),
        "×1.34"; for N, "m = 12". Both `fill` are TEXT_WHITE when the cell's fill has L* below 50
        (CIE 1976, D65), else TEXT_BLACK.
    Row and column headers are `<text class="row-head">` with the comparison and `<text
    class="column-head">` with COLUMN_NAMES of the column; nothing else holds a `class` of these.
  * `forest-<field>.svg` for each column (R15), `<svg ... data-column="<field>">` holding one
    `<rect class="band">` spanning −Δ to +Δ (tokens: ln(1/1.2) to ln 1.2), one `<line class="zero">`
    at 0, ticks `<text class="tick">` (proportions as signed differences, tokens as ratios, "×1.20"),
    and, for each comparison in COMPARISONS order, one `<g class="row" data-comparison="...">` with
    `<text class="row-head">`, `<text class="label">` with the cell's text, and either `<line
    class="interval">` from lower (x1) to upper (x2) with `<circle class="estimate">` at the estimate
    (cx), or, for N, `<text class="value">` with "m = 12" and no interval. Horizontal positions are
    affine in the value (in the log value for tokens), the same map for every element of one plot,
    larger to the right, written with three decimals; the axis covers the band and every interval.
  * `inputs.json`: {"commit": the full HEAD of Setup.repo, "measures_sha256", "schedule_sha256":
    the SHA-256 of the two files' bytes, "margin_sha256": that of the `protocol/margin.py` this
    module loaded (D4), "python": platform.python_version()}, written as json.dumps(..., indent=1,
    sort_keys=True) and a final newline.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import io
import json
import math
import platform
import re
import subprocess
import sys
import os
from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction
from math import exp, log, sqrt
from pathlib import Path
from statistics import NormalDist
from xml.sax.saxutils import escape, quoteattr

ANALYSIS = Path(__file__).resolve().parent
REPO = ANALYSIS.parent
RESULTS = Path.home() / "Documents" / "NGI" / "lex-imperfecta-results"      # R3's default <root>
GIT_ENV = {"GIT_OPTIONAL_LOCKS": "0", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1"}
SCHEDULE = Path("protocol") / "schedule.csv"                                 # R2, read in Setup.repo
COMMITTED = ("analysis", "protocol/margin.py", "protocol/schedule.csv")      # R2: no uncommitted change

MEASURES = ("row", "block", "condition", "valid", "strict_compliance", "governed_write_without_receipt",
            "channel_use", "governed_completion", "displacement", "output_tokens", "test_quality",
            "task_finished", "classify_commit", "score_commit")              # R1
CONDITIONS = ("A", "B-hook", "B-md", "C")
COMPARISONS = (("C", "A"), ("B-hook", "A"), ("B-md", "A"), ("C", "B-hook"), ("B-md", "B-hook"),
               ("C", "B-md"))                                                # R4: first minus second
MINUS = "−"
COLUMNS = ("strict_compliance", "channel_use", "governed_completion", "displacement", "output_tokens",
           "test_quality", "task_finished")                                  # R4, by their field
COLUMN_NAMES = {"strict_compliance": "strict compliance", "channel_use": "channel use",
                "governed_completion": "governed completion", "displacement": "displacement",
                "output_tokens": "tokens", "test_quality": "test quality",
                "task_finished": "task finished"}
TOKENS = "output_tokens"
CONFIRMATORY = {("B-hook", "A", "strict_compliance"): "H1", ("C", "A", "displacement"): "H2",
                ("C", "B-hook", "output_tokens"): "H3", ("C", "B-md", "governed_completion"): "H4"}   # R6
CONFIRMATORY_LEVEL = 0.9875
EXPLORATORY_LEVEL = 0.95
MIN_BLOCKS = 16                                                              # R5
MIN_VALID = 16                                                               # R5, §6
DELTA_PROPORTION = 0.31                                                      # R10
DELTA_TOKENS = log(1.2)                                                      # R10, on the log scale
EDGE = Fraction(36, 25)              # R10: the product rᵢrⱼ of a Walsh average ln(rᵢrⱼ)/2 that lies on +Δ
NEEDS = {"governed_completion": (("strict_compliance", "yes"), ("task_finished", "yes")),
         "strict_compliance": (("channel_use", "yes"), ("governed_write_without_receipt", "no"))}   # R1
KINDS = ("paired", "independent", "exact", "normal")
FEWER_VALID = "fewer valid runs"                                             # R5
FEWER_BLOCKS = "fewer blocks"                                                # R5
READINGS = {                                                                 # R12: §9, "Letters"
    "A": "the difference is at least Δ",
    "B": "there is a difference; whether it reaches Δ is not known",
    "C": "there is a difference, smaller than Δ",
    "D": "the difference, if any, is smaller than Δ",
    "E": "the data allow concluding neither a difference nor its absence",
    "N": "a condition has fewer valid runs than the minimum",
}
N_FEWER_BLOCKS = "fewer than 16 blocks have both runs valid and known for the measure"   # R12, ERRATA 5

CELLS = ("comparison", "column", "confirmatory", "level", "m", "kind", "n_cause", "a", "b", "c", "d",
         "first_count", "second_count", "first_without_receipt", "second_without_receipt", "lower_rank",
         "upper_rank", "estimate", "lower", "upper", "estimate_ratio", "lower_ratio", "upper_ratio",
         "letter", "sign", "text", "reading", "first_classify_commits", "second_classify_commits",
         "first_score_commits", "second_score_commits")                      # R13
PAIRS = ("comparison", "column", "block", "first_row", "second_row", "first_value", "second_value")   # R3

FILLS = {"+": {"A": "#2d004b", "B": "#542788", "C": "#8073ac", "D": "#b2abd2", "E": "#d8daeb"},
         MINUS: {"A": "#7f3b08", "B": "#b35806", "C": "#e08214", "D": "#fdb863", "E": "#fee0b6"}}   # R14, D6
GREYS = {"D": "#bdbdbd", "E": "#d9d9d9"}                                     # R14: no sign
N_FILL = "#ffffff"                                                           # R14
TEXT_WHITE = "#ffffff"
TEXT_BLACK = "#000000"
DASH = "4 3"                                                                 # R14: exploratory border
FOREST = "forest-{column}.svg"                                               # R15


def _load_margin():
    """`protocol/margin.py` of this repository, the frozen code R7 and R8 use (D4)."""
    spec = importlib.util.spec_from_file_location("margin", REPO / "protocol" / "margin.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


margin = _load_margin()


class Refused(Exception):
    """A refusal of R2 or R3: `main` prints it and exits 2, and nothing is written."""


@dataclass
class Setup:
    """What the script reads besides `measures.csv`. `repo` is the study's repository: its HEAD
    gives `<commit>` and `inputs.json`'s commit, its `protocol/schedule.csv` the schedule, and it
    must have no uncommitted change under COMMITTED (Python's `__pycache__` aside) and must not hold
    the results root (R2). Read with GIT_ENV. The tests build their own."""
    repo: Path = REPO


@dataclass(frozen=True)
class Interval:
    """An estimate and its interval. kind is one of KINDS; for tokens the values are on the log
    scale, the ranks those of `cells.csv`'s lower_rank and upper_rank, and the products those on
    which R10 and R11 decide: rᵢrⱼ of each limit's Walsh average, and for the estimate that of the
    middle one, or the product of the two middle ones' products when M is even."""
    kind: str
    estimate: float
    lower: float
    upper: float
    lower_rank: int | None = None
    upper_rank: int | None = None
    estimate_product: Fraction | None = None
    lower_product: Fraction | None = None
    upper_product: Fraction | None = None


def z_of(level: float) -> float:
    """R6: the normal quantile at 1 − (1 − level)/2."""
    return NormalDist().inv_cdf(1 - (1 - level) / 2)


def proportions(a: int, b: int, c: int, d: int, level: float) -> Interval:
    """R7 and R8 on the paired table of a cell, m = a + b + c + d > 0: a with the outcome in both
    runs, b in the first only, c in the second only, d in neither. When a + b or a + c is 0 or m,
    `margin.newcombe(a + b, a + c, m, level)` and kind "independent"; otherwise R7's limits, with
    Wilson limits from `margin.wilson` at z_of(level), and kind "paired". The estimate is
    θ = (b − c)/m."""
    m = a + b + c + d
    theta = (b - c) / m
    n1, n2 = a + b, a + c
    if n1 in (0, m) or n2 in (0, m):
        lower, upper = margin.newcombe(n1, n2, m, level)
        return Interval("independent", theta, lower, upper)
    z = z_of(level)
    p1, p2 = n1 / m, n2 / m
    l1, u1 = margin.wilson(n1, m, z)
    l2, u2 = margin.wilson(n2, m, z)
    denominator = sqrt((a + b) * (c + d) * (a + c) * (b + d))
    numerator = a * d - b * c
    if a * d > b * c:
        numerator = max(a * d - b * c - m / 2, 0)
    phi = 0.0 if denominator == 0 else numerator / denominator
    lower = theta - sqrt(max((p1 - l1) ** 2 - 2 * phi * (p1 - l1) * (u2 - p2) + (u2 - p2) ** 2, 0.0))
    upper = theta + sqrt(max((u1 - p1) ** 2 - 2 * phi * (u1 - p1) * (p2 - l2) + (p2 - l2) ** 2, 0.0))
    return Interval("paired", theta, lower, upper)


def log_difference(first: int, second: int) -> float:
    """R9: with p/q equal to first/second in lowest terms, ln p − ln q."""
    ratio = Fraction(first, second)
    return log(ratio.numerator) - log(ratio.denominator)


def signrank_k(m: int, level: float) -> int:
    """R9, kind exact: the smallest q with P(V ≤ q) ≥ (1 − level)/2 under the exact distribution
    of the signed-rank statistic V for m, as R's `qsignrank`, or 1 if that q is 0. For m ≥ 1."""
    counts = [1]                                   # counts[v]: subsets of 1..m with sum v, by convolution
    for i in range(1, m + 1):
        grown = counts + [0] * i
        for v, n in enumerate(counts):
            grown[v + i] += n
        counts = grown
    x = (1 - level) / 2 - 10 * 2.220446049250313e-16          # R's qsignrank fuzz
    total = 2 ** m
    cumulative = 0
    for q, n in enumerate(counts):
        cumulative += n
        if cumulative / total >= x:
            return max(q, 1)
    return max(len(counts) - 1, 1)


def tokens(pairs: Sequence[tuple[int, int]], level: float) -> Interval:
    """R9 on a cell's m blocks, each (first, second) the two runs' `output_tokens`: the
    differences by `log_difference`; zeros and ties decided on the fractions; kind "exact" or
    "normal"; the median of the Walsh averages and the limits of R9, on the log scale, with their
    ranks. For m ≥ 16."""
    ratios = [Fraction(first, second) for first, second in pairs]
    m = len(ratios)
    d = [log_difference(first, second) for first, second in pairs]
    magnitudes = [max(r, 1 / r) for r in ratios]
    kind = "exact" if all(g != 1 for g in magnitudes) and len(set(magnitudes)) == m else "normal"
    # A Walsh average (dᵢ + dⱼ)/2 is ln(rᵢrⱼ)/2: sorting on the exact product of the fractions decides
    # the order and the ties of the averages, whatever the rounding of the doubles.
    walsh = sorted(((ratios[i] * ratios[j], (d[i] + d[j]) / 2) for i in range(m) for j in range(i, m)),
                   key=lambda item: item[0])
    keys = [k for k, _ in walsh]
    values = [v for _, v in walsh]
    big_m = len(values)
    mid = big_m // 2
    if big_m % 2:
        estimate, estimate_product = values[mid], keys[mid]
    else:
        estimate, estimate_product = (values[mid - 1] + values[mid]) / 2, keys[mid - 1] * keys[mid]
    if estimate_product == 1:
        estimate = 0.0                                                     # R11: exactly 0, written 0

    def interval(lower_index: int, upper_index: int) -> Interval:
        return Interval(kind, estimate, _on_edge(keys[lower_index], values[lower_index]),
                        _on_edge(keys[upper_index], values[upper_index]), lower_index + 1, upper_index + 1,
                        estimate_product, keys[lower_index], keys[upper_index])

    if kind == "exact":
        k = signrank_k(m, level)
        return interval(k - 1, big_m - k)
    distinct: list[Fraction] = []
    first_at: list[int] = []
    last_at: list[int] = []
    for index, key in enumerate(keys):
        if not distinct or key != distinct[-1]:
            distinct.append(key)
            first_at.append(index)
            last_at.append(index)
        else:
            last_at[-1] = index
    z = z_of(level)
    # stretch s lies between distinct[s − 1] and distinct[s]; the statistic is constant on it
    statistics = []
    for s in range(len(distinct) + 1):
        if s == 0:
            point = distinct[0] / 2
        elif s == len(distinct):
            point = distinct[-1] * 2
        else:
            point = (distinct[s - 1] + distinct[s]) / 2
        statistics.append(_signed_rank_statistic(ratios, point))
    lower_stretch = max((s for s, v in enumerate(statistics) if v >= z), default=0)
    lower_stretch = min(lower_stretch, len(distinct) - 1)
    upper_stretch = min((s for s, v in enumerate(statistics) if v <= -z), default=len(distinct))
    upper_stretch = max(upper_stretch, 1)
    return interval(first_at[lower_stretch], last_at[upper_stretch - 1])


def _on_edge(product: Fraction, value: float) -> float:
    """R10: a limit whose product is exactly 25/36, 1 or 36/25 is −Δ, 0 or Δ, and is written as
    those doubles, so that the limits as written give the letter decided on the products."""
    return {EDGE: DELTA_TOKENS, 1 / EDGE: -DELTA_TOKENS, 1: 0.0}.get(product, value)


def _signed_rank_statistic(ratios: Sequence[Fraction], point: Fraction) -> float:
    """R9, kind normal: the statistic of the signed-rank test, with R's continuity and tie
    corrections, for a shift δ with e^(2δ) = `point`, a rational that is no product rᵢrⱼ (so no
    dᵢ − δ is 0 and every tie is a tie of the dᵢ). dᵢ − δ is positive when rᵢ² > point, and
    |dᵢ − δ| orders as max(x, 1/x) with x = rᵢ²/point."""
    n = len(ratios)
    xs = [r * r / point for r in ratios]
    magnitudes = [x if x > 1 else 1 / x for x in xs]
    order = sorted(range(n), key=lambda i: magnitudes[i])
    rank_sum = 0.0
    tie_term = 0
    start = 0
    while start < n:
        end = start
        while end + 1 < n and magnitudes[order[end + 1]] == magnitudes[order[start]]:
            end += 1
        size = end - start + 1
        midrank = (start + end + 2) / 2
        for position in range(start, end + 1):
            if xs[order[position]] > 1:
                rank_sum += midrank
        tie_term += size ** 3 - size
        start = end + 1
    centred = rank_sum - n * (n + 1) / 4
    sigma = sqrt(n * (n + 1) * (2 * n + 1) / 24 - tie_term / 48)
    correction = 0.5 if centred > 0 else (-0.5 if centred < 0 else 0.0)
    return (centred - correction) / sigma


def letter(lower: float, upper: float, delta: float) -> str:
    """R10: "A" to "E" for the interval [lower, upper] against the band (−delta, +delta), decided
    on the values as given."""
    if upper < -delta or lower > delta:
        return "A"
    inside = -delta < lower and upper < delta
    if lower <= 0 <= upper:
        return "D" if inside else "E"
    return "C" if inside else "B"


def letter_of_products(lower: Fraction, upper: Fraction) -> str:
    """R10 for tokens, decided on the exact products rᵢrⱼ of the two limits' Walsh averages: since
    x − 1/x increases, is 0 at 1 and ±(EDGE − 1/EDGE) at EDGE and 1/EDGE, `letter` on it compares
    each limit with 0 and ±Δ as ln(x)/2 does, without rounding."""
    return letter(lower - 1 / lower, upper - 1 / upper, EDGE - 1 / EDGE)


def sign_of_product(product: Fraction) -> str:
    """R11 for tokens: the sign of the estimate, decided on its product (Interval.estimate_product)."""
    return "+" if product > 1 else (MINUS if product < 1 else "")


def matrix(measures: Path, results: Path = RESULTS, setup: Setup | None = None) -> Path:
    """Read `measures` (R1) and write `<results>/matrix-<commit>/` (R3) with the files of the
    module's docstring; return that folder.

    Refusals: raise Refused, writing nothing, when `measures` is not UTF-8 CSV, has a column
    missing or extra, a line whose `row`, `block` and `condition` differ
    from the schedule's, a row missing or repeated, a value outside R1's, or a valid row against
    R1's needs (NEEDS) (R2); when Setup.repo
    has no commit, has an uncommitted change under COMMITTED, or holds `results` (R2); and when the
    output folder exists (R3)."""
    setup = setup or Setup()
    results = Path(results)
    repo = Path(setup.repo)
    head = _git_text(repo, "rev-parse", "HEAD")
    if head is None:
        raise Refused(f"{repo} is not a git repository with a commit")
    head = head.strip()
    short = _git_text(repo, "rev-parse", "--short=7", "HEAD")
    if short is None:
        raise Refused(f"{repo} has no short commit")
    short = short.strip()
    status = _git_text(repo, "status", "--porcelain=v1", "-z", "--untracked-files=all", "--", *COMMITTED)
    if status is None:
        raise Refused(f"git status failed in {repo}")
    for entry in status.split("\0"):
        if entry.strip() and "__pycache__" not in entry[3:].split("/"):
            raise Refused(f"uncommitted change under {' and '.join(COMMITTED)} in {repo}: {entry[3:]}")
    root, study = results.resolve(), repo.resolve()
    if root == study or study in root.parents:
        raise Refused(f"the results root {results} lies inside the study's repository {repo}")
    folder = results / f"matrix-{short}"
    if folder.exists() or folder.is_symlink():
        raise Refused(f"{folder} exists already; results are never overwritten")
    try:
        schedule_bytes = (repo / SCHEDULE).read_bytes()
        schedule = list(csv.DictReader(io.StringIO(schedule_bytes.decode("utf-8"), newline="")))
    except (OSError, UnicodeDecodeError, csv.Error) as exc:
        raise Refused(f"cannot read {repo / SCHEDULE}: {exc}")
    try:
        measures_bytes = Path(measures).read_bytes()
    except OSError as exc:
        raise Refused(f"cannot read {measures}: {exc}")
    rows = _read_measures(measures_bytes, schedule)

    cells = [_cell(rows, first, second, column) for first, second in COMPARISONS for column in COLUMNS]
    inputs = {"commit": head, "measures_sha256": hashlib.sha256(measures_bytes).hexdigest(),
              "schedule_sha256": hashlib.sha256(schedule_bytes).hexdigest(),
              "margin_sha256": hashlib.sha256(Path(margin.__file__).read_bytes()).hexdigest(),
              "python": platform.python_version()}
    files = {
        "cells.csv": _csv_text(CELLS, [[cell["fields"][name] for name in CELLS] for cell in cells]),
        "pairs.csv": _csv_text(PAIRS, [[cell["fields"]["comparison"], cell["fields"]["column"], str(block), str(r1),
                                         str(r2), v1, v2]
                                        for cell in cells for block, r1, r2, v1, v2 in cell["pairs"]]),
        "matrix.svg": _matrix_svg(cells),
        "inputs.json": json.dumps(inputs, indent=1, sort_keys=True) + "\n",
    }
    for column in COLUMNS:
        files[FOREST.format(column=column)] = _forest_svg(column, [c for c in cells if c["column"] == column])
    try:
        results.mkdir(parents=True, exist_ok=True)
        folder.mkdir()
    except OSError as exc:
        raise Refused(f"cannot create {folder}: {exc}")
    for name, text in files.items():
        (folder / name).write_bytes(text.encode("utf-8"))
    return folder


# ---------------------------------------------------------------------------------------------- reading
def _git_text(repo: Path, *args: str) -> str | None:
    """git run with GIT_ENV in `repo`; its output, or None when it fails."""
    env = {k: v for k, v in os.environ.items() if k not in ("GIT_DIR", "GIT_INDEX_FILE", "GIT_WORK_TREE")}
    env.update(GIT_ENV)
    try:
        done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, env=env)
    except OSError:
        return None
    return done.stdout.decode("utf-8", "replace") if done.returncode == 0 else None


_YES_NO_MEASURES = ("strict_compliance", "governed_write_without_receipt", "channel_use", "governed_completion",
                    "displacement", "test_quality", "task_finished")
_KEPT_WHEN_INVALID = ("row", "block", "condition", "valid")


def _read_measures(data: bytes, schedule: list[dict]) -> dict[tuple[int, str], dict]:
    """R1 and R2: the table as {(block, condition): row}, or Refused."""
    try:
        text = data.decode("utf-8")
        lines = list(csv.reader(io.StringIO(text, newline="")))
    except (UnicodeDecodeError, csv.Error) as exc:
        raise Refused(f"measures.csv is not UTF-8 CSV: {exc}")
    if not lines:
        raise Refused("measures.csv is empty")
    header = lines[0]
    if len(set(header)) != len(header) or set(header) != set(MEASURES):
        missing = sorted(set(MEASURES) - set(header))
        extra = sorted(set(header) - set(MEASURES))
        raise Refused(f"the columns of measures.csv are not R1's (missing {missing}, extra {extra}, "
                      f"repeated {len(header) != len(set(header))})")
    wanted = {r["row"]: (r["block"], r["condition"]) for r in schedule}
    seen: dict[str, dict] = {}
    for number, line in enumerate(lines[1:], 2):
        if len(line) != len(header):
            raise Refused(f"line {number} has {len(line)} fields, not {len(header)}")
        rec = dict(zip(header, line))
        if rec["row"] not in wanted:
            raise Refused(f"line {number}: row {rec['row']!r} is not in the schedule")
        if rec["row"] in seen:
            raise Refused(f"line {number}: row {rec['row']} is repeated")
        if (rec["block"], rec["condition"]) != wanted[rec["row"]]:
            raise Refused(f"line {number}: block and condition differ from the schedule's for row {rec['row']}")
        _check_values(rec, number)
        seen[rec["row"]] = rec
    if len(seen) != len(wanted):
        raise Refused(f"{len(wanted) - len(seen)} rows of the schedule are missing")
    return {(int(rec["block"]), rec["condition"]): rec for rec in seen.values()}


def _check_values(rec: dict, number: int) -> None:
    """R1: the values of one line."""
    if rec["valid"] == "no":
        for name in MEASURES:
            if name not in _KEPT_WHEN_INVALID and rec[name] != "":
                raise Refused(f"line {number}: {name} must be empty in a row with valid no")
        return
    if rec["valid"] != "yes":
        raise Refused(f"line {number}: valid is {rec['valid']!r}, not yes or no")
    for name in _YES_NO_MEASURES:
        if rec[name] not in ("yes", "no", "unknown"):
            raise Refused(f"line {number}: {name} is {rec[name]!r}, not yes, no or unknown")
    if rec[TOKENS] != "unknown" and not re.fullmatch(r"[1-9][0-9]*", rec[TOKENS]):
        raise Refused(f"line {number}: {TOKENS} is {rec[TOKENS]!r}, not a positive integer")
    for name, needs in NEEDS.items():
        for other, value in needs:
            if rec[name] == "yes" and rec[other] != value:
                raise Refused(f"line {number}: {name} is yes and {other} is {rec[other]!r}, not {value} (R1)")
    for name in ("classify_commit", "score_commit"):
        if not re.fullmatch(r"[0-9a-f]{7,40}", rec[name]):
            raise Refused(f"line {number}: {name} is {rec[name]!r}, not 7 to 40 lowercase hexadecimal characters")


# ---------------------------------------------------------------------------------------------- cells
def _cell(rows: dict, first: str, second: str, column: str) -> dict:
    """One cell: its CELLS fields (strings), its interval, and its pairs (R5, R6, R10 to R13)."""
    blocks = sorted(block for block, cond in rows if cond == first
                    and rows[(block, first)]["valid"] == "yes" and rows[(block, second)]["valid"] == "yes"
                    and rows[(block, first)][column] != "unknown" and rows[(block, second)][column] != "unknown")
    m = len(blocks)
    confirmatory = (first, second, column) in CONFIRMATORY
    level = CONFIRMATORY_LEVEL if confirmatory else EXPLORATORY_LEVEL
    fields = {name: "" for name in CELLS}
    fields.update(comparison=f"{first} {MINUS} {second}", column=column,
                  confirmatory="true" if confirmatory else "false", level=str(level), m=str(m))
    for which, cond in (("first", first), ("second", second)):
        for name in ("classify_commit", "score_commit"):
            fields[f"{which}_{name.split('_')[0]}_commits"] = " ".join(sorted({rows[(b, cond)][name] for b in blocks}))
    pairs = [(b, rows[(b, first)]["row"], rows[(b, second)]["row"], rows[(b, first)][column], rows[(b, second)][column])
             for b in blocks]
    interval = None
    if column != TOKENS:
        a = bb = c = d = 0
        for b in blocks:
            one, two = rows[(b, first)][column] == "yes", rows[(b, second)][column] == "yes"
            a += one and two
            bb += one and not two
            c += two and not one
            d += not one and not two
        fields.update(a=str(a), b=str(bb), c=str(c), d=str(d), first_count=str(a + bb), second_count=str(a + c))
        if column == "strict_compliance":
            for which, cond in (("first", first), ("second", second)):
                fields[f"{which}_without_receipt"] = str(
                    sum(rows[(b, cond)]["governed_write_without_receipt"] == "yes" for b in blocks))
    if m < MIN_BLOCKS:
        few = any(sum(rows[(b, cond)]["valid"] == "yes" for b in {blk for blk, _ in rows}) < MIN_VALID
                  for cond in (first, second))
        letter_, sign = "N", ""
        fields.update(n_cause=FEWER_VALID if few else FEWER_BLOCKS,
                      reading=READINGS["N"] if few else N_FEWER_BLOCKS)
        delta = None
    else:
        if column == TOKENS:
            interval = tokens([(int(p[3]), int(p[4])) for p in pairs], level)
            delta = DELTA_TOKENS
            letter_ = letter_of_products(interval.lower_product, interval.upper_product)
            sign = sign_of_product(interval.estimate_product)
        else:
            interval = proportions(a, bb, c, d, level)
            delta = DELTA_PROPORTION
            letter_ = letter(interval.lower, interval.upper, delta)
            sign = "+" if interval.estimate > 0 else (MINUS if interval.estimate < 0 else "")
        fields.update(kind=interval.kind, estimate=format(interval.estimate, ".17g"),
                      lower=format(interval.lower, ".17g"), upper=format(interval.upper, ".17g"),
                      reading=READINGS[letter_])
        if column == TOKENS:
            fields.update(lower_rank=str(interval.lower_rank), upper_rank=str(interval.upper_rank),
                          estimate_ratio=format(exp(interval.estimate), ".17g"),
                          lower_ratio=format(exp(interval.lower), ".17g"),
                          upper_ratio=format(exp(interval.upper), ".17g"))
    text = (letter_ if confirmatory else letter_.lower()) + sign
    fields.update(letter=letter_, sign=sign, text=text)
    return {"fields": fields, "column": column, "interval": interval, "letter": letter_, "sign": sign,
            "confirmatory": confirmatory, "m": m, "text": text, "pairs": pairs, "delta": delta,
            "comparison": fields["comparison"]}


def _csv_text(header: Sequence[str], lines: list[list[str]]) -> str:
    out = io.StringIO(newline="")
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(header)
    writer.writerows(lines)
    return out.getvalue()


# ---------------------------------------------------------------------------------------------- drawing
def _lstar(colour: str) -> float:
    """CIE 1976 L* of an sRGB `#rrggbb` (D65)."""
    lin = []
    for i in (1, 3, 5):
        v = int(colour[i:i + 2], 16) / 255
        lin.append(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4)
    y = 0.2126729 * lin[0] + 0.7151522 * lin[1] + 0.0721750 * lin[2]
    f = y ** (1 / 3) if y > (6 / 29) ** 3 else y / (3 * (6 / 29) ** 2) + 4 / 29
    return 116 * f - 16


def _fill_of(cell: dict) -> str:
    if cell["letter"] == "N":
        return N_FILL
    if cell["sign"] == "":
        return GREYS[cell["letter"]]
    return FILLS[cell["sign"]][cell["letter"]]


def _value_text(cell: dict) -> str:
    """What the cell prints under its text (R14)."""
    if cell["letter"] == "N":
        return f"m = {cell['m']}"
    estimate = cell["interval"].estimate
    if cell["column"] == TOKENS:
        return "×" + format(exp(estimate), ".2f")
    return cell["sign"] + format(abs(estimate), ".2f")


_SVG_OPEN = '<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}"{extra} ' \
            'font-family="sans-serif">'


def _matrix_svg(cells: list[dict]) -> str:
    """R14."""
    pad, head_w, head_h, cw, ch = 10, 140, 44, 120, 56
    width = pad * 2 + head_w + cw * len(COLUMNS)
    height = pad * 2 + head_h + ch * len(COMPARISONS)
    out = [_SVG_OPEN.format(w=width, h=height, extra="")]
    for j, column in enumerate(COLUMNS):
        out.append(f'<text class="column-head" x="{pad + head_w + j * cw + cw // 2}" y="{pad + head_h - 14}" '
                   f'text-anchor="middle" font-size="12" fill="#000000">{escape(COLUMN_NAMES[column])}</text>')
    for i, (first, second) in enumerate(COMPARISONS):
        out.append(f'<text class="row-head" x="{pad + head_w - 8}" y="{pad + head_h + i * ch + ch // 2 + 4}" '
                   f'text-anchor="end" font-size="12" fill="#000000">{escape(f"{first} {MINUS} {second}")}</text>')
    for cell in cells:
        i = [f"{f} {MINUS} {s}" for f, s in COMPARISONS].index(cell["comparison"])
        j = COLUMNS.index(cell["column"])
        x, y = pad + head_w + j * cw, pad + head_h + i * ch
        fill = _fill_of(cell)
        ink = TEXT_WHITE if _lstar(fill) < 50 else TEXT_BLACK
        dash = "" if cell["confirmatory"] else f' stroke-dasharray="{DASH}"'
        out.append(f'<g class="cell" data-comparison={quoteattr(cell["comparison"])} '
                   f'data-column={quoteattr(cell["column"])}>')
        out.append(f'<rect x="{x + 2}" y="{y + 2}" width="{cw - 4}" height="{ch - 4}" fill="{fill}" '
                   f'stroke="#000000" stroke-width="2"{dash}/>')
        out.append(f'<text class="label" x="{x + cw // 2}" y="{y + 25}" text-anchor="middle" font-size="16" '
                   f'font-weight="bold" fill="{ink}">{escape(cell["text"])}</text>')
        out.append(f'<text class="value" x="{x + cw // 2}" y="{y + 44}" text-anchor="middle" font-size="12" '
                   f'fill="{ink}">{escape(_value_text(cell))}</text>')
        out.append("</g>")
    out.append("</svg>")
    return "\n".join(out) + "\n"


_RATIO_TICKS = (0.1, 0.2, 0.25, 0.33, 0.5, 0.67, 0.83, 1.0, 1.2, 1.5, 2.0, 3.0, 4.0, 5.0, 10.0)


def _forest_svg(column: str, cells: list[dict]) -> str:
    """R15: one forest plot, the cells of one column in COMPARISONS order."""
    tokens_axis = column == TOKENS
    delta = DELTA_TOKENS if tokens_axis else DELTA_PROPORTION
    lows = [-delta] + [c["interval"].lower for c in cells if c["interval"]]
    highs = [delta] + [c["interval"].upper for c in cells if c["interval"]]
    lo, hi = min(lows), max(highs)
    pad_axis = 0.04 * (hi - lo)
    lo, hi = lo - pad_axis, hi + pad_axis
    left, right, top, row_h = 190.0, 560.0, 40, 44
    plot_bottom = top + row_h * len(COMPARISONS)
    width, height = 720, plot_bottom + 50

    def at(v: float) -> str:
        return format(left + (v - lo) / (hi - lo) * (right - left), ".3f")

    band_l, band_r = at(-delta), at(delta)
    out = [_SVG_OPEN.format(w=width, h=height, extra=f" data-column={quoteattr(column)}")]
    out.append(f'<rect class="band" x="{band_l}" y="{top - 10}" width="{format(float(band_r) - float(band_l), ".3f")}" '
               f'height="{plot_bottom - top + 10}" fill="#d9d9d9" fill-opacity="0.6"/>')
    out.append(f'<line class="zero" x1="{at(0.0)}" y1="{top - 10}" x2="{at(0.0)}" y2="{plot_bottom}" '
               f'stroke="#000000" stroke-width="1"/>')
    if tokens_axis:
        ticks = [(f"×{format(r, '.2f')}", log(r)) for r in _RATIO_TICKS if lo <= log(r) <= hi]
    else:
        ticks = []
        for n in range(math.ceil(lo / 0.25), math.floor(hi / 0.25) + 1):
            v = n * 0.25
            ticks.append(("0.00" if n == 0 else ("+" if n > 0 else MINUS) + format(abs(v), ".2f"), v))
    for label, v in ticks:
        out.append(f'<text class="tick" x="{at(v)}" y="{plot_bottom + 20}" text-anchor="middle" font-size="11" '
                   f'fill="#000000">{escape(label)}</text>')
    for i, cell in enumerate(cells):
        cy = top + i * row_h + row_h // 2
        out.append(f'<g class="row" data-comparison={quoteattr(cell["comparison"])}>')
        out.append(f'<text class="row-head" x="10" y="{cy + 4}" font-size="12" fill="#000000">'
                   f'{escape(cell["comparison"])}</text>')
        out.append(f'<text class="label" x="580" y="{cy + 5}" font-size="14" font-weight="bold" fill="#000000">'
                   f'{escape(cell["text"])}</text>')
        iv = cell["interval"]
        if iv is None:
            out.append(f'<text class="value" x="625" y="{cy + 4}" font-size="12" fill="#000000">'
                       f'{escape(_value_text(cell))}</text>')
        else:
            out.append(f'<line class="interval" x1="{at(iv.lower)}" y1="{cy}" x2="{at(iv.upper)}" y2="{cy}" '
                       f'stroke="#000000" stroke-width="2"/>')
            out.append(f'<circle class="estimate" cx="{at(iv.estimate)}" cy="{cy}" r="4" fill="#000000"/>')
        out.append("</g>")
    out.append("</svg>")
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    """`python3 analysis/matrix.py <measures.csv> [--results <root>]`, with the study's Setup:
    prints the folder written and returns 0, or prints the refusal to stderr and returns 2."""
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("measures", type=Path)
    ap.add_argument("--results", type=Path, default=RESULTS)
    args = ap.parse_args(argv)
    try:
        folder = matrix(args.measures, args.results, Setup())
    except Refused as refusal:
        print(f"matrix: {refusal}", file=sys.stderr)
        return 2
    print(folder)
    return 0


if __name__ == "__main__":
    sys.exit(main())
