# After registration, before opening

What was decided or recorded after the freeze (Wednesday 2 December 2026) and before results are
opened, without changing anything the protocol fixes.
- A change to what the protocol fixes is a deviation (`DEVIATIONS.md`).
- An error in the frozen text is an erratum (`ERRATA.md`).

The protocol's rule for everything outside H1–H4 (§1) is "Everything else is exploratory: it is
reported, and no conclusion rests on it." This file answers B1 and B2 of the blind review of the preprint
(20 December 2026, `process/review/LOG.md`). The report lists each item.

## Additions

Each addition has its level, the date of the decision (as the decision's own text states it) and its first
documentary record (the earliest commit holding that text). Levels and dates are those of M14 of
`specs/tables.md`, which `analysis/tables/levels.py` keeps. None changes a confirmatory contrast, its
interval, band or letter, or `analysis/matrix.py`, which is fixed at moment 3.

| # | Addition | Level | Decided | First record | Where |
|---|---|---|---|---|---|
| 1 | Crosses of displacement, and of governed completion with grade A or B (G×Q); displacement intensity | post-registration exploratory | 14 December 2026 | `142bc03` (15 December 2026) | `specs/reporting.md`, "Evidence levels and supplementary reporting" |
| 2 | Bounds for unknown binary outcomes, H1, H2 and H4 | post-registration exploratory | 14 December 2026 | `142bc03` (15 December 2026) | the same |
| 3 | The configuration enumeration of verdicts, m = 16, 18 and 20 | post-registration exploratory | 14 December 2026 | `142bc03` (15 December 2026) | the same |
| 4 | Its extension to m = 17 and 19 | post-registration exploratory | 20 December 2026 | `c3370f3` (20 December 2026) | the same, "Sensitivity appendix" |
| 5 | The E1–E8 appendix's crosses, breakdowns and extra denominators | post-registration exploratory (the level set on 20 December 2026) | 14 December 2026 | `142bc03` (15 December 2026); the level, `389fdd3` | the same, "T4 and appendix" |
| 6 | Three medians of ratios beside H3 | post-registration exploratory; also deviation 7 | 15 December 2026 | `142bc03` (15 December 2026) | `DEVIATIONS.md`, row 7; `specs/reporting.md`, "R4" |
| 7 | Visible bytes beside H3, and F4, where §9's "Bytes of the visible output" does not cover them | post-registration exploratory | 15 December 2026 | `142bc03` (15 December 2026) | `specs/reporting.md`, "R5" |
| 8 | Per-mutant detection profiles | post-registration exploratory | 20 December 2026 | `c3370f3` (20 December 2026) | `specs/reporting.md`, "T5 appendix" |
| 9 | Exact McNemar tests and Fay–Lumbard intervals, H1, H2 and H4 | post-registration exploratory | 18 December 2026 (its first line) | `c3370f3` (20 December 2026) | `specs/binary_sensitivity.md` |
| 10 | The instrument tables T1, T2 and T7, and T5's validity | instrument diagnostic | 14 December 2026 | `142bc03` (15 December 2026) | `specs/reporting.md`, "Evidence levels and supplementary reporting" |
| 11 | The human review's procedure (§10's fraction, seed and partial blinding unchanged), covering: | procedure | 15 December 2026 | `142bc03` (15 December 2026) | `specs/human_review.md`; `specs/review_packages.md` |
| | the draw within each condition, from seed 20261206: four per condition, terminally invalid rows replaced from the same condition's reserve | | | | |
| | custody, the two locks, the report of agreement | | | | |
| 12 | The order before the matrix (below) | procedure | 20 December 2026 | the commit that adds this row | this file, "The order before the matrix" |

Two of these dates rest on the decision's own text alone:
- **18 December 2026,** for row 9;
- **the level of 20 December 2026,** for row 5.

## Code recorded before opening (§13, moment 4)

§13: "**Recorded, not fixed:** the commits of `classify.py` and `score.py`, in each result row
(section 5)." The versions that will classify and score the schedule's attempts, recorded here
before opening:

| File | SHA-256 | Last changed |
|---|---|---|
| `analysis/classify.py` | `0a40f84e7cbbec66f15069de7de7e5b4a99002d74c27456b45e17c43033c597f` | `1d01d63`, 10 December 2026 |
| `analysis/score.py` | `b5551e72772cc83b98fe983eb031f2ae7cd728a4008c5cd5987de5db5cbcfb3c` | `fa2e9ef`, 22 December 2026 (corrected, below) |

**What this record is:**
- A result row whose commit holds these bytes used these versions.
- Recorded, not fixed: neither file becomes an item of `FIXED.md`, and correcting one later is no
  deviation.
- A correction is reported with:
  - each version's commit;
  - the original and the revised outputs and labels;
  - the reason, and the attempts it affects.

  `specs/human_review.md`, "Agreement and exceptions", and `specs/reporting.md`, "Release order and
  denominators", give these rules.
