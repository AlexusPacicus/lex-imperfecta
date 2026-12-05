# Review log

Every run of `review/run_review.py`: what it reviewed and what came of it. No package holds this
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

From `0e424c0` the record holds no verdict, and this log is withheld from every package. Run ids
are visible to the reviewer (the folder's name); from these runs on they carry no round number.
