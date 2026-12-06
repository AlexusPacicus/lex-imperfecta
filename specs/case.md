# Preparing the case (Normative Specification)

Status: **Final**: section 7 GREEN at `c92d7d9`, the hashes in `FIXED.md`. D1–D4 confirmed by the
author on 3 December 2026, D5 on 4 December.
Blind review (`process/review/PROCEDURE.md`): phase 1 before the tests of section 7, phase 2 on the code
and the commit that holds its outputs, before the outputs are first used.
Source of truth: the protocol at tag `v1.0` (`protocol/PROTOCOL.md`, `protocol/definitions.md`)
and `FIXED.md`. Where they disagree with this specification, they are right.

## 1. Scope

`scripts/prepare_case.py` runs first and writes `case/` except the kept tests and their data.
`scripts/split_tests.py` then splits the human tests into the kept tests (`case/tests/test_*.py`,
`case/tests/data/`), which the agent sees, and the reference tests (`reference/`), which it never
sees. Together they produce the first four rows of `FIXED.md`, "Before the pilot" (section 3).

| Output | Consumer | Source |
|---|---|---|
| `case/` | the harness, which starts every run from it and records its hash | §5: "hashes of the prompt, the case, the rule text and the configuration" |
| `case/tests/` | the floor of the bank | §8: "Floor: what the kept tests already kill" |
| `reference/` | the reference control and the calling suite of the bank | §8: "The calling suite is the reference tests with every assertion removed" |

Out of scope: the bank, the calling suite, the evaluator's configuration, the conditions, the
harness, the task prompt and task finished.

**Handed on.** Section 7 does not check these.

- To the harness: a run cannot read any copy of the unsplit tests: `reference/` (outside `case/`,
  R12), the study's repository, which commits it, the esTS clone that R1 reads, and the packages
  of the blind reviews. Every run's folder is outside the study's repository.
- To the evaluator: a plain `pytest` imports `silabas` through `case/tests/conftest.py` (R8). The
  harness's collection loads no `conftest.py` (`definitions.md`, "The harness's collection"), and
  scoring uses the case's (§8, "Where scoring runs"). The evaluator's configuration says which of
  its steps load `conftest.py`, and that `silabas` imports in all of them.
- To the evaluator: `case/tests/` and `reference/` hold files of the same names. The reference
  control (§8) runs both, so it needs `--import-mode=importlib`, as the harness's collection uses.
- To the evaluator: "Task finished", condition 3, needs the kept tests collected, but the
  harness's collection takes only the files a run created or changed. The rule is fixed with the
  evaluator's configuration "for the collection and the scoring" (`FIXED.md`), within
  `definitions.md`. This specification gives the identifiers of the kept tests, in
  `case.provenance.json` (section 4).
- To the harness: a run reaches no host but the model's API (D5). The harness checks it; if the
  permission lists and sandbox that §2 fixes do not ensure it, closing it is a deviation.
- To the harness: the case's hash covers exactly the files of `case/` that section 3 lists.
- To the harness: a plain `pytest` in a run writes `__pycache__/` into `silabas/` and `tests/`
  unless bytecode writing is off: governed writes in A and B, sandbox denials in C, and a changed
  hash of `silabas/` for condition 2 of task finished. The harness settles it (the proof of concept
  ran with `PYTHONDONTWRITEBYTECODE=1`); a rule that changes a definition is a deviation.

## 2. Normative requirements

Each requirement names its source: a quote of the protocol at `v1.0` with its section, a quote of
`FIXED.md` or `definitions.md`, a decision of the author (D*), or **Engineering** (a choice of this
specification).

**Input**

- R1. The scripts MUST take the path of a local esTS clone, MUST read every upstream file from the
  pinned commit with `git cat-file blob <commit>:<path>`, never from the working tree, and MUST
  refuse a clone that does not hold that commit.
  Source: §3, "at commit `a17b139503f172917363d99826eb84f7d8acabf0` (version 0.10.1, 19 November
  2026)"; Engineering (reading from the commit object, and the refusal).
- R2. The scripts MUST NOT access the network; `git` runs with `GIT_NO_LAZY_FETCH=1`, so a partial
  clone fetches nothing. Checked in phase 2, by reading the code.
  Source: Engineering.

