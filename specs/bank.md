# The bank of mutants (Normative Specification)

Status: **Final**: section 5 GREEN at `c5f3222`, the hashes in `FIXED.md`. Decisions D1–D5 by the author, 5 and 6 December 2026.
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
  the copy's top level on the path, default test names. pytest runs with
  `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1` and without the caller's `PYTHONPATH` or `PYTEST_ADDOPTS`.
  Source: `definitions.md`, "The harness's collection"; Engineering (the environment).
- R4. Each mutant runs in a fresh copy laid out as `silabas/`, `tests/` (kept), `reference/` and
  `calling/` (each with its own `data/`), with `bank/pytest.ini`, against four suites given by
  path: **kept**; **reference** (kept + reference tests); **calling**; **kept+calling**. Exit ≠ 0
  kills; 30 s times out (D4). The node ids of the reference suite's tests that fail are recorded in
  `bank/kills.csv` (`id,test`, one line per mutant and failing test, sorted), and `killers` in
  `bank/mutants.csv` is the SHA-256 of that list. Each suite must pass on the original code.
  Source: §8, "Floor: what the kept tests already kill"; "Reference: the kept tests plus the
  reference tests"; Engineering (exit code, outcomes, the layout).
- R5. `scripts/strip_asserts.py` writes the calling suite to `bank/calling/` from `reference/`:
  each `assert` and `self.assert…` becomes the evaluation of its expressions; a test expecting an
  exception is dropped; other checks (`raise AssertionError`, `pytest.fail`) stay and are
  reported; `data/` is copied. It transforms any test file the same way, for `score.py`; a file it
  cannot transform is reported, not written.
  Source: §8, "The calling suite is the reference tests with every assertion removed (a test that
  expects an exception is dropped)"; "Scoring without assertions".
- R6. Cleaning, in order:
  1. timed out with any suite: listed for the author, who confirms it in `bank/review.csv`
     (fate `timeout`), or runs `--measure` again if the machine was at fault; confirmed, it is out
     and reported apart (D4);
  2. not killed by the reference: listed for the author; in `bank/review.csv` with fate
     `equivalent` and a reason, it is out; otherwise it stays;
  3. killed by calling and not by kept: out, counted in the calling of its rule;
  4. among the mutants left, those killed by exactly the same tests of the reference suite (kept and
     reference tests) form a class; classes of two or more are redundant (D3).
  Source: §8, "The bank. Before the pilot, the mutants are cleaned".
- R7. After cleaning, per rule and overall: mutants, floor (killed by kept), reference and calling;
  and mutants, floor and reference with one mutant per class. Stop if kept+calling kills other than
  the floor.
  Source: §8, "On the frozen bank, the kept tests with the calling suite kill exactly the floor".
- R8. After cleaning: stop, "nothing runs", if reference − floor < 5 overall. A rule enters the
  breadth count with ≥ 8 mutants and reference − floor ≥ 5; otherwise it is reported apart.
  Source: §8, "Separation"; "A rule with fewer than 8 mutants after cleaning".
- R9. Two passes. `--measure` writes `bank/mutants.csv` with every mutant's outcomes, `bank/kills.csv`,
  and
  `bank/timings.json` (not hashed) with the slowest run of each suite; it lists what the author
  reviews. `--freeze` reads `bank/review.csv`, stops if a timed-out mutant is not in it, rewrites
  `bank/mutants.csv` with each final fate, reason and class, writes `bank/bank.json`, and prints the
  nine hashes of section 3. Mutant id: `<line>:<operator>:<occurrence>`. The hashed outputs are
  sorted and reproducible. Source: Engineering.
- R10. `bank/bank.json` records the scripts' commit, the versions (with cosmic-ray's parser,
  parso), the input hashes, the ids of the mutants in the bank, and the counts of R7–R8.
  Source: Engineering.

## 3. Outputs

| Row of `FIXED.md`, "Before the pilot" | Files |
|---|---|
| The configuration of cosmic-ray | `bank/cosmic-ray.toml` |
| The cleaning of the bank | `bank/mutants.csv`, `bank/review.csv` (`id,fate,reason`) |
| The calling suite, and the script that removes the assertions | `bank/calling/`, `scripts/strip_asserts.py` |
| The assignment of lines to rules | `bank/rules.csv` (`first,last,rule`) |
| The frozen bank | `bank/bank.json`, `bank/kills.csv` |
| The evaluator's configuration of pytest | `bank/pytest.ini` |

On any failure the script stops, names it and writes nothing (it writes to a temporary folder).
Before the pilot a corrected output replaces its hash in `FIXED.md`; after, a change is a deviation
(§13: "A change to an item after its moment is a deviation").

## 4. Invariants

- I1. Every mutant lies on a line of `bank/rules.csv`.
- I2. Each mutant has one fate: bank, timeout, equivalent or calling.
- I3. floor ≤ reference ≤ mutants, per rule and overall.

## 5. Verification

1. The mutants per rule before cleaning are D1's (R1).
2. `build_bank.py` refuses a changed `case/` or `reference/`, another cosmic-ray, Python or pytest,
   and an uncommitted script, and then writes nothing (R2).
3. `strip_asserts.py` on written cases: bare and messaged `assert`, in a helper and a class,
   `self.assertEqual`/`assertTrue`, `pytest.raises` and `assertRaises` (dropped), `raise
   AssertionError` and `pytest.fail` (reported), parametrize kept, an unparsable file. Each output
   parses (R5).
4. The calling suite collects exactly the test ids of `reference/test_syllables.py`, none from
   `reference/test_parameters.py`, holds no `assert`, and passes on the original code (R5).
5. With `bank/pytest.ini`: a `conftest.py` is not loaded; same-named files in `tests/`,
   `reference/` and `calling/` all collect, each reading its own `data/` (R3, R4).
6. Cleaning and counts on written tables: each step of R6, a timed-out mutant not in
   `review.csv` (stop), the classes, the edges of R8 (4/5 apart, 7/8 mutants), the stop of R7, and a
   suite stopped at the limit (R6–R8).
7. Two runs give the same hashed bytes (R9).
8. The real bank: I1–I3 hold, `bank.json` lists exactly the mutants whose fate is bank (R10), and
   `bank/kills.csv` gives each mutant the failing ids whose SHA-256 is its `killers` (R4).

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
Left out: 89 and 140 (annotations; they break the import), 18 and 184 (the cache), 169 (syllables)
and 175 (it picks the stresses out of `_analyze`; no docstring rule, and both its mutants break
every stress call).

**D2 · Operators.** All of cosmic-ray 8.9.0.

**D3 · Redundant.** Same killing tests of the reference suite. Kept, counted apart: the human tests
may not tell apart what an agent's test does, and removal would shrink the small rules.

**D4 · Timeouts.** 30 s; the reference takes 0.5 s. No mutated line can hang (the two `while` loops,
220 and 329, are syllable code), so a timeout points to the machine: the author reviews each one
before it leaves the bank, and the slowest runs are recorded. The scoring's limit belongs to
`score.py`.

**D5 · Equivalent** (6 December 2026). A mutant is equivalent when it gives the original's result,
failures included, for every input of the types the functions take (text, lists of text), public or
private. A difference that only an object built for it shows does not count. When in doubt, it stays.
