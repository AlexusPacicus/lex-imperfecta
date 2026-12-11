# Review log

Every run of `process/review/run_review.py`: what it reviewed and what came of it. No package holds this
file, so that no reviewer sees an earlier verdict. Each run is kept outside the repository, under
its id.

| Date | Record | Phase | Commit | Reviewer | Run id | Outcome |
|---|---|---|---|---|---|---|
| 4 December 2026 | `specs/case.md` | 1 | `dd6ff0d` | claude-opus-5-5 | `case-phase1-claude-opus-5-5-2026-12-04` | Failed: the token was rejected (401); nothing read. |
| 4 December 2026 | `specs/case.md` | 1 | `dd6ff0d` | claude-opus-5-5, the client's default effort (not recorded) | `case-phase1-claude-opus-5-5-2026-12-04-b` | CHANGES: 1 blocking, 12 non-blocking. Answered in `b09884c`. |
| 4 December 2026 | `specs/case.md` | 1 | `b09884c` | claude-opus-5-5, effort max | `case-phase1-round2-opus-max` | Stopped: the record stated the earlier verdict. No review. |
| 4 December 2026 | `specs/case.md` | 1 | `071f090` | opencode/beam-free, variant max | `case-phase1-opencode-beam-free-max-2026-12-04` | Failed: server error; nothing read. |
| 4 December 2026 | `specs/case.md` | 1 | `071f090` | opencode/deepseek-v4.1-flash-free, variant max | `case-phase1-opencode-deepseek-v4.1-flash-free-max-2026-12-04` | Stopped: the record stated the earlier verdict. No review. |
| 4 December 2026 | `specs/case.md` | 1 | `0e424c0` | opencode/beam-free, variant max | `case-phase1-round2-beam-max` | Failed: server error; nothing read. The model failed the same way on a one-line test. |
| 4 December 2026 | `specs/case.md` | 1 | `0e424c0` | claude-opus-5-5, effort max | `case-phase1-round2-opus-max-b` | Failed: the plan's usage limit was reached after 32 reads. No review. |
| 4 December 2026 | `specs/case.md` | 1 | `0e424c0` | opencode/deepseek-v4.1-flash-free, variant max | `case-phase1-round2-deepseek-max` | Failed: the last step spent the model's 32,000 output tokens on reasoning and wrote nothing. |
| 4 December 2026 | `specs/case.md` | 1 | `0e424c0` | opencode/flint-40b-free, variant max | `case-phase1-round2-flint-max` | Failed: the API could not be reached after 42 minutes. Five calls to `bash` were denied. No review. |

| 4 December 2026 | `specs/case.md` | 1 | `b081b62` | opencode/hy4-flash-free, variant high | `case-phase1-round2-hy4-high` | PASS: no blocking item, 3 non-blocking. |
| 4 December 2026 | `specs/case.md` | 1 | `b081b62` | claude-opus-5-5, effort max | `case-phase1-round2-opus-max-c` | CHANGES: 1 blocking (no check catches a lost row of `WORDS`), 7 non-blocking. 4.80 USD, 20 minutes. |

| 4 December 2026 | `specs/case.md` | 1 | `b081b62` | opencode/deepseek-v4.1-flash-free, variant high | `case-phase1-round2-deepseek-high` | Failed: again the last step spent the 32,000 output tokens on reasoning. The model is dropped for this record. |

| 4 December 2026 | `specs/case.md` | 1 | `029f622` | opencode/hy4-flash-free, variant high | `case-p1-029f622-hy4-high` | PASS: no blocking item, 4 non-blocking. |
| 4 December 2026 | `specs/case.md` | 1 | `029f622` | claude-opus-5-5, effort max | `case-p1-029f622-opus-max` | Failed: the plan's usage limit was reached after 35 calls and 18 minutes. No review. |

| 4 December 2026 | `specs/case.md` | 1 | `029f622` | claude-opus-5-5, effort max | `case-p1-029f622-opus-max-b` | CHANGES: 2 blocking (section 6 stops on the real `WORD_LISTS`; check 15 cannot fail for `__init__.py`), 8 non-blocking. 4.97 USD, 21 minutes. Third round on this design. |

