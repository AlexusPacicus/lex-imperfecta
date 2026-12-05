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
until the current phase passes its gate.

## Phases and gates

1. **Red**: write the test that demonstrates the missing behaviour or the failure.
   - Gate: the new test FAILS for the intended reason (`pytest <path> -q` shows that failure). If
     it passes, or fails for another reason, the test is vacuous: do not proceed.
   - Commit the red state, so that the proof can be rerun at that commit.
2. **Green**: implement the minimal change that makes the test pass.
   - Gate: the targeted test PASSES (`pytest <path> -q`). Do not refactor until green.
3. **Refactor**: clean up without breaking green.
   - Gate: the full suite is still green (`pytest scripts/tests -q`).
4. **Verify**: the committed trees, not the working copy.
   - Gate: `process/testing/verify_red_green.py --base <red commit> --final <green commit>` exits 0: every
     red test fails at the base commit and passes at the final one, every guard passes at both,
     and the full suite passes at the final commit.
   - If the repository has CI, it covers the new or changed tests; this repository has none, and
     the report says so.

## Rules

- **One phase at a time:** red must be red before writing the fix; green must pass before
  refactoring.
- **Tests run through their own entry point** (`pytest`), never through inline Python.
- **Do not edit tests to mask a failing feature, nor source to chase a broken test.**
- **A test that cannot fail catches nothing:** for each test, know what it would catch and why it
  was red (`process/testing/LEDGER.md`).
