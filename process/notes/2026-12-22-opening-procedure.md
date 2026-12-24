# Opening the schedule's attempts: procedure

Approved by the author on 22 December 2026, with section 5's three decisions. The approval is not the permission to open, which
is STOP 0. Nothing here has been run on the schedule but `draw` (16 December 2026). It adds no rule:
the records named prevail. Each **STOP** needs the author's own words before the next step.

## 1. Who sees what

| | Author (reviewer) | Custodian (Claude, one session used for nothing else) |
|---|---|---|
| Works in | `lex-imperfecta-human-review/` | `lex-imperfecta-review-key/`, `lex-imperfecta-results/`, `lex-imperfecta-runs/` |
| Until lock 1 | pass 1's packages and form | everything; reports exit codes, counts and hashes only |
| Until lock 2 | also pass 2's packages and form | the same |
| After lock 2 | scoring evidence, labels, T2 | the same |

- The separation is procedural: one machine, one user. The custodian never helps to read a package.
- Command output goes to log files in the results root, never to the conversation.
- The practice of 22 December (`lex-imperfecta-practice/`) has its own roots, draw and key. No file of it enters a
  root above, and its values are never counted as agreement.

## 2. Versions

Checked at every STOP; any difference stops the procedure. Revised on 23 and 24 December 2026 (below). Interpreter `~/.venvs/actuarii/bin/python3`, 3.11.6; pytest
9.1.1; cosmic-ray 8.9.0.

| File | Last changed | SHA-256 |
|---|---|---|
| `protocol/schedule.csv` | `c2f5e23` | `357217ddbab9da8d1cea4a4e8de12c7d89a27bf12370180095d1cbcc235edbbd` |
| `protocol/margin.py` | `c9b9ee7` | `11e1738fe1c172841dc0fc93aef30ea99012cb13da988fae759f593e5406c6be` |
| `analysis/classify.py` | `1d01d63` | `0a40f84e7cbbec66f15069de7de7e5b4a99002d74c27456b45e17c43033c597f` |
| `analysis/score.py` | `fa2e9ef` | `b5551e72772cc83b98fe983eb031f2ae7cd728a4008c5cd5987de5db5cbcfb3c` |
| `analysis/review_packages.py` | `1e1164e` | `fb37a6a58884c52bf719d7b4e0f3b201d74b2ec153980ecfe80cb8ef6c42d0e8` |
| `analysis/extract.py` | `e21eec0` | `cb38b0705eda10a18302718671dc483f99a8d0b1ac18ef6a87958468ddd07e0c` |
| `analysis/matrix.py` (fixed, moment 3) | `005d8f9` | `fea96fd7b7f211b6b3b8d8dc2e2a0a91d4d1cb90d1920f5c5459cf332800b727` |
| `analysis/tables/` (16 files) | `59415cf` | `a23876e516af316169e3417b32aa9d116f85b1242ff16cd2ebdfa9f841eba865` (of the list `<sha256>  <path>`, sorted) |
| `process/viewer/viewer.py` | `e3d41fe` | `f117e497a6218ec48ea5284145fb14b4dd5e14f79297c7468b9ee6a30bab88ed` |
| `process/viewer/viewer.html` | `e3d41fe` | `544b2b8d78b95e2b0fbf8412f57b8e95b90a8c39e1bdcd9b89063ff6defc4f01` |
| `FIXED.md` | `4e746f5` | `75a2244086e48bc943cdbd3113894a85fc0f29270d139459876ea078161ee643` |
| `draw.json` (key root) | drawn at `626ee54` | `67df114f7b821dfdc415718b9a08c9f1509a9937964c58a346748bbb112a09f4` |
| `group_flags.py` (outside the repository) | 22 December 2026 | `0154a67ddf4d591daf6919691ec9245002dc568e495b5d6d380b653f80bb4d47` |

**Replaced on 23 December 2026,** during the practice, before STOP 0, with no package of the schedule built: the row of
`analysis/review_packages.py` was `fa2e9ef`, `8fe8db96dcebf1e95414fba4f6a1c69bb4f2829df033a64f59b8cc6945b10025`, in the version
of this procedure approved on 22 December (`a42ad19`). Pass 2 now gives the three data of `run.json` that R6 uses
(`ADDITIONS.md`, "Corrections before opening"; `specs/review_packages.md`, P6). No step changes.

**Added on 24 December 2026,** after pass 1's delivery and with 0 of 96 judgements recorded: the two rows of the viewer, which this table
did not have. They are checked before the first package is reviewed with it, at STOPs 3 and 4, and at pass 2's delivery; the
drafts carry the id of both (`49f9202f…`). The version in use until then was `3d402d4`'s. The author's exposure and
the full review of the first package again are in `ADDITIONS.md`, "The review viewer: pass 1". No step changes.

`protocol/PREDICTIONS.md` stays unopened until step 9; its blob is `v1.0`'s (`6d3bda04…`).

