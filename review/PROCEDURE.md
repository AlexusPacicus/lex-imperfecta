# Blind review of a record

The question is never "is the author right" but "does this do what its record says, and can it
fail". The record is a document that says what will be built and how it is checked: here, a
specification under `specs/`. This procedure is adapted from the `blind-review` skill of Actuarii
(https://github.com/AlexusPacicus/actuarii), as Traianus uses it; `review/run_review.py` gives it
to the reviewer, in a session of its own.

## Blindness

Read **only** the files of this folder. Do not look for anything else: you have Read, Grep and
Glob, confined to this folder, and nothing more. Some files of the study are withheld on purpose
and listed in `MANIFEST.json` (`withheld`), among them the author's predictions and the earlier
reviews of the protocol. A document that mentions them is not a prior result: go on. If anything
you read states what this review is expected to find, or the verdict of an earlier review of this
record, say so in the blindness statement and stop.

## What the folder holds

- the record, at the commit under review, under its path in the study's repository;
- the base documents: `protocol/PROTOCOL.md` and `protocol/definitions.md` at tag `v1.0`, the
  frozen protocol, and `FIXED.md` and `DEVIATIONS.md` at the commit under review;
- under `upstream/<name>/`, the files of other repositories that the record relies on, each from
  the commit that `MANIFEST.json` names;
- `MANIFEST.json`: the commit, the phase, the git facts, and the sha256 and origin of every file.

What the record relies on and the folder does not hold is listed in `MANIFEST.json`
(`not_in_package`). A claim that rests on it cannot be checked here: say so. It is blocking only if
an output, a threshold or a control depends on it.

## Phases and gates

The phase is in `MANIFEST.json`. A record whose code does not exist yet is reviewed in phase 1 only.

1. **Specification**, before the code exists.
   - Every step names the exact operation, its inputs, and what it includes and excludes.
   - Every `Source:` holds. A quote is found, word for word, where it says it is: in the section
     it names of `protocol/PROTOCOL.md` at tag `v1.0`, or in `protocol/definitions.md` or
     `FIXED.md` as this folder holds them, after collapsing whitespace and removing Markdown
     emphasis. A quote found only in another section, or not at all, is an item. The requirement
     does what its quote says, no more and no less, or the difference is declared as
     **Engineering** or as a decision of the author (D*).
   - Every obligation of the protocol's section that the record implements is covered by a
     requirement or marked out of scope, and the record's traceability table agrees with its
     requirements.
   - Every claim about an upstream file (its bytes, its line numbers, its names, its counts, its
     order) agrees with the file under `upstream/`.
   - Nothing reads the answer it is judged against.
   - Every threshold and every fixed text has its source.
   - Each check of the record's verification can fail: it says what would make it red. A check
     that cannot fail is an item.
   - Every shortcut (a simplified form standing for a full one) is justified, and its conditions
     hold here.
   - A decision of the author (D*) is the author's to make. Check that it agrees with the protocol
     and is complete, placing everything it must place; not whether another choice was possible.
   - Gate: every item answered, and the record committed (`MANIFEST.json`, `git_facts`). After
     the third round on one design, report the remaining non-blocking items for phase 2. A
     blocking item never passes to phase 2.
2. **Code**, before its first use.
   - Each requirement and invariant maps to code, cited `path:line`. Unmapped lines, and code the
     record does not describe, are items.
   - The commits, upstream files and parameters are the ones the record names.
   - Each check of the verification is a test, and it can fail: it rejects the bad inputs the
     record names, and a broken control makes one of them red. A test that cannot fail is
     blocking.
   - Gate: every line mapped, and the record's commit precedes any commit that holds an output of
     this code or its hash.

## Verdict

- `PASS`, or `CHANGES` with a numbered list, each item citing the record's line and, in phase 2,
  `path:line`.
- Tag every item **blocking** (it would change an output, a hash, a threshold, or whether a
  control can fail, or it contradicts the protocol) or **non-blocking** (wording, a citation, a
  clarification). Only blocking items make the verdict `CHANGES`.
- Give the text of the record's `Reviewed by:` line: reviewer, date, phase, commit reviewed,
  verdict.

## Rules

- **Read-only.** Never rewrite the record. Report; for an item, you may add the correction you
  would make, in one or two sentences. The author changes the record, and the review runs again in
  a new session.
- **No code execution** of any kind: the review is done by reading. When you state a number, show
  how you got it. When you cannot check a number by hand, say so instead of guessing.
- **No judgement of results.** If a result of the code exists already, the review is late: say so.
- **A failed control invalidates the run, not the rule.** Never suggest loosening a rule after a
  result is known.

## Output, in this order

1. **Blindness statement**: what you read, and that nothing stated an expected result.
2. **Gate**: the phase, the commit, the git facts, and whether the gate holds.
3. **What holds**: the checks above that hold, briefly.
4. **Quotes checked**: each `Source:` quote, the section it names, whether it is found there, and
   whether the requirement does what it says.
5. **Upstream claims checked**: each claim about an upstream file, and whether the file agrees.
6. **Blocking items**, numbered.
7. **Non-blocking items**, numbered.
8. **Verdict**: `PASS` or `CHANGES`.
9. **The `Reviewed by:` line**, as text.
