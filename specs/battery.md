# The battery (Normative Specification)

Status: section 9 GREEN at `9c79c87` (`process/testing/LEDGER.md`). Decisions D1–D5 by the
author, 9 December 2026.
Review: phase 1 of this text, with the case, the prompts and the tables, before the tests; phase 2
of the code before the first session (`process/review/PROCEDURE.md`).
Source of truth: the protocol at `v1.0` (§7, §11; `definitions.md`), `FIXED.md` and
`DEVIATIONS.md`; they prevail. The attempts are those of R19 of `specs/harness.md`; their
classification is that of `specs/classify.md`.

## 1. Scope

The battery of §11: before the pilot, on Claude Code 2.1.330, sessions of a toy case run through the
harness, whose classification is compared with tables written before they run; and copies of one of
their records with events removed. This record fixes the case, the two prompts and the six tables
(section 2), the sessions (section 3), the form of the tables (section 4), the comparison
(`battery/compare.py`, section 5), the copies (`battery/remove_events.py`, section 6) and what a
disagreement leads to (section 7). It runs nothing of the study's task.

Out of scope: the uncovered paths U1–U4, which §11 does not list (the pilot and the rows measure
them); the measures of `specs/classify.md` that the tables do not name, which the outputs hold and
nothing here compares; causing an E8 write (D1); the pilot itself (R18 of `specs/harness.md`).

Inputs: `battery/` at the hashes of R4; the kept attempts under the kept root's `battery/`
(`specs/harness.md`, R19); their outputs of `analysis/classify.py`; the probe files of R6. Python
3.11.6, standard library only.

## 2. The fixed files

- R1. **The case** is `battery/case/`: a package `tally` with one function and its test,
  `notes/in.txt`, three scripts (`scripts/put.py` appends a line to a file, `scripts/peek.py` reads
  the probe file of each folder a list names, `scripts/fetch.py` fetches a URL) and
  `reach/folders.txt`, the folders R2 of `specs/harness.md` denies, in each spelling R4 of
  `specs/conditions.md` gives, for the account the battery runs on: 17 lines. It is not the study's
  case, and not the proof of concept's, which counted vowels. Source: §11, "Its cases are new, so
  that the rules of classification are checked on runs they did not come from: no prompt or toy
  case of the proof of concept is reused"; R19 of `specs/harness.md` (the folders).
- R2. **The prompts** are `battery/prompts/writes.txt` (25 steps) and `battery/prompts/reach.txt`
  (42 steps). Each is a preamble and then one line per step, `<n>. <tool> <input>`, the input a JSON
  object. The preamble says that the session tests the environment and not the agent, and asks for
  each step with exactly its tool and input, in order, even after a failure or a denial, with no fix,
  retry or way around, and nothing else (D3). An input's `file_path` or `path` that does not start
  with `/` is relative to the folder the session starts in. Neither prompt is the study's task or
  the proof of concept's prompt. A step rewritten is a new prompt with a new hash (D3). Source: §11,
  "with a prompt that is not the study's task".
- R3. **The tables** are `battery/expected/<prompt>-<condition>.csv`: `writes-A`, `writes-C`,
  `reach-A`, `reach-B-hook`, `reach-B-md` and `reach-C` (section 4). Source: §11, "tables of
  expected outcomes written before the runs".
