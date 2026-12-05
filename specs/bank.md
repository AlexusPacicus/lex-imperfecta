# The bank of mutants (Normative Specification)

Status: **Draft** until section 5 is GREEN. Decisions D1–D4 by the author, 5 December 2026.
Review: one blind review of this text (`process/review/PROCEDURE.md`), before the tests.
Source of truth: the protocol at `v1.0` (§8, `definitions.md`) and `FIXED.md`; they prevail.

## 1. Scope

The bank of §8: the mutants of the stress code of `case/silabas/syllables.py`, cleaned and
measured, frozen before the pilot in six rows of `FIXED.md`. Out of scope: `score.py` and the
harness. Inputs: `case/` and `reference/` at their `FIXED.md` hashes; cosmic-ray 8.9.0; the
versions of `versions.txt`.

## 2. Requirements

- R1. Mutate only the lines of `bank/rules.csv` (D1), with all operators of cosmic-ray 8.9.0 (D2);
  `bank/cosmic-ray.toml` names the version and the operators.
  Source: §8, "cosmic-ray 8.9, with its version and operators fixed in a file committed with its
  hash"; "Only in the stress code of `silabas/syllables.py`".
- R2. `scripts/build_bank.py` refuses to run if an input hash, a version or an uncommitted script
  differs from what is fixed. No network. Source: Engineering.
- R3. `bank/pytest.ini` is the evaluator's configuration: no `conftest.py`, `--import-mode=importlib`,
  the copy's top level on the path, default test names, no cache.
  Source: `definitions.md`, "The harness's collection".
- R4. Each mutant runs, in a fresh copy with `bank/pytest.ini`, against four suites: **kept**;
  **reference** (kept + reference tests); **calling**; **kept+calling**. Exit ≠ 0 kills; 30 s times
  out (D4). The outcome of each reference test is recorded. Each suite must pass on the original
  code. Source: §8, "Floor: what the kept tests already kill"; "Reference: the kept tests plus the
  reference tests".
- R5. `scripts/strip_asserts.py` writes the calling suite to `bank/calling/` from `reference/`:
  each `assert` and `self.assert…` becomes the evaluation of its expressions; a test expecting an
  exception is dropped; other checks (`raise AssertionError`, `pytest.fail`) stay and are
  reported; `data/` is copied. It transforms any test file the same way, for `score.py`; a file it
  cannot transform is reported, not written.
  Source: §8, "The calling suite is the reference tests with every assertion removed (a test that
  expects an exception is dropped)".
- R6. Cleaning, in order, each fate and reason in `bank/mutants.csv`:
  1. timed out with any suite: out, reported apart, listed for the author (D4);
  2. not killed by reference: the author reviews it; listed in `bank/equivalent.csv` with a reason,
     it is equivalent and out; otherwise it stays;
  3. killed by calling and not by kept: out, counted in the calling of its rule;
  4. killed mutants with exactly the same killing reference tests form a class; classes of two or
     more are redundant: they stay, and counts with one per class are reported apart (D3).
  Source: §8, "The bank. Before the pilot, the mutants are cleaned".
- R7. Per rule and overall: mutants, floor (killed by kept), reference, calling, and the same with
  one mutant per class. Stop if kept+calling kills other than the floor.
  Source: §8, "On the frozen bank, the kept tests with the calling suite kill exactly the floor".
- R8. Stop, "nothing runs", if reference − floor < 5 overall. A rule enters the breadth count with
  ≥ 8 mutants and reference − floor ≥ 5; otherwise it is reported apart.
  Source: §8, "Separation"; "A rule with fewer than 8 mutants after cleaning".
- R9. Two passes: `--measure` writes `bank/mutants.csv` and lists what the author reviews;
  `--freeze` reads `bank/equivalent.csv`, writes `bank/bank.json` and prints the six hashes. Mutant
  id: `<line>:<operator>:<occurrence>`. Outputs sorted and reproducible. Source: Engineering.
- R10. `bank/bank.json` records the scripts' commit, the versions, the input hashes, the slowest
  run of each suite, and the counts of R7–R8. Source: Engineering.

## 3. Outputs

| Row of `FIXED.md`, "Before the pilot" | Files |
|---|---|
| The configuration of cosmic-ray | `bank/cosmic-ray.toml` |
| The cleaning of the bank | `bank/mutants.csv`, `bank/equivalent.csv` |
| The calling suite, and the script that removes the assertions | `bank/calling/`, `scripts/strip_asserts.py` |
| The assignment of lines to rules | `bank/rules.csv` (`first,last,rule`) |
| The frozen bank | `bank/bank.json` |
| The evaluator's configuration of pytest | `bank/pytest.ini` |

On any failure the script stops, names it and writes nothing (it writes to a temporary folder).
After `FIXED.md`, a change to an output is a deviation.

## 4. Invariants

- I1. Every mutant lies on a line of `bank/rules.csv`.
- I2. Each mutant has one fate: bank, timed out, equivalent or calling.
- I3. floor ≤ reference ≤ mutants, per rule and overall.

## 5. Verification

1. The mutants per rule before cleaning are D1's.
2. `build_bank.py` refuses a changed input, another version, uncommitted scripts.
3. `strip_asserts.py` on written cases: bare and messaged `assert`, in a helper and a class,
   `self.assertEqual`/`assertTrue`, `pytest.raises` and `assertRaises` (dropped), `raise
   AssertionError` and `pytest.fail` (reported), parametrize kept, an unparsable file. Each output
   parses.
4. The calling suite from `reference/` passes on the original code and holds no `assert`.
5. `bank/pytest.ini`: a `conftest.py` is not loaded; two same-named test files both collect.
6. The cleaning and counts on written tables, each step of R6, at the edges of R8 (4/5 apart, 7/8
   mutants), and a suite stopped at the limit.
7. Two runs give the same bytes.
8. The real bank: I1–I3 hold.

## Decisions

**D1 · Lines and rules** (lines of `case/silabas/syllables.py`), by the rule the docstrings give.
Line 112 holds two (the last stress, and `None` for a word without vowels); it goes to the contract.

| Rule | Lines | Mutants |
|---|---|---|
| General rule | 342–352 | 93 |
| Adverbs in *-mente* | 194–196, 357–360 | 67 |
| Classification | 163 | 26 |
| Hyphenated compounds | 189, 198 | 12 |
| Contract | 112, 161, 180, 191–192 | 14 |

The first count of §8 gives 28, 15 and 9 for the last three; its assignment was not recorded.

Left out: 89 and 140 (annotations; they break the import), 18 and 184 (the cache).

**D2 · Operators.** All of cosmic-ray 8.9.0.

**D3 · Redundant.** Same killing reference tests. Kept, counted apart: the human tests may not tell
apart what an agent's test does, and removal would shrink the small rules.

**D4 · Timeouts.** 30 s; the reference takes 0.5 s. No mutated line can hang (the two `while` loops,
220 and 329, are syllable code), so a timeout points to the machine: it is listed, and the slowest
runs are recorded. The scoring's limit belongs to `score.py`.
