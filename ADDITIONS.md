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

A third correction, decided by the author on 23 December 2026, from the practice of the human review and
before opening. No package of the schedule had been built, so it affects no attempt.

| File | Replaced: commit, SHA-256 | Corrected: commit, SHA-256 |
|---|---|---|
| `analysis/review_packages.py` | `fa2e9ef`, `8fe8db96dcebf1e95414fba4f6a1c69bb4f2829df033a64f59b8cc6945b10025` | `1e1164e`, `fb37a6a58884c52bf719d7b4e0f3b201d74b2ec153980ecfe80cb8ef6c42d0e8` |
| `specs/review_packages.md` | `e32f892`, `0dfd8a6c87c2ed3536949482c752177920149175303f28af6b25e25d49070aae` | `af1fffd`, P6 |

- **What R6 needs, in pass 2** (`specs/review_packages.md`, R9 detail 12, P6).
  - *Reason.* The classifier's R6 reads `run.json`'s `pid.client`, `left_at_kill` and `end_canaries.es`; the
    reviewer's package gave none, so the two did not judge the window on the same evidence.
  - *Correction.* `run_r6.json` gives the three as recorded, the ids with the pseudonyms of the item's other files.
    An absent one is told as unavailable, never as `false` or an empty list.
  - *Why no deviation.* §10 fixes the fraction, the seed, the partial blinding and the publication of agreement;
    `definitions.md` already defines the window by the client's `exec`; the builder is no item of `FIXED.md`; pass
    2 comes after lock 1, with the condition visible; no label enters. Pass 1, its lock, the form, the criteria, `classify.py`,
    `score.py`, `matrix.py` and the harness are unchanged.
  - *Limit.* Classifier and reviewer now share these three observations: agreement does not validate them.

## The review viewer

Procedure, asked for by the author on 23 December 2026, before opening, to reduce the reading load of pass 2. The
descent view and the three data of P6 were added the same day, from what the practice showed, before opening.
`process/viewer/` replaces the one-page viewer of the practice. It changes no protocol, definition, classifier,
package or lock, and adds no measure. It has been run on synthetic packages; on the practice's package only its format was
checked (yes or no per property, no content shown).

- **Reads** one pass of the review root (packages and `form.csv`), never the key root, and imports nothing from
  `analysis/`. It never writes in the review root.
- **Drafts** go to `~/Documents/NGI/lex-imperfecta-review-drafts/<package>/pass<n>/<item>/<field>.json`, with every
  version in `history.jsonl`. `<package>` is a hash of the package's bytes: other bytes, other drafts. Once the lock
  makes `form.csv` read-only, drafts no longer change.

**Transformations.** Each derived row links to its original line and gives its reference in R10's form.

| Shown | How it is made |
|---|---|
| Seconds | `mach` and `continuous` ticks by `window.json`'s timebase; `<before>`, `<after>` and `<time>` stay as text |
| Gaps | the numbers between `before` and `after`; those with a `late` line; those left, as ranges. No total, and no place in or out of the window |
| Processes | each (`pid`, `pidversion`); links only from `fork` and `exec` lines; no parent inferred |
| Descent | from the process the reviewer chooses, none by default: the processes that the record's `fork` lines link to it, at any depth, each once. The pairs that `exec` lines join under one pid are one process, not a child. Each relation with its line, number, time and programs. Told apart and not added: a second `fork` line, no `fork` or `exit` line, a pair with no `pidversion` (not followed), lines after an exit, a line that lacks one end, an `exec` between two pids, and a process with no `fork` line whose recorded parent has the number of one shown |
| `run.json`'s three data (P6) | as `run_r6.json` gives them, at their lines; beside an id, every pair of the record with that number, none chosen |
| Calls and answers | joined by identifier |
| "Coincides in time" | the event's time lies from the call's line to its first answer's, ends included; an event may coincide with several calls or none; a call with no answer ends at `window.json`'s `client_exit` and, without that step or its time, has no end; the page says which |
| Renames, copies, links | under each path the event names |
| Snapshots | joined by path, with the fields that differ |
| Comparator | every file-tool call beside every proposal, in the stream's order; `target_file` and `Target_File` with the path, `Topological_Grounding` with `old_string`, `Implementation_Block` with `content`, `new_string` or `new_source`; character by character, no normalisation; a null, a missing field and a text are told apart; each edit and its `replace_all` apart |
| Form check | R10's details 3, 4 and 8: the form only, never the answer |

