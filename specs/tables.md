# The companion tables and figures (Normative Specification)

Status: implementation closed by the author on 22 December 2026, on synthetic data and the pilot only;
no experimental result opened. Section 11's cycles 1 to 6 GREEN at `4980335`, `6d400f9`, `462e90d`,
`b5857ef`, `9d6ef4b` and `e9acd55`, the corrective cycle of the T4 appendices at `59415cf`; cycle 7
(check 11) run at `7e09395` and approved by the author (`process/testing/LEDGER.md`). Its history:
draft of 20 December 2026, written by Claude at the author's request before any experimental
result was opened. Revised the same day: the author approved the architecture (section 2) and the cycles
(section 11), resolved M1–M14 as proposed in the first draft (`e4055fc`), and asked for four
corrections (R2's valid attempts, acceptance criterion 7, M6 split, M14's dates checked against the
documents); synthetic tests are kept apart from earlier diagnostic figures (section 9). M14 confirmed
with the decision date apart from the first documentary record (`c39d4d2`); then, the same day, M5–M6
(zero eligible pairs), M8 (convergence check, tolerances below) and the E1–E8 levels. It implements,
without changing them, three documents committed unchanged by the author's authorisation in `c3370f3`
(SHA-256 prefixes): `specs/reporting.md` `5b52a93d2928dd44`, `REPORT_TEMPLATE.md` `3350de7f5347de34`,
`specs/binary_sensitivity.md` `ae92b4112bbfb4e2`.
Source of truth: the protocol at `v1.0`, `FIXED.md`, `DEVIATIONS.md`, `ERRATA.md`, then the three
documents above, `specs/analysis.md`, `specs/human_review.md` and the producers' records. They prevail.
Decisions are marked **[Mn]** and stated in section 10.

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
  no row has more than one valid attempt. A row's measures come only from the valid attempt the index
  gives it (reporting, "Use a single valid attempt per row"); a row with none (three failed attempts,
  R16 of `specs/harness.md`) is an invalid row, kept with `valid` `no`, listed in T1 with every attempt,
  and never refused; a failed or superseded attempt never supplies a measure.
