#!/usr/bin/env python3
"""Writes `wilcox_r.json`, R19's fixture of `specs/analysis.md`: R's outputs for R9, once, with R's
version. Run from anywhere:

    python3 analysis/tests/fixtures/wilcox_r.py [--rscript /opt/homebrew/bin/Rscript]

Each set is m pairs of output tokens (first, second), m from 16 to 20, at 95% and 98.75%, drawn
with a seeded generator. Its differences are computed as R9 computes them (ln p − ln q, p/q the
pair's ratio in lowest terms), with zeros and ties decided on the fractions, and passed to R with
17 significant digits. The cases: `exact` (no zero, no two |dᵢ| equal), and, in the `normal` kind,
one zero, two zeros, one tie (an equal or an inverse ratio, in turn), and a zero and a tie.

R gives, for each set: `wilcox.test(d, conf.int = TRUE, conf.level = level)`'s estimate and limits
in the exact kind, and with `exact = FALSE` in the normal kind; and the median of the Walsh
averages. Besides, `qsignrank((1 - level)/2, m)` for m from 1 to 20 at both levels. Standard
library only; R is the reference implementation (R 4.6.2 when written).
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import random
import subprocess
import tempfile
from fractions import Fraction
from math import exp, log
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "wilcox_r.json"
SEED = 20261210
LEVELS = (0.95, 0.9875)
SIZES = (16, 17, 18, 19, 20)
CASES = ("exact", "one zero", "two zeros", "one tie", "zero and tie")

R_SCRIPT = r"""
args <- commandArgs(trailingOnly = TRUE)
sets <- read.csv(args[1], colClasses = c("character", "numeric", "character", "integer", "character"))
out <- file(args[2], "w")
writeLines("id,estimate,lower,upper,walsh_median", out)
f <- function(x) sprintf("%.17g", x)
for (id in unique(sets$id)) {
  s <- sets[sets$id == id, ]
  s <- s[order(s$i), ]
  d <- as.numeric(s$d)
  level <- s$level[1]
  exact <- s$kind[1] == "exact"
  r <- if (exact) wilcox.test(d, conf.int = TRUE, conf.level = level)
       else suppressWarnings(wilcox.test(d, conf.int = TRUE, conf.level = level, exact = FALSE))
  w <- outer(d, d, "+") / 2
  w <- w[!lower.tri(w)]
  writeLines(paste(id, f(r$estimate), f(r$conf.int[1]), f(r$conf.int[2]), f(median(w)), sep = ","), out)
}
close(out)
q <- file(args[3], "w")
writeLines("m,level,q", q)
for (level in c(0.95, 0.9875)) for (m in 1:20)
  writeLines(paste(m, level, qsignrank((1 - level) / 2, m), sep = ","), q)
close(q)
cat(R.version.string)
"""


def log_difference(first: int, second: int) -> float:
    ratio = Fraction(first, second)
    return log(ratio.numerator) - log(ratio.denominator)


def key(first: int, second: int) -> Fraction:
    """|dᵢ| as a fraction ≥ 1, so that equal and inverse ratios share it."""
    ratio = Fraction(first, second)
    return max(ratio, 1 / ratio)


def draw(rng: random.Random, m: int, case: str, n: int) -> list[list[int]]:
    """m pairs of the case; no coincidence beyond the ones the case asks for."""
    while True:
        pairs = []
        for _ in range(m):
            second = rng.randint(4000, 40000)
            first = max(1, round(second * exp(rng.gauss(0.12, 0.25))))
            pairs.append([first, second])
        zeros = {"one zero": 1, "two zeros": 2, "zero and tie": 1}.get(case, 0)
        for j in range(zeros):
            pairs[j][0] = pairs[j][1]
        if case in ("one tie", "zero and tie"):
            i, j = zeros, zeros + 1
            p, q = pairs[i]
            if n % 2 == 0:
                pairs[j] = [3 * p, 3 * q] if 3 * q <= 120000 else [p, q]      # an equal ratio
            else:
                pairs[j] = [q, p]                                              # an inverse ratio
        keys = [key(f, s) for f, s in pairs]
        n_zero = sum(1 for k in keys if k == 1)
        nonzero = [k for k in keys if k != 1]
        n_tied = len(nonzero) - len(set(nonzero))
        want = {"exact": (0, 0), "one zero": (1, 0), "two zeros": (2, 0), "one tie": (0, 1),
                "zero and tie": (1, 1)}[case]
        if (n_zero, n_tied) == want:
            return pairs


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--rscript", default="/opt/homebrew/bin/Rscript")
    args = ap.parse_args()
    rng = random.Random(SEED)
    sets = []
    n = 0
    for level in LEVELS:
        for case in CASES:
            for m in SIZES:
                pairs = draw(rng, m, case, n)
                n += 1
                sets.append({"id": f"s{n:02d}", "level": level, "kind": "exact" if case == "exact" else "normal",
                             "case": case, "pairs": pairs,
                             "d": [format(log_difference(f, s), ".17g") for f, s in pairs]})
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        rows = io.StringIO()
        w = csv.writer(rows, lineterminator="\n")
        w.writerow(["id", "level", "kind", "i", "d"])
        for s in sets:
            for i, d in enumerate(s["d"], 1):
                w.writerow([s["id"], s["level"], s["kind"], i, d])
        (tmp / "sets.csv").write_text(rows.getvalue())
        (tmp / "run.R").write_text(R_SCRIPT)
        done = subprocess.run([args.rscript, "--vanilla", str(tmp / "run.R"), str(tmp / "sets.csv"),
                               str(tmp / "out.csv"), str(tmp / "q.csv")],
                              capture_output=True, text=True, check=True)
        version = done.stdout.strip()
        got = {r["id"]: r for r in csv.DictReader((tmp / "out.csv").open())}
        qs = [{"m": int(r["m"]), "level": float(r["level"]), "q": int(r["q"])}
              for r in csv.DictReader((tmp / "q.csv").open())]
    for s in sets:
        r = got[s["id"]]
        s["r"] = {k: r[k] for k in ("estimate", "lower", "upper")}
        s["walsh_median"] = r["walsh_median"]
    fixture = {
        "source": "R19 of specs/analysis.md: R's wilcox.test and qsignrank, run once by wilcox_r.py",
        "r_version": version,
        "seed": SEED,
        "note": "d as R9 computes it, passed to R with 17 significant digits; numbers as format(x, '.17g') "
                "strings. Exact kind: compare estimate and limits to 1e-9. Normal kind: limits within 2e-4 "
                "(R's root search, tolerance 1e-4), the estimate against walsh_median to 1e-9.",
        "sets": sets,
        "qsignrank": qs,
    }
    OUT.write_text(json.dumps(fixture, indent=1, sort_keys=True) + "\n")
    print(f"{OUT}: {len(sets)} sets, {len(qs)} quantiles, {version}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
