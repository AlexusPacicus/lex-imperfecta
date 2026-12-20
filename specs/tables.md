# The companion tables and figures (Normative Specification)

Status: DRAFT, 20 December 2026, written by Claude at the author's request before any experimental
result was opened. Not approved; no code written. It implements, without changing them, the working
versions of three documents not yet committed (SHA-256 prefixes): `specs/reporting.md` `5b52a93d2928dd44`,
`REPORT_TEMPLATE.md` `3350de7f5347de34`, `specs/binary_sensitivity.md` `ae92b4112bbfb4e2`. They are
committed by the author before the first TDD cycle, and this line then names their commits.
Source of truth: the protocol at `v1.0`, `FIXED.md`, `DEVIATIONS.md`, `ERRATA.md`, then the three
documents above, `specs/analysis.md`, `specs/human_review.md` and the producers' records. They prevail.
Open questions are marked **[Mn]** and listed in section 10; they are the author's.

## 1. Scope

`analysis/tables/` writes every output of `specs/reporting.md` outside `analysis/matrix.py`: T1–T7,
their appendices (displacement crosses, E1–E8 write mechanisms, T5 validity, per-mutant detection
profiles), F1–F4, the companions of H3 (R4 of reporting) and both sensitivity analyses: the
**configuration and missing-data appendix** of `specs/reporting.md` ("Sensitivity appendix") and the
**supplementary McNemar and Fay–Lumbard analysis** of `specs/binary_sensitivity.md`. Every number is
labelled with its evidence level (reporting, "Evidence levels").

Out of scope: the matrix itself (`specs/analysis.md`), every measure (classify, score, extract), the
human review and its agreement (`analysis/review_packages.py`), the report's prose, §13's redaction
and its manifest (step 6 of the agreed order), any new measure or byte analysis, any test of
significance on descriptive summaries.

## 2. Architecture

One package, one entry point, modules split by the source they read. Statistical logic lives in one
place each:

| Module | Does | Reuses, never re-implements |
|---|---|---|
| `tables.py` (entry) | Subcommands, refusals, output folder, `inputs.json` | the refusal pattern of R2 of `specs/analysis.md` |
| `tables/releases.py` | Reads and verifies every input release (section 3), version segments | classify's, score's, extract's and join's own files as written; matrix's `_read_measures` loaded as score R17 loads it |
| `tables/frozen.py` | Loads `analysis/matrix.py` and `protocol/margin.py` from the objects at HEAD, checked against `FIXED.md`'s SHA-256, without writing bytecode | `matrix.proportions`, `matrix.letter`, `matrix.z_of`, its constants (`COMPARISONS`, `COLUMNS`, `CONFIRMATORY`, `DELTA_PROPORTION`, `READINGS`) |
| `tables/describe.py` | The descriptive conventions of reporting: quantiles at rank (n−1)p, median and range, positive/known/unknown counts, empty as unavailable | nothing: the only descriptive code |
| `tables/levels.py` | The registry: each indicator → evidence level and decision date | — |
| `tables/instrument.py` | T1, T2 | classify's gaps and gate; extract's `instrument` and `t2.json` (assessments copied, never recomputed) |
| `tables/confirmatory.py` | T3; F1–F2 | `cells.csv`, `matrix.svg`, `forest-*.svg` of the verified matrix release, copied unchanged |
| `tables/behaviour.py` | T4, displacement appendix, E1–E8 appendix | classify's and score's measures, extract's sequence, detours, fix cycles, displacement |
| `tables/quality.py` | T5, its validity section, G×Q crosses, quality per kB | score's `score.json`, `tests.csv`, `kills.csv`; extract's `quality_per_kb` |
| `tables/mutants.py` | Per-mutant profiles and heatmap | `kills.csv` `first`; `bank/bank.json` and `bank/mutants.csv` |
| `tables/cost.py` | T6, R4 beside H3, F3, F4 | extract's tokens, times, turns, injections, visible bytes, duplication |
| `tables/agreement.py` | T7 | `agreement.csv` and `agreement.json` of `join`; `verification.json` |
| `tables/sensitivity.py` | The configuration enumeration and missing-data bounds of reporting | `matrix.proportions` and `matrix.letter` for every interval and letter |
| `tables/mcnemar.py` | `binary_sensitivity.md` R3–R5: exact p and Fay–Lumbard interval | `matrix.letter`'s edge rules for the band and zero |
| `tables/svg.py` | F3, F4, heatmap; SVG by hand | the palette rule of D6 of `specs/analysis.md` where it applies |