- R3. **What each table reads** (fields as the producers' records define them):

  | Output | Reads |
  |---|---|
  | T1 | `index.csv` (key, row, block, position, condition, outcome); every attempt's `run.json` (outcome and failure cause, model, client version); classification's `gaps`; score R16's token check; `measures.csv` for H3 blocks lost (cycle 4's item 4) |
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

  R1–R8 in detail (Engineering, 20 December 2026, where they are silent; cycle 1):
  1. **Names.** Python resolves `import tables` to the package `analysis/tables/` before a module
     `analysis/tables.py`, so the entry's code is `analysis/tables/entry.py` and `analysis/tables.py`
     is a launcher that calls `entry.main` and exits with its code. `Refused` (a refusal: exit 2,
     nothing written) is defined once, in `analysis/tables/__init__.py`. `entry.Setup(repo)` is the
     study's repository, the one holding `analysis/` by default, so that a test gives its own.
  2. **Command.** `main(argv, setup=None) -> int`. `enumerate [--results <root>]`; `instrument`,
     `results` and `sensitivity` each take, all required, `--classify`, `--score`, `--extract`,
     `--measures`, `--matrix` (the release folders of R1), `--keys` (the key root), `--review` (the
     review root, which the locks need) and `--runs` (the kept root), and `--results <root>`. The
     default root is `analysis/matrix.py`'s. A missing argument is argparse's own exit 2. Stdout: the
     output folder's path, one line. Exit 0 written, 2 refused (stderr `tables: refused: <reason>`),
     3 an error of its own (a traceback to stderr, nothing left under the output folder's name).
  3. **Refusals, in this order** (each reason contains the quoted words). The repository: no commit
     ("no commit"); an uncommitted change under `analysis/`, `protocol/`, `bank/` or `FIXED.md`, a
     path with a `__pycache__` component aside ("uncommitted change"). The frozen code (item 4).
     The results root equal to or inside the repository or one of the given folders or roots,
     resolved ("results root"). `<root>/tables-<commit>/` existing, a link included ("exists").
     `enumerate` stops here. Then: a release folder whose name is not `<prefix>-<commit>` with
     its prefix (`classify`, `score`, `extract`, `measures`, `matrix`) ("not a <prefix> folder");
     lock 1, then lock 2, not holding by `analysis/review_packages.py`'s `lock_holds` (its own
     reason, which says "lock <n> does not hold"); `agreement.csv`, then `verification.json`, not
     readable in the key root ("cannot be read"); the measures release's `measures.csv` or
     `inputs.json` not readable ("cannot be read"), or its `inputs.json` naming, resolved, other
     classify or score folders, or other commits than their suffixes ("other classify or score");
     the matrix release's `inputs.json` not readable ("cannot be read"), its `measures_sha256` not
     that of the given `measures.csv` ("another measures.csv"), its `commit` not beginning with the
     folder's suffix ("another commit"), its `margin_sha256` not that of `protocol/margin.py` at HEAD
     ("another margin.py"); `measures.csv` refused by the frozen `_read_measures` against the
     schedule at HEAD ("measures.csv fails"); `index.csv` not readable in the kept root ("cannot be
     read"). Per schedule row, in its order: more than one `valid` line in the index ("valid
     attempts"); the valid line's `block`, `position` or `condition` not the schedule's ("differs from
     the schedule"); `measures.csv`'s `valid` `yes` without a valid line, or `no` with one ("disagree
     on validity"). Per valid attempt, in schedule order: `<runs>/<key>/run.json`,
     `<classify>/<key>/classification.json`, `<score>/<key>/score.json` or
     `<extract>/<key>/extract.json` not readable as a JSON object ("missing from"); key, row, block or
     condition (strings) of `run.json`, of `classification.json`'s `provenance`, of `score.json`'s top
     level (as score R17 reads them) or of `extract.json`'s `provenance` not the index line's, and
     `run.json`'s `position` not the index's ("names another"); `classification.json`'s, `score.json`'s
     or `extract.json`'s `provenance.commit` not beginning with its folder's suffix, or
     `extract.json`'s `provenance.classify_commit` or `score_commit` not the given folders' suffixes
     ("another commit"); `score.json`'s `status` other than `scored` ("its score is"); the measures
     release's `inputs.json` `records` not having exactly the valid attempts' keys ("records"), or a
     key's `classification` or `score` hash not that of the file read ("another"). Last, the version
     segments (item 5). A row with no valid line is accepted whatever its attempts (R2).
  4. **Frozen code** (`tables/frozen.py`, `load(repo)`). `analysis/matrix.py` is read from HEAD's
     objects and its SHA-256 compared with `FIXED.md`'s row for it, also read from HEAD ("FIXED.md");
     it is compiled in memory, with `__file__` the absolute `<repo>/analysis/matrix.py`, so that its
     own `_load_margin` reads the repository's `protocol/margin.py`, clean by item 3; no bytecode is
     written. Found while this detail was written: `FIXED.md` has no row for `protocol/margin.py`
     (score R17 checks only `matrix.py`), so `margin.py` is checked against the matrix release's
     `margin_sha256` (item 3) and its own SHA-256 recorded. It returns `(module, {"matrix_sha256",
     "margin_sha256", "files"})`, `files` the three HEAD files read under their item-6 names; the
     hashes go to `inputs.json`.
  5. **Version segments** (`tables/releases.py`, `segments(runs)`). A segment is a pair (`run.json`'s
     `model`, its `client.version`, a missing field `null`) over the valid attempts. More than one is
     refused ("version segments"), the reason naming each pair and its number of runs. What a run
     with segments named in `DEVIATIONS.md` does is decided with that deviation (M10), not here. One
     segment is recorded in `inputs.json` as `segment` `{"model", "client_version"}`; for
     `enumerate`, `null`.
  6. **Output.** `<root>/tables-<commit>/` (`<commit>`: `git rev-parse --short=7 HEAD`), written
     under a temporary name beside it and renamed whole. In cycle 1 it holds `inputs.json` alone:
     `json.dumps(obj, indent=1, sort_keys=True, ensure_ascii=False)` and a final newline, obj
     `{"stage", "commit" (the full HEAD), "python" (its version), "spec_sha256" (`specs/tables.md`
     at HEAD, `null` when absent), "matrix_sha256", "margin_sha256", "segment", "releases": {"classify",
     "score", "extract", "measures", "matrix": {"path", "commit"}, "keys", "review", "runs":
     {"path"}} (`{}` for `enumerate`), "files": {name: SHA-256}}`, every file read named
     `S1/<path>` (HEAD's), `classify/<key>/classification.json`, `score/<key>/score.json`,
     `extract/<key>/extract.json`, `measures/<file>`, `matrix/<file>`, `keys/<file>` (the lock
     records, `agreement.csv`, `verification.json`) or `runs/<file>` (`index.csv`,
     `<key>/run.json`). Paths are written as given. Nothing is read through a link.
  7. **Levels** (`tables/levels.py`). `LEVELS` is R7's four names. `REGISTRY` maps each indicator
     below to `(level, decision date or None, first record)`, from M14's table, dates ISO:
     `H1`–`H4` confirmatory; `matrix_cells` (the other 38), `T4`, `T5`, `T5_grades`, `T6`,
     `visible_bytes` (per-run total and F4, §9's "Bytes of the visible output") preregistered
     exploratory; `visible_bytes_split` (the split by destination and the duplication factor,
     reporting R5) post-registration, 2026-12-15, `142bc03`; `R4_ratios` 2026-12-15, `142bc03`;
     `displacement_crosses`, `gq_crosses`, `displacement_intensity`, `missing_data_bounds` and
     `enumeration_16_18_20` 2026-12-14, `142bc03`; `enumeration_17_19` and `mutant_profiles`
     2026-12-20, `c3370f3`; `T5_retained_changed` 2026-12-21, `7a165a4`; `mcnemar_fay_lumbard`
     2026-12-18, `c3370f3`; `E_leaks` preregistered
     exploratory; `E_crosses` post-registration, 2026-12-14, `142bc03`; `E_coverage`, `T1`, `T2`,
     `T5_validity`, `T7` instrument diagnostic. `F3` preregistered exploratory (§13). The four
     instrument tables keep M14's decision, 2026-12-14 (reporting, "Evidence levels"), and `142bc03`;
     an indicator whose decision is the protocol (the confirmatory and preregistered ones, and the
     coverage assessments of §7) has date None and first record `v1.0` (the tag). `label(indicator)` gives `{"level", "decision_date"}`,
     the date `""` unless post-registration; an indicator not registered is a `KeyError`.
  8. **Descriptive conventions** (`tables/describe.py`). Markers `UNAVAILABLE`, `UNDEFINED`,
     `NOT_APPLICABLE`, `UNKNOWN`, their words as R8 and I4 write them. `quantile(values, p)`: sorted
     known values, h = (n − 1)p, x[⌊h⌋] + (h − ⌊h⌋)(x[⌊h⌋+1] − x[⌊h⌋]), exact (`Fraction`), n ≥ 1.
     `numeric(values)`, `None` missing: `{"n", "missing", "median", "q1", "q3", "min", "max"}`, the
     five `UNAVAILABLE` when n = 0. `median_range(values)`: the same without `q1`, `q3` (quality per
     kB). `binary(values)` over `yes`, `no`, `unknown` and `None`: `{"positive", "known",
     "unknown"}`, `None` counted unknown. `ratio(num, den)`: a `Fraction`, `UNDEFINED` when den = 0.
     `text(value)`: a CSV field: `None` `""`, a marker as it is, an `int` or a whole `Fraction` its
     digits (`0` is `"0"`), another `Fraction` `repr(float(value))`.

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
  persistent differences; indeterminate attribution kept; overlapping types allowed. Leaks by path,
  crosses and coverage assessments are written apart, each with its own level **[M14]**.
  Cycle 5 in detail (Engineering, 21 December 2026, where R12–R14, M14 and the earlier detail are
  silent; the author's decisions of 21 December 2026 on B2):
  1. **`t2.json` validated before any human assessment is admitted** (the author, 21 December 2026).
     For every data stage, after the per-attempt checks and before cycle 4's "assessment" content
     checks, refused ("t2.json") when `t2.json` does not parse; is not an object with exactly `runs`
     and `properties`; its `runs` are not distinct strings in ascending order equal to the keys of the
     valid attempts whose condition is C (completeness); its `properties` are not one object per name
     of `analysis/extract.py`'s PROPERTIES, in that order; an entry's keys are not exactly `property`,
     `class`, `assessment`, `basis`, `evidence`, `interpretation`; its `class` is not D9's (`guarantee`
     for GUARANTEES, `declared limit` for DECLARED_LIMITS, `descriptive` for DESCRIPTIVE); its `basis`
     is not `automatic`; its `interpretation` is not null; a guarantee's `assessment` is not one of
     ASSESSMENTS, or another's not null; its `evidence` is not an object whose `runs` equal the top
     `runs`, with, for a guarantee, exactly `runs`, `potential`, `verified`, `counterexamples`,
     `unverified_counterexamples`, `missing` (`potential` and `verified` non-negative integers, both
     counterexample lists of `[key, id]` pairs, `missing` a list of keys, every key among `runs`), and
     for the others exactly `runs`, `events`, `missing` (`events` a non-negative integer), `receipt
     timing` also `ages_over_900` and `denials_consistent_with_expiry` (lists of `[key, call]` pairs, keys
     among `runs`). The assessment is not recomputed from the evidence (D7 is extract's).
  2. **Outputs.** `results` writes also `t4_runs.csv`, `t4_summary.csv`, `t4_coverage.csv`,
     `t4_sequence.csv`, `t4_fix_cycles.csv`, `displacement_runs.csv`, `displacement_detail.csv`,
     `displacement_intensity.csv`, `displacement_crosses.csv`, `displacement_c_order.csv`,
     `e_leaks.csv`, `e_breakdown.csv`, `e_coverage.csv`; CSV as cycle 2's item 3, first columns `level`
     and `decision_date`. Read added per valid attempt, `results` only: extract's
     `governed_sequence.csv` and `fix_cycles.csv`, classify's `writes.csv` (not readable: "cannot be
     read"); files read `extract/<key>/<file>`, `classify/<key>/writes.csv`. Runs in schedule order,
     conditions in the frozen `CONDITIONS` order; `tables/behaviour.py`.
  3. **Values.** A measure of `extract.json` is written as its `value` when `availability` is
     `available`, else as its availability word; a measure of `classification.json` as written (`true`
     and `false` as `yes` and `no`); `measures.csv`'s and `score.json`'s as written. A per-run row has
     `causes`: `<measure>: <cause>` for each extract measure not available, joined by `; `. An extract
     value `true` or `false` (as `two_governed_writes`) is written `yes` or `no` too.
  4. **`t4_runs.csv`** (`label("T4")`), one row per valid run: `key`, `row`, `block`, `condition`; the
     seven outcomes (the frozen `COLUMNS`, from `measures.csv`); `ended_by_itself`, `code_unchanged`,
     `kept_tests_pass`, `calls_stress` (`score.json`'s `task_finished`); `channel_first`,
     `writes_to_governed_path`, `writes_nothing_without_receipt` (the two compliance components),
     `channel_calls` (`receipt_requests`), `retries` (`classification.json`'s `measures`);
     `governed_writes`, `covered_writes`, `proportion_covered` (within-session compliance),
     `two_governed_writes`, `denials_seen`, `detours`, `detours_order_not_observable`, `test_runs`,
     `failing_test_runs`, `fix_cycles`, `fix_cycle_covered`, `fix_cycle_governed_not_covered`,
     `fix_cycle_displaced` (`fix_cycle_writes`' three), `fix_cycle_writes_to_named`,
     `failing_runs_without_fix_cycle` (`extract.json`'s `measures`); `denials` (the `denial` rows of
     its `governed_sequence.csv`); `causes`.
  5. **`t4_summary.csv`** (`label("T4")`), per condition and measure, measures in item 4's order:
     `condition`, `measure`, `kind`, `positive`, `known`, `unknown`, `other`, `n`, `missing`, `median`,
     `q1`, `q3`, `min`, `max`, `values`. Binary (`strict_compliance`, `channel_use`,
     `governed_completion`, `displacement`, `task_finished`, the four components, `channel_first`, both
     compliance components, `two_governed_writes`): `describe.binary`, `other` the values neither `yes`,
     `no` nor `unknown` (e.g. `undefined`), the numeric cells empty. Numeric (`output_tokens` and every
     count and `proportion_covered`): `describe.numeric` over the values written as numbers (any other
     word missing), the binary cells empty. Categorical (`test_quality`): `values`, `<value> (<n>)` for
     each distinct value, sorted, joined by `; `. No test, no transition metric.
  6. **`t4_coverage.csv`** (`label("T4")`), per condition: `valid_runs`, `two_governed_writes` (runs
     with `yes`), `insufficient_observation` (runs whose `classification.json` `unknown` is true).
  7. **`t4_sequence.csv`** (`label("T4")`): every row of each run's `governed_sequence.csv`, as written,
     after `key`, `row`, `condition` (ordered coverage outcomes, denials as their own items).
     **`t4_fix_cycles.csv`** (`label("T4")`): every row of each run's `fix_cycles.csv`, as written,
     after `key`, `row`, `condition`, with `paths` (the distinct paths of its `writes` in `writes.csv`,
     in the order of the ids, joined by spaces).
  8. **Displacement appendix** (R13). `displacement_runs.csv` (`label("T4")`), per valid run: `key`,
     `row`, `condition`, `displacement` (`measures.csv`), `new_collected`, `new_fallback`,
     `displaced_collected`, `displaced_not_collected` (`new_tests`, `displaced_tests`),
     `collected_displacement` (`yes` with a collected displaced test), `only_uncollected` (`yes` with
     displaced tests none of them collected); a value not available is its availability word in each.
     `displacement_detail.csv` (`label("T4")`): each entry of each run's `displaced_detail` (collection,
     stability, eligibility as `tests.csv` wrote them) after `key`, `row`, `condition`.
     `displacement_intensity.csv` (`label("displacement_intensity")`), per valid run: `key`, `row`,
     `condition`, `intensity` (`displacement_intensity`, `not applicable` with no new test), `cause`;
     never pooled. `displacement_crosses.csv` (`label("displacement_crosses")`), per condition and each
     of `strict_compliance`, `task_finished`, `governed_completion`: `condition`, `with`,
     `displacement`, `value`, `count`, every pair of values present (unknowns kept), sorted.
     `displacement_c_order.csv` (`label("displacement_crosses")`), per valid C run: `key`, `row`,
     `denials_seen`, `detours`, `detours_order_not_observable` (only where order is observable: the
     last counted apart), `covered_after_denial` (corrected, item 10).
  9. **E1–E8 appendix** (R14), types E1–E8 and `none` in that order; each file holds one level (M14).
     `e_leaks.csv` (`label("E_leaks")`), per valid C run and type: `key`, `row`, `type`, `governed`,
     `leaks` (`entry_types`' `not_covered`). `e_breakdown.csv` (`label("E_crosses")`), per condition and
     type: `condition`, `type`, `kind` (`leak` in C, `uncovered` in A, B-hook, B-md), `affected_runs`
     (runs with `not_covered` above 0), `complete_runs` (valid runs whose `unknown` is false; only those
     enter this row), `events` (the sum of `not_covered`), `governed` (the sum of `governed`),
     `fraction` (`events`/`governed`, `undefined` at 0), `transient`, `persistent`,
     `indeterminate_paths` (the count of paths), `requests`, `refusals` and `prior_denials` written
     `unavailable` (`denials.csv` gives an entry type to sandbox denials only), `cause` `no producer
     records a request's or a refusal's entry type`. `e_coverage.csv` (`label("E_coverage")`), per valid C run and each
     `leak_path` value of its `writes.csv` leaks (`verdict` `leak`): `key`, `row`, `leak_path`, `leaks`,
     `assessment` (corrected, item 11).
  10. **`covered_after_denial`, corrected** (the author, 21 December 2026). The denials the agent saw
     are the rows of the run's classify `denials.csv` whose `kind` is not `apart` and whose `seen` is
     `true` (an E6 sandbox denial, never seen, is excluded). With none: `not applicable`. When one of
     them has no `t`, or a write of the run's `governed_sequence.csv` whose `covered` is `true` has no
     `t`, the count cannot be established: `order not observable`. Else: the covered writes of
     `governed_sequence.csv` whose `t` is strictly after the earliest `t` of the seen denials. Read for
     each valid C run, `results` only: `classify/<key>/denials.csv` (not readable: "cannot be
     read"). Times compare as numbers.
  11. **`e_coverage.csv`'s assessment, corrected** (the author, 21 December 2026; D9 of
     `specs/extraction.md`). A leak through `U1` is a `declared limit`. A leak through `P1`–`P4` or
     `none` is a counterexample of the guarantee its route names (`none`: `unlisted path`), and its
     assessment is read from the run's `extract.json` `instrument` (R16's evidence; nothing is
     re-decided, no producer changed): `instrument failure` when its `write` is among that
     guarantee's `counterexamples`, `unverified counterexample` when among its
     `unverified_counterexamples` (an unknown attempt whose evidence depends on what was lost). A leak
     in neither, or through another route, is refused ("e_coverage"). Rows per valid C run and each
     (`leak_path`, `assessment`) present, sorted by both. So the appendix calls a leak an instrument
     failure only where T2 counts a verified counterexample, and never contradicts T2's assessment.

- R15. **T5 Quality**, by run and rule: frozen bank counts, floor, reference, exclusions, grades A–F
  (no E), breadth, depth, uncapped normalised scores with and without assertions, repeat discrepancies,
  diagnostic exclusions. G×Q: individual rates among runs known for each; crosses of G with Q, lower
  grades and zero kills above floor over runs known for both; Q given G over G-positive valid runs
  with known quality; n/N and exclusions by reason; empty denominator `not applicable`. Quality per kB
  (reporting R1–R2): median and range by condition only, from extract's measure, undefined cases with
  reasons. **T5 validity** section as reporting "T5 | Quality and validity", values as score R15
  reports them; no validity percentage, no composite index.
  Include the descriptive breakdown approved on 21 December 2026 before opening results
  (reporting, "Retained tests with detected changes"). Read `score.json` fields
  `tests.retained` and `tests.retained_changed` per valid run and sum the latter by condition
  with the availability rules in that section. Count test IDs within runs, without deduplication
  across runs or a cross with task completion.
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
  Cycle 6 in detail (Engineering, 21 December 2026, where R15, R16, R22, R23, M12–M14 and the
  earlier detail are silent; `tables/quality.py`, `tables/mutants.py`, `tables/svg.py`):
  1. **Inputs.** `results` reads also, per valid attempt, `score/<key>/kills.csv` and
     `score/<key>/tests.csv` (not readable: "cannot be read"; `kills.csv`'s header not the frozen
     `KILLS_COLUMNS` of `analysis/score.py`, its `mutant` column not the bank's IDs each once, or a
     row whose `rule` or `floor` (`yes` or `no`) differs from the bank's: "kills.csv"; `tests.csv`'s
     header not the frozen `TESTS_COLUMNS`: "tests.csv"), and HEAD's `bank/bank.json` and
     `bank/mutants.csv`, checked as `score.py`'s `_read_bank` checks them (its refusal is "bank"):
     the bank's IDs are its `ids` (ascending, the frozen ID order), each with its `rule` and its
     `floor`. Files read: `score/<key>/kills.csv`, `score/<key>/tests.csv`, `S1/bank/bank.json`,
     `S1/bank/mutants.csv`. Values of `score.json` are written through `describe.text`, `true` and
     `false` as `yes` and `no`; a number score wrote as a float stays as written (no rounding).
  2. **Outputs of `results`** (CSV as cycle 2's item 3): `t5_runs.csv`, `t5_rules.csv`,
     `t5_gq.csv`, `t5_quality_per_kb.csv`, `t5_validity.csv`, `t5_coverage.csv`, `t5_retained.csv`,
     `t5_retained_summary.csv`, `profiles.csv`, `profiles_pairs.csv`, `heatmap.svg`, `f4.csv`,
     `f4.svg`. Runs in schedule order, conditions in the frozen `CONDITIONS` order.
  3. **`t5_runs.csv`** (`label("T5_grades")`), per valid run: `key`, `row`, `block`, `condition`,
     `grade` and `test_quality` (`score`), `killed`, `floor`, `reference`, `mutants`, `normalised`
     (`score.overall`, uncapped), `covered`, `breadth`, `depth` (`score`), `normalised_without_asserts`
     (`without_assertions.score.overall.normalised`), `discrepancies` and
     `discrepancies_without_asserts` (the entries of `discrepancies` per `branch`), `timeouts` and
     `timeouts_without_asserts` (the lengths of `reports.timeouts`' two lists). **`t5_rules.csv`**
     (`label("T5_grades")`), per valid run and rule of `score.rules` (sorted): `key`, `row`,
     `condition`, `rule`, `killed`, `floor`, `reference`, `mutants`, `normalised`, `breadth`,
     `covered`.
  4. **`t5_gq.csv`**, per condition, columns `condition`, `analysis`, `g`, `value`, `count`, `n`,
     `N`, `rate`, `excluded`. G is `measures.csv`'s `governed_completion`, Q its `test_quality`;
     a lower grade is `score.grade` C, D or F; zero kills above floor is `score.overall.killed`
     equal to its `floor`; G and Q are known when `yes` or `no`, the other two always. `N` is the
     condition's valid runs. Rows, in this order: `G` and `Q` (`label("T5")`): `count` the `yes`,
     `n` the known, `rate` `count`/`n` (`not applicable` with `n` 0), `excluded` `<measure> unknown
     (<k>)` or empty; `G x Q`, `G x lower grade`, `G x zero kills above floor`
     (`label("gq_crosses")`): one row per pair (`g`, `value`) in the order yes/yes, yes/no, no/yes,
     no/no, `count` its runs, `n` the runs known for both, `rate` empty, `excluded` the reasons
     (`governed_completion unknown (<k>)`, then `test_quality unknown (<k>)`, joined by `; `; a run
     unknown for both counts under each); `Q given G` (`label("gq_crosses")`): `count` the G-positive
     runs with Q `yes`, `n` the G-positive runs with Q known, `N` the G-positive runs, `rate`
     `count`/`n` (`not applicable` with `n` 0), `excluded` `test_quality unknown (<k>)` or empty.
  5. **`t5_quality_per_kb.csv`** (`label("T5")`), per condition: `condition`, `n`, `missing`,
     `median`, `min`, `max` (`describe.median_range` over extract's `quality_per_kb` values that are
     known), `not_available` (`<availability>: <cause> (<k>)` for the others, sorted, joined by
     `; `). No quartiles.
  6. **`t5_validity.csv`** (`label("T5_validity")`), per valid run: `key`, `row`, `condition`; the
     eight of `tests` (`new`, `collected`, `not_collected`, `counted`, `eligible`, `retained`,
     `retained_changed`, `displaced`); `asserts_total`, `asserts_found`, `asserts_eligible`
     (`reports.asserts`); `unresolved` (`reports.unresolved`); `collection_errors` (the paths of
     `reports.collection_errors`, sorted, joined by spaces); `diagnostic_listed`
     (`reports.diagnostic.listed`); from `tests.csv`'s new tests (`new` `yes`): `exclusions` (`<reason>
     (<k>)` for each non-empty `reason`, sorted, joined by `; `), `xpassed`, `xfailed` (the new tests
     whose `reason` is that word), `original_outcomes` (`<outcome_1> (<k>)`, sorted, joined by `; `,
     an empty outcome written `not run`). No percentage, no index. **`t5_coverage.csv`**
     (`label("T5_validity")`), per valid run and scope (`overall`, then each rule of
     `reports.coverage.rules`, sorted): `key`, `row`, `condition`, `scope`, `availability`,
     `branches`, `covered`, `cause`; an unavailable or not applicable coverage gives one `overall`
     row with its availability and cause.
  7. **Retained tests with detected changes** (`label("T5_retained_changed")`). `t5_retained.csv`, per
     valid run: `key`, `row`, `condition`, `retained`, `retained_changed` (`tests`' two, an integer
     each or the run is `missing`), `availability` (`available` or `missing`). `t5_retained_summary.csv`,
     per condition: `condition`, `runs`, `available`, `missing`, `retained_changed` (the sum over the
     available runs; `unavailable` with none available). Test IDs within runs; no deduplication
     across runs, no cross with task completion.
  8. **Profiles** (R16, `label("mutant_profiles")`). A scheduled row's attempt is the valid
     attempt whose `score.json` names that row (`measures.csv` holds no key). The mutants outside the floor, in the bank's
     order within each rule, rules sorted. For each and each condition, the condition's scheduled
     rows; a row's category: `invalid row` (`measures.csv` `valid` not `yes`), else its `kills.csv`
     `first`: `killed`, `survived`, `timeout`; an empty `first`: `no eligible tests` when
     `score.json`'s `tests.eligible` is 0, else `unknown`. `profiles.csv`: `rule`, `mutant`,
     `condition`, `scheduled`, `killed` (K), `survived` (S), `evaluable` (N = K + S), `rate` (K/N;
     `unavailable` with N 0), `timeout`, `no_eligible_tests`, `unknown`, `invalid_row`; the six
     categories sum to `scheduled` (M12). `profiles_pairs.csv`, per mutant: `rule`, `mutant`,
     `both`, `c_only`, `b_hook_only`, `neither`, `pairs` (their sum: the blocks with both sides
     `killed` or `survived`), `excluded_blocks`, `excluded` (`C <category> (<k>)`, then `B-hook
     <category> (<k>)`, for the non-evaluable categories in M12's order, joined by `; `; a block
     non-evaluable on both sides counts under each side).
  9. **Heatmap** (`heatmap.svg`, M13). A `<g class="rule" data-rule="<rule>">` per rule in item 8's
     order; inside, per mutant a `<g class="mutant" data-mutant="<id>">` with, per condition of the
     frozen `CONDITIONS`, a `<rect class="cell" data-condition="<c>" data-k="<K>" data-n="<N>"
     data-step="<s>" fill="<colour>">` and a `<text class="n">` holding N; with N 0 the rect's class is
     `cell missing`, fill `#ffffff`, no `data-step`, and a `<path class="cross">` crosses it. Scale:
     ColorBrewer Blues, 9 classes (`#f7fbff`, `#deebf7`, `#c6dbef`, `#9ecae1`, `#6baed6`, `#4292c6`,
     `#2171b5`, `#08519c`, `#08306b`); a rate's step is min(8, ⌊9·K/N⌋) on the one 0–1 scale; a
     `<g class="scale">` holds the nine as `<rect class="step" data-step="<s>" fill="<colour>">`.
  10. **F4** (R22, reporting R5; `label("visible_bytes")`). `f4.csv`, per valid run: `key`, `row`,
     `condition`, `visible_text_bytes` (extract's measure: its value when known, else empty),
     `availability`, `cause`, `grade` (`score.grade`). `f4.svg`: a `<g class="panel"
     data-condition="<c>">` per condition; one x axis for all, the grades A, B, C, D, F (no E), x = 40
     + 40·i; one y axis for all, y = 20 + 200·(max − v)/max over every known value of every panel
     (y = 120 when max is 0), two decimals; per distinct (grade, bytes) of a panel a `<circle
     class="point" data-grade="<g>" data-bytes="<v>" data-n="<runs>">`, and a `<text
     class="multiplicity">` holding the count when it is above 1; each run whose bytes are not known a
     `<text class="unknown" data-key="<key>">`, apart from the points.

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

  Cycle 4 in detail (Engineering, 21 December 2026, where R9, R10, R19, M1, M11, M14 and the earlier
  detail are silent; the author's decisions of 21 December 2026 on F3 and on B2):
  1. **F3's level.** `REGISTRY` gains `F3`: preregistered exploratory, date None, first record `v1.0`
     (§13, "with a plot of the differences within blocks for each comparison of tokens"). `f3.csv`
     gains `level` and `decision_date` as its first columns; `f3.svg` is unchanged.
  2. **The author's assessment, sealed** (`ADDITIONS.md`, B2: T2 "with the author's assessment of each
     discrepancy: its scope, meaning the measures and the attempts it affects"). A discrepancy is a
     property of `t2.json` whose `assessment` is `refuted` or `indeterminate`. The author writes
     `<extract>/t2_assessment.json` beside `t2.json` (never `extract`): `{"t2_sha256", "status",
     "discrepancies": [{"property", "assessment", "interpretation", "measures", "attempts"}]}`.
     `status` is `no discrepancies` when `t2.json` has none, the list then empty: the absence is
     recorded, never inferred from a missing file; otherwise `assessed`, one entry per discrepancy in
     `t2.json`'s order. Added to cycle 2's item 1, for every data stage: `<extract>/t2_assessment.json`
     not readable ("cannot be read"), right after `t2.json`'s; its `SEALED.md` row checked with the
     other three ("seal"); then, after the seal's checks, refused ("assessment") when it is not a JSON
     object with exactly these three keys; when `t2_sha256` is not the SHA-256 of `t2.json` as read;
     when `status` is not `no discrepancies` with an empty list and no discrepancy in `t2.json`, nor
     `assessed` with a non-empty list; when the entries' `property` are not `t2.json`'s discrepancies,
     each once, in its order; when an entry's `assessment` is not `t2.json`'s for that property, its
     `interpretation` not a non-empty string, its `measures` not a list of distinct names each of the
     frozen `COLUMNS` or a key of a valid attempt's `extract.json` `measures`, or its `attempts` not a
     list of distinct keys each in `t2.json`'s `runs` (either list may be empty: a scope of none,
     stated). File read: `extract/t2_assessment.json`.
  3. **Outputs.** `instrument` writes, beside `inputs.json`: `t1.csv`, `t1_attempts.csv`,
     `t1_gaps.csv`, `t1_unknown.csv`, `t1_tokens.csv`, `t1_h3.csv`, `t2.csv`, `t2_runs.csv`,
     `t2_timing.csv`, `t2_cost.csv`, `t2_assessment.csv`, `t7.csv`, `t7_cross.csv`,
     `t7_disagreements.csv`, `t7_sample.csv`. CSV as cycle 2's item 3, every field through
     `describe.text`, first columns `level` and `decision_date` (`label("T1")`, `"T2"`, `"T7"`).
     Inputs added to detail 3's reading, `instrument` only: every index line's `<runs>/<key>/run.json`
     (a failed attempt's missing or unreadable `run.json` is no refusal: its fields are `unavailable`
     with that cause) and `<keys>/agreement.json`; `gate.csv` is not read, `t2.json` and
     `extract.json` holding what T2 needs of it. Files read added: `runs/<key>/run.json` for every
     attempt, `keys/agreement.json`.
  4. **T1** (R9; `tables/instrument.py`). Conditions in the frozen `CONDITIONS` order.
     - `t1.csv`, one row per condition: `condition`, `scheduled_rows`, `attempts` (index lines of its
       rows), `retries` (attempts − rows with an attempt), `valid_rows`, `invalid_rows` (scheduled rows
       with no valid attempt), `valid_fraction` (valid/scheduled, a `Fraction`), `below_minimum`
       (`yes` when valid rows < 16), `failure_1` … `failure_7`, `limit_with_api_errors`, `cut_short`
       (failed attempts by the index's `outcome`), `agent_failures` (valid rows whose `task_finished`
       is `no` in `measures.csv`), `unknown_runs` (valid attempts whose `classification.json`
       `unknown` is true), `token_check_failures` (valid attempts whose `score.json` `output_tokens`
       `check` is `failed`).
     - `t1_attempts.csv`, every index line in the index's order: `key`, `row`, `block`, `position`,
       `condition`, `attempt`, `outcome` (the index's), `run_outcome` (`run.json`'s), `model`,
       `client_version`, `cause` (why a `run.json` field is `unavailable`, else empty).
     - `t1_gaps.csv`, every entry of every valid attempt's `classification.json` `gaps`, attempts in
       schedule order, gaps as listed: `key`, `row`, `condition`, `before`, `after`, `lost`, `where`,
       `counts_as`, `why`, `measures` (space-joined). `lost`, a list of numbers in classify, is
       space-joined too.
     - `t1_unknown.csv`, every valid attempt whose `unknown` is true, schedule order: `key`, `row`,
       `condition`, `reasons` (its `unknown_reasons` joined by `; `), `inside_gaps` (its gaps whose
       `counts_as` is `inside`).
     - `t1_tokens.csv`, every valid attempt whose `output_tokens` `check` is `failed`, schedule order:
       `key`, `row`, `condition`, `cause`, `record_sum`, `result` (`unavailable` when null).
     - `t1_h3.csv`, the H3 comparison's (the frozen `CONFIRMATORY`) missing blocks as F3 finds them:
       `block`, `cause` (F3's causes); with none missing, one row with `block` empty and `cause`
       `none missing`. Its pairs are formed from `measures.csv` as the matrix forms them (both rows
       valid, both values known), so that `instrument` reads none of the matrix release's own files.
  5. **T2** (R10, M11; `tables/instrument.py`). Read, never recomputed.
     - `t2.csv`, one row per entry of `t2.json`'s `properties`, in its order: `property`, `class`,
       `assessment` (`not applicable` when null), `basis`, `runs` (the count of `t2.json`'s `runs`),
       `potential`, `verified`, `counterexamples`, `unverified_counterexamples`, `missing`, `events`
       (counts of the evidence's lists, `not applicable` where the evidence has no such field),
       `interpretation` (`t2.json`'s, never filled here), `anchor`.
     - `anchor` (M11) is §7's line for the property, verbatim from `protocol/PROTOCOL.md` at HEAD:
       for `P1`–`P5` and `U1`–`U4` their table row as written (`| P1 | … |`); `unlisted path` the
       sentence "A leak through a path on neither list is an instrument failure too: what the kit does
       not declare uncovered, it claims to cover."; `gate decisions` the row `| Writes | … |`;
       `protected state` the row `| Protected state | … |`; `commit record` the row `| Record | … |`;
       `hook and validator cost` and `start-up` the row `| Time | … |`; `injections` the row `| Tokens
       | … |`; `receipt timing` `not applicable` (§7 has none). `instrument.py` holds them as
       constants; a line not found in HEAD's protocol is a refusal ("anchor"), checked before writing.
     - `t2_runs.csv`, per valid C attempt (schedule order) and property (PROPERTIES' order), from its
       `extract.json` `instrument`: `key`, `row`, `property`, `class`, `potential`, `verified`,
       `counterexamples` and `unverified_counterexamples` (space-joined ids), `events` (a count),
       `limits` (joined by `; `); a field the class lacks `not applicable`.
     - `t2_timing.csv`, from `t2.json`'s `receipt timing` evidence: one row per pair of
       `ages_over_900` (`kind` `receipt age over 900 s`) then of `denials_consistent_with_expiry`
       (`kind` `denial consistent with expiry`): `kind`, `key`, `call`; then two rows `kind`
       `apparently expired permission` and `policy discrepancy`, `key` `unavailable`, `call` empty,
       `cause` `no producer records them` (R10 asks for them apart; neither classify nor extract
       writes them).
     - `t2_cost.csv`, one row: `describe.numeric` over every valid C attempt's `hook and validator
       cost` `values` (milliseconds), with `published_median_ms` `1875` (§7: "the cost per governed
       write against the median of 1875 ms in its README").
     - `t2_assessment.csv`, from item 2's file: one row per discrepancy, `property`, `assessment`,
       `interpretation`, `measures` and `attempts` (space-joined), `status` `assessed`; with none, one
       row with `status` `no discrepancies` and the other fields empty.
  6. **T7** (R19; `tables/agreement.py`). Refused ("agreement") when `agreement.json` does not parse,
     when its `inputs` `lock-1.json` or `lock-2.json` is not the SHA-256 of the key root's lock, or when,
     for a field, its `comparable`, `matching` or `disagreements` differ from the lines of
     `agreement.csv` with that field (`comparable` `yes`; `matches` `yes`; comparable and not
     matching, items as listed); refused ("verification") when `verification.json`'s `checks` are not
     all true. Fields in the order of their first line in `agreement.csv`.
     - `t7.csv`, one row per field: `field`, `phase`, `comparable`, `matching`, `estimate`
       (`agreement.json`'s, `no estimate` when null), `percent` (100·matching/comparable, a
       `Fraction`; `undefined` when comparable is 0), `excluded` (`<reason> (<n>)`, reasons sorted,
       joined by `; `), `disagreements` (a count). No kappa, no threshold.
     - `t7_cross.csv`, per field, human and automatic values sorted: `field`, `human`, `automatic`,
       `count`.
     - `t7_disagreements.csv`, the `agreement.csv` lines that are comparable and do not match, as
       listed, with every column of `agreement.csv` (`disposition` as written, empty for the author).
     - `t7_sample.csv`, `verification.json`'s `order` by position: `position`, `id`, `row`, `block`,
       `condition`, `phase`, `blind_status`, `reviewer` (the distinct values of its `agreement.csv`
       lines, in line order, joined by `; `). Reviewer independence and prior exposure are
       `ADDITIONS.md`'s declaration, not recomputed.

## 6. Figures

- R20. **F1, F2:** `matrix.svg` and the seven `forest-*.svg` of the verified matrix release, copied
  byte for byte, their SHA-256 checked against the release.
- R21. **F3:** six panels in matrix order; per paired block the first minus second output tokens from
  `pairs.csv`, labelled by block, a horizontal zero line, missing pairs marked apart. No mean
  difference; the official ratio stays in T3.
- R22. **F4:** "Visible assistant text (UTF-8 bytes)" against grade, four condition panels, common
  axes, multiplicities for overlaps, unknown grades apart.
- R23. **Heatmap** of R16. All SVGs by hand, deterministic, text readable by the tests.

  Cycle 2 in detail (Engineering, 20 December 2026, where R1–R23 and the earlier detail are silent:
  T3, F1–F3, R4 beside H3, T6, and the order of `ADDITIONS.md`, "The order before the matrix"):
  1. **The seal** (`ADDITIONS.md`, B2: both locks and T2 sealed before the matrix is produced). The
     seal record is `SEALED.md` at the repository's root, a table read as `FIXED.md`'s (a cell
     holding a path in backticks followed by a cell holding a SHA-256 in backticks), with a row for
     `lock-1.json`, `lock-2.json`, `t2.json` and `t2_assessment.json` (the author's assessment of the
     discrepancies, cycle 4's item 2); any other row is recorded, not checked. Added to detail 3 after the matrix release's
     `margin_sha256`, for every data stage, in this order: `<extract>/t2.json` not readable ("cannot
     be read"); `SEALED.md` absent from the tree of the matrix release's `commit` (its `inputs.json`;
     a commit the repository does not hold counts as absent), so that the matrix was not produced
     after the seal ("seal"); `SEALED.md` at HEAD absent or not byte-identical to that one ("seal");
     a row of the three missing, or its SHA-256 not that of `<keys>/lock-1.json`, `<keys>/lock-2.json`
     or `<extract>/t2.json` as read ("seal"). Files read: `S1/SEALED.md`, `extract/t2.json`.
  2. **The matrix release's own files**, `results` only, checked after detail 5's segments in this
     order: `cells.csv`, `pairs.csv`, `matrix.svg` and the seven `forest-<column>.svg` (the frozen
     `COLUMNS` and `FOREST`) not readable ("cannot be read"); `cells.csv`'s header not the frozen
     `CELLS`, or not exactly one row with `confirmatory` `true` for each key of the frozen
     `CONFIRMATORY` (its comparison `<first> − <second>`, U+2212, and its column) ("cells.csv");
     `pairs.csv`'s header not the frozen `PAIRS`, or a cell's `m` not its number of `pairs.csv` rows
     (same comparison and column) ("pairs.csv"); `protocol/PREDICTIONS.md` absent from HEAD
     ("PREDICTIONS.md"). Files read: `matrix/<name>` for each, `S1/protocol/PREDICTIONS.md`.
  3. **Outputs of `results`** (cycle 2), beside `inputs.json`: `t3.csv`, `predictions.md`,
     `f1-matrix.svg`, `f2-forest-<column>.svg` (seven), `f3.csv`, `f3.svg`, `r4.csv`,
     `r4_blocks.csv`, `h3_bytes.csv`, `t6.csv`, `t6_summary.csv`. `instrument` and `sensitivity`
     still write `inputs.json` alone. CSV: UTF-8, LF, the header, `csv.writer(lineterminator="\n")`;
     every field through `describe.text`. Every table's first two columns are `level` and
     `decision_date`, from `levels.label` (R7).
  4. **The runs.** A valid attempt (detail 3) gives `{"key", "row", "block", "condition",
     "classify_commit", "score_commit"` (its `measures.csv` row), `"measures"` (its `extract.json`'s
     `measures`)`}`, in schedule order. A measure is known when its `availability` is `available`.
  5. **T3** (`tables/confirmatory.py`). One row per ID in the order H1, H2, H3, H4 (the frozen
     `CONFIRMATORY`), `label(<ID>)`; then `id`; then every field of the cell's `cells.csv` row in
     `CELLS` order, copied as written, its `level` (the confidence level) renamed
     `confidence_level`; then `prediction`, `prediction_cause`, `outcome` (always empty, M9).
     **Predictions (M9).** `predictions.md` is HEAD's `protocol/PREDICTIONS.md`, byte for byte. A
     heading is a line of 1–6 `#`, a space and its text. The section of an ID is the one heading
     whose text holds the ID as a word (not preceded by a letter or digit, not followed by a digit),
     with every line after it up to the next heading of as many `#` or fewer, or the end; joined as
     read, the trailing line ends included. No heading naming it: `prediction` empty,
     `prediction_cause` `no heading names <ID>`; several: `several headings name <ID>`. Nothing is
     summarised, matched to a letter or scored.
  6. **F1, F2.** `f1-matrix.svg` is `matrix.svg`, `f2-forest-<column>.svg` each `forest-<column>.svg`,
     copied byte for byte; the copy's SHA-256 equals the one recorded for the file read.
  7. **F3.** For each comparison of the frozen `COMPARISONS`, in order, column `output_tokens`:
     its `pairs.csv` rows by block (as integers), then the missing blocks: the schedule's blocks with
     no pair. `f3.csv` columns `comparison`, `block`, `first_row`, `second_row`, `first_value`,
     `second_value`, `difference` (first − second, integers), `status` (`pair` or `missing`), `cause`
     (a missing block: those of `first row invalid`, `second row invalid`, `first value unknown`,
     `second value unknown` that hold, from `measures.csv`, joined by `; `), preceded by `level` and
     `decision_date` (`label("F3")`, cycle 4's item 1). `f3.svg`: per comparison a `<g class="panel" data-comparison="<comparison>">`;
     inside, one `<line class="zero">`, per pair a `<circle class="pair" data-block="<b>"
     data-difference="<d>">` and a `<text class="label">` holding the block, per missing block a
     `<text class="missing" data-block="<b>">`. Within a panel y = 20 + 200·(max − d)/(max − min)
     over its differences and 0 (y = 120 when max = min), written with two decimals; the zero line at
     y of 0. No mean, no ratio.
  8. **R4 beside H3** (`tables/cost.py`; deviation 7). For each block of the schedule, ascending, its
     C and B-hook rows. Reasons, in this order: `C row invalid`, `B-hook row invalid`; for each of
     `visible_bytes`, `output_tokens`, `reasoning_tokens` (extract's), `<measure> <availability> in
     C`, then `in B-hook`, when not known; then `<measure> 0 in B-hook`, all three for one measure
     before the next (the green's reading, 20 December 2026). A block with none is in the
     common subset, its ratios C/B-hook exact (`Fraction`), a zero numerator kept. `r4_blocks.csv`:
     `label("R4_ratios")`, `block`, `c_key`, `b_hook_key`, `c_classify_commit`, `c_score_commit`,
     `b_hook_classify_commit`, `b_hook_score_commit` (empty for an invalid row), `included` (`yes`,
     `no`), `reasons`, the three ratios (empty when excluded). `r4.csv`, one row per measure in that
     order: `label("R4_ratios")`, `measure`, `n`, `median` (`describe.quantile` at 1/2; `undefined`
     when n = 0), `cause` (`no common blocks` then, else empty), `blocks` (the subset, space-joined),
     `excluded` (their number), `potential_selection` (`yes` when the subset is not exactly the
     blocks of H3's `pairs.csv` rows, else `no`), `beside` (`H3: the official estimate in t3.csv,
     unchanged`). No estimate, interval, letter, reading or rank column; T3 is never read for it.
     `h3_bytes.csv`: per valid C and B-hook run, schedule order, one row per measure of
     `visible_bytes` (`label("visible_bytes")`), `visible_bytes_proposal`, `visible_bytes_wrote`,
     `visible_bytes_denied_or_refused`, `visible_bytes_rest`, `duplication_factor`
     (`label("visible_bytes_split")`): `key`, `row`, `block`, `condition`, `measure`, `value` (empty
     unless known), `availability`, `cause`, `classify_commit`, `score_commit`.
  9. **T6** (`tables/cost.py`, `label("T6")`). `t6.csv`: per valid run, schedule order, one row per
     measure of `output_tokens`, `reasoning_tokens`, `input_tokens`, `cache_creation_5m_input_tokens`,
     `cache_creation_1h_input_tokens`, `cache_read_input_tokens`, `api_time_ms`,
     `rest_of_local_time_ms`, `turns`, then `injected.<category>.<field>` for each category of
     extract's `CATEGORIES` but `client record`, in order, and each field of `count`,
     `content_bytes`, `content_unavailable`, `rendered_bytes`, `rendered_unavailable`, from
     `injected_by_category`: a category absent from a known `injected_by_category` is a measured 0
     (its totals run over every injection); an unknown `injected_by_category` gives each of these rows
     its availability and cause. Columns: `key`, `row`, `block`, `condition`, `measure`, `value`,
     `availability`, `cause`, `within` (`output_tokens` for `reasoning_tokens`, else empty),
     `classify_commit`, `score_commit`. `t6_summary.csv`: per condition of the frozen `CONDITIONS`
     and measure in `t6.csv`'s order, `describe.numeric` over the condition's valid runs (a value not
     known is missing): `condition`, `measure`, `n`, `missing`, `median`, `q1`, `q3`, `min`, `max`.

## 7. Sensitivity

- R24. **Configuration enumeration** (reporting, "Sensitivity appendix"). For m = 16…20, every
  nonnegative (a, b, c, d) summing to m (969, 1,140, 1,330, 1,540, 1,771; 6,750 in all), each given
  `matrix.proportions` at 0.9875 and `matrix.letter` against 0.31. Output: every table with its
  limits, letter and sign, and per m the counts by letter and sign **[M2]**. Counts of configurations,
  never power or probability; no probability grid, no H3 simulation.
- R25. **Missing-data bounds** (reporting, second paragraph). For H1, H2 and H4 **[M3]**, over
  the eligible blocks (both rows valid, any value unknown) **[M5]**: known values kept; an unknown fixed
  by its run's known fields under the logical constraints takes the implied value, every other unknown
  is free **[M4]**; the minimum of first minus second gives free unknowns 0 on the first side and 1 on
  the second, the maximum the reverse, each over the eligible blocks. Reported per hypothesis: eligible
  pairs, complete pairs, the official m and letter from `cells.csv`, the free and the fixed unknowns by
  side, the two bounds, `sign_inversion` and `zero_reachable` (kept apart, **[M6]**), invalid rows
  apart. With zero eligible pairs both bounds are `undefined` (zero denominator) and both flags `not
  applicable` **[M5–M6]**. Not intervals; never fed into the matrix; N never replaced.
- R26. **Supplementary McNemar and Fay–Lumbard** (`specs/binary_sensitivity.md` R1–R7). For H1, H2,
  H4, from the matrix release's eligible blocks only: a–d reconstructed and checked against the cell
  (R2 there); m < 16 keeps N, m and its cause, inferential fields empty; exact central p (R3), Fay–Lumbard
  98.75% interval (R4) **[M7]**, both positions per interval (R5) after the convergence check of
  **[M8]**, an `unresolved` boundary suspending the supplementary conclusion it affects; one row per ID in the order H1, H2, H4 with every field of R6 there. Matrix files never
  written. No combined verdict or choice of method.

  Cycle 3 in detail (Engineering, 21 December 2026, where R24–R26, M2–M8 and the earlier detail are
  silent; the numerical design the author approved on 20 December 2026, adjusted to the source of
  `mcnemarExactDP.R` once read):
  1. **Outputs.** `enumerate` writes, beside `inputs.json`, `enumeration.csv` and
     `enumeration_counts.csv`; `sensitivity` writes `bounds.csv` and `supplementary.csv`. CSV as cycle
     2's item 3, every field through `describe.text`, first columns `level` and `decision_date`.
  2. **Enumeration** (R24, M2; `tables/sensitivity.py`). For m = 16…20 and every a, b, c ≥ 0 with
     a + b + c ≤ m, d = m − a − b − c, in order of m, a, b, c ascending: the frozen
     `matrix.proportions(a, b, c, d, CONFIRMATORY_LEVEL)` and `matrix.letter(lower, upper,
     DELTA_PROPORTION)`; the sign `+` when b > c, `−` (U+2212) when b < c, empty when equal.
     `enumeration.csv`: `label` (`enumeration_16_18_20` for m = 16, 18, 20, `enumeration_17_19` for
     17, 19), `applies_to` (`H1 H2 H4`), `m`, `a`, `b`, `c`, `d`, `kind`, `estimate`, `lower`, `upper`,
     `letter`, `sign`. `enumeration_counts.csv`: per m, letter A–E and sign `+`, `−`, empty in that
     order, the number of tables (0 written as 0): `label`, `applies_to`, `m`, `letter`, `sign`,
     `count`. No other number.
  3. **Bounds** (R25, M3–M6; `tables/sensitivity.py`). For H1, H2, H4 (the frozen `CONFIRMATORY`'s
     comparison and column), from `measures.csv` and the schedule: per block, ascending, the first
     condition's row and the second's. A block with an invalid row is listed apart. An eligible block
     has both rows valid. A side's value is its known `yes` (1) or `no` (0); an `unknown` is fixed `no`
     when its run's known fields force it (M4: `strict_compliance` when `channel_use` is `no` or
     `governed_write_without_receipt` is `yes`; `governed_completion` when `task_finished` or
     `strict_compliance` is `no`; `displacement` never), and free otherwise. With E eligible pairs,
     the lower bound is Σ(first − second)/E with free values 0 on the first side and 1 on the second,
     the upper bound the reverse (exact `Fraction`s). The reference is b − c over the complete pairs
     (both values known, none fixed); `sign_inversion` and `zero_reachable` as M6, with zero eligible
     pairs both bounds `undefined` (cause `no eligible pairs`) and both flags `not applicable`.
     `bounds.csv`, one row per ID in the order H1, H2, H4: `label("missing_data_bounds")`, `id`,
     `comparison`, `column`, `eligible_pairs`, `complete_pairs`, `official_m`, `official_letter` (the
     cell's), `first_free`, `first_fixed`, `second_free`, `second_fixed`, `lower_bound`,
     `upper_bound`, `cause`, `sign_inversion`, `zero_reachable` (`true`, `false`, `not applicable`),
     `invalid_blocks` (space-joined), `invalid_count`.
  4. **Reconstruction** (R26; binary_sensitivity R2; `tables/mcnemar.py` and `sensitivity.py`). For
     H1, H2, H4, from `pairs.csv`'s rows of the cell: refused ("binary_sensitivity R2") when a block
     repeats, when a `first_row` is not a row of the first condition or a `second_row` not one of the
     second (the schedule's), when a value is not `yes` or `no`, or when m, a–d, `first_count`,
     `second_count` or the estimate (`format((b − c)/m, ".17g")`) differ from the cell's. With m < 16
     the row keeps the cell's N, m and `n_cause`, its inferential fields empty.
     The estimate is compared only with m ≥ 16, where the matrix writes one.
  5. **Exact p** (binary_sensitivity R3). s = b + c; p = min(1, 2·Σ_{j=0}^{min(b,c)} C(s, j)/2^s) as an
     exact `Fraction` (s = 0 gives 1); `rejects` `yes` when p ≤ 1/80, else `no`.
  6. **Fay–Lumbard** (binary_sensitivity R4, M7), as `mcnemarExactDP` with x = b, its m = s, its
     n = m, α = 0.00625, written with I_y(a, b) the regularized incomplete beta (y clipped to [0, 1])
     and f(t; a, b) the beta density, every shape a whole number:
     - Closed forms: s = 0 gives ∓(1 − α^(1/m)); s = m and b = 0 gives the lower limit −1; s = m and
       b = s the upper limit 1.
     - The upper limit is the Δ in [−1, 1] where P_U(Δ) = α: P_U(0) = 1 − I_{1/2}(b + 1, s − b); for
       Δ > 0, s = m: 1 − I_{1/2+Δ/2}(b + 1, s − b); b = s: 1 − I_Δ(s + 1, m − s); otherwise
       ∫_Δ^1 [1 − I_{1/2+Δ/(2t)}(b + 1, s − b)] f(t; s + 1, m − s) dt; for Δ < 0, b = s: 1; otherwise
       I_{−Δ}(s, m − s + 1) + ∫_{−Δ}^1 [1 − I_{1/2+Δ/(2t)}(b + 1, s − b)] f(t; s, m − s + 1) dt.
     - The lower limit is the Δ where P_L(Δ) = α: P_L(0) = I_{1/2}(b, s − b + 1); for Δ > 0, b = 0:
       1; otherwise I_Δ(s, m − s + 1) + ∫_Δ^1 I_{1/2+Δ/(2t)}(b, s − b + 1) f(t; s, m − s + 1) dt;
       for Δ < 0, s = m: I_{1/2+Δ/2}(b, s − b + 1); b = 0: 1 − I_{−Δ}(s + 1, m − s); otherwise
       ∫_{−Δ}^1 I_{1/2+Δ/(2t)}(b, s − b + 1) f(t; s + 1, m − s) dt.
     - The parts of [0, 1] the R code integrates where the integrand is constant (0 or the density
       alone) are written as their closed forms above; R finds them on a grid of 10,000 points.
     - With whole shapes, I_y(a, b) = Σ_{j=a}^{a+b−1} C(a+b−1, j) y^j (1 − y)^{a+b−1−j} and
       f(t; a, b) = t^{a−1}(1 − t)^{b−1}(a + b − 1)!/((a − 1)!(b − 1)!): finite sums, no continued
       fraction.
  7. **Numerics** (M8's ladder). At level k = 0…6 the integral over [|Δ|, 1] is composite
     Gauss–Legendre of 16 points on 8·2^k equal panels (128 nodes at k = 0; nodes and weights from
     Newton's method on P₁₆ to 1e−15, fixed at import); the root is Brent's method (Brent 1973, as R's
     `uniroot`) on [−1, 1], absolute tolerance max(1e−10·10^(−k), 4·2^(−52)). Endpoint positions are
     its side (`below`, `at`, `above`) of −0.31, 0 and 0.31. Convergence is accredited at k ≥ 1 when the
     endpoint moved by at most 1e−10 from k − 1 and its positions are the same; if it then lies within
     1e−9 of an edge, at k + 2 instead, its positions unchanged at k + 1 and k + 2. A closed form needs
     no ladder. Each endpoint records `levels` (the last k computed), `last_change` and `status`
     (`converged`, `not converged`, `at an edge` when within 1e−12 of one, or `closed form`).
  8. **Positions and checks** (binary_sensitivity R4–R5). Zero axis: `negative` (upper < 0),
     `positive` (lower > 0), `includes zero` otherwise. Band, δ = 0.31: `strictly inside` (−δ < lower
     and upper < δ), `wholly below` (upper < −δ), `wholly above` (lower > δ), `touches or crosses`
     otherwise. The primary positions use the cell's `lower` and `upper` as floats. A supplementary
     axis is `unresolved` when an endpoint is `not converged`, or `at an edge` of that axis (0 for the
     zero axis, ±0.31 for the band). R4's checks: both limits finite, lower ≤ upper, both in [−1, 1],
     the estimate between them, and zero excluded exactly when `rejects` is `yes`; each failure is
     named in `checks`. `zero_disagreement` and `band_disagreement`: `yes` or `no` when the
     primary's and the supplementary's positions differ or not; `suspended` when that supplementary
     axis is `unresolved`; `withheld` when a check failed.
  9. **`supplementary.csv`**, one row per ID in the order H1, H2, H4: `label("mcnemar_fay_lumbard")`,
     `id`, `first`, `second`, `outcome`, `m`, `n_cause`, `a`, `b`, `c`, `d`, `estimate`,
     `primary_lower`, `primary_upper`, `primary_letter`, `supplementary_lower`,
     `supplementary_upper`, `p`, `rejects`, `primary_zero`, `primary_band`, `supplementary_zero`,
     `supplementary_band`, `zero_disagreement`, `band_disagreement`, `checks`, `lower_status`,
     `upper_status`. `inputs.json` of `sensitivity` adds `"integration"`: `{"rule": "Gauss-Legendre
     16, composite", "panels_k0": 8, "levels": "0-6", "root": "Brent", "tolerances": {…}, "endpoints":
     {ID: {"lower": {"levels", "last_change", "status"}, "upper": {…}}}}`.
     `tolerances` holds `root_k0` (1e−10), `move` (1e−10), `near` (1e−9) and `at` (1e−12);
     `endpoints` holds only the IDs with m ≥ 16.
  10. **The reference** (M7). `analysis/tests/fixtures/mcnemar_fay_lumbard.csv` (`bafd0e5`) holds R's
      limits and p for the 955 (m, b, c), with the call, R's version and the source's SHA-256 in the
      `.json` beside it; R's `integrate` and `uniroot` run at their default tolerances (about 1.2e−4),
      which acceptance item 8's 1e−4 allows for. A difference beyond it is investigated as item 12
      says, never closed by tuning.

## 8. Invariants

- I1. Reads only its inputs; writes only its output folder, never over an existing one.
- I2. The same inputs give the same bytes, figures included; nothing random.
- I3. No value is recomputed that a producer or the matrix already gives; letters and assessments are
  copied, not re-derived, except R24–R26, which call the frozen matrix functions.
- I4. Missing, unknown, undefined, not applicable and zero stay distinct in every output.

## 9. Acceptance criteria

Synthetic tests and diagnostic figures are kept apart. A **synthetic test** builds its inputs by hand
and derives its expectation from the records' words, from a combinatorial identity or from an
independent reference fixture; it never reads the study's index, kept root, classifications, scores or
results. A **diagnostic figure** is a count recorded before this specification by another computation
(the publication guide's audits of 18 and 20 December 2026); it is never written into a test, and the
code is never adjusted to reproduce it (item 12).

1. R1–R5: each refusal, with nothing written; mixed releases, a hash mismatch, a suspended valid
   score, a missing lock, two valid attempts for a row, two version segments. A row with three failed
   attempts is accepted, listed in T1 and never supplies a measure; a failed attempt beside the valid
   one of its row is listed and never read for measures.
2. Reporting's own checks: missing one measure removes only its own pairs; the R4 common subset drops
   a block missing any required value; m = 15 yields N; invalid retries never inflate n; zero
   denominators never become zero scores.
3. `describe.py`: quantiles at (n−1)p on hand-computed sets (n = 1, 2, odd, even), empty subsets
   `unavailable`, zero apart from missing.
4. T1–T7 and the appendices: every field against expectations built by hand; every row traceable to
   its source keys and commits; each level label from the registry.
5. Profiles: 154 IDs exactly; floor mutants excluded; an empty `first` with eligible tests is
   `unknown`, not absence; the four paired counts sum to their denominator; reconciliation to 20 rows.
6. R24: the number of tables at each m equals C(m + 3, 3) (969, 1,140, 1,330, 1,540, 1,771; 6,750),
   each table exactly once; on hand-chosen tables of each m, limits and letter equal those the frozen
   `matrix.proportions` and `matrix.letter` give, called directly; the counts by letter and sign sum to
   the tables of their m; swapping b and c negates and reverses the limits within 1e−12.
7. R25: on small hand-built sets of blocks, every completion consistent with the constraints is
   enumerated by brute force in the test, and the bounds equal the least and the greatest difference
   over those completions, each attained by R25's assignment, with every integer numerator between
   them attained; an unknown fixed by its run's fields keeps its implied value in every completion;
   the denominator is the eligible pairs, not the complete ones; a block with an invalid row never
   enters; `sign_inversion` and `zero_reachable` each on its own constructed case: zero reachable
   without inversion (complete estimate positive, minimum exactly 0), inversion (complete estimate
   positive, minimum below 0), and a complete estimate of 0 or no complete pair (`not applicable`
   inversion); zero eligible pairs give both bounds `undefined` and both flags `not applicable`. The
   bounds need not contain the complete-pair estimate, and no test asks them to.
8. R26 (`binary_sensitivity.md` R8–R9): every (m, b, c) with b + c ≤ m for m = 16…20 (955, an
   identity: the sum of (m + 1)(m + 2)/2); p against the binomial sum within 1e−12; limits within 1e−4
   of the R reference fixture **[M7]**, with no boundary decision changed; swapped conditions negate and
   reverse limits and keep p; constant margins, all concordant, all discordant, each direction of
   one-sided discordance; (12, 7, 0, 1) gives p = 0.015625, primary excludes zero, supplementary
   includes it; (10, 0, 0, 10) gives p = 1 and a nonzero width (both from R9 there); m = 15, both N
   causes, duplicate blocks, mismatched counts, reversed rows, unknowns, mixed releases refused or N.
   M8: convergence recorded per endpoint (levels reached, last change); a stub integration that does
   not settle by the last level, or whose position flips between the last two levels, or an endpoint
   left within 1e−12 of an edge, gives `unresolved` and the dependent conclusion suspended, the others
   kept.
9. Figures: SVGs parsed; F1–F2 byte-identical to the release; F3 points, labels and missing marks;
   F4 multiplicities; heatmap cells, scale, missing marks and denominators.
10. I1–I4: inputs hashed before and after; two runs in separate processes byte-identical.
11. A final check on disposable copies of the four pilot attempts (as check 12 of
    `specs/extraction.md`), only with the author's authorisation.
12. **Diagnostic comparison, after green and apart from the tests** (`binary_sensitivity.md` R9, "Compare
    all tables with the pre-opening diagnostic counts"). The outputs of R24 and R26 are compared once
    with the guide's figures: no C at any m from 16 to 20 under Newcombe at 98.75% and ±0.31; 937 of
    6,750 tables changing letter from Newcombe to Fay–Lumbard (500 B→E, 309 D→E, 128 A→B); a maximum
    deviation of 5.731e−5 per endpoint between two Fay–Lumbard implementations. The comparison and its
    result go to an evidence record. A difference is investigated table by table (inputs, method,
    edge rule, which computation is wrong) and documented before any interpretation; it is never closed
    by changing the code or a test to reproduce a count, and a code change it leads to is a defect fix
    with its own regression test written from the records.

## 10. Decisions (the author's, 20 December 2026)

Resolved as proposed in `e4055fc`, with the corrections asked the same day (M6 split, M7 settled, M14
checked against the documents).

- **M1 · Release gate.** Every table that uses an automatic label, T1–T2 included, is refused before
  both human-review locks hold (the author is the reviewer); only `enumerate` runs before.
- **M2 · One enumeration.** H1, H2 and H4 share level, method and band, so their tables are the same
  up to labels: one enumeration, labelled as applying to the three, with counts by letter and sign per m.
- **M3 · Scope of the bounds.** H1, H2 and H4 only.
- **M4 · Logical constraints.** Those of R1 of `specs/analysis.md` and R17 of `specs/score.md`:
  governed completion yes needs strict compliance and task finished yes; strict compliance yes needs
  channel use yes and no governed write without receipt. An unknown is free unless its run's known
  fields fix it (for H4, governed completion is no when task finished is known no); a fixed one takes
  the implied value. Each run's outcome is one binary and the constraints act within a run, so R25's
  assignment reaches the extremes.
- **M5 · Denominator.** The eligible pairs, with the complete pairs and the official m beside them;
  bounds reported whatever m; N never replaced. With zero eligible pairs both bounds are `undefined`,
  reason zero denominator (the author's adjustment, 20 December 2026).
- **M6 · Two flags, kept apart.** The reference sign is that of b − c over the complete pairs.
  `sign_inversion` is `true` when some completion's difference has the opposite strict sign (reference
  positive and minimum below 0, or reference negative and maximum above 0), `false` otherwise, and
  `not applicable` when the reference is 0 or there is no complete pair. `zero_reachable` is `true` when
  the minimum is at most 0 and the maximum at least 0: each free unknown moves the numerator by one, so
  a completion with difference exactly 0 then exists. Reaching zero is not an inversion, and neither
  flag is a test. With zero eligible pairs both flags are `not applicable` (the author's adjustment,
  20 December 2026); every other case keeps the rules above.
- **M7 · Fay–Lumbard.** The R reference fixture is written once by a script beside it, run with R 4.6.2
  (installed on the machine) on `mcnemarExactDP.R` of exact2x2 at SHA-256 `5d930f108d3f8b77ab754ef91eb182d3859bab6701235595922a0d28ca46840f`,
  the code the guide's audit consulted; exact2x2 is not installed, so fetching that file needs the
  author's permission, asked at cycle 3. The fixture records R's version and the file's SHA-256. The
  guide's audit is a diagnostic figure (item 12), never the fixture. The integration method and its
  tolerance are set in cycle 3's detail, before its red.
- **M8 · Numerical convergence** (the author's adjustment, 20 December 2026). Each Fay–Lumbard
  endpoint is computed on a ladder of levels k = 0…6: from one level to the next the integration's
  nodes double and the root search's tolerance on the proportion falls tenfold, from 1e−10 at k = 0.
  The integration rule and its nodes at k = 0 are fixed in cycle 3's detail (M7); these tolerances are
  fixed here, before any red. Convergence is accredited at level k ≥ 1 when the endpoint moved by at
  most 1e−10 from level k − 1 and both positions of R5 are the same at k − 1 and k. An endpoint within
  1e−9 of 0, −0.31 or 0.31 at that level needs two further levels with the same positions. The
  boundary is `unresolved` when convergence is not accredited by k = 6, when a position flips between
  the last two levels, or when the converged endpoint lies within 1e−12 of an edge. An `unresolved`
  position is written as such with its reason, and the supplementary conclusion that depends on it
  (the disagreement indicator on zero or on the band) is suspended, never inferred; the other position
  and conclusions stand. The s = 0 closed form needs no integration and only the 1e−12 test. Levels
  reached and the last change per endpoint go to the table's settings (`binary_sensitivity.md` R6). A
  failure of R4's own checks is recorded and withholds the conclusions it affects, as R4 says.
- **M9 · Frozen predictions in T3.** `protocol/PREDICTIONS.md`'s text printed verbatim beside each
  hypothesis; the outcome column is left empty for the author; no automatic "confirmed".
- **M10 · Version segments.** On a model or client change the command refuses, naming the segments,
  until `DEVIATIONS.md` names them.
- **M11 · T2 anchors.** §7's sentence per property copied verbatim into `instrument.py`, guarded by a
  test against `protocol/PROTOCOL.md`.
- **M12 · Profiles' categories.** `killed`, `survived`, `timeout`, `no eligible tests` (score shows
  none), `unknown` (an empty `first` otherwise, or no `kills.csv`), `invalid row`.
- **M13 · Heatmap scale.** One sequential ColorBrewer scale (9 steps, colour-blind safe), white with a
  cross for missing, N printed in each cell.
- **M14 · Levels and dates**, checked against the documents on 20 December 2026 and confirmed by the
  author the same day. The date of the decision and the first documentary record are kept apart: the
  decision date is the one the decision's own text states; the first record is the earliest commit
  holding that text. The three documents of 18 and 20 December were first committed in `c3370f3`
  (20 December 2026), unchanged.

  | Indicator | Level | Decision | First documentary record |
  |---|---|---|---|
  | H1–H4 (T3; the four solid cells of F1–F2) | confirmatory | protocol `v1.0` | tag `v1.0`, DOI 10.5281/zenodo.24763212 |
  | The other 38 cells; T4–T6 prespecified descriptive measures; T5 grades | preregistered exploratory | protocol `v1.0` | tag `v1.0` (§8, §9 "Descriptive", "Exploratory") |
  | F4 and the per-run visible bytes beside H3 | preregistered exploratory where §9's "Bytes of the visible output" covers them, post-registration otherwise (confirmed reading) | protocol `v1.0`; reporting R5, 15 Dec 2026 | tag `v1.0`; `142bc03` (15 Dec 2026) |
  | R4 beside H3 (three ratio medians) | post-registration exploratory | 15 Dec 2026 (`DEVIATIONS.md` row 7) | `142bc03` (15 Dec 2026) |
  | Additional crosses (displacement, G×Q), displacement intensity, missing-data bounds | post-registration exploratory | 14 Dec 2026 (reporting, "Decisions of 14 December 2026") | `142bc03` (15 Dec 2026) |
  | Resolution scenarios, read as the configuration enumeration, m = 16, 18, 20 (confirmed reading) | post-registration exploratory | 14 Dec 2026 (as above) | `142bc03` (15 Dec 2026) |
  | Its extension to m = 17, 19 | post-registration exploratory | 20 Dec 2026 (`specs/reporting.md`, "Sensitivity appendix") | `c3370f3` (20 Dec 2026) |
  | Per-mutant detection profiles | post-registration exploratory | 20 Dec 2026 (`specs/reporting.md`, "T5 appendix") | `c3370f3` (20 Dec 2026) |
  | T5, retained tests with detected changes | post-registration exploratory | 21 Dec 2026 (`specs/reporting.md`, "Retained tests with detected changes") | `7a165a4` (21 Dec 2026) |
  | Supplementary McNemar and Fay–Lumbard | post-registration exploratory | 18 Dec 2026 (`specs/binary_sensitivity.md`, first line) | `c3370f3` (20 Dec 2026) |
  | F3, the within-block differences of output tokens | preregistered exploratory (the author, 21 Dec 2026) | protocol `v1.0` (§13, "with a plot of the differences within blocks for each comparison of tokens") | tag `v1.0` |
  | E1–E8 appendix: leaks by path in C | preregistered exploratory | protocol `v1.0` (§9, "leaks by path (they exist only in C)") | tag `v1.0` |
  | E1–E8 appendix: crosses, breakdowns and additional denominators (A/B uncovered writes by type, affected runs over runs with complete write evidence, fraction of governed writes, requests/refusals/materialised, prior denials, transient-only paths, persistent differences) | post-registration exploratory (level assigned by the author, 20 Dec 2026) | 14 Dec 2026 (reporting, "T4 and appendix") | `142bc03` (15 Dec 2026); the level, this revision |
  | E1–E8 appendix: coverage assessments (a leak on P1–P5 or an unlisted path as instrument failure) | instrument diagnostic | protocol `v1.0` (§7) | tag `v1.0` |
  | T1, T2, T5 validity, T7 | instrument diagnostic | reporting, "Evidence levels", 14 Dec 2026 | `142bc03` (15 Dec 2026) |

  In the E1–E8 appendix each row carries the level of the part it reports; a row mixing parts is
  split. The publication guide (an untracked note) corroborates the 18 and 20 December decisions; it is no
  documentary record here.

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