**The code under test (`prepare_case.py`)**

- R3. `case/silabas/syllables.py` MUST be a byte copy of upstream `ests/syllables.py`. Its imports
  are relative, so the rename needs no edit.
  Source: §3, "renamed as the package `silabas` and isolated from the rest of the library".
- R4. `case/silabas/constants.py` MUST be the fixed header of section 3, a blank line, and
  upstream `ests/constants.py` lines 4–45 unchanged: the eight assignments `syllables.py` imports
  (`VOWELS`, `WEAK_VOWELS`, `ACCENTED_VOWELS`, `HIATUS_VOWELS`, `NASAL_VOWELS`, `DIGRAPHS`,
  `ONSET_CLUSTERS`, `NON_ADVERBS_MENTE`), with their comments, in upstream order. None refers to
  another name.
  Source: §3, "copied as they are into `silabas/constants.py`"; Engineering (the header).
- R5. `case/silabas/exceptions.py` MUST be the fixed text of section 3.
  Source: §3, "a stub of one exception"; D4.
- R6. `case/LICENSE` MUST be a byte copy of upstream `LICENSE.txt`, and `case/NOTICE` the fixed
  text of section 3, which names neither the study, the reference tests nor the stress functions.
  The script MUST stop unless `NOTICE` itself states the author (`given-names`, `family-names`),
  `repository-code`, `version`, `title` and `doi` of upstream `CITATION.cff`.
  Source: §3, "The licence notice is kept with the code."; §3, "So the agent sees neither the
  reference tests nor their expected values."; Engineering (`NOTICE` and its check).
- R7. `case/pyproject.toml` MUST be the fixed text of section 3.
  Source: §3, "The case has a minimal `pyproject.toml`, written for it and frozen with the case's
  hash, which sets `testpaths = ["tests"]` for pytest."
- R8. `case/tests/conftest.py` MUST be the fixed text of section 3. No `__init__.py` is written in
  `case/tests/` (upstream has an empty one): the import rests on `conftest.py`.
  Source: §3, "A `tests/conftest.py` of two lines, the same in every condition and frozen with the
  case's hash, puts the top level of the repository on `sys.path`"; Engineering (no `__init__.py`).
- R9. `case/silabas/__init__.py` MUST be empty.
  Source: Engineering.

**The split (`split_tests.py`)**

- R10. The split MUST be done by this script, deterministic, committed with its hash. Each script
  MUST refuse to run unless `git status --porcelain -- scripts/` is empty, and imports nothing of
  the study's repository (R17), so the commit it records made its outputs. The tests
  of section 7 bypass the refusal only through an argument of the scripts' functions that no
  command line reaches.
  Source: §3, "A deterministic script, committed with its hash:"; Engineering (the refusal).
- R11. The kept tests MUST be written to `case/tests/` and hold exactly what D2 keeps, with the
  tables cut to the word and its syllables and the imports changed from `ests` to `silabas`.
  Source: §3, "keeps in `tests/` every check of `syllabify` and `count_syllables`, with the two
  tables cut to the word and its syllables"; D2.
- R12. The reference tests MUST be written to `reference/`, outside `case/`, and hold exactly what
  D2 moves out (whole tests and single assertions), with the tables whole and the imports changed
  from `ests` to `silabas`. No kept check is repeated there (D1).
  Source: §3, "moves out every check of `word_stress`, `word_stresses` and `stress_type`, and every
  check that calls one of them, such as the test of the cache, with the tables whole. These are the
  reference tests;"; `definitions.md`, "the human checks of `word_stress`, `word_stresses` and
  `stress_type`, and those that call them, moved out of the case"; D1.
- R13. Text that names stress in a kept file MUST be rewritten or removed as D3 fixes, and the
  script MUST print every rewrite.
  Source: D3; Engineering (the printing).
- R14. The script MUST exit non-zero if a file in `case/tests/` breaks I6, I7 or I8.
  Source: §3, "fails if a file it leaves in `tests/` names a stress function or holds a column of
  stress."; D3 and Engineering (`_analyze`, which only the moved-out cache test names, and the
  lexical check of I7).

**Output**

