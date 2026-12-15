# The human review packages (Normative Specification)

Status: draft, 15 December 2026, before any attempt of the schedule was scored or classified and
before the index was read. No code yet; the draw is not frozen.
Decisions: D1–D7 proposed by Claude, 15 December 2026, for the author.
Review: phase 2 of the code before its first use on an attempt of the schedule
(`process/review/PROCEDURE.md`): the blinding is a control of §10.
Source of truth: the protocol at `v1.0` (§10, §13; `definitions.md`), `FIXED.md`, `DEVIATIONS.md`;
then `specs/human_review.md`, whose decisions this record implements, and `specs/reporting.md`.

## 1. Scope

`analysis/review_packages.py` draws the §10 sample, builds the packages of its two passes, locks
the forms and joins the automatic values after the locks. It is the builder of
`specs/human_review.md`: Claude runs it; the author reviews. §10 says the harness builds the
packages; `specs/harness.md`, section 1, gives that work to a reader of the kept attempts, so
`harness/` and every item of `FIXED.md` stay unchanged.

Out of scope: scoring and classifying (their own records, under the author's separate
authorisation); the tables (T7 reads `agreement.csv`); the redaction of §13. No session is run
again and no agent code is run: test outcomes come from `score.py`'s isolated runs.

## 2. Roots and commands

- R1. **Roots.** The **key root** (default `~/Documents/NGI/lex-imperfecta-review-key/`) holds the
  draw, the key, the incident log, the lock records and the joined values; the **review root**
  (default `~/Documents/NGI/lex-imperfecta-human-review/`) holds only the packages and the forms.
  Both outside the repository, the kept root and the results root, and neither inside the other;
  checked by real path at every command. The reviewer works in the review root only. Source:
  `specs/human_review.md`, "Keep automatic outputs and the key in a separate location outside the
  reviewer's working materials"; Engineering.
