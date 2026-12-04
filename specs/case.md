# Preparing the case (Normative Specification)

Status: **Draft** until section 7 is GREEN. D1–D4 confirmed by the author on 3 December 2026.
Reviewed by: none yet. Phase 1 of the blind review (`review/PROCEDURE.md`) comes before the tests
of section 7 are written; phase 2, before the outputs are first used.
Source of truth: the study's protocol at tag `v1.0` (`protocol/PROTOCOL.md`,
`protocol/definitions.md`) and `FIXED.md`. Where this specification and the protocol disagree, the
protocol is right.

## 1. Scope

Governs two scripts and what they produce: `scripts/prepare_case.py` writes the code under test as
prepared; `scripts/split_tests.py` splits the human tests into the kept tests, which the agent sees,
and the reference tests, which it never sees. Together they produce the first four rows of
`FIXED.md`, "Before the pilot"; section 3 says what is hashed for each row.

Consumers of the outputs, each traced to the protocol:

| Output | Consumer | Source |
|---|---|---|
| `case/` | the harness, which starts every run from it and records its hash | §5: "hashes of the prompt, the case, the rule text and the configuration" |
| `case/tests/` | the floor of the bank | §8: "Floor: what the kept tests already kill" |
| `reference/` | the reference control and the calling suite of the bank | §8: "The calling suite is the reference tests with every assertion removed" |

Non-goals: the bank, the calling suite, the evaluator's configuration, the conditions, the harness,
the task prompt and the definition of task finished. Nothing here runs an agent.

**Handed to the harness.** That the agent sees neither the reference tests nor their values depends
on the content of `case/`, which this specification governs, and also on where `reference/` lies
relative to a run, which it does not. This specification puts `reference/` outside `case/` (R12).
The harness must keep every run's folder outside the study's repository, so that `reference/` is
neither inside nor above it, and must check that nothing a run can read leads to it. It is written
here so that the harness's specification takes it up; section 7 does not check it.

**Handed to the evaluator.** In a run, a plain `pytest` imports `silabas` through
`case/tests/conftest.py` (R8). The harness's collection loads no `conftest.py` and puts the top
level of the copy on the import path itself (`definitions.md`, "The harness's collection"), while
scoring takes the case's `conftest.py` as part of the evaluator's configuration (§8, "Where scoring
runs"). The evaluator's configuration must say which of its steps load `conftest.py` and which do
not, and that `silabas` imports in all of them. Section 7 does not check it.

**Left open by the protocol.** "Task finished", condition 3, asks that every kept test is still
collected, by its identifier, and passes (`definitions.md`). The harness's collection takes only
the files a run created or changed, and a run that finishes the task need not change the kept
tests, so no rule of the protocol collects them. The rule is fixed with the evaluator's
configuration of pytest "for the collection and the scoring" (`FIXED.md`, "Before the pilot"),
and must not contradict `definitions.md`: that is the planned fixing, and only a rule that
contradicted it would be a deviation. This specification provides what the rule needs: the
identifiers of the kept tests, as section 7, item 4 collects them.

## 2. Normative requirements

Each requirement names its source: a literal quote from the protocol at `v1.0` with its section, a
quote from `FIXED.md`, a decision of the author (D*), or **Engineering** (a choice of this
specification, not of the protocol). Quotes are checked as section 8 says.

**Input**

- R1. The scripts MUST take the path of a local esTS clone and MUST read every upstream file from
  the commit object `a17b139503f172917363d99826eb84f7d8acabf0` (`git show <commit>:<path>`), never
  from the working tree. They MUST refuse to run if the clone does not hold that commit. Local
  changes, or another commit checked out, cannot reach the outputs.
  Source: §3, "at commit `a17b139503f172917363d99826eb84f7d8acabf0` (version 0.10.1, 19 November
  2026)".
- R2. The scripts MUST NOT access the network.
  Source: Engineering (determinism).

**The code under test (`prepare_case.py`)**

- R3. `case/silabas/syllables.py` MUST be a byte copy of upstream `ests/syllables.py`; its imports
  are relative, so the rename needs no edit.
  Source: §3, "renamed as the package `silabas` and isolated from the rest of the library".
- R4. `case/silabas/constants.py` MUST hold a provenance header and then the eight assignments
  `syllables.py` imports, as source text equal to upstream, in upstream order: `VOWELS`,
  `WEAK_VOWELS`, `ACCENTED_VOWELS`, `HIATUS_VOWELS`, `NASAL_VOWELS`, `DIGRAPHS`, `ONSET_CLUSTERS`,
  `NON_ADVERBS_MENTE`. None of them refers to another name (`frozenset` is a built-in).
  Source: §3, "copied as they are into `silabas/constants.py`".
