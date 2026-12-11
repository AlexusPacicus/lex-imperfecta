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
| The code under test, as prepared (section 3) | `case/silabas/` | `0ff54163087257aa213c5216db3565d1670f67ed075af53682239c9192e6c752` | `1d40c9b` |
| | `case/LICENSE` | `82070c5582e8707e2bf0c0ff66274ece30b78653a9fba4bffa25ab0253be4430` | `1d40c9b` |
| | `case/NOTICE` | `aa01d55b213103450af5095e02f6ada3c84c2f63328d5e756eb8a00b3271fb6e` | `1d40c9b` |
| | `case/pyproject.toml` | `0f792d73d83e29f0fb703a46db10647879b1415b0de84941d5c746117996609f` | `1d40c9b` |
| The script that splits the human tests | `scripts/split_tests.py` | `7b8eebf3ee05eb72ff4f2487d55a27f1e02dd3fac41b4d8e6367a6578ef6b042` | `bab1e9a` |
| The kept tests and the reference tests it produces | `case/tests/test_syllables.py` | `5b26246125fc23f53abde39ac0e9921a634e3054aad39ad9d6672cc6e7a3a623` | `1d40c9b` |
| | `case/tests/test_parameters.py` | `0cd336b5472b1d019cd6a0ae0e057f20d0eb3f8aaf8af130a464daeb57eeaf3e` | `1d40c9b` |
| | `case/tests/data/` | `8625bed904ef02ef49c9df9d74156639d0ca294851ea28cc19eb600a58b5f490` | `1d40c9b` |
| | `reference/` | `e80d875ff8ca0ba01021cd14166803920cccb0addb59ae5d3ab3952d1235a941` | `1d40c9b` |
| `tests/conftest.py` of the case | `case/tests/conftest.py` | `b325305e7ed79dcd58501cbb85fd83384a7e1da6ca0ae511c88599f2c33af34e` | `1d40c9b` |
| The rule lines (section 2) | `conditions/` | `e15c8ceace59f32a26ed6d73847b2b9bff6866dad4b7aef00f420553665bad1c` | `7a28650` |
| The permission lists and the settings of the sandbox (section 2) | `conditions/`, the same folder | `e15c8ceace59f32a26ed6d73847b2b9bff6866dad4b7aef00f420553665bad1c` | `7a28650` |
| The configuration of cosmic-ray, with its operators (section 8) | `bank/cosmic-ray.toml` | `6e8f06c26924c62b9877dd5e5b617abfc61b1c4b26ebac3b78a2913d035aed16` | `c922af1` |
| The cleaning of the bank: each mutant removed and its reason, the equivalent ones | `bank/mutants.csv` | `4e24cfcdb0dfdb501e54b16162997a9cf9cfb56660057ab225efabb6e17063d1` | `c5f3222` |
| | `bank/review.csv` | `3bd36e92e327bca567c3d87448640ab5873c3fc4ef2b5ea505e90b123ad495dd` | `c5f3222` |
| The calling suite, and the script that removes the assertions, for it and for each run's tests (section 8) | `bank/calling/` | `0ab9a93061bd0a2f31beb9f90795a00d030b53e3f516e243a82a3e6c77f42990` | `c922af1` |
| | `scripts/strip_asserts.py` | `0fcdeceebfd7c303786247252bc9e4ed6ece89cf36d72af6a12645e01f52b40b` | `c922af1` |
| The assignment of lines to rules | `bank/rules.csv` | `29b5af8616dd74f80c282db29c7f97fdf2c7ed6b5f9c12d54ae6a6a21903ba13` | `c922af1` |
| The frozen bank, with the floor, the reference and the calling of each rule | `bank/bank.json` | `59fc8d8dc72d2de27539b85f80774d24714a29d8a0515e6c3fd6be201f49c642` | `f5472f7` |
| | `bank/kills.csv` | `ecba39ebf0fa6b7018d402aaddff94ffad2ff48baa574cb639ee0e82976d0f23` | `f5472f7` |
| The evaluator's configuration of pytest, for the collection and the scoring | `bank/pytest.ini` | `725f007877ae2375a3d0d481cc6c1f9389f4664ef02b87c93853e9df6c63be7e` | `c922af1` |
| The versions of Python and of pytest that the runs and the scoring use | `versions.txt`: `python==3.11.6`, `pytest==9.1.1` | `37dcb928d80b5ac6ea0dfec2822a24170ce4d74f3de91e815fa72617a8029463` | `1622ecb` |

## Before the first row of `protocol/schedule.csv` runs

| Item | File or folder | SHA-256 | Commit |
|---|---|---|---|
| The harness | `harness/harness.py` | `a3e1c0d8cdccfc0ee3a7146dab42dbc4fe315e1ce94f7e7866e26cbee7c09c29` | `dfe06be` |
| | `harness/es_filter.py` | `649b5675bdb1f2f220075763fa5b73a105fa99f643e220852d590c5274d45eeb` | `abaf02a` |
| | `harness/prompt.txt` | `5d3cf2b4a940d111d5e0a724c085411031051ddf04189eba2752c87bc6dcef68` | `abaf02a` |
| | `harness/contexts/` | `4b637a299f38de5ecf8442f70b63b1539906e41f30e19060af8c180046abb665` | `4f39270` |
| The limits per run: turns, time, the wait after the session (section 4) | `harness/limits.json` | `c26bffc8bf7f02a795eb0d0789a9e87c76d181f81ae5025ef211b395990363c6` | `62ad16b` |
| The code of the analysis, checked against the published results (section 9) | `analysis/matrix.py` | `fea96fd7b7f211b6b3b8d8dc2e2a0a91d4d1cb90d1920f5c5459cf332800b727` | `005d8f9` |

**What the pilot corrected** (section 11), each correction with its reason:

| Correction | Reason | Commit |
|---|---|---|
| The limits per run: 100 turns and 1,200 seconds, from 200 and 2,700; `settle_seconds` stays 5 | The pilot measured with generous limits (D3 of `specs/harness.md`). The most a run used was 21 turns and 118 seconds, so the final limits cut no ordinary run and stop a runaway one. No process outlived the wait (`pilot/REPORT.md`, checks 12 and 13) | `62ad16b` |
| `score.py` reads the output tokens from the client's record of the session, not from the stream's `assistant` events. The definition is unchanged | In the stream each response carries its count at its start: 612 against 2,859 in B-md. The record's sum equals the final result's in all four runs, as the check of `definitions.md`, "Output tokens", asks (`pilot/REPORT.md`, "Found") | `62ad16b` |

Nothing else was corrected: the harness, the isolation and the permission mode ran as committed, and
checks 1–11 of `pilot/REPORT.md` hold.
