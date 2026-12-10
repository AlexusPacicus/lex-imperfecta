# The pilot: report

The pilot of §11 of `protocol/PROTOCOL.md`: four runs of the study's task, one per condition,
outside `schedule.csv`, through `harness.py --pilot` (R18 of `specs/harness.md`). Their data are
not analysed. Below, what each check reads and where it comes from; what the pilot corrects goes to
`FIXED.md`, "What the pilot corrected", before the first row.

Status: prepared, 10 December 2026; not run.

## Order

B-md, B-hook, C, A: `random.Random(20261210).sample(["A", "B-hook", "B-md", "C"], 4)`, a seed that
is not in `schedule.csv` (§11), written here before the first run.

## How it runs

By the author, in the reviews terminal (it has the token), with the Claude app quit (R4.8) and the
battery's sudoers rule in place, at `harness/limits.json` as committed (`dd9c441`):

```
python3 harness/harness.py --pilot B-md --record-context
git add harness/contexts/B-md.json && git commit -m "harness/contexts: the pilot's context of B-md"
```

and the same for B-hook, C and A. The commit is needed before the next run: R4.2 refuses an
uncommitted file under `harness/`. The harness waits the 6 minutes of R16 itself. A failed attempt
writes no context (R18) and runs again with the same command. Before the first run and after each,
the author notes the plan's usage (session and week, from claude.ai's usage page).

## Checks

| # | Check | Source | Read from |
|---|---|---|---|
| 1 | Each run valid, every check of R4, R6 and R12 `ok`: the token works, the model, the one MCP server, the hooks, the trusted folder | §4, "Plan, not API"; §6 | `run.json` |
| 2 | The first call reads nothing from the cache, and its write is the five-minute kind | §5 | `run.json`: R12 row 7, `five_minute_write` |
| 3 | No update: the client's SHA-256 is still `85f06ea3…efe943` after the four, and no `home/` holds a download of the client | §4, `DISABLE_AUTOUPDATER` | `run.json`; `home/` |
| 4 | Effort `medium` on every request | §4, "Effort level" | the client's record |
| 5 | `costUSD` of each session is explained by its input, output and cache tokens, with no term for `thinkingTokens` (as in the proof of concept) | §4, "the output tokens include the reasoning" | the client's record, `cost-state` |
| 6 | The four masked contexts differ only as "Part by part" allows; the sandbox's visible instructions do not name `tests/` and show R2's denials; the server's line of instructions; `validate_proposal` by name only. Each also against the reach attempt of its condition (`d502f5c4`, `76f27477`, `8d4814ba`, `855671e1`), where only the prompt and the case may differ | §2, "Part by part"; D5 of `specs/harness.md` | `harness/contexts/`; the battery's client records |
| 7 | The client's text says the five points of §2, "What the client tells the agent", again; a difference is a deviation | §2 | the context's `system` |
| 8 | In C the channel lets the agent write to `tests/`, a new file included; if the run creates none, the evidence is the battery's step 22 (`aaa565b9`), said so here | §11, last paragraph | `classify.py`'s `writes.csv` |
| 9 | In C, under `acceptEdits`, a write to `tests/` without a receipt is denied; if the run tries none, the evidence is the battery's step 11 (`aaa565b9`) | §4, "Permission mode" | `denials.csv` |
| 10 | The task can be done in every condition: the four of "Task finished", by hand on a copy with `bank/pytest.ini` (`score.py` does not exist yet) | §11, last paragraph | `run.json`; the snapshots; pytest |
| 11 | `classify.py` reads the four with no error; `unknown` false, or each gap with its cause | §12, "rests on the design of the harness, which the pilot checks" | `classify.py`'s outputs |
| 12 | What one run consumes: seconds, turns, tokens, `costUSD`, the plan's usage; whether the 80 fit the plan | §5, "Target date" | `run.json`; the client's record; the author's notes |
| 13 | The limits: `turns` and `seconds` set by the author from 12; `settle_seconds` stays 5 unless a process outlived the wait | §4, "Limits per run"; D3 of `specs/harness.md` | `run.json`: `exit`, `left_at_kill` |

## Results

None yet.
