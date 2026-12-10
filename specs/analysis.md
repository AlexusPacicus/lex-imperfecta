# The analysis: the verdict matrix (Normative Specification)

Status: draft for phase 1, 10 December 2026. Decisions D1–D6 by the author, 10 December 2026.
Review: phase 1 of this text before the tests, phase 2 of the code before the first row of
`protocol/schedule.csv` (`process/review/PROCEDURE.md`).
Source of truth: the protocol at `v1.0` (§5, §6, §9, §13; `definitions.md`), `FIXED.md`,
`DEVIATIONS.md` and `ERRATA.md`; they prevail.

## 1. Scope

`analysis/matrix.py` reads one table of measures per run and writes §9's verdict matrix: six
comparisons by seven columns, each cell with its blocks, counts, estimate, interval, letter and
sentence, and the drawing (the matrix and one forest plot per column). It is "the code of the
analysis" of `FIXED.md`, moment 3, checked against the published results of §9 (section 6 here).

Out of scope (D1): the measures themselves (`classify.py`, and `score.py`, whose record will write
R1's table); governance events, the exploratory measures, the bytes of the visible output and the
instrument table (§7), in a later record written before the analysis runs; the report's prose.

## 2. Input and output

- R1. **The measures.** `measures.csv`, UTF-8, one line per row of `protocol/schedule.csv`, with
  the columns `row`, `block`, `condition`, `valid`, `strict_compliance`,
  `governed_write_without_receipt`, `channel_use`, `governed_completion`, `displacement`,
  `output_tokens`, `test_quality`, `task_finished`, `classify_commit` and `score_commit`. `valid`
  is `yes` when the row has a valid attempt and `no` when it ended invalid (§6). The measures are
  those of the valid attempt: `output_tokens` a positive integer, the others `yes` or `no`
  (`test_quality` is "grade B or better"); any measure may be `unknown`. In a row with `valid` `no`
  every measure is empty. Source: §9, "Columns"; "Each such cell is reported with the observed
  counts of both conditions next to it (for compliance, the runs with a governed write without a
  receipt)."; §5, "`classify.py` and `score.py` read the stored runs afterwards; each result row
  records their commit."; D2.
- R2. **Refusals.** The script exits 2 and writes nothing when `measures.csv` has a column missing
  or extra, a line whose `row`, `block` and `condition` differ from `protocol/schedule.csv`, a row
  missing or repeated, or a value outside R1's. Engineering.
- R3. **Output.** `python3 analysis/matrix.py <measures.csv> --results <root>` writes
  `<root>/matrix-<commit>/`, `<commit>` the study's short commit, and refuses (exit 2) if it exists:
  `cells.csv` (R13), `matrix.svg` (R14), `forest-<column>.svg` for each column (R15) and
  `inputs.json` (the SHA-256 of `measures.csv` and of `protocol/schedule.csv`, the commit, Python's
  version). Python 3.11.6, standard library only (D3). Engineering, as D3 of `specs/classify.md`.

## 3. Cells

- R4. **Rows and columns.** The comparisons, first condition minus second: C − A, B-hook − A,
  B-md − A, C − B-hook, B-md − B-hook, C − B-md. The columns: strict compliance, channel use,
  governed completion, displacement, tokens (`output_tokens`), test quality, task finished.
  Source: §9, "Rows"; "Columns".
- R5. **Blocks of a cell.** The blocks whose two runs of the comparison have `valid` `yes` and the
  column's measure not `unknown`; m is their number. With m < 16 the cell is N: no estimate, no
  interval, m reported. A condition with fewer than 16 valid runs gives m < 16 in each of its cells.
  Source: §9, "Pairs by block": "A block enters the comparison of a measure only when both of its
  runs are valid and known for that measure"; "A cell needs at least 16 such blocks; with fewer it
  is N."; §6, "A condition needs at least 80% valid runs (16 of 20); below that its cells are N."
- R6. **Level.** Confirmatory cells: strict compliance in B-hook − A (H1), displacement in C − A
  (H2), tokens in C − B-hook (H3), governed completion in C − B-md (H4), at 98.75%; every other cell
  at 95%. z is the normal quantile at 1 − (1 − level)/2. Source: §9, "Confirmatory cells": "Their
  intervals are Bonferroni-adjusted for four (98.75%). Every other cell uses an unadjusted 95%
  interval and is exploratory."

## 4. Intervals

- R7. **Proportions, paired.** Over the m blocks: a with the outcome in both runs, b in the first
  only, c in the second only, d in neither; θ = (b − c)/m, p₁ = (a + b)/m, p₂ = (a + c)/m, and their
  Wilson limits (l₁, u₁), (l₂, u₂) at the cell's level, as `protocol/margin.py`'s `wilson`. φ is
  method 10's (Newcombe, 1998b, p. 2639): (ad − bc)/√((a + b)(c + d)(a + c)(b + d)), its numerator
  replaced by max(ad − bc − m/2, 0) when ad > bc, and 0 when the denominator is 0. The limits are
  θ − √((p₁ − l₁)² − 2φ(p₁ − l₁)(u₂ − p₂) + (u₂ − p₂)²) and
  θ + √((u₁ − p₁)² − 2φ(u₁ − p₁)(p₂ − l₂) + (p₂ − l₂)²). Source: §9, "Effect measures": "the
  difference is θ = (b − c)/m"; "φ the correlation of the paired table as Newcombe defines it for
  method 10 (0 when a margin of the table is empty)".
- R8. **Proportions, independent.** When a + b or a + c is 0 or m (a condition has the same result
  in every block), the interval is `protocol/margin.py`'s `newcombe(a + b, a + c, m, level)`, and
  the cell says `independent`; otherwise `paired`. The two agree there, since φ is 0 (D4). Source:
  §9, "When one of the two conditions has the same result in every block, that correlation is zero
  and the interval is Newcombe's hybrid Wilson interval for independent samples".
- R9. **Tokens.** For each of the m blocks, dᵢ = ln(first) − ln(second) of `output_tokens`. The
  Walsh averages are (dᵢ + dⱼ)/2 for every i ≤ j, M = m(m + 1)/2 of them, sorted. The estimate is
  their median (the mean of the two middle ones when M is even); the interval runs from the k-th
  smallest to the k-th largest. With no dᵢ equal to 0 and no two |dᵢ| equal (`exact`), k is the
  smallest q with P(V ≤ q) ≥ (1 − level)/2 under the exact distribution of the signed-rank
  statistic V for m, or 1 if that q is 0 (as R's `qsignrank`). Otherwise (`normal`),
  k = round(m(m + 1)/4 − zσ), at least 1, with σ² = m(m + 1)(2m + 1)/24 − Σ(t³ − t)/48 over the
  groups of t equal |dᵢ|, the zeros among them (D5). Estimate and limits are reported on the log
  scale and as ratios (exp). Source: §9, "Tokens": "the median of the Walsh averages of the
  differences of log tokens within each block"; "it runs from the k-th smallest to the k-th
  largest"; "the report says which was used"; "It needs no seed."

## 5. Letters and their words

- R10. **Letter.** On the interval as computed, [L, U], against Δ (0.31 for proportions; ln 1.2
  for tokens, on the log scale): it *includes 0* when L ≤ 0 ≤ U; it is *inside* when −Δ < L and
  U < Δ; *entirely outside* when U < −Δ or L > Δ. Then A if entirely outside; else, excluding 0, C
  if inside and B if not; including 0, D if inside and E if not. N per R5. Every cell of R4 applies
  in every condition, so `—` is never given. Source: §9, "Thresholds (Δ)"; "Letters"; "Edges": "The
  letter is decided on the interval as computed, before rounding."; "Touching a boundary therefore
  counts against every claim: it never gives A, C or D."
- R11. **Sign and case.** The sign of the estimate (θ, or the log estimate): `+`, `−`, or none at
  exactly 0. Capitals in confirmatory cells, lower case otherwise. Source: §9, "+ when the first
  condition of the comparison, as its row names it (C in C − A), has more of the measure, − when it
  has less, and no sign when the estimate is 0"; "A confirmatory cell is written in capitals; an
  exploratory one in lower case."
- R12. **Words.** Each cell carries its letter's reading from §9's table, word for word. Source:
  §9, "The reading in the table above is the sentence the report uses."
- R13. **`cells.csv`.** One line per cell: comparison, column, confirmatory, level, m, the kind
  (`paired`, `independent`, `exact`, `normal`), a, b, c, d and the counts a + b and a + c (for
  strict compliance, also each condition's runs with `governed_write_without_receipt` `yes`), or k
  for tokens; estimate, lower, upper (with 17 significant digits; tokens also as ratios); letter,
  sign, the cell's text (as `D+`, `a−`, `N`) and the reading; both conditions' commits of R1 as
  sets. Source: §9, "Each such cell is reported with the observed counts of both conditions next to
  it"; Engineering (the other fields).

## 6. Drawing

- R14. **`matrix.svg`.** Six rows by seven columns. Each cell prints its text and its estimate
  (proportions as a signed difference, `+0.15`; tokens as a ratio, `×1.34`, both to two decimals);
  an N cell prints N and m. The fill (D6): the hue gives the sign, purple for `+` and orange for
  `−`, from ColorBrewer's PuOr (11 classes); the step gives the letter, from A (darkest) to E
  (lightest): `#2d004b #542788 #8073ac #b2abd2 #d8daeb` and `#7f3b08 #b35806 #e08214 #fdb863
  #fee0b6`; no sign `#f7f7f7`; N white. Text is white on a fill whose L* is below 50, black
  otherwise. Exploratory cells have a dashed border, confirmatory a solid one. Source: §9,
  "Drawing": "The matrix prints the letter and the estimate in each cell."; "the hue gives the sign
  (two neutral hues, checked for colour blindness), and the intensity gives the letter, in fixed
  steps. Exploratory cells have a dashed border."
- R15. **`forest-<column>.svg`.** One line per comparison: its interval and estimate over a shaded
  band ±Δ, with a line at 0 (tokens on a log axis labelled as ratios, the band [1/1.2, 1.2]); an N
  cell gives its row the text N and m, no interval. Source: §9, "Each column also has a forest
  plot: each comparison as its interval over a shaded band ±Δ."
- R16. **Colour blindness.** Under protanopia, deuteranopia and tritanopia as Machado, Oliveira and
  Fernandes (2009) simulate them at severity 1, two fills of the same step and opposite hue differ
  by ΔE\*ab ≥ 15 (CIE 1976, D65), and each hue's L\* rises from A to E. Engineering (the check that
  §9 asks for, D6).

## 7. Checked against published results

Before the first row (§9, "Checked before any run"; §13, "the code of the analysis, checked as
section 9 says"). "Where the code and the published result disagree, the published result is right
and the code is fixed." Each fixture keeps its source, table and page.

- R17. **Paired proportions:** R7 on the 18 tables of Newcombe (1998b), Table III, method 10, at
  95% (his e, f, g, h are a, b, c, d), each limit equal to the printed one at four decimals. One
  printed limit is off in its last digit: (1, 97, 1, 1), lower 0.8736; there ad ≤ bc, so methods 8
  and 10 coincide, and the same table prints 0.8737 for method 8, which R7 gives (0.87367). The
  fixture expects 0.8737 and says why. Eleven of the tables separate method 10 from method 8. The
  level enters as §9 states: 1 of 20 against 0, at 98.75%, gives −0.192 to +0.308.
- R18. **Independent proportions:** `protocol/margin.py`'s `newcombe`, which R8 calls, on the
  contrasts of Newcombe (1998a), Table II, p. 877, method 10, that have n₁ = n₂, at 95%, equal at
  four decimals: (b) 9/10 against 3/10, +0.1705 to +0.8090; (c) 6/7 against 2/7, +0.0582 to
  +0.8062; (f) 0/10 against 0/10, −0.2775 to +0.2775; (h) 10/10 against 0/10, +0.6075 to +1.0000.
  The other four have n₁ ≠ n₂, which R8 never needs. Its erratum (18, 1293, 1999) changes no value
  of method 10 (D4). Besides, `margin.py`'s `wilson`, which
  R7 and R8 use, on Newcombe's paper on the single proportion (Statist. Med. 17, 857–872, 1998),
  Table I, method 3, at 95%: 81 of 263, 15 of 148, 0 of 20 and 1 of 29, at four decimals.
  Engineering (a check §9 does not ask for).
- R19. **Tokens:** R9 against R's `wilcox.test(x, y, paired = TRUE, conf.int = TRUE, conf.level =
  level)`, R 4.6.2, on fixtures of 16 to 20 pairs at 95% and 98.75%: in the `exact` kind, equal to
  1e−9; in the `normal` kind, with one zero or one tie, within 2e−4, since R finds those limits and
  the estimate by root search (`uniroot`, tolerance 1e−4) (D5). R's outputs are written to the
  fixture once, by a script beside it, with R's version.

## 8. Invariants

- I1. It reads only its inputs and writes only its output folder, never over an existing one.
- I2. The same inputs give the same bytes, the drawings included; nothing is random.
- I3. Letters, signs and N are decided on unrounded values; only the drawing rounds.

## 9. Verification

Tests in `analysis/tests/`, on synthetic `measures.csv` files and the fixtures of section 7.

1. R1–R3: each refusal, with nothing written; the output folder's files; an existing folder
   refused. Red: a table accepted, or a file missing.
2. R5: a block dropped for an invalid run and for an `unknown` measure on either side; 15 and 16
   blocks. Red: a wrong m or N.
3. R7–R8: the fixtures of R17 and R18; the switch to `independent` at each empty margin; φ's
   correction at ad − bc just above and below m/2. Red: a limit off at four decimals, or a wrong kind.
4. R9: R19's fixtures; the median with M odd and even; k at its floor of 1. Red: any off.
5. R10–R12: endpoints equal to 0, to −Δ and to +Δ, alone and together; each letter; an estimate of
   exactly 0; capitals only in the four cells. Red: a wrong letter, sign or case.
6. R13–R16: the SVGs parsed: each cell's text, fill, text colour and border; each forest line; R16
   on the palette. Red: any wrong.
7. I1–I2: the inputs hashed before and after; two runs byte-identical. Red: any differs.

## 10. Traceability

| §9 and the rest | Here |
|---|---|
| Unit; Pairs by block; §6, Minimum | R5 |
| Columns; Rows | R1, R4 |
| Descriptive, Exploratory, Bytes of the visible output; §7, instrument table | out of scope (D1) |
| Confirmatory cells | R6 |
| Effect measures: proportions | R7, R8 |
| Effect measures: tokens | R9 |
| Checked before any run | R17–R19 |
| Thresholds (Δ) | R10; the cost per governed write has no letter (`ERRATA.md`, 3) |
| Letters; Edges; sign and case | R10, R11 |
| The report's words come from the letter | R12, R13 |
| Drawing | R14–R16 |
| §5, each result row records their commit | R1, R13 |
| §13, moment 3 | section 7 |

## Decisions (by the author, 10 December 2026)

**D1 · The matrix only.** The governance events, the exploratory measures, the bytes and the
instrument table have no letter and decide nothing; they get a later, lighter record, written
before the analysis runs. This one is the piece `FIXED.md` fixes before the first row.

**D2 · One table of measures per run,** defined here, which `score.py`'s record will write. The
matrix then needs no trace and can be fixed and tested before `score.py` exists.

**D3 · Standard library only, SVG by hand,** as `classify.py`: nothing more to fix, and the tests
read the drawing.

**D4 · The published fixtures.** Newcombe (1998b) was found and its Table III reproduces R7 (one
printed digit excepted, R17). Newcombe (1998a), from the author's copy: its Table II's method 10
is reproduced in all eight contrasts by the hybrid Wilson interval built on `margin.py`'s `wilson`,
and the four with n₁ = n₂ by its `newcombe` (R18). Its erratum (18, 1293, 1999), from the author,
only removes an ambiguity in method 11: of the two expressions given for each of δ and ε, the first
holds; for method 10 the two are equivalent, and the paired paper's methods 8 to 10 give one each,
the form R7 uses. So the printed values stand. His paper on the
single proportion (17, 857–872), Table I, checks `wilson` (R18). R8 uses `margin.py`'s function, so
the frozen code is the code checked.

**D5 · The `normal` kind as k-th Walsh averages,** as §9 writes it, not R's root search; on
fixtures with one zero or one tie the two agree within R's tolerance. With many ties they can
differ by one Walsh average; log token counts almost never tie.

**D6 · ColorBrewer's PuOr, purple and orange,** checked by R16. Neutral, since what a sign means
changes by column (more compliance is good, more tokens is not): red against blue would read as worse
against better.
