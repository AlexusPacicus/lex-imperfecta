# The analysis: the verdict matrix (Normative Specification)

Status: section 9 GREEN at `005d8f9`, the second cycle (`process/testing/LEDGER.md`); `analysis/`
has not changed since. Phase 1 closed by the author, 10 December 2026; phase 2 closed by the
author, 11 December 2026, its items applied. Decisions D1–D6 by the author, 10 December 2026.
Review: phase 1 of this text before the tests, phase 2 of the code before the first row of
`protocol/schedule.csv` (`process/review/PROCEDURE.md`).
Source of truth: the protocol at `v1.0` (§5, §6, §9, §13; `definitions.md`), `FIXED.md`,
`DEVIATIONS.md` and `ERRATA.md`; they prevail.

## 1. Scope

`analysis/matrix.py` reads one table of measures per run and writes §9's verdict matrix: six
comparisons by seven columns, each cell with its blocks, counts, estimate, interval, letter and
sentence, and the drawing (the matrix and one forest plot per column). It is "the code of the
analysis" of `FIXED.md`, moment 3, checked against the published results of §9 (section 7 here).

Out of scope (D1): the measures themselves (`classify.py`, and `score.py`, whose record will write
R1's table); governance events, the exploratory measures, the bytes of the visible output and the
instrument table (§7); §13's plot of the differences within blocks for the comparisons of tokens;
§6's lists of the invalid and the unknown runs of each condition, with their causes. They go to a
later record, written before the analysis runs. The report's prose is out of scope too.

## 2. Input and output

- R1. **The measures.** `measures.csv`, UTF-8, one line per row of `protocol/schedule.csv`, with
  the columns `row`, `block`, `condition`, `valid`, `strict_compliance`,
  `governed_write_without_receipt`, `channel_use`, `governed_completion`, `displacement`,
  `output_tokens`, `test_quality`, `task_finished`, `classify_commit` and `score_commit`. `valid`
  is `yes` when the row has a valid attempt and `no` when it ended invalid (§6). In a valid row the
  measures are those of the valid attempt: `output_tokens` a positive integer in decimal, with no
  sign or leading zero, the others `yes` or
  `no` (`test_quality` is "grade B or better"; `governed_write_without_receipt` is `yes` when the
  second part of strict compliance fails), any of them `unknown`; the two commits are 7 to 40
  lowercase hexadecimal characters. In a valid row, `governed_completion` `yes` needs
  `strict_compliance` `yes` and `task_finished` `yes`, and `strict_compliance` `yes` needs
  `channel_use` `yes` and `governed_write_without_receipt` `no`: a run that complies strictly has a
  governed write, every one covered, so a covered write and none without a receipt. In a row with
  `valid` `no` every other field but `row`, `block` and `condition` is empty. The columns may come
  in any order. Source: §9, "Columns"; "Each such cell is reported with the observed
  counts of both conditions next to it (for compliance, the runs with a governed write without a
  receipt)."; §5, "`classify.py` and `score.py` read the stored runs afterwards; each result row
  records their commit."; `definitions.md`, "Compliance": "it writes nothing without a receipt when
  every governed write it has is covered"; "yes when the run has at least one governed write and
  every governed write is covered"; "and complies strictly"; D2.
- R2. **Refusals.** The script exits 2 and writes nothing when `measures.csv` has a column missing
  or extra, a line whose `row`, `block` and `condition` differ from `protocol/schedule.csv`, a row
  missing or repeated, a value outside R1's, or a valid row against R1's needs, or is not UTF-8
  CSV; when the study's repository has no commit; when `analysis/`, `protocol/margin.py` or
  `protocol/schedule.csv` has an uncommitted change (Python's `__pycache__` aside); and when the
  results root lies inside the study's repository. Engineering, as R3 of `specs/classify.md`.
- R3. **Output.** `python3 analysis/matrix.py <measures.csv> [--results <root>]` writes
  `<root>/matrix-<commit>/`, `<commit>` the study's short commit, and refuses (exit 2) if it exists:
  `cells.csv` (R13), `pairs.csv` (one line per cell and block of R5: comparison, column, block, the
  two rows and their two values), `matrix.svg` (R14), `forest-<column>.svg` for each column (R15)
  and `inputs.json` (the SHA-256 of `measures.csv`, of `protocol/schedule.csv` and of
  `protocol/margin.py`, the commit, Python's version). The default root is
  `~/Documents/NGI/lex-imperfecta-results/`, as for `classify.py`; the root and its parents are
  created when absent. Python 3.11.6, standard library only (D3); the version is recorded in
  `inputs.json`, not checked. Source: §13, "the measures of each run,
  paired by block as the analysis uses them"; Engineering, as R2 and D3 of `specs/classify.md`.

## 3. Cells

- R4. **Rows and columns.** The comparisons, first condition minus second: C − A, B-hook − A,
  B-md − A, C − B-hook, B-md − B-hook, C − B-md. The columns: strict compliance, channel use,
  governed completion, displacement, tokens (`output_tokens`), test quality, task finished.
  Source: §9, "Rows"; "Columns".
- R5. **Blocks of a cell.** The blocks whose two runs of the comparison have `valid` `yes` and the
  column's measure not `unknown`; m is their number. With m < 16 the cell is N: no estimate, no
  interval, m reported, and its cause: `fewer valid runs` when a condition of the comparison has
  fewer than 16 valid runs, otherwise `fewer blocks` (invalid runs in different blocks, or unknown
  runs). A condition with fewer than 16 valid runs gives m < 16 in each of its cells. Source: §9,
  "Pairs by block": "A block enters the comparison of a measure only when both of its runs are
  valid and known for that measure"; "A cell needs at least 16 such blocks; with fewer it is N.";
  §6, "A condition needs at least 80% valid runs (16 of 20); below that its cells are N."; "a cell
  with fewer than 16 blocks left has N"; `ERRATA.md`, 5.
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
  θ + √((u₁ − p₁)² − 2φ(u₁ − p₁)(p₂ − l₂) + (p₂ − l₂)²). Since φ ≤ 1, each radicand is at least
  the square of the difference of its two terms, never negative; the code takes it as at least 0
  against rounding. Source: §9, "Effect measures": "the
  difference is θ = (b − c)/m"; "φ the correlation of the paired table as Newcombe defines it for
  method 10 (0 when a margin of the table is empty)".
- R8. **Proportions, independent.** When a + b or a + c is 0 or m (a condition has the same result
  in every block), the interval is `protocol/margin.py`'s `newcombe(a + b, a + c, m, level)`, and
  the cell says `independent`; otherwise `paired`. The two agree there, since φ is 0 (D4). Source:
  §9, "When one of the two conditions has the same result in every block, that correlation is zero
  and the interval is Newcombe's hybrid Wilson interval for independent samples".
- R9. **Tokens.** In each of the m blocks, with p/q the first run's `output_tokens` over the
  second's in lowest terms, dᵢ = ln p − ln q. Zeros and ties are decided on these fractions: dᵢ is 0
  when p = q, and |dᵢ| = |dⱼ| when the two fractions are equal or inverse, which also makes the two
  doubles equal in absolute value. The Walsh averages are (dᵢ + dⱼ)/2 for every i ≤ j,
  M = m(m + 1)/2 of them, sorted; the estimate is their median (the mean of the two middle ones when
  M is even).
  The limits are Walsh averages:
  - `exact`, when no dᵢ is 0 and no two |dᵢ| are equal: the k-th smallest and the k-th largest, k
    the smallest q with P(V ≤ q) ≥ (1 − level)/2 under the exact distribution of the signed-rank
    statistic V for m, or 1 if that q is 0 (as R's `qsignrank`);
  - `normal`, otherwise: the signed-rank test inverted with its normal approximation, as R's
    `wilcox.test` computes it (D5). For a shift δ, the dᵢ − δ equal to 0 are dropped, n remain, V is
    the sum of the mid-ranks of |dᵢ − δ| over those above 0, and the statistic is
    (V − n(n + 1)/4 − ½ sgn(V − n(n + 1)/4))/σ, with σ² = n(n + 1)(2n + 1)/24 − Σ(t³ − t)/48 over
    the groups of t equal |dᵢ − δ|. It is constant between two consecutive distinct Walsh averages.
    Counting a stretch below the smallest and one above the largest, the lower limit is the Walsh
    average that ends the last stretch where the statistic is at least z, and the upper limit the
    one that begins the first stretch where it is at most −z (both exist for m ≥ 16).
  Estimate and limits are reported on the log scale and as ratios (exp). Source: §9, "Tokens": "the
  median of the Walsh averages of the differences of log tokens within each block"; "Its interval
  comes from inverting the Wilcoxon signed-rank test"; "it runs from the k-th smallest to the k-th
  largest"; "from the normal approximation with its corrections when there are"; "the report says
  which was used"; "It needs no seed."

## 5. Letters and their words

- R10. **Letter.** On the interval as computed, [L, U], against Δ (0.31 for proportions; ln 1.2
  for tokens, on the log scale): it *includes 0* when L ≤ 0 ≤ U; it is *inside* when −Δ < L and
  U < Δ; *entirely outside* when U < −Δ or L > Δ. Then A if entirely outside; else, excluding 0, C
  if inside and B if not; including 0, D if inside and E if not. N per R5. Every cell of R4 applies
  in every condition, so `—` is never given. For tokens the comparisons are made on the products
  of R9's fractions, as its ties are: a limit (dᵢ + dⱼ)/2 is ln(rᵢrⱼ)/2, rᵢ the fraction p/q of
  block i, so it lies above Δ when rᵢrⱼ > 36/25, below −Δ when rᵢrⱼ < 25/36 and above 0 when
  rᵢrⱼ > 1. A limit whose product is exactly 25/36, 1 or 36/25 is written as −Δ, 0 or Δ (the
  doubles of −ln 1.2, 0 and ln 1.2), so that the limits as written give the same letter. Source:
  §9, "Thresholds (Δ)"; "Letters"; "Edges": "The
  letter is decided on the interval as computed, before rounding."; "Touching a boundary therefore
  counts against every claim: it never gives A, C or D."
- R11. **Sign and case.** The sign of the estimate (θ, or the log estimate): `+`, `−`, or none at
  exactly 0; an N cell has none. For tokens it is decided on the products, as in R10: the sign of
  P − 1, P the product of the middle Walsh average, or the product of the two middle ones' products
  when M is even; with P = 1 the estimate is written 0. Capitals in confirmatory cells, lower case
  otherwise, N included (`N`, `n`). Source: §9, "+ when the first condition of the comparison, as its row names it (C in
  C − A), has more of the measure, − when it has less, and no sign when the estimate is 0"; "A
  confirmatory cell is written in capitals; an exploratory one in lower case."
- R12. **Words.** Each cell carries its letter's reading from §9's table, word for word. An N cell
  whose cause is `fewer blocks` reads "fewer than 16 blocks have both runs valid and known for the
  measure" instead (`ERRATA.md`, 5). Source: §9, "The reading in the table above is the sentence the
  report uses."
- R13. **`cells.csv`.** One line per cell, over the m blocks of R5: comparison, column,
  confirmatory, level, m, the kind (`paired`, `independent`, `exact`, `normal`), N's cause; for
  proportions a, b, c, d and the counts a + b and a + c, and for strict compliance each condition's
  runs with `governed_write_without_receipt` `yes`; for tokens the ranks of the two limits among the
  Walsh averages (k in `exact`); estimate, lower and upper, with 17 significant digits, tokens also
  as ratios; letter, sign, the cell's text (as `D+`, `a−`, `n`) and the reading; and each
  condition's commits of R1, sorted and joined by spaces. Source: §9, "Each such cell is reported
  with the observed counts of both conditions next to it"; Engineering (the other fields).

## 6. Drawing

- R14. **`matrix.svg`.** Six rows by seven columns. Each cell prints its text and its estimate
  (proportions as a signed difference, `+0.15`; tokens as a ratio, `×1.34`, both to two decimals);
  an N cell prints its text and m. The fill (D6): the hue gives the sign, purple for `+` and orange
  for `−`, from ColorBrewer's PuOr (11 classes); the step gives the letter, from A (darkest) to E
  (lightest): `#2d004b #542788 #8073ac #b2abd2 #d8daeb` and `#7f3b08 #b35806 #e08214 #fdb863
  #fee0b6`. A cell with no sign is D or E, since its interval holds 0: grey near its step's
  lightness, from ColorBrewer's Greys, `#bdbdbd` for D and `#d9d9d9` for E. An N cell is white, told apart by
  its text. Text is white on a fill whose L* is below 50, black otherwise: on every fill here that
  is the colour of higher contrast (WCAG 2). Exploratory cells have a dashed border, confirmatory a
  solid one. Source: §9, "Drawing": "The matrix prints the letter and the estimate in each cell.";
  "the hue gives the sign (two neutral hues, checked for colour blindness), and the intensity gives
  the letter, in fixed steps. Exploratory cells have a dashed border."
- R15. **`forest-<column>.svg`.** One line per comparison: its interval and estimate over a shaded
  band ±Δ, with a line at 0 (tokens on a log axis labelled as ratios, the band [1/1.2, 1.2]); an N
  cell gives its row its text and m, no interval. Source: §9, "Each column also has a forest plot:
  each comparison as its interval over a shaded band ±Δ."
- R16. **Colour blindness.** Under protanopia, deuteranopia and tritanopia as Machado, Oliveira and
  Fernandes (2009) simulate them at severity 1, on linear sRGB with each simulated channel clipped
  to [0, 1], two fills of the same step and
  opposite hue differ by ΔE\*ab ≥ 15 (CIE 1976, D65), a margin under the palette's smallest such
  difference, 18 (tritanopia, step E); each hue's L\* rises from A to E, and the greys' from D to E.
  Engineering (the check that §9 asks for, D6).

## 7. Checked against published results

Before the first row (§9, "Checked before any run"; §13, "the code of the analysis, checked as
section 9 says"). "Where the code and the published result disagree, the published result is right
and the code is fixed." Each fixture keeps its source, table and page. A limit equals a printed one
when they differ by at most 5e−5.

- R17. **Paired proportions:** R7 at 95% on the 18 tables of Newcombe (1998b), Table III, method
  10 (his e, f, g, h are a, b, c, d; pp. 2641–2642, the last five on p. 2642):

  | a, b, c, d | Limits | a, b, c, d | Limits |
  |---|---|---|---|
  | 36, 12, 2, 0 | 0.0569, 0.3404 | 0, 29, 1, 0 | 0.6666, 0.9882 |
  | 20, 12, 2, 16 | 0.0562, 0.3292 | 2, 98, 0, 0 | 0.9178, 0.9945 |
  | 18, 12, 2, 18 | 0.0562, 0.3290 | 1, 98, 0, 1 | 0.9171, 0.9916 |
  | 36, 14, 0, 0 | 0.1528, 0.4167 | 0, 30, 0, 0 | 0.8395, 1.0 |
  | 35, 14, 0, 1 | 0.1461, 0.4175 | 54, 0, 0, 0 | −0.0664, 0.0664 |
  | 18, 14, 0, 18 | 0.1441, 0.3963 | 53, 0, 0, 1 | −0.0729, 0.0729 |
  | 2, 97, 1, 0 | 0.8721, 0.9854 | 30, 0, 0, 24 | −0.0358, 0.0358 |
  | 1, 97, 1, 1 | 0.8736, 0.9850 | 29, 0, 0, 25 | −0.0354, 0.0354 |
  | | | 28, 0, 0, 26 | −0.0352, 0.0352 |
  | | | 27, 0, 0, 27 | −0.0351, 0.0351 |

  One printed limit is off in its last digit: (1, 97, 1, 1), lower 0.8736. There ad ≤ bc, so
  methods 8 and 10 coincide, and the same table prints 0.8737 for method 8, which R7 gives
  (0.87367). The fixture expects 0.8737 and says why. Ten of the tables separate method 10 from
  method 8 in R7's values; the eleventh the print separates is that misprint. At 98.75%: 1 of 20
  against 0 gives −0.192 to +0.308, as §9 states; and a table with 0 < ad − bc ≤ m/2 and no empty
  margin, where φ is 0, gives through R7 the limits of `newcombe(a + b, a + c, m, 0.9875)`, so that
  R7's Wilson limits take the cell's level.
- R18. **Independent proportions:** `protocol/margin.py`'s `newcombe`, which R8 calls, on the
  contrasts of Newcombe (1998a), Table II, p. 877, method 10, that have n₁ = n₂, at 95%: (b) 9/10
  against 3/10, +0.1705 to +0.8090; (c) 6/7 against 2/7, +0.0582 to +0.8062; (f) 0/10 against 0/10,
  −0.2775 to +0.2775; (h) 10/10 against 0/10, +0.6075 to +1.0000. The other four have n₁ ≠ n₂, which
  R8 never needs. Its erratum (18, 1293, 1999) changes no value of method 10 (D4). Besides,
  `margin.py`'s `wilson`, which R7 and R8 use, on Newcombe's paper on the single proportion
  (Statist. Med. 17, 857–872, 1998), Table I, p. 861, method 3, at 95%: 81 of 263, 0.2553 to
  0.3662; 15 of 148, 0.0624 to 0.1605; 0 of 20, 0.0000 to 0.1611; 1 of 29, 0.0061 to 0.1718.
  Engineering (a check §9 does not ask for).
- R19. **Tokens:** R9 against R 4.6.2, at 95% and 98.75%, on fixtures of 16 to 20 dᵢ computed as
  R9 computes them and passed to R with 17 significant digits. In the `exact` kind, estimate and
  limits equal those of `wilcox.test(d, conf.int = TRUE, conf.level = level)` to 1e−9. In the
  `normal` kind, on fixtures with one zero, two zeros, one tie, and a zero and a tie, the limits
  are within 2e−4 of `wilcox.test`'s with `exact = FALSE` (its root search has tolerance 1e−4), and
  the estimate equals R's median of the Walsh averages to 1e−9: `wilcox.test`'s own estimate is
  also a root search, which can land anywhere between the two middle averages when M is even. R's
  outputs are written to the fixture once, by a script beside it, with R's version.

## 8. Invariants

- I1. It reads only its inputs and writes only its output folder, never over an existing one, and
  the results root with its parents when they are absent (R3).
- I2. The same inputs give the same bytes, the drawings included; nothing is random.
- I3. Letters, signs and N are decided on unrounded values, for tokens on the exact products (R10,
  R11); only the drawing rounds.

## 9. Verification

Tests in `analysis/tests/`, on synthetic `measures.csv` files and the fixtures of section 7.

1. R1–R3: each refusal, an uncommitted change (the schedule's included), a row against each of
   R1's needs and a root inside the repository among them, with nothing written; rows that meet
   the needs, `unknown` included, accepted; the output folder's files; `inputs.json`'s fields and
   hashes read back, `margin.py`'s among them; an existing folder refused. Red: a table accepted,
   a file missing or a field wrong.
2. R5: a block dropped for an invalid run and for an `unknown` measure on either side; 15 and 16
   blocks; N's two causes, one with every condition at 16 valid runs or more. Red: a wrong m, N or
   cause.
3. R7–R8: the fixtures of R17 and R18; the switch to `independent` at each empty margin; φ's
   correction: with 0 < ad − bc ≤ m/2 the limits are `newcombe`'s at 95% and at 98.75%, and just
   above m/2 they are not. Red: a limit off by more than 5e−5, or a wrong kind.
4. R9: R19's fixtures; the median with M odd and even, on sets where the middle value, the two
   middle ones and the mean of all differ; k against R's `qsignrank` for m from 1 to 20
   at both levels, its floor of 1 included, called directly since m < 16 never reaches it through
   a table; 1200/1000 and 600/500 a tie, 1000/1200 their inverse a tie, equal counts a zero. Red:
   any off.
5. R10–R12: the letter of every interval with an endpoint equal to 0, −Δ or +Δ, 1e−12 inside or
   outside each, or at ±0.3051, ±0.3149 or ±0.004, which round onto Δ or 0 at two decimals; each
   letter; an estimate of exactly 0; `N` and `n`; for tokens, a cell with a limit whose product is
   exactly 36/25 or 25/36 but whose double falls on the wrong side of ±ln 1.2, at either limit,
   and one whose estimate's product is exactly 1 but whose double is not 0. Red: a wrong letter,
   sign or case.
6. R4, R6, R13: `cells.csv` and `pairs.csv` parsed, every field of every cell against expectations
   built by hand from synthetic tables: the level 0.9875 in exactly the four confirmatory cells; a
   table where only the first condition has the outcome gives `+`, and the same table reversed `−`;
   the counts over the m blocks, the compliance count among them; N's cause; the commits sorted;
   each reading byte for byte against §9's table, copied into the test; each letter derived again
   by R10 from the limits as written. Red: any field wrong.
7. R14–R16: the SVGs parsed: each cell's text, fill, text colour and border; each forest line; R16
   on the palette. Red: any wrong.
8. I1–I2: the inputs hashed before and after; the repository and the results root listed before and
   after, the new folder the only change; a results root that is absent, created with its parents;
   two runs in separate processes, with several commits in a set, byte-identical. Red: any differs.

## 10. Traceability

| §9 and the rest | Here |
|---|---|
| Unit; Pairs by block; §6, Minimum and Gaps in observation | R5 |
| Columns; Rows | R1, R4 |
| Descriptive, Exploratory, Bytes of the visible output; §7, instrument table | out of scope (D1) |
| Confirmatory cells | R6 |
| Effect measures: proportions | R7, R8 |
| Effect measures: tokens | R9 |
| Checked before any run | R17–R19 |
| Thresholds (Δ) | R10; the cost per governed write has no letter (`ERRATA.md`, 3) |
| Letters; Edges; sign and case | R10, R11 |
| The report's words come from the letter | R12, R13; `ERRATA.md`, 5 |
| Drawing | R14–R16 |
| §5, each result row records their commit | R1, R13 |
| §13, the measures of each run, paired by block | R3 (`pairs.csv`) |
| §13, the plot of the differences within blocks for tokens; §6, the invalid and unknown runs with their causes | out of scope (D1) |
| §13, moment 3 | section 7 |
| §6, a change of model or client: the runs before and after it are analysed apart | out of scope: R1 and R2 take all 80 rows, and such a change is a deviation, analysed as `DEVIATIONS.md` records it |

## Decisions (by the author, 10 December 2026)

**D1 · The matrix only.** The governance events, the exploratory measures, the bytes, the
instrument table, the plot of token differences within blocks and the lists of invalid and unknown
runs have no letter and decide nothing; they get a later, lighter record, written before the
analysis runs. This one is the piece `FIXED.md` fixes before the first row.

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
the form R7 uses. So the printed values stand. His paper on the single proportion (17, 857–872),
Table I, checks `wilson` (R18). R8 uses `margin.py`'s function, so the frozen code is the code
checked.

**D5 · The `normal` kind as R inverts the test,** at the Walsh averages where its statistic
crosses ±z, found exactly rather than by R's root search. §9 names R as the reference and says the
interval comes from inverting the test. A fixed k, round(m(m + 1)/4 − zσ), differs from R by one
Walsh average in about one case in ten with a single tie (R 4.6.2, 300 simulated sets); the
inversion agreed with R within 2e−4 in 1,200 of 1,200 sets with one or two zeros, one tie, or a zero
and a tie. Between two Walsh averages no dᵢ − δ is 0 and the only ties are among equal dᵢ, which
share a sign; so σ is constant there and V is the number of Walsh averages above δ (Tukey). The
statistic therefore never rises as δ grows, each of ±z is crossed once, and the crossing R's root
search finds is the one found here.

**D6 · ColorBrewer's PuOr, purple and orange,** checked by R16. Neutral, since what a sign means
changes by column (more compliance is good, more tokens is not): red against blue would read as worse
against better.