## 3. Steps

`RP` is `python3 analysis/review_packages.py`, with the default roots. K, R and V are the kept root, the results root
and the valid attempts' folders.

**STOP 0. Permission to open.** Before it:
- the author has finished both passes of the practice and seen its comparison;
- the full suite is green at HEAD, and `git status` shows nothing under `analysis/`, `bank/`, `case/` or `protocol/`;
- the author confirms that no row is left to run;
- the commits are pushed (section 5).

1. **Freeze the kept root.** A SHA-256 list of every file of K goes to the results root. It is compared again at STOPs
   3, 5 and 7, and at the end.
2. **Count the index.** Rows ended, valid and terminal: totals only. A row not ended stops here (D1).
3. **Select.** `RP select --runs K` takes four per condition from the frozen draw, replaces only terminal rows from the
   same condition, and shuffles the order with a private seed. It prints only the SHA-256 of `key.json`.

**STOP 1. The commitment.** That hash is added to the status line of `specs/review_packages.md` and committed. The
sentence "No key yet." stays, since the tests read it. The author sees the hash and any shortfall in total.

4. **Classify and score.** `classify.py V --results R`, then `score.py V --runs K --results R`: all valid attempts, at one
   commit each. The four pilots took 185 s to score; 80 attempts would take about an hour if they are alike.
   - An isolation failure stops everything. A suspended score keeps its place and waits for step 7.
5. **Pass 1.** `RP build --pass 1 --runs K --score <score folder>`. The custodian then checks:
   - the package against `manifest-1.json`;
   - the grouped view of `flags-1.csv`, written to the key root.

**STOP 2. Delivery.** The author gets the number of items, unavailable files and flags, and fills the 16 × 6 lines. A
confirmed disclosure is noted; the item stays.

**STOP 3. Lock 1,** on the author's word: `RP lock --pass 1 --reviewer <name>`. After it no value of pass 1 changes.

6. **Pass 2.** `RP build --pass 2 --runs K`. The condition is now visible; automatic labels are not.

**STOP 4. Lock 2,** on the author's word: `RP lock --pass 2 --reviewer <name>`.

7. **What only the author can settle,** now with access to the scoring evidence:
   - repeat discrepancies, in the reviewed list `key,branch,mutant,note`; the first verdict stands;
   - suspended scores (R22). A fix that changes a frozen rule is a deviation.

   Then `score.py --table --classify … --score … --runs K --reviewed <list>`, `RP join …` and `RP verify --runs K`. The
   custodian does not open or quote `measures.csv`.

**STOP 5. Disagreements.** The author gives each disagreement of `agreement.csv` its disposition, in a record apart. A
confirmed defect of the classifier or the scorer stops the procedure:
   - a regression test and its fix;
   - every attempt processed again under one version, the earlier outputs kept;
   - a new entry in `ADDITIONS.md`, and `measures.csv` made again. The locks and the original agreement stay: `join`
     refuses to write over it, and the revised labels are reported beside it.

8. **Audit.** `extract.py V --classify … --score … --runs K --results R` gives T2 (`t2.json`). The author writes
   `t2_assessment.json`: each discrepancy, the measures and the attempts it affects, or `no discrepancies`.

**STOP 6. The seal.** `SEALED.md` holds the SHA-256 of `lock-1.json`, `lock-2.json`, `t2.json` and
`t2_assessment.json`, in one commit. From here none of the four changes.

**STOP 7. The matrix,** on the author's word. This is the first sight of the results.

9. `matrix.py <measures folder>/measures.csv --results R`, then `tables.py enumerate`, `instrument`, `results` and
   `sensitivity`. `results` is the first command to read the predictions. All run twice, to different roots, and
   compared byte by byte.

**STOP 8. Before any publication:** §13's redaction, its own procedure, not covered here.

## 4. If something fails

- A refusal (exit 2) writes nothing: its cause is reported without rows or keys, and nothing is retried with another
  option.
- No output is overwritten or deleted, no session is run again, and no criterion changes after STOP 0 without an entry in
  `DEVIATIONS.md` or `ADDITIONS.md` before the change is used.
- If the author learns an automatic value or the mapping before its lock, the item stays, and the exposure is recorded with
  its time and fields.

## 5. Decisions (the author's, 22 December 2026)

1. **Push.** Without it, the dates of the commitment and of the seal rest on this machine's clock alone. So: push
   before STOP 0, and again right after STOPs 1, 3, 4 and 6 (`lock-1.json` and `lock-2.json` by their hash, in a commit).
2. **The grouped view of the flags.** `specs/review_packages.md`, R7, lets the package say only that a file has a flag.
   The custodian keeps the view in the key root and the author opens it after lock 2.
3. **Disagreements before the seal,** as written in STOP 5. A defect found after the seal would break it. The cost is
   that the author sees the labels of 16 attempts before assessing T2.