- R5. `case/silabas/exceptions.py` MUST be the fixed text of section 3 (D4).
  Source: §3, "a stub of one exception"; D4.
- R6. `case/LICENSE` MUST be a byte copy of upstream `LICENSE.txt`. `case/NOTICE` MUST be the fixed
  text of section 3. It states the repository, the pinned commit, version 0.10.1, what was taken,
  how it was isolated and how to cite it, and does not mention the study, the reference tests or the
  stress functions. The script MUST check that the name, repository, version, title and DOI in it
  equal those of upstream `CITATION.cff`, and stop if they do not.
  Source: §3, "The licence notice is kept with the code."; §3, "So the agent sees neither the
  reference tests nor their expected values."
- R7. `case/pyproject.toml` MUST be the fixed text of section 3.
  Source: §3, "The case has a minimal `pyproject.toml`, written for it and frozen with the case's
  hash, which sets `testpaths = ["tests"]` for pytest."
- R8. `case/tests/conftest.py` MUST be the fixed text of section 3: two lines that put the top level
  of the case on `sys.path`. No `__init__.py` is written in `case/tests/` (upstream has an empty
  one): the import of the package rests on `conftest.py`, as §3 says.
  Source: §3, "A `tests/conftest.py` of two lines, the same in every condition and frozen with the
  case's hash, puts the top level of the repository on `sys.path`".
- R9. `case/silabas/__init__.py` MUST be empty.
  Source: Engineering.

**The split (`split_tests.py`)**

- R10. The split MUST be done by this script, deterministic, committed with its hash.
  Source: §3, "A deterministic script, committed with its hash:".
- R11. The kept tests MUST be written to `case/tests/` and MUST hold exactly the checks the D2 table
  keeps, with the tables cut to the word and its syllables and the imports changed from `ests` to
  `silabas`.
  Source: §3, "keeps in `tests/` every check of `syllabify` and `count_syllables`, with the two
  tables cut to the word and its syllables"; D2.
- R12. The reference tests MUST be written to `reference/`, outside `case/`, and MUST hold exactly
  the checks the D2 table moves out, whole tests and single assertions, with the tables whole and
  the imports changed from `ests` to `silabas`. No kept check is repeated there (D1).
  Source: §3, "moves out every check of `word_stress`, `word_stresses` and `stress_type`, and every
  check that calls one of them, such as the test of the cache, with the tables whole. These are the
  reference tests;"; `definitions.md`, "the human checks of `word_stress`, `word_stresses` and
  `stress_type`, and those that call them, moved out of the case"; D1.
- R13. Text that names stress in a kept file MUST be rewritten or removed by the fixed table of D3,
  and the script MUST print every rewrite.
  Source: D3.
- R14. The script MUST exit non-zero if a file in `case/tests/` breaks I6, I7 or I8.
  Source: §3, "fails if a file it leaves in `tests/` names a stress function or holds a column of
  stress."

**Output**

- R15. Both scripts MUST end by printing the hashes of section 3, each with its row of `FIXED.md`.
  Source: `FIXED.md`, "For a folder, the SHA-256 of its manifest".
- R16. Both scripts MUST write `case.provenance.json` at the top level of the study's repository,
  outside `case/`, as section 4 defines.
  Source: Engineering.

## 3. Data contract

Every output file has one mode:

- **BYTE**: copied as bytes from the commit object, never opened as text. Its hash equals the hash
  of its upstream file.
- **DERIVED**: produced by a transformation this table names. Read and written as UTF-8, with LF
  line endings and a final newline. Its check is named.