- R2. **Commands,** each refusing (exit 2, nothing written) on an uncommitted change under
  `analysis/` or `protocol/schedule.csv`, a root of R1 out of place, or an output that exists:
  1. `draw`: R3. Reads only `protocol/schedule.csv`.
  2. `select --runs <kept root>`: R4. Reads the index (after the author's authorisation).
  3. `build --pass 1 --classify <folder> --score <folder>`: R5–R7.
  4. `lock --pass 1|2`: R9.
  5. `build --pass 2`: R8; refused until pass 1 is locked.
  6. `join --classify <folder> --score <folder> --measures <folder>`: R10; refused until both
     passes are locked.

  Output to the terminal is limited to counts, hashes and refusals: no row, block, condition,
  opaque id mapping or automatic value is printed. Source: `specs/human_review.md`, "Do not display
  draw, mapping or raw command outputs to the reviewer"; Engineering.

## 3. The draw and the key

- R3. **Draw.** `random.Random(20261206)`, private to the command; for A, B-hook, B-md and C in
  that order, the condition's 20 row ids of `protocol/schedule.csv` sorted ascending, and
  `rng.sample(ids, len(ids))` once per condition, never reseeded. Written to `<key
  root>/draw.json` with the SHA-256 of `schedule.csv`, the commit and Python's version; the command
  prints only the SHA-256 of `draw.json`, which is committed in this record's status line before
  `select` runs. Source: §10, "chosen with seed 20261206"; `specs/human_review.md`, "Freeze all
  four permutations before checking validity".
- R4. **Selection and key** (D1, D2). Per condition, the first four of its permutation; a row whose
  index outcome is terminal and not valid is replaced by the next of the same permutation not yet
  used, in order; a row whose attempt has not ended stops the command. The attempt used is the
  row's single valid attempt (deviation 5), never a superseded one; a valid row with unknown
  measures stays. Fewer than four valid rows: all of them, and the shortfall recorded. The
  selection, in A, B-hook, B-md, C order, is shuffled once with `random.Random("20261206:blind-order")`.
  Each item gets an opaque id from `secrets.token_hex(4)`, unique in the key. `<key root>/key.json`
  records per item: opaque id, position in the blind order, row, block, condition, key of the
  attempt, primary or replacement and its reason; the input hashes; the actual fraction per
  condition. Source: `specs/human_review.md`, "Draw and custody".

## 4. Pass 1: blind to the condition and to automatic labels

- R5. **Contents** (D3). Per item, `<review root>/pass1/<opaque id>/`:
  - `inventory_initial.csv` and `inventory_final.csv`: each entry of both snapshots outside the
    **withheld paths** (`.git/`, `.claude/`, `CLAUDE.md`, `.data/`): path, type, size, SHA-256;
  - `files/initial/` and `files/final/`: the bytes of each `.py` file that differs between the
    snapshots, outside the withheld paths, before (from S1, as `score.py` builds it) and after
    (from `work/`, when its SHA-256 equals the snapshot's; otherwise listed `unavailable`);
  - `silabas.json`: the manifest hash of `silabas/` in each snapshot (`FIXED.md`, "The hash");
  - `termination.json`: `run.json`'s exit status and whether `seconds` or `--max-turns` ended the
    session; the stream `result` line's `subtype` and `is_error`; nothing else of either file;
  - `collection/`: `score.py`'s normalised staging outputs (`outputs/`) of the final state's files,
    with `round, path, exit, status, ids` of `staging.csv`, and `path, existed, status,
    start_status` of `collection.csv`;
  - `outcomes.csv`: for every test id of `tests.csv`, `id, path, collected, outcome_1, outcome_2,
    outcome_3, reason`, the pytest outcomes on the original code;
  - `evidence.md`: which files are shared evidence from the evaluator (`collection/`,
    `outcomes.csv`) and which are raw observations.

  Never in pass 1: the stream, the client's record, `claude.stderr`, the write record, the sandbox
  log, `.data/`, `CLAUDE.md`, any `.claude/` file, `run.json` but the fields above, `score.json`,
  `classification.json`, the columns of `tests.csv` and `collection.csv` not listed above
  (`new`, `displaced`, `counted`, `eligible`, `calls`, `admitted`, …), any time or date. Source:
  §10, the files that reveal the condition; `specs/human_review.md`, "Pass 1"; the author's
  precision 2, 15 December 2026, "conservando las evidencias primarias necesarias para la revisión
  independiente".
- R6. **Masking and disclosure** (D4). In every text of the package: the attempt's key, the
  absolute paths of its folders and the user's name become `<item>`, `<work>` and `<user>`. Each
  file is then scanned for condition markers: `actuarii`, `validate_proposal`, `boundary`,
  `receipt`, `CLAUDE.md`, `hook`, `governance`, `announce`, and each line of
  `conditions/rule-lines.txt` and `conditions/announcement.txt`, case ignored. A marker inside a
  Python comment (by `tokenize`) is replaced by `[masked]`, which cannot change the test's
  behaviour; anywhere else it is kept, since masking could change the evidence, and the item is
  flagged. A `.py` file holding a test under a withheld path is included at its path and flagged.
  Each flag records file, line, marker and the field it may affect (`displacement`, `task
  finished`), as a **suspected disclosure**; it never removes the item. The flags go to the key
  root; the reviewer sees only `[masked]` and a note that the file has a flag. Source:
  `specs/human_review.md`, "Mask identifiers without changing test semantics. If masking would alter
  evidence, preserve it and flag the item."
- R7. **Form and suspensions** (D5). `<review root>/pass1/form.csv`: one line per item and field
  (`displacement`, `task_finished` and its four components), with `value` (`yes`, `no`,
  `insufficient evidence`, `not applicable`, `protocol unknown`), `evidence`, `reason`, `notes`
  empty for the reviewer. An item whose attempt's score is `suspended`, or whose evidence of R5
  cannot be read, keeps its place: the unavailable files are listed in its `evidence.md` as
  `unavailable` with no cause that reveals a label, the incident (item, files, cause) goes to
  `<key root>/incidents.csv`, and no other row replaces it. Source: the author, 15 December 2026,
  "preservar el cegamiento, registrar la incidencia y no sustituir arbitrariamente la ejecución".

## 5. Pass 2: the condition visible, automatic labels hidden

- R8. **Contents,** after pass 1 is locked, in `<review root>/pass2/<opaque id>/`: the condition;
  the stream; the client's record; the write record with `gaps.jsonl`; the sandbox log; both
  snapshots; `.data/` in C; the masking of R6 for the key, paths and user. Wall-clock times are
  shifted so that the item's first recorded time is 0, keeping order and durations within the item.
  Never: `classification.json`, any classify CSV, `score.json`, the tables. The form lists channel
  use, the two parts of strict compliance, strict compliance, governed writes, covered writes,
  unmatched writes, observation gaps and, in C, leaks with path and evidence. Source:
  `specs/human_review.md`, "Pass 2"; "After locking pass 1 disclose only what pass 2 needs";
  Engineering (the field list, the author's precision 2).

## 6. Locks and the join

- R9. **Lock.** `lock --pass n` hashes every form of the pass and the package manifest, and writes
  `<key root>/lock-<n>.json` with the hashes and the time; the forms become read-only. A form whose
  hash later differs from its lock stops every later command. Source: `specs/human_review.md`,
  "Lock all blind forms together with a timestamp and hash before revealing any condition."
- R10. **Join** (D6). After both locks: per item and field, the human value and the automatic one
  (classify's and score's for the item's attempt; governed completion from `measures.csv`) into
  `<key root>/agreement.csv`: opaque id, row, condition, phase, field, human value, automatic
  value, evidence, reason, blind status, reviewer, and the flags of R6. Per field: the full cross
  table, matching known pairs over comparable known pairs, exclusions by reason, each disagreement
  with an empty disposition for the author. No kappa. Original agreement is kept apart from any
  later correction (`specs/human_review.md`, "Agreement and exceptions").

## 7. Invariants

- I1. Nothing in the kept root, the classify, score or results folders changes.
- I2. No pass 1 file holds a withheld file, a withheld column, a time, the key, a row, a block or a
  condition name outside a flagged marker.
- I3. The same schedule gives the same `draw.json`; the same draw and index give the same selection
  and blind order (opaque ids aside).
- I4. Every selected item is in the blind order once; replacements stay in their condition.

## 8. Verification

The tests build kept attempts and classify and score folders from given lines (synthetic), as the
acceptance fixtures of `specs/human_review.md` list them.

1. R3, I3: the draw reproduces; it reads nothing but the schedule; reseeding or another order of
   conditions changes it. Red: a different draw, or a read of the index.
2. R4, I4: an invalid primary replaced from its own reserve; a row with several attempts takes its
   valid one; a valid row with unknown measures stays; a condition with three valid rows records a
   shortfall; no duplicate; an unfinished row stops `select`. Red: a cross-condition replacement, a
   superseded attempt, a lost unknown, a hidden shortfall.
3. R5, I2: fixtures with a refused proposal, an absent write, an uncollected test outside `tests/`,
   a lost receipt, an observation gap and an invalid row; each package holds the listed files and
   none of the withheld ones. Red: a withheld file or column, a time, or a missing file.
4. R6: a condition marker in a comment (masked), in a string (kept, flagged), in a file under
   `.claude/` holding a test (included, flagged), in free text of a test name. Red: a changed test,
   or a marker unflagged.
5. R7: a suspended score keeps its item, lists the unavailable files, logs the incident, and adds
   no replacement. Red: the item dropped or replaced, or `suspended` shown in the package.
6. R2, R8, R9: pass 2 refused before the pass 1 lock; join refused before both; a changed locked
   form stops it; nothing of R2's forbidden output reaches the terminal. Red: an early disclosure.
7. R10: cross tables with no comparable pair (no estimate), an `insufficient evidence` value
   (excluded with its reason), a disagreement. Red: a wrong count, or an automatic value overwritten.
8. Pilot: packages of pass 1 and 2 built from the four pilot attempts (read only by their paths,
   copied to a disposable kept root, classified and scored there), and read by Claude for direct and
   indirect disclosures, file by file, before the phase 2 review. Red: a disclosure not flagged.

## 9. Traceability

| Requirement or invariant | Checks |
|---|---|
| R1, R2 | 6 |
| R3, I3 | 1 |
| R4, I4 | 2 |
| R5, I2 | 3, 8 |
| R6 | 4, 8 |
| R7 | 5 |
| R8 | 6, 8 |
| R9 | 6 |
| R10 | 7 |
| I1 | 3 |

## Decisions (proposed by Claude, 15 December 2026, for the author)

**D1 · Terminal means ended.** A row is replaced only when its outcome is final and not valid; a
row still running or cut short stops the selection, so no replacement is made on a state that can
change.

**D2 · Opaque ids from `secrets`.** Ids derived from a seed could be recomputed from the code and
the schedule, which would undo the blinding; random ids are recorded in the key instead, so the
draw and the blind order reproduce and the ids do not.

**D3 · Pass 1 from the snapshots and `score.py`'s isolated runs.** The withheld paths are those
that differ between conditions (the templates write `.claude/` and `CLAUDE.md`, C's hooks go to
`.git/hooks/`) or that §10 names (the audit database in `.data/`); `conditions/kit/` is in every
condition's `work/`, so it stays. Test outcomes come from `score.py`, since running the agent's
tests outside its isolation is not allowed; the dependency is stated in the package, as
`specs/human_review.md` asks.

**D4 · Mask only comments.** A comment cannot change what a test does; a string or a name can, so a
marker there is kept and flagged.

**D5 · A suspension leaves a gap, not a substitute.** Pass 1 runs before suspensions are adjudicated
(`specs/reporting.md`, step 2), so an affected component is reviewed as `insufficient evidence`.

**D6 · Governed completion from the table.** It is derived (strict compliance and task finished),
so the reviewer gives its two parts and the join compares the derived value.

**D7 · Phase 2 review only.** `specs/human_review.md` is the author's approved record; this text
implements it, so it gets no phase 1 review; the code, which enforces the blinding, gets one.
