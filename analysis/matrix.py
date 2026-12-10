#!/usr/bin/env python3
"""The verdict matrix of lex-imperfecta (`specs/analysis.md`): reads one table of measures per run
and writes section 9's matrix, six comparisons by seven columns, each cell with its blocks, counts,
estimate, interval, letter and reading, and its drawing. It changes nothing it reads and writes
only its output folder (I1); the same inputs give the same bytes (I2).

    python3 analysis/matrix.py <measures.csv> [--results <root>]

INTERFACE SKELETON. The functions below have their contracts in their docstrings and do nothing:
`matrix` writes nothing and returns the folder it would write; the others return None. Standard
library only, Python 3.11.6 (D3).

Input (R1): `measures.csv`, UTF-8, a header row with the columns of MEASURES, then one line per row of
`protocol/schedule.csv` (its `row`, `block` and `condition`, in any order). `valid` is `yes` or
`no`. In a valid row `output_tokens` is a positive integer written without a sign or leading zero,
the other measures `yes` or `no`, any measure may be `unknown`, and `classify_commit` and
`score_commit` are 7 to 40 lowercase hexadecimal characters. In a row with `valid` `no` every field
but `row`, `block`, `condition` and `valid` is empty.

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
    the SHA-256 of the two files' bytes, "python": platform.python_version()}, written as
    json.dumps(..., indent=1, sort_keys=True) and a final newline.
"""
from __future__ import annotations

import argparse
import importlib.util
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from math import log
from pathlib import Path

ANALYSIS = Path(__file__).resolve().parent
REPO = ANALYSIS.parent
RESULTS = Path.home() / "Documents" / "NGI" / "lex-imperfecta-results"      # R3's default <root>
GIT_ENV = {"GIT_OPTIONAL_LOCKS": "0", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1"}
SCHEDULE = Path("protocol") / "schedule.csv"                                 # R2, read in Setup.repo
COMMITTED = ("analysis", "protocol/margin.py")                               # R2: no uncommitted change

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
    scale and the ranks those of `cells.csv`'s lower_rank and upper_rank."""
    kind: str
    estimate: float
    lower: float
    upper: float
    lower_rank: int | None = None
    upper_rank: int | None = None


def z_of(level: float) -> float:
    """R6: the normal quantile at 1 − (1 − level)/2."""


def proportions(a: int, b: int, c: int, d: int, level: float) -> Interval:
    """R7 and R8 on the paired table of a cell, m = a + b + c + d > 0: a with the outcome in both
    runs, b in the first only, c in the second only, d in neither. When a + b or a + c is 0 or m,
    `margin.newcombe(a + b, a + c, m, level)` and kind "independent"; otherwise R7's limits, with
    Wilson limits from `margin.wilson` at z_of(level), and kind "paired". The estimate is
    θ = (b − c)/m."""


def log_difference(first: int, second: int) -> float:
    """R9: with p/q equal to first/second in lowest terms, ln p − ln q."""


def signrank_k(m: int, level: float) -> int:
    """R9, kind exact: the smallest q with P(V ≤ q) ≥ (1 − level)/2 under the exact distribution
    of the signed-rank statistic V for m, as R's `qsignrank`, or 1 if that q is 0. For m ≥ 1."""


def tokens(pairs: Sequence[tuple[int, int]], level: float) -> Interval:
    """R9 on a cell's m blocks, each (first, second) the two runs' `output_tokens`: the
    differences by `log_difference`; zeros and ties decided on the fractions; kind "exact" or
    "normal"; the median of the Walsh averages and the limits of R9, on the log scale, with their
    ranks. For m ≥ 16."""


def letter(lower: float, upper: float, delta: float) -> str:
    """R10: "A" to "E" for the interval [lower, upper] against the band (−delta, +delta), decided
    on the values as given."""


def matrix(measures: Path, results: Path = RESULTS, setup: Setup | None = None) -> Path:
    """Read `measures` (R1) and write `<results>/matrix-<commit>/` (R3) with the files of the
    module's docstring; return that folder.

    Refusals: raise Refused, writing nothing, when `measures` is not UTF-8 CSV, has a column
    missing or extra, a line whose `row`, `block` and `condition` differ
    from the schedule's, a row missing or repeated, or a value outside R1's (R2); when Setup.repo
    has no commit, has an uncommitted change under COMMITTED, or holds `results` (R2); and when the
    output folder exists (R3)."""
    return Path(results) / "matrix-0000000"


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