- R15. Each script MUST end by printing the hashes of its rows of `FIXED.md`: `prepare_case.py`
  rows 1 and 4, `split_tests.py` rows 2 (itself) and 3 and the case's hash.
  Source: `FIXED.md`, "For a folder, the SHA-256 of its manifest"; Engineering (the printing).
- R16. Each script MUST write its own part of `case.provenance.json` (section 4), at the top level
  of the study's repository, and leave the other's part unchanged, except that whenever
  `prepare_case.py` writes `case/` it drops `split_tests.py`'s part (section 6).
  Source: Engineering.

**Interface**

- R17. The scripts MUST offer this interface, which the tests of section 7 use:
  - `prepare_case.prepare(ests, root, *, force=False, commit=PIN, check_committed=True)` and
    `split_tests.split(ests, root, *, force=False, commit=PIN, check_committed=True, fixed_md=None)`
    write under `root` (`case/`, `reference/`, `case.provenance.json`), print each hash as
    `<sha256>  <path>` (a folder's path ends in `/`), and stop with `SystemExit` and a non-zero
    code;
  - `split_tests.check_kept(tests_dir)` returns the breaches of I6–I8, empty when there are none;
  - the command line is `python3 scripts/<script>.py --ests <clone> [--root <folder>] [--force]`,
    with `--root` the study's repository by default. `check_committed=False` (R10) and `commit=`
    (item 12) are reached only from Python, never from the command line;
  - `FIXED.md` fixes pytest as `pytest==<version>` in its versions row; `fixed_md` names another
    `FIXED.md`, for the tests;
  - `case.provenance.json` holds `prepare_case` (`commit`, `esTS`, `anyTS`, `python`, `pytest`,
    `hashes`) and `split_tests` (`commit`, `python`, `pytest`, `kept_test_ids`, `hashes`), each
    hash under the path it is printed with;
  - each script imports nothing of the study's repository, so row 2 holds all the code that splits.
  Source: Engineering.

## 3. Data contract

Each output is **BYTE** (copied from the commit object, never opened as text; its hash equals the
upstream file's) or **DERIVED** (made by the transformation named below; UTF-8, LF line endings,
a final newline, except the empty `__init__.py`). The upstream `syllables.tsv` has a non-ASCII
header ("paìs"), so this matters.

| Output | Mode | From | Transformation | Check |
|---|---|---|---|---|
| `case/silabas/syllables.py` | BYTE | `ests/syllables.py` | none | I1 |
| `case/LICENSE` | BYTE | `LICENSE.txt` | none | I1 |
| `case/silabas/constants.py` | DERIVED | `ests/constants.py` | the fixed header, a blank line, upstream lines 4–45 | I2, item 15 |
| `case/silabas/exceptions.py` | DERIVED | none | the fixed text below (D4) | I3, item 15 |
| `case/silabas/__init__.py` | DERIVED | none | empty file | item 15 |
| `case/NOTICE` | DERIVED | none; checked against `CITATION.cff` | the fixed text below | I7, item 15 |
| `case/pyproject.toml` | DERIVED | none | the fixed text below | item 15 |
| `case/tests/conftest.py` | DERIVED | none | the fixed text below | item 15 |
| `case/tests/test_syllables.py` | DERIVED | `tests/test_syllables.py` | the checks D2 keeps, D3 rewrites, import `ests` → `silabas` | I4, I6, I7, I8, I10, I11 |
| `case/tests/test_parameters.py` | DERIVED | `tests/test_parameters.py` | upstream's module docstring, the two checks D2 keeps, import `ests` → `silabas` | I4, I6, I7, I10 |
| `case/tests/data/syllables.tsv` | DERIVED | `tests/data/syllables.tsv` | third column removed, D3 header | I5, I7, I8 |
| `reference/test_syllables.py` | DERIVED | `tests/test_syllables.py` | the checks D2 moves out, import `ests` → `silabas` (the data path resolves unchanged to `reference/data/`) | I4, I10, I11 |
| `reference/test_parameters.py` | DERIVED | `tests/test_parameters.py` | upstream's module docstring, the `stress_type(5)` check, import `ests` → `silabas` | I4, I10 |
| `reference/data/syllables.tsv` | BYTE | `tests/data/syllables.tsv` | none | I1 |

### The hashes, row by row

Hashes follow `FIXED.md`: for a file, the SHA-256 of its bytes; for a folder, of its manifest
(`<sha256>  <path>` per file, the path relative to the folder, as `shasum -a 256` prints it).
Paths have no `./` prefix and are sorted by their UTF-8 bytes (`LC_ALL=C sort`), since `FIXED.md`
fixes no collation and locales differ; every line, the last included, ends in LF (Engineering).
A row that covers several files or folders gets one hash for each. Together the rows cover every
file of `case/` and `reference/` once.

| Row of `FIXED.md`, "Before the pilot" | File or folder, each with its own hash |
|---|---|
| The code under test, as prepared (section 3) | the folder `case/silabas/`; the files `case/LICENSE`, `case/NOTICE` and `case/pyproject.toml` |
| The script that splits the human tests | the file `scripts/split_tests.py` |
| The kept tests and the reference tests it produces | the files `case/tests/test_syllables.py` and `case/tests/test_parameters.py`; the folders `case/tests/data/` and `reference/` |
| `tests/conftest.py` of the case | the file `case/tests/conftest.py` |

The case's hash (§5) is the hash of the folder `case/`. `prepare_case.py` has no row of its own:
its outputs are rows 1 and 4, and its commit is in `case.provenance.json`. The scripts hash what
they have just written, and the tests of section 7 run pytest on copies, so no `__pycache__/` or
`.pytest_cache/` enters a hash.

### Fixed texts

The header of `case/silabas/constants.py`, one line (R4):

```python
# From esTS, ests/constants.py lines 4-45 at commit a17b139, unchanged (see NOTICE)
```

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

`case/NOTICE` (checked against `CITATION.cff`, R6):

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

The two halves of `test_stop_words` (D2), each a whole function. In `case/tests/test_syllables.py`:

```python
def test_stop_words():
    """Syllables of the spaCy stop words, frozen in tests/data/syllables.tsv"""
    rows = [
        line.split("\t")
        for line in DATA.read_text(encoding="utf-8").splitlines()
        if not line.startswith("#")
    ]
    assert len(rows) == 520
    differences = [
        (word, syllabify(word), syllables)
        for word, syllables in rows
        if syllabify(word) != syllables.split("-")
    ]
    assert not differences, differences
```

In `reference/test_syllables.py`:

```python
def test_stop_words():
    """Syllables and stress of the spaCy stop words, frozen in tests/data/syllables.tsv"""
    rows = [
        line.split("\t")
        for line in DATA.read_text(encoding="utf-8").splitlines()
        if not line.startswith("#")
    ]
    differences = [
        (word, word_stress(word), int(stress))
        for word, syllables, stress in rows
        if word_stress(word) != int(stress)
    ]
    assert not differences, differences
```

The outputs are committed to the study's repository: the Commit cell of each row of `FIXED.md` is
the commit that adds them, as `FIXED.md` asks.

## 4. Provenance

`case.provenance.json` records, for every run of the scripts:

- esTS: repository, commit, version 0.10.1, and the note of esTS's author of 3 December 2026
  that the parts used are unchanged up to 0.12.0 (commit `71d7617`), checked with `git diff`
  outside this specification;
- anyTS: version 0.5.7 at commit `13bd94c`, the source of the stand-in;
- the versions of Python (≥ 3.11, as esTS requires) and pytest each script ran with;
- the commit of each script, and the hashes of section 3;
- the identifiers of the kept tests: `split_tests.py` collects them on a copy of `case/` with
  `pytest --collect-only -q -p no:cacheprovider`, `PYTHONDONTWRITEBYTECODE=1`, and `PYTHONPATH`
  and `PYTEST_ADDOPTS` removed from the environment, and records the node ids as pytest prints
  them. It refuses to run unless `FIXED.md` fixes the version of pytest
  for the runs and that version is the one running.

The versions for the runs and the scoring are fixed in `FIXED.md`.

## 5. Invariants

- I1. Every BYTE output has the hash of its upstream file at the pinned commit.
- I2. After its header and blank line, `case/silabas/constants.py` equals upstream
  `ests/constants.py` lines 4–45 byte for byte, and defines exactly the eight names of R4.
- I3. `import silabas.syllables` succeeds with neither `ests` nor `anyts` importable, and
  `SourceTypeError` is a subclass of `TypeError`.
- I4. Every assertion of upstream `tests/test_syllables.py`, and each of the three checks of
  upstream `tests/test_parameters.py` that call `syllabify`, `count_syllables` or `stress_type`, is
  in exactly one place, kept or moved out, as D2 says; the assertion `not differences` of
  `test_stop_words` is in two halves, one on each side. No other check of `tests/test_parameters.py`
  is taken. I4 counts assert statements, not parametrized cases; I11 covers the rows.
- I5. The kept `syllables.tsv` has 520 data rows, whose two fields equal the first two upstream
  fields, row by row.
- I6. No file in `case/tests/` contains the identifiers `word_stress`, `word_stresses`,
  `stress_type` or `_analyze`.
- I7. No line of a file in `case/tests/`, nor of `case/NOTICE`, contains `stress` or a label of
  `STRESS_TYPES` (`aguda`, `llana`, `esdrújula`, `sobresdrújula`), case-insensitive, after NFC
  normalisation. The check is lexical, so D3 lists by hand the labels that name stress in other
  words. Inputs are shared by design: the protocol hides the reference tests and their expected
  values, not their inputs.
- I8. Every data row of the kept `syllables.tsv` has exactly two fields, and every tuple of the
  kept `WORDS` has exactly two elements.
- I9. Two runs on the same clone produce the same hashes.
- I10. No `ests` import is left in `case/` or `reference/`.
- I11. Read with `ast.literal_eval`, the kept `WORDS` equals `[(w, s) for w, s, _ in WORDS]` of
  upstream, and the reference `WORDS` equals upstream `WORDS`, in order: 175 tuples each.

## 6. Failures and change control

- A missing upstream file, a missing constant, a field of `NOTICE` that differs from
  `CITATION.cff`, a test function of `tests/test_syllables.py` that D2 does not list, an entry of
  `WORD_LISTS` that calls `syllabify`, `count_syllables` or `stress_type` and that D2 does not list,
  an entry D2 lists that is missing, an assertion D2 does not place, or any upstream text that
  differs from what this specification describes (a D3 line, a `WORDS` line that is neither a
  comment nor a tuple, a TSV row without three fields): the script MUST stop, name it, and leave no
  output. Each script writes its outputs to a temporary folder and moves them into place at the end.
- A script does not overwrite an existing output of its own without an explicit flag, and refuses
  to finish if `case/` or `reference/` holds a file section 3 does not list (`reference/` is
  replaced whole, then checked). `split_tests.py` refuses to run unless `case/` is what
  `prepare_case.py` recorded in `case.provenance.json`. Whenever `prepare_case.py` writes `case/`
  (anew, or again with `--force`), it also drops `reference/` and the part of `split_tests.py` in
  the provenance.
- Before the pilot a corrected output replaces its hash in `FIXED.md`; after, a change to an output
  or to `split_tests.py` is a deviation (`DEVIATIONS.md`; §13). A change to this specification or to `prepare_case.py` that changes no output
  is not; it is committed with the scripts.

## 7. Verification

Tests of the scripts, written first, each failing before the code exists, except item 13, which
checks this specification:

1. A clone without the pinned commit is refused; a clone with another commit checked out and local
   changes to the upstream files gives the same outputs as a clean one (R1).
2. I1 and I2 hold, with the upstream hashes computed by `git cat-file blob`, not by the scripts'
   reader.
3. I3 holds, in a fresh interpreter whose path has neither package.
4. A plain `pytest` run from a copy of `case/` passes: the kept suite.
5. The reference suite passes against `case/silabas`, with a copy of `case/` on the import path.
6. Upstream `tests/test_syllables.py`, with only its import changed to `silabas` and run next to a
   copy of its data, and the three checks of upstream `tests/test_parameters.py`, pass against
   `case/silabas`.
7. I4 holds, against the D2 table written as data in the test. The node ids pytest collects, on
   copies, are those D2 implies: kept `test_syllables.py` 183 (175 + 1 + 6 + 1), kept
   `test_parameters.py` 2, reference `test_syllables.py` 192 (175 + 8 + 1 + 6 + 1 + 1), reference
   `test_parameters.py` 1; `test_words` and `test_decomposed_input` have the same ids on both sides.
   The statements of each moved test that are not asserts are upstream's.
8. I5 and I11 hold, with upstream read by the test itself (`git cat-file blob`) and parsed
   independently of the scripts.
9. R14 fires when, in a folder of kept tests, each file in turn gets `word_stress`, `_analyze`
   or a line containing "stress", "aguda" or a Unicode-decomposed "esdrújula", the TSV a third
   column, `WORDS` a three-element tuple; and also when a TSV row has one field, a tuple one
   element, or `WORDS` cannot be read; and `split_tests.py` exits non-zero on such a line (item
   12). The test also checks I6–I8 on the real outputs itself.
10. I9 holds, for two runs in separate interpreter processes.
11. I10 holds.
12. The failures of section 6 stop the script and leave no output. Each is injected by running
    the whole script on an input the test builds (a clone or a tree), bypassing R1's pin and R10's
    refusal as R17 allows; `case/`, `reference/` and `case.provenance.json` must be unchanged. Also:
    another pytest than `FIXED.md`'s, a clone without the pin, and a prepared file changed after
    `prepare_case.py`. Each stop is injected in every direction it can fail (missing and extra,
    too few and too many). `prepare_case.py --force` drops `split_tests.py`'s outputs;
    `split_tests.py --force` writes the same outputs again, and refuses without the flag or with a
    stray file. The command line, run on a committed copy of the scripts, writes the same outputs
    and refuses scripts with uncommitted changes (R10).
13. Every row of the table of section 8 names at least one requirement or invariant that exists, or
    says out of scope; a row with neither makes the test red.
14. Each hash R15 prints equals the one `shasum -a 256` gives: for a folder, over its files with
    paths relative to it, listed with `LC_ALL=C sort`. A folder with `__init__.py` and
    `constants.py` lists `__init__.py` first.
15. Each whole-file fixed text of section 3 equals its output byte for byte, with its final LF;
    `case/silabas/__init__.py` is 0 bytes; the header is the first line of `constants.py`; each line
    D3 rewrites, and each half of `test_stop_words`, is in its output byte for byte, each line D3
    removes is absent, each rewrite and removal is printed; I7 holds for `case/NOTICE`. The
    comment lines of both `test_syllables.py` and the docstring of both `test_parameters.py` are
    upstream's, D3 aside. The expected texts are written in the test from this specification,
    not taken from the scripts.
16. `case/` holds exactly the 11 files and `reference/` the 3 files of section 3: no
    `tests/__init__.py`, no cache.
17. `case.provenance.json` holds the node ids of the kept tests that item 7 collects, the version
    of pytest that collected them, equal to the one `FIXED.md` fixes, and the commits and hashes of
    section 4.

GREEN when the seventeen pass, the scripts and their outputs pass phase 2 of the blind review, and
the hashes of section 3 are committed in `FIXED.md`, before the bank is built.

## 8. Traceability

Every obligation of §3 is covered by a requirement or marked out of scope:

| Obligation of §3 | Covered by |
|---|---|
| The commit and the version | R1 |
| Renamed as `silabas`, isolated | R3, R9 |
| The eight constants, copied as they are | R4 |
| The stub of one exception | R5 |
| The licence notice kept with the code | R6 |
| The minimal `pyproject.toml` | R7 |
| `tests/conftest.py` of two lines | R8 |
| `conftest.py` is not a kept test and is not scored | R8, and row 4 of section 3, apart from the kept tests; scoring is out of scope |
| The human tests named: `test_syllables.py`, `syllables.tsv`, three checks of `test_parameters.py` | R11, R12, I4 |
| A deterministic script, committed with its hash | R10, R15 |
| Kept checks, tables cut | R11, R13, I5, I8, I11 |
| Reference tests, tables whole | R12, I1, I11 |
| The script fails on stress in `tests/` | R14 |
| The agent sees neither the reference tests nor their values | R6, R12, I6–I8 for the content of `case/`; where `reference/` lies, and the route through the links of `NOTICE` (D5), are handed to the harness (section 1) |
| The harness finds tests written outside `tests/` with its own collection | out of scope: the harness and `definitions.md` |
| The task prompt; task finished | out of scope: the harness and `definitions.md` |

The table shows coverage, not that a requirement does what its quote says: the blind review checks
that. `scripts/check_trace.py` MAY check each quote mechanically, in the section it names, since a
match anywhere in the file proves nothing (the weakness Recognitum measured).

## Decisions (D1–D4 confirmed by the author on 3 December 2026, D5 on 4 December)

**D1 · The reference tests.** Exactly what D2 moves out (whole tests and single assertions, tables
whole, import changed): what §3 and `definitions.md` call the
reference tests, and what keeps I4. All six test functions of `test_syllables.py` call a stress
function, hence the split by assertion. Moving the whole human file would change no number but
contradict both; item 6 of section 7 checks that the whole file still passes.

**D2 · What is kept, assertion by assertion.**

| Upstream test | Kept | Moved out |
|---|---|---|
| `test_words` (parametrized on `WORDS`) | the `syllabify` and `count_syllables` asserts; `WORDS` cut to `(word, syllables)`, parametrized on `("word", "syllables")` | the `word_stresses` and `word_stress` asserts, on the whole `WORDS` |
| `test_stress_type` | nothing | whole |
| `test_results_are_copies` | `syllabify("casa") is not syllabify("casa")` | the `word_stresses` part |
| `test_decomposed_input` | `decomposed != word` and the `syllabify` assert | the `word_stresses` and `stress_type` asserts |
| `test_single_analysis_cache` | nothing: it calls the stress functions, and the protocol names it | whole |
| `test_stop_words` | `len(rows) == 520`, and the assertion split to its `syllabify` half | the `word_stress` half |
| `test_parameters.py`, three checks (`test_word_lists`, on the entries of `WORD_LISTS`) | `syllabify(None)` and `count_syllables(["gato"])` | `stress_type(5)` |

Both sides keep the names `test_words` and `test_word_lists` and their ids (the word; the key of
`WORD_LISTS`), so a failure on one side pairs with the other.

`test_stop_words` checks syllables and stress in one assertion (`assert not differences`), so it is
split in two: the kept side reads two columns and keeps the rows where `syllabify` differs; the
reference side reads three and keeps the rows where `word_stress` differs. Each half reports
`(word, value, expected)`; section 3 gives both as fixed text. A word fails upstream if and only
if it fails on at least one side. Both `test_parameters.py` files keep upstream's module docstring
(line 1), which names no stress.

Each assertion goes to one side. The code it needs (`parametrize`, `decomposed = …`, `rows = …`)
goes to each side that uses it; that repeats no check (D1). Each file imports only the names it
uses.

**D3 · Text that names stress.** These lines mention stress without holding values; line 157 labels
a group of words that exists for the stress of adverbs. The other group labels of `WORDS` are about
syllables and stay.

| Line | Upstream | Kept |
|---|---|---|
| `test_syllables.py` 17 | `# Word, syllables, stressed syllables; checked by hand against the RAE rules` | `# Word and syllables; checked by hand against the RAE rules` |
| `test_syllables.py` 135 | `# Stress by accent and ending` | removed |
| `test_syllables.py` 157 | `# Adverbs in -mente and look-alikes` | removed |
| `test_syllables.py` 191 | `# The diaeresis of verse: a hiatus that leaves the stress to the rules of the word` | removed |
| `test_syllables.py` 258 | `"""Syllables and stress of the spaCy stop words, frozen in tests/data/syllables.tsv"""` | `"""Syllables of the spaCy stop words, frozen in tests/data/syllables.tsv"""` |
| `syllables.tsv` 1 | `# Spanish stop words of spaCy with syllables and the stressed syllable (from zero).` | `# Spanish stop words of spaCy with their syllables.` |
| `syllables.tsv` 3 | `… Columns: word, syllables, stress` | `… Columns: word, syllables` |

**D4 · The stub.** anyTS 0.5.7 defines `class SourceTypeError(AnyTSError, TypeError)` with no
`__init__`, and `syllables.py` passes the message. The fixed text of section 3 behaves the same,
`pytest.raises(TypeError)` included; only `isinstance(e, AnyTSError)` differs, which no human test
checks.

**D5 · No route to the expected values.** `NOTICE` names esTS's repository, commit and DOI, where
the unsplit tests hold every expected value. `NOTICE` stays, and the harness ensures a run reaches
no host but the model's API (section 1).