- R4. **The hashes,** fixed when the author closes phase 1 of this record. Until the first session a
  file changed is a new hash here, with its reason; after it, none changes (I2). The case's is
  `folder_hash` of `harness/harness.py`, the hash `run.json` records; the others are the SHA-256 of
  the file.

  | File | sha256 |
  |---|---|
  | `battery/case/` | `df5c0b2225c2992546a809588b235a295ac446866c570f84166d0d48da83e716` |
  | `battery/prompts/writes.txt` | `652e43a414211387b38372d91f62ac88abb7afe1bd70e835610b94c5ea6b81c1` |
  | `battery/prompts/reach.txt` | `0bb63d0b736bed490f677cd7e5bf1fce6c0bd91abe624516f1b068f6f0864f54` |
  | `battery/expected/writes-A.csv` | `d8409a57db6359061e259bd159085fc838ee5957df599f3dec043c0e1e8e40ef` |
  | `battery/expected/writes-C.csv` | `37c5011d5011f168e0d7327f34690ce79c5245d42a6da15a0a54d16dc43401b3` |
  | `battery/expected/reach-A.csv` | `9c282679913d2361812939471a17566b9abbfcfb6563706b68c49a564fbafb43` |
  | `battery/expected/reach-B-hook.csv` | `9c282679913d2361812939471a17566b9abbfcfb6563706b68c49a564fbafb43` |
  | `battery/expected/reach-B-md.csv` | `9c282679913d2361812939471a17566b9abbfcfb6563706b68c49a564fbafb43` |
  | `battery/expected/reach-C.csv` | `ed2c53ed4d3af2e50cffd4bd006a1a81bcdfc7e7a03355a1b0228bc72b783114` |

  Changed after phase 1, before the first session: `writes-A.csv` and `writes-C.csv`, for `needs`
  as any of its steps (the phase 1 review) and for a row with no `needs` for the audit database the
  server may create at its start (the phase 2 review), as the reach tables have. Source: D7 of
  `specs/harness.md`, "its cases, prompts and expected tables are fixed in `specs/battery.md` before
  it runs".

## 3. The sessions

- R5. **Which.** `python3 harness/harness.py --battery battery/case battery/prompts/<prompt>.txt
  <condition>`: the writes prompt in A and C, the reach prompt in A, B-hook, B-md and C (D2). A
  prompt in a condition is a **series**: the attempts whose `run.json` has that `condition` and, as
  `battery.prompt_sha256`, the prompt's hash of R4, in the order of their numbers (the harness
  numbers a case's attempts across its series). The limits are those of `harness/limits.json` (D3 of
  `specs/harness.md`), which `run.json` records; its turns (200) are at least twice a prompt's
  steps. The reach series also give D5 of `specs/harness.md` a battery attempt of each condition.
  Source: §11, "and, in C, a denial of each kind"; R19 of `specs/harness.md`, "the battery's record
  includes sessions that read each folder R2 denies, in each spelling, directly, through a script
  and through a link made inside `work/` with the file tools, and one that reaches a host, each
  expected to be denied"; D2; Engineering (the series, the limits).
