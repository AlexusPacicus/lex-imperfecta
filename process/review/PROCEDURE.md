# Blind review of a record

The question is not "is the author right" but "does this do what its record says, and can it
fail". The record is a specification under `specs/`. Adapted from the `blind-review` skill of
Actuarii (https://github.com/AlexusPacicus/actuarii); `process/review/run_review.py` runs it.

## Blindness

Read only the files of this folder; you have Read, Grep and Glob, confined to it. Files withheld on
purpose are listed in `MANIFEST.json` (`withheld`); a document that mentions them is not a prior
result. If anything states what this review should find, or an earlier verdict on this record, say
so and stop.

## The folder

- the record, at the commit under review;
- `protocol/PROTOCOL.md` and `protocol/definitions.md` at tag `v1.0` (frozen), and `FIXED.md` and
  `DEVIATIONS.md` at the commit;
- `upstream/<name>/`: files of other repositories the record relies on, at the commits
  `MANIFEST.json` names;
- `MANIFEST.json`: commit, phase, git facts, and the sha256 and origin of every file.

What the record relies on but the folder lacks is in `not_in_package`. Say a claim resting on it
cannot be checked; it is blocking only if an output, a threshold or a control depends on it.

## Phases

The phase is in `MANIFEST.json`. A record whose code does not exist is reviewed in phase 1 only.

1. **Specification**, before the code.
   - Every step names its operation, inputs, and what it includes and excludes.
   - Every `Source:` quote is found word for word where it says: in the named section of
     `protocol/PROTOCOL.md`, or in `protocol/definitions.md` or `FIXED.md` (whitespace collapsed,
     Markdown emphasis removed). The requirement does what the quote says, no more and no less, or
     declares the difference as **Engineering** or a decision (D*).
   - Every obligation of the protocol's section is covered or marked out of scope, and the
     traceability table agrees with the requirements.
   - Every claim about an upstream file (bytes, line numbers, names, counts, order) agrees with
     `upstream/`.
   - Nothing reads the answer it is judged against.
   - Every threshold and fixed text has a source.
   - Each verification check can fail, and says what makes it red.
   - Every shortcut is justified, and its conditions hold.
   - A decision (D*) is the author's: check that it agrees with the protocol and places everything
     it must, not whether another choice was possible.
   - Gate: every item answered, and the record committed. After the third round on one design,
     remaining non-blocking items go to phase 2; blocking items never do.
2. **Code**, before its first use.
   - Each requirement and invariant maps to code, cited `path:line`; unmapped lines and
     undescribed code are items.
   - Commits, upstream files and parameters are the ones the record names.
   - Each verification check is a test that can fail; a test that cannot is blocking.
   - Gate: every line mapped, and the record's commit precedes any commit holding an output of the
     code or its hash.

## Verdict

`PASS`, or `CHANGES` with numbered items, each citing the record's line (and `path:line` in phase
2). Each item is **blocking** (it changes an output, a hash, a threshold, whether a control can
fail, or contradicts the protocol) or **non-blocking**. Only blocking items make `CHANGES`.

## Rules

- Read-only: report; you may suggest a correction in one or two sentences.
- No code execution. Show how you got each number; if you cannot check one, say so.
- If a result of the code already exists, the review is late: say so.
- Never suggest loosening a rule after a result is known.

## Output, in this order

1. Blindness: what you read, and that nothing stated an expected result.
2. Gate: phase, commit, git facts, and whether it holds.
3. What holds, briefly.
4. Quotes checked: each `Source:` quote, its section, found or not, and whether the requirement
   does what it says.
5. Upstream claims checked, each with whether the file agrees.
6. Blocking items, numbered.
7. Non-blocking items, numbered.
8. Verdict.
9. One line for the review log: reviewer, date, phase, commit, verdict. The author keeps that log
   outside every package, so that no later review sees a verdict.