`analysis/matrix.py`, `protocol/margin.py` and every producer stay unchanged. The only new statistical
code is `describe.py`, `mcnemar.py` and the bounds of `sensitivity.py`. Python 3.11.6, standard
library only, as D3 of `specs/analysis.md`. Tests in `analysis/tests/`, synthetic inputs only.

## 3. Inputs (contracts)

- R1. **Releases.** Each run of the command names, by real path outside the repository: one
  classification folder `classify-<commit>/`, one score folder `score-<commit>/`, one extraction
  folder `extract-<commit>/` (with `t2.json`), one measures release `measures-<commit>/`
  (`measures.csv`, `inputs.json`), one matrix release `matrix-<commit>/` (`cells.csv`, `pairs.csv`,
  `matrix.svg`, `forest-*.svg`, `inputs.json`), the key root after `join` and `verify`
  (`agreement.csv`, `agreement.json`, `verification.json`, both lock files) and the kept root (its
  `index.csv` and each attempt's `run.json`). Each is read, never written, without following links.
- R2. **Consistency, checked before anything is written** (exit 2, nothing written, the reason named):
  the matrix release's `inputs.json` hashes the `measures.csv` given; the measures release's
  `inputs.json` names the classify and score folders given and their per-key hashes match the files
  read; every valid row of `measures.csv` has a folder in classify, score and extract, with the same
  key, row, block and condition as `index.csv` and `protocol/schedule.csv`; each folder records its
  own commit; no valid attempt's score is `suspended`; both locks hold and `agreement.csv` exists;
  one valid attempt per row (reporting, "Use a single valid attempt per row").
- R3. **What each table reads** (fields as the producers' records define them):

  | Output | Reads |
  |---|---|
  | T1 | `index.csv` (key, row, block, position, condition, outcome); every attempt's `run.json` (outcome and failure cause, model, client version); classification's `gaps`; score R16's token check; `pairs.csv` for H3 blocks lost |
  | T2 | extract's per-run `instrument` and `t2.json`; classify's `gate.csv` and `classification.json` `instrument` for timing |
  | T3 | `cells.csv` rows of H1–H4 (m, a–d, counts, compliance counts, estimate, limits, letter, reading); `protocol/PREDICTIONS.md` **[M9]** |
  | T4 | `measures.csv`; `classification.json`; `writes.csv`, `denials.csv`, `calls.csv`; extract's `governed_sequence.csv`, `detours.csv`, `fix_cycles.csv` and measures; `score.json` displacement and new tests |
  | T5 | `score.json` (rules, normalised scores with and without assertions, covered, breadth, depth, grade, R15 reports, discrepancies); `tests.csv`; `kills.csv`; extract's `quality_per_kb` and `test_code_bytes` |
  | Profiles | `kills.csv` (`mutant`, `rule`, `floor`, `first`); `score.json`'s eligible count; `bank/bank.json`, `bank/mutants.csv` |
  | T6, R4, F3, F4 | extract's token, time, turn, injection, visible-byte and duplication measures; `pairs.csv` (tokens); `score.json` grade |
  | T7 | `agreement.csv`, `agreement.json`, `verification.json` |
  | Sensitivity | `cells.csv`, `pairs.csv`, `inputs.json` of the matrix release; `measures.csv` for the unknowns |

- R4. **Version segments.** Runs whose `run.json` records a different model or client version form
  separate segments; no summary pools two segments **[M10]**.
- R5. **Order of release.** The command refuses every output that uses an automatic label before both
  human-review locks hold, and every agent outcome before the measures release exists (which already
  requires the reviewed discrepancies, score R17) **[M1]**. The configuration enumeration needs no
  input and may run at any time.

## 4. Outputs

- R6. `python3 analysis/tables.py <stage> <inputs>... [--results <root>]` writes
  `<root>/tables-<commit>/`, refused (exit 2) if it exists, default root as the other scripts. Stages:
  `enumerate` (configuration enumeration, no data), `instrument` (T1, T2, T7), `results` (T3–T6,
  appendices, F1–F4, R4 beside H3), `sensitivity` (missing-data bounds and the supplementary table).
  `inputs.json`: the SHA-256 of every file read, every release's commit, the study's commit, the
  specification's SHA-256, Python's version, and for `sensitivity` the integration settings
  (`binary_sensitivity.md` R6).
- R7. **Every table** is a CSV, UTF-8, with a `level` column (`confirmatory`, `preregistered
  exploratory`, `post-registration exploratory`, `instrument diagnostic`) and, for the post-registration
  ones, the decision date from `levels.py` **[M14]**; every derived row keeps its source keys and the
  classifier and scoring commits (reporting, "Release order and denominators").
- R8. **Missing is never zero.** A value not available stays empty with its cause; zero is written as
  `0`; an empty subset is `unavailable`; an undefined ratio is `undefined` with its reason; no value
  is inferred from a CSV field's absence (reporting, "Evidence limits").

## 5. Tables

- R9. **T1 Flow**, by condition and attempt: scheduled rows, attempts, retries, valid, invalid by
  §6's cause, valid agent failures, observation gaps by location and affected measures, token-check
  failures with both totals where available, H3 blocks lost. Every failed attempt is listed.
- R10. **T2 Instrument**, by property of extract's `PROPERTIES`: class, scope, opportunities
  (potential and verified kept apart), verifiable events, counterexamples, limits, assessment as
  `t2.json` gives it, and the published anchor (§7's sentence, verbatim) **[M11]**. Separated rows for
  hook, validation, write, start-up, injections, commit detection, receipts and final state; receipt
  ages over 900 s, denials consistent with expiry, apparently expired permissions and policy
  discrepancies apart. No letters, no condition contrasts. Assessments are copied, never recomputed.
- R11. **T3 Confirmatory**, one row per H1–H4 from `cells.csv`, unchanged: m, counts, effect, 98.75%
  interval, letter, reading verbatim; for H1 the runs with an uncovered governed write on both sides.
  N rows keep m and their cause.
- R12. **T4 Behaviour**, by valid run and condition: the seven outcomes, four task components, channel
  first, both compliance components, covered/governed writes, denials, channel calls, retries,
  detours, within-session compliance, fix cycles with their paths; collected and uncollected
  displacement apart. Summaries by `describe.py`: binary as positive/known and unknown; numeric as
  run values, median, Q1, Q3, range, available n and missing count. Coverage ratio within run,
  `undefined` for zero governed writes; ordered coverage outcomes per run, denials apart; runs with at
  least two governed writes and runs lacking sufficient observation, per condition. No transition
  metrics, no tests.
- R13. **Displacement appendix:** collected vs only uncollected displacement; collection, stability,
  eligibility; crosses with strict compliance, task completion and governed completion (non-completion
  without displacement included); in C, preceding denials, same-unit detours and subsequent channel use
  only where order is observable; per-run displacement intensity (displaced new tests over identified
  new tests, fallbacks included; no new tests is `not applicable`), never pooled across runs.
- R14. **E1–E8 appendix:** per type, A/B uncovered writes apart from C leaks; affected runs over valid
  runs with complete write evidence; event counts; the fraction of governed writes of the type
  affected; requests, refusals and materialised writes apart; prior denials, transient-only paths,
  persistent differences; indeterminate attribution kept; overlapping types allowed.
- R15. **T5 Quality**, by run and rule: frozen bank counts, floor, reference, exclusions, grades A–F
  (no E), breadth, depth, uncapped normalised scores with and without assertions, repeat discrepancies,
  diagnostic exclusions. G×Q: individual rates among runs known for each; crosses of G with Q, lower
  grades and zero kills above floor over runs known for both; Q given G over G-positive valid runs
  with known quality; n/N and exclusions by reason; empty denominator `not applicable`. Quality per kB
  (reporting R1–R2): median and range by condition only, from extract's measure, undefined cases with
  reasons. **T5 validity** section as reporting "T5 | Quality and validity", values as score R15
  reports them; no validity percentage, no composite index.
- R16. **Per-mutant profiles.** The 154 bank IDs outside the floor (188 − 34), verified against
  `bank/bank.json` (IDs, rule, floor) before use. Per mutant and condition, over the valid attempt of
  each scheduled row, from `kills.csv` `first` only: K, S, N = K + S, K/N (N = 0 `unavailable`);
  timeouts, verified absence of eligible tests (only when `score.json` shows no eligible test, never
  from an empty `first`), unavailable or unknown outcomes with reasons; invalid rows apart; every
  category reconciled to the 20 scheduled rows **[M12]**. C vs B-hook per mutant over blocks evaluable
  on both sides: both killed, C only, B-hook only, neither, summing to the complete-pair denominator,
  excluded blocks by reason and side. Full count table and a 154-row heatmap (A, B-hook, B-md, C),
  grouped by rule, ordered by frozen ID, one 0–1 scale, missing distinct from zero, denominators shown
  **[M13]**. No cut-off, index or test.
- R17. **T6 Cost**, by run and condition: output and reasoning tokens (reasoning within output),
  uncached inputs, cache writes by lifetime, cache reads, API and remaining local time, turns,
  injected bytes and counts by origin (content and rendered apart, P5, D10–D11 of
  `specs/extraction.md`).
- R18. **R4 beside H3** (deviation 7): official H3 from T3 unchanged; three medians of within-block
  C/B-hook ratios (visible bytes, output tokens, reasoning tokens) on one common subset (both valid,
  all three known, every B-hook denominator positive, zero numerators kept); block membership, n,
  exclusions and reasons; empty subset `undefined`; a flag of potential selection. Per-run visible
  bytes split as defined, duplication factor (`undefined` with no qualifying bytes), denied or refused
  bytes apart. No interval, letter or decision.
- R19. **T7 Human agreement:** `agreement.json`'s per-field cross tables, matching over comparable
  known pairs, exclusions by reason and disagreements with their disposition, as `join` wrote them;
  the actual sample, blind status, shared evidence and reviewer independence from the key root. Exact
  counts and percentages where defined; no kappa, no threshold.

## 6. Figures

- R20. **F1, F2:** `matrix.svg` and the seven `forest-*.svg` of the verified matrix release, copied
  byte for byte, their SHA-256 checked against the release.
- R21. **F3:** six panels in matrix order; per paired block the first minus second output tokens from
  `pairs.csv`, labelled by block, a horizontal zero line, missing pairs marked apart. No mean
  difference; the official ratio stays in T3.
- R22. **F4:** "Visible assistant text (UTF-8 bytes)" against grade, four condition panels, common
  axes, multiplicities for overlaps, unknown grades apart.
- R23. **Heatmap** of R16. All SVGs by hand, deterministic, text readable by the tests.

## 7. Sensitivity

- R24. **Configuration enumeration** (reporting, "Sensitivity appendix"). For m = 16…20, every
  nonnegative (a, b, c, d) summing to m (969, 1,140, 1,330, 1,540, 1,771; 6,750 in all), each given
  `matrix.proportions` at 0.9875 and `matrix.letter` against 0.31. Output: every table with its
  limits, letter and sign, and per m the counts by letter and sign **[M2]**. Counts of configurations,
  never power or probability; no probability grid, no H3 simulation.
- R25. **Missing-data bounds** (reporting, second paragraph). For each comparison in scope **[M3]**,
  over blocks with both rows valid: known values kept; unknowns varied within the logical constraints
  **[M4]**; minimum of first minus second by free unknowns 0 on the first side and 1 on the second,
  maximum reversed. Reported: eligible and complete pairs **[M5]**, the bounds, whether the sign can
  change **[M6]**, invalid rows apart. Not intervals; never fed into the matrix; N never replaced.
- R26. **Supplementary McNemar and Fay–Lumbard** (`specs/binary_sensitivity.md` R1–R7). For H1, H2,
  H4, from the matrix release's eligible blocks only: a–d reconstructed and checked against the cell
  (R2 there); m < 16 keeps N, m and its cause, inferential fields empty; exact central p (R3), Fay–Lumbard
  98.75% interval (R4) **[M7]**, both positions per interval (R5) with refinement near an edge
  **[M8]**; one row per ID in the order H1, H2, H4 with every field of R6 there. Matrix files never
  written. No combined verdict or choice of method.

## 8. Invariants

- I1. Reads only its inputs; writes only its output folder, never over an existing one.
- I2. The same inputs give the same bytes, figures included; nothing random.
- I3. No value is recomputed that a producer or the matrix already gives; letters and assessments are
  copied, not re-derived, except R24–R26, which call the frozen matrix functions.
- I4. Missing, unknown, undefined, not applicable and zero stay distinct in every output.

## 9. Acceptance criteria

On synthetic fixtures only; no index, kept root, classification, score or result of the study is read.

1. R1–R5: each refusal, with nothing written; mixed releases, a hash mismatch, a suspended valid
   score, a missing lock, two valid attempts for a row, two version segments.
2. Reporting's own checks: missing one measure removes only its own pairs; the R4 common subset drops
   a block missing any required value; m = 15 yields N; invalid retries never inflate n; zero
   denominators never become zero scores.
3. `describe.py`: quantiles at (n−1)p on hand-computed sets (n = 1, 2, odd, even), empty subsets
   `unavailable`, zero apart from missing.
4. T1–T7 and the appendices: every field against expectations built by hand; every row traceable to
   its source keys and commits; each level label from the registry.
5. Profiles: 154 IDs exactly; floor mutants excluded; an empty `first` with eligible tests is
   `unknown`, not absence; the four paired counts sum to their denominator; reconciliation to 20 rows.
6. R24: 6,750 tables, the per-m counts above; letters equal to the frozen `matrix.letter` on the
   frozen limits; no C at any m (publication guide, 18 and 20 December).
7. R25: hand-built blocks with constrained and free unknowns; bounds bracket the complete-pair
   estimate; sign-change flag on a constructed case; invalid rows never enter.
8. R26 (`binary_sensitivity.md` R8–R9): 955 distinct (m, b, c); p against the binomial sum within
   1e−12; limits within 1e−4 of the R reference fixture, no boundary decision changed; swapped
   conditions negate and reverse limits and keep p; (12, 7, 0, 1) gives p = 0.015625, primary excludes
   zero, supplementary includes it; (10, 0, 0, 10) gives p = 1 and a nonzero width; against Newcombe
   with the same edges, 937 of 6,750 tables change letter (500 B→E, 309 D→E, 128 A→B); m = 15, both N
   causes, duplicate blocks, mismatched counts, reversed rows, unknowns, mixed releases refused or N.
9. Figures: SVGs parsed; F1–F2 byte-identical to the release; F3 points, labels and missing marks;
   F4 multiplicities; heatmap cells, scale, missing marks and denominators.
10. I1–I4: inputs hashed before and after; two runs in separate processes byte-identical.
11. A final check on disposable copies of the four pilot attempts (as check 12 of
    `specs/extraction.md`), only with the author's authorisation.

## 10. Pending decisions (the author's)

- **M1 · Release gate.** Refuse every table that uses an automatic label before both locks, T1–T2
  included (the author is the reviewer), or allow T1–T2 earlier. Proposed: refuse; only `enumerate`
  runs before.
- **M2 · One enumeration or three.** H1, H2 and H4 share level, method and band, so their 6,750 tables
  are the same up to labels. Proposed: one enumeration, labelled as applying to the three, with counts
  by letter and sign per m.
- **M3 · Scope of the bounds.** H1, H2, H4 only (the appendix's paragraph), or every binary cell of
  the matrix. Proposed: H1, H2, H4.
- **M4 · Logical constraints.** Proposed: those of R1 of `specs/analysis.md` and R17 of
  `specs/score.md` (governed completion yes needs strict compliance and task finished yes; strict
  compliance yes needs channel use yes and no governed write without receipt). An unknown is free
  unless a run's known fields fix it; a fixed one takes the implied value.
- **M5 · Denominator of the bounds.** Proposed: the eligible pairs (both valid, any unknown), with the
  complete pairs and the official m beside them; bounds reported whatever m, N never replaced.
- **M6 · "Sign can change".** Proposed: true when the bounds lie on opposite sides of zero or one of
  them is zero while the complete-pair estimate is not.
- **M7 · Fay–Lumbard in the standard library.** The integration method and its tolerance, and the R
  reference fixture (`exact2x2::mcnemarExactDP`, code SHA-256 `5d930f10…` from the guide): written
  once by a script beside it with R's and exact2x2's versions, as R19 of `specs/analysis.md`. Who runs
  R, and whether the guide's audit (maximum deviation 5.731e−5) is reused as the fixture.
- **M8 · Refinement near an edge.** Proposed: an endpoint within 1e−9 of 0 or ±0.31 triggers a tighter
  integration; still within 1e−12, the boundary is `unresolved` and flagged.
- **M9 · Frozen predictions in T3.** Print `protocol/PREDICTIONS.md`'s text verbatim beside each
  hypothesis, with the outcome column left to the author, or leave both to the report. Proposed: the
  former, no automatic "confirmed".
- **M10 · Version segments.** On a model or client change (§6, a deviation): separate tables per
  segment, or refuse until `DEVIATIONS.md` names the segments. Proposed: refuse, naming the segments.
- **M11 · T2 anchors.** Proposed: §7's sentence per property copied verbatim into `instrument.py`,
  guarded by a test against `protocol/PROTOCOL.md`.
- **M12 · Profiles' categories.** Proposed: `killed`, `survived`, `timeout`, `no eligible tests`
  (score shows none), `unknown` (empty `first` otherwise, or no `kills.csv`), `invalid row`.
- **M13 · Heatmap scale.** Proposed: one sequential ColorBrewer scale (9 steps, colour-blind safe),
  white with a cross for missing, N printed in each cell.
- **M14 · Levels and dates.** The registry's content: each indicator's level and decision date
  (deviation 7; displacement intensity; resolution scenarios; per-mutant profiles 20 December;
  binary sensitivity 18 December; enumeration 15 and 20 December). The author confirms the list.

## 11. Proposed cycles (plain TDD, blind red, no blind review)

1. `releases`, `frozen`, `describe`, `levels`, the entry and refusals (R1–R8).
2. `confirmatory` and `cost` (T3, F1–F3, R4 beside H3, T6).
3. `sensitivity` and `mcnemar` (R24–R26), after M2–M8.
4. `instrument` and `agreement` (T1, T2, T7).
5. `behaviour` (T4, both appendices).
6. `quality` and `mutants` (T5, profiles, heatmap, F4).
7. Check 11 on the pilot, with the author's authorisation.

## 12. Traceability

| Source | Here |
|---|---|
| reporting, Release order and denominators; Evidence limits | R1–R5, R7–R8 |
| reporting, table T1–T7 | R9–R12, R15, R17, R19 |
| reporting, Evidence levels | R7, `levels.py`, M14 |
| reporting, T2; Interpretation and release | R10 |
| reporting, T4 and appendix | R12–R14 |
| reporting, T5; T5 Quality and validity | R15 |
| reporting, T5 appendix | R16, R23 |
| reporting, Sensitivity appendix | R24, R25 |
| reporting, Figures and H3 companions; R1–R2, R4, R5 | R15, R18, R20–R22 |
| reporting, Descriptive conventions | R12, `describe.py` |
| reporting, final paragraph (synthetic checks) | section 9, item 2 |
| binary_sensitivity R1–R9 | R26, section 9, item 8 |
| REPORT_TEMPLATE, Results and Appendices | R11, R16, R24–R26, R14 |
| human_review, Agreement and exceptions | R19 |
| §13 redaction | out of scope (step 6) |