| Output | Mode | From | Transformation | Check |
|---|---|---|---|---|
| `case/silabas/syllables.py` | BYTE | `ests/syllables.py` | none | I1 |
| `case/LICENSE` | BYTE | `LICENSE.txt` | none | I1 |
| `case/silabas/constants.py` | DERIVED | `ests/constants.py` | header + eight assignments as source text | I2 |
| `case/silabas/exceptions.py` | DERIVED | none | the fixed text below (D4) | I3 |
| `case/silabas/__init__.py` | DERIVED | none | empty file | I1 (hash of empty) |
| `case/NOTICE` | DERIVED | none; checked against `CITATION.cff` | the fixed text below | R6, I7 |
| `case/pyproject.toml` | DERIVED | none | the fixed text below | R7 |
| `case/tests/conftest.py` | DERIVED | none | the fixed text below | R8 |
| `case/tests/test_syllables.py` | DERIVED | `tests/test_syllables.py` | the checks D2 keeps, D3 rewrites, import `ests` → `silabas` | I4, I6, I7, I8, I10 |
| `case/tests/test_parameters.py` | DERIVED | `tests/test_parameters.py` | the two checks D2 keeps, import `ests` → `silabas` | I4, I6, I7, I10 |
| `case/tests/data/syllables.tsv` | DERIVED | `tests/data/syllables.tsv` | third column removed, D3 header | I5, I7, I8 |
| `reference/test_syllables.py` | DERIVED | `tests/test_syllables.py` | the checks D2 moves out, import `ests` → `silabas`, data path | I4, I10 |
| `reference/test_parameters.py` | DERIVED | `tests/test_parameters.py` | the `stress_type(5)` check, import `ests` → `silabas` | I4, I10 |
| `reference/data/syllables.tsv` | BYTE | `tests/data/syllables.tsv` | none | I1 |

The upstream `syllables.tsv` holds a non-ASCII character in its header ("paìs"), so the encoding
rules are not optional.

### The hashes, row by row

Every hash follows `FIXED.md`: for a file, the SHA-256 of its bytes; for a folder, the SHA-256 of
its manifest, one line per file, `<sha256>  <path>`, the path relative to that folder, as
`shasum -a 256` prints it. `FIXED.md` sorts by path without fixing the collation, and a locale's
order can differ from another's (`__init__.py` and `constants.py` swap places): here the paths are
sorted by their bytes in UTF-8, as `LC_ALL=C sort` sorts them (Engineering). A row that covers more
than one file or folder gets one hash for each, so that every hash is of a file or of a folder as
`FIXED.md` defines it. Together the rows cover every file of `case/` and `reference/` once.

| Row of `FIXED.md`, "Before the pilot" | File or folder, each with its own hash |
|---|---|
| The code under test, as prepared (section 3) | the folder `case/silabas/`; the files `case/LICENSE`, `case/NOTICE` and `case/pyproject.toml` |
| The script that splits the human tests | the file `scripts/split_tests.py` |
| The kept tests and the reference tests it produces | the files `case/tests/test_syllables.py` and `case/tests/test_parameters.py`; the folders `case/tests/data/` and `reference/` |
| `tests/conftest.py` of the case | the file `case/tests/conftest.py` |

The case's hash, which the harness records for each run (§5), is the hash of the folder `case/`.
`scripts/prepare_case.py` has no row of its own: its output is the first row, and its commit is in
`case.provenance.json`.

An output is what the scripts write, as committed. The scripts hash the folders they have just
written, before anything else touches them, and the tests of section 7 run pytest on copies, so
that no `__pycache__/` or `.pytest_cache/` enters a hash.

### Fixed texts

`case/silabas/exceptions.py` (D4):

```python
class SourceTypeError(TypeError):
    """Wrong type of the data source; stands in for SourceTypeError of anyTS 0.5.7"""
```

`case/pyproject.toml`:

```toml
[tool.pytest.ini_options]
testpaths = ["tests"]
```

`case/tests/conftest.py`:

```python
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
```

`case/silabas/__init__.py`: empty, zero bytes.

`case/NOTICE` (the name, repository, version, title and DOI are checked against `CITATION.cff`, R6):

```text
silabas is taken from esTS, by Sergey Shkarin, under the MIT licence (see LICENSE):
https://github.com/SergeyShk/esTS, commit a17b139503f172917363d99826eb84f7d8acabf0, version 0.10.1.

silabas/syllables.py is ests/syllables.py, unchanged. silabas/constants.py holds the eight
constants it imports from ests/constants.py, unchanged. SourceTypeError, which esTS takes from its
dependency anyTS, is replaced by a stand-in of the same name, in silabas/exceptions.py. The tests in
tests/ are adapted from those of esTS.

To cite esTS: Shkarin, S. (2026). esTS, a library for statistics extraction from texts in Spanish
(version 0.10.1). https://doi.org/10.5281/zenodo.22924655
```

## 4. Environment and provenance

`case.provenance.json` records, for every run of the scripts:

- esTS: repository, commit, version 0.10.1, and the note that the parts used are unchanged up to
  0.12.0 (commit `71d7617`), pointed out by its author on 3 December 2026;
- anyTS: version 0.5.7, the source of the stand-in;
- the versions of Python and pytest the scripts and their tests ran with (Python ≥ 3.11, as esTS
  requires; `syllables.py` uses `itertools.pairwise`);
- the commit of each script, and the hashes of section 3.

The versions for the runs and the scoring are fixed separately, in `FIXED.md`.

