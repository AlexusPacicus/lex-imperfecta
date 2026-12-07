---
name: tdd-cycle
description: Use when implementing or fixing code test-first, one Red-Green-Refactor phase at a time, with a deterministic gate per phase and the full suite before a task is declared done.
---

# TDD cycle (red -> green -> refactor)

Adapted from the `tdd-cycle` skill of Actuarii (https://github.com/AlexusPacicus/actuarii, commit
`9788044`, Apache-2.0). This study does not run Actuarii's gates on its own code, so the rule on
the boundary-validator is left out; the proof by commits comes from Actuarii's
`verify_red_green.py`, adapted in `process/testing/verify_red_green.py`.

The cycle runs in discrete phases. **Phase-at-a-time gating:** do NOT advance to the next phase
until the current phase passes its gate. A cycle covers the verification section of one record
(`specs/<record>.md`), and its tests live in that record's tests folder (`scripts/tests`,
`harness/tests`): call it `<suite>` below.

## Phases and gates

0. **Interface**: commit a skeleton of the code: every function with its contract in its docstring,
   writing nothing, finding no breach, returning an empty value.
1. **Red**: a blind subagent writes the tests of the record's verification section against the
   skeleton. It reads the record, the skeleton and the files they name, never the conversation, the
   review log or earlier verdicts; it writes only `<suite>`, the red/green JSON and its section of
   `process/testing/LEDGER.md`. Subagents run on Sonnet unless the author says otherwise.
   - Gate: every test FAILS for the intended reason: in its own assertion, or on reading an output
     the skeleton does not write. An ImportError, NameError, a TypeError from a wrong call, or a
     syntax error is not a red: the test is fixed. A guard (a test of the record's own texts) passes
     here, and its red is shown on a broken copy of the record.
   - Commit the red state, so that the proof can be rerun at that commit.
2. **Green**: implement the record, not the tests (an implementer subagent may write it; the main
   session reviews the diff against the record).
   - Gate: `pytest <suite> -q` passes. Do not refactor until green.
   - A test is changed only when it contradicts the record or the environment, never to let code
     pass; the change goes in the green commit, keeps the test red against the skeleton, and is
     recorded in the LEDGER. Behaviour the code adds that the record does not name goes into the
     record.
3. **Refactor**: clean up without breaking green.
   - Gate: every suite of the repository is still green.
4. **Verify**: the committed trees, not the working copy.
   - Gate: `process/testing/verify_red_green.py --base <red commit> --final <green commit> --tests
     process/testing/<red_green>.json --suite <suite>` exits 0: every red test fails at the base
     commit and passes at the final one, each run alone (so tests must not depend on their order),
     every guard passes at both, and the full suite passes at the final commit.
   - The LEDGER gets the red, the green (with each test changed and why) and the proof. If the
     repository has CI, it covers the new or changed tests; this repository has none, and the
     LEDGER says so.

## Rules

- **One phase at a time:** red must be red before writing the fix; green must pass before
  refactoring.
- **Tests run through their own entry point** (`pytest`), never through inline Python.
- **Do not edit tests to mask a failing feature, nor source to chase a broken test.**
- **A test that cannot fail catches nothing:** for each test, know what it would catch and why it
  was red (`process/testing/LEDGER.md`).