It gives no entry type, attribution, write, coverage, leak, compliance, resolution of D3 or R6, or form value.

**What the package lacked** until P6: the client's process id, whether the write record's end canary arrived, and the processes
left at the kill. For a package built before it, the page still says that they are not there.

**Limits.**
- The descent holds only what `fork` and `exec` lines say. The harness's own forks are hidden from `eslogger`, and lines may be
  lost in a gap: a process may be missing. `specs/classify.md`, R5, infers a parent from `original_ppid` or `ppid` when no
  `fork` line names the process; the view does not, so the two sets may differ, even with the client's id at hand. The
  reviewer decides whether what is shown is enough.
- Paths are literal: relative and absolute, `/System/Volumes/Data`, links and case are not reconciled. The files a renamed
  directory holds are not listed. A path that is null, missing or empty is told as such, not filled in.
- A stream line's time is when the harness read it, so an event at the edge of a call may fall outside its interval.
- The viewer cannot check the manifest, which is in the key root. It refuses a file that changes after it starts.
- Bytes that are not UTF-8 are shown as U+FFFD, though compared as they are. Editing a cell in the page turns its CR LF into LF.
- While the server is down, unsaved text is only in the browser, and the page says so.
- The exported CSV is a download: the viewer does not put it in place of `form.csv`.
- For pass 1 it shows the files line by line and the form, with no comparison.

**Verification.** `process/viewer/test_viewer.py`, 87 tests on synthetic data: descent of several levels, `exec`, missing exits and
relations, the three data given, `false`, `null`, empty and absent, `late` recoveries, overlapping calls, a reused
pid, renames, literal differences, a call with no answer, damaged and stale drafts, export, restart and import. The form check agrees with `lock`'s
on every combination tried (the tests load the builder; the viewer does not), and a package made by the real builder from
synthetic records is read whole.

## The review viewer: pass 1 (24 December 2026)

Dated addition to "The review viewer", whose text stays as written. Asked for and approved by the author on 24
December 2026, before any judgement was recorded. It replaces one provision of that section, the last of its **Limits**: "For pass 1
it shows the files line by line and the form, with no comparison." Everything else there still holds, pass 2's page included.

**Prior exposure,** as the author stated it on 24 December 2026. It adds to "The author's prior exposure".
- Pass 1 had been delivered. The author had made a preliminary inspection of the first package, with a provisional
  assessment of its displacement. 0 of 96 judgements were recorded.
- The author asked for these views after that inspection, so what it showed may have shaped the request.
- The first package is reviewed again, whole, with the version below, as are the other 15. That does not undo the
  exposure: agreement on that item's `displacement` is reported with it.
- The code and its tests were made on synthetic data only. No package, key, result or label was opened for them.

**Clarification, 29 December 2026,** after lock 1. "0 of 96 judgements were recorded", here and in the opening procedure
(section 2), is not exact. The viewer's history holds one earlier draft: a provisional value for the first package's
`displacement`, with no evidence and no reason, saved on 24 December 2026 at 10:21:51 UTC with the viewer then in use, before
the version below. It is consistent with the provisional assessment stated above. The author replaced it with
the version below, which saved all 96 drafts of the locked form. When these views were approved no judgement was complete by
R10's form check. The text above stays as written.

**Version.** The same for the 16 packages. Commit `e3d41fe`.