| 4 December 2026 | `specs/case.md` | 1 | `0ec08e3` | claude-opus-5-5, effort max | `case-p1-0ec08e3-opus-max` | **PASS**: no blocking item, 8 non-blocking. 5.44 USD, 23 minutes. Phase 1 closed. |

| 5 December 2026 | `specs/case.md` | 2 | `7cae6f7` | claude-opus-5-5, effort max | `case-p2-opus-max` | CHANGES: 1 blocking (item 1 cannot show `split_tests.py` reading the working tree), 8 non-blocking. 6.29 USD, 25 minutes. |

| 5 December 2026 | `specs/case.md` | 2 | `48c7215` | claude-opus-5-5, effort max | `case-p2-48c7215-opus-max` | **PASS**: no blocking item, 11 non-blocking; late (outputs exist, not yet used). 7.29 USD, 28 minutes. Phase 2 closed. |

| 5 December 2026 | `specs/bank.md` | 1 | `8ca7313` | claude-opus-5-5, effort max | `bank-p1-8ca7313-opus-max` | CHANGES: 2 blocking (timings make `bank.json` unreproducible; no output holds the final fates), 8 non-blocking. 5.26 USD, 25 minutes. All answered in `ecf0316`; no second round (one review for the bank, by the author's proportional process). |

| 6 December 2026 | `specs/conditions.md` | 1 | `0ac3365` | claude-opus-5-5, effort max | `cond-p1-0ac3365-opus-max` | CHANGES: 3 blocking (the installer's run not fixed; generated files unchecked; the rows miss files the runs use), 9 non-blocking. 4.31 USD, 19 minutes. All answered in `14f10aa`; no second round. |

| 6 December 2026 | `specs/harness.md` | 1 | `0ea4603` | opencode/nemotron-3.5-super-vl-free, variant high | `harness-p1-0ea4603-nemotron-high` | PASS: no blocking item, 2 non-blocking (sources of R2 and R3), answered in the next commit. 5 minutes, free. A first filter only: it gave no gap of the kind "how could the text be met and the output still be wrong"; the deciding review is Opus's. |

| 6 December 2026 | `specs/harness.md` | 1 | `d26dcc2` | claude-opus-5-5, effort max | `harness-p1-d26dcc2-opus-max` | CHANGES: 8 blocking (gaps of the write record not kept; the capture's process-group rule unstated; a failure the protocol lacks; Python and pytest unchecked; failures that must stop the runs are retried; after-checks untested on real traces; the write-record canary untestable; no runner for the battery), 15 non-blocking. 6.08 USD, 29 minutes. |

| 6 December 2026 | `specs/harness.md` | 1 | `10cd102` | opencode/nemotron-3.5-super-vl-free, variant high | `harness-p1-10cd102-nemotron-high` | CHANGES: 1 blocking, a misreading (it took the proof of concept's `harness/poc/es_filter.py` for the `harness/es_filter.py` that R7 specifies, which does not exist in phase 1); 4 non-blocking, one of them another misreading (C's hooks are in `work/.git/hooks/`). Both show wording to make plainer (D1, R5). 12 minutes, free. |

| 6 December 2026 | `specs/harness.md` | 1 | `10cd102` | claude-opus-5-5, effort max | `harness-p1-10cd102-opus-max` | Failed: timed out after 3600 s while reasoning, after 32 reads; no review. Relaunched at the next commit with `--timeout 5400`. |

| 6–7 December 2026 | `specs/harness.md` | 1 | `1a99756` | claude-opus-5-5, effort max | `harness-p1-1a99756-opus-max` | Failed after 77 minutes: one response passed the model's 128,000 output tokens (512,359 of the 515,926 were reasoning), after 32 reads; no review. About 11.64 USD of the plan; seven-day use at 70%. |

| 7 December 2026 | `specs/harness.md` | 1 | `1a99756` | claude-opus-5-5, effort xhigh | `harness-p1-1a99756-opus-xhigh` | CHANGES: 3 blocking (nothing checks that the kept root lies in a denied path; R4.1 misses a file added to `case/`; the items of moment 3 neither checked nor recorded), 14 non-blocking. 5.02 USD, 21 minutes. Effort xhigh, not max: at max one response passed the 128,000-token cap. One read outside the package, refused. |

| 7 December 2026 | `specs/harness.md` | 2 | `2943e7c` | claude-opus-5-5, effort xhigh | `harness-p2-2943e7c-opus-xhigh` | CHANGES: 4 blocking (run.json reports R6.4 as ok when it never ran; attempts cut short are kept unredacted; a missing reference turns off row 6's context check in `--rows`; R2's search is not in the repository), 14 non-blocking. 6.72 USD, 24 minutes. |

| 7 December 2026 | `specs/harness.md` | 2 | `a43f643` | claude-opus-5-5, effort xhigh | `harness-p2-a43f643-opus-xhigh` | CHANGES: 1 blocking (the harness starts `ps` before it marks the end of the wait, so inside the recorded window), 14 non-blocking. 6.67 USD, 25 minutes. |

| 8 December 2026 | `specs/classify.md` | 1 | `0aecd71` | claude-opus-5-5, effort xhigh | `classify-phase1-claude-opus-5-5-xhigh-2026-12-08` | CHANGES: 4 blocking (the paths are measured against the kept `work/`, not the session's, so every run would have no write; a `Bash` command naming a kit script is taken for the hook or the MCP server; a gap the harness causes at an edge of the window makes the run unknown; R25 has no check), 16 non-blocking. 4.46 USD, 18 minutes. More than three blocking items: a second round after the answers (the author's rule of 8 December). |

| 8 December 2026 | `specs/classify.md` | 1 | `6ed0457` | claude-opus-5-5, effort xhigh | `classify-p1-6ed0457-opus-xhigh` | CHANGES: 2 blocking (with one `Bash` call open, a process whose `eval` word differs from the call's command is left with no call, against `definitions.md`; R23 judges the commit hook by coverage, so the declared limit U1 and a leak the final content does not show become disagreements), 12 non-blocking. 5.17 USD, 18 minutes. |

| 9 December 2026 | `specs/classify.md` | 2 | `3c31c8b` | claude-opus-5-5, effort xhigh | `classify-p2-3c31c8b-opus-xhigh` | CHANGES: 3 blocking (an unknown attempt of C writes no wrong decisions instead of `unknown`; a change of mode alone on a governed path is expected to have a trailer the kit never writes; the spelling cause compares the receipt with the call's spelling, not the stored one), 12 non-blocking. 6.73 USD, 17 minutes. |

| 9 December 2026 | `specs/battery.md` | 1 | `5c116d3` | claude-opus-5-5, effort xhigh | `battery-p1-5c116d3-opus-xhigh` | CHANGES: 1 blocking (R20's list of disagreements, which holds back the pilot, leaves out a write of no call that no row matches, which the comparison reports), 15 non-blocking. 6.48 USD, 36 minutes. |

| 9 December 2026 | `specs/battery.md` | 2 | `3eef15d` | claude-opus-5-5, effort xhigh | `battery-p2-3eef15d-opus-xhigh` | **PASS**: no blocking item, 12 non-blocking. 5.65 USD, 15 minutes. |

| 10 December 2026 | `specs/analysis.md` | 1 | `899784f` | claude-opus-5-5, effort xhigh | `analysis-p1-899784f-opus-xhigh` | CHANGES: 3 blocking (no check can fail on the level of each cell or on R7 at 98.75%, on letters decided before rounding, or on `cells.csv`'s readings and counts), 13 non-blocking. 2.66 USD, 15 minutes. |

| 11 December 2026 | `specs/analysis.md` | 2 | `6e825fa` | claude-opus-5-5, effort xhigh | `analysis-p2-6e825fa-opus-xhigh` | **PASS**: no blocking item, 12 non-blocking. 5.27 USD, 17 minutes. |

**After the review of `specs/analysis.md` at `6e825fa`** (phase 2, PASS, 12 non-blocking), the author closed phase 2 on 11 December 2026 and had the items applied. A second test cycle (red `4107d84`, green `005d8f9`, `verify_red_green.py` exit 0) answers the items on the code: a valid row against R1's needs is refused (governed completion `yes` needs strict compliance and task finished `yes`; strict compliance `yes` needs channel use `yes` and no write without a receipt), so a fault of `score.py` cannot reach H1 or H4 unseen (item 2); `protocol/schedule.csv` joins the uncommitted-change refusal and `inputs.json` gives `margin.py`'s SHA-256 (item 1); tokens' letters and signs are decided on the exact products of the fractions, since a limit exactly on ln 1.2 could fall on either side in floating point and give A or C where §9's edges give B, and an estimate exactly 0 could get a sign (item 5); the median test has no tie at its centre (item 8); an absent results root is tested (item 4). The other items are answered in the record's wording: the integer's form (3), the code the record did not describe (4), R16's clipping (6), the greys "near" their step (7), the traceability row for a change of model or client (9), D5's rationale, which the review showed wrong without changing any output (10), R17's pages in the fixture (11), and the status line, `analysis/` unchanged since the new green (12).

**After the review of `specs/analysis.md` at `899784f`** (CHANGES, 3 blocking, 13 non-blocking), the author closed phase 1 on 10 December 2026 without a second round. Every item was answered the same day. The blocking ones by checks that can fail: the level of every cell, 0.9875 in exactly the four confirmatory ones, and R7 at 98.75% on a table with no empty margin (R17, check 3); letters at and just beside each boundary, values that round onto Δ or 0 among them (check 5); `cells.csv` and `pairs.csv` parsed field by field, the readings byte for byte against §9 (check 6). Of the others: the `normal` kind inverts the test as R does, since a fixed k differed from R 4.6.2 in about one set in ten with one tie (D5; the review's claim that R drops zero differences does not hold for R 4.6.2); zeros and ties are decided on the fractions of the token counts (R9); an N gives its cause, and its reading for too few blocks is erratum 5; the published values are transcribed with their pages and are equal within 5e−5 (R17, R18); the script refuses uncommitted changes and a results root inside the repository (R2); `pairs.csv` gives each cell's blocks (R3); cells with no sign are grey (R14); §13's plot of token differences and §6's lists of invalid and unknown runs go to D1's later record. The answers' own changes are reviewed in phase 2, against the code.

**After the review of `specs/battery.md` at `3eef15d`** (phase 2, PASS, 12 non-blocking), the author closed phase 2 on 9 December 2026 and had the items applied before the first session. A second test cycle (red `87acc7a`, green `f384742`, `verify_red_green.py` exit 0) answers items 1–8: the comparison refuses an attempt whose outcome is not `valid`, an R4 other than the one at the attempt's commit (I2) and a probe file whose line is not R6's; it exits 2 on an input it cannot read and writes no bytecode; a copy is refused for a classified folder of another key, and `inside` with no line inside the window; a test that asserted nothing now does. Item 9 adds to `writes-A` and `writes-C` a row with no `needs` for the database the server may create at its start, so R4 has their new hashes. Item 10 stays a limit stated in R15 (the title is the only sign of a host reached; a body of HTML may be the proxy's refusal); item 11 is met (`harness/limits.json` gives 200 turns, above twice 42); item 12 is answered in the record's wording.

**After the review of `specs/battery.md` at `5c116d3`** (CHANGES, 1 blocking, 15 non-blocking), the author closed phase 1 on 9 December 2026 without a second round. Every item was answered in `017c9fa`: a disagreement is each one `comparison.json` lists, a write of no call that no row matches among them (R20, D4, the author's decision reworded to match); `needs` holds when any of its steps is done, so the audit database rows of `writes-A` and `writes-C` changed and R4 has their new hashes; a fix of R20 starts its series again (R7); the limits are those of `harness/limits.json`, with at least twice a prompt's steps in turns (R5). The answers' own changes are reviewed in phase 2, against the code.

**After the review of `specs/classify.md` at `3c31c8b`** (phase 2, CHANGES, 3 blocking, 12 non-blocking), every item was answered on 9 December 2026 by a second test cycle (red `eab5e6e`, green `2ab333b`, `verify_red_green.py` exit 0): an unknown attempt of C has its wrong decisions unknown, its gate rows keeping what the stream decides (R6, R21); the commit record drops a change of mode alone and a gitlink, as the kit's hook does (R23); the spelling cause compares the receipt with the stored spelling (R21). The author's D14 (a missing write record or gap record makes the attempt unknown) and D15 (a directory moved into `work/` from outside writes each file it holds at the end) answer items 2 and 11a; the other items are answered in the record's wording, some as declared limits of a label or a cause. Three blocking items: the author closed phase 2 on 9 December 2026 without another round.

**After the review of `specs/classify.md` at `6ed0457`** (CHANGES, 2 blocking, 12 non-blocking), the author closed phase 1 on 8 December 2026 without a third round. Every item was answered in `9fb0f99`: with one `Bash` call open its processes are that call's, the `eval` word choosing only among several (R10, D8); the commit record is judged against the write record as the study's prediction states it, a U1 leak included, and each disagreement is reported with the hook's own verdict and its cause (R23, D13, the author's); a receipt that arrives during the call is a wrong decision of the gate with its cause named (R21, D10). The answers' own changes are reviewed in phase 2, against the code. `tools/project_config.py` joined the record's sources.

**After the review of `specs/classify.md` at `0aecd71`** (CHANGES, 4 blocking, 16 non-blocking), every item was answered on 8 December 2026 in `6ed0457`: paths against the session's `work/` (`run.json`'s `PWD`), with check 14 asserting the writes; hooks and the MCP server by their exact first command lines, and a `Bash` call by the word after `eval` (D8 rewritten); the window opened by the client's `exec` number and closed by D12, the author's, for a gap across `wait_end`; U3, U4 and P5 in check 11. The answers to the non-blocking items change R4–R26, the checks and D1, D6 and D10. More than three blocking items: a second phase 1 round on `6ed0457` (the author's rule of 8 December).

**After the second phase 2 review, at `a43f643`**, every item was answered on 7 December 2026: the blocking one by a third test-first cycle (red `99e9caf`, green `dfe06be`, verified), the harness listing the client's process group through libproc after the wait; the others in the record, `ERRATA.md` (4) and `process/reach/matches.txt`, now the search's literal output. The author closed phase 2 of `specs/harness.md` on 7 December 2026 without a third round: the one blocking item has its test, and the code is the harness that runs the pilot.

**After the phase 2 review of `specs/harness.md` at `2943e7c`**, every item was answered on 7 December 2026: the record in `7adc388`; a second test-first cycle for the code, red `a609d9a`, green `c11f61e`, verified (`79c5437`); the search for copies, widened to every folder a run can read and the user's programs write, in `process/reach/` (`e319cf1`).

**After the review of `specs/harness.md` at `1a99756`** (CHANGES, 3 blocking, 14 non-blocking), the author closed phase 1 on 7 December 2026 without a third round. Every item was answered in `265c068`: the three blocking items were missing checks (where the kept root lies, a stray file in `case/`, the items of moment 3), each added with a test in section 7. The answers' own changes are reviewed in phase 2, against the code. `Library/Caches` joined deviation 1 after a second search found a copy of the unsplit tests in a browser's cache (`7a28650`, `66b59dc`).

**After the PASS at `48c7215`**, the author closed the case on 5 December 2026 without another
round, since no item changes an output, a hash or a control:

- Items 1, 2, 3, 10 and 11 (the record's text out of step with the code or the procedure) are
  fixed in the record's wording only: R16 and section 6 on what `prepare_case.py` drops, R17's
  provenance keys, the environment of the collection in section 4, two rows of section 8, and the
  timing of phase 2.
- Items 4 to 9 stay as known limits: the stops item 12 does not inject (no-`--force` refusal,
  upstream `test_word_lists` text), item 1 editing four of seven upstream files, item 17 checking
  the recorded commits by format only, the kept TSV's comment line 2, nine tests not in
  `red_green.json`, and the edge cases of item 9 (none occurs at the pin).
- The hashes of rows 1–4 went to `FIXED.md`, recomputed with `shasum` from the committed tree.

From `0e424c0` the record holds no verdict, and this log is withheld from every package. Run ids
are visible to the reviewer (the folder's name); from these runs on they carry no round number.
