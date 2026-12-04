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

From the next commit the record holds no verdict, and this log is withheld from every package.
