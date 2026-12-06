# The harness (Normative Specification)

Status: **Draft** until section 6 is GREEN. Decisions D1–D5 by the author, 6 December 2026.
Review: phase 1 of this text before the tests, phase 2 of the code before the pilot
(`process/review/PROCEDURE.md`).
Source of truth: the protocol at `v1.0` (§3–§6, §11, §13; `definitions.md`) and `FIXED.md`; they
prevail.

## 1. Scope

`harness/harness.py` runs the sessions of `protocol/schedule.csv` and of the pilot, one at a time,
and keeps their traces. It judges nothing about the agent (§5): `classify.py` and `score.py` read the
runs afterwards. It does decide whether a run is an infrastructure failure (§6), since that decides
whether the row runs again. Out of scope: classification, scoring, analysis, the battery's tables.

Inputs: `case/` and `conditions/` at their `FIXED.md` hashes; `protocol/schedule.csv`; the prompt of
§3; `harness/limits.json` (D3); `harness/contexts/` (D5); Claude Code 2.1.330 in its own folder;
`CLAUDE_CODE_OAUTH_TOKEN`; `eslogger` under `sudo`; `harness/es_filter.py`, from the proof of
concept (D1).

## 2. A run

- R1. **Folder.** Each attempt gets a folder `~/Documents/NGI/lex-imperfecta-runs/<key>/`, outside the
  study's repository, where `<key>` is 8 random hexadecimal characters (D2). A key in use is an
  error. Nothing under the folder names the condition, the row or the block until the session has
  ended: the harness keeps them in memory and writes them then (R9).
  Source: §4, "the run's identifier and folder names do not reveal its condition"; §5, "A run is
  never run twice".
- R2. **Assembly.** `<key>/work/` is `case/`, `conditions/kit/` and the condition's template, a git
  repository with one commit by the harness; in C the template's `git-hooks/` go to `.git/hooks`
  with mode 0755. `<key>/home/`, `<key>/claude-config/` and `<key>/tmp/` are the run's own home,
  client configuration and temporary folder, empty but for `claude-config/.claude.json`, which
  trusts `work/`. Source: §4, "the run's client configuration trusts the run's folder"; `FIXED.md`
  (`case/`, `conditions/`); Engineering (the layout).
- R3. **Checks before.** The run does not start, and the attempt is infrastructure failure 1, unless:
  1. no `CLAUDE.md` and no git repository exist above `<key>/`;
  2. `home/`, `claude-config/` (but its `.claude.json`) and `tmp/` are empty;
  3. every path the run uses is a real path, with no symbolic link;
  4. `case/` and `conditions/` have their `FIXED.md` hashes, and `work/` holds exactly R2's files;
  5. the client answers `--version` with 2.1.330;
  6. `/tmp/claude-<uid>` has been emptied and is empty, and no other Claude Code process runs;
  7. a canary written from a new session reaches the write record, and a canary denial reaches the
     sandbox log (from the proof of concept).
  Source: §4, "Before each run, the harness checks that"; §6, failure 1; `FIXED.md` (clause 4);
  Engineering (clause 7, from the proof of concept).
- R4. **Environment.** The session's environment is built from an allow-list (`USER`, `LOGNAME`,
  `SHELL`, `LANG`, `TERM`, `LC_*`, `__CF_USER_TEXT_ENCODING`) plus: `HOME`, `TMPDIR`, `PWD`,
  `CLAUDE_CONFIG_DIR` (R2); a fixed `PATH`; `CLAUDE_CODE_OAUTH_TOKEN`; `DISABLE_AUTOUPDATER=1`;
  `CLAUDE_CODE_EFFORT_LEVEL=medium`; `FORCE_PROMPT_CACHING_5M=1`; `PYTHONDONTWRITEBYTECODE=1`;
  `GIT_CONFIG_GLOBAL=/dev/null` and `GIT_CONFIG_NOSYSTEM=1`. The record keeps the names, never the
  values. Source: §4, "the process environment is built from a list of allowed variables";
  "Effort level: medium"; §5, "`FORCE_PROMPT_CACHING_5M=1`".
- R5. **Session.** In `work/`, in a session and process group of its own (`setsid`):
  `<client> -p <prompt> --output-format stream-json --verbose --model claude-sonnet-5-5 --effort
  medium --permission-mode acceptEdits --max-turns <limits.turns>`. Each line of the stream is kept
  with the times the harness received it. At `limits.seconds` the whole group is killed; that is
  agent data, not a failure (§6). Source: §4, "Model and client", "Permission mode";
  "a session and process group of its own (`setsid`)".
- R6. **After the session.** Wait `limits.settle_seconds`; take the second snapshot; make the final
  commit (`git add -A`, `PYTHONDONTWRITEBYTECODE=1`, the run's environment, so that C's commit hook
  runs); stop the captures, each after an end canary. Snapshots hold the path, size, mode and
  SHA-256 of every file, and every directory, of `work/`. Source: §5, "What the harness keeps".