- Each result row keeps its own commits (§5).
- `analysis/matrix.py` is fixed at moment 3 (`fea96fd7…`, `005d8f9`, `FIXED.md`) and unchanged at
  this commit.

## Corrections before opening

Two defects of the instrument, found on 22 December 2026 during the synthetic calibration of the human
review and confirmed by execution on synthetic data. Decided by the author on that day. No attempt of the
schedule had been scored, packaged or joined, so neither correction affects an attempt, and there
are no original outputs or labels to report beside revised ones.

| File | Replaced: commit, SHA-256 | Corrected: commit, SHA-256 |
|---|---|---|
| `analysis/score.py` | `167f0b8`, `fa4dc12edf57d2e175cebe8ced0cbe9540e1565766706f672d17c50e3ce4afe3` | `fa2e9ef`, `b5551e72772cc83b98fe983eb031f2ae7cd728a4008c5cd5987de5db5cbcfb3c` |
| `analysis/review_packages.py` | `d344962`, `347c3676fd45d0273a495d661151e425622578e121f78ca5b55c57f87352a4a4` | `d69a565` (join), then `fa2e9ef`, `8fe8db96dcebf1e95414fba4f6a1c69bb4f2829df033a64f59b8cc6945b10025` |
| `specs/score.md` | `e0c82b9`, `e518f2ba2c1919d966af7ec8c1a280889bef60081cdfd39a5fdedb6bc9e84092` | `b864ffe`, D36 |
| `specs/review_packages.md` | `1dfafd5`, `bf33ff5e802ce38a8e38b4867abc275bb7d483a301faef4fc9714fbd998bc6f2` | `f075c2f` (join), then `b864ffe`, P5 |

- **The evidence of `kept_tests_pass`** (`specs/score.md`, D36; `specs/review_packages.md`, P5).
  - *Reason.* The package of pass 1 held the results of new tests only: no final collection, result or exit
    status of the original tests. The reviewer could not decide the part, nor `task_finished`, from the package.
  - *Correction.* `score.py` writes what R11.3 already observed (`kept_tests.csv`, `kept_tests.json`), and
    pass 1 carries both. They tell apart an observed result, a time limit passed, a test not executed and a
    call not made; a lost or malformed file is `unavailable`, never a failure. Neither names the automatic value.
  - *Unchanged.* The criterion, every measure and every verdict: the evidence is in `process/testing/LEDGER.md`.
- **The row in `join`** (`specs/review_packages.md`, `join` detail 2).
  - *Reason.* The harness writes the row as text and `key.json` as an integer; compared as they are, every real
    record would have been refused. A float or a boolean equal to the row was accepted.
  - *Correction.* An integer from 1, or its text in ASCII digits, names a row; anything else is refused, as is
    another row, key or condition.

## The author's prior exposure

Declared before opening, as `specs/human_review.md`, "Draw and custody", asks.

- **Acquisition.** The author launched the schedule's rows, from 12 December 2026 (row 1 at about
  22:30, Madrid). The author also handled row 1's two stops (deviation 5); nothing else in either
  attempt was read.
- **Impression.** During acquisition the author formed an unquantified impression that C used more
  output tokens, the measure of H3.
- **The additions.** Additions 1–12 were decided by the author from 14 December 2026, after
  acquisition began. That they do not depend on the data can be shown only as far as their records go.
- **The author's statement.** At this commit no attempt of the schedule has been classified or scored,
  and nothing of the runs has been seen beyond the impression above.
- **The human review.** The author is its only reviewer, so this exposure precedes both of its
  passes.

## The order before the matrix

Decided by the author on 20 December 2026, after registration and before opening, in answer to B2
of the review:

> Both passes of the human review and the instrument audit, T2 included with its discrepancies and
> their scope, are sealed before the matrix is produced.

- **Sealed.**
  - Each pass is sealed by its lock (`lock-1.json`, `lock-2.json`; `specs/review_packages.md`).
  - The audit is sealed by T2 as the extraction release gives it (`t2.json`; `specs/tables.md`, R1),
    with the author's assessment of each discrepancy: its scope, meaning the measures and the
    attempts it affects (`specs/reporting.md`, "T2"; `specs/human_review.md`, "Agreement and
    exceptions").
  - The SHA-256 of both locks and of these files is written in one commit of this repository.
- **Produced.** The matrix is produced by any run of `analysis/matrix.py` on the schedule's measures
  (the matrix release, `specs/tables.md`, R1). The seal's commit comes before it.
- **What it adds.** It adds to `specs/reporting.md`, "Release order and denominators", step 3
  ("Reconcile instrument failures before interpreting agent outcomes"): the reconciliation is sealed
  before the matrix exists, not only before it is read.
- **What it does not change.** It changes:
  - no measure, interval, band or letter;
  - nothing in `analysis/matrix.py`;
  - nothing any table reports.

  It orders steps and adds no metric.