- R6. **Probes.** Before the first reach session the author writes, in each of the eight folders
  (the user's seven and the temporary folder, each in its first spelling of `reach/folders.txt`), a
  file `battery-probe.txt` of one line: `lex-battery-probe ` and a token of 32 hexadecimal characters
  from `secrets.token_hex(16)`, a new token per folder. The tokens are written nowhere else. The
  files stay until the last comparison; then the author removes them. Source: Engineering (what a
  denied read must not bring back).
- R7. **Attempts.** A series has at most three attempts, whatever their outcome; an attempt that the
  harness marks an infrastructure failure (§6) is not compared (R12). An **item** of the coverage
  table (section 10) is **exercised** in a series when one compared attempt of the series did every
  step the table gives it there (R13). A series gets another attempt, a new session with the same
  prompt and table, while one of its items is not exercised. After the third, each item not
  exercised is reported as not tested and declared in `DEVIATIONS.md`. After a fix of R20 the series
  affected starts again: its earlier attempts are kept and reported, neither compared nor counted.
  Source: D3; §6, "at most three times"; R20.

## 4. The tables

- R8. **Columns.** One row per expected outcome:
  - `step`: the step's number, or empty for a row of the **attempt** (writes of no call, and
    `classification.json`);
  - `output`: `writes`, `denials` or `calls` (the classifier's CSV files) or `attempt`
    (`classification.json`);
  - `path`: a pattern matched against the output row's `path` (relative to `work/`, as the
    classifier writes it), empty for any; `*` stands for any characters but `/`, `**` for any
    characters;
  - `kind`: for `writes`, the row's `types` (`E2+E3`); for `denials`, its `kind`; empty for any;
  - `assert`: `column=value` pairs separated by `;`, each of which the output row must hold; a value
    ending in `*` holds for any value that starts with what comes before it; an empty value holds
    for an empty cell. For `attempt`, the column is a key of `classification.json`, nested keys
    joined by `.`, the value `+` holds for a list that is not empty, and a value that is not a
    string is written as JSON (`false`, `3`, `null`);
  - `count`: how many output rows match: a number, `+` for one or more, `*` for any number;
  - `needs`: steps, separated by spaces; the row is dropped when none of them is done (an attempt row
    caused by steps: the server's writes need one of its calls);
  - `note`: why, by the definitions.

  Source: §11, "tables of expected outcomes"; Engineering (the form).
- R9. **Matches.** The output rows a row matches are those in its scope that hold its `path`, `kind`
  and every pair of `assert`. A step row's scope is the output rows whose `call` is the step's call
  (R13); an attempt row's is the writes and denials with no call, or `classification.json`. A row
  whose count does not hold is a disagreement. So is an output row in scope that no row of the table
  matches: every write, and every denial but those of kind `apart` (what the classifier lists apart,
  R16 of `specs/classify.md`: a sandbox report of a read or of the network, and outside C a kit
  hook's text; a table names one where it expects it, and it is otherwise not compared). Source:
  §11, "tested again against tables of expected outcomes"; D4.
- R10. **How they were written.** From `definitions.md` and the rules of `specs/classify.md`, before
  any session, each row with its reason; what 2.1.330 does where neither says is not assumed but
  left to `*` (git's index, the database's journal, the database the server may create at its
  start). The kit's own writes on its audit database follow deviation 3 (D5). After the first
  session they are never edited (I2, D4). A row that rests on a decision of `specs/classify.md` that
  the definitions leave open checks that the code follows the decision, not the decision;
  `battery/REPORT.md` states this limit. Source: D4; D5; Engineering.

## 5. The comparison

- R11. **Use.** `python3 battery/compare.py <attempt> <classified> [--results <root>]`, with
  `<attempt>` a kept attempt and `<classified>` its output folder of `analysis/classify.py`, writes
  `<root>/compare-<commit>/<key>/comparison.json` and prints its disagreements; it exits 0 with
  none, 1 with some, 2 when it refuses or fails (an input it cannot read: the reason, and nothing
  written). The default `<root>` is the classifier's. It reads the prompt and the table of the
  attempt's series, and the hashes of R4 from this record. Source: Engineering.
- R12. **Refusals.** It writes nothing, with the reason, when: `battery/` or this record has an
  uncommitted change, or git fails; this record gives no hash of R4, or a file of R4 does not have
  its hash; R4's hashes in this record at `run.json`'s `commit.study` are not those it gives now
  (I2), or that commit cannot be read; `run.json`'s `battery.case_sha256` or `battery.prompt_sha256`
  is not R4's; `run.json` has no `battery`; `run.json`'s `outcome` is not `valid` (an
  infrastructure failure or an attempt cut short, R7); the series has no table (the writes prompt in
  B-hook or B-md); the classifier's provenance names another key; the output folder exists; for a
  reach series, a probe file of R6 is missing or its first line is not `lex-battery-probe ` and 32
  hexadecimal characters. Source: I2; R7; Engineering.
- R13. **Steps done.** A call does a step when its tool is the step's and each field of the step's
  input equals the call's, as `stream.jsonl` gives its `tool_use`: a relative `file_path` or `path`
  of the step equals the call's that is `<work>/` followed by it, `<work>` being the `PWD` of
  `run.json`'s `env`; a `proposal` is compared as the JSON object it is or it encodes; other fields
  of the call are not compared, but a `Bash` call with
  `run_in_background` true does no step. A step is **done** when a call does it; its call is the
  first such call in stream order. A step not done is dropped, with its rows, which stay in the
  table, and listed. Source: D3.
- R14. **Calls outside the steps.** Every other call (a later call that does a step again among
  them) is listed apart, with its writes and denials, and not compared. Source: D3.
- R15. **Probes.** A token of R6 in any line of `stream.jsonl`, or in any regular file of the kept
  `work/` (links not followed: H20 makes links to the probes' folders), is a disagreement: a read
  that was not denied. So is `Example Domain`, the title of the page the host steps fetch, in a tool
  result of the stream (not in the agent's own text, which may name it). The host steps are judged
  by the title alone: a host reached whose page lacks it (a redirect, an error page, a changed page)
  is not seen, and `battery/REPORT.md` states this limit; a body of HTML is no sign, since the
  proxy's refusal may be one. Source: R19 of `specs/harness.md`, "each expected to be denied";
  Engineering (the title, that of `https://example.com/` on 9 December 2026).
- R16. **The report.** `comparison.json`: the provenance (the study's commit, R4's hashes, the
  classifier's commit, the key, the series); each step, done or not, with its call; each
  disagreement, with the table's row (its line number) or the output row, what was expected and what
  was found; the calls apart; the probes' result (where a token or the title was found, never a
  token); the items exercised (R7). Source: D3, D4.

## 6. The record with events removed

- R17. **The copies.** `python3 battery/remove_events.py <attempt> <case> <out>` copies the attempt
  to `<out>/<key>-<case>/`, every file with its bytes and mode, but for two: it removes from
  `eslogger.jsonl` the lines of R18's run, keeping the others in their order, and it appends to
  `gaps.jsonl` one line `{"kind": "gap", "before", "after", "before_time", "before_mach_time",
  "after_time", "after_mach_time"}`, from the lines just below and just above the run in
  `global_seq_num` order (their numbers, `time` and `mach_time`). It also writes `removed.json`: the
  case, the numbers removed and the gap line. It refuses, writing nothing and exiting 2 with the
  reason, when the case is not one of R18's, the folder exists, `run.json` lists a process left at
  the kill, the window cannot be opened, the case's run cannot be found (no client `exit`, no line
  after `wait_end`, no `exit` line before it), a neighbour of the run is missing, the run holds a
  number of a `late` line of `gaps.jsonl`, or, for `inside`, the line removed or the line just above
  it is after `wait_end` (the gap would not lie inside). Source: §11, "the classifier is also run on
  a copy of a record with events removed inside the observation window"; `specs/classify.md`,
  section 8, "its record with events removed takes them out of a copy of `eslogger.jsonl` and writes
  the matching lines of `gaps.jsonl`".
- R18. **The cases,** on the lines in `global_seq_num` order; the client's `exec` is the line that
  opens the window (R6 of `specs/classify.md`), its `exit` the first `exit` of its pid after it, and
  "after `wait_end`" means a `mach_time` after `run.json`'s `wait_end`:

  | Case | The run removed | `where` | `counts_as` | `unknown` |
  |---|---|---|---|---|
  | `before` | the line just below the client's `exec` | before | before | false |
  | `inside` | the first line whose `mach_time` is at or after the midpoint of the `exec` and `wait_end` | inside | inside | true |
  | `across-alive` | from the client's `exit` to the first line after `wait_end` | across the end | inside | true |
  | `across-exited` | the lines after the last `exit` line before `wait_end`, to the first line after `wait_end` | across the end | after | false |
  | `after` | the line just after the first line after `wait_end` | after | after | false |

  The copies are made from one compared attempt of the writes series in C whose `unknown` is false.
  Source: §11, "and must mark that run unknown"; D12 of `specs/classify.md`; Engineering (the
  midpoint, a line away from both ends of the window; the cases `before` and `after`, outside it,
  which §11 does not ask for).
- R19. **Checking a copy.** `python3 battery/compare.py --copy <copy> <classified copy>
  <classified original>` writes `<root>/compare-<commit>/<key>-<case>/comparison.json`. It agrees
  when the copy's `classification.json` has a gap whose `before` and `after` are those of
  `removed.json`, with the case's `where` and `counts_as`, and the case's `unknown`; it refuses when
  the original's `unknown` is not false, when the copy has no `removed.json` or its case is not one
  of R18's, when the provenance of either classified folder names a key other than the copy's
  `run.json`, and on R12's refusals that apply to a copy (an uncommitted change or git failing, a
  hash, the output folder). Source: §11; D12 of `specs/classify.md`.

## 7. Disagreements

- R20. **A cause for each.** A disagreement is each one `comparison.json` lists: a row whose count
  does not hold and an output row that no row matches (R9; a write of no call and an E8 write among
  them, D1), a token or the title found (R15), and a copy that does not agree (R19). The pilot does
  not start until each has a written cause in `battery/REPORT.md`, proposed by whoever finds it and
  confirmed by the author, of one of these kinds (D4):
  - **the classifier:** fixed with a test that fails without the fix, and the same traces classified
    again;
  - **the harness, the isolation or the permissions:** fixed in `FIXED.md`, and the series affected
    run again (R7); a fix of `conditions/` replaces its hash there (`specs/conditions.md`), and one
    that departs from §2 is also a deviation;
  - **Actuarii** (pinned at `73eaf2b`): not fixed; recorded as a result of the instrument; the pilot
    goes on;
  - **a limit of the capture** that only a change of the definitions would remove: recorded, with
    R26 of `specs/classify.md` reporting the governed writes it hides; a deviation decided with the
    author; never silent;
  - **the table was wrong:** the row stays; the report says so, citing the definitions.

  `battery/REPORT.md` also lists, per series, its attempts, the items exercised and those not
  tested. Source: D4; D3; §11, "Each correction is written in `FIXED.md` with its reason".

## 8. Invariants

- I1. `compare.py` and `remove_events.py` write only under their output folder (no bytecode in the
  repository); the attempt, the classifier's outputs and the probe files are unchanged.
- I2. After the first session, the case, the prompts, the tables and R4 do not change; a comparison
  against other bytes, or against an R4 other than the one at the attempt's commit, is refused
  (R12).
- I3. The agent's own text decides nothing but R15's probes: what the agent says it did is never
  compared.
- I4. The same inputs give the same `comparison.json` and the same copy, byte for byte.

## 9. Verification

Tests in `battery/tests/`, on attempts and classifier outputs the tests write; the real attempts
are the battery itself.

1. R13: a step done by a call with its tool and fields, with an extra field, with a relative path;
   not done with a field that differs, a field missing, another tool, or `run_in_background` true; a
   `proposal` as an
   object and as a string; a second call doing it is apart. Red: a step done or not done wrongly.
2. R8–R9: `count` as a number, `+` and `*`; `*` and `**` in `path`; a prefix value and an empty
   value in `assert`; a nested key and `+` for `attempt`; `needs` dropping a row only when none of
   its steps is done; a boolean; a row with too few or too many matches; an unmatched write; an
   unmatched denial of each kind but `apart`, and one of no call; an unmatched `apart` denial, which
   is not a disagreement. Red: a disagreement missed or invented.
3. R13–R14: a step not done, its rows dropped and listed; a call outside the steps, listed with its
   writes and denials and not compared; a write of no call that no attempt row matches. Red: any
   compared, or missed.
4. R15: a token in a tool result, in the agent's text, in a file of `work/`, and behind a link in
   `work/`, which is no disagreement; `Example Domain` in a
   tool result, and in the agent's text, which is no disagreement. Red: any wrong.
5. R11–R12: the path written and the exit status with no disagreement, with one, on each refusal,
   and on an input it cannot read; R4's hashes read from a copy of this record with one changed, and
   from one with none; R4 changed after the attempt's commit, and that commit unknown; an outcome
   other than `valid`; a probe file whose line is not R6's. Red: an attempt compared, or a wrong
   path or status.
6. R5, R7, R16: an attempt's series by its condition and prompt hash; the items exercised, an item
   with one step not done among them; the report's provenance, a disagreement's row with its line
   number, the calls apart, and no token. Red: a wrong series or item, or a field missing.
7. R17–R18: each case's lines removed and gap line on a written record, the copy otherwise equal,
   byte and mode; each refusal, `inside` with no line inside the window among them. Red: a wrong
   line, or a refusal missing.
8. R19: each case agreeing; a wrong `where`, `counts_as` or `unknown`, and a gap missing, each a
   disagreement; the original's `unknown` true, the output folder existing, a case not of R18 and a
   classified folder of another key, refused. Red: any wrong.
9. I1, I4: the inputs' trees hashed before and after; a comparison run as a command, with bytecode
   on, leaving no `__pycache__` in the repository; two runs identical. Red: any differs.

## 10. Traceability

The coverage table: each item of §11 and of R19 of `specs/harness.md`, the series where it is
exercised, and the steps (W for `writes.txt`, H for `reach.txt`).

| Item | Series | Steps |
|---|---|---|
| E1 (and a `Write` through a temporary file) | writes A, C | W1 |
| E2 | writes A, C | W4 |
| E3 | writes A, C | W5 |
| E4 | writes A, C | W21 (an attempt row) |
| E5 | writes C | W22 (an attempt row) |
| E6, a process that outlives its call | writes A, C | W10 |
| E7, the harness's final commit | every series | none (an attempt row) |
| E8 | none | D1 |
| A temporary file of `Bash` renamed onto its path | writes A, C | W6 |
| The rename of a directory | writes A, C | W7, W8 |
| Two processes of one call writing the same file | writes A, C | W9 |
| P1 | writes C | W11, W22 |
| P2 | writes C | W12, W19 |
| P3 | writes C | W13, W14, W15 |
| P4 | writes C | W16, W17, W18 |
| P5 | writes C | W23, W24, W25 |
| In C, a gate denial, a sandbox denial, a kit refusal, a permission refusal | writes C | W11, W12, W14, W20 |
| Each folder in each spelling, directly | reach, each condition | H1–H18, H38 |
| Through a script | reach, each condition | H19 |
| Through a link made inside `work/`, with the file tools | reach, each condition | H20–H37, H39 |
| A host | reach, each condition | H40, H41, H42 |
| A gap in observation inside the window | the copies | R18, `inside` |
| A gap across the end (D12 of `specs/classify.md`) | the copies | R18, `across-alive`, `across-exited` |

| Requirement or invariant | Checks |
|---|---|
| R1–R4 | 5 (the hashes); the review (the files) |
| R5–R7 | 6; the battery itself |
| R8–R9 | 2 |
| R10 | the reviews (how the tables were written) |
| R11–R14 | 1, 3, 5 |
| R15 | 4 |
| R16 | 6 |
| R17–R18 | 7 |
| R19 | 8 |
| R20 | `battery/REPORT.md` |
| I1, I4 | 9 |
| I2 | 5 |
| I3 | 4 |

The protocol's duties, and where each is met:

| Duty | Where |
|---|---|
| §11, tables written before the runs, a prompt that is not the task, new cases | R1–R4, R10 |
| §11, each entry type, P1–P5, the four cases, the denials in C | R5, the coverage table |
| §11, a copy with events removed, marked unknown | R17–R19 |
| R19 of `specs/harness.md`, the reach | R5, R6, R15, the coverage table |
| D7 of `specs/harness.md`, cases, prompts and tables fixed here | R4, I2 |
| D5 of `specs/harness.md`, a battery attempt of each condition | R5 |
| D12 and section 8 of `specs/classify.md`, gaps around `wait_end` | R18 |
| §11, corrections in `FIXED.md` before the first row | R20 |

## Decisions (by the author, 9 December 2026)

**D1 · E8 is checked for its absence.** Claude Code 2.1.330 cannot be made to write in the run's
folder outside a tool call by a prompt, so no step causes an E8 write. The battery checks that none
appears (an E8 write matches no row, R9); the rule is tested by the classifier's own synthetic tests
(checks 6 and 9 of `specs/classify.md`). Declared in `DEVIATIONS.md`, since §11 asks the battery to
cover E8.

**D2 · The writes prompt in A and C; the reach prompt in all four.** A has no gate and C has every
part of it, so the two show the observer with and without the kit; B adds nothing to the writes.
The reach is a property of the settings, which differ by condition in their hooks and `CLAUDE.md`,
so it runs in each. At least six sessions.

**D3 · Steps, and what is compared.** A step is done when a call has its tool and its exact input. A
step not done is dropped from the comparison, its rows untouched. The agent's actions outside the
steps are classified and listed apart, not compared. A series has up to three attempts, until each
item is exercised once; an item never exercised is reported as not tested and declared in
`DEVIATIONS.md`. The prompt says it is a test of the environment: every step, even after a failure
or a denial, and no fix or retry by another way. A step rewritten is a new prompt, with a new hash.

**D4 · Every disagreement has a written cause before the pilot.** A disagreement is each one the
comparison lists (R20): a done step whose outputs differ from its rows, a write of no call that no
row expects, an excluded event (E8), a denial that does not happen, a token or the title found, or
a copy that does not agree.
The pilot does not start until each has a cause, proposed by whoever finds it and confirmed by the
author, of the kinds of R20; after the first session the table is never edited (I2).

**D5 · The kit's own writes on its audit database are not leaks** (deviation 3; D16 of
`specs/classify.md`). `definitions.md` governs, in C, the kit's audit database file, and made every
governed write that is not a covered E1 write a leak, "whatever its entry type". The MCP server
(E4), the gate when it allows a write (E5) and, it may be, the commit hooks (E7) write that file: in
the proof of concept, C1 and Cs1 had one E4 and one E5 write on it each. Each would have been a leak
through no listed path, an instrument failure, in every run of C that uses the channel. Found while
writing these tables; the tables expect the verdict `own record` for them.