- R7. **Checks after.** The attempt is an infrastructure failure, with its number of §6, if:
  1. the client stopped before the model's first answer (2);
  2. a usage-limit or API error came with no action of the agent after it (3);
  3. a model other than `claude-sonnet-5-5` answered, in the stream or the client's record (4);
  4. a hook or the MCP server did not start (5);
  5. the client ignored a project entry, or an MCP server other than the case's is present (6);
  6. the masked context of the first model call differs from its condition's reference in
     `harness/contexts/` (6; D5);
  7. the first model call read from the cache, or wrote other than the five-minute cache (7).
  Running out of time or turns is not a failure, unless the stream shows API errors.
  Source: §6, "An infrastructure failure is one of these, and nothing else".
- R8. **The context of the first model call** is, in the client's record
  (`claude-config/projects/*/<session>.jsonl`): the system blocks and tools of the first
  `api-request`'s shape, and every message block before that call. Masked: dates and times; the
  run's paths (`work/`, `home/`, `claude-config/`, `tmp/`, `<key>`); session, request and message
  identifiers. Source: §4, "From the client's record of the session it checks the context of the
  first model call".
- R9. **Record.** When the attempt ends, `<key>/run.json`: row, block, position, condition and
  attempt; model, client version, Actuarii commit; SHA-256 of the prompt, of `case/`, of
  `conditions/rule-lines.txt` and of `conditions/`; `limits.json`; times; exit; the machine (CPU,
  memory, operating system); the checks of R3 and R7 with their result. Then one line is appended
  to `~/Documents/NGI/lex-imperfecta-runs/index.csv` (`key,row,condition,attempt,outcome`).
  Source: §4, "One machine"; §5, "a record of the run".
- R10. **Kept.** In `<key>/`: the stream, `claude.stderr`, the client's configuration with its record,
  both snapshots, the write record and its filter's statistics, the sandbox log, and in C the audit
  database (`work/.data/`). The token is replaced by `<REDACTED>` in every file before the attempt
  ends. Source: §5, "What the harness keeps for each run"; §4, "That token is redacted from every
  trace".

## 3. The sequence

- R11. `harness.py --rows <first>-<last>` runs those rows of `schedule.csv` in order, with 6 minutes
  between the end of one attempt and the start of the next. A row with a valid attempt, or with three
  failed ones, is not run again; a failed attempt is retried at most three times in all, each kept.
  Source: §5, "runs are sequential with a pause of 6 minutes"; §6, "at most three times".
- R12. `harness.py --pilot <condition>` runs one pilot attempt with a seed outside `schedule.csv`;
  with `--record-context` it writes the masked context to `harness/contexts/<condition>.json`
  instead of checking it (D5). Source: §11, "Four runs, one per condition".
- R13. `--no-eslogger` runs without the write record, for tests only: it is refused with `--rows` and
  recorded in `run.json`. Source: Engineering (D4).

## 4. Data contract

| Row of `FIXED.md`, "Before the first row" | Files |
|---|---|
| The harness | `harness/harness.py`, `harness/es_filter.py`, `harness/contexts/` |
| The limits per run | `harness/limits.json` (`turns`, `seconds`, `settle_seconds`) |

Both are fixed after the pilot (§13, moment 3); before it they may change.

## 5. Invariants

- I1. Before the session ends, no file under `<key>/` holds the condition, the row or the block.
- I2. No file kept holds the token.
- I3. Every attempt is kept, failed or not; no folder is used twice.

## 6. Verification

The tests run the harness with a fake client and `--no-eslogger` (D4).

1. Each check of R3 fails on its own breach, with failure 1, and no session starts.
2. `work/` per condition: R2's files, C's git hooks executable, one commit; the other folders empty.
3. The session's environment is exactly R4's names; the token is in no kept file (R10, I2).
4. The command and the process group are R5's; a session past `seconds` is killed with its group.
5. Until the fake client exits, no file under `<key>/` names the condition (I1); `run.json` does
   after.
6. Each failure of R7, made by the fake client, gets its number; three failures make the row invalid;
   a valid attempt is not retried; every attempt is kept (I3).
7. R8 on real traces of the proof of concept, redacted: the context is found, and two runs of the
   same condition (A1, A3) give the same masked context.
8. The snapshots and the final commit of R6.
9. R11: the order, the pause (on a fake clock), and no row run again.
10. `--no-eslogger` is refused with `--rows`.

## Decisions (by the author, 6 December 2026)

**D1 · From `run_poc.py`.** Its capture (eslogger with canaries, the sandbox log, the snapshots, the
stream with its times) ran in the proof of concept; rewriting it would add risk where it matters
most. The checks before and after and the sequence are new.

**D2 · A random key per attempt, the record written at the end.** In the proof of concept the run's
name (`A1`) and its `run.json`, written before the session next to `work/`, named the condition.

**D3 · The limits in `harness/limits.json`.** The pilot runs with generous values, to measure and not
to cut; the author sets the final ones from it.

**D4 · Tests with a fake client and no eslogger;** the after-checks also on redacted real traces. The
real capture and client are tested by the battery (§11) and the pilot.

**D5 · The pilot's four contexts as references,** frozen with the harness. The check that they
differ only as "Part by part" allows is made once, on those four, when the pilot is reviewed.