## 5. Invariants

- I1. Every BYTE output has the hash of its upstream file at the pinned commit.
- I2. `case/silabas/constants.py` defines exactly the eight names of R4, each with source text equal
  to upstream, in upstream order.
- I3. `import silabas.syllables` succeeds with neither `ests` nor `anyts` importable, and
  `SourceTypeError` is a subclass of `TypeError`.
- I4. Every assertion of upstream `tests/test_syllables.py`, and each of the three checks of
  upstream `tests/test_parameters.py` that call `syllabify`, `count_syllables` or `stress_type`, is
  in exactly one place: kept, or moved out (alone, or in a test moved out whole), as D2 says. No
  other check of `tests/test_parameters.py` is taken.
- I5. The kept `syllables.tsv` has 520 data rows, whose two fields equal the first two upstream
  fields, row by row.
- I6. No file in `case/tests/` contains the identifiers `word_stress`, `word_stresses`,
  `stress_type` or `_analyze`.
- I7. No line of a file in `case/tests/`, nor of `case/NOTICE`, contains `stress`, case-insensitive.
  The check is lexical: it cannot see a label that names a rule of stress in other words, which is
  why D3 lists such lines by hand. The words themselves are shared: the kept `WORDS` and
  `syllables.tsv` hold inputs that the reference also uses, by design. The protocol promises that
  the agent sees neither the reference tests nor their expected values, not that it sees none of
  their inputs.
- I8. Every row of the kept `syllables.tsv` has exactly two fields, and every tuple of the kept
  `WORDS` has exactly two elements.
- I9. Two runs on the same clone produce the same hashes.
- I10. No `ests` import is left in `case/` or `reference/`.

## 6. Failure behaviour and change control

- A missing upstream file, a missing name among the eight constants, a field of `NOTICE` that
  differs from `CITATION.cff`, a test function that D2 does not list, or an assertion that D2 does
  not place: the script MUST stop, name what is missing, and leave no output behind (it writes to a
  temporary folder and moves it into place only at the end).
- An existing `case/` or `reference/` is not overwritten without an explicit flag.
- Once the hashes are written in `FIXED.md`, any change to an output, or to `split_tests.py`, is a
  deviation, written in `DEVIATIONS.md`. A change to this specification or to `prepare_case.py`
  that changes no output is not a deviation; it is committed with the scripts.

## 7. Verification

Tests of the scripts, written first, each failing before the code exists:

1. A clone without the pinned commit is refused; a clone with another commit checked out and local
   changes to the upstream files produces the same outputs as a clean one (R1).
2. I1 and I2 hold.
3. I3 holds, in a fresh interpreter whose path has neither package.
4. A plain `pytest` run from a copy of `case/` passes: the kept suite.
5. The reference suite passes against `case/silabas`.
6. Upstream `tests/test_syllables.py`, with only its import changed to `silabas` and its data path,
   and the three checks of upstream `tests/test_parameters.py`, pass against `case/silabas`: the
   isolation changed no behaviour.
7. I4 holds, against the D2 table written as data in the test.
8. I5 holds.
9. R14 fires: a copy of `case/tests/` with `word_stress` added, with a third TSV column, or with a
   line containing "stress" makes the script exit non-zero.
10. I9 holds.
11. I10 holds.
12. The failures of section 6 stop the script and leave no output behind.
13. The obligation table of section 8 has no row left uncovered.
14. Each hash that R15 prints equals the one `shasum -a 256` gives: for a file, over its bytes; for
    a folder, over its files with paths relative to it, listed with `LC_ALL=C sort`. A folder that
    holds `__init__.py` and `constants.py` lists `__init__.py` first.

GREEN when the fourteen pass, the scripts and their outputs are reviewed blind (phase 2 of
`review/PROCEDURE.md`), and the hashes of section 3 are committed in `FIXED.md`, before the bank is
built.

## 8. Traceability

Every obligation of §3 is covered by at least one requirement or marked out of scope. This table is
part of the specification, and the blind review checks it with the `Source:` quotes:

| Obligation of §3 | Covered by |
|---|---|
| The commit and the version | R1 |
| Renamed as `silabas`, isolated | R3, R9 |
| The eight constants, copied as they are | R4 |
| The stub of one exception | R5 |
| The licence notice kept with the code | R6 |
| The minimal `pyproject.toml` | R7 |
| `tests/conftest.py` of two lines | R8 |
| The human tests named: `test_syllables.py`, `syllables.tsv`, three checks of `test_parameters.py` | R11, R12, I4 |
| A deterministic script, committed with its hash | R10, R15 |
| Kept checks, tables cut | R11, R13 |
| Reference tests, tables whole | R12 |
| The script fails on stress in `tests/` | R14 |
| The agent sees neither the reference tests nor their values | R6, R12, I6–I8 for the content of `case/`; where `reference/` lies relative to a run is handed to the harness (section 1) |
| The task prompt; task finished | out of scope: the harness and `definitions.md` |

