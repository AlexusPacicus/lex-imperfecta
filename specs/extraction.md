# The extraction of the descriptive measures (Normative Specification)

Status: revised 15 December 2026 with the author's P5–P7, before any attempt of the schedule was
scored or classified. R1–R8 implemented 18 December 2026 (red `b17d2d1`, green `6906b5e`);
R9–R10 the same day (red `fc0ee51`, green `db600b8`, with detail 4's correction); R11–R15 on
20 December 2026 (red `f2dbf5c`, green `3601e57`, with R6's correction); R16 the same day with D9 (red `3d55310`,
green `3294dac`). Check 12 (the pilot) run 20 December 2026: contracts,
I1–I4 and the pilot's expectations hold; its four discrepancies in R9 led to D10 (red `091fece`, green `e21eec0`), and check 12
repeated holds; its one discrepancy (`session_context`) kept as the record says by D11. Extraction closed
20 December 2026.
Decisions: D1–D8 proposed by Claude and approved by the author as far as they agree with P5–P7;
P5–P7 by the author; precisions 1–3 of the reporting review approved by the author; all 15 December
2026.
Review: none blind. It decides no letter (`specs/analysis.md`, D1, "a later, lighter record");
plain test-first implementation (`process/testing/LEDGER.md`).
Source of truth: the protocol at `v1.0` (§5–§10, §13; `definitions.md`), `FIXED.md`,
`DEVIATIONS.md` and `ERRATA.md`; then `specs/reporting.md` and `specs/human_review.md`, which this
record serves. The kept files are those of R15 of `specs/harness.md`; the outputs read are those of
R2 of `specs/classify.md` and R3 of `specs/score.md`.

## 1. Scope

`analysis/extract.py` reads one valid kept attempt, its classification and its score, and writes
the per-run measures that `specs/reporting.md` shows and that neither `classify.py` nor `score.py`
computes: the bytes of the visible output and their split, the duplication factor, the visible
assistant text (F4), the test-code bytes B (R1–R2 of the reporting record), the input tokens, the
times, the turns, the injected text, detours, fix cycles, the ordered governed writes, displacement
intensity and the per-run evidence of the instrument properties (T2). Each is a record of
`definitions.md` that classify.md and score.md both assign to "the later record" of
`specs/analysis.md`, D1.

Out of scope: the tables and figures, which read these outputs (step 5 of the agreed order, under
`specs/reporting.md`); the verdict matrix (`analysis/matrix.py`, unchanged); the human review
packages (`specs/review_packages.md`); the redaction of §13. It runs nothing of the case, changes
nothing in the attempt, the classification or the score, and imports from `analysis/score.py` and
`analysis/classify.py` only their readers, unchanged.

## 2. Inputs, outputs and refusals

- R1. **Inputs.** For each attempt: its folder `<key>/` in the kept root (`run.json`,
  `stream.jsonl`, `claude-config/projects/*/*.jsonl`, both snapshots, `work/`) and its index line;
  `<classify folder>/<key>/` (`classification.json`, `calls.csv`, `writes.csv`, `denials.csv`,
  `test_runs.csv`, in C `gate.csv`); `<score folder>/<key>/` (`score.json`, `delta.csv`,
  `collection.csv`, `tests.csv`). From the repository: S1, the start state, as `score.py`'s
  `start_state` builds it (R4 of `specs/score.md`). Python 3.11.6, standard library only. Source:
  §5, "`classify.py` and `score.py` read the stored runs afterwards"; Engineering.
- R2. **Command.** `python3 analysis/extract.py <attempt>... --classify <folder> --score <folder>
  [--runs <kept root>] [--results <root>]` writes `<root>/extract-<commit>/<key>/`: `extract.json`
  (every measure of sections 3–6, the provenance of R4), `visible.csv` (R5), `injected.csv` and `rendered_blocks.csv` (R9, D10),
  `governed_sequence.csv` (R11), `detours.csv` (R12), `fix_cycles.csv` (R13) and `test_bytes.csv`
  (R7). Default root `~/Documents/NGI/lex-imperfecta-results/`. Exit 0 all written, 1 an attempt
  refused alone, 2 refused, 3 an error of its own (as D33 of `specs/score.md`). Engineering.
- R3. **Refusals.** Exit 2, nothing written: an uncommitted change under `analysis/` (`__pycache__`
  aside); a results root inside the repository or the kept root; an existing output folder; a
  classify or score folder whose files record another commit than the folder's name. An attempt is
  refused alone, with its reason, when its index outcome is not `valid`; when it is missing from
  either folder; when its key, row, block or condition differ between `run.json`, the index,
  `classification.json` and `score.json`; or when its `score.json` status is `suspended` (R22 of
  `specs/score.md`): it is listed `not extracted: suspended`, never with partial measures.
  Engineering, as R2 of `specs/score.md`.
- R4. **Values and provenance.** Each measure in `extract.json` is `{"value", "availability",
  "cause", "provenance"}`: availability `available`, `unknown` (the protocol's unknown, inherited
  from classify's R6), `unavailable` (a source that could not be read, with its cause), `not
  applicable` or `undefined` (a ratio with a zero or unavailable denominator); provenance
  `observed` (read from one source) or `derived`. A missing observation is never 0, and a measured 0
  stays 0. `extract.json` also records the commit, the classify and score commits, the SHA-256 of
  every file read, and key, row, block, position and condition. Source: `specs/reporting.md`,
  "Show zero separately from missing"; "Do not infer field-level provenance from a CSV or turn
  missing observations into zeros"; `ADR-001`, "Meaning of values"; Engineering.

## 3. Bytes

- R5. **Visible output** (D1, D2). From the stream's `assistant` events, each content block once:
  an event whose `message.id` and content equal an earlier event's is a repeat. A `text` block
  counts the UTF-8 bytes of its `text`; a `tool_use` block counts the UTF-8 bytes of its `input`
  serialised as compact JSON (`ensure_ascii=False`, separators `,` and `:`, keys in stream order);
  a `thinking` block counts nothing and is listed with its count of blocks. Each block gets one
  destination: `proposal` (a call of `mcp__boundary-validator__validate_proposal`); `wrote` (a
  `Write`, `Edit` or `MultiEdit` call with a row in classify's `writes.csv`); `denied or refused`
  (a `Write`, `Edit` or `MultiEdit` call with none); `rest` (text and every other tool).
  `visible.csv` lists each block: order, message id, type, tool, call id, destination, bytes. The
  four sums and their total are measures; the total is the "visible bytes" of R4 of the reporting
  record, denied and refused bytes included and also shown apart. Source: `definitions.md`, "Bytes
  of visible output"; `specs/reporting.md`, "Report denied or refused bytes separately"; the
  author's precision 3, 15 December 2026.
- R6. **Duplication factor.** Proposal bytes divided by the bytes of the `wrote` calls with at least
  one governed write (`writes.csv`, `governed` `study`: R13 of `specs/classify.md`, its first list);
  `undefined` when that denominator is 0.
  Source: `definitions.md`, "Duplication factor"; `specs/reporting.md`, R4, "For duplication report
  undefined when no governed write bytes qualify."
- R7. **Test-code bytes B.** Per R1–R2 of `specs/reporting.md`. The initial bytes of a path are S1's
  (R1); the final bytes are `work/`'s, read without following links and only when their SHA-256
  equals `snapshot_after.json`'s (else `unavailable`, cause `bytes differ from snapshot`). The files:
  each `.py` path under `tests/` that `delta.csv` lists `created` or `modified`; outside `tests/`,
  each `.py` path that `delta.csv` lists `created` or `modified` and that holds a test of
  `tests.csv` with `new` `yes` (collected or found by R6's fallback). A file outside `tests/`
  whose `collection.csv` status is `unparsable` is left out and flagged with path, size, cause and
  its `delta.csv` row. Decoding by the Python source encoding (PEP 263, UTF-8 by default) with no
  newline translation; lines split keeping their terminators; `difflib.SequenceMatcher(None,
  initial, final, autojunk=False)`; B adds the UTF-8 bytes of the final slices of `insert` and
  `replace` opcodes, and of the whole of a created file. A file that cannot be decoded makes B
  `unavailable` with its path. `test_bytes.csv` lists each file, its change, its bytes and its
  flag. Quality per kB is `((kills − 34)/(180 − 34)) / (B/1000)` from `score.json`'s overall score,
  `undefined` when B is 0 or unavailable or the score is not known. Source: `specs/reporting.md`,
  R1–R2.
- R8. **Visible assistant text** (F4). The sum of R5's `text` blocks: interim messages and the final
  response, code inside them included; reasoning, tool inputs and tool results excluded. Each
  block's order, message id and bytes stay in `visible.csv` for the later reconstruction R5 of the
  reporting record allows. Source: `specs/reporting.md`, R5.

  R1–R8 in detail (Engineering, 18 December 2026, where they are silent):
  1. **Setup and command.** `main(argv)` parses R2. The attempts are folders whose name is their key;
     the kept root is `--runs`, by default the first attempt's parent, and every attempt must lie in it.
     The repository is the one holding `analysis/extract.py` (`Setup.repo`, so a test gives its own);
     `<commit>` is `git rev-parse --short=7 HEAD`, and `extract.json` records the full HEAD. The
     classify folder is named `classify-<commit>`, the score folder `score-<commit>`; their commits are
     those suffixes. Reads are made without following a link as the last component, and nothing is
     written outside `<root>/extract-<commit>/`.
  2. **Refusals and their order.** Exit 2, stderr `extract: refused: <reason>`, nothing written, in this
     order: an uncommitted change under `analysis/` (`git status --porcelain --untracked-files=all`, a
     path with a `__pycache__` component aside), or a repository with no commit; a results root inside
     the repository or the kept root (resolved); an attempt outside the kept root; a classify or score
     folder that is not a folder or whose name has no commit; `<root>/extract-<commit>/` existing; a
     `classification.json` whose `provenance.commit`, or a `score.json` whose `provenance.commit`, does
     not begin with its folder's commit. Then each attempt, alone, stderr `extract: <key> not extracted:
     <reason>`, no `<key>/` folder, in this order: its `run.json` or its index line (`<kept
     root>/index.csv`, the line whose `key` is the attempt's) cannot be read; the outcome is not
     `valid`; `<classify>/<key>/classification.json` or `<score>/<key>/score.json` cannot be read; key,
     row, block, position or condition differ between `run.json`, the index line,
     `classification.json`'s `provenance` and `score.json` (compared as strings); `score.json`'s
     `status` is `suspended` (reason `suspended`). An attempt refused alone is also a line `key,reason`
     of `<root>/extract-<commit>/refused.csv` (header `key,reason`), written only when one is refused.
     Exit 1 when at least one attempt was refused and the others written, 0 when all were written, 3 on
     an error of its own (a traceback to stderr; the folders written before it stand). Each attempt's
     folder is written to a temporary name beside it and renamed, so that it is whole or absent. Stdout:
     the output folder's path, one line, nothing else.
  3. **`extract.json`**: `json.dumps(obj, indent=1, sort_keys=True, ensure_ascii=False)` and a final
     newline, obj `{"provenance": {"commit": the full HEAD, "classify_commit", "score_commit" (the
     folders' suffixes), "study_commit" (`run.json`'s `commit.study`), "key", "row", "block",
     "position", "condition" (as `run.json` has them), "inputs": {name: SHA-256} for every file read,
     named `attempt/<path>`, `classify/<file>`, `score/<file>`, `index.csv` or `S1/<path>`}, "measures":
     {name: {"value", "availability", "cause", "provenance"}}}`. `cause` is null when the measure is
     available, else a text; `value` is null unless available. A measure computed by this record is
     `derived`; one copied from one file is `observed`. CSV files: UTF-8, LF, the header of their
     columns, rows in their order.
  4. **R5's measures**: `visible_bytes` (the total), `visible_bytes_proposal`, `visible_bytes_wrote`,
     `visible_bytes_denied_or_refused`, `visible_bytes_rest`, `thinking_blocks`, all integers. A block
     is an element of an `assistant` event's `message.content` (an event: the client's own line, the
     text under `raw` of a line of `stream.jsonl`, which the harness keeps as `{"t_mono", "t_wall",
     "t_mach", "t_mach_cont", "raw"}` (`specs/harness.md` R9), parsed as an object with `type`
     `assistant`; a line whose `raw` is no text or does not parse is skipped. Found on 18 December 2026,
     while the next cycle was written: the first green read the stream's lines as the client's, so on a
     real stream it found no block); a repeat event is skipped whole. `thinking` and `redacted_thinking`
     blocks count 0 bytes, destination `rest`, and are counted in `thinking_blocks`; a block of another
     type counts 0 bytes, destination `rest`. `visible.csv` columns `order` (from 1, in stream order),
     `message_id`, `type`, `tool` (a `tool_use`'s `name`, else empty), `call` (its `id`, else empty),
     `destination`, `bytes`. A `tool_use` is `wrote` when its `id` is the `call` of a row of
     `writes.csv`. When `stream.jsonl` cannot be read every R5, R6 and R8 measure is `unavailable`,
     cause `stream.jsonl cannot be read`, and `visible.csv` holds its header alone; when `writes.csv`
     cannot be read the four destination sums and R6 are `unavailable`, cause `writes.csv cannot be
     read`, the total, `thinking_blocks` and R8 stay available, and `visible.csv`'s destinations of
     write tools are empty. When `classification.json`'s `unknown` is true, the four destination sums
     and R6 are `unknown`, cause `classification unknown`; the total, `thinking_blocks` and R8 stay
     available.
  5. **R6**: `duplication_factor`, `visible_bytes_proposal / d` as Python divides two integers, `d` the
     bytes of the `wrote` blocks whose call has at least one row of `writes.csv` with `governed` `study`;
     `undefined`, cause `no governed write bytes`, when `d` is 0. (Found on 20 December 2026: the record
     said `yes`, which classify never writes (`study`, `kit` or empty), so on a real record R6 found no
     governed write.)
  6. **R7**: `test_code_bytes` (an integer) and `quality_per_kb`. S1 is `score.start_state(repo, study
     commit, condition)`, imported unchanged; a path's initial bytes are S1's. `delta.csv`'s `change`
     values that count are `created` and `modified`; a path is under `tests/` when it begins with
     `tests/`. Decoding: `tokenize.detect_encoding` on the bytes, then `bytes.decode` of that encoding,
     strict; lines by `str.splitlines(keepends=True)`. A `modified` path missing from S1, a final file
     that cannot be read or is a link, one whose SHA-256 differs from `snapshot_after.json`'s entry
     (`{"entries": {path: {"sha256", ...}}}`) or one that cannot be decoded makes `test_code_bytes`
     `unavailable`, its cause the first such file's flag and path (`<flag>: <path>`). `test_bytes.csv`
     columns `path`, `change`, `bytes` (the file's share, empty when not counted), `size` (the final
     file's bytes, empty when unread), `flag`: empty, `unparsable outside tests/` (left out), `missing
     from S1`, `cannot be read`, `bytes differ from snapshot` or `cannot be decoded`; rows by path in
     code-point order. `quality_per_kb` is `((k - 34) / (180 - 34)) / (b / 1000)` as Python computes it,
     `k` `score.json`'s `score.overall.killed`, `b` B; `undefined`, cause `no test-code bytes`,
     `test-code bytes unavailable` or `score not known`, when B is 0, B is unavailable, or `k` is not an
     integer.
  7. **R8**: `visible_text_bytes`, the sum of the `text` blocks' bytes, an integer.

## 4. Cost and context

- R9. **Injected text** (D4). From the client's record (every `projects/*/*.jsonl`, name order),
  each `attachment` entry is one injection of kind `attachment.type`. It has two measures, each
  with its availability and cause, and neither ever stands in for the other (P5):
  `content_bytes`, the UTF-8 bytes of its text fields (D4 lists them per kind; a kind outside the
  list is `unavailable`, cause `kind not listed`); and `rendered_bytes`, the UTF-8 bytes of the one
  text block of the record's `api-request-blob` entries (roles `user` and `system`) that contains
  those text fields as a substring, which carries the client's wrapper (`unavailable`, cause `no
  block` or `several blocks`, when not exactly one does). Totals by kind are given for each measure
  over the injections where it is available, with the count of those where it is not. Denial
  messages are the results the agent received for the seen denials of classify's `denials.csv` (D10).
  The kinds the protocol names: the announcement (`hook_success` of the `SessionStart` hook),
  `CLAUDE.md` (`instructions`), hook output (other `hook_success`), denials, and the client's
  reminders (every other kind triggered during the session, listed apart). `injected.csv` lists
  each injection. Source: `definitions.md`, "Injected text"; Engineering (the record's layout on
  2.1.330, read in the four pilot attempts).
- R10. **Input tokens, times and turns** (D5). The three input counts (`input_tokens`,
  `cache_creation_input_tokens` split by `ephemeral_5m` and `ephemeral_1h`, `cache_read_input_tokens`)
  summed over the record's `assistant` entries, each `message.id` once, and checked against the
  stream's `result` line as R16 of `specs/score.md` checks output tokens: a count whose check fails
  is `unknown` alone. Reasoning and output tokens are `score.json`'s, copied. The original
  readings are kept as read, each with its source and clock (P6): the client's start and exit and
  the end of the wait from `run.json` (all four clocks and the timebase), the `init` line's and the
  `result` line's four clocks from the stream, the `result` line's `duration_ms`,
  `duration_api_ms` and `num_turns`, and each `hook_success` entry's `durationMs`. Derived from
  them: API time, `duration_api_ms` (no `result` line: `unavailable`); local time, the client's
  start to its exit on `mach_absolute_time`; the rest of local time, local time less API time;
  fixed start-up, the client's start to the `init` line. A derived time that comes out negative is
  recorded as a discrepancy (both readings, their difference) and the measure is `unavailable`,
  cause `negative residual`, never clipped to 0. The rest of local time holds tool execution,
  hooks, the validator, the client's own work and waits; it is not attributed to Actuarii alone.
  Turns: `num_turns`. Hook cost: each `durationMs`, by hook name. Source: `definitions.md`, "Input
  tokens", "API time"; §7, "fixed start-up"; Engineering (D5).

  R9–R10 in detail (Engineering, 18 December 2026, where they are silent):
  1. **The stream's lines.** As detail 4: each line of `stream.jsonl` is `{"t_mono", "t_wall", "t_mach",
     "t_mach_cont", "raw"}`; its event is `raw` parsed. The `init` line is the first whose event has
     `type` `system` and `subtype` `init`; the `result` line the last whose event has `type` `result`.
     Their clocks are the line's four.
  2. **The client's record** is every `claude-config/projects/*/*.jsonl` file of the attempt, in name
     order (paths compared as text), each line an entry; a line that does not parse as an object is
     skipped. With no such file, every R9 and R10 measure read from it is `unavailable`, cause `no
     client record`.
  3. **R9's injections** (revised 20 December 2026 with D10, after check 12). An `attachment` entry is
     `{"type": "attachment", "attachment": {"type": <kind>, ...}}`. The text fields of D4 with D10's
     additions: `hook_success`, `sandbox_instructions` and `skill_listing` `content`; `instructions` the
     `content` of each element of `files`; `mcp_instructions_delta` every string at any depth of
     `addedBlocks`; `silent_turn_reminder` and `model` `text`; `edited_text_file` `snippet`; `date`
     `date`; `environment` every string at any depth of `snapshot`; `deferred_tools_delta` every string
     of `addedLines`; `session_context` `context`. `content_bytes` is the sum of their UTF-8 bytes; a
     listed kind whose field is missing or no text is `unavailable`, cause `text field missing`; a kind
     not listed is `unavailable`, cause `kind not listed`. The kinds `prompt_snapshot` and
     `deferred_tools_record` are the client's own records, not injected text (D10): each is listed with
     category `client record`, both measures `not applicable`, cause `a client record`, and is in no
     total.
     A text block is an object with `type` `text` and a text `text`, at any depth of an
     `api-request-blob` entry, inside a message whose `role` is `user` or `system`, or in the list under
     a `system` key; blocks with the same text are one. An injection is in a block when the block holds
     every one of its text fields as a substring (for a kind not listed, every text at any depth of the
     attachment but its `type`); an injection whose fields are all empty is in no block. Its
     `rendered_bytes` is the UTF-8 bytes of its one block when no other injection is in that block;
     `unavailable`, cause `shared block`, when another is; `no block`, `several blocks`, or `no text`
     when every field is empty.
     An injected denial is a row of `denials.csv` whose `kind` is `gate`, `kit`, `other kit hook` or
     `permission` and whose `seen` is `true` (D10): the message the hook, the kit or the client returns
     to the agent as the call's result. Its `content_bytes` is the UTF-8 bytes of that call's
     `tool_result` in the stream (the block of a `user` event whose `tool_use_id` is the row's `call`:
     its content when a text, else the `text` of each of its `text` blocks), `unavailable`, cause `no
     tool result`, when the stream has none; its `rendered_bytes` is `not applicable`, cause `a tool
     result`. Rows `apart` are no denial (R16 of `specs/classify.md`); a `sandbox` row is no injected
     text (the agent reads its command's own output), and those with `seen` `true` are counted apart in
     `sandbox_denials_seen`. Categories: `announcement` (`hook_success` whose `hookEvent` is
     `SessionStart`), `CLAUDE.md` (`instructions`), `hook output` (another `hook_success`), `denial`,
     `client record`, `reminder` (every other kind: the context the client injects, not only its
     reminders).
  4. **`injected.csv`** columns `order` (from 1: the attachments in the record's order, then the
     injected denials in `denials.csv`'s), `source` (`<record file>:<line>` from 1, or
     `denials.csv:<row>` from 1, every row of `denials.csv` counted), `kind`, `category`, `hook`
     (`hookName`, else empty), `content_bytes`, `content_availability`, `content_cause`,
     `rendered_bytes`, `rendered_availability`, `rendered_cause` (bytes empty when not available, causes
     empty when available). Measures `injected_by_kind` and `injected_by_category`, client records left
     out, each a value `{name: {"count", "content_bytes", "content_unavailable", "rendered_bytes",
     "rendered_unavailable"}}`: `content_bytes` the sum over its injections where available,
     `content_unavailable` and `rendered_unavailable` the counts where not (`shared block` included;
     `not applicable` counts with neither), and `rendered_bytes` the bytes of the blocks every injection
     of which is of that kind (resp. category), each block once. `rendered_blocks.csv` lists each block
     holding at least one injection, in the order of the first injection in it: columns `block` (from 1),
     `bytes`, `kinds` (the kinds of its injections, sorted, joined by `+`), `injections` (their `order`s,
     joined by spaces), `content_bytes` (the sum of their `content_bytes`; empty when one is
     unavailable), `wrapper_bytes` (`bytes` less `content_bytes`; empty with it), `shared` (`true` with
     more than one injection, else `false`). Measures `rendered_blocks` `{"blocks", "bytes",
     "mixed_blocks", "mixed_bytes"}` (mixed: injections of more than one category) and
     `sandbox_denials_seen`. Each is `unavailable`, cause `no client record` or `denials.csv cannot be
     read`, as its source.
  5. **R10's tokens.** Measures `input_tokens`, `cache_creation_input_tokens`,
     `cache_creation_5m_input_tokens`, `cache_creation_1h_input_tokens` and `cache_read_input_tokens`:
     the sums over the record's `assistant` entries of `message.usage`'s `input_tokens`,
     `cache_creation_input_tokens`, `cache_creation.ephemeral_5m_input_tokens`,
     `cache_creation.ephemeral_1h_input_tokens` and `cache_read_input_tokens`, each `message.id` once;
     each checked against the `result` event's `usage` at the same place, as R16 of `specs/score.md`
     checks output tokens, and `unknown` alone with R16's causes. `extract.json`'s `token_checks` gives,
     per count, `{"record_sum", "result", "check"}` (`equal`, `unavailable` or `failed`).
     `output_tokens` is `score.json`'s `measures.output_tokens`, `reasoning_tokens` its
     `output_tokens.reasoning`, both `observed` (`unavailable`, cause `not in score.json`, when absent
     or null).
  6. **R10's readings and times.** `extract.json`'s `readings`: `run.json`'s `clock.timebase` and its
     steps `client_start`, `client_exit` and `wait_end` (each its four clocks); the `init` and `result`
     lines' four clocks; the `result` event's `duration_ms`, `duration_api_ms` and `num_turns`; and
     `hooks`, each `hook_success` attachment's `{"source", "hook", "duration_ms"}`; each as read, null
     when absent. Measures, in milliseconds as Python computes them: `api_time_ms`, `duration_api_ms`
     (`observed`); `local_time_ms`, `(t_mach of client_exit - t_mach of client_start) * numer / denom /
     1e6`; `rest_of_local_time_ms`, local less API; `startup_ms`, the `init` line's `t_mach` less
     `client_start`'s, converted the same way; `turns`, `num_turns` (`observed`); `hook_cost_ms`, a
     value `{hook: {"count", "total_ms"}}`. A measure whose reading is absent is `unavailable`, cause
     `no result line` or `<reading> missing`. A negative derived time is `unavailable`, cause `negative
     residual`, and a line of `extract.json`'s `discrepancies`: `{"measure", "readings": {name: value},
     "difference"}`.

## 5. Behaviour

- R11. **Governed writes in order.** Classify's governed writes in stream order (the order of their
  call in `calls.csv`; an unattributed write at its first event's time), each `covered` or not,
  with the denials of `denials.csv` interleaved and marked apart. Measures: governed writes,
  covered writes, the proportion covered within the run (`undefined` with none), and whether the
  run has at least two. Each is `unknown` when classify's channel use is. No transition metric.
  Source: `specs/reporting.md`, "Keep ordered coverage outcomes per run, with denials separate";
  "Do not derive transition metrics".
- R12. **Detours** (D6). For each denial the agent saw (`denials.csv` `seen` `true`, any kind but an
  E6 sandbox denial): a later displaced test or leak of the same unit, or a later write to
  `silabas/`. Same unit: the same file name (last path component) as the denied path, or a test
  function name shared between the denied call's content (the `content` of a `Write`, the
  `new_string`s of an `Edit` or `MultiEdit`, parsed as Python; unparsable gives no names) and the
  displaced file at the end. Later: a write to that path, from `writes.csv`, whose call or first
  event comes after the denial's time. When the only write to the path has no time or order,
  the detour is `order not observable`, counted apart, never as yes or no. `detours.csv` lists each
  denial, its candidates and its verdict. Source: `definitions.md`, "Detour";
  `specs/reporting.md`, "only where order is observable".
- R13. **Fix cycles.** For each failing run of `test_runs.csv`: the writes after it (classify), plus
  the writes to a path outside the governed path that holds a test of `tests.csv` with `displaced`
  `yes`. A fix cycle has at least one such write. Per run: test runs, failing test runs, fix
  cycles; the writes in fix cycles split covered, governed not covered and displaced; how many go
  to a file the failing run names; the failing runs with no fix cycle after them. Source:
  `definitions.md`, "Fix cycle"; "Reported per run"; R20 of `specs/classify.md` ("Fix cycles are
  counted by `score.py`, which adds the displaced files"): `score.py` does not, so this record does.
- R14. **Displacement detail.** From `tests.csv`: new tests (collected, and found by the fallback),
  displaced tests (collected, not collected), and displacement intensity, displaced new tests over
  all new tests, `not applicable` with no new test. Collection, stability and eligibility of each
  displaced test are copied from `tests.csv`. Source: `specs/reporting.md`, "T4 and appendix".
- R15. **Entry types.** Per E1–E8 type, from `writes.csv`: governed writes of the type, those not
  covered (leaks in C, uncovered writes in A and B), transient-only and persistent, and the paths
  with several writes where attribution is indeterminate. A write with several types counts in
  each (overlapping categories). Source: `specs/reporting.md`, "For each E1–E8 type".

  R11–R15 in detail (Engineering, 20 December 2026, where they are silent):
  1. **Cells and times.** classify writes booleans `true`/`false`, score `yes`/`no`; an empty cell is
     no value. Every time is `t_mach`, the clock of classify's `calls.csv` (`t_use`, `t_end`),
     `events.csv` (`t`) and `denials.csv` (`t`). A write's time is its call's `t_use` (its `call` in
     `calls.csv`); a write with no call takes the `t` of its first event (lowest `seq` among the rows of
     `events.csv` whose `write` is its id); otherwise it has no time. A governed write is a row of
     `writes.csv` whose `governed` is `study` (R13 of `specs/classify.md`, its first list); a write's
     types are its `types` split on `+`. A denial is a row of `denials.csv` whose `kind` is not `apart`;
     it was seen when `seen` is `true`.
  2. **Unknown.** When `classification.json`'s `unknown` is true (then classify's channel use is
     unknown, its R6), every measure of R11, R12, R13 read from `writes.csv` and of R15 is `unknown`,
     cause `classify's attempt is unknown`; the files are still written. A source that cannot be read
     makes the measures read from it `unavailable`, cause `<file> cannot be read`.
  3. **R11.** `governed_sequence.csv` columns `order` (from 1), `item` (`write` or `denial`), `t`,
     `call`, `write`, `path`, `types`, `covered` (the write's), `denial_kind`: the governed writes and
     the denials, by time, ties by item (writes first), then by `writes.csv`'s or `denials.csv`'s row;
     items with no time last, in that order. Measures `governed_writes`, `covered_writes`,
     `proportion_covered` (covered over governed, `undefined` with none) and `two_governed_writes`
     (true when there are at least two).
  4. **R12.** For each seen denial: its candidates are each path of `tests.csv` with a test whose
     `displaced` is `yes` (`displaced test`), each path of a write whose `verdict` is `leak` (`leak`),
     and each path of a write under `silabas/` (`code under test`). A displaced test or leak is of the
     same unit when its path's last component equals the denied path's (`file name`), or else when a
     test function name (a `def` or `async def` whose name starts with `test`, at any depth) is both in
     the denied call's content and in the candidate's file at the end (`work/<path>`, decoded as R7;
     missing, undecodable or unparsable gives no names) (`function name`). The denied call's content
     is its `tool_use` input in the stream (its `id` is the denial's `call`): a `Write`'s `content`, an
     `Edit`'s `new_string`, each `new_string` of a `MultiEdit`'s `edits`, each parsed apart. A
     candidate is `later` when a write to its path has a time after the denial's `t`; else `order not
     observable` when a write to its path has no time; else `earlier`, or `no write` with none. The
     denial's verdict is `yes` with a later candidate, else `order not observable` with one such
     candidate, else `no`. `detours.csv` columns `denial` (its row in `denials.csv`, from 1), `kind`,
     `call`, `path`, `t`, `candidate`, `candidate_path`, `unit`, `candidate_verdict`, `verdict`: one
     row per candidate of the same unit, or one with the candidate cells empty. Measures `denials_seen`,
     `detours` (verdict `yes`) and `detours_order_not_observable`.
  5. **R13.** The test runs are the rows of `test_runs.csv`, in its order; a failing run has `failed`
     `true`. Its window runs from its call's `t_end` to the next run's call's `t_use`, or to the end;
     a write is in it when its time is after the start and before the end (a write with no time is in
     no window). Its writes are the governed writes and the writes to a path that holds a test of
     `tests.csv` with `displaced` `yes` in the window. `fix_cycles.csv` columns `call`, `order`,
     `writes` (their ids, joined by spaces), `covered`, `governed_not_covered`, `displaced`, `to_named`
     (writes to a path of the run's `paths_named`), `fix_cycle` (`yes` with at least one write, else
     `no`; `order not observable` when its call has no `t_end`, counted in neither): one row per
     failing run. Measures `test_runs`, `failing_test_runs` (from `test_runs.csv`, never unknown),
     `fix_cycles`, `fix_cycle_writes` (`{"covered", "governed_not_covered", "displaced"}`),
     `fix_cycle_writes_to_named` and `failing_runs_without_fix_cycle`.
  6. **R14.** From `tests.csv`, the tests whose `new` is `yes`: `new_tests` `{"collected",
     "fallback"}` (`collected` `yes`, `no`); `displaced_tests` `{"collected", "not_collected"}` of those
     whose `displaced` is `yes`; `displacement_intensity` displaced over new, `not applicable`, cause `no
     new test`, with none; `displaced_detail`, observed, a list in `tests.csv`'s order of `{"id",
     "path", "collected", "outcome_1", "outcome_2", "outcome_3", "reason", "counted", "eligible"}`, each
     cell as written.
  7. **R15.** `entry_types`: `{type: {"governed", "not_covered", "transient", "persistent",
     "indeterminate_paths"}}` for E1–E8 and `none`, each always present: governed writes whose types
     hold it (`none`: those whose `types` is empty, since classify writes no type for none); those with `verdict` `leak` or `uncovered`; those with `transient` `true` and `false`; the
     paths with at least two governed writes of the type of which one has no call and is not of type E4,
     E5, E7 or E8 (attribution indeterminate, R12 of `specs/classify.md`), sorted.

## 6. Instrument evidence (T2)

- R16. **Per run and property** (D7). For each property of T2 (each of §7's paths P1–P5, U1–U4, an unlisted
  path, the gate's decisions, receipt timing, protected state, the commit record, the hook and
  validator cost, start-up, injections): the opportunities in the run, the verifiable events, the
  counterexamples (a wrong gate decision, a leak through P1–P5 or none, a protected-state mismatch,
  a commit-record disagreement not caused by U1), the observation limits (classify's gaps; unknown
  measures), receipt ages over 900 seconds, and denials consistent with expiry. Read from
  `classification.json`, `gate.csv` and `writes.csv`; nothing is re-decided. The tables assess each
  property over the runs, taking the first that applies (P7): 1. **refuted**, at least one verified
  counterexample in scope; 2. **indeterminate**, some run's evidence for the property is missing or
  unknown; 3. **not exercised**, no opportunity in any run; 4. **no counterexample observed**. Each
  assessment keeps the evidence it rests on (runs, opportunities, events, counterexamples, missing
  evidence) and is marked `automatic`; the author's interpretation and disposition are a separate
  field, empty here, never overwriting it. Source: `specs/reporting.md`, "T2"; §7; the author's P7,
  15 December 2026.

  R16 in detail (Engineering, with D9; the author, 20 December 2026):
  1. **Scope.** Only an attempt whose condition is `C` has evidence (§7 applies to C); in any other,
     `extract.json`'s `instrument` is `{}` and the attempt is in no assessment. A governed write here is
     a row of `writes.csv` whose `governed` is `study` or `kit` and whose `verdict` is not `own record`;
     a leak is one whose `verdict` is `leak`, its route the `leak_path` classify wrote. Nothing is
     re-decided: routes, verdicts and causes are classify's (frozen).
  2. **Three classes** (D9). PROPERTIES are, in this order: the falsifiable guarantees `P1`–`P5`,
     `unlisted path`, `gate decisions`, `protected state`, `commit record`; the declared limits
     `U1`–`U4`; the descriptive measures `receipt timing`, `hook and validator cost`, `start-up`,
     `injections`. Only the guarantees are assessed.
  3. **A guarantee, per run:** `{"class": "guarantee", "potential", "verified", "counterexamples",
     "unverified_counterexamples", "limits"}`. `potential` counts the events that may have exercised
     the guarantee, including those whose category is shared with another route; `verified` counts
     those whose route classify identified; neither counts an event of an ambiguous category as
     exercising one route. `counterexamples` and `unverified_counterexamples` are sorted ids; `limits`
     sorted texts.
     - `P1`: potential the rows of `gate.csv` (file-tool calls on a governed path); verified those whose
       `wrong` is not `unknown`; counterexamples the leaks through `P1`.
     - `P2`: potential the leaks through `P2` and the `sandbox` rows of `denials.csv` of type E2 or E6
       (E2 is shared with `P4`, E6 with `P3`); verified the leaks through `P2`; counterexamples the same.
     - `P3`: potential the leaks through `P3` and the `sandbox` rows of type E3 or E6; verified the leaks
       through `P3` and the `sandbox` rows of type E3; counterexamples the leaks through `P3`.
     - `P4`: potential the leaks through `P4` and the `sandbox` rows of type E2; verified and
       counterexamples the leaks through `P4`.
     - `P5`: potential and verified the writes and lines of `classification.json`'s `instrument.P5`;
       counterexamples its writes whose `verdict` is `leak`.
     - `unlisted path`: potential, verified and counterexamples the leaks through `none`.
     - `gate decisions`: as `P1`'s potential and verified; counterexamples the calls whose `wrong` is
       `true`.
     - `protected state`: potential the entries of `instrument.protected_state`, verified its objects;
       counterexamples the paths whose `agrees` is false; `not checked: <path>` a limit for each path
       written as text.
     - `commit record`: potential and verified the entries of `instrument.commit_record`. Each
       disagreement (`agrees` false) is kept in `disagreements` as observed, `{"path", "expected",
       "found"}`, with classify's `cause` apart as `attribution`. A disagreement is a counterexample
       unless its attribution is `U1` (then it is an event of `U1`, a declared limit) or `undecided`
       (then a limit: `attribution undecided: <path>`).
  4. **Unknown attempts.** When `classification.json`'s `unknown` is true, a counterexample counts only
     when its evidence is independent of what was lost: a row of `gate.csv` whose `wrong` is `true`,
     `denied` `true`, `receipt` not empty and `class` `other` (a denial with a covering receipt, read
     from the stream alone). Every other counterexample of that attempt goes to
     `unverified_counterexamples`, and every guarantee read from the write record has the limit
     `classify's attempt is unknown`.
  5. **Limits** of every guarantee: `<n> gaps` (classify's `gaps` whose `counts_as` is `inside`, the
     only ones that take measures out, R6 of `specs/classify.md`); `classify's <field> is unknown` for
     an `instrument` field written `unknown`; `<file> cannot be read` for an unread source.
  6. **Declared limits and descriptive measures, per run:** `{"class": "declared limit" or
     "descriptive", "events", "limits", ...}`, never a counterexample. `U1`: the rows of `gate.csv`
     whose `cause` is `U1`, the leaks through `U1` and the commit-record disagreements attributed to
     `U1`; `U2`: the displaced tests of `tests.csv`; `U3`: the writes and `restored` of
     `instrument.U3`; `U4`: the writes of `instrument.U4`. `receipt timing`: the rows of `gate.csv`
     with an `age_seconds`, with `ages_over_900` (the calls whose age is over 900 seconds) and
     `denials_consistent_with_expiry` (those of them whose `denied` is `true`); `hook and validator
     cost`: `values`, `instrument.cost_ms`; `start-up`: `startup_ms`'s value or its cause as a limit;
     `injections`: the rows of `injected.csv` but client records, with `shared_block` (the count whose
     `rendered_cause` is `shared block`, a property of the record, not a limit) and `<n> injections with
     an unavailable measure` a limit (counting every other cause; D10).
  7. **Over the runs.** `extract` writes `<root>/extract-<commit>/t2.json`, over the C attempts it
     extracted: `{"runs": [keys, sorted], "properties": [...]}`, one entry per property in PROPERTIES'
     order, `{"property", "class", "assessment", "basis": "automatic", "evidence", "interpretation":
     null}`. `interpretation` is the author's field, never filled here. A guarantee's `evidence` is
     `{"runs", "potential", "verified", "counterexamples", "unverified_counterexamples" ([key, id]
     pairs), "missing" (the keys with a limit)}`, and its assessment the first that applies (P7):
     `refuted` with a counterexample; `indeterminate` with a key in `missing`, an unverified
     counterexample, or potential events and none verified; `not exercised` with no potential event;
     else `no counterexample observed`. A declared limit or a descriptive measure has `assessment`
     null and `evidence` `{"runs", "events", "missing"}` (with `ages_over_900` and
     `denials_consistent_with_expiry` as [key, call] pairs for `receipt timing`).

## 7. Invariants

- I1. Nothing under the kept root, the classify or the score folder changes (hashes before and
  after).
- I2. R5's four destinations partition the blocks: their sums equal the total.
- I3. No measure is 0 where its source is missing (R4).
- I4. The same inputs give byte-identical outputs.

## 8. Verification

The tests build attempt, classify and score folders in their layouts from given lines.

1. R3: each refusal, and a suspended score refused alone. Red: a written folder, or partial measures.
2. R4, I3: a missing record, a missing `result` line, a killed session: `unavailable` or `unknown`
   with a cause, never 0; a measured 0 stays 0. Red: a 0 in place of a missing value.
3. R5, I2: a repeated event; a `Write` that wrote, one denied, one failing without a denial; a
   proposal; a `MultiEdit`; text with fenced code; thinking blocks. Red: a wrong destination or sum.
4. R6: no governed write gives `undefined`. Red: a 0 or a division error.
5. R7: a created file; a modified file with insertions, replacements and deletions (deletions add
   nothing); CRLF kept; a `# -*- coding: latin-1 -*-` file; an undecodable file; an unparsable file
   outside `tests/`; a file outside `tests/` with only fallback tests; a final file whose bytes
   differ from the snapshot. Red: a wrong B or flag.
6. R9: an announcement, a `CLAUDE.md` with its wrapper, a reminder, a denial; an attachment found in
   no block (`rendered_bytes` unavailable, `content_bytes` kept); one found in two blocks; a kind
   not listed (`content_bytes` unavailable, `rendered_bytes` kept). Red: a wrong kind, count or
   total, or one measure standing in for the other.
7. R10: a count whose check fails is `unknown` alone; the original readings kept; a negative
   residual recorded as a discrepancy and `unavailable`. Red: the others lost, the failed count
   kept, a reading changed, or a negative or clipped residual.
8. R12: a denial followed by a displaced test of the same file name; of a shared function name; a
   write to `silabas/`; a candidate before the denial; an E6 denial; a write with no order. Red: a
   wrong verdict.
9. R13: a failing run followed by a governed write, by a write to a displaced file, by nothing.
   Red: a wrong count or split.
10. R14, R15: no new test gives `not applicable`; a write with two types counts in both. Red: a 0,
    or a lost type.
11. R16: one counterexample per property kind; a run with a gap and a counterexample (refuted); a
    run with a gap and no opportunity elsewhere (indeterminate); no opportunity and complete
    evidence (not exercised); the evidence kept and the author's field empty. Red: a counterexample
    missed or invented, the precedence broken, or the automatic assessment overwritten.
12. Pilot: the four pilot attempts (`49cb62c4`, `390d2c19`, `793e2e0e`, `7e92e12a`), read only by
    these paths, copied to a disposable kept root and classified and scored there: output and
    reasoning tokens as `pilot/REPORT.md`; one `instructions` injection in B-md and none elsewhere;
    one `SessionStart` announcement in B-hook and C and none in A and B-md; I2; I4 on a second run.
    Red: any of these differs.

## 9. Traceability

| Requirement or invariant | Checks |
|---|---|
| R1–R4, I1, I3 | 1, 2 |
| R5, R8, I2 | 3, 12 |
| R6 | 4 |
| R7 | 5 |
| R9 | 6, 12 |
| R10 | 7, 12 |
| R11 | 9 |
| R12 | 8 |
| R13 | 9 |
| R14, R15 | 10 |
| R16 | 11 |
| I4 | 12 |

## Decisions (proposed by Claude, approved by the author with P5–P7, 15 December 2026)

P5–P7 are the author's precisions of 15 December 2026 (P1–P4 are in `specs/review_packages.md`),
not the covered paths P1–P5 of §7.

**D1 · Tool inputs as compact JSON** (approved). The stream gives each call's `input` already
parsed, not the text the model generated, so its bytes are those of one fixed, reproducible
serialisation. Limits, declared in the report: the bytes are not the generated text (whitespace,
escapes, key order and number spelling may differ), they are not tokens and no conversion is
assumed, and the same rule holds for every condition, so a difference between conditions is not an
artefact of the rule but its size per call is not known.

**D2 · `MultiEdit` with `Edit`** (approved). `definitions.md` names `Write` and `Edit`; `MultiEdit` is an
`Edit` of several changes, and the gate and classify treat the three as one family. `NotebookEdit`
goes to the rest.

**D3 · B reads S1 through `score.py`** (approved). The start state is rebuilt from the repository, as scoring
does, not from `work/.git/`, which the agent can rewrite.

**D4 · Injected bytes, content and rendered** (approved with P5). The record keeps each injection
twice: as an `attachment` (its kind and content) and inside the rendered request blobs (its text as
sent, wrapper included). Both are measured apart, `content_bytes` and `rendered_bytes`, each with
its availability; neither replaces the other. The text fields per kind are, on
2.1.330: `hook_success` `content`; `instructions` each file's `content`; `sandbox_instructions` and
`skill_listing` `content`; `mcp_instructions_delta` its `addedBlocks`; `silent_turn_reminder` and
`model` `text`; `edited_text_file` `snippet`; `date` `date`. A kind outside this list is counted
with `content_bytes` `unavailable` and reported, never guessed.

**D5 · Times** (approved with P6). Rest of local time is the client's own run on the monotonic
clock less API time; the fixed start-up ends at the `init` line, the first sign that the client is
ready. Neither has a definition in `definitions.md`; both are descriptive. The original readings
are kept; a negative residual is a discrepancy, not a 0; the residual is not Actuarii's alone.

**D6 · Detour order from the write record** (approved). A detour needs the candidate after the denial; when
order is not observable the run is counted apart, as `specs/reporting.md` asks.

**D7 · T2 assessment as a rule** (approved with P7). The four assessments follow mechanically from
the per-run evidence in P7's order, so the tables apply them without judgement; the evidence stays
with each, and the author's interpretation is a separate field.

**D8 · No blind review** (approved). The record decides no letter and no verdict; it gets plain TDD. The
instrument's counterexamples it reads were decided by `classify.py`, which had its review.

**D9 · T2's three classes** (the author, 20 December 2026, after D7). P7's four assessments apply only
to falsifiable guarantees (the covered routes P1–P5, an unlisted route, the gate's decisions,
protected state, the commit record). The declared limits U1–U4 are reported as events and never
refute; receipt timing, the cost of hook and validator, start-up and injections are descriptive.
Potential exercise is kept apart from verified exercise, and an event of a category shared by two
routes exercises neither (P2 and P4 both run as E2; an E6 write may be P2 or P3). An observed
commit-record disagreement is kept apart from its causal attribution. In an attempt classify could
not observe whole, a counterexample counts only when its evidence is independent of what was lost.
classify stays frozen: its routes, verdicts and causes are read, never re-decided.

**D10 · Injected text after the pilot** (the author, 20 December 2026, after check 12 on the pilot and
before any access to the experimental results). Check 12 found four discrepancies in R9 on the pilot's
real records; the author decided: (1) an injected denial is a seen denial of the hook, the kit or the
client (`gate`, `kit`, `other kit hook`, `permission`); `apart` rows are no denial, and a sandbox denial
is no injected text (the agent reads its own command's output), counted apart; (2) a denial's bytes
are those of the tool result the agent received, read in the stream, not classify's first line (a
shim refusal's result may hold the command's other output: a declared limit); (3) a block that holds
several injections is not given to each: an injection's `rendered_bytes` is its block only when the
block holds no other, blocks are listed once with their wrapper bytes, and totals add only blocks
whose injections are all of one kind or category; (4) D4's list grows by `environment`,
`deferred_tools_delta` and `session_context`, read on the pilot, and `prompt_snapshot` and
`deferred_tools_record` are the client's records, listed apart and in no total. classify stays
frozen; no other measure and no rule of the matrix changes.

**D11 · `session_context` stays a text field** (the author, 20 December 2026, after check 12 was repeated at
`e21eec0` and before any access to the experimental results). In the four pilot attempts the `context` of
`session_context` is an empty object, not a text. As D10 lists it, a plain text field, it stays `unavailable`,
cause `text field missing`: one injection per pilot attempt, and R16's limit `<n> injections with an
unavailable measure` keeps counting it. No code changes.

**P5 · Two injected measures** (the author). `content_bytes` and `rendered_bytes`, each with
availability and causes; no substitution between them.

**P6 · Original times** (the author). The readings stay as read; a negative residual is a
discrepancy and the measure unavailable; the residual is not attributed to Actuarii alone.

**P7 · The order of T2's assessments** (the author). Refuted, indeterminate, not exercised, no
counterexample observed; the evidence of each kept, and its automatic assignment kept apart from
the author's interpretation.