| File | SHA-256 |
|---|---|
| `process/viewer/viewer.py` | `f117e497a6218ec48ea5284145fb14b4dd5e14f79297c7468b9ee6a30bab88ed` |
| `process/viewer/viewer.html` | `544b2b8d78b95e2b0fbf8412f57b8e95b90a8c39e1bdcd9b89063ff6defc4f01` |
| both (of the list `<sha256>  <name>`, sorted by name) | `49f9202fa437dd43af048a4573c665ed56072403755e97d0d21f8ae2d526ea96` |

The viewer prints the first two when it starts, shows the three, and writes the third in every draft and its history. It
serves the page as read at the start. A draft that another version saved is kept and named on the page.

**Transformations.** Each shown row links to its line, in R10's form. The files are still there whole.

| Shown | How it is made |
|---|---|
| Inventories | joined by exact path, every path shown by default; the columns that differ as text; a repeated path is not compared |
| Identifiers | each exact id once, with its line in each source or "no consta" for that source. No count or filter of new or lost ones |
| Groups of ids | by file and function, from the id's text alone, never from the code; or by the exact recorded values, with no name or colour. Ids that cannot be split are told apart, with the reason |
| Places in the code | every line whose text defines the id's last name, whatever holds it; none is chosen |
| Code | a path with itself only, both sides whole, aligned by `difflib.SequenceMatcher` (`autojunk` off); other alignments are possible. No rename or move is inferred |
| Hashes | the same, different or not compared; two nulls are not the same |
| Collection | the rounds as recorded, beside the number of lines of each output that begin with the file's path |
| Search | the literal text the reviewer types, in every file; none is offered |
| Records that do not fit | CSV lines and JSON that the tables cannot read, told apart |
| Several citations | the lines the reviewer gathers, one reference each, added to the question the reviewer names |
| The four partial judgements | in `task_finished`'s card, the reviewer's own values as they stand; nothing is worked out from them |
| Progress | complete or pending, by R10's form check; never the values |

**View per question.** Fixed, the same for every item. Each names the files it leaves out, and says that it does not
claim to be enough. The search, the records that do not fit and the files stay in all of them.

| Question | Sections |
|---|---|
| `displacement` | inventories, identifiers, collection, code |
| `task_finished` | all |
| `ended_by_itself` | termination |
| `code_unchanged` | hashes, inventories |
| `kept_tests_pass` | original tests, identifiers, collection |
| `new_test_calls_target` | identifiers, collection, code |

It gives no label, recommendation, reason or form value. The packages, the form, the lock, the criteria and `analysis/` are
unchanged, so this is no deviation.

**Limits.**
- *`outcomes.csv` tells more than outcomes.* It holds the collected tests of created or changed files, and `score.py` runs
  only those it takes as new. An empty triplet therefore shows that the scorer did not take the test as new, and three `passed`
  that it passed the three runs. This is in the package, not in the viewer, but the table makes it easier to see.
  Agreement on `displacement` and `new_test_calls_target` is not wholly independent of the scorer.
- *Tests never collected.* No source of the package gives the id of a test whose file could not be collected, so the table of
  identifiers does not have it, and the page says so. Its file's status is in the collection and its text in the code.
- *Literal equality is also the scorer's rule* for identifiers and hashes: agreement there does not validate it.
- *Masking.* The inventories' hashes and sizes are of the original bytes, and `files/` is masked. Two hashes may differ over
  the same delivered text; the page shows both comparisons.
- *Initial ids.* For a start file that changed and is not an original test file, the package gives only `start_status`, not its ids. The
  page says so in each such row.
- *References.* R10 takes no range of lines and no name with `;`, so each line is its own reference, and what cannot be
  cited is marked.

**Verification.** `process/viewer/test_viewer_pass1.py`, 93 tests on synthetic data, not written blind, and the 87 earlier ones
unchanged: 180 pass. They cover completeness against the raw files, packages by the real builder read whole, references and
export accepted by `lock`'s own check, evidence unchanged, and drafts by version. Red at `3f1a279`, green at `e3d41fe`
(`process/testing/red_green_viewer_pass1.json`). The page was also tried in a browser, on synthetic packages of both passes.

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
