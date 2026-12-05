# Fixed after the freeze

What the protocol fixes after its freeze, and when (`protocol/PROTOCOL.md`, section 13, "What is
fixed, and when"). Each item is written here with its SHA-256 and the commit that added it, in a
commit made before its moment. A change to an item after its moment is a deviation, written in
`DEVIATIONS.md`.

**The hash.** For a file, the SHA-256 of its bytes. For a folder, the SHA-256 of its manifest: one
line per file, `<sha256>  <path>`, the path relative to the folder, sorted by path, as
`shasum -a 256` prints it.

**At the freeze** nothing is written here: what is fixed then is the frozen commit itself, with its
DOI.

## Before the pilot

| Item | File or folder | SHA-256 | Commit |
|---|---|---|---|
| The code under test, as prepared (section 3) | | | |
| The script that splits the human tests | | | |
| The kept tests and the reference tests it produces | | | |
| `tests/conftest.py` of the case | | | |
| The rule lines (section 2) | | | |
| The permission lists and the settings of the sandbox (section 2) | | | |
| The configuration of cosmic-ray, with its operators (section 8) | | | |
| The cleaning of the bank: each mutant removed and its reason, the equivalent ones | | | |
| The calling suite, and the script that removes the assertions, for it and for each run's tests (section 8) | | | |
| The assignment of lines to rules | | | |
| The frozen bank, with the floor, the reference and the calling of each rule | | | |
| The evaluator's configuration of pytest, for the collection and the scoring | | | |
| The versions of Python and of pytest that the runs and the scoring use | `versions.txt`: `python==3.11.6`, `pytest==9.1.1` | `37dcb928d80b5ac6ea0dfec2822a24170ce4d74f3de91e815fa72617a8029463` | `1622ecb` |

## Before the first row of `protocol/schedule.csv` runs

| Item | File or folder | SHA-256 | Commit |
|---|---|---|---|
| The harness | | | |
| The limits per run: turns, time, the wait after the session (section 4) | | | |
| The code of the analysis, checked against the published results (section 9) | | | |

**What the pilot corrected** (section 11), each correction with its reason:

| Correction | Reason | Commit |
|---|---|---|