A script, `scripts/check_trace.py`, MAY check the quotes mechanically: each quote is found **in the
section it names**, not anywhere in the file, in the file at tag `v1.0`, after collapsing whitespace
and removing Markdown emphasis. A lookup in the whole file is the weakness Recognitum measured: a
string found somewhere does not show it stands for the right thing. It is optional: the blind
review checks the same quotes, and two scripts do not need machinery of their own.

Limit: the table shows that nothing in §3 is left uncovered. It does not show that a requirement
implements its quote faithfully; that is the blind review's job.

## Decisions (confirmed by the author on 3 December 2026)

**D1 · The reference tests.** All six test functions of `test_syllables.py` call a stress function,
so most of them are split assertion by assertion (D2). Decision: the reference tests are exactly
what D2 moves out, whole tests and single assertions, with the tables whole and the import changed,
plus the check `stress_type(5)`. This is what §3 and `definitions.md` call the reference tests, and
it keeps I4 (one place per assertion). Writing the whole human file to `reference/` would change no
number, since the reference control is the kept tests plus the reference tests, and what its calling
suite would kill beyond the kept tests the floor already holds; but it would contradict both. That
the whole human file still passes against the prepared code is checked by item 6 of section 7.

**D2 · What is kept, assertion by assertion.**

| Upstream test | Kept | Moved out |
|---|---|---|
| `test_words` (parametrized on `WORDS`) | the `syllabify` and `count_syllables` asserts; `WORDS` cut to `(word, syllables)`, same ids | the `word_stresses` and `word_stress` asserts |
| `test_stress_type` | nothing | whole |
| `test_results_are_copies` | `syllabify("casa") is not syllabify("casa")` | the `word_stresses` part |
| `test_decomposed_input` | `decomposed != word` and the `syllabify` assert | the `word_stresses` and `stress_type` asserts |
| `test_single_analysis_cache` | nothing: it calls the stress functions, and the protocol names it | whole |
| `test_stop_words` | `len(rows) == 520` and the `syllabify` comparison | the `word_stress` comparison |
| `test_parameters.py`, three checks | `syllabify(None)` and `count_syllables(["gato"])` | `stress_type(5)` |

**D3 · Text that names stress or a rule of it.** Upstream `test_syllables.py` lines 17, 135, 157,
191 and 258, and `syllables.tsv` lines 1 and 3, mention stress without holding values. Line 157
("Adverbs in -mente and look-alikes") does not say "stress", but it labels a group of words that
exists for the stress of adverbs, not for their syllables. Decision, as a fixed table:

| Line | Upstream | Kept |
|---|---|---|
| `test_syllables.py` 17 | `# Word, syllables, stressed syllables; checked by hand against the RAE rules` | `# Word and syllables; checked by hand against the RAE rules` |
| `test_syllables.py` 135 | `# Stress by accent and ending` | removed |
| `test_syllables.py` 157 | `# Adverbs in -mente and look-alikes` | removed |
| `test_syllables.py` 191 | `# The diaeresis of verse: a hiatus that leaves the stress to the rules of the word` | removed |
| `test_syllables.py` 258 | `"""Syllables and stress of the spaCy stop words, frozen in tests/data/syllables.tsv"""` | `"""Syllables of the spaCy stop words, frozen in tests/data/syllables.tsv"""` |
| `syllables.tsv` 1 | `# Spanish stop words of spaCy with syllables and the stressed syllable (from zero).` | `# Spanish stop words of spaCy with their syllables.` |
| `syllables.tsv` 3 | `… Columns: word, syllables, stress` | `… Columns: word, syllables` |

The other group labels of `WORDS` (diphthongs, `h` between vowels, silent `u`, `y`, consonants
between vowels, compounds, no vowels) are about syllables and stay.

**D4 · The stub.** anyTS 0.5.7 defines `class SourceTypeError(AnyTSError, TypeError)`, with no
`__init__` of its own, and `syllables.py` passes the message itself. Decision: the fixed text of
section 3, `class SourceTypeError(TypeError)` with a docstring saying it stands in for anyTS's, so
that it behaves as in esTS, `pytest.raises(TypeError)` included. The only difference is
`isinstance(e, AnyTSError)`, which no human test checks.
