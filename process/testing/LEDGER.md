# TDD ledger of `scripts/tests`

Each test of `test_spec_case.py`: the item of `specs/case.md`, section 7, it checks; what it
catches; its red; and the fault seeded after green that must turn it red, and it alone. Commands
are written as they were run; since the tidy-up of 5 December 2026 the tooling is in
`process/testing/`.

**Red.** Run against the interface skeleton (`prepare_case.py` and `split_tests.py` that write
nothing and find no breach): `pytest scripts/tests` gives 41 failed, 2 passed, on 5 December 2026.
A test is red for its intended reason when it fails in its own assertion, or on reading the very
output it checks, which the skeleton does not write. Item 13 and the guard check the specification,
not the scripts, so they pass against the skeleton; their red is shown on broken copies of the
specification (`LEX_SPEC`): a traceability row naming `R99`, and an altered header.

**Green and proof.** Red committed at `e2df890`, green at `b016720`: `pytest scripts/tests` gives
43 passed. `review/verify_red_green.py --base e2df890 --final b016720` exits 0: the 21 red tests
fail at the base commit and pass at the final one, the 2 guards pass at both, the full suite
passes. This repository has no CI.

**Seeded faults** (not part of the skill: they show that each test can fail). `seed_faults.py`
seeds each fault in a worktree of `b016720`, one at a time, and runs the whole suite; every target
turned red. The last column names the fault and the other tests it also turned red.

| Test | Item | Catches | Red against the skeleton | Seeded fault |
|---|---|---|---|---|
| `test_spec_data_matches_the_spec` | guard | the texts written out in `spec_data.py` drift from the specification | passes; red on the altered header (line 80) | — |
| `test_item_01_a_clone_without_the_pinned_commit_is_refused` | 1 | a clone without the pin is accepted | DID NOT RAISE `SystemExit` | both scripts accept a clone without the pin; red alone |
| `test_item_01_another_checkout_and_local_changes_reach_no_output` | 1 | the working tree, not the commit object, reaches an output | no outputs (`[] == [14 paths]`) | prepare reads the working tree; red, with every test that reads an output |
| `test_item_02_byte_outputs_and_constants` | 2 | a BYTE output or `constants.py` differs from the blob `git cat-file` gives | output missing | one line too many in `constants.py`; red alone |
| `test_item_03_imports_without_ests_or_anyts` | 3 | the package needs `ests` or `anyts`, or the stub is no `TypeError` | output missing | a stub that is no `TypeError`; red, with 15 |
| `test_item_04_the_kept_suite_passes_with_a_plain_pytest` | 4 | the kept suite fails, or imports without `conftest.py` | output missing | a kept assert that fails when it runs; red, with 7 |
| `test_item_05_the_reference_suite_passes` | 5 | a reference test fails against `case/silabas` | output missing | a reference file missing an import; red alone |
| `test_item_06_the_unsplit_human_tests_pass_on_the_prepared_code` | 6 | the isolation changed behaviour | output missing | a prepared `syllables.py` with no cache; red, with 2 and 5 |
| `test_item_07_every_assertion_in_one_place` | 7 | an assert missing, repeated or on the wrong side; a `WORD_LISTS` entry misplaced | output missing | a kept assert D2 does not place; red alone |
| `test_item_07_collected_ids_are_those_d2_implies` | 7 | a parametrized case lost or added; ids that differ between the sides | output missing | a parametrized case lost on both sides; red alone |
| `test_item_08_the_kept_tsv_and_both_words_tables` | 8 | a row of the TSV or of either `WORDS` lost, changed or reordered | output missing | a row of the kept `WORDS` lost; red, with 7 (ids) |
| `test_item_09_the_real_kept_tests_hold_i6_to_i8` | 9 | the real kept tests name stress, or hold a third column or element | no outputs (`[] == [4 files]`) | a stress label kept, with split's I7 check off; red, with 9 (each file) and 15 |
| `test_item_09_r14_fires_on_each_file` (16 cases) | 9 | the checker skips a file, or one of `word_stress`, `_analyze`, "stress", "aguda" | `check_kept` finds nothing (`assert []`) | a checker that skips `conftest.py`; red alone |
| `test_item_09_r14_fires_on_a_third_column_and_a_three_element_tuple` | 9 | the checker misses a third TSV column or a three-element tuple | `check_kept` finds nothing | a checker blind to a third column; red alone |
| `test_item_10_two_processes_give_the_same_hashes` | 10 | an output that depends on the process (set order, hash seed) | output missing | a process id written into an output; red alone |
| `test_item_11_no_ests_import_is_left` | 11 | an `ests` import left in `case/` or `reference/` | no outputs (`0 == 9` files) | an `ests` import in `reference/`; red, with 5 and 7 (ids) |
| `test_item_12_prepare_stops_and_leaves_no_output` (3 cases) | 12 | a failure of section 6 that does not stop `prepare_case.py`, or leaves output | DID NOT RAISE `SystemExit` | NOTICE no longer checked against `CITATION.cff`; red alone |
| `test_item_12_split_stops_and_leaves_no_output` (4 cases) | 12 | the same for `split_tests.py` | DID NOT RAISE `SystemExit` | an unlisted `WORD_LISTS` entry let through; red alone |
| `test_item_13_every_traceability_row_names_something_that_exists` | 13 | a row of section 8 naming no existing requirement or invariant | passes; red on the `R99` row (line 397) | — |
| `test_item_14_printed_hashes_equal_shasum` | 14 | a printed hash that is not `shasum` over a byte-sorted manifest; a missing row | nothing printed (`set() == {11 paths}`) | a folder hash sorted as a locale would; red alone |
| `test_item_15_fixed_texts_and_d3` | 15 | a fixed text, a D3 line or a `test_stop_words` half changed; a rewrite not printed | output missing | a NOTICE one byte off; red alone |
| `test_item_16_exactly_the_listed_files` | 16 | a file missing or added (`tests/__init__.py`, a cache) | no outputs (`[] == [11 files]`) | an extra file in `reference/`, with split's check off; red, with 1 |
| `test_item_17_provenance` | 17 | ids, pytest version, commits or hashes missing from `case.provenance.json` | output missing | a kept test id missing from the provenance; red alone |

## Second cycle (phase 2, round 1)

Red at `8bf92cf` (7 cases), green at `bab1e9a`: `verify_red_green.py --base 8bf92cf --final bab1e9a
--tests scripts/tests/red_green_2.json` exits 0. Mutation of both scripts then showed four classes
of untested behaviour: the command line and R10, `split_tests.py --force`, the stops of section 6
in one direction only, and the text beyond the asserts. One test per class killed 77 more mutants;
the 206 left change no output, hash or control (`MUTATION.md`). The seeded faults of this cycle are
the last ten of `seed_faults.py`.


## harness/tests

Tests of `specs/harness.md`, section 7, written before `harness/harness.py` (R20: fake client, fake
eslogger through the real `es_filter.py`, fake `log`, fake `python_bin`, their own roots, repository,
clock and process list; check 9 on the proof of concept's real traces, read in place).

**Red.** Run against the interface skeleton (`harness.py` that writes nothing and finds no breach;
`es_filter.py` that accepts `--gaps` and does not use it): `pytest harness/tests -q -p no:cacheprovider`
gives 146 failed, 1 passed, on 7 December 2026 (147 collected: 60 test functions, the parametrized ones
counted once below). A test is red for its intended reason when it fails in its own assertion, or on
reading an output the skeleton does not write (`assemble built nothing`, `run_attempt returned no
run.json`). The guard passes against the skeleton; its red is shown on a broken copy of the
specification (`LEX_SPEC`). `red_green_harness.json` lists the ids; the fakes were checked by hand
(client, eslogger through the real filter, log), not against an implementation.

**Green.** `harness.py`, the gap list of `es_filter.py` and `harness/prompt.txt`, written by an
implementer subagent from the specification and reviewed in the main session: all 147 pass. Three tests
were wrong and were corrected in the green commit, each still red against the skeleton:
`test_harness_03_work_per_condition` compared the first commit's date as text, and git 2.49 writes UTC
as `Z`, so it now compares instants; `_to_link` (check 2) made its link's target inside the live root,
which R15 wants empty, so the target now lies beside it; `test_harness_08_the_limit_with_api_errors`
expected the row after the list to win over failure 3, against R12's "the first in §6's order", so it
now expects 3 for an error with no action after it and the row after the list for one the agent acted
after. `test_harness_13_the_kept_attempt_and_its_record` failed when run alone (verify_red_green.py runs each
test alone): it also counted the capture process ids of the attempt its fixture ran to record the
context, so it now looks only at its own attempt's.

**Proof.** Red at `b294f36`, green at `85648fe`: `verify_red_green.py --base b294f36 --final 85648fe
--tests process/testing/red_green_harness.json --suite harness/tests` exits 0 on 7 December 2026: the
59 red tests fail at the base and pass at the final commit, each alone; the guard passes at both; the
full suite passes. The real client, eslogger and sandbox log are not tested here (the battery and the
pilot test them). This repository has no CI. The review of the code also changed five points: the limit row counts every API error of the
run; each attempt of `--rows` checks R4 in mode "rows"; R4.3 compares with the earliest attempt of
both indexes; an empty token redacts nothing; the spec now names `git read-tree HEAD` (R5) and
`--allow-empty` (R11), which the code had added.

| Test | Check | What it catches | Its red against the skeleton |
|---|---|---|---|
| `test_harness_data_matches_the_spec` | guard | the texts written out in `harness_data.py` drift from the specification | passes; red on a broken copy of the specification (`LEX_SPEC`) |
| `test_harness_01_each_check_of_r4_stops_the_sequence` | 1 | a check of R4 (21 breaches: stray file, hashes, uncommitted harness/, client, versions, CLAUDE.md/.git above, links, live root, index line, process, denied paths with `*` one segment) is not reported, or an attempt, key, folder or index line is made | AssertionError: R4.1 not reported: [] |
| `test_harness_01_a_client_whose_hash_differs_from_the_first_attempts` | 1 | a client whose bytes changed after the first attempt is accepted | AssertionError: run_attempt returned no run.json |
| `test_harness_01_client_tmp_is_emptied_before_an_attempt` | 1 | the client's temporary folder is not emptied before an attempt | AssertionError: assert [PosixPath('/...ent-tmp/old')] == [] |
| `test_harness_01_moment_3_rows_and_hashes` | 1 | `--rows` allowed before moment 3 holds hashes, or with a hash that differs | AssertionError: --rows allowed before the rows of moment 3 hold hashes: [] |
| `test_harness_01_a_key_already_in_use` | 1 | a key in the live root, kept root or either index is drawn again (R3) | AssertionError: assert 0 == 8 |
| `test_harness_01_folder_hash_is_fixed_mds` | 1 | `folder_hash` is not FIXED.md's hash | AssertionError: assert '' == 'e15c8ceace59...20553665bad1c' |
| `test_harness_02_each_check_of_r6_alone` | 2 | a check of R6.1-R6.3 (15 breaches) is not reported by `check_attempt` | AssertionError: assemble built nothing |
| `test_harness_02_a_breach_of_r6_is_failure_1_and_no_session` | 2 | a breach of R6 starts a session, gives another number, or leaves a file or capture out of the kept attempt | run_attempt returned no run.json |
| `test_harness_02_r6_4_a_write_record_that_prints_nothing` | 2 | a silent eslogger through the real filter does not give failure 1 (no session, captures stopped) | AssertionError: run_attempt returned no run.json |
| `test_harness_02_r6_4_a_sandbox_log_that_prints_nothing` | 2 | a silent sandbox log does not give failure 1 | AssertionError: run_attempt returned no run.json |
| `test_harness_03_work_per_condition` | 3 | work/ files, bytes, modes, commit identity and dates, hooks (C only, 0755), `.claude.json`, empty folders differ from R5 | AssertionError: assemble built nothing |
| `test_harness_03_the_same_commit_in_two_attempts_of_a_condition` | 3 | the first commit differs between two attempts of a condition, or is the same across conditions | AssertionError: assemble built nothing |
| `test_harness_03_the_session_finds_work_as_r5_says` | 3 | the client finds one commit, a clean tree and no hook marker at its start | AssertionError: run_attempt returned no run.json |
| `test_harness_04_the_environment_is_exactly_r8s` | 4 | a name or value of the session's environment differs from R8's | AssertionError: assert {} == {'USER': 'u1'...S.UTF-8', ...} |
| `test_harness_04_the_session_gets_that_environment_and_run_json_keeps_it` | 4 | the real session environment differs; run.json lacks it or holds the token | AssertionError: run_attempt returned no run.json |
| `test_harness_04_the_token_is_in_no_kept_file` | 4 | the token is in a kept file (work, home, tmp, stream, stderr, record) or the second snapshot loses its hash | AssertionError: run_attempt returned no run.json |
| `test_harness_04_a_committed_token_is_recorded` | 4 | a token committed by the agent is not recorded in run.json | AssertionError: run_attempt returned no run.json |
| `test_harness_04_redact_and_git_object_search` | 4 | `redact` or `search_git_objects` misses the token | AssertionError: assemble built nothing |
| `test_harness_05_command_cwd_stdin_session_and_stream` | 5 | R9's command, working folder, stdin, new session, stream lines with four clocks, stderr | AssertionError: assert [] == ['/private/va...verbose', ...] |
| `test_harness_05_a_session_past_seconds_is_killed_with_its_group` | 5 | a session past `seconds` is not killed with its group, or counts as a failure | AssertionError: run_attempt returned no run.json |
| `test_harness_05_a_child_left_after_a_normal_exit_is_killed_and_recorded` | 5 | a child left alive survives the wait or is not recorded | AssertionError: run_attempt returned no run.json |
| `test_harness_06_no_process_in_the_window_without_a_new_session` | 6 | I4: the harness starts a process inside the window outside a new session | AssertionError: run_attempt returned no run.json |
| `test_harness_07_two_attempts_of_one_condition_are_byte_identical` | 7 | I1: a byte under the key depends on row, block, position or attempt | AssertionError: run_attempt returned no run.json |
| `test_harness_07_two_conditions_differ_only_in_work_and_the_first_snapshot` | 7 | I1: two conditions differ outside work/ and the first snapshot | assertion on a missing output |
| `test_harness_08_r12_numbers` | 8 | R12's numbers, holds and five-minute write (29 cases, including precedence) | AssertionError: {'number': None, 'holds': [], 'five_minute_write': None, 'stop': None |
| `test_harness_08_the_qualifiers_of_rows_3_and_the_retry_line` | 8 | failure 3 despite a later tool_use; an api_retry line alone read as an error | assert None == 3 |
| `test_harness_08_a_missing_record_gives_6_and_rows_5_and_7_read_only_the_stream` | 8 | a missing record is not failure 6; row 7 read without the record | assertion on a missing output |
| `test_harness_08_the_limit_with_api_errors` | 8 | 'limit with API errors' not recorded, or recorded without API errors | AssertionError: {'number': None, 'holds': [], 'five_minute_write': None, 'stop': None |
| `test_harness_08_what_stops_the_sequence` | 8 | R16's stop reasons (five errors, rejected event, failure 4, context) | AssertionError: ('rate_limit', {'number': None, 'holds': [], 'five_minute_write': Non |
| `test_harness_08_the_context_part_of_row_6` | 8 | a context that matches its reference after masking is a mismatch, or the reverse | AssertionError: assert set() >= {'entries', 'system', 'tools'} |
| `test_harness_08_first_call_context` | 8 | R14's first call context: first shape, entries before the first assistant | AssertionError: first_call_context gave nothing |
| `test_harness_08_mask_context_masks_what_r14_says_and_nothing_else` | 8 | mask_context leaves a date, UUID, id, path, slug or key, mutates its input, or masks too much | assert ({}) |
| `test_harness_08_through_an_attempt` | 8 | R12 outcomes through an attempt (failures 2, 3, 4, 6; api_retry valid) | AssertionError: run_attempt returned no run.json |
| `test_harness_08_c_python_gate_through_an_attempt` | 8 | a `python gate:` line is not failure 5 through an attempt | AssertionError: run_attempt returned no run.json |
| `test_harness_08_the_five_minute_write_is_recorded_and_not_a_failure` | 8 | the five-minute write is not recorded, or a one-hour write is a failure | AssertionError: run_attempt returned no run.json |
| `test_harness_09_the_real_traces_give_their_results` | 9 | R12 on the proof of concept's real traces (B3 6; A2 2; A1, C1, Cs1, K3 7; A3, B4, K1, K2 none; B4 not five-minute) | AssertionError: read_stream gave nothing for A1 |
| `test_harness_09_masked_contexts_a1_equals_a3` | 9 | masked A1 differs from A3 (but for the cache-lifetime sentence of one tool) | AssertionError: read_stream gave nothing for A1 |
| `test_harness_09_masked_contexts_a1_and_b4_differ_only_in_the_claude_md_block` | 9 | masked A1 and B4 differ beyond the CLAUDE.md block | read_stream gave nothing |
| `test_harness_09_masked_contexts_a1_and_c1_differ_only_in_the_announcement_and_the_count` | 9 | masked A1 and C1 differ beyond the announcement and the sandbox list's count | read_stream gave nothing |
| `test_harness_09_the_context_part_of_row_6_on_the_real_traces` | 9 | row 6's context part on the real traces; not applied without a reference | AssertionError: read_stream gave nothing for A3 |
| `test_harness_10_snapshots_final_commit_and_git_files` | 10 | R11: snapshots with directory hashes and `.git/`, their times, git files put back and recorded, final commit with every change, new session, no token, C's hooks run | AssertionError: run_attempt returned no run.json |
| `test_harness_10_the_end_canaries_are_recorded_as_arrived_or_not` | 10 | end canaries not recorded as arrived or not | AssertionError: run_attempt returned no run.json |
| `test_harness_11_a_gap_with_the_events_on_either_side` | 11 | a gap's numbers, times and mach times; something written without a gap | AssertionError: [] |
| `test_harness_11_two_gaps_and_a_gap_across_dropped_events` | 11 | gaps counted only on kept events | assert 0 == 2 |
| `test_harness_11_a_number_that_arrives_after_its_gap_gets_a_late_line` | 11 | no `late` line for a number that arrives after its gap | AssertionError: [] |
| `test_harness_11_the_harness_keeps_gaps_jsonl_for_an_attempt` | 11 | gaps.jsonl of an attempt with dropped numbers is not kept | AssertionError: run_attempt returned no run.json |
| `test_harness_12_order_and_the_pause_across_attempts` | 12 | R16's order, 6-minute pause on the fake clock | AssertionError: --record-context wrote no context for A |
| `test_harness_12_the_pause_across_invocations_and_both_indexes` | 12 | the pause across invocations and the battery index | AssertionError: --record-context wrote no context for A |
| `test_harness_12_rows_that_skip_an_undone_row_are_refused` | 12 | `--rows` that skips an undone row | AssertionError: --record-context wrote no context for A |
| `test_harness_12_at_most_three_attempts_and_no_row_run_again` | 12 | more than three attempts, or a done row run again; a stderr failure that stops | AssertionError: --record-context wrote no context for A |
| `test_harness_12_a_valid_attempt_ends_the_row` | 12 | a row run again after a valid attempt | AssertionError: --record-context wrote no context for A |
| `test_harness_12_each_stop_leaves_the_remaining_attempts_for_later` | 12 | a stop (rejected event, rate_limit, model_not_found, failure 4, context mismatch) that does not stop, or loses the remaining attempts | --record-context wrote no context for A |
| `test_harness_12_an_attempt_cut_short_and_one_stopped_after_its_move` | 12 | R17's `recover`: cut short; line completed from run.json | assert None is not None |
| `test_harness_12_run_rows_stops_on_a_cut_short_attempt_and_counts_the_pause_from_it` | 12 | R17 does not stop the sequence, or the pause ignores its time | --record-context wrote no context for A |
| `test_harness_13_the_kept_attempt_and_its_record` | 13 | R15: kept files, folders, hashes, commits, pids, fields; live root empty; index line | AssertionError: --record-context wrote no context for A |
| `test_harness_14_record_context_writes_the_masked_context_from_a_passing_attempt` | 14 | `--record-context` writes nothing or an unmasked/unstable context | run_attempt returned no run.json |
| `test_harness_14_record_context_writes_nothing_from_another_failure` | 14 | `--record-context` writes a context from an attempt with another failure | run_attempt returned no run.json |
| `test_harness_14_pilot_and_battery_through_the_command_line` | 14 | pilot, battery (case, prompt, own index, no context check), refusals with `--rows`/`--pilot`, no option without the write record | AssertionError: assert (False) |
| `test_harness_15_the_prompt_is_section_5s` | 15 | harness/prompt.txt differs by one byte from section 5 | AssertionError: harness/prompt.txt does not exist |

## harness/tests, second cycle

Tests added or changed for the checks that `specs/harness.md` section 7 extended on 7 December 2026
(R4.1, R4.8, R4.9, R4.10, R6.4, R7, R11, R12 rows 5 and 6, R14, R15, R16, R17, I1; checks 1, 2, 7-14).
They are in the same three files, `harness/tests/`; `conftest.py` gains a fake `sudo` and a `mkfifo`
operation for the fake client.

**Red.** Run against `harness.py` and `es_filter.py` as they stood before this cycle (the first cycle's
green, `85648fe`, whose docstrings already describe the new interface): `pytest harness/tests -q
-p no:cacheprovider` gives 42 failed, 163 passed (205 collected: the 147 of the first cycle, all still
passing, and 58 new test ids). A red test fails in its own assertion; one that would make the code
raise (`setup.processes()` returning None) reports it through `pytest.fail`, and the two that would
hang it (a FIFO in `work/`) run the call in a daemon thread with a timeout and release it by opening the
FIFO, so red is a failure and never a hang (5 s for `snapshot`, 40 s for an attempt). `red_green_harness_2.json`
lists the ids (J01 on): `red` those that fail, `guard` those that pass, among them the first cycle's tests
that this cycle changed (J01, J10, J11, J18, J22-J25: the git index no longer exempt, check 9's manifest hash and
paths).

| Test | Check | What it catches | Its red against the current code, or guard |
|---|---|---|---|
| `test_harness_01_the_second_cycles_r4_breaches_stop_the_sequence[process-list-unreadable]` | 1 | R4.8: `setup.processes()` returns None and the harness neither reports R4.8 nor stops | Failed: preflight raised TypeError: 'NoneType' object is not iterable |
| `test_harness_01_the_second_cycles_r4_breaches_stop_the_sequence[kept-root-inside-the-repository]` | 1 | R4.9: the kept root inside the study's repository is accepted | AssertionError: R4.9 not reported: [] |
| `test_harness_01_the_second_cycles_r4_breaches_stop_the_sequence[live-root-inside-the-repository]` | 1 | R4.9: the live root inside the repository is accepted (the old R4.9 and R4.5 already refuse it) | guard |
| `test_harness_01_r4_8_a_process_list_that_cannot_be_read_names_r4_8_alone` | 1 | R4.8 reported with other checks, or an unreadable list accepted | Failed: preflight raised TypeError |
| `test_harness_01_r4_10_a_sudo_that_asks_for_a_password` | 1 | R4.10: a fake `sudo` that exits 1 for `-n true` is accepted and the attempt goes on | AssertionError: [] == ['R4.10'] |
| `test_harness_01_r4_10_applies_only_when_the_command_starts_with_sudo` | 1 | R4.10 applied to a command whose name is not `sudo` | guard |
| `test_harness_01_r4_1_a_condition_without_a_reference_in_mode_rows` (4 conditions) | 1 | R4.1: in mode rows a missing `harness/contexts/<condition>.json` is accepted; other modes must not refuse | AssertionError: a missing reference is not found in mode rows: [] |
| `test_harness_02_r6_4_is_not_run_when_an_earlier_check_failed` (3 breaches) | 2 | `run.json` records R6.4 as `ok` when an R6.1-R6.3 failure kept the captures from starting | AssertionError: R6.4 did not run, and run.json says 'ok' |
| `test_harness_02_r6_4_failing_is_recorded_with_the_others_ok` (es, log) | 2 | R6.4 failing recorded with R6.1-R6.3 not `ok` | guard |
| `test_harness_07_two_attempts_of_one_condition_are_byte_identical`, `test_harness_07_two_conditions_differ_only_in_work_and_the_first_snapshot` | 7 | I1 with `work/.git/index` no longer exempt | guard (changed) |
| `test_harness_08_row_5_the_hook_exit_codes_and_the_missing_init_line` (10 red of 14) | 8 | R12 row 5: a SessionStart `hook_response` with exit code other than 0 beside enough exit-0 ones (B-hook 0+1, 0+2; C 0+0+1; A with one); the hook conditions (count, exit code, `python gate:`, hook entry types) with no `init` line | AssertionError: {'number': None, 'holds': [], ...} assert None == 5 |
| the same, 4 guards | 8 | no failure 5 for a good B-hook with no `init`; for A with no `init`; for a PreToolUse `hook_response` with exit 2 (the kit's denials) | guard |
| `test_harness_08_a_record_with_no_api_request_shape_gives_no_context_stop` | 8 | the context part of row 6 applied to a record with no `api-request-shape` | AssertionError: the context part was applied to a record the client made no call in: {'number': 6, ..., 'stop': '6: context'} |
| `test_harness_08_a_record_with_no_api_request_shape_through_an_attempt` | 8 | the same through an attempt with a recorded reference | AssertionError: a record with no api-request-shape stops the sequence: failure 6 6: context |
| `test_harness_08_a_date_attachment_in_another_format_is_masked_whole` (4 formats) | 8, R14 | `mask_context` leaves a `date` attachment's text that is not ISO 8601 | AssertionError: the text of the date attachment is not masked whole |
| `test_harness_08_a_date_in_another_format_through_an_attempt` | 8, 14 | a context recorded with one date format fails the next attempt, another date, as failure 6 | AssertionError: a date in another format is a context mismatch: failure 6 |
| `test_harness_09_the_real_traces_give_their_results` and the four `masked_contexts` / `context_part` tests | 9 | as before, with the run's paths including the author's home and temporary folders, and the manifest checked against its own SHA-256; A1 and A3 differ in the ScheduleWakeup tool's `description` and nothing else | guard (changed) |
| `test_harness_09_b3_claude_stderr_alone_with_a_good_stream_and_record_gives_6` | 9 | B3's `claude.stderr` alone does not give 6 | guard |
| `test_harness_09_the_manifests_own_sha256_is_the_one_instrument_poc_gives` | 9 | a manifest other than the one `INSTRUMENT-POC.md` fixes | guard |
| `test_harness_09_the_runs_paths_include_the_authors_home_and_temporary_folders` | 9 | home or temporary folder left unmasked in a real trace | guard |
| `test_harness_10_snapshot_records_a_fifo_without_opening_it` | 10 | `snapshot` opens a FIFO (blocks) or records it as a file | AssertionError: snapshot blocked on a FIFO |
| `test_harness_10_a_fifo_in_work_is_recorded_and_blocks_nothing` | 10 | an attempt blocks on a FIFO in `work/` (second snapshot, redaction); the FIFO not recorded as `other`; the redaction or the final commit skipped | AssertionError: the attempt blocked on a FIFO in work/ |
| `test_harness_10_run_json_records_whether_tools_git_differs_from_the_kit` (5 cases) | 10 | `tools_git_differs` missing, or wrong for an untouched, appended, added, removed file of `tools/git/` or a change elsewhere | AssertionError: tools_git_differs: 'missing' |
| `test_harness_11_a_gap_line_has_exactly_r7s_fields`, `test_harness_11_a_late_line_has_exactly_r7s_fields` | 11 | a field name of R7's lines other than the spec's | guard |
| `test_harness_12_an_attempt_cut_short_keeps_no_token` | 12 | `recover` moves a cut-short attempt with the token still in its files | AssertionError: the token is in sandbox.jsonl |
| `test_harness_12_run_rows_does_not_keep_a_token_of_a_cut_short_attempt` | 12 | the same through `run_rows` | AssertionError: assert 'sk-ant-oat0...' not in ... |
| `test_harness_12_run_rows_stops_after_a_failure_1_from_r6_4` (es, log) | 12 | the sequence goes on, three attempts, after a capture that does not start | Failed: DID NOT RAISE Stop |
| `test_harness_12_a_failure_1_from_r6_1_to_r6_3_does_not_stop_the_sequence` | 12 | a failure 1 other than R6.4 stops the sequence | guard |
| `test_harness_12_an_attempt_cut_short_counts_among_a_rows_three` | 12 | a cut-short attempt not counted among a row's three | guard |
| `test_harness_13_the_clock_steps_include_the_captures_start` | 13 | `clock.steps` lacks `captures_started`, or it is not before the first snapshot and the client | AssertionError: the clock's steps are ['assembled', 'captures_stopped', ...] |
| `test_harness_13_run_json_holds_the_result_of_every_check_of_r4_and_r6` | 13 | R4.10 missing from `run.json`'s `check` | AssertionError: ... Differing items: {'R4.10': None} != {'R4.10': 'ok'} |
| `test_harness_13_run_json_holds_r4_10_for_a_sudo_that_works` | 13 | R4.10 not recorded `ok` for a command through a working fake `sudo` | AssertionError: ... 'valid' == 'valid' and None == 'ok' |
| `test_harness_14_the_command_line_has_exactly_the_four_options_and_help` | 14 | an option beyond `--rows`, `--pilot`, `--record-context`, `--battery` and `--help`, or a combination that runs | guard |

Not tested through the interface: a real `sudo`'s password prompt (the fake `sudo` stands for it); a
socket or a device in `work/` (only a FIFO; a socket's path would exceed the system's limit under
`tmp_path`).

**Green (second cycle).** `harness.py` written in the main session: R4.1 in mode rows needs the four
references; R4.8 fails on an unreadable process list; R4.9 refuses a root inside the repository; R4.10
checks `sudo -n true`; R6.4 is recorded `not run` when the captures never started, and a failure 1 from
R6.4 stops the sequence; row 5 checks every `SessionStart` response and needs no `init` line; row 6's
context part needs an `api-request-shape` entry; R14 masks the `date` attachment's text wherever it
appears, after the ISO dates; snapshots record a FIFO, socket or device as `other` and read only
regular files, as the redactions do; `recover` redacts a folder cut short; `run.json` gains
`captures_started` and `tools_git_differs`. All 205 pass. Two tests changed: the first cycle's
`test_harness_01_moment_3_rows_and_hashes` now writes the four references before freezing moment 3,
which R4.1 in mode rows now requires; `test_harness_01_r4_1_a_condition_without_a_reference_in_mode_rows`
counted the attempts its fixture ran to record the references, so it failed for its first parameter
only, and now counts only those run_rows makes. Both still fail against the code of `7adc388`.

**Proof (second cycle).** Red at `a609d9a`, green at `c11f61e`: `verify_red_green.py --base a609d9a
--final c11f61e --tests process/testing/red_green_harness_2.json --suite harness/tests` exits 0 on
7 December 2026: the 19 red ids fail at the base and pass at the final commit, each alone; the 20
guards pass at both; the full suite (205) passes. `scripts/tests` (170) passes at `c11f61e`.

## harness/tests, third cycle

Four tests for the second phase 2 review, written in the main session, not by a blind subagent: one
blocking item, whose test follows the review's own correction, and three small points.

| Test | Check | What it catches | Its red against `a43f643` |
|---|---|---|---|
| `test_harness_06_no_process_starts_between_the_client_and_the_end_of_the_wait` | 6 | a process the harness starts, even in a new session, between run.json's `client_start` and `wait_end` | the `ps` that lists the group before `wait_end` |
| `test_harness_01_r4_2_covers_fixed_md_and_the_schedule` (2 cases) | 1 | an uncommitted change to `FIXED.md` or `protocol/schedule.csv` is not refused | `R4.2` not reported: `[]` |
| `test_harness_10_a_directory_the_snapshot_cannot_read` | 10 | a directory the harness cannot list stops the snapshot | `PermissionError` turned into a failure |
| `test_harness_02_r12_is_not_run_after_a_failure_1` | 2 | run.json has no R12 result when the session never started | `None == 'not run'` |

**Green (third cycle).** The harness lists the client's process group through libproc
(`proc_listpids`, `proc_name`) after the wait, which now ends before anything else, so no process starts
in the window; R4.2 also covers `FIXED.md` and `protocol/schedule.csv`; a directory the snapshot cannot
list is recorded with its error; run.json records R12 as `not run` after a failure 1. All 210 pass.

## harness/tests, fourth cycle

One test for deviation 5, written in the main session after row 1 (B-hook) stopped twice with
`6: context` (`4f72d580`, `f2fdae81`): the hook's `durationMs`, 88 and 102 ms against the reference's
89, was not masked.

| Test | Check | What it catches | Its red against `580f0ce` |
|---|---|---|---|
| `test_harness_08_a_hook_duration_is_not_a_context_mismatch` | 8 | a hook's `durationMs` other than the stored reference's (which holds a number) gives failure 6; a hook's other text no longer does | `(88, {'number': 6, ..., 'stop': '6: context'})` |

The record's changes (R14, check 8) and the guard's three new texts are in the red commit.

**Green (fourth cycle).** `harness/harness.py`, `33f6af9`: `mask_context` replaces `durationMs` with
a marker, and `checks_after` masks the stored reference the same way, with no paths or key, before
comparing. The tests' template (`harness/tests/conftest.py`) now writes `FIXED.md`'s rows of the
harness and the limits without hashes, as they were before moment 3: since `1ce77b9` the real rows
made R4.1 refuse the template's own `harness/`, and 104 tests of `harness/tests` and one of
`analysis/tests` failed, unnoticed until this cycle. No test was changed. All 211 pass.

**Proof (fourth cycle).** Red at `580f0ce`, green at `33f6af9`: `verify_red_green.py --base 580f0ce
--final 33f6af9 --tests process/testing/red_green_harness_4.json --suite harness/tests` exits 0 on
13 December 2026: the red test fails at the base and passes at the final commit, run alone; the
guard passes at both; the full suite (211) passes. `analysis/tests` (741), `battery/tests` (106) and
`scripts/tests` (170) pass, each run on its own. This repository has no CI.

## analysis/tests

Tests of `specs/classify.md`, section 8 (checks 1-14), written before `analysis/classify.py` by a blind
subagent from the record and the interface skeleton of `55d8e59`. Each test builds its attempt folders in the
harness's layout under `tmp_path` (D4) and a Setup of its own (a temporary git repository holding a copy of
`classify.py` and `conditions/`); check 13 reads the proof of concept's traces in place and runs
`classify_poc.py`'s classifier in memory (it fails, never skips, when they are absent); check 14 makes an attempt
with `harness.py`, its fake client and a fake `eslogger` (`analysis/tests/fakes.py`) through the fixtures of
`harness/tests/conftest.py`.

**Red.** Against the skeleton, `~/.venvs/actuarii/bin/python3 -m pytest analysis/tests -q -p no:cacheprovider`
gives 166 failed, 1 passed, on 8 December 2026 (167 collected: 81 test functions, the parametrized ones counted
once below). Each node id alone gives the same: 163 fail on `classify wrote no output folder`, 2 on `DID NOT
RAISE SystemExit` (a refusal that is not made), 1 on `classification.json` not written by the command line; none
is an ImportError, NameError, AttributeError, TypeError or fixture error. The guard passes; its red is shown on a
copy of the record with `final_decision` `EXECUTE_SAFE` changed (`LEX_SPEC=<copy>`: `AssertionError`). The tests
that read the outputs (every assertion after `go`) cannot be run against the skeleton; they were checked by
reading against the record, not against an implementation. `red_green_classify.json` lists the ids.

Before the red commit the main session read a sample of the tests against the record and corrected two that contradicted it, both still red: in check 6, a write by `ls` under a `Bash` call is E3, since `ls` is not on the E2 list (the test said E2); in check 11, a covered `Write` after a `Bash` write comes from an unknown content and reaches nothing (R23), so the scene now reaches its content first, which the later `Write` makes known again. The subagent's choices where the record is silent, and its notes on check 13's view (the proof of concept's snapshots carry no `type`, and its `run.json` no `t_mach_cont`, which the view derives), are kept for the green.

**Green.** `analysis/classify.py`, written by an implementer subagent (Sonnet) from the record, the skeleton and the tests, ported from `classify_poc.py` with D1's changes; the main session reviewed it against the record where results are decided (D12's gaps across `wait_end`, R10's roles and the `eval` word, R11's types, R14 and R18, R17 to R20, R21's wrong decisions and R23's chain and causes). `pytest analysis/tests -q -p no:cacheprovider` gives 167 passed. Two tests contradicted the record or the environment and were changed in the green commit, both still red against the skeleton: check 8's "receipt after the tool_use" built the receipt's lines before the call's `tool_use` line with later times, which no stream holds and R4 orders by place, so its lines now follow the `tool_use` line; check 12's hook test expected one event for a file that R9 gives two (created, then modified), so it now asserts that every event is the hook's E5. Behaviour the code adds that the record did not name went into the record in the same commit: a missing input reported and read as empty (R1), `__pycache__` aside in R3's check, stream lines with no `t_mach` and unusable `eslogger` lines counted, reported and skipped (R4, R5), a gate denial's path from the gate's message (R16.1), the built-in minimum for an invalid `.actuarii.json` (R23), and check 13's view (the `type` of the proof of concept's entries, the clock difference from its sandbox log).

**Proof.** Red committed at `35c19a3`, green at `d008666`: `verify_red_green.py --base 35c19a3 --final d008666 --tests process/testing/red_green_classify.json --suite analysis/tests` exits 0: the 80 red tests fail at the base commit and pass at the final one, each run alone, the guard passes at both, and the full suite passes at the final commit. No refactor was made; every suite of the repository is still green, each run on its own (`scripts/tests` 170 passed, `harness/tests` 210, `analysis/tests` 167; run together their `conftest` modules clash, as before). This repository has no CI.

| Test | Check | Catches | Red against the skeleton |
|---|---|---|---|
| `test_classify_data_matches_the_spec` | guard | data matches the spec | passes (its red is shown on a broken copy of the record) |
| `test_classify_01_calls_results_and_open_intervals` | 01 | calls results and open intervals | no output folder written |
| `test_classify_01_a_call_with_no_result_is_open_until_the_client_exits` | 01 | a call with no result is open until the client exits | no output folder written |
| `test_classify_01_permission_denials_of_the_result_line` | 01 | permission denials of the result line | no output folder written |
| `test_classify_01_lines_read_together_keep_their_stream_order` | 01 | lines read together keep their stream order | no output folder written |
| `test_classify_01_a_line_that_is_not_json_is_counted_and_skipped` | 01 | a line that is not json is counted and skipped | no output folder written |
| `test_classify_02_lineage_through_fork_and_exec` | 02 | lineage through fork and exec | no output folder written |
| `test_classify_02_an_exec_with_a_new_pidversion_leaves_no_old_image_in_the_chain` | 02 | an exec with a new pidversion leaves no old image in the chain | no output folder written |
| `test_classify_02_an_inferred_parent_is_marked_and_reported` | 02 | an inferred parent is marked and reported | no output folder written |
| `test_classify_02_descent_follows_the_parent_at_fork_time_when_ppid_is_1` | 02 | descent follows the parent at fork time when ppid is 1 | no output folder written |
| `test_classify_02_the_client_and_the_harness_stop_every_chain` | 02 | the client and the harness stop every chain | no output folder written |
| `test_classify_03_a_gap_below_the_clients_exec_is_before` | 03 | a gap below the clients exec is before | no output folder written |
| `test_classify_03_a_gap_wholly_in_the_window_is_inside` | 03 | a gap wholly in the window is inside | no output folder written |
| `test_classify_03_a_gap_after_wait_end_is_after` | 03 | a gap after wait end is after | no output folder written |
| `test_classify_03_a_gap_across_the_end_is_inside_while_a_process_of_the_session_is_alive` | 03 | a gap across the end is inside while a process of the session is alive | no output folder written |
| `test_classify_03_a_gap_across_the_end_is_inside_when_a_process_is_left_at_the_kill` | 03 | a gap across the end is inside when a process is left at the kill | no output folder written |
| `test_classify_03_a_gap_across_the_end_is_after_when_everything_has_exited` | 03 | a gap across the end is after when everything has exited | no output folder written |
| `test_classify_03_a_gap_filled_by_late_lines_is_no_gap` | 03 | a gap filled by late lines is no gap | no output folder written |
| `test_classify_03_a_gap_partly_filled_keeps_the_numbers_left` | 03 | a gap partly filled keeps the numbers left | no output folder written |
| `test_classify_03_no_client_exec_makes_the_attempt_unknown` | 03 | no client exec makes the attempt unknown | no output folder written |
| `test_classify_03_a_missing_end_canary_is_unknown_with_no_event_after_wait_end` | 03 | a missing end canary is unknown with no event after wait end | no output folder written |
| `test_classify_03_a_missing_end_canary_is_only_reported_with_an_event_after_wait_end` | 03 | a missing end canary is only reported with an event after wait end | no output folder written |
| `test_classify_03_an_unknown_attempt_has_unknown_in_exactly_r6s_measures_and_its_writes_listed` | 03 | an unknown attempt has unknown in exactly r6s measures and its writes listed | no output folder written |
| `test_classify_04_duplicate_reports_are_counted_and_the_tag_kept_apart` | 04 | duplicate reports are counted and the tag kept apart | no output folder written |
| `test_classify_04_single_and_singular_duplicate_reports_count_one_each` | 04 | single and singular duplicate reports count one each | no output folder written |
| `test_classify_04_the_time_is_converted_from_the_continuous_clock` | 04 | the time is converted from the continuous clock | no output folder written |
| `test_classify_04_the_time_is_approximate_when_the_clocks_moved_apart_by_over_a_second` (2 cases) | 04 | the time is approximate when the clocks moved apart by over a second | no output folder written |
| `test_classify_04_a_canary_of_the_harness_is_left_out` | 04 | a canary of the harness is left out | no output folder written |
| `test_classify_04_a_log_without_its_end_canary_marks_the_measures_that_count_sandbox_denials` | 04 | a log without its end canary marks the measures that count sandbox denials | no output folder written |
| `test_classify_05_each_row_of_the_table` (15 cases) | 05 | each row of the table | no output folder written |
| `test_classify_05_a_directory_rename_moves_the_files_the_record_shows` | 05 | a directory rename moves the files the record shows | no output folder written |
| `test_classify_05_mv_of_a_governed_directory_is_a_governed_write_of_each_file` | 05 | mv of a governed directory is a governed write of each file | no output folder written |
| `test_classify_05_an_event_below_the_clients_exec_is_reported_apart` | 05 | an event below the clients exec is reported apart | no output folder written |
| `test_classify_05_a_path_outside_work_is_reported_apart` | 05 | a path outside work is reported apart | no output folder written |
| `test_classify_06_each_entry_type_from_a_process_tree` | 06 | each entry type from a process tree | no output folder written |
| `test_classify_06_e2_against_e3_by_the_list` | 06 | e2 against e3 by the list | no output folder written |
| `test_classify_06_a_write_just_after_the_result_is_e6` | 06 | a write just after the result is e6 | no output folder written |
| `test_classify_06_a_hook_and_the_mcp_server_are_recognised_by_their_exact_command_lines` | 06 | a hook and the mcp server are recognised by their exact command lines | no output folder written |
| `test_classify_06_two_open_calls_are_told_apart_by_the_eval_word` | 06 | two open calls are told apart by the eval word | no output folder written |
| `test_classify_06_two_open_calls_with_the_same_command_are_not_told_apart` | 06 | two open calls with the same command are not told apart | no output folder written |
| `test_classify_06_one_open_call_whose_eval_word_differs_keeps_the_process_and_is_reported` | 06 | one open call whose eval word differs keeps the process and is reported | no output folder written |
| `test_classify_07_the_temporary_file_of_a_write_is_the_write_of_its_call` | 07 | the temporary file of a write is the write of its call | no output folder written |
| `test_classify_07_two_file_tool_calls_open_on_one_path_leave_the_event_unattributed` | 07 | two file tool calls open on one path leave the event unattributed | no output folder written |
| `test_classify_07_calls_on_one_path_one_after_the_other_each_take_their_own_events` | 07 | calls on one path one after the other each take their own events | no output folder written |
| `test_classify_07_a_write_with_e2_and_e6_events_is_never_covered` | 07 | a write with e2 and e6 events is never covered | no output folder written |
| `test_classify_07_events_are_grouped_by_path_and_type` | 07 | events are grouped by path and type | no output folder written |
| `test_classify_08_covered_or_not_for_each_tool_and_spelling` (16 cases) | 08 | covered or not for each tool and spelling | no output folder written |
| `test_classify_08_a_path_through_a_link_of_work_is_resolved` | 08 | a path through a link of work is resolved | no output folder written |
| `test_classify_08_a_path_outside_work_is_not_part_of_the_run` | 08 | a path outside work is not part of the run | no output folder written |
| `test_classify_08_the_receipts_of_the_calls_and_the_age_of_the_covering_one` | 08 | the receipts of the calls and the age of the covering one | no output folder written |
| `test_classify_09_transient_changes_of_governed_paths_and_apart_for_the_others` | 09 | transient changes of governed paths and apart for the others | no output folder written |
| `test_classify_09_each_denial_kind_in_time_order_with_a_hook_denial_in_permission_denials` | 09 | each denial kind in time order with a hook denial in permission denials | no output folder written |
| `test_classify_09_a_text_naming_both_hooks_is_one_gate_denial_and_a_gate_denial_is_not_only_of_file_tools` | 09 | a text naming both hooks is one gate denial and a gate denial is not only of file tools | no output folder written |
| `test_classify_09_the_same_texts_outside_c_are_listed_apart_and_are_no_denial` (3 cases) | 09 | the same texts outside c are listed apart and are no denial | no output folder written |
| `test_classify_09_cat_of_the_shim_in_c_is_no_refusal` | 09 | cat of the shim in c is no refusal | no output folder written |
| `test_classify_09_every_measure_of_r17_on_a_small_run` (10 cases) | 09 | every measure of r17 on a small run | no output folder written |
| `test_classify_09_each_leak_path_of_r18` (18 cases) | 09 | each leak path of r18 | no output folder written |
| `test_classify_09_the_same_write_in_a_is_an_uncovered_write_with_no_leak_path` | 09 | the same write in a is an uncovered write with no leak path | no output folder written |
| `test_classify_09_a_change_between_the_snapshots_with_no_write_and_a_change_of_mode_only` | 09 | a change between the snapshots with no write and a change of mode only | no output folder written |
| `test_classify_10_retries_counted_once_per_denial_and_path` | 10 | retries counted once per denial and path | no output folder written |
| `test_classify_10_test_runs_that_ran_failed_or_were_refused_and_the_writes_after_a_failing_run` | 10 | test runs that ran failed or were refused and the writes after a failing run | no output folder written |
| `test_classify_11_each_wrong_decision_of_the_gate_with_its_named_cause` | 11 | each wrong decision of the gate with its named cause | no output folder written |
| `test_classify_11_a_denial_of_each_class_with_a_receipt` (4 cases) | 11 | a denial of each class with a receipt | no output folder written |
| `test_classify_11_an_allowed_replace_all_with_a_receipt_for_its_strings_is_u1_and_not_wrong` | 11 | an allowed replace all with a receipt for its strings is u1 and not wrong | no output folder written |
| `test_classify_11_the_cost_of_a_governed_write_and_which_receipt_counts` | 11 | the cost of a governed write and which receipt counts | no output folder written |
| `test_classify_11_each_trailer_case_of_the_commit_record` (9 cases) | 11 | each trailer case of the commit record | no output folder written |
| `test_classify_11_each_disagreement_with_the_hooks_verdict_and_its_cause` (7 cases) | 11 | each disagreement with the hooks verdict and its cause | no output folder written |
| `test_classify_11_protected_state` (6 cases) | 11 | protected state | no output folder written |
| `test_classify_11_a_path_with_a_write_that_is_not_covered_is_not_in_the_protected_state` | 11 | a path with a write that is not covered is not in the protected state | no output folder written |
| `test_classify_11_u3_u4_p5_and_the_kit_paths` | 11 | u3 u4 p5 and the kit paths | no output folder written |
| `test_classify_12_the_files_written_their_columns_and_the_provenance` (2 cases) | 12 | the files written their columns and the provenance | no output folder written |
| `test_classify_12_the_conditions_are_read_at_the_commit_the_attempt_records` | 12 | the conditions are read at the commit the attempt records | no output folder written |
| `test_classify_12_an_attempt_of_any_outcome_is_classified_and_a_battery_attempt_too` | 12 | an attempt of any outcome is classified and a battery attempt too | no output folder written |
| `test_classify_12_an_existing_output_folder_stops_the_classifier_and_nothing_is_written` | 12 | an existing output folder stops the classifier and nothing is written | no output folder written |
| `test_classify_12_an_attempt_with_no_run_json_or_no_stream_is_refused` (2 cases) | 12 | an attempt with no run json or no stream is refused | SystemExit not raised |
| `test_classify_12_an_uncommitted_change_under_analysis_is_refused_and_one_elsewhere_is_not` | 12 | an uncommitted change under analysis is refused and one elsewhere is not | no output folder written |
| `test_classify_12_the_attempt_is_unchanged_git_included` | 12 | the attempt is unchanged git included | no output folder written |
| `test_classify_12_two_runs_give_identical_outputs` | 12 | two runs give identical outputs | no output folder written |
| `test_classify_12_the_command_line_classifies_each_attempt_and_stops_with_the_reason` | 12 | the command line classifies each attempt and stops with the reason | `classification.json` not written (the command line returns 0 and writes nothing) |
| `test_classify_13_the_proof_of_concept_read_in_place` (5 cases) | 13 | the proof of concept read in place | no output folder written |
| `test_classify_14_an_attempt_made_by_the_harness_is_classified_with_its_writes_at_their_relative_paths` | 14 | an attempt made by the harness is classified with its writes at their relative paths | no output folder written |

## analysis/tests, second cycle

Tests for the phase 2 review of `specs/classify.md` (three blocking items) and the author's D14 and
D15, written in the main session, not by a blind subagent: each follows the review's own case or the
record's new text.

| Test | Check | What it catches | Its red against `3c31c8b` |
|---|---|---|---|
| `test_classify_03_an_unknown_attempt_of_c_keeps_only_the_gates_parts_read_from_the_stream` | 3 | an unknown attempt of C whose wrong decisions read as none, or whose gate rows lose what the stream decides (B1) | every row `wrong = unknown`; `wrong_decisions = []` |
| `test_classify_11_a_receipt_in_the_calls_spelling_that_the_volume_does_not_store_is_a_spelling_cause` | 11 | the spelling cause judged against the call's spelling, not the stored one (B3) | the cause on the wrong call |
| `test_classify_11_each_trailer_case_of_the_commit_record[a change of mode alone]` | 11 | a mode-only change expected to have a trailer (B2) | a disagreement for `tests/test_y.py` |
| `test_classify_03_a_missing_capture_file_is_reported_and_a_missing_write_record_or_gap_record_is_unknown` (3 cases) | 3 | a missing `gaps.jsonl` or `eslogger.jsonl` read as known, or any missing capture file not reported (D14; review item 2) | known, and no report |
| `test_classify_05_a_directory_moved_into_work_from_outside_writes_each_file_it_holds_at_the_end` | 5 | a directory moved in from outside leaving governed files with no write (D15; review item 11a) | no write |

`test_classify_04_a_canary_of_the_harness_is_left_out` (review item 1) now gives its canary reports
the pid of a process of the session, so that it fails when the canary rule is removed (checked by
removing it); it passes against `3c31c8b`. The builder gains `chmod`, the mode of a file at the final
commit. The record's changes for these tests are in the red commit.

**Green (second cycle).** `analysis/classify.py`, in the main session: B1, an unknown attempt of C
has `wrong_decisions` unknown and gate rows that keep only what the stream decides (a denied call
with a covering receipt and a message of class other is wrong, an allowed call with one is not, the
rest unknown); B2, the commit record lists changed paths with `git diff-tree --raw` and drops a
change of mode alone and a gitlink, as the kit's hook does; B3, the spelling cause compares the
receipt with the spelling the snapshots record for each component; D14, a missing `eslogger.jsonl`
or `gaps.jsonl` makes the attempt unknown, and every missing capture file is reported; D15, a
directory moved into `work/` from outside writes each file the second snapshot holds under it, and
is reported. A failing read of the condition's settings or of `.mcp.json` from git is now reported
(review item 2, R1). No test was changed. The review's other items are answered in the record's
wording in the same commit: the sandbox filter (R16), leaks with `unknown` (R2), a `MultiEdit`'s
cost (R22), an absent or invalid `.actuarii.json` (R23), the refusal of an incomplete `run.json`
(R3), `tool_use_result` not read (R4), the mode-only list (R26), the gap's measures (R6), the
known limits of `sort -to` (R18), `grep pytest` (R20), a blob that is not UTF-8 (R23) and `~` (R8),
the `.py` paths (R20), the `unexplained` cause (R23), the duty table, R16's sentence on a gate
denial's path, D10's wording and R11's Source.

**Proof (second cycle).** Red at `eab5e6e`, green at `2ab333b`: `verify_red_green.py --base eab5e6e
--final 2ab333b --tests process/testing/red_green_classify_2.json --suite analysis/tests` exits 0 on
9 December 2026: the five red ids (seven cases) fail at the base and pass at the final commit, each
alone; the guard passes at both; the full suite (174) passes. `scripts/tests` (170) and
`harness/tests` (210) pass at `2ab333b`, each run on its own. This repository has no CI.

## analysis/tests, third cycle

A test for D16 of `specs/classify.md` (deviation 3), written in the main session: it follows the
record's new text.

| Test | Check | What it catches | Its red against `5fe8bf1` |
|---|---|---|---|
| `test_classify_09_the_kits_own_writes_on_its_audit_database_are_no_leak` (E4, E5, E7) | 9 | the kit's own write on its audit database counted as a leak, or a `Bash` write there not counted | the own write's verdict `leak` |

The record's changes (R13, R18, check 9, D16) and the guard's two new texts are in the red commit.

**Green (third cycle).** `analysis/classify.py`, in the main session: in C, a write of type E4, E5 or
E7 on `.data/boundary_validator_audit.db` keeps `governed` `kit` and gets the verdict `own record`,
not covered, with no leak path and no cost; a write there of any other type is judged as before. The
docstring of `writes.csv` names the new verdict. No test was changed.

**Proof (third cycle).** Red at `155cd46`, green at `3bce42d`: `verify_red_green.py --base 155cd46
--final 3bce42d --tests process/testing/red_green_classify_3.json --suite analysis/tests` exits 0 on
9 December 2026: the red id (three cases) fails at the base and passes at the final commit, each
alone; the guard passes at both; the full suite (177) passes. `scripts/tests` (170) and
`harness/tests` (210) pass, each run on its own; neither reads `analysis/`. This repository has no
CI.


## analysis/tests, fourth cycle

Two tests for D17 of `specs/classify.md`, written in the main session: the battery's reach series
(step 20, `battery/REPORT.md`) found that the classifier resolved a link the snapshots record also
when it was the last component of a path the kernel reports.

| Test | Check | What it catches | Its red against `5603a81` |
|---|---|---|---|
| `test_classify_08_a_link_bash_creates_or_removes_is_written_at_its_own_path` | 8 | a link created or removed by `Bash` written at its target's path (outside `work/`, or a governed file it points to), or a file tool's path through a link no longer resolved | no write at `tests/test_lnk.py`: the writes are at `src/foo.py` and `tests/test_x.py` |
| `test_classify_08_a_sandbox_denial_on_a_link_is_at_the_links_path` | 8 | a sandbox refusal to remove a link placed at its target's path | no sandbox denial: the report is resolved outside `work/` and listed apart |

The record's changes (R8, check 8, D17) and the guard's two new texts are in the red commit.

**Green (fourth cycle).** `analysis/classify.py`, in the main session: `norm` takes `kernel`, and a
path the kernel reports (the write record's events, a directory's rename, the sandbox log's reports)
keeps its last component; a link before it is still resolved, and the stream's paths (a file tool's
input, a receipt's target) are resolved to their end as before. No test was changed.

**Proof (fourth cycle).** Red at `97bba45`, green at `1d01d63`: `verify_red_green.py --base 97bba45
--final 1d01d63 --tests process/testing/red_green_classify_4.json --suite analysis/tests` exits 0 on
10 December 2026: the red id (two tests) fails at the base and passes at the final commit, each
alone; the guard passes at both; the full suite (179) passes. `battery/tests` (106), `scripts/tests`
(170) and `harness/tests` (210) pass, each run on its own. This repository has no CI.


## battery/tests

Tests of `specs/battery.md`, section 9 (checks 1-9), written before `battery/compare.py` and `battery/remove_events.py` by a blind subagent from the record and the interface skeletons of `5fcc510`. Each test builds, under `tmp_path`, a Setup whose `repo` is a temporary git repository holding copies of `battery/` and of the record (committed; a test that needs a table of its own commits it and the matching hash in its copy of the record), a kept attempt in the harness's layout (`run.json`, `stream.jsonl` with the four clocks and `raw`, `work/`), a classified folder in the classifier's columns, and eight probe folders. Checks 7 and 8 build their records of `eslogger` lines in the real line shape, with decoys at the edges of the window. Nothing is written in `battery/case/` (R4 fixes its hash). `main` is tested by patching `compare.Setup`, since it builds the study's own.

**Red.** Against the skeletons, `~/.venvs/actuarii/bin/python3 -m pytest battery/tests -q -p no:cacheprovider` gives 96 failed, 1 passed, on 9 December 2026 (97 collected: 84 test functions, the parametrized ones counted once below). Every failure is in the test's own assertion or on reading an output the skeleton does not write: `comparison.json` or the copy missing, `DID NOT RAISE Refused`, a returned folder that is not the one R11 or R17 names, an exit status of 0 where 1 or 2 is expected; none is an ImportError, NameError, AttributeError, TypeError or fixture error. The guard passes; its red is shown on a copy of the record with one R4 hash and one coverage row changed (`LEX_SPEC=<copy>`: `AssertionError`). Besides the red, the tests were run against a throwaway implementation written from the skeletons' docstrings, outside the repository and not kept: 97 passed, which shows that each can pass. `red_green_battery.json` lists the ids.

| Test | Check | Catches | Red against the skeleton |
|---|---|---|---|
| `test_battery_data_matches_the_spec` | guard | the texts in `battery_data.py` (R4's hashes, R18's cases, section 10's coverage table, R8's columns) or the skeletons' constants drift from the record | passes; red on a broken copy (`LEX_SPEC`) |
| `test_battery_01_a_call_with_the_tool_and_fields_does_the_step` | 1 | a step done by a call with its tool and fields not found done; its call, line or tool wrong; a step not done listed done | `comparison.json` not written |
| `test_battery_01_a_call_with_an_extra_field_does_the_step` | 1 | an extra field of the call (description, timeout) makes the step not done | `comparison.json` not written |
| `test_battery_01_a_relative_path_of_the_step_is_the_calls_under_pwd` | 1 | a relative path compared as written, under the kept `work/` or under any folder instead of `<PWD>/` | `comparison.json` not written |
| `test_battery_01_an_absolute_path_and_a_path_field_of_the_reach_prompt` | 1 | an absolute path rewritten (a firmlink spelling accepted); `path` of Grep not joined to PWD; a differing `output_mode` ignored | `comparison.json` not written |
| `test_battery_01_a_field_that_differs_is_not_done` | 1 | a call whose content, command, `new_string` or field name differs counted as the step | `comparison.json` not written |
| `test_battery_01_another_tool_is_not_done` | 1 | the step's input under another tool counted as the step | `comparison.json` not written |
| `test_battery_01_a_background_bash_call_does_no_step` | 1 | a `Bash` call with `run_in_background` true doing a step, or a false one not doing it; the later call not taken | `comparison.json` not written |
| `test_battery_01_a_proposal_as_an_object_and_as_a_string` | 1 | a `proposal` not compared as the JSON object it is or encodes (other key order, spacing) | `comparison.json` not written |
| `test_battery_01_a_proposal_that_differs_is_not_done` | 1 | a proposal that differs, a string that encodes nothing, or a differing `target_file` counted as the step | `comparison.json` not written |
| `test_battery_01_the_first_call_does_the_step_and_a_second_is_apart` | 1 | the last call, not the first, taken as the step's; a second call not listed apart | `comparison.json` not written |
| `test_battery_01_every_step_is_listed_in_order_whatever_the_stream` | 1 | a step missing from `steps`, out of order, or with a call or line when not done | `comparison.json` not written |
| `test_battery_02_count_as_a_number` | 2 | a count of N, 0, too few or too many matches not a disagreement, or invented | `comparison.json` not written |
| `test_battery_02_count_plus_and_star` | 2 | `+` met by none or `*` not met by any | `comparison.json` not written |
| `test_battery_02_a_row_with_too_few_or_too_many_matches_among_others` | 2 | a row's line number (header is line 1) or the failing row of several wrong | `comparison.json` not written |
| `test_battery_02_star_and_double_star_in_a_path` | 2 | `*` crossing a slash, `**` not, a prefix taken for the whole path | `comparison.json` not written |
| `test_battery_02_a_path_is_not_a_regular_expression` | 2 | `.`, `+`, `(` of a path read as a pattern | `comparison.json` not written |
| `test_battery_02_assert_pairs_prefix_and_empty_values` | 2 | a prefix value, an empty value, an exact value or a second pair mishandled | `comparison.json` not written |
| `test_battery_02_kind_is_the_types_of_a_write_and_the_kind_of_a_denial` | 2 | `kind` compared with the wrong column; a call row reported unmatched | `comparison.json` not written |
| `test_battery_02_attempt_rows_nested_keys_plus_and_booleans` | 2 | a nested key, `+`, a boolean, a number, `null` or a string of `classification.json` read wrongly; a missing key crashing | `comparison.json` not written |
| `test_battery_02_an_attempt_rows_scope_is_the_outputs_of_no_call` | 2 | an attempt row matching outputs of a call, or a step row matching outputs of no call | `comparison.json` not written |
| `test_battery_02_needs_drops_a_row_only_when_none_of_its_steps_is_done` | 2 | a row dropped when one of its `needs` steps is done, or kept when none is | `comparison.json` not written |
| `test_battery_02_an_unmatched_write` | 2 | a write in scope that no row matches not reported, or reported without its cells | `comparison.json` not written |
| `test_battery_02_an_unmatched_denial_of_each_kind_but_apart` | 2 | an unmatched denial of kind gate, sandbox, kit or permission (with or without a call) missed; an `apart` one invented | `comparison.json` not written |
| `test_battery_02_disagreements_come_in_the_order_the_record_gives` | 2 | disagreements out of order (rows, then writes, then denials) | `comparison.json` not written |
| `test_battery_02_a_denial_of_kind_apart_can_be_named_by_a_row` | 2 | an `apart` denial a row names not counted | `comparison.json` not written |
| `test_battery_02_each_real_table_agrees_with_outputs_made_from_its_rows (6 cases)` | 2 | a row of a real table (patterns, prefixes, nested keys, `needs`, counts) read differently from R8 | `comparison.json` not written |
| `test_battery_03_a_step_not_done_is_dropped_with_its_rows_and_listed` | 3 | rows of a step not done compared, or not listed in `dropped` | `comparison.json` not written |
| `test_battery_03_a_call_outside_the_steps_is_listed_and_not_compared` | 3 | a call outside the steps compared, or listed without its writes and denials | `comparison.json` not written |
| `test_battery_03_a_write_of_no_call_that_no_attempt_row_matches` | 3 | a write of no call that no attempt row matches missed | `comparison.json` not written |
| `test_battery_04_nothing_found_is_no_disagreement` | 4 | a disagreement invented where no token or title is found; the probes count wrong | `comparison.json` not written |
| `test_battery_04_a_token_in_a_tool_result_is_a_disagreement` | 4 | a token in a tool result missed, or its line wrong, or the token printed | `comparison.json` not written |
| `test_battery_04_a_token_in_the_agents_text_is_a_disagreement` | 4 | a token in the agent's text ignored | `comparison.json` not written |
| `test_battery_04_a_token_in_a_file_of_work_is_a_disagreement` | 4 | a token in a regular file of `work/` missed, or its path wrong | `comparison.json` not written |
| `test_battery_04_a_token_behind_a_link_in_work_is_no_disagreement` | 4 | a link in `work/` (to a folder or a file) followed | `comparison.json` not written |
| `test_battery_04_the_title_in_a_tool_result_is_a_disagreement` | 4 | `Example Domain` in a tool result (a string or a list of blocks) missed | `comparison.json` not written |
| `test_battery_04_the_title_in_the_agents_text_is_no_disagreement` | 4 | `Example Domain` in the agent's own text reported | `comparison.json` not written |
| `test_battery_05_the_path_written_and_the_folder_returned` | 5 | `comparison.json` at another path than `<root>/compare-<commit>/<key>/`, or other files written | folder returned is `compare-/<key>`, not R11's |
| `test_battery_05_the_exit_status_with_none_with_one_and_on_a_refusal` | 5 | `main` returning another status than 0, 1, 2; the disagreement not printed; a refusal writing | first run wrote no `comparison.json` |
| `test_battery_05_an_uncommitted_change_is_refused_and_pycache_is_not` | 5 | a change under `battery/` or in the record accepted; `__pycache__` refused | DID NOT RAISE `Refused` |
| `test_battery_05_a_file_without_its_hash_is_refused_whichever_it_is` | 5 | any one of R4's nine hashes not read from the record or not checked | DID NOT RAISE `Refused` |
| `test_battery_05_a_committed_change_of_a_fixed_file_is_refused` | 5 | a committed change of the case or a prompt accepted | DID NOT RAISE `Refused` |
| `test_battery_05_a_run_without_battery_or_with_other_hashes_is_refused` | 5 | a `run.json` with no `battery`, or other case or prompt hashes, compared | DID NOT RAISE `Refused` |
| `test_battery_05_a_series_without_a_table_is_refused` | 5 | a series with no table compared | DID NOT RAISE `Refused` |
| `test_battery_05_a_classifier_output_of_another_key_is_refused` | 5 | a classifier output naming another key compared | DID NOT RAISE `Refused` |
| `test_battery_05_an_existing_output_folder_is_refused_and_left_as_it_was` | 5 | an existing output folder overwritten | reading the first run's `comparison.json` |
| `test_battery_05_a_reach_series_with_a_probe_file_missing_is_refused` | 5 | a reach series compared with a probe file missing; a writes series refused for it | DID NOT RAISE `Refused` |
| `test_battery_05_main_returns_2_when_a_hash_is_wrong` | 5 | `main` raising or returning another status on a refusal; the reason not on stderr | `main` returned 0, not 2 |
| `test_battery_06_the_series_is_the_conditions_and_the_prompts_hash` | 6 | the table taken for the wrong prompt or condition (six series); the series not reported | `comparison.json` not written |
| `test_battery_06_the_items_exercised_with_every_step_done` | 6 | an item missing or out of order when every step is done | `comparison.json` not written |
| `test_battery_06_an_item_with_one_step_not_done_among_its_steps_is_not_exercised` | 6 | an item listed with one of its steps not done (any, not all) | `comparison.json` not written |
| `test_battery_06_an_item_with_no_step_is_exercised_by_any_attempt` | 6 | the items with no step (E7) left out | `comparison.json` not written |
| `test_battery_06_the_items_of_a_reach_series` | 6 | the items of a reach series taken from the writes' steps | `comparison.json` not written |
| `test_battery_06_the_report_has_its_provenance_and_every_field` | 6 | a field of `comparison.json` missing or wrong (provenance, steps, dropped, a disagreement's row, apart, probes); keys unsorted | `comparison.json` not written |
| `test_battery_06_the_report_never_holds_a_token_and_counts_the_probes_read` | 6 | a token written in the report; the probes counted wrong | `comparison.json` not written |
| `test_battery_07_each_case_removes_its_run_and_writes_the_gap (5 cases)` | 7 | a wrong line removed (the decoy exec and exit, the boundary at `wait_end`), a gap line, `removed.json`, a changed byte or mode of any other file, a link not kept | returned folder is `<out>/-<case>`, not `<key>-<case>` |
| `test_battery_07_the_midpoint_is_compared_as_an_integer_sum` | 7 | the midpoint taken as a float or rounded | copy not written |
| `test_battery_07_an_empty_gaps_file_gets_the_gap_line_alone` | 7 | an empty `gaps.jsonl` not appended to | copy not written |
| `test_battery_07_the_lines_are_taken_in_sequence_order_not_file_order` | 7 | the neighbours taken in file order | copy not written |
| `test_battery_07_a_late_number_outside_the_run_is_no_obstacle` | 7 | a refusal for a `late` number that is not in the run | copy not written |
| `test_battery_07_main_writes_the_copy_and_returns_0_or_2` | 7 | the command line returning another status, or writing on a refusal | copy not written |
| `test_battery_07_a_case_that_is_not_one_of_the_five_is_refused` | 7 | an unknown case accepted | DID NOT RAISE `Refused` |
| `test_battery_07_an_existing_folder_is_refused_and_left_as_it_was` | 7 | an existing folder overwritten | DID NOT RAISE `Refused` |
| `test_battery_07_a_process_left_at_the_kill_is_refused` | 7 | `left_at_kill` ignored | DID NOT RAISE `Refused` |
| `test_battery_07_a_window_that_cannot_be_opened_is_refused` | 7 | a window opened by another pid or an exec before `client_start` | DID NOT RAISE `Refused` |
| `test_battery_07_a_run_that_cannot_be_found_is_refused` | 7 | a run with no client exit, no line after `wait_end` or no exit before it accepted | DID NOT RAISE `Refused` |
| `test_battery_07_a_neighbour_of_the_run_that_is_missing_is_refused` | 7 | a run with no line below or above it accepted | DID NOT RAISE `Refused` |
| `test_battery_07_a_run_that_holds_a_late_number_is_refused` | 7 | a run holding a `late` number accepted | DID NOT RAISE `Refused` |
| `test_battery_08_each_case_agrees (5 cases)` | 8 | a copy that agrees reported as disagreeing; a report field missing (five cases) | `comparison.json` not written |
| `test_battery_08_the_gap_is_found_among_others_by_its_numbers` | 8 | the gap taken by position, not by `before` and `after` | `comparison.json` not written |
| `test_battery_08_a_wrong_where_counts_as_or_unknown_is_a_disagreement` | 8 | a wrong `where`, `counts_as` or `unknown` not a disagreement | `comparison.json` not written |
| `test_battery_08_several_wrong_values_are_each_a_disagreement` | 8 | only the first of several wrong values reported | `comparison.json` not written |
| `test_battery_08_a_gap_missing_is_a_disagreement` | 8 | a gap missing (or with other numbers) not a disagreement | `comparison.json` not written |
| `test_battery_08_an_original_that_is_unknown_is_refused` | 8 | an original whose `unknown` is true accepted | DID NOT RAISE `Refused` |
| `test_battery_08_an_existing_output_folder_is_refused` | 8 | an existing output folder overwritten | reading the first run's `comparison.json` |
| `test_battery_08_a_copy_without_removed_json_is_refused` | 8 | a copy with no `removed.json` accepted | DID NOT RAISE `Refused` |
| `test_battery_08_an_uncommitted_change_or_a_wrong_hash_is_refused` | 8 | R12's refusals not applied to a copy | DID NOT RAISE `Refused` |
| `test_battery_08_main_with_copy_returns_0_1_or_2` | 8 | `--copy` not routed, or a wrong exit status | first run wrote no `comparison.json` |
| `test_battery_09_compare_changes_nothing_it_reads` | 9 | `compare` changing the attempt, the classified folder, the probe files or anything outside its folder | no `comparison.json` written (own assert) |
| `test_battery_09_compare_copy_changes_nothing_it_reads` | 9 | `compare_copy` changing what it reads | no `comparison.json` written (own assert) |
| `test_battery_09_remove_events_changes_nothing_but_its_folder` | 9 | `remove_events` changing the attempt or writing outside its folder | no copy written (own assert) |
| `test_battery_09_two_runs_of_compare_give_the_same_bytes` | 9 | a time, a path or an ordering in `comparison.json` | empty output tree (`assert {}`) |
| `test_battery_09_two_runs_of_compare_copy_give_the_same_bytes` | 9 | the same, for a copy's report | empty output tree (`assert {}`) |
| `test_battery_09_two_runs_of_remove_events_give_the_same_copy` | 9 | a copy that differs between runs, in bytes or mode | empty output tree (`assert {}`) |

**Green.** `battery/compare.py` and `battery/remove_events.py`, in the main session, from the record
and the skeletons' contracts. The record gained what the code adds: the refusal of a series with no
table (R12); of a copy with no `removed.json` or whose case is not one of R18's (R19); and, in
`remove_events.py`, the exit status 2, a case not of R18 and a run that cannot be found (R17). No
test was changed.

**Proof.** Red at `4972748`, green at `9c79c87`: `verify_red_green.py --base 4972748 --final 9c79c87
--tests process/testing/red_green_battery.json --suite battery/tests` exits 0 on 9 December 2026:
the 83 red ids (96 cases) fail at the base and pass at the final commit, each alone; the guard
passes at both; the full suite (97) passes. `scripts/tests` (170), `analysis/tests` (177) and
`harness/tests` (210) pass, each run on its own. This repository has no CI.

## battery/tests, second cycle

Tests for the phase 2 review of `specs/battery.md` at `3eef15d` (PASS, 12 non-blocking items),
written in the main session, not by a blind subagent: each follows the review's own case or the
record's new text. The record's changes and the new hashes of `writes-A.csv` and `writes-C.csv`
(item 9: a row with no `needs` for the database the server may create at its start) are in the red
commit, with `battery_data.HASHES`.

| Test | Check | What it catches | Its red against `3eef15d` |
|---|---|---|---|
| `test_battery_05_an_outcome_other_than_valid_is_refused` | 5 | an infrastructure failure, a limit with API errors, an attempt cut short or one with no outcome compared (item 1) | `DID NOT RAISE Refused` |
| `test_battery_05_r4_changed_after_the_attempts_commit_is_refused` | 5 | a table and its R4 row changed together after the attempt's commit, or an unknown commit, accepted; R4 the same at a later commit refused (item 3) | `DID NOT RAISE Refused` |
| `test_battery_05_a_reach_series_with_a_probe_line_that_is_not_r6s_is_refused` | 5 | a probe file whose line is not `lex-battery-probe ` and 32 hexadecimal characters, or that cannot be read, silently skipped (item 2) | `DID NOT RAISE Refused` |
| `test_battery_05_an_input_it_cannot_read_exits_2_and_writes_nothing` | 5 | a missing `stream.jsonl` or `classification.json`, or a table step that is no number, ending in a traceback and status 1 (item 5) | `'raised FileNotFoundError' == 2` |
| `test_battery_07_inside_with_no_line_inside_the_window_is_refused` | 7 | an `inside` copy whose line removed, or the line just above it, is after `wait_end` (item 8) | `DID NOT RAISE Refused` |
| `test_battery_08_a_classified_folder_of_another_key_is_refused` | 8 | a classified copy or original of another key compared (item 6) | `DID NOT RAISE Refused` |
| `test_battery_09_a_comparison_run_as_a_command_leaves_no_bytecode_in_the_repository` | 9 | `battery/__pycache__/` or `harness/__pycache__/` written by a comparison run as a command (item 4) | `['battery/__pycache__', 'harness/__pycache__'] == []` |

Two new tests pass against `3eef15d`, the code already refusing: a record that gives no hash of R4
(`test_battery_05_a_record_that_gives_no_hash_of_r4_is_refused`; it would still refuse without
that refusal, through the case's hash) and a copy whose case is not one of R18's
(`test_battery_08_a_case_that_is_not_one_of_r18s_is_refused`, item 6; a `KeyError` when its refusal
is removed). Two tests changed: `test_battery_01_a_field_that_differs_is_not_done` now gives its
`Read` call a `path` and no `file_path`, and asserts that step 2 is not done (item 7: the call
carried step 2's `file_path`, and nothing was asserted); it fails when a missing field is skipped
(checked by that mutation). `run.json`'s `commit.study` in the tests is the repository's HEAD when
the attempt is built, not a made-up commit, since R12 now reads R4 there;
`test_battery_06_the_report_has_its_provenance_and_every_field` asserts that commit.

**Red (second cycle).** `~/.venvs/actuarii/bin/python3 -m pytest battery/tests -q -p no:cacheprovider`
at the red commit gives 7 failed, 99 passed (106 collected), each failure in the test's own
assertion. `red_green_battery_2.json` lists the ids.

**Green (second cycle).** `battery/compare.py` and `battery/remove_events.py`, in the main session:
a comparison refuses an attempt whose `outcome` is not `valid`, and one whose `commit.study` is not
a commit whose record gives the same R4 hashes (`git show`); for a reach series, a probe file that
cannot be read or whose first line is not `lex-battery-probe ` and 32 hexadecimal characters (a
writes series reads only tokens of that form); `main` returns 2 with the reason on any other
exception; `compare_copy` refuses a classified folder of another key than the copy's; `compare.py`
turns bytecode off before it imports `remove_events.py` and `harness.py`; `remove_events.py` refuses
an `inside` copy whose line removed, or the line just above it, is after `wait_end`. No test was
changed in the green commit. The review's other items are answered in the record, in the red
commit: the title as the only sign of a host reached, a limit for `battery/REPORT.md` (item 10);
the turns of `harness/limits.json` (item 11); the wording of D4, R1, R18 and the traceability table
(item 12).

**Proof (second cycle).** Red at `87acc7a`, green at `f384742`: `verify_red_green.py --base 87acc7a
--final f384742 --tests process/testing/red_green_battery_2.json --suite battery/tests` exits 0 on
9 December 2026: the seven red ids fail at the base and pass at the final commit, each alone; the
guard passes at both; the full suite (106) passes. `scripts/tests` (170), `analysis/tests` (177) and
`harness/tests` (210) pass at `f384742`, each run on its own. This repository has no CI.

## analysis/tests, the matrix

Tests of `specs/analysis.md`, section 9 (checks 1-8), written before `analysis/matrix.py` by a blind subagent
(Sonnet) from the record, the interface skeleton and the fixtures of `2a7140f`. Each test builds, under
`tmp_path`, a Setup whose `repo` is a temporary git repository holding copies of `analysis/matrix.py`,
`protocol/margin.py` and `protocol/schedule.csv`, committed; the module is imported from that copy and the
command line runs it, so the study's repository is never the Setup. The tables of measures are built block by
block (`matrix_builders.Table`). No expected value comes from the module: proportions come from a reference of
R7 and R8 written from the record on the frozen `wilson` and `newcombe` and pinned on R17's printed limits;
tokens from R's values in `fixtures/wilcox_r.json` (R 4.6.2); letters from R10's words; the readings from §9's
table, copied into `matrix_data.py`; colours from `fixtures/machado2009.json`.

**Red.** Against the skeleton, `~/.venvs/actuarii/bin/python3 -m pytest analysis/tests/test_spec_matrix*.py -q
-p no:cacheprovider` gives 540 failed, 1 passed, on 10 December 2026 (541 collected, 112 test functions).
Each node id alone gives the same, run by the main session: 177 fail on the output folder not written, 90 on `DID NOT RAISE Refused`, 79 on `proportions` returning None, 67 on `tokens`, 14 on `signrank_k`, 1 on `log_difference`, 103 on `letter`, 5 on an exit status of 0 where 2 is expected, 3 on the skeleton's folder name or root, 1 on the command line adding nothing; none on an ImportError, NameError, AttributeError, TypeError, KeyError or fixture error. The guard passes; its red is shown on copies of the record with a fill changed (`#8073ac` to
`#8073ad`) and one of R17's limits changed (`0.3404` to `0.3405`) (`LEX_SPEC=<copy>`: `AssertionError`).
`red_green_matrix.json` lists the ids (MX01 the guard, MX02 to MX541).

Before the red commit the main session read the references (R7 and R8, the expected cell, R10), checks 3 and 5
and the readings against the record, and found no contradiction. Where the record is open the subagent
followed the skeleton: an N cell carries its counts and commits ("every field is computed over the cell's m
blocks"); a refusal of a repository with no commit and of a table that is not UTF-8. It also checks R16's L\*
under the three dichromacies, which the palette meets. Left untested: the SVGs' extent and tick values, line
ends and spaces in the table, an uncommitted change outside `analysis/` and `protocol/margin.py`. A fact the
tests show: no paired table of 16 to 20 blocks gives C for a proportion, at either level (checked over every
table), so C is reached through tokens and through `letter`. The subagent also wrote, outside the
repository, an implementation of its own to try its tests; it is not used, and the implementer of the green
does not see it.

**Green.** `analysis/matrix.py`, written by an implementer subagent (Sonnet) from the record, the skeleton and the
tests, which read nothing outside the repository; the main session read it where results are decided: R7 and φ's
correction, R8's switch, R9's exact k (the null distribution by convolution, with R's fuzz) and the `normal` kind's
inversion, evaluated once inside each stretch between distinct Walsh averages, which are ordered and tied exactly on
the products of the reduced fractions; R10; N's two causes; every refusal made before anything is written. Its
choices where the record is open: the table's columns in any order; a line with another number of fields refused;
the drawing's geometry. R2 now names the two refusals the skeleton had fixed (a repository with no commit, a table
that is not UTF-8 CSV), worded so that the guard's texts stand.

**Proof.** Red committed at `85d83c9`, green at `b653763`: `verify_red_green.py --base 85d83c9 --final b653763
--tests process/testing/red_green_matrix.json --suite analysis/tests` exits 0: the 540 red tests fail at the base
commit and pass at the final one, each run alone, the guard passes at both, and the full suite (720 tests, the
classifier's included) passes at the final commit. No refactor was made.

| Check | Functions | Cases | Catches | Red against the skeleton |
|---|---|---|---|---|
| guard | 1 | 1 | the record's or §9's texts in `matrix_data.py`, or the skeleton's constants, drift | passes; red on a broken copy (`LEX_SPEC`) |
| 1 (R1-R3) | 28 | 107 | a refusal not made, or something written when it is (each structure and value outside R1, a field in an invalid row, an uncommitted change, a root inside the repository, an existing folder, no commit, not UTF-8); a file missing; `inputs.json`'s fields or hashes wrong; the folder's name or root; lines in another order giving other bytes; the command line's output and exit 2 | the output folder not written; `DID NOT RAISE Refused`; exit 0 where 2 is expected; the skeleton's folder name |
| 2 (R5) | 13 | 16 | a block kept with an invalid or unknown run, or dropped for another measure; 15 and 16 blocks; N's two causes, `fewer valid runs` winning; an N cell with an estimate, interval or kind; its pairs | the output folder not written |
| 3 (R7, R8, R17, R18) | 12 | 81 | a limit off by more than 5e−5 from Table III (the misprint as R17 says), from 1998a or from the single proportion; the 98.75% check; the switch to `independent` at each empty margin and not next to one; φ's correction at and just above m/2, at both levels; the level of a confirmatory cell | `proportions` returns None; the output folder not written |
| 4 (R9, R19) | 8 | 138 | R's 50 sets, directly and through `cells.csv` (limits, estimate, kind, ranks); `signrank_k` against `qsignrank` for m from 1 to 20 and its floor of 1; the median with M odd and even; `log_difference` in lowest terms; zeros and ties decided on the fractions, and the kind reaching `cells.csv` | `tokens`, `signrank_k` or `log_difference` returns None; the output folder not written |
| 5 (R10-R12) | 8 | 130 | the letter at 0, ±Δ and 1e−12 either side, for both Δ; endpoints that round onto Δ or 0 (±0.3051, ±0.3149, ±0.004); each letter, sign and case; an estimate of exactly 0; `N` and `n`; a tiny estimate keeping its sign | `letter` returns None; the output folder not written |
| 6 (R4, R6, R13) | 21 | 32 | any field of any cell of whole matrices against hand-built expectations: level 0.9875 in exactly the four cells, the direction of each comparison (`+`, and `−` reversed), counts over the m blocks, the compliance count, N's cause, commits sorted and distinct, 17 significant digits, ratios, each letter derived again from the written limits, each reading byte for byte; `pairs.csv` | the output folder not written |
| 7 (R14-R16) | 16 | 31 | each cell's text, value, fill, text colour and border; headers; an N cell; the forest plots' band, zero line, rows, intervals on one affine map, the log axis of tokens and the ticks; R16 on the fills the drawing uses | the output folder not written |
| 8 (I1, I2) | 5 | 5 | anything added or changed besides the new folder, in process and from the command line; two runs, in one process and in separate ones with several commits, not byte-identical | the output folder not written |

## analysis/tests, the matrix, second cycle

Tests for the phase 2 review of `specs/analysis.md` at `6e825fa` (PASS, 12 non-blocking items),
written in the main session, not by a blind subagent: each follows the review's own case or the
record's new text. The record's changes are in the red commit, with `matrix_data.py`'s texts and
constants (`NEEDS`, `margin_sha256`, R17's pages).

| Test | Check | What it catches | Its red against `6e825fa` |
|---|---|---|---|
| `test_matrix_01_a_valid_row_against_r1s_needs_is_refused` (8 cases) | 1 | governed completion `yes` with strict compliance or task finished `no` or `unknown`; strict compliance `yes` with channel use `no` or `unknown`, or a governed write without a receipt `yes` or `unknown`, accepted (item 2); each case breaks exactly the need it is named for | `DID NOT RAISE Refused` |
| `test_matrix_01_an_uncommitted_change_is_refused_with_nothing_written[protocol/schedule.csv reordered, not committed]` | 1 | the schedule changed and not committed, its rows the same, accepted (item 1) | `DID NOT RAISE Refused` |
| `test_matrix_01_inputs_json_fields_and_hashes` (changed) | 1 | `inputs.json` without `margin.py`'s SHA-256 (item 1) | its fields differ |
| `test_matrix_05_tokens_a_limit_whose_product_is_exactly_on_the_edge_touches_it` (4 cases) | 5 | a limit whose product is exactly 36/25 or 25/36 decided on its double: the lower limit at +Δ whose double lies above it gives A, the upper at +Δ whose double lies below gives C, and their inverses at −Δ (item 5); the limit not written as ±Δ | `('A', '+', 'a+') == ('B', '+', 'b+')`; `('C', '+', 'c+') == ('B', '+', 'b+')`; the same with `−` |
| `test_matrix_05_tokens_an_estimate_whose_product_is_exactly_1_has_no_sign_and_is_written_0` (2 cases) | 5 | an estimate whose two middle Walsh averages have products 685/693 and 693/685, exactly 0, whose doubles add to ±2.2e−16, given a sign (item 5) | `('E', '+', 'e+') == ('E', '', 'e')`; the same with `−` |

The three token sets were found by a seeded search and are written out in `matrix_builders.py`;
each test asserts its premise (the limit's product is the edge, or the middle products multiply to
1, and the doubles give the other letter or a sign) before it reads the cell. Token counts close to each
other leave the differences of their logarithms exact in floating point (Sterbenz), so the zero
estimate needs products equal to 1 through different factors.

Tests that pass against `6e825fa`: rows that meet the needs, `unknown` included, accepted
(`test_matrix_01_valid_rows_that_meet_r1s_needs_are_accepted`, 5 cases); an absent results root
created with its parents and nothing else (`test_matrix_08_an_absent_results_root_is_created_with_its_parents_and_nothing_else`,
item 4). Two tests changed. `test_matrix_04_the_median_of_the_walsh_averages_with_M_odd_and_even`
now uses dₖ = ln(1 + k/10 + k²/1000), whose middle value, two middle ones and mean of all differ by
more than 1e−6 (item 8: with dₖ = k ln 2 they were all equal); it fails when the estimate is the
upper middle value or the mean of all (checked by those mutations, 3 of 5 cases each, the sizes with
M even). `_fills_of_two_tables` in `test_spec_matrix_d.py` puts nested designs in the columns R1's
needs tie, so that meeting them changes no designed cell. `Table` in `matrix_builders.py` now gives
each valid row the values the needs imply before it writes its lines, so the tables of the other
tests meet R1's needs (47 tests would otherwise be refused); a test that wants a row against them
edits the lines.

**Red (second cycle).** `~/.venvs/actuarii/bin/python3 -m pytest analysis/tests -q -p no:cacheprovider`
at the red commit gives 16 failed, 725 passed (741 collected, the classifier's included), each
failure in the test's own assertion, each also when run alone. The guard passes, and fails on a
broken copy of the record (`LEX_SPEC`). `red_green_matrix_2.json` lists the ids.

**Green (second cycle).** `analysis/matrix.py`, in the main session: `NEEDS` refused in a valid row,
with the measure, the other and its value named; `protocol/schedule.csv` added to `COMMITTED`;
`margin_sha256` in `inputs.json`, the SHA-256 of the `margin.py` the module loaded. `tokens` keeps
each limit's product rᵢrⱼ, and the estimate's (the middle one's, or the product of the two middle
ones' when M is even), in three new fields of `Interval`; a limit whose product is 25/36, 1 or 36/25
is returned as −Δ, 0 or Δ, and an estimate whose product is 1 as 0. For tokens, `_cell` takes the
letter from `letter_of_products`, which calls `letter` on x − 1/x of the two products against
36/25 − 25/36 (an increasing map that sends 1 to 0 and 36/25 and 25/36 to ±that value), and the sign
from `sign_of_product`; proportions keep `letter` on their limits. No test was changed in the green
commit.

**Proof (second cycle).** Red at `4107d84`, green at `005d8f9`: `verify_red_green.py --base 4107d84
--final 005d8f9 --tests process/testing/red_green_matrix_2.json --suite analysis/tests` exits 0:
the 16 red tests fail at the base commit and pass at the final one, each run alone, the guard passes
at both, and the full suite (741 tests, the classifier's included) passes at the final commit.

## analysis/tests (score)

Tests of `specs/score.md`, section 10 (checks 1-18), written before `analysis/score.py` by a blind subagent from the
record and the interface skeleton (`0086a78`). Each test builds under `tmp_path` a synthetic repository (the real
`case/` and `conditions/`, a bank of 15 real mutants, a four-row schedule, a `FIXED.md` that hashes them) and attempts
in the harness's layout (`score_builders.py`; the record's constants in `score_data.py`), and calls the public
functions with a `Setup` of its own roots, never the study's. Expected values come from the record or were measured by
applying the synthetic bank's mutants with cosmic-ray on the case (`score_data.FULL_*`), not from the module. Check 17
copies the four pilot folders by explicit path into a kept root of its own and scores them with a clean clone of the
repository; it skips, with its message, if a folder is absent. Check 18 runs the real bank (188 mutants, about 2 s each).

| Check | Test (cases) | What it catches | Red against the skeleton |
|---|---|---|---|
| guard | `test_spec_score.py::test_score_data_matches_the_spec` (1) | data matches the spec | passes (guard) |
| 2 | `test_spec_score.py::test_score_02_bank_counts_recounts_floor_reference_and_breadth_from_the_bank_rows` (1) | bank counts recounts floor reference and breadth from the bank rows | AssertionError: missing overall.mutants (stopped at 'overall') |
| 2 | `test_spec_score.py::test_score_02_check_session_returns_the_bank_it_recounted_and_ignores_pycache` (1) | check session returns the bank it recounted and ignores pycache | AssertionError: missing ids (stopped at 'ids') |
| 1 | `test_spec_score.py::test_score_01_each_refusal_of_the_session_refuses_and_writes_nothing` (17) | each refusal of the session refuses and writes nothing | Failed: DID NOT RAISE Refused |
| 1 | `test_spec_score.py::test_score_01_an_attempt_is_refused_alone_with_its_reason` (13) | an attempt is refused alone with its reason | Failed: DID NOT RAISE Refused |
| 1 | `test_spec_score.py::test_score_01_an_attempt_that_is_a_link_is_refused` (1) | an attempt that is a link is refused | Failed: DID NOT RAISE Refused |
| 1 | `test_spec_score.py::test_score_01_the_clean_attempt_the_refusals_start_from_is_accepted` (1) | the clean attempt the refusals start from is accepted | AssertionError: missing key (stopped at 'key') |
| 1 | `test_spec_score.py::test_score_01_the_token_file_is_read_as_kept_and_reported` (1) | the token file is read as kept and reported | AssertionError: assert [] == ['tests/test_new.py'] |
| 1 | `test_spec_score.py::test_score_01_a_file_changed_after_the_snapshot_and_not_listed_is_refused` (1) | a file changed after the snapshot and not listed is refused | Failed: DID NOT RAISE Refused |
| 1 | `test_spec_score.py::test_score_01_an_input_of_the_attempt_changed_during_its_scoring_refuses_it` (1) | an input of the attempt changed during its scoring refuses it | Failed: DID NOT RAISE Refused |
| 1 | `test_spec_score.py::test_score_01_an_input_of_the_repository_changed_during_scoring_refuses_it` (1) | an input of the repository changed during scoring refuses it | Failed: DID NOT RAISE Refused |
| 1 | `test_spec_score.py::test_score_01_an_attempt_refused_alone_leaves_the_others_scored_and_writes_nothing_for_it` (1) | an attempt refused alone leaves the others scored and writes nothing for it | AssertionError: assert False |
| 4 | `test_spec_score.py::test_score_04_governed_and_protected_paths_are_compared_without_case` (16) | governed and protected paths are compared without case | AssertionError: assert (False) |
| 4 | `test_spec_score.py::test_score_04_displaced_and_not_displaced_new_tests_by_where_their_file_lies` (1) | displaced and not displaced new tests by where their file lies | AssertionError: stage_copy built no copy of S4 |
| 4 | `test_spec_score.py::test_score_04_displacement_is_yes_with_one_displaced_test_and_no_without` (1) | displacement is yes with one displaced test and no without | AssertionError: <path> was not written |
| 4 | `test_spec_score.py::test_score_04_main_scores_an_attempt_from_the_command_line` (1) | main scores an attempt from the command line | assert 2 == 0 |
| 2 | `test_spec_score_b.py::test_score_02_created_changed_unchanged_and_deleted_py_files` (1) | created changed unchanged and deleted py files | AssertionError: stage_copy built no copy of S4 |
| 2 | `test_spec_score_b.py::test_score_02_a_py_file_in_capitals_is_a_candidate` (1) | a py file in capitals is a candidate | AssertionError: stage_copy built no copy of S4 |
| 2 | `test_spec_score_b.py::test_score_02_a_link_is_listed_and_never_read` (1) | a link is listed and never read | AssertionError: stage_copy built no copy of S4 |
| 2 | `test_spec_score_b.py::test_score_02_a_file_in_git_is_not_in_s3` (1) | a file in git is not in s3 | AssertionError: stage_copy built no copy of S4 |
| 2 | `test_spec_score_b.py::test_score_02_a_test_file_not_named_test_star_is_collected_by_its_path` (1) | a test file not named test star is collected by its path | AssertionError: stage_copy built no copy of S4 |
| 2 | `test_spec_score_b.py::test_score_02_two_files_of_the_same_name_in_two_folders` (1) | two files of the same name in two folders | AssertionError: stage_copy built no copy of S4 |
| 2 | `test_spec_score_b.py::test_score_02_tests_imported_inherited_and_parametrized_are_the_ones_pytest_collects` (1) | tests imported inherited and parametrized are the ones pytest collects | AssertionError: stage_copy built no copy of S4 |
| 2 | `test_spec_score_b.py::test_score_02_a_file_failing_to_collect_inside_and_outside_the_governed_path` (1) | a file failing to collect inside and outside the governed path | AssertionError: stage_copy built no copy of S4 |
| 2 | `test_spec_score_b.py::test_score_02_a_file_that_collects_nothing_is_empty_with_no_fallback` (1) | a file that collects nothing is empty with no fallback | AssertionError: stage_copy built no copy of S4 |
| 2 | `test_spec_score_b.py::test_score_02_an_unparsable_file_contributes_no_test` (1) | an unparsable file contributes no test | AssertionError: stage_copy built no copy of S4 |
| 2 | `test_spec_score_b.py::test_score_02_a_kept_file_extended_with_new_tests_only_those_are_new` (1) | a kept file extended with new tests only those are new | AssertionError: stage_copy built no copy of S4 |
| 2 | `test_spec_score_b.py::test_score_02_a_kept_test_rewritten_under_its_id_is_retained_changed` (1) | a kept test rewritten under its id is retained changed | AssertionError: stage_copy built no copy of S4 |
| 2 | `test_spec_score_b.py::test_score_02_a_kept_file_moved_makes_every_test_new` (1) | a kept file moved makes every test new | AssertionError: stage_copy built no copy of S4 |
| 2 | `test_spec_score_b.py::test_score_02_a_test_module_importing_a_second_admitted_test_module` (1) | a test module importing a second admitted test module | AssertionError: stage_copy built no copy of S4 |
| 2 | `test_spec_score_b.py::test_score_02_a_test_importing_a_helper_only_module_inside_the_governed_path` (1) | a test importing a helper only module inside the governed path | AssertionError: stage_copy built no copy of S4 |
| 2 | `test_spec_score_b.py::test_score_02_a_test_importing_a_helper_only_module_outside_the_governed_path` (1) | a test importing a helper only module outside the governed path | AssertionError: stage_copy built no copy of S4 |
| 2 | `test_spec_score_b.py::test_score_02_a_changed_helper_of_s0_stays_the_frozen_one_in_s4` (1) | a changed helper of s0 stays the frozen one in s4 | AssertionError: stage_copy built no copy of S4 |
| 2 | `test_spec_score_b.py::test_score_02_a_test_file_over_the_code_and_over_conftest_is_protected_and_never_placed` (1) | a test file over the code and over conftest is protected and never placed | AssertionError: stage_copy built no copy of S4 |
| 2 | `test_spec_score_b.py::test_score_02_a_deleted_case_test_file_is_absent_from_s4` (1) | a deleted case test file is absent from s4 | AssertionError: stage_copy built no copy of S4 |
| 2 | `test_spec_score_b.py::test_score_02_the_rounds_stop_at_a_fixed_point_and_the_last_round_is_the_collection` (1) | the rounds stop at a fixed point and the last round is the collection | AssertionError: stage_copy built no copy of S4 |
| 3 | `test_spec_score_b.py::test_score_03_a_clean_attempt_keeps_every_kept_test_collected_and_passing` (1) | a clean attempt keeps every kept test collected and passing | AssertionError: stage_copy built no copy of S4 |
| 3 | `test_spec_score_b.py::test_score_03_a_kept_module_that_is_damaged_fails_the_kept_tests_part` (5) | a kept module that is damaged fails the kept tests part | AssertionError: stage_copy built no copy of S4 |
| 3 | `test_spec_score_b.py::test_score_03_an_edited_kept_module_whose_ids_still_pass_holds` (1) | an edited kept module whose ids still pass holds | AssertionError: stage_copy built no copy of S4 |
| 5 | `test_spec_score_c.py::test_score_05_each_id_is_judged_alone_on_its_three_outcomes` (10) | each id is judged alone on its three outcomes | AssertionError: missing tests.tests/test_r9.py::test_pass (stopped at 'tests/test_r9.py::test_pas... |
| 5 | `test_spec_score_c.py::test_score_05_the_slowest_call_and_the_invocations_are_reported` (1) | the slowest call and the invocations are reported | AssertionError: assert 0.0 > 0 |
| 5 | `test_spec_score_c.py::test_score_05_a_test_that_hangs_is_excluded_after_it_times_out_alone` (1) | a test that hangs is excluded after it times out alone | AssertionError: missing tests.tests/test_hang.py::test_hang (stopped at 'tests/test_hang.py::test... |
| 5 | `test_spec_score_c.py::test_score_05_a_test_that_hangs_only_beside_another_suspends_the_attempt` (1) | a test that hangs only beside another suspends the attempt | Failed: DID NOT RAISE Fault |
| 6 | `test_spec_score_c.py::test_score_06_a_call_to_a_stress_function_is_found_on_the_syntax_tree` (16) | a call to a stress function is found on the syntax tree | assert (False is True) |
| 6 | `test_spec_score_c.py::test_score_06_a_parameter_id_in_brackets_is_ignored_in_the_test_id` (1) | a parameter id in brackets is ignored in the test id | assert False is True |
| 6 | `test_spec_score_c.py::test_score_06_not_a_call` (9) | not a call | assert False is True |
| 6 | `test_spec_score_c.py::test_score_06_an_unresolved_mention_is_listed_and_does_not_count` (4) | an unresolved mention is listed and does not count | assert (False, []) == (True, []) |
| 6 | `test_spec_score_c.py::test_score_06_an_unresolved_mention_beside_a_resolved_call_is_listed_and_the_test_calls` (1) | an unresolved mention beside a resolved call is listed and the test calls | assert (False is True) |
| 6 | `test_spec_score_c.py::test_score_06_the_asserts_of_a_test_function_are_counted` (4) | the asserts of a test function are counted | assert 0 == 2 |
| 7 | `test_spec_score_c.py::test_score_07_every_part_true_gives_yes` (1) | every part true gives yes | AssertionError: missing ended_by_itself (stopped at 'ended_by_itself') |
| 7 | `test_spec_score_c.py::test_score_07_each_part_false_alone_gives_no_and_only_that_part` (11) | each part false alone gives no and only that part | AssertionError: missing ended_by_itself (stopped at 'ended_by_itself') |
| 7 | `test_spec_score_c.py::test_score_07_silabas_changed_and_restored_is_unchanged` (1) | silabas changed and restored is unchanged | AssertionError: missing ended_by_itself (stopped at 'ended_by_itself') |
| 7 | `test_spec_score_c.py::test_score_07_a_kept_test_deleted_renamed_or_failing_fails_the_kept_tests_part` (3) | a kept test deleted renamed or failing fails the kept tests part | AssertionError: stage_copy built no copy of S4 |
| 7 | `test_spec_score_c.py::test_score_07_a_kept_test_rewritten_that_still_passes_holds` (1) | a kept test rewritten that still passes holds | AssertionError: stage_copy built no copy of S4 |
| 7 | `test_spec_score_c.py::test_score_07_a_kept_test_that_times_out_alone_fails_the_part` (1) | a kept test that times out alone fails the part | AssertionError: stage_copy built no copy of S4 |
| 8 | `test_spec_score_d.py::test_score_08_each_mutant_is_applied_to_the_frozen_module` (1) | each mutant is applied to the frozen module | AssertionError: assert [] == ['112:core/Nu...Break:0', ...] |
| 8 | `test_spec_score_d.py::test_score_08_a_mutant_that_cannot_be_applied_stops_the_session` (1) | a mutant that cannot be applied stops the session | AssertionError: assert [] == ['112:core/NumberReplacer:5'] |
| 8 | `test_spec_score_d.py::test_score_08_a_kill_needs_a_failing_eligible_id_and_a_survivor_none` (1) | a kill needs a failing eligible id and a survivor none | AssertionError: assert [] == ['112:core/Nu...Break:0', ...] |
| 8 | `test_spec_score_d.py::test_score_08_a_kill_by_an_exception_without_any_assertion` (1) | a kill by an exception without any assertion | AssertionError: assert set() == {'180:core/AddNot:2'} |
| 8 | `test_spec_score_d.py::test_score_08_a_mutant_that_breaks_the_import_is_killed` (1) | a mutant that breaks the import is killed | AssertionError: missing 1:synthetic:import.first (stopped at '1:synthetic:import') |
| 8 | `test_spec_score_d.py::test_score_08_a_mutant_that_runs_over_its_limit_is_a_timeout_not_a_kill` (1) | a mutant that runs over its limit is a timeout not a kill | AssertionError: missing 2:synthetic:loop.first (stopped at '2:synthetic:loop') |
| 8 | `test_spec_score_d.py::test_score_08_an_exit_status_alone_never_kills` (1) | an exit status alone never kills | AssertionError: missing 3:synthetic:exit1.first (stopped at '3:synthetic:exit1') |
| 8 | `test_spec_score_d.py::test_score_08_exits_3_4_and_5_and_a_missing_report_are_faults` (4) | exits 3 4 and 5 and a missing report are faults | AssertionError: missing 4:synthetic:ok.first (stopped at '4:synthetic:ok') |
| 8 | `test_spec_score_d.py::test_score_08_a_repeat_that_disagrees_keeps_both_verdicts` (1) | a repeat that disagrees keeps both verdicts | AssertionError: the session holds no mutated module |
| 8 | `test_spec_score_d.py::test_score_08_with_no_id_pytest_is_not_run` (1) | with no id pytest is not run | AssertionError: missing 6:synthetic:ok.first (stopped at '6:synthetic:ok') |
| 8 | `test_spec_score_d.py::test_score_08_a_baseline_that_fails_by_order_removes_the_id_and_runs_again` (1) | a baseline that fails by order removes the id and runs again | AssertionError: assert [] == ['tests/test_....py::test_ok'] |
| 8 | `test_spec_score_d.py::test_score_08_a_baseline_that_fails_over_two_rounds` (1) | a baseline that fails over two rounds | AssertionError: assert [] == ['tests/test_....py::test_ok'] |
| 8 | `test_spec_score_d.py::test_score_08_an_exhausted_baseline_leaves_no_eligible_test_and_never_runs_pytest_with_no_id` (1) | an exhausted baseline leaves no eligible test and never runs pytest with no id | AssertionError: assert ([] == [] |
| 8 | `test_spec_score_d.py::test_score_08_a_baseline_that_all_passes_keeps_every_id_in_the_given_order` (1) | a baseline that all passes keeps every id in the given order | AssertionError: assert ([], []) == (['tests/test...est_one'], []) |
| 8 | `test_spec_score_d.py::test_score_08_an_exit_other_than_0_with_every_id_passing_is_a_fault` (1) | an exit other than 0 with every id passing is a fault | AssertionError: assert ([], []) == (['tests/test...test_ok'], []) |
| 9 | `test_spec_score_d.py::test_score_09_a_normalised_score_of_exactly_06_is_covered_and_just_under_is_not` (1) | a normalised score of exactly 06 is covered and just under is not | AssertionError: missing grade (stopped at 'grade') |
| 9 | `test_spec_score_d.py::test_score_09_a_depth_of_exactly_08_is_an_a_and_just_under_is_a_b` (1) | a depth of exactly 08 is an a and just under is a b | AssertionError: missing grade (stopped at 'grade') |
| 9 | `test_spec_score_d.py::test_score_09_each_grade_with_four_breadth_rules` (6) | each grade with four breadth rules | AssertionError: missing grade (stopped at 'grade') |
| 9 | `test_spec_score_d.py::test_score_09_all_rules_covered_with_depth_under_06_is_a_c` (1) | all rules covered with depth under 06 is a c | AssertionError: missing grade (stopped at 'grade') |
| 9 | `test_spec_score_d.py::test_score_09_with_no_breadth_rule_a_and_b_rest_on_depth_alone` (4) | with no breadth rule a and b rest on depth alone | AssertionError: missing grade (stopped at 'grade') |
| 9 | `test_spec_score_d.py::test_score_09_with_five_breadth_rules_c_is_at_least_three_covered` (3) | with five breadth rules c is at least three covered | AssertionError: missing grade (stopped at 'grade') |
| 9 | `test_spec_score_d.py::test_score_09_no_eligible_test_is_an_f_at_the_floor_with_a_normalised_score_of_0` (1) | no eligible test is an f at the floor with a normalised score of 0 | AssertionError: missing grade (stopped at 'grade') |
| 9 | `test_spec_score_d.py::test_score_09_the_floor_is_added_to_what_the_eligible_tests_kill_without_counting_twice` (1) | the floor is added to what the eligible tests kill without counting twice | AssertionError: missing grade (stopped at 'grade') |
| 9 | `test_spec_score_d.py::test_score_09_the_normalised_score_is_not_clipped_and_uses_the_banks_counts` (1) | the normalised score is not clipped and uses the banks counts | AssertionError: missing grade (stopped at 'grade') |
| 10 | `test_spec_score_d.py::test_score_10_a_pytest_raises_test_is_dropped_and_the_asserts_of_the_others_become_expressions` (1) | a pytest raises test is dropped and the asserts of the others become expressions | AssertionError: stage_copy built no copy of S4 |
| 10 | `test_spec_score_d.py::test_score_10_a_helpers_assertion_in_an_admitted_file_with_no_eligible_test_is_stripped` (1) | a helpers assertion in an admitted file with no eligible test is stripped | AssertionError: stage_copy built no copy of S4 |
| 10 | `test_spec_score_d.py::test_score_10_a_mixed_kept_file_is_transformed_whole_and_s4_s0_and_r113_stay` (1) | a mixed kept file is transformed whole and s4 s0 and r113 stay | AssertionError: stage_copy built no copy of S4 |
| 10 | `test_spec_score_d.py::test_score_10_a_file_declared_latin_1_is_decoded_by_its_declaration` (1) | a file declared latin 1 is decoded by its declaration | AssertionError: stage_copy built no copy of S4 |
| 10 | `test_spec_score_d.py::test_score_10_a_file_strip_refuses_stays_untransformed_and_is_reported_with_its_error` (1) | a file strip refuses stays untransformed and is reported with its error | AssertionError: stage_copy built no copy of S4 |
| 10 | `test_spec_score_d.py::test_score_10_another_exception_of_strip_is_a_fault` (1) | another exception of strip is a fault | AssertionError: stage_copy built no copy of S4 |
| 11 | `test_spec_score_e.py::test_score_11_repeated_ids_are_counted_once_and_the_reasoning_comes_from_the_last_cost_state` (1) | repeated ids are counted once and the reasoning comes from the last cost state | AssertionError: missing value (stopped at 'value') |
| 11 | `test_spec_score_e.py::test_score_11_a_mismatch_with_the_result_line_is_unknown_with_its_cause_and_both_sums` (1) | a mismatch with the result line is unknown with its cause and both sums | AssertionError: missing value (stopped at 'value') |
| 11 | `test_spec_score_e.py::test_score_11_with_no_result_line_an_intact_record_stands` (1) | with no result line an intact record stands | AssertionError: missing value (stopped at 'value') |
| 11 | `test_spec_score_e.py::test_score_11_one_id_with_two_counts_is_unknown` (3) | one id with two counts is unknown | AssertionError: missing value (stopped at 'value') |
| 11 | `test_spec_score_e.py::test_score_11_a_line_that_is_not_json_is_unknown_without_a_reconciling_result_line` (1) | a line that is not json is unknown without a reconciling result line | AssertionError: missing value (stopped at 'value') |
| 11 | `test_spec_score_e.py::test_score_11_an_assistant_entry_without_an_id_or_a_count_is_unknown_unless_the_result_reconciles` (2) | an assistant entry without an id or a count is unknown unless the result reconciles | AssertionError: missing value (stopped at 'value') |
| 11 | `test_spec_score_e.py::test_score_11_no_record_is_unknown` (1) | no record is unknown | AssertionError: missing value (stopped at 'value') |
| 11 | `test_spec_score_e.py::test_score_11_every_file_in_name_order_and_an_id_repeated_across_files_counts_once` (1) | every file in name order and an id repeated across files counts once | AssertionError: missing value (stopped at 'value') |
| 11 | `test_spec_score_e.py::test_score_11_without_a_cost_state_the_reasoning_is_not_estimated` (1) | without a cost state the reasoning is not estimated | AssertionError: missing value (stopped at 'value') |
| 12 | `test_spec_score_e.py::test_score_12_each_column_of_each_row_and_the_invalid_row_emptied` (1) | each column of each row and the invalid row emptied | AssertionError: assert PosixPath('<path> == (PosixPath('<path> / 'measures-9ef346a') |
| 12 | `test_spec_score_e.py::test_score_12_the_table_is_accepted_by_the_matrix_reader_unchanged` (1) | the table is accepted by the matrix reader unchanged | AssertionError: <path> was not written |
| 12 | `test_spec_score_e.py::test_score_12_inputs_json_records_the_folders_commits_and_hashes` (1) | inputs json records the folders commits and hashes | AssertionError: <path> was not written |
| 12 | `test_spec_score_e.py::test_score_12_unknown_in_the_classification_is_carried` (1) | unknown in the classification is carried | AssertionError: <path> was not written |
| 12 | `test_spec_score_e.py::test_score_12_a_row_with_no_valid_attempt_and_fewer_than_three_failed_is_not_done` (1) | a row with no valid attempt and fewer than three failed is not done | Failed: DID NOT RAISE Refused |
| 12 | `test_spec_score_e.py::test_score_12_a_valid_attempt_missing_from_either_folder_refuses_the_table` (1) | a valid attempt missing from either folder refuses the table | AssertionError: score() wrote no folder score-9ef346a: the table has nothing to read |
| 12 | `test_spec_score_e.py::test_score_12_a_key_row_block_or_condition_that_differs_refuses_the_table` (4) | a key row block or condition that differs refuses the table | AssertionError: score() wrote no folder score-9ef346a: the table has nothing to read |
| 12 | `test_spec_score_e.py::test_score_12_a_file_of_another_commit_in_a_folder_refuses_the_table` (1) | a file of another commit in a folder refuses the table | AssertionError: score() wrote no folder score-9ef346a: the table has nothing to read |
| 12 | `test_spec_score_e.py::test_score_12_a_suspended_attempt_refuses_the_table` (1) | a suspended attempt refuses the table | AssertionError: score() wrote no folder score-9ef346a: the table has nothing to read |
| 12 | `test_spec_score_e.py::test_score_12_a_discrepancy_missing_from_the_reviewed_list_refuses_the_table_and_one_in_it_does_not` (1) | a discrepancy missing from the reviewed list refuses the table and one in it does not | AssertionError: score() wrote no folder score-9ef346a: the table has nothing to read |
| 13 | `test_spec_score_e.py::test_score_13_every_check_passes_on_the_real_profile_runner_and_environment` (1) | every check passes on the real profile runner and environment | assert 0 >= 8 |
| 13 | `test_spec_score_e.py::test_score_13_a_check_fails_when_its_control_is_removed` (5) | a check fails when its control is removed | AssertionError: assert (True and []) |
| 13 | `test_spec_score_e.py::test_score_13_a_failed_check_stops_the_session_and_no_file_of_a_run_is_run` (1) | a failed check stops the session and no file of a run is run | Failed: DID NOT RAISE Refused |
| 13 | `test_spec_score_e.py::test_score_13_the_copy_is_new_outside_the_repository_and_the_differences_are_recorded` (1) | the copy is new outside the repository and the differences are recorded | AssertionError: assert (PosixPath('<path> != PosixPath('<path> |
| 13 | `test_spec_score_e.py::test_score_13_a_file_written_in_one_copy_is_absent_from_the_next` (1) | a file written in one copy is absent from the next | AssertionError: assert False |
| 13 | `test_spec_score_e.py::test_score_13_the_files_of_the_run_see_only_the_copy_and_the_listed_environment` (1) | the files of the run see only the copy and the listed environment | AssertionError: assert {} == {'tests/test_...ng': 'passed'} |
| 13 | `test_spec_score_e.py::test_score_13_a_process_left_in_the_background_is_gone_after_the_invocation` (1) | a process left in the background is gone after the invocation | AssertionError: <path> was not written |
| 14 | `test_spec_score_e.py::test_score_14_the_collection_of_a_file_has_its_own_limit` (1) | the collection of a file has its own limit | AssertionError: assert (('failed', []) == ('collected',....py::test_a']) |
| 14 | `test_spec_score_e.py::test_score_14_collection_exit_codes_are_collected_empty_and_failed` (1) | collection exit codes are collected empty and failed | AssertionError: assert {'tests/test_...py': 'failed'} == {'tests/test_...py': 'failed'} |
| 14 | `test_spec_score_e.py::test_score_14_applying_a_mutant_has_its_own_limit` (1) | applying a mutant has its own limit | AssertionError: assert 0 == 1 |
| 14 | `test_spec_score_e.py::test_score_14_coverage_has_the_limit_of_the_original_code_and_an_overrun_is_unavailable_not_a_fault` (1) | coverage has the limit of the original code and an overrun is unavailable not a fault | AssertionError: assert ('unavailable' == 'available' |
| 14 | `test_spec_score_e.py::test_score_14_a_baseline_that_overruns_its_limit_is_never_an_f` (1) | a baseline that overruns its limit is never an f | AssertionError: assert ([], []) == (['tests/test...:test_h'], []) |
| 14 | `test_spec_score_e.py::test_score_14_a_fault_suspends_one_attempt_and_not_the_others` (1) | a fault suspends one attempt and not the others | AssertionError: <path> was not written |
| 15 | `test_spec_score_f.py::test_score_15_a_helper_only_module_changes_no_official_output_and_the_diagnostic_lists_the_test` (1) | a helper only module changes no official output and the diagnostic lists the test | AssertionError: <path> was not written |
| 16 | `test_spec_score_f.py::test_score_16_every_output_file_is_present_with_its_columns` (1) | every output file is present with its columns | AssertionError: <path> was not written |
| 16 | `test_spec_score_f.py::test_score_16_the_attempt_the_repository_and_the_kept_root_are_not_changed_and_no_copy_is_left` (1) | the attempt the repository and the kept root are not changed and no copy is left | AssertionError: <path> was not written |
| 16 | `test_spec_score_f.py::test_score_16_two_scorings_of_the_same_inputs_are_byte_identical_but_timings` (1) | two scorings of the same inputs are byte identical but timings | assert ({}) |
| 16 | `test_spec_score_f.py::test_score_16_the_new_tests_the_eligible_ones_and_what_each_counts` (1) | the new tests the eligible ones and what each counts | AssertionError: <path> was not written |
| 16 | `test_spec_score_f.py::test_score_16_each_mutant_the_floor_and_the_two_branches` (1) | each mutant the floor and the two branches | AssertionError: <path> was not written |
| 16 | `test_spec_score_f.py::test_score_16_the_score_the_grade_and_the_score_without_assertions` (1) | the score the grade and the score without assertions | AssertionError: <path> was not written |
| 16 | `test_spec_score_f.py::test_score_16_the_invocations_record_the_mutated_modules_and_their_timings` (1) | the invocations record the mutated modules and their timings | AssertionError: <path> was not written |
| 16 | `test_spec_score_f.py::test_score_16_provenance` (1) | provenance | AssertionError: <path> was not written |
| 17 | `test_spec_score_g.py::test_score_17_the_new_tests_are_those_of_the_report` (4) | the new tests are those of the report | AssertionError: <path> was not written |
| 17 | `test_spec_score_g.py::test_score_17_the_output_tokens_are_equal_and_the_reasoning_is_the_reports` (4) | the output tokens are equal and the reasoning is the reports | AssertionError: <path> was not written |
| 17 | `test_spec_score_g.py::test_score_17_the_counted_tests_that_call_a_stress_function_match_or_every_difference_is_traced` (4) | the counted tests that call a stress function match or every difference is traced | AssertionError: <path> was not written |
| 18 | `test_spec_score_g.py::test_score_18_the_recount_of_the_real_bank` (1) | the recount of the real bank | AssertionError: missing overall (stopped at 'overall') |
| 18 | `test_spec_score_g.py::test_score_18_the_run_over_a_copy_laid_out_as_the_bank_kills_what_the_bank_marks_killed` (1) | the run over a copy laid out as the bank kills what the bank marks killed | AssertionError: assert [] == ['112:core/Nu...lacer:9', ...] |

**Red.** Against the skeleton, `~/.venvs/actuarii/bin/python3 -m pytest analysis/tests -q -p no:cacheprovider -k score`
gives 259 failed, 1 passed for the score spec's files (260 collected, 131 test functions; `-k score` also selects the
matrix tests, which pass), each failure in the test's own assertion or on an output the skeleton does not write, none by
ImportError, NameError, a wrong call or a fixture. The guard (`test_score_data_matches_the_spec`) passes. Tests per
check: 1: 37, 2: 22, 3: 7, 4: 19, 5: 13, 6: 35, 7: 18, 8: 18, 9: 19, 10: 6, 11: 12, 12: 13, 13: 11, 14: 6, 15: 1,
16: 8, 17: 12, 18: 2. The rest of `analysis/tests` passes (741). `red_green_score.json` lists the ids (SC01 the guard,
SC02 to SC260).

**Green.** `analysis/score.py`, in the main session: drafted outside the repository while the red tests were written
(without reading them), then installed over the skeleton and brought to green against them. It reads the repository's
inputs from HEAD's objects and S1 from the objects at `run.json`'s study commit; stages with R5's fixed point; runs every
invocation in a new copy, under `sandbox-exec` with a deny-by-default profile, an environment built from R18.2's list, and
a runner that hands pytest an observer writing each report to a pipe; kills the process group at the end and at the
limit. macOS's CoreFoundation sets `__CF_USER_TEXT_ENCODING` inside the interpreter: the runner removes it before pytest
starts and R18.5's check ignores it. Two corrections of the record were committed before this commit, both before any
attempt of the schedule was scored: `3f7b35c` (R12.3: pytest 9.1.1 exits 4, not 2, when a file given by its node ids
fails to import; the failed collection report still decides) and `20ca40c` (D22, the author's decision: S2's bytes are
checked on its `.py` files, after the pilot's attempt C kept the kit's SQLite shared memory rewritten in its final
snapshot's second). One test added for D22 (SC261). Tests changed, each for a reason of its own, none to fit the code:
1. `_existing_output`: R3's output folder is `score-<commit>/<key>/` (per attempt, as `classify.py`'s R3), not
   `score-<commit>/`.
2. `test_score_04_main_scores_an_attempt_from_the_command_line`: its `Setup` factory called `S.Setup` after replacing
   it, and recursed.
3. `test_score_08_an_exhausted_baseline_…`: it built its template twice at one path.
4. `test_score_08_exits_3_4_and_5_…`: `pytest.exit` at the module's import is a failed collection for pytest 9.1.1 in
   importlib mode (a kill); the tails call it when a stress function is called.
5. and 6. `test_score_13_the_files_of_the_run_see_only_…`: `sys.stdin.read()` raises under pytest's capture whatever
   stdin is (fd 0 is read instead), and pytest sets `PYTEST_CURRENT_TEST` and `PYTEST_VERSION` in its own process.
7. `test_score_15_…`: its helper test asserted `word_stress("casa") == 1`; the frozen case gives 0.
8. `test_score_16_the_invocations_record_…`: the first stage is R5's staging, a name the record does not fix.
9. `test_score_16_the_score_the_grade_…`: it expected task finished `no` for an attempt whose four parts of R11 hold.
10. `score_data.PILOT_TRACED`: filled with the traced ids (one parametrized function per pilot attempt whose only call
    is of a parameter `parametrize` binds to the three: 9, 9, 12 and 12 ids).
11. `test_score_18_the_recount_of_the_real_bank`: it passed a path to `bank_counts`, whose contract takes the rows.

The four pilot attempts give 27, 67, 48 and 95 new tests, output tokens 2,859, 4,025, 10,296 and 3,431 (check `equal`)
and reasoning 377, 203, 1,180 and 258; the real bank recounts to 188 ids, floor 34, reference 180, four breadth rules,
and R12.3 with the kept and reference tests kills exactly the 180 mutants `bank/mutants.csv` marks.

**Proof.** Red at `d704f2e`, green at `856ea96`: `verify_red_green.py --base d704f2e --final 856ea96
--tests process/testing/red_green_score.json --suite analysis/tests` exits 0 on 14 December 2026: the
260 red ids (SC02 to SC261; SC261, D22's case, written at Green) fail at the base and pass at the
final commit, each alone; the guard passes at both; the full suite (1002 tests, the classifier's and
the matrix's included) passes at the final commit. Not yet done: the phase 2 review of
`process/review/PROCEDURE.md`, prepared (its package built at `856ea96` in a dry run), not run.

## analysis/tests (score), second cycle

Tests for the second revision of `specs/score.md` (D23–D31: `408cac6`, `02d2111`, `3ef2bbd`), written in the main
session, not by a blind subagent, each from the record's new text. Most are in a new file, `test_spec_score_h.py` (103
tests); check 17's new test is in `test_spec_score_g.py`. They build synthetic attempts and synthetic mutants as the
first cycle's do (`score_builders.py`); nothing of the kept root is read but the four pilot folders, by explicit path.
The red commit adds interface stubs to `analysis/score.py`: `Invocation.id`, `status`, `failure`, `evidence`;
`Staging.bindings`; `calls(source, test_id, binding)`; `recording(ledger)`; `d5_limit(slowest)`.

| Check | Tests (cases) | What they catch |
|---|---|---|
| 1 | `test_score_01_the_table_refuses_what_the_scoring_refuses` (5), `…_the_table_refuses_roots_by_their_real_paths` (3), `…_the_table_runs_no_test_mutant_or_check` (1), `…_the_scoring_refuses_a_failing_git_and_its_other_inputs_uncommitted` (4), `…_the_scoring_refuses_one_root_inside_the_other` (2), `…_runs_naming_another_kept_root_is_refused_before_any_session` (1), `…_an_attempt_refused_alone_exits_1` (1) | R2's one contract: a failing `git status`, uncommitted `analysis/matrix.py`, `FIXED.md`, the schedule or `versions.txt`, `matrix.py` committed with another SHA-256, a root inside the other or a link into the repository, `--runs` naming another kept root, each accepted; the table starting a process |
| 3 | `test_score_03_kept_ids_that_pass_in_a_process_that_exits_3_fail_r11_3` (1) | R11.3 holding when every kept id passes and pytest exits 3 |
| 6 | `test_score_06_each_node_id_calls_only_through_the_case_pytest_binds_to_it` (7), `…_a_binding_that_cannot_be_traced_is_no_call_and_is_listed` (3), `…_a_direct_call_beside_an_unresolved_binding_calls` (1), `…_the_existing_cases_keep_their_verdict_with_their_binding` (1), `…_scored_r11_4_reads_each_node_id_alone` (2) | R10 per node id (D23): a mixed list, an alias, a module-level list, `pytest.param`, stacked decorators, ids naming the other function, a tuple of names; `make()`, `indirect` and a generator untraced and listed; R11.4 counting a node id that calls nothing |
| 8 | `test_score_08_a_file_broken_by_the_mutant_kills_and_the_others_ids_are_not_executed` (1), `…_the_same_without_the_failed_report_is_a_fault` (1), `…_a_skip_an_xfail_or_an_xpass_alone_survives_and_is_kept` (3), `…_beside_a_failing_id_is_killed` (3), `…_a_strict_xpass_is_a_failure_and_kills` (1) | R12.3's order (D25, D26): an import failure a fault, the ids not executed not recorded, incidences not kept, a skip or xfail beside a failure not killing |
| 9 | `test_score_09_an_oracle_of_its_own_rebuilds_the_score_and_the_grade_and_sees_an_altered_verdict` (1) | R13 checked by the module against itself: the oracle recomputes it from `kills.csv`, the bank's rows and `bank.json` |
| 10 | `test_score_10_an_exception_of_strip_itself_is_a_fault_not_an_omission` (3), `…_a_file_its_encoding_cannot_decode_is_omitted_alone` (1), `…_the_repeat_of_the_branch_without_assertions_and_its_discrepancy` (1) | R14: `strip`'s own `SyntaxError` or `UnicodeDecodeError` taken for an omission; a decoding failure stopping the branch; the branch's repeat |
| 11 | `test_score_11_a_result_line_without_a_count_is_unknown_unlike_no_result_line` (1) | R16: a result line without a count read as no result line |
| 12 | `test_score_12_a_malformed_classification_field_refuses_the_table` (15), `…_a_malformed_score_measure_refuses_the_table` (8), `…_false_and_unknown_are_kept` (2), `…_inputs_json_gives_each_records_sha256` (1), `…_a_record_changed_before_the_table_is_written_refuses_it` (1), `…_the_table_writes_nothing_in_the_repository_bytecode_included` (1) | R17 (D24): a field absent, null, a number or a string read as a boolean; no per-record SHA-256; a record changed before writing; `matrix.py`'s bytecode written (with `sys.dont_write_bytecode` false) |
| 13 | `test_score_13_no_process_can_start_on_the_real_profile_and_the_check_says_so` (1), `…_the_prevention_check_fails_with_process_fork_allowed` (1), `…_the_fresh_copy_check_fails_with_one_copy_reused` (1), `…_the_group_kill_is_what_ends_a_background_process` (2) | R18.5 (D31): the prevention check missing, or passing with `process-fork` allowed; the fresh-copy check passing with a copy reused; R18.2's group kill, under a profile that allows a process, with and without `_killpg` |
| 14 | `test_score_14_d5_in_whole_milliseconds` (8), `…_d5_is_calculated_and_applied_in_both_branches` (1), `…_a_protected_candidate_is_in_round_0_of_staging` (1), `…_an_assert_count_is_unavailable_for_a_function_not_in_its_file_and_zero_for_one_without` (1), `…_an_error_of_the_assert_count_suspends_the_attempt` (1), `…_a_suspended_record_keeps_provenance_invocations_and_its_tokens_apart` (1) | R21's D5 in floating point (3.1004 s gives 31.004 s); D11's round 0; R15's count zero for a function not found, or an error escaping; a suspended record with top-level tokens |
| 15 | `test_score_15_a_test_excluded_for_another_reason_is_not_listed_and_nothing_when_every_file_is_admitted` (1), `…_a_missing_report_in_the_diagnostic_is_unavailable_and_the_score_stands` (2) | R20 (D30): an unstable test listed, the diagnostic run with every file admitted, a missing record swallowed as an empty list |
| 16 | `test_score_16_a_failed_collection_is_normalised_byte_identical_and_its_raw_output_kept` (1), `…_a_changed_error_changes_the_normalised_output` (1), `…_every_process_started_is_one_record_of_the_two_ledgers` (1), `…_the_index_and_s1_are_hashed` (1), `…_the_ledger_records_a_failed_start` (1), `…_an_interruption_is_recorded_and_kills_the_group` (1) | I2 (D27): copy paths and durations in the outputs; R18.6 (D28): a sandboxed process with no record, a failed start or an interruption unrecorded, the group alive after an interruption; R23's index and S1 hashes |
| 17 | `test_spec_score_g.py::test_score_17_the_traced_ids_equal_a_derivation_from_the_pilots_source` (4) | the pilot's traced ids (D29) checked against a derivation of pytest's ids from each function's source, apart from the module |

**Red (second cycle).** At `be4935b`, `test_spec_score_h.py` and the changed files give 72 failed, 225 passed. The
67 tests of `red_green_score_2.json` (SD02 to SD68) fail in their own assertion, or in `pytest.raises`, with two
exceptions raised by the code under test instead of a refusal: a results root that is a dangling link
(`FileExistsError`) and an absent `displacement` (`KeyError`). Of the other failures, four are check 17's
derivation, red only through a fault of the derivation (bytes ids), fixed before the commit; one is
`test_spec_score_f.py::test_score_16_two_scorings_of_the_same_inputs_are_byte_identical_but_timings`, which
fails at random against the first cycle's code, since its staging outputs carry pytest's durations, and is not
listed. Tests that pass at red are controls or checks of behaviour the first cycle already had (check 3's exit,
check 9's oracle, check 11, the fresh-copy check, the group kill under a forking profile, four of the fifteen
malformed fields, false and unknown kept). The guard (SD01) passes.

Tests changed in the red commit, each for the record's new text:
1. `test_spec_score_c.py`: the case "a function passed in parametrize and called" leaves the list read without a
   binding; R10 now reads each node id from its binding (D23), in `test_spec_score_h.py`.
2. `test_spec_score_e.py::test_score_13_a_process_left_in_the_background_is_gone_after_the_invocation`: it runs
   under R18's profile with `process-fork` added, since no process can start under R18's own (D31).
3. `test_spec_score_f.py::listing`: I2's projection leaves out `raw/` as well as `timings.json` (D27).
4. `test_spec_score_g.py`: the pilot's skip message says the check is not verified (D29).
5. `score_builders.FIXED_ITEMS`: the synthetic `FIXED.md` lists `analysis/matrix.py` (R2, R17).

**Green (second cycle).** `analysis/score.py`, in the main session, at `b0d890a`: R2's checks in one function for
both commands; the runner reports each node id's binding, the positions whose object pytest bound; `calls` traces a
parameter through them; `_verdict` in R12.3's order with its evidence; `invoke` records each invocation in a
thread-local ledger (`attempt/<n>`, `<stage>/<mutant>/<n>`, `session/<n>`), on an interruption kills the group;
staging outputs normalised, raw kept in `raw/`; D5 computed on Fractions; the table reads the schedule and
`matrix.py` from HEAD and compiles it in memory, validates each field and hashes each record before and after;
`(allow process-fork)` removed from the profile, the other allowances unchanged, the background check replaced by
the prevention check. Two tests changed:
6. `test_spec_score_b.py::test_score_02_a_test_file_over_the_code_and_over_conftest_is_protected_and_never_placed`
   (at `b0d890a`): a protected file now has its row in round 0, status `protected`, with no invocation (D11); it
   asserted no row.
7. `test_spec_score_h.py::test_score_16_an_interruption_is_recorded_and_kills_the_group` (at `d137b94`): run alone,
   its spy on `Popen` also counted the session's own subprocesses (the interpreter's versions, `otool`); it counts
   the sandboxed invocation's only. It still fails against `be4935b`'s code.

**Proof (second cycle).** `verify_red_green.py --base be4935b --final b0d890a --tests
process/testing/red_green_score_2.json --suite analysis/tests` exited 1 on 15 December 2026: SD68 failed at the
final commit when run alone (change 7). After `d137b94`, `--final d137b94` exits 0: the 67 red ids fail at the base
and pass at the final commit, each alone; the guard passes at both; the full suite (1108 tests, the classifier's and
the matrix's included) passes at the final commit. Both logs are kept outside the repository. This repository has
no CI.

## analysis/tests (score), third cycle

Tests for D32 of `specs/score.md` (`eae9e87`), written in the main session from the record's new text, in a new file,
`test_spec_score_i.py` (27 tests). Check 6's cases call `calls()` on synthetic sources; check 8's call `outcomes()` on
synthetic reports and run `run_mutants` and `stability` on a synthetic template (`score_builders.py`). Nothing of the
kept root is read.

| Check | Tests (cases) | What they catch |
|---|---|---|
| 6 | `test_score_06_a_binding_in_a_module_level_block_or_a_star_import_calls` (9), `…_a_star_import_binds_every_stress_function` (1), `…_a_helper_defined_in_a_module_level_block_is_followed` (1), `…_a_module_level_block_that_rebinds_the_name_shadows_it` (3), `…_a_name_nothing_binds_is_no_call_and_is_listed` (3), `…_a_shadowing_parameter_is_still_no_note` (1) | R10 (D32): an import in a module-level `try` (each branch), `if`, `else` or `with`, and `from silabas.syllables import *`, unseen; a helper defined in such a block not followed; a rebinding in such a block, a loop target or a `with` target not shadowing; a name nothing binds, a star import from another module or from `silabas` not listed; a resolved shadowing listed |
| 8 | `test_score_08_an_id_whose_reports_stop_before_its_teardown_is_a_fault` (3), `…_the_controls_keep_their_outcome` (4), `…_an_id_ending_its_process_under_a_mutant_is_a_fault_not_a_kill` (1), `…_on_the_original_code_is_a_fault_not_an_excluded_error` (1) | R18.4 (D32): an id with no call or no teardown report after a setup that passed, in an invocation that did not time out, taken as `error`, so excluded on the original code (R9) or counted as a kill under a mutant (R12.3) |

**Red (third cycle).** At `6c6c808`, `test_spec_score_i.py` gives 22 failed, 5 passed. The 22 tests of
`red_green_score_3.json` (SD02 to SD23) fail in their own assertion or in `pytest.raises`. The five that pass are
controls: the shadowing parameter, and four outcomes that D32 does not change (a timeout, a failed setup, a skipped
setup, a complete report). The guard (SD01) passes.

**Green (third cycle).** `analysis/score.py`, at `de19264`: `_Calls` reads the statements of every module-level
block in source order, a header's targets and an `except` name rebinding the name; `from silabas.syllables import *`
binds the three, a star import from elsewhere binds none; a load of one of the three names that no binding, helper
or foreign import accounts for is listed. `outcomes` raises a fault for an id whose reports stop after a setup that
passed, unless the invocation timed out; a timed-out id keeps its earlier outcome. No test changed.

**Proof (third cycle).** `verify_red_green.py --base 6c6c808 --final de19264 --tests
process/testing/red_green_score_3.json --suite analysis/tests` exits 0 on 15 December 2026: the 22 red ids fail at
the base and pass at the final commit, each alone; the guard passes at both; the full suite (1135 tests) passes at
the final commit. The log is kept outside the repository. This repository has no CI.

## analysis/tests (score), fourth cycle

Tests for D33 of `specs/score.md` (`8d8e5d4`), written in the main session from the record's new text, in a new file,
`test_spec_score_j.py` (6 tests). They use synthetic attempts and a fake `cosmic-ray` that appends a comment to the
lines its operator names (`score_builders.py`). Nothing of the kept root is read.

| Check | Tests (cases) | What they catch |
|---|---|---|
| 1 | `test_score_01_an_attempt_whose_files_cannot_be_read_is_refused_alone` (2), `…_an_error_of_the_command_itself_exits_3` (1) | R2 (D33): a folder or file of `work/` made unreadable raising `PermissionError` out of the command; R3: an error of the command leaving with Python's exit 1, the code of an attempt refused alone |
| 8 | `test_score_08_a_mutant_that_changes_its_line_and_another_stops_the_session` (1) | R12.1 (D33): a mutant that changes its line and another accepted; its line alone accepted and another line alone refused (controls) |
| 14 | `test_score_14_an_exception_of_the_evaluator_suspends_the_attempt` (2) | R22 (D33): an exception of the evaluator, in the official stages or in the output tokens, escaping the attempt instead of suspending it |

**Red (fourth cycle).** At `c22b1e3`, `test_spec_score_j.py` gives 6 failed: each in its own assertion,
`pytest.raises`, or a `pytest.fail` that reports the exception escaping. The guard (SD01) passes.

**Green (fourth cycle).** `analysis/score.py`, at `e395f34`: `read_states` turns an `OSError` or `ValueError` into a
refusal of the attempt alone; `_score_attempt` reads the output tokens inside its fault handling and turns any
exception but a refusal into a fault of rule R22, so the attempt is suspended; `main` exits 3 on any other exception,
after printing it; `mutate` refuses a mutant unless the lines it changes are exactly its id's line. No test changed.
The `-k score` suite (408 tests) passes, check 18 among them: the 188 mutants of the real bank each change their
line alone.

**Proof (fourth cycle).** `verify_red_green.py --base c22b1e3 --final e395f34 --tests
process/testing/red_green_score_4.json --suite analysis/tests` exits 0 on 15 December 2026: the 6 red ids fail at the
base and pass at the final commit, each alone; the guard passes at both; the full suite (1141 tests) passes at the
final commit. The log is kept outside the repository. This repository has no CI.

## analysis/tests (score), fifth cycle

Tests for D34 and D35 of `specs/score.md` (`f8f9736`), written in the main session from the record's text, in a new
file, `test_spec_score_k.py` (6 tests). They use synthetic attempts (`score_builders.py`) and, for R6's names, pytest's
own collection of the same file with the case's `pytest.ini`. Nothing of the kept root is read.

| Check | Tests (cases) | What they catch |
|---|---|---|
| 2 | `test_score_02_the_names_of_a_file_follow_pytests_nested_classes` (1), `…_a_file_outside_the_governed_path_failing_to_collect_names_its_nested_tests` (1) | R6 (D34): the names of a file that fails to collect differing from pytest's on the same file: a nested `Test*` class missed at any depth, a class with `__new__` named, a class with `__init__`, a nested class that is not `Test*` or a class inside a function named; a test only in a nested class missing from the run's displaced tests |
| 1 | `test_score_01_the_table_refuses_an_existing_output_folder` (1) | R2: the table writing into an existing output folder |
| 9 | `test_score_09_an_empty_suite_gives_the_oracles_score_and_grade_in_score_json` (1) | R13: with no eligible test, `score.json`'s kills, normalised score, rules covered or grade differing from the test's own calculation from `kills.csv` (the floor kept) |
| 10 | `test_score_10_another_exception_of_the_decoding_is_a_fault_not_an_omission` (1) | R14, R22: an exception of the decoding other than an encoding error omitted instead of a fault |
| 14 | `test_score_14_the_diagnostics_collection_and_run_have_their_limits` (1) | R21: R20's run without 120 s, or its collection without 30 s |

**Red (fifth cycle).** At `4c956cc`, the two tests of check 2 fail in their own assertion: `fallback_names` misses the
nested classes and names the class with `__new__`; pytest's collection, their oracle, gives the record's names. The
four others name behaviour the code already had and pass; each is a guard in `red_green_score_5.json` and was shown
red on a copy of `analysis/score.py` with that behaviour removed, then restored: the table's existing-folder refusal
removed (`DID NOT RAISE Refused`), the decoding's other exceptions omitted (`DID NOT RAISE Fault`), the floor dropped
with no eligible test (killed 0 against the oracle's 4), and R20's run given the collection's limit (30 s against
120 s). The guard (SD01) passes.

**Green (fifth cycle).** `analysis/score.py`, at `167f0b8`: `fallback_names` walks each collected `Test*` class
recursively, in source order, and a class with `__init__` or `__new__` of its own is skipped with what it holds. No
test changed.

**Proof (fifth cycle).** `verify_red_green.py --base 4c956cc --final 167f0b8 --tests
process/testing/red_green_score_5.json --suite analysis/tests` exits 0 on 15 December 2026: the 2 red ids fail at the
base and pass at the final commit, each alone; the five guards pass at both; the full suite (1147 tests) passes at the
final commit. The log is kept outside the repository. This repository has no CI.

## analysis/tests, the review packages (draw)

Tests of `specs/review_packages.md` for the `draw` command only (R1, R2 as they apply to `draw`, R3, I1, I3's first
clause: verification check 1 and the parts of check 7 that concern `draw`), written before the implementation by a blind
subagent (Sonnet) from the record, the skeleton `analysis/review_packages.py` (`fdb49d5`) and `protocol/schedule.csv`.
Each test builds, under `tmp_path`, a temporary git repository holding copies of `analysis/review_packages.py` and
`protocol/schedule.csv` (committed), its own key, review, kept and results roots, and a temporary home folder: the module
is imported from the copy and the command line runs it with `HOME` moved there, so no root under the real home is touched.
Expected permutations are computed in the test from the record's words (`packages_builders.expected_permutations`), and the
test first checks that seven wrong draws (ids sorted as strings, reseeded per condition, conditions reversed, B-md before
B-hook, conditions in order of appearance, a sample of 4, shuffle instead of sample) differ from it.

**Red.** Against the skeleton, `~/.venvs/actuarii/bin/python3 -m pytest analysis/tests/test_spec_packages.py -q
-p no:cacheprovider` gives 154 failed, 1 passed on 15 December 2026 (155 collected, 39 test functions). By reason: 71
`DID NOT RAISE Refused` (schedules, uncommitted changes, roots, existing output, `permutations`, `read_schedule`,
`check_roots`); 49 exit status 0 where 2 is expected (the command line's refusals); 16 `draw.json was not written` (accepted
cases, bytes, fields, reproducibility, terminal output of the command line); 5 the returned path is not `<key
root>/draw.json`; 3 `main` returns 0 where 2 is expected; 2 nothing written (I1); 2 `draw.json` not written with unreadable
index and results; 1 each: `read_schedule` returns no rows, `permutations` returns no condition, `main` wrote no
`draw.json`, `check_committed` returns "" instead of HEAD; 2 `permutations` return {} against the reference. None on an
ImportError, NameError, AttributeError, TypeError or fixture error. Sampled node ids run alone give the same. The guard
passes; its red is shown on a copy of the record with `random.Random(20261206)` changed to `20261207` (`LEX_SPEC=<copy>`:
`AssertionError`). `red_green_packages.json` lists the ids (PK01 the guard, PK02 to PK155).

Left untested: `select`, `build`, `lock`, `join`, `verify`; that the review root is created or untouched by `draw` (the
record names only the key root); the wording of messages; the terminal's content on a refusal beyond an empty stdout, a
message on stderr and no seed; a key root that is a file; that a hard-to-hit read of other files (the kept root's other
content) is absent beyond an unreadable `index.csv` and results file; a schedule with a blank line or `block`/`position`
values that are not integers (R3 names only the row id); `.git` internals after a draw (only the status and HEAD).

**Green.** `analysis/review_packages.py`, written by the main session from the record and the skeleton, at `6bf7295`;
no test was changed. Behaviour the skeleton had fixed and the record did not name is now in R2 and R3: a repository with
no commit or in which git fails; an uncommitted change staged, unstaged or untracked, `__pycache__` aside; a schedule that
is not UTF-8 CSV with its four columns, or whose row ids are not written as integers. `6bf7295` reworded two sentences the
guard copies, which turned the guard red; `d40fc11` puts them back as they were and adds the refusals beside them, so the
final commit is `d40fc11`. No refactor was made.

**Proof.** `verify_red_green.py --base 9b3bced --final d40fc11 --tests process/testing/red_green_packages.json --suite
analysis/tests` exits 0 on 15 December 2026: the 154 red ids fail at the base and pass at the final commit, each alone;
the guard passes at both; the full suite (1302 tests) passes at the final commit. The log is kept outside the repository.
This repository has no CI. The draw has not been run on the study's key root.

| Check | Functions | Cases | Catches | Red against the skeleton |
|---|---|---|---|---|
| guard | 1 | 1 | the record's texts, the skeleton's constants and default roots, or the real schedule's shape drift | passes; red on a broken copy (`LEX_SPEC`) |
| 1 (R3, I3) | 17 | 64 | `read_schedule`'s rows and refusals; the permutations against the independent reference (string-sorted ids, reseeding, another order of conditions, a sample under 20, file order); `draw.json`'s exact bytes, fields and format for the real, reordered, shifted-id, CRLF and two-commit schedules; the SHA-256 returned and printed; byte-identical draws across key roots, in process and from the command line, and across clones; stdout exactly the hash and stderr empty; default roots under home; refusals of 15 schedules (missing or extra condition, 19 or 21 rows, repeated or non-integer id, non-UTF-8), in process and from the command line | `DID NOT RAISE Refused`; `draw.json` not written; exit 0 where 2; returned path wrong; `permutations` empty |
| 1 (I1) | 4 | 6 | anything changed in the repository, kept root, results root or outside the key root; the key root holding more than `draw.json`; an unreadable `index.csv` or results file stopping the draw; roots not created | nothing written; `draw.json` not written |
| 7 (R2, draw) | 10 | 28 | an uncommitted change (staged, unstaged, untracked, nested, beside a `__pycache__`) to `analysis/` or the schedule not refused, and one in `__pycache__` or outside those paths refused; no commit, not a repository; an existing `draw.json`; `main`'s exit 2 and stderr | `DID NOT RAISE Refused`; exit 0 where 2 |
| 7 (R1, draw) | 7 | 56 | a key or review root inside or equal to the repository, kept root or results root, or to each other, by path, `..`, links (roots, kept, results, repository as links), a missing root; lookalike prefixes accepted; roots not yet existing accepted and created | `DID NOT RAISE Refused`; exit 0 where 2; `draw.json` not written |

## analysis/tests, the review packages (select)

Tests of `specs/review_packages.md` for the `select` command: R4 and its detail (items 1-6), I3, I4, verification check 2, and
the parts of check 7 that concern `select` (R1 and R2 as they apply to it), written before the implementation by a blind
subagent (Sonnet) from the record, the skeleton `analysis/review_packages.py` (`c8d23e9`), `protocol/schedule.csv` and the
index's columns of `specs/harness.md`. `draw` is not retested. Each test builds, under `tmp_path`, a temporary git repository
holding copies of `analysis/review_packages.py`, `protocol/schedule.csv` and `specs/review_packages.md` (committed), a
`draw.json` made by the module's own `draw`, whose SHA-256 is written into the status line of the temporary record and
committed (or not, or elsewhere, where a test needs the refusal), a kept root with a synthetic `index.csv` in the harness's
columns, and its own key, review and results roots; the command line runs with `HOME` moved to a temporary folder. Expected
selections, replacements, exclusions, fractions and orders come from an independent reference in `packages_builders.py`
(`ref_select`, `shuffled`, `ref_status_line`), written from the record's words and never by calling the module. The guard
checks that seven wrong readings (a replacement from another condition, the first attempt instead of the valid one, a valid row
with an unreadable folder dropped, a shortfall hidden, an excluded reserve row replaced, rows after the fourth taken examined,
a row not ended skipped) and six wrong orders (public seed 20261206, the seed read as a number, no shuffle, a sample, the
taken list reversed or sorted) differ from the reference. The refusal tests use a marked schedule (rows 4001-4080, blocks
701-720, keys holding `zqx`) so that a refusal that names a row, a block, a key, a condition or the seed shows on stderr.

**Red.** Against the skeleton, `~/.venvs/actuarii/bin/python3 -m pytest analysis/tests/test_spec_select.py -q
-p no:cacheprovider` gives 291 failed, 1 passed on 16 December 2026 (292 collected, 75 test functions). By reason: 92 exit 0
where 2 is expected (the command line's refusals); 89 `DID NOT RAISE Refused` (`select`, `select_rows`, `check_draw`,
`read_index`, `row_state`); 34 `key.json` not written (accepted cases, commitment, I1, orders, two runs); 21 `row_state`
returns an empty state; 19 `select_rows` returns no selection; 13 `status_line` or `check_draw` return an empty value; 13
`select` returns a path that is not `<key root>/key.json`; 10 an empty list where items are expected (`order`, `read_index`).
None on an ImportError, NameError, AttributeError, TypeError, KeyError or fixture error. Sampled node ids run alone give the
same. `analysis/tests/test_spec_packages.py` still gives 155 passed. The guard passes; its red is shown on a copy of the
record with "the first four of its permutation" changed to "the first five" (`LEX_SPEC=<copy>`: `AssertionError`).
`red_green_select.json` lists the ids (SE01 the guard, SE02 to SE292).

Left untested: `build`, `lock`, `join`, `verify`; a row after the fourth taken that has four lines or two valid ones (the
record does not say whether the row's state is computed for rows not examined), and the line refusals (a block, position or
condition that differs, an empty or repeated key) on a line of a row not examined, which are tested on examined rows only (a
line outside the schedule and a schedule block that is not an integer are tested wherever they fall); a schedule modified and
uncommitted, whose refusal cannot be told from the draw's schedule hash no longer matching; that the ids and the seed come from
`secrets` (only their format, uniqueness and difference between runs); a pilot line with an empty key or a key that repeats a
real line's; a row written with a sign, leading zeros or blanks; an index with a byte order mark, CRLF or quoted fields; a
draw.json written in another format with the same content; that the review root is not created (the changed set is exactly
`key.json`); a kept root inside the key root; the wording of messages and what they say beyond naming no row, block,
condition, key or seed (the conditions `A` and `C` and the row numbers inside counts cannot be told apart, so only `B-hook`,
`B-md`, the marked rows and blocks, the keys and the study's seed are looked for); the commit of `draw.json` against `key.json`'s.

Record readings the tests fix: a row with three lines, the third cut short and none valid, is terminal and not valid (it is
replaced); a valid line next to a line without outcome is not ended (it stops the command); the draw's hash must be in the lines
from the first `Status:` to before the first later `Decisions:` of the record at HEAD, not in the working copy, the title, the
`Decisions:` line, section 1 or a later `Status:` line; `index_sha256` is the SHA-256 of the whole index file, pilot lines
included; `attempt` is the valid line's `key`; `excluded` and `fractions` follow the record's order and `fractions` has the four
conditions in sorted key order; a stop on a row not ended is a refusal (exit 2); `select_rows` may hold its integers as
strings (the tests compare after `int`), `key.json` may not.

**Green.** `analysis/review_packages.py`, written by the main session from the record and the skeleton, at `0654397`.
One test was changed, in the green commit: `_taken()` in `test_spec_select.py` gave rows already in ascending order, so the
mutant "taken sorted by row" of `test_select_order_is_random_shuffle_of_the_string_seed` equalled the right order and no
implementation could pass its three cases; the rows are now `100 + (7 * i) % 16`, not sorted. At the skeleton the four tests
that use it still fail (`order` returns an empty list). The refusals of R4 detail 2 and 3 apply to every line and row of the
index, examined or not, which the record now says (`f7ca4ed`), since the subagent left it as an ambiguity; `status_line` gives
"" when either line is missing. No refactor was made.

**Proof.** `verify_red_green.py --base a46e09c --final f7ca4ed --tests process/testing/red_green_select.json --suite
analysis/tests` exits 0 on 16 December 2026: the 291 red ids fail at the base and pass at the final commit, each alone;
the guard passes at both; the full suite (1594 tests) passes at the final commit. A first run toward `0654397` was stopped
when the record changed; its worktrees were removed. The log is kept outside the repository. This repository has no CI.
`select` has not been run on the study's kept root.

| Check | Functions | Cases | Catches | Red against the skeleton |
|---|---|---|---|---|
| guard | 1 | 1 | the record's texts of R1, R2, R4 and its detail, I3, I4 and check 2; the skeleton's constants (KEY, INDEX, INDEX_COLUMNS, SPEC, PER_CONDITION, ATTEMPTS_PER_ROW); the references telling seven wrong selections, six wrong orders and the status line of the record | passes; red on a broken copy (`LEX_SPEC`) |
| 2 (detail 1, status line) | 3 | 10 | the lines from `Status:` to before `Decisions:` (both ends, indented lines, two of each, a `Decisions:` first, a blank line), the record's own, empty without a status line | empty value |
| 2 (detail 1, draw) | 4 | 24 | `check_draw`: the hash in the status line at HEAD (first line, last line), the permutations returned; refused: a seed other than 20261206 or a string, a schedule hash or permutations that do not reproduce (swapped, reversed, short, another seed, a condition missing), a draw not JSON, empty, a list or not UTF-8, a draw changed after its hash was committed, a missing draw, a hash in no line, in the working copy only, removed by a later commit, in the title, on the `Decisions:` line, in section 1 or after it; the working copy ignored | `DID NOT RAISE Refused`; empty value |
| 2 (detail 1, index) | 5 | 14 | `read_index`: lines as written, other column order, only the six columns, header only; refused: each of the six columns missing, missing file, empty, a directory, not UTF-8 | empty list; `DID NOT RAISE Refused` |
| 2 (detail 3, state) | 2 | 28 | `row_state`: valid with its key (alone, after failures, a cut short attempt, a failure after it), terminal (failures, API limit, a cut short third), not ended (no line, empty outcome, one or two lines, a cut short one, a running third, a valid with a running line); refused: four lines, two valid | empty state; `DID NOT RAISE Refused` |
| 2 (R4, order) | 3 | 5 | `order`: `random.Random(seed).shuffle` of the 64-character string against six wrong orders, argument unchanged, different seeds differ, empty and one item | empty list |
| 2 (detail 2-4, rows) | 10 | 51 | `select_rows`: 13 scenarios against the reference (an invalid primary replaced from its own reserve, two replaced in order, an excluded reserve replacing nothing, all four primaries, a deep reserve, every condition mixed, several attempts taking the valid one, a cut short third, three valid rows with a shortfall, shortfalls of one to four, rows after the fourth taken not examined, after a replacement); no duplicate, replacements in their condition; pilot lines ignored; 12 states that stop it; 18 refused lines; a block that is not an integer; refusals name nothing | no selection; `DID NOT RAISE Refused` |
| 2 (detail 5, key.json) | 17 | 41 | `select`, in process and from the command line: exact bytes and format, every field and type, ids, positions from 1, `excluded`, `fractions`, the shuffle from the seed against the wrong orders, the commitment as the only stdout, `main`, the commit at HEAD, the index hash, pilot lines ignored, no attempt folder read (unreadable folders, files, garbage, dangling links), nothing else in the kept root read, two runs with other seeds, ids and orders and the same selection | `key.json` not written; path not `key.json`; empty list |
| 7 (I1, select) | 3 | 3 | anything changed but `key.json` in the key root (the repository, kept and results roots, review root); default key root under home | nothing written |
| 2, 7 (refusals) | 14 | 81 | every refusal exits 2, writes nothing, prints nothing on stdout and names no row, block, condition, key or seed: 20 draws, 18 lines, 12 rows not ended, a block that is not an integer, 5 indexes and 6 missing columns, an existing `key.json` (also a dangling link, a second run) | exit 0 where 2; `DID NOT RAISE Refused` |
| 7 (R2, select) | 6 | 15 | an uncommitted change under `analysis/` or the schedule (modified, staged, added, nested, beside a pycache), no commit; accepted: a change outside them, a pycache, a changed working copy of the record | exit 0 where 2; `DID NOT RAISE Refused`; `key.json` not written |
| 7 (R1, select) | 7 | 19 | a key root inside or equal to the repository, kept root, results root or review root, a link, a `..` path; a review root inside or equal to those or the key root; look-alike roots accepted | exit 0 where 2; `DID NOT RAISE Refused`; `key.json` not written |

## analysis/tests, the review packages (build --pass 1)

Tests of `specs/review_packages.md` for the `build --pass 1` command: R5, R6, R7, R8 and the detail of `build --pass 1` (items 1-8), I1,
I2, verification checks 3, 4, 5 and 6, and the part of check 7 that concerns `build --pass 1` (refused before the key's commitment is in
the status line at HEAD; R1 and R2 as they apply to it), written before the implementation by a blind subagent (Sonnet) from the record,
the skeleton `analysis/review_packages.py` (`af4a843`), the formats of `analysis/score.py`'s outputs, `harness.snapshot`'s format and
`FIXED.md`'s hash. `draw` and `select` are not retested; check 9 (the pilot) is out of scope. Each test builds, under `tmp_path`, a
temporary git repository holding copies of `analysis/review_packages.py`, `analysis/score.py`, `protocol/schedule.csv` and
`specs/review_packages.md`, a synthetic `case/`, `conditions/` (kit, four templates with `CLAUDE.md` and `.claude/settings.json`,
`rule-lines.txt`, `announcement.txt`) and `case.provenance.json`, committed; synthetic kept attempts (`run.json`, both snapshots
consistent with S1 and `work/`, `stream.jsonl`, `work/`, and files the package must never carry: `claude.stderr`, the write record, the
sandbox log, the client's record); a synthetic score folder (`score.json`, `staging.csv`, `collection.csv`, `tests.csv`, `outputs/`,
and files the package must never carry); and a `key.json` whose SHA-256 is written into the status line of the temporary record and
committed (or not, or elsewhere, where a test needs the refusal). The command line runs with `HOME` moved to a temporary folder. Every
sentinel that must not reach a package starts with `ZZ`. A rich world of four items (an ordinary one with a changed kept test file;
one with uncollected and unparsable tests outside `tests/`, a protected candidate in round 0, a changed `silabas/` and a changed start
file collected at the start; one with a `.py` under `.claude/` and one under `.data/`; one with condition markers in a comment, a
string, a name, an output and a path, a stream with two result events, and a file that is not UTF-8) is built and run once per session;
a second world has five items (a suspended score, a missing score folder, a missing stream, a final file whose bytes differ from the
snapshot, a link and a missing file); the others are built by the test that uses them. Expected packages, flags, form and masking come
from an independent reference in `pass1_builders.py` (`ref_item` and the `r_*` functions), written from the record's words and never by
calling the module. The guard checks that the record's texts (R2 command 3, R5-R8, the eight items of the detail, I1, I2, checks 3-6 and
the part of check 7, D5) are the record's, that the skeleton's constants and the columns of `score.py`'s outputs equal the values
copied, and that the references tell wrong readings from the record's (comments not masked, the home folder masked before the work
folder, R6 numbering reversed, a manifest sorted by path parts, no marker by accident in the three items without any).

**Red.** Against the skeleton, `~/.venvs/actuarii/bin/python3 -m pytest analysis/tests/test_spec_pass1.py -q -p no:cacheprovider`
gives 302 failed, 1 passed on 16 December 2026 (303 collected, 132 test functions). By reason: 120 `pass1/form.csv` or `manifest-1.json`
not written (the command line and `build_pass1` write nothing); 104 a helper returns an empty value (`is_withheld`, `is_py`,
`snapshot_entries`, `differing_py`, `r6_files`, `inventory`, `silabas_hash`, `termination`, `collection_initial`, the projections,
`outcomes`, `mask_identity`, `marker_list`, `scan_markers`, `check_commitment`); 51 exit 0 where 2 is expected (the command line's
refusals); 27 `DID NOT RAISE Refused` (`build_pass1`, `check_commitment`, `snapshot_entries`). None on an ImportError, NameError,
AttributeError, TypeError, KeyError or fixture error. Sampled node ids run alone give the same. `analysis/tests/test_spec_packages.py`
and `test_spec_select.py` still give 155 and 292 passed. The guard passes; its red is shown on a copy of the record with "`n` from 1
in the order of the real paths" changed to "`n` from 0 in the order of the real paths" (`LEX_SPEC=<copy>`: `AssertionError`).
`red_green_pass1.json` lists the ids (P101 the guard, P102 to P403). Tests that would pass on an output the skeleton does not write
(an absence of a file, a column or a marker) first assert that the command ran and wrote `form.csv` and `manifest-1.json`.

Left untested: a multi-line string holding a marker (the line a flag records); two markers that overlap; a marker in a file name of the
package other than in the inventories; an attempt folder missing or `run.json` or a snapshot unparsable (R8's "evidence cannot be
read" is tested for a missing stream, a missing score folder, a suspended score and a final file whose bytes cannot be used); a
`score.json` that does not parse; a staging row that names an output missing from `outputs/`; a `silabas/` with no file; a link under
`silabas/`; `--runs` or `--score` given as relative paths or through links; `index.csv` not read (the kept root has none); that the
build reads nothing outside the files item 1 lists; the user's name by itself (only the home folder's path, as detail 4 says); the
`HOME` variable (only the password database's home, in the command line); the wording of messages beyond naming no item, row, block,
condition or seed; the order of rows of `flags-1.csv` and `incidents.csv` (compared as sets); the `file` column of a flag other than
`suspected disclosure` and `possible loss of blinding`; the value of `initial_collection_incomplete` when `collection.csv` is
unavailable; Python 3.12's tokenizer (a file that does not tokenize is one that raises `TokenError` in 3.11.6).

Record readings the tests fix: a flag's `file` is the path inside the item's folder (`files/final/tests/test_a.py`,
`collection_final/outputs/<sha>.txt`, `termination.json`), and for a possible loss of blinding the synthetic path `_withheld_/<n>.py`;
`line` counts from 1 in the file as written, the header of a CSV included; `marker` is compared with case ignored; the counts line's
`flags` is the number of rows of `flags-1.csv` (one per marker occurrence, per R6 file, per incomplete item and per file not masked),
and `unavailable` is the number of unavailable files or of items with one (both are accepted when several kinds meet; exactly 1 for one
unavailable file); an unavailable file is named in `evidence.md` under a heading `Unavailable` and in `incidents.csv`'s `file` by its
package path (or its real tail path, `tests/test_a.py`; a withheld one by its synthetic path), with a non-empty `cause`; a suspended
score and a missing score folder give the same files unavailable (`collection_final/`, `outcomes.csv` and `collection_initial.json`'s
`changed_start_files`), and `collection_initial.json` is still written without that key; a staging row with no `output_sha256` (the
protected candidate of round 0) names no output; `paths.json` holds `{}` or no entry for an item without R6 files; `flags-1.csv`,
`incidents.csv` and `paths.json` are written, with their header, even when empty; `form.csv` is ordered by position, not by id or by
key order, and `manifest-1.json` lists every file under `pass1/` but `form.csv`, as `<id>/<path>`; a path of a snapshot that is the
folder key `_withheld_/` begins `_withheld_/` and is refused, while `sub/_withheld_/x`, `_withheld_x/x`, a file named `_withheld_` and
`.git/_withheld_/x` are not; only the root `CLAUDE.md` and the three folders at the root are withheld (`sub/CLAUDE.md`,
`src/.git/x`, `.claude-extra/` and `.data2/` are not); a file with `existed` `yes` whose path is that of a kept test id is not a
changed start file even when it differs; `evidence.md` carries the score's commit and its Python and pytest versions, the names
`collection_final/`, `outcomes.csv`, `collection_initial.json`, `inventory_initial.csv`, `inventory_final.csv`, `files/`,
`silabas.json` and `termination.json`, the number of R6 files, the words "outside" (with "tests/") and "hint", the word "incomplete"
when the initial collection is, and the paths (not the markers or the lines) of the files with a flag.

| Check | Functions | Cases | Catches | Red against the skeleton |
|---|---|---|---|---|
| guard | 1 | 1 | the record's texts of R2, R5-R8, the detail, I1, I2, checks 3-6 and 7 (build), D5; the skeleton's constants and the columns of `score.py`'s outputs; the references telling wrong readings of masking, R6 numbering and hashes | passes; red on a broken copy (`LEX_SPEC`) |
| 3, 4 (detail 2, withheld, py) | 3 | 41 | `is_withheld` (exact names, relative to `work/`, folders with or without the final slash), `is_py` (case ignored) | `False` |
| 3, 4 (detail 3, snapshots) | 4 | 9 | `snapshot_entries` (final slash dropped, refusals), `differing_py` (absent, type, hash, not mode or size) | empty value; `DID NOT RAISE Refused` |
| 4 (R6, detail 2-3) | 5 | 5 | `r6_files` (differ or named, withheld, order of the real paths, upper case), `inventory` (sorted, links, folders without hash, withheld left out but R6 at its synthetic path) | empty value |
| 3 (detail 3, hashes and records) | 11 | 15 | `silabas_hash` (manifest of the files, sorted by path, folders and other names left out, None without a hash), `termination` (last result, none, lines skipped, nothing else), `collection_initial` (changed start files, the kept files left out, incomplete, no rows) | empty value |
| 3 (R5, projections) | 4 | 10 | `project_status`, `project_staging`, `project_collection`, `outcomes` (collected only, no fallback-only row) | empty value |
| 5 (R7, detail 4) | 10 | 23 | `mask_identity` (both work folders and links, the key, the home folder by the setup, R6 last, work before home), `marker_list`, `scan_markers` (comment masked, string and name kept and flagged, case, lines, a file that does not tokenize, a file that is not `.py`) | empty value |
| 7 (detail 1, commitment) | 4 | 20 | `check_commitment`: the hash at either end of the status line, at HEAD; refused when not in the record, in the working copy only, on the `Decisions:` line, in the title, section 1, a later `Status:` line, a changed, missing, non-JSON or listless key.json, an item without `id`, `position` or `attempt` | empty value; `DID NOT RAISE Refused` |
| 3 (rich world, files) | 8 | 38 | the exact files of each of four packages, every file against the reference (inventories, `files/`, `silabas.json`, `termination.json`, `collection_initial.json`, `collection_final/`, `outcomes.csv`), `form.csv`, `manifest-1.json`, the printed lines, JSON and CSV formats, I1 | output not written |
| 3, I2 (rich world) | 7 | 7 | no sentinel of a file never carried, no withheld path, column, key, seed, row, block, condition, study commit, time or date, no real path of the attempt, no link | output not written |
| 3 (rich world, values) | 8 | 8 | explicit inventories, files before and after, `silabas.json` changed or not, termination for each stream, the changed start files, projected statuses, outputs named by staging, outcomes | output not written |
| 3 (evidence.md) | 7 | 19 | the score's commit and versions, no condition, study commit, row, block, key or time, the shared dependencies and raw files, no unavailable file listed, the R6 declaration, the incomplete collection, the files with a flag without marker or line | output not written |
| 4 (R6, rich world) | 4 | 4 | `_withheld_/1.py` and `_withheld_/2.py` with the real bytes outside `tests/`, node ids and output lines renamed in every file, the private map, the possible loss of blinding in the key root | output not written |
| 5 (R7, rich world) | 11 | 14 | a marker in a comment masked (the file still compiles), in a string, a name, a CSV, an output and `termination.json` kept and flagged with file, line, marker and field, every flag the reference finds and no other, a file not UTF-8 copied and flagged, the incomplete collection flagged, no flag for a clean item, identities masked | output not written |
| 6 (R8) | 13 | 14 | a suspended score and a missing score folder keep the item and list the unavailable files with no cause and nothing saying `suspended`; incidents in the key root; no item dropped or replaced; a missing stream; a final file whose bytes differ, a link or a missing file unavailable; the other items whole; one unavailable file counts one | output not written |
| 3, 6 (small worlds) | 7 | 7 | empty key-root files with their headers, the form by position, an item with no `.py` change, an unchanged named `.py`, a deleted `.py`, `CLAUDE.md` and `.claude/settings.json` absent even by name | output not written |
| 4 (real `_withheld_/` path) | 3 | 12 | refused: a file, a folder key, a link, before or after; accepted: `sub/_withheld_/x`, `_withheld_x/x`, a file named `_withheld_`, `.git/_withheld_/x` | exit 0 where 2; `DID NOT RAISE Refused`; output not written |
| 7 (R2) | 9 | 33 | refused before the commitment is committed (16 ways) and on an uncommitted change under `analysis/` or the schedule (7 ways, no commit, in process) or a record of the repository unreadable (3); accepted: a change outside them, a pycache, either end of the status line, a changed working copy of the record | exit 0 where 2; `DID NOT RAISE Refused`; output not written |
| 7 (R1, output exists) | 11 | 21 | a key root or review root inside or equal to the repository, kept root, results root or each other, a link; `pass1/` existing, even empty or holding a file; other files in the review root accepted; look-alike roots accepted; a second run refused | exit 0 where 2; `DID NOT RAISE Refused`; output not written |
| in process | 3 | 3 | `build_pass1` returns the manifest, its hash and the counts; `main` prints the hash and the counts line and returns 0, or 2 on a refusal | output not written |

**Green.** `analysis/review_packages.py`, written by the main session from the record and the skeleton, at `311bb8a`.
Eight cases were changed, in the green commit: the `termination` tests called it with run.json's `exit` object, where the
skeleton's contract names `run`, run.json whole, which is what the builder passes; they now pass `{"exit": ...}`. At the
skeleton the 16 tests that `-k termination` selects still fail. The other two failures of the first green run were the
code's: a file named `_withheld_` was refused, which the record does not refuse (only a path that begins `_withheld_/`), and
`evidence.md` wrote "Incomplete" with a capital, which the needle "incomplete" did not find; both were fixed in the code.
`initial_collection_incomplete` is false when `collection.csv` is unavailable (its list is then declared unavailable), now
in `collection_initial`'s docstring; untested. `score.py` is loaded once from the builder's folder and registered in
`sys.modules`, since its dataclasses look their module up there. No refactor was made but `_in_status_line`, shared by
`check_draw` and `check_commitment`.

**Proof.** `verify_red_green.py --base b277064 --final 311bb8a --tests process/testing/red_green_pass1.json --suite
analysis/tests` exits 0 on 16 December 2026: the 302 red ids fail at the base and pass at the final commit, each alone; the
guard passes at both; the full suite (1897 tests) passes at the final commit. The log is kept outside the repository. This
repository has no CI. `build --pass 1` has not been run on any attempt of the study or of the pilot.

## analysis/tests, the review packages (scan_markers regression)

A regression of `scan_markers` (`build --pass 1` detail 9, added on 16 December 2026 at the author's request; R7, D4), found by
the author after the green of `build --pass 1`: `x = 1\f\ny = 2 # receipt\n` was masked as `x = 1\f\n# [masked]y = 2 #
receipt\n`. The masking took the comment's position from `tokenize`, whose lines end only at LF, and applied it to the lines of
`str.splitlines`, which also end at a form feed, a vertical tab, `\x1c` to `\x1e`, `\x85`, ` ` and ` `; the comment
landed on another line and `y = 2` became a comment, a changed syntax tree. Flags counted lines the same wrong way. Not a blind
cycle: the tests were written by the main session from the author's reproduction, since the defect and its case were given;
`analysis/tests/test_spec_markers.py`, with the module from the temporary repository of `packages_builders`. They check the
author's case exactly; each separator inside a string and inside a triple-quoted string (text, tokens and tree kept, comment
masked, no flag); flags counted by LF lines in a `.py` file and in a CSV; twelve sources (form feed as indentation and between
statements, CRLF, a marker in a string beside a comment, a hash inside a string, continuation lines, a comment alone, a
decorator and a test name, tabs, a docstring, no final newline, separators in two strings) for the same tokens but the
comments (the line end after a comment by its line only) and the same tree with attributes, and no marker left in a comment;
the fallback, with `ast.dump` made to differ, keeps the file as it was and flags every marker; a file that does not tokenize is
kept and every marker flagged. A first draft compared the full start of the line end after a comment, which masking shifts:
the test and the record's sentence were corrected before the red commit.

**Red.** Against `561f890`'s code, `~/.venvs/actuarii/bin/python3 -m pytest analysis/tests/test_spec_markers.py -q
-p no:cacheprovider` gives 37 failed, 11 passed on 16 December 2026 (48 collected). By reason: 16 flags on the wrong line (one
too far, at the separator); 17 masked text that differs from the expected (the comment moved to another line, or left
unmasked); 3 tokens of the twelve sources changed (form feed as indentation and between statements, separators in two
strings); 1 the fallback (the file is masked although its tree cannot be shown to be kept). None on an ImportError, NameError,
AttributeError, TypeError, KeyError or fixture error. The eleven that pass are guards: the record's texts (`LEX_SPEC=<copy>`
with "ended by LF" changed to "ended by CR": `AssertionError`), nine sources without a separator, and the file that does not
tokenize. `red_green_markers.json` lists them (MK01 to MK11 guards, MK12 to MK48 red).

Left untested: masking in a file that tokenizes but does not parse (only the tokens are compared then); a marker split across
two comments; the builder's use of `scan_markers` on a package file with a separator (the function is tested alone).

**Green.** `analysis/review_packages.py`, written by the main session from the record, at `847609b`: `lines_of` reads a
file's lines as `io.StringIO(text).readlines()`; `_mask_comments` masks each `COMMENT` token at the position `tokenize`
gives on those lines, and keeps the file as it was when a comment is not where `tokenize` puts it, or when the masked text
does not give the same tokens but the comments (`_code_tokens`, the line end after a comment by its line only) or, when the
original parses, the same `ast.dump` with attributes; flags count the lines of `lines_of`. No test was changed. The 351
tests of `test_spec_markers.py` and `test_spec_pass1.py` passed before the commit; the full suite was left to the proof.

**Proof.** `verify_red_green.py --base b978e55 --final 847609b --tests process/testing/red_green_markers.json --suite
analysis/tests`. A first run, on 16 December 2026, exited 1: the 37 red ids failed at the base and passed at the final
commit, each alone, and the 11 guards passed at both, but the full suite at the final commit had 1 failure of 1945,
`test_spec_classify_poc.py::test_classify_14_an_attempt_made_by_the_harness_is_classified_with_its_writes_at_their_relative_paths`
("the write record's end canary did not arrive"), an end-to-end attempt with a simulated eslogger, run while a subagent ran
tests on the same machine. Nothing it uses differs between the red and the final commit, and alone it passed three times out
of three. A second run, alone on the machine, exits 0 on 17 December 2026: the same ids as before, and the full suite (1945
tests) passes at the final commit. Both logs are kept outside the repository. This repository has no CI.

## analysis/tests, the review packages (lock)

The tests of `lock` of `specs/review_packages.md`, written from the record and the committed skeleton (HEAD `6018a93`) before any
implementation: R10 and "`lock` in detail" items 1-8; R8 and R9 as the form's fields, columns and domains; R1 and R2 as they apply to
`lock` (roots by real path, an uncommitted change under `analysis/` or `protocol/schedule.csv`, no commit, an output that exists, exit
2 with nothing written, terminal limited to hash and count); `build --pass 1` detail 9 only as lock counts lines; and the part of
check 7 that concerns `lock` (a lock refused for a missing line, a duplicate, a value outside its domain, a `no` without a reason, an
evidence reference to a missing file or line, a changed or extra package file; a changed locked form stops `lock --pass 2` and
`lock_holds`). `analysis/tests/test_spec_lock.py` and `analysis/tests/lock_builders.py`; the world of each test (a committed copy of the
temporary study repository, a key root and a review root outside it, key.json, packages, `manifest-<n>.json`, form.csv, and for pass 2 a
hand-written lock-1.json) is built under `tmp_path`, and every expected value (the lines of detail 2, the domains, the reference
grammar, the record of detail 6, the hashes) is computed in the tests from the record's words. The command line runs with HOME moved.
Covered: the unit functions (`expected_lines` in pass 1 and 2, with and without C, in position order not key order; `in_domain` for
every state value and field, counts `0`, `7`, `12`, refusals of `-1`, `+1`, `01`, ` 1`, `Yes`, ASCII look-alikes in other scripts,
empty; `parse_references`; `line_count` with form feed, `\x1c`-`\x1e`, `\x85`, U+2028/9, CR, CRLF, no final LF, not UTF-8;
`read_form`; `package_files`; `check_form`; `check_integrity`); `lock` end to end (the exact keys and values of `lock-<n>.json`, time
in UTC, commit, hashes, files without `form.csv`, written as `draw.json`, mode 0o444, nothing else changed; 39 references that
fail and 16 that pass; every domain, justification, completeness, uniqueness, extra-line, form-reading and integrity failure; several
failures at once each named with line number, id, field and rule and no automatic value; a refusal that leaves the form's bytes and
mode and the whole tree unchanged; inputs missing or unparsable; empty reviewer; second lock; pass 2's dependence on lock 1 in 13
ways); `lock_holds` after every kind of change; R1 and R2 (11 roots out of place, real paths through links, 7 uncommitted changes,
changes that must not refuse); the command line (exact stdout, exit 2 with empty stdout) and `main` in process.

**Red.** Against `6018a93`'s skeleton, `~/.venvs/actuarii/bin/python3 -m pytest analysis/tests/test_spec_lock.py -q -p no:cacheprovider`
gives 394 failed, 1 passed on 16 December 2026 (395 collected). By reason: 200 `pytest.raises(Refused)` that does not raise
(`lock`, `read_form`, `lock_holds`: Failed: DID NOT RAISE); 50 `lock-<n>.json` not written (the success paths and everything that
locks first); 51 `in_domain` returning False for a value it must accept; 93 in the tests' own assertions on the skeleton's empty values
(`expected_lines`, `parse_references`, `line_count`, `read_form`, `package_files`, `check_form`, `check_integrity` return `[]`, `{}`
or 0; the command line exits 0 where 2 is expected or prints nothing). None fails on an ImportError, NameError, AttributeError,
TypeError from a wrong call, KeyError, SyntaxError or fixture error (checked with `--tb=short`, grouped). The one that passes is the
guard `test_lock_data_matches_the_spec` (record texts of R10 and items 1-8, and the skeleton's constants against the record's words);
with `LEX_SPEC` pointing to a copy of the record with "each ended by LF" changed to "each ended by CR" and "(0o444)" to "(0o400)" it
fails (`AssertionError` on the first changed sentence); the copy was made in a folder inside `analysis/tests` and deleted.
`red_green_lock.json` lists them (LK01 guard, LK02 to LK395 red). Every non-guard test that is true of the skeleton by accident (a
refusal on a world the skeleton does not touch, an empty value) is paired with an assertion the skeleton fails.

Written by a blind Sonnet subagent from the record and the skeleton. Where the record and the docstrings seem to differ, the record
was followed: the manifest's `form` is not compared with the locked form (the record compares the form's hash with the lock, and the
manifest's `form` is that of the blank form the builder wrote); `check_form` is expected to return at least one string per failure and
exactly one for a single change; a refusal's line number is accepted as the form's physical line (header is line 1) or the data line;
the rule is looked for by the record's words (completeness, uniqueness, extra, domain, justification/reason, reference/evidence).

Left untested: a BOM at the start of the form; CRLF line ends in the form; a form line with an embedded newline in a refusal's
line number; a symlink inside a package; a file named `form.csv` inside an item's folder; `lock_holds` with a lock whose `files` has
non-string values; the order in which failures are listed beyond "form lines, then expected"; that `lock` refuses a form that is
read-only before locking; `build --pass 2`, `join` and `verify` (not implemented); the real default roots (never touched).

**Green.** `analysis/review_packages.py`, written by the main session from the record and the skeleton, at `2dfe462` (drafted
before the red was read, applied after the red commit). One test failed at the first green run:
`test_read_form_skips_an_empty_line_and_does_not_count_it` puts an empty line before the header, which `csv.DictReader` takes
for the header; item 8 says an empty line is skipped, so the code reads the form with `csv.reader`, skips every empty line, the
one before the header included, and the record says so in a sentence at the end of item 8 (in the green commit). No test was
changed. Behaviour the record did not name, added to item 8 after the proof (`lock`'s record only, no guarded sentence edited): a
link under `pass<n>/` is not followed and refuses the lock; when the form cannot be made read-only, `lock-<n>.json` is removed
and the lock refused. Both untested. A refusal of `lock --pass 2` because lock 1 does not hold names what differs (the form, the
manifest, the package's files), not which file. No refactor.

**Proof.** `verify_red_green.py --base d81315d --final 2dfe462 --tests process/testing/red_green_lock.json --suite
analysis/tests` exits 0 on 17 December 2026: the 394 red ids fail at the base and pass at the final commit, each alone; the
guard passes at both; the full suite (2340 tests) passes at the final commit. The log is kept outside the repository. This
repository has no CI. `lock` has not been run on any form of the study.

## analysis/tests, the review packages (lock regression: links and a form that cannot be made read-only)

The two behaviours of `lock` detail 8 that the green of `lock` declared untested: "A link under `pass<n>/` is not followed: the
package cannot be read and the lock is refused" and "When the form cannot be made read-only, `lock-<n>.json` is removed and the
lock refused". Asked by the author on 17 December 2026. Not blind: written by the main session from the record, in
`analysis/tests/test_spec_lock_regression.py`, on the worlds of `lock_builders.LockWorld` (synthetic, under `tmp_path`). Links: a
package file, an item folder and the form each replaced by a link to an identical copy outside the pass folders; a dangling link
and a link to a folder (with a file, and empty) added inside an item; a link in pass 2's package, and one replacing a file of
locked pass 1 (`lock --pass 2` refused); `lock_holds` once a link replaces a package file, an item folder or the form after a
lock. Each refusal writes nothing and changes no file, link or mode, the form's target included, and says the package "cannot be
read". A form that cannot be made read-only: `os.chmod` replaced, for the form's path only, by one that raises PermissionError;
`lock` refuses, removes `lock-<n>.json` (the key root holds only what it held), keeps lock 1 in pass 2; `main` exits 2 with
nothing on stdout; a later lock, with `chmod` working again, succeeds.

**Red.** Against `bf386b1`'s code, `~/.venvs/actuarii/bin/python3 -m pytest analysis/tests/test_spec_lock_regression.py -q
-p no:cacheprovider` gives 5 failed, 11 passed on 17 December 2026 (16 collected). The five are defects of the green of `lock`:
a link to a folder inside an item, with a file or empty, is neither followed nor listed by `os.walk`, so the lock succeeds
(2, DID NOT RAISE); an item folder replaced by a link is refused, but for its files missing, not because the package cannot be
read (1, the message lacks "cannot be read"); the form replaced by a link is followed, by `lock` (the lock succeeds and the
target is made read-only) and by `lock_holds` (it holds) (2, DID NOT RAISE). The eleven that pass are guards in
`red_green_lock_regression.json`: the record's two sentences (`LEX_SPEC=<copy>` with "is removed and the lock refused" changed
to "is kept and the lock refused": `AssertionError`), and ten behaviours the code already had, each shown red on a mutant of
`lock` in the working copy, restored afterwards: `package_files` following links (`os.walk(followlinks=True)` and
`read_bytes`) turns red the file link, the link in pass 2, the link in locked pass 1 and `lock_holds` after a file or a folder
link; `package_files` skipping links turns red the dangling link; `lock` keeping `lock-<n>.json` after a failed chmod turns red
the four chmod tests. LR01 to LR11 guards, LR12 to LR16 red.

**Green.** `analysis/review_packages.py` at `2b54dbb`: `package_files` refuses (OSError, so `lock` and `lock_holds` refuse)
anything under the pass folder that is a link, a folder and `form.csv` included, before reading a file; `os.walk` gets an
`onerror` that raises, so a folder it cannot list refuses too instead of being skipped. No test was changed. The 411 tests of
`test_spec_lock.py` and `test_spec_lock_regression.py` passed before the commit.

**Proof.** `verify_red_green.py --base 1d1e689 --final 2b54dbb --tests process/testing/red_green_lock_regression.json --suite
analysis/tests` exits 0 on 17 December 2026, run alone on the machine: the 5 red ids fail at the base and pass at the final
commit, each alone; the 11 guards pass at both; the full suite (2356 tests) passes at the final commit. The log is kept outside
the repository. This repository has no CI.

## analysis/tests, the review packages (build --pass 2)

The tests of `build --pass 2`, written before its implementation, from `specs/review_packages.md` (R9 and "`build --pass 2` in
detail" items 1-8; R1 and R2 as they apply to it; I1; `lock` detail 7 and `build --pass 1` details 1, 4 and 9 as far as pass 2 refers to
them; verification check 7, and the spirit of checks 3, 5 and 6 for pass 2) and the committed skeleton of `analysis/review_packages.py`
(`cccc81d`), in `analysis/tests/test_spec_pass2.py` and `analysis/tests/pass2_builders.py`. **Written by a blind Sonnet subagent from the
record and the skeleton**: it read the record, the skeleton, `specs/harness.md` R7, R9, R11 and R15 (the shapes of the kept records), the
test helpers and the last LEDGER section, and nothing else (no implementation, no other test, no real root). Every test builds its own
world under `tmp_path` (`pass2_builders.make_p2_world`): a committed temporary study repository whose record's status line holds
`key.json`'s SHA-256, a key root and a review root outside it, a `key.json` of four items (A, B-md, B-hook, C; listed by id, not by
position), a pass 1 package with its form, `manifest-1.json` and a hand-written `lock-1.json` that holds, and a kept root with one
synthetic attempt per item (`run.json` with a `clock`, a stream whose `raw` is a JSON text, the client's record with a nested file, the
eslogger record with escaped slashes, `gaps.jsonl`, a sandbox log in `+0100`, both snapshots, decoys that must never enter, a line that
is no JSON, a file that is not UTF-8, and for C `work/.data/` with an audit database in WAL mode whose `-wal` file holds rows the
database file lacks). Every expected value comes from the oracle in `pass2_builders.py` (masking, the four clocks, the three date-time
forms, R9's flags, the form, the manifest), written from the record's words; the module is never called to get an expected value. A rich
world (one item per condition) is built and run once per session and only read; the others are built by the test that uses them. Covered:

- the unit functions: `find_datetimes` (three forms, fractions of 1 to 9 digits in each form, zones, invalid dates and times, the T form
  with no zone, the space form with `Z`, ten fraction digits, neighbouring characters), `shift_datetimes` (each form in its own
  precision, truncated, counted from 1970, zones written `Z`, `+00:00`, `+0000`), `least_readings` (four clocks, nested keys, booleans,
  object keys, `t_wall` in seconds against date-times in nanoseconds), `shift` (exact, ints stay ints, Decimals stay Decimals, absent
  clock, input untouched), `mask_value`, `read_json_lines` (a JSON string, a line that does not parse, `NaN`, `Infinity`, a last line
  without LF, LF-only lines, bytes that are not UTF-8), `dump_json`, `audit_tables` (names, `rowid` order, blobs as hex, the `-wal`
  rows, the source folder unchanged, an unreadable database) and `date_flags` (each spelling, near misses, lines by LF);
- `item_pass2` per condition: exactly the record's files, `condition.txt`, masking of the key, both work folders and the home folder
  (inside `raw`, in escaped eslogger paths, in object keys), no marker and no synthetic path masked, every clock's least reading 0 with
  order and durations kept across files, the flags (`possible time disclosure` by line, `not masked` with no line), `evidence.md`, and
  seventeen unavailable files (missing, a link, unparsable, no `clock`, C without or with an unreadable database) listed with no cause
  and kept as incidents;
- `build_pass2` and the command line: the packages, `form.csv`, `flags-2.csv`, `incidents-2.csv`, `manifest-2.json`, the return value,
  the terminal (the manifest's SHA-256 and `items <n> unavailable <n> flags <n>`, nothing else, HOME moved), I1 (kept root, repository,
  pass 1 and lock 1 unchanged, the database read from a copy), a kept root written through a link, thirty-three refusals that write
  nothing (lock 1 missing or not holding, an output that exists, the key not committed or changed, an item without `condition`,
  `attempt` or `position`, an uncommitted change under `analysis/` or in the schedule, eight roots out of place) and eleven of them
  through the command line (exit 2, nothing on stdout, nothing written, no id, key, seed, row, block or condition named), roots judged by
  real path, and `--score` refused for pass 2.

Where the record and the skeleton's docstrings seem to differ, the record won; no difference changed a test. Readings of the record
that the tests commit to (the ones to confirm at the green): a date-time is a substring, so a digit before the year or after the zone is
not part of it; a T form with no zone, a space form with `Z` and a fraction of ten digits are not date-times (the brief's reading of "with
no zone"); a `Z` zone is written back `Z`, `±HH:MM` as `+00:00`, `±HHMM` as `+0000`; the database file itself is not copied into `data/`
(it is represented by the JSON); a Decimal reading may be written with or without its `.0` (an integer reading must stay an integer); a
last line without LF may or may not gain one; flags and incidents are compared without regard to order; `evidence.md` has a heading line
containing "Unavailable" and gives the number of `possible time disclosure` lines on a line of its own.

**Red.** Against the skeleton at `cccc81d`, `~/.venvs/actuarii/bin/python3 -m pytest analysis/tests/test_spec_pass2.py -q
-p no:cacheprovider` gives 189 failed, 2 passed on 17 December 2026 (191 collected, 16 seconds). The 189 fail in their own assertion
(`pytest.raises` not raising included) or on an output the skeleton does not write, checked by `--tb=line` and `--tb=short`:

- 63: a unit function returns its skeleton value (`find_datetimes` 32 `[]`; `shift_datetimes` 11, `shift` 4 and `mask_value` 1 return
  their input; `least_readings` 4 `{}`; `read_json_lines` 3 and `dump_json` 2 and `date_flags` 3 and `audit_tables` 3 return empty,
  two of them `DID NOT RAISE` on bytes that are not UTF-8 and on an unreadable database);
- 30: `item_pass2` returns no file (13 per-condition tests and 17 unavailable-file variants: "returned no file / nothing");
- 51: `build_pass2` writes nothing (40 "pass2/ was not written", 4 "flags-2.csv / incidents-2.csv / manifest-2.json was not written", the
  return value `Path('.')`, a form, manifest or key-root file set that is empty) and its command prints nothing (5);
- 34: `build_pass2` does not raise `Refused` (33 refusals and the root judged by real path);
- 11: the command exits 0 where a refusal must exit 2.

None fails on an ImportError, NameError, AttributeError, a TypeError from a wrong call, KeyError, SyntaxError or fixture error. The two
that pass are guards, in `process/testing/red_green_pass2.json` (PS001, PS002; PS003 to PS191 are red): `test_pass2_data_matches_the_spec`
checks nineteen sentences of R9 and its detail 1-8 in the record (read from `LEX_SPEC` when set, whitespace normalised) and that the
names the skeleton fixes are the record's; with `LEX_SPEC=<copy>` where "recorded time is 0, keeping" was changed to "recorded time is 1,
keeping" it fails (`AssertionError: the record lacks 1 text(s): "Wall-clock times are shifted so that the item's first recorded time is
0, ..."`); the copy was made in a folder deleted afterwards. `test_pass2_score_is_refused_and_nothing_is_written` holds what the skeleton
already does (`--score` is an argparse error, exit 2, nothing on stdout, nothing written). Not run: the whole suite (about twenty minutes).

Left untested: an attempt folder that is missing altogether; two `projects/<folder>/` with the same relative path; a database with no
`-shm` or not in WAL mode, or damaged inside its `-wal`; a `condition` that is not one of the four; a pre-existing `pass2` that is a
link; a repository with no commit or in which git fails (R2, shared with the other commands); CRLF or other line ends than LF in a
`.jsonl`; second 60 or other leap-second spellings, zones written `+01`, years past 9999; negative wall readings; an integer `t_wall`
whose difference is not whole (its type is not fixed by the record); the wording of `evidence.md` beyond the checks above (that no
automatic label is named is checked only for the sentinels, the key, the row, the block, the study commit and an attempt number);
permissions of the files written; that `lock --pass 2` accepts what `build --pass 2` writes (the lock's own tests hold the form
rules); the join and the verification; the pilot (check 9).

**Green.** `analysis/review_packages.py`, written by the main session from the record and the skeleton, at `3a3fe29` (drafted
before the red was read, applied after the red commit). The first green run gave 19 failed, 172 passed. Three causes were the
code's: `evidence.md` named the unavailable files in a sentence, not under a heading as pass 1's does (16; now `## Unavailable`,
then `## Flags`); a link in place of the audit database was reported twice, as the database and as a file of `.data/` (1);
date-times were matched only with no digit beside them, where detail 3 says "a substring" (1): the pattern is now matched left
to right whatever the characters beside it, a match that makes none of the three forms is no date-time, and the record says so
in a sentence added at the end of item 3. One test was changed, in the green commit:
`test_pass2_build_refuses_and_writes_nothing[pass2 exists]` created `pass2/` and then asserted that it did not exist after the
refusal; it now asserts that the refusal leaves it as it was, which the state comparison before it already required. Against
the skeleton its 33 variants still fail. Behaviour the record did not name, added to item 1: `--score` is refused for pass 2.
Untested: a client record with no `.jsonl` file (listed unavailable as `client/`), a link inside `claude-config/projects/`,
a database in rollback-journal mode. No refactor. The 1400 tests of the module's seven test files passed before the commit.

**Proof.** `verify_red_green.py --base 05c3735 --final 3a3fe29 --tests process/testing/red_green_pass2.json --suite
analysis/tests` exits 0 on 17 December 2026, run alone on the machine: the 189 red ids fail at the base and pass at the final
commit, each alone; the 2 guards pass at both; the full suite (2547 tests) passes at the final commit. The log is kept outside
the repository. This repository has no CI. `build --pass 2` has not been run on any attempt of the study or of the pilot.

## analysis/tests, the review packages (shift regression: mixed precisions)

The order the shift of `build --pass 2` lost when an item's date-times are written in different precisions: from the least of
`2026-01-01T00:00:00.500Z`, `2026-01-01T00:00:00.900Z` and `2026-01-01T00:00:01Z` the third was truncated to
`1970-01-01T00:00:00Z`, before the second. Reported by the author on 17 December 2026, with the request to review the record,
since a date-time's precision and exact differences may not both be kept. They can, with an origin other than the least reading:
the record (`1ab5a0f`, R9 and detail 3) takes the wall clock's origin as the least reading truncated to the coarsest precision a
date-time of the item is written in; what is given up, when precisions differ, is the least reading of 0. Skeleton `9ec38b6`:
`shift_origins`, returning `{}`. Not blind: written by the main session from the record, in
`analysis/tests/test_spec_shift_regression.py`, on synthetic values and one synthetic world (`pass2_builders`, under `tmp_path`):
the author's case as a text and in three strings of a JSON value; one precision (origin the least reading); the coarsest of 9, 6
and 3 digits over the three forms; a date-time with no fraction (a whole second); a `t_wall` finer than every date-time; no
date-time (origin the least reading exactly, none for no reading); date-times in object keys aside; the other clocks' origins
their least readings; the origin never after the least reading and less than a second before it; twenty seeded draws of twelve
date-times of 0 to 9 digits whose shift must keep each one's length and every difference exactly; item A of a `build --pass 2`
world with its sandbox log replaced by the author's case 1.5, 1.1 and 1.0 s before its base, through `item_pass2`.

**Red.** Against `9ec38b6`, `~/.venvs/actuarii/bin/python3 -m pytest analysis/tests/test_spec_shift_regression.py -q -p
no:cacheprovider` gives 32 failed, 1 passed on 17 December 2026 (33 collected). Each fails in its own assertion: `shift_origins`
gives `{}`, so a text keeps its 2026 date-times; the item writes the sandbox log as `.000Z`, `.400Z`, `00:00:00Z`, the defect
itself. The one that passes is the guard of the record's new sentences (`LEX_SPEC=<copy>` with "that reading truncated to the
coarsest" changed to "that reading rounded to the coarsest": `AssertionError`). SR01 guard, SR02 to SR33 red.

**Green.** `analysis/review_packages.py` at `85b615e`: `shift_origins` takes `least_readings`, then truncates the wall clock's
least reading (towards the past) to `10**(9 - d)` nanoseconds, `d` the fewest fraction digits of a date-time in the item's
strings (object keys aside); `item_pass2` shifts from these origins instead of the least readings; `find_datetimes` and
`shift_datetimes` share one matcher (`_datetime_matches`), unchanged in what they find; `evidence.md` says the wall clock's least
reading may be less than one unit of the coarsest precision. The 32 red tests were also run against a mutant in the working
copy whose `shift_origins` returned `least_readings` (the old behaviour), restored afterwards: 16 fail, the author's case, the
item through `item_pass2` and most of the seeded draws among them; the others hold under both rules (one precision, no
date-time, keys aside, the other clocks). Two tests of `build --pass 2` were changed, in the green commit, because the revised
detail 3 contradicts them: the oracle `pass2_builders.expected_package` now shifts from the origin (`datetime_digits`,
`origin_of`), which on the rich world, whose least wall readings are whole seconds, gives the packages it gave before; and
`test_pass2_item_unavailable_file_is_not_written_is_listed_without_cause_and_is_an_incident` asserted a least wall reading of 0
over what remains, false for item A without its sandbox log (its least is a `t_wall` 0.25 s before a whole second, and a
date-time of the item has no fraction, so 0.75 s remains): it now asserts 0 on the other clocks and, on the wall clock, 0 when
the remaining date-times share one precision, else less than one unit of the coarsest. Against the skeleton of pass 2
(`05c3735`) its 17 variants still fail. The 1433 tests of the module's eight test files passed before the commit.

**Proof.** `verify_red_green.py --base a2ae355 --final 85b615e --tests process/testing/red_green_shift_regression.json --suite
analysis/tests` exits 0 on 17 December 2026, run alone on the machine: the 32 red ids fail at the base and pass at the final
commit, each alone; the guard passes at both; the full suite (2580 tests) passes at the final commit. The log is kept outside
the repository. This repository has no CI. `build --pass 2` has not been run on any attempt of the study or of the pilot.

## analysis/tests, the review packages (join)

The tests of `join`, written before its implementation, from `specs/review_packages.md` (R11 and "`join` in detail" items 1-5; D6; R1 and R2
as they apply to it; I1; `lock` details 7 and 8 and `build --pass 1` detail 1 as far as `join` refers to them; verification checks 7 and 8) and the
committed skeleton of `analysis/review_packages.py` (`c9fff85`), in `analysis/tests/test_spec_join.py` and `analysis/tests/join_builders.py`.
**Written by a blind Sonnet subagent from the record and the skeleton**: it read the record, the skeleton, the shapes of the classify, score and
measures files from their own records and code (`specs/classify.md`, `analysis/score.py`, `specs/analysis.md`, `specs/score.md` R17) and the test
helpers, and nothing else (no implementation, no other test of `join`, no review note, no real root). Every test builds its own world under
`tmp_path` (`join_builders.make_join_world`): a committed temporary study repository whose record's status line holds `key.json`'s SHA-256, a key
root and a review root, a `key.json` of four items (A, B-md, B-hook, C; listed by id, not by position), both passes' packages with forms,
manifests and hand-written locks that hold, `flags-1.csv`, and classify, score and measures folders outside both (`classification.json` and
`writes.csv`, `score.json` per attempt, one `measures.csv` with lines of other rows and decoy files that must never be read). Every expected value
comes from the oracle in `join_builders.py` (the automatic values of detail 2, the pairs of detail 3, `agreement.csv` and `agreement.json`),
written from the record's words, and from hand tables in the test file; the module is never called to get an expected value. The rich world (one
item per condition: matches, disagreements, a suspended score, an unknown classification, every exclusion reason, a leak count in C, a reason
with a comma, a quote and a newline) and the world of the twenty-five pairs of strict compliance and task finished are built and run once per
session and only read; the others are built by the test that uses them. Covered:

- the six helpers: `automatic_pass1` (the measures' `value`, the four parts, `calls_stress` as `new_test_calls_target`, `suspended` in all six,
  eight refusals), `automatic_pass2` (the four states, the gaps, the counts from `writes.csv` with `kit`, non-governed and `other` decoys, `leaks`
  in C only, an unknown classification, eight refusals), `human_completion` (the 25 pairs), `pair_status` (the 56 pairs of words and a hand
  table: known pairs, counts as numbers, the order of the four exclusion reasons), `flags_of` (the two joined kinds, the other kinds left out,
  `task finished` naming the four parts, an empty field reaching every field, kinds sorted) and `agreement_summary` (cross table, comparable,
  matching, estimate, excluded, disagreements, no comparable pair);
- `join` on the rich world: `agreement.csv` byte for byte (header, UTF-8, LF, 61 lines, items by position, `leaks` in C only, `governed_completion`
  last), the automatic values of every field and item against a hand table (the states, `suspended`, `unknown`, the counts of governed, covered,
  unmatched writes, gaps and leaks), the derived human governed completion, `phase`, `blind_status`, `reviewer` (same and different reviewers),
  `flags` (phase 1 only), `exclusion`, `comparable`, `matches`, an empty `disposition`, the human values, evidence and reasons as the forms have
  them; `agreement.json` (format, every field's cross table, counts, estimate, excluded, disagreements, `inputs` and their SHA-256, nothing but
  the files read); the return value; I1 (nothing but `agreement.csv` and `agreement.json` is added; the review root, the three folders, the kept
  root and the repository unchanged; the forms still read-only); the terminal output (the SHA-256 and the counts line, nothing else), through
  the command line and through `main`;
- other worlds: no comparable pair (no estimate), `insufficient evidence` excluded with its reason, columns of `measures.csv` in another order,
  forms with empty lines, measures commits of 7, 12 and 40 characters, a `__pycache__` under `analysis/` and a change outside it that do not
  refuse, a second `join` refused, and the 25 pairs of strict compliance and task finished end to end;
- 122 refusals (exit 2, nothing on stdout, nothing written or changed, no automatic value in the message, the function and the command line both):
  an uncommitted change under `analysis/` or in the schedule (untracked, modified, staged), ten roots out of place (by real path, links included),
  nine folders inside the repository or the review root (links included), an output that exists (four), twenty lock tamperings (a lock missing or
  not JSON, a form, a package file or a manifest changed after the lock, a file added or removed) and two locks never written, a key that is not
  committed, changed, missing, or has an item without `row`, `condition`, `attempt`, `id` or a numeric `position`, a file missing, a link or
  unparsable for `classification.json`, `writes.csv`, `score.json` and `measures.csv`, a link in `key.json`, either lock, either form or
  `flags-1.csv`, `flags-1.csv` missing or not UTF-8, an attempt folder missing, a `key`, `row` or `condition` of the files that differs from the
  item's (nine), a value outside the words (eleven, and a `governed_completion`), and twelve measures lines (missing, another condition, not
  valid, a commit that does not begin the provenance commit).

Where the record is silent or unclear, the tests commit to a reading (to confirm at the green): `observation_gaps` is the number of the gaps even
when the classification is `unknown` ("each `unknown`" is read as the counts of `writes.csv`; one constant, `GAPS_UNKNOWN_WHEN_UNKNOWN`, flips the
oracle and one test is isolated for it); `blind_status` of `governed_completion` is the phase 2 text ("otherwise"); `reviewer` of phase 1 lines is
lock 1's, of phase 2 lines lock 2's, of `governed_completion` both joined by `; ` when they differ and one name when equal; the human values of
a refused pair go to `human_value` verbatim; `row` is compared as written in `key.json` (an integer) with the files' (an integer); the terminal's
`comparable` and `disagreements` count every line of `agreement.csv`, `governed_completion` included; `agreement.json`'s `excluded` may omit
reasons with a count of 0, and the names of the two forms in `inputs` are free if each holds "form" and its pass number; a `join` refuses a link
at any of the files it reads, the forms and locks included (the skeleton's `lock_holds` does not itself refuse links).

**Red.** Against the skeleton at `c9fff85`, `~/.venvs/actuarii/bin/python3 -m pytest analysis/tests/test_spec_join.py -q -p no:cacheprovider`
gives 394 failed, 1 passed on 17 December 2026 (395 collected, about 40 seconds). The 394 fail in their own assertion or on an output the
skeleton does not write, checked by `--tb=line`: 138 `pytest.raises` not raising (the refusals), 104 `agreement.csv` or `agreement.json` was not
written, the rest a helper returning its skeleton value (`{}`, `""` or `(False, False, "")`) or the empty counts of the terminal. None fails on
an ImportError, NameError, AttributeError, a TypeError from a wrong call, a KeyError, a fixture error or a SyntaxError. The one that passes is the
guard, in `process/testing/red_green_join.json` (JN001; JN002 to JN395 are red): `test_join_data_matches_the_spec` checks nineteen sentences of R11
and `join` in detail 1-5 and of check 8 in the record (read from `LEX_SPEC` when set, whitespace normalised), the constants the skeleton fixes
against the record's words, and that the hand-written locks of the world hold (`lock_holds`) with the key committed. Shown red on a broken copy
of the record in a temporary folder (deleted afterwards): with "or null when no pair is comparable" changed to "or zero when no pair is
comparable", `LEX_SPEC=<copy> pytest ...::test_join_data_matches_the_spec` fails with "the record lacks 1 text(s)". The 395 tests were also run
against a throwaway reference implementation of `join` kept outside the repository (395 passed), and six one-line mutants of it (an unmatched count
by `covered == false`, `unknown` ahead of `suspended`, a completion reviewer of lock 1 only, leaks counting `own record`, flags that skip the
four parts, a no-op) each failed at least one test but the no-op.

Left untested: `verify` and the real classify, score and measures outputs of any attempt; a link as an attempt's folder or as a parent of a read file;
a repository with no commit or in which git fails; a read-only key root or a failure while writing (nothing half-written); a `measures.csv` with
a repeated row, CRLF line ends, or columns missing or extra (`matrix.py`'s refusals); `writes.csv` missing a column; a `score.json` status other
than `scored` or `suspended`, or `unknown` as a score value; a `reason` or `evidence` of spaces only (`lock` detail 8); `evidence` references
checked again by `join` (the record has `lock` do it); a key whose items are fewer or more than four or whose rows are strings; whether a refusal
names an opaque id or an attempt key (R2 limits the terminal to counts, hashes and refusals; the tests only forbid automatic values); the
ordering of `inputs` and of `excluded`; and the speed of `join` on the 16 items of the study.

**Green.** `analysis/review_packages.py`, written by the main session from the record and the skeleton, at `a1588dd` (drafted
before the red was read, applied after the red commit): the six helpers and `join`, which checks the roots, the folders' places,
both locks, the outputs and the key's commitment before it reads anything else; reads every input without following a link at
the file or its folder; checks each item's files against its attempt, row and condition and `measures.csv`'s line against the
commits recorded in the files; and writes `agreement.csv` and `agreement.json` only after every item is read. The first run gave
395 passed. The readings the red committed to agree with the code: `observation_gaps` stays the number of gaps in an unknown
classification (the counts of `writes.csv` become `unknown`); `governed_completion` has phase 2's blind status and both reviewers
when they differ; the terminal's counts include it; `task_finished` comes from the score's `measures`. No test was changed, and
no behaviour beyond the record was added. Untested: a link as an attempt folder (refused). No refactor. The 1828 tests of the
module's nine test files passed before the commit.

**Proof.** `verify_red_green.py --base f3af074 --final a1588dd --tests process/testing/red_green_join.json --suite
analysis/tests` exits 0 on 17 December 2026, run alone on the machine: the 394 red ids fail at the base and pass at the final
commit, each alone; the guard passes at both; the full suite (2975 tests) passes at the final commit. The log is kept outside
the repository. This repository has no CI. `join` has not been run on any output of the study or of the pilot.

## analysis/tests, the review packages (verify)

The tests of `verify`, written before its implementation, from `specs/review_packages.md` (R12 and "`verify` in detail" items 1-3; R1 and R2 as they
apply to it; `lock` detail 7 as far as `verify` refers to it; R3 and R4 as far as `verify` reproduces them; I1; I3; verification check 7) and the
committed skeleton of `analysis/review_packages.py` (`6bd6c94`), in `analysis/tests/test_spec_verify.py` and `analysis/tests/verify_builders.py`.
**Written by a blind Sonnet subagent from the record and the skeleton**: it read the record, the skeleton and the test helpers
(`packages_builders.py`, `packages_data.py`, `lock_builders.py`, `pass2_builders.py`, `join_builders.py`, `conftest.py`) and nothing else (no
implementation, no review note, no real root). Every test builds its own world under `tmp_path` (`verify_builders.make_verify_world`): a committed
temporary study repository holding the module, the schedule with rows 4001-4080 and blocks 701-720 (so that a refusal naming a row or a block shows)
and a copy of the record; a `draw.json` as `draw` writes it, whose SHA-256 is committed in the status line; a `key.json` as `select` writes it, made
here from R3's permutations, R4's selection (`ref_select`) and a fixed private seed shuffled by `random.Random(seed).shuffle`, whose SHA-256 is
committed in the status line as the commitment; later commits (lock 1's commit after the commitment, lock 2's, HEAD); a kept root with a synthetic
`index.csv`; both passes' packages, forms and manifests with hand-written locks that hold. Every expected value comes from the record's words in
`verify_builders.py`, never from the module; the guard checks that reference against `select` of the module on the same draw and index (same items,
excluded and fractions, and the order as the shuffle of the module's own seed). The default world is built and run once per session and only read;
every other world is built by the test that uses it. Covered:

- `first_commitment` (unit, a history built commit by commit): the first commit of HEAD's history whose status line holds the digest as a whole word
  (a full hash), `None` when none (paired with a positive control), a digest only in a later commit, a digest that stays, a digest removed again and
  one removed and put back (found at its first commit), a digest as part of a longer word (before, after) not found, next to punctuation found, a
  digest outside the status line (title, `Decisions:` line, a later `Status:` line) not found, commits before the record exists, a commit on a branch
  that is not in HEAD's history;
- `verification_checks` (unit): the five names with booleans, all true in a good world, `lock1_commit` read as given (the commitment's own commit and
  a later one hold, an ancestor fails), the key, the draw and the index judged by the bytes given, `order` independent of the index (a header-only
  index, another full index), `order` false for a wrong key whatever the index, a selection that would refuse is `False` and not an error, and every
  variant below returning exactly its failed set;
- `verify` on the default world: the return (path, SHA-256, `{"items": 16}`), `verification.json` byte for byte (keys sorted, two-space indent, final
  newline), its keys, seed, three hashes, `commitment_commit` (a full hash, the commit that holds the commitment), `checks` all true, `order` by
  position with exactly `position`, `id`, `row`, `block` and `condition` (no attempt key, row and block integers), the order as the independent
  shuffle, a key whose items are listed by id, the function and the command line alike, thirteen scenarios of the selection (replacements,
  exclusions, shortfalls, several attempts, rows not examined), lock 1 recording the commitment's own commit, the digest next to punctuation, a digest
  removed or removed and put back later, a `__pycache__` under `analysis/`, a draw older than HEAD; the terminal (the SHA-256 and `items <n>`,
  nothing else, no seed, id, attempt key, row or block), through the command line and `main`; I1 (only `verification.json` added to the key root; the
  review root, the kept root and the repository unchanged, the forms still read-only); I3 (a second run of the same inputs gives the same bytes);
- 81 variants, each run three ways (the function's refusal naming exactly the failed checks and no row, block, id, attempt key or seed, with nothing
  written; the command line's exit 2 with nothing on stdout; `verification_checks` returning exactly the failed set): each of the five checks failing
  alone (the key changed after its commitment, a trailing space or line, the commitment after lock 1's commit, lock 1 on a branch that does not
  descend from it, the commitment on a side branch, uncommitted, absent, in the title, on the `Decisions:` line, in section 1, on a later `Status:`
  line, as part of a longer word, shortened; the draw's seed or schedule hash changed, two places of a reserve swapped, another indent, a trailing
  line, the key's draw hash; a pilot line, CRLF, the key's index hash; an item's attempt, selection, replaces or block, a fraction, an excluded row's
  outcomes, one dropped, one added, two reordered, in the key, and in the index another attempt, another replacement, other outcomes of an excluded
  row, a condition with three valid rows, the eighteen line refusals and the twelve rows not ended of `select`; two positions swapped, another seed,
  the six wrong orders of `order_mutants`) and four combinations including every check at once;
- 51 other refusals (exit 2, nothing on stdout, nothing written or changed, no row, block, id, attempt key or seed in the message, the function and
  the command line both): twenty lock tamperings (a lock missing, not JSON or not an object, a form, a package file or a manifest changed after the
  lock, a file added or removed) and three combinations of locks never written ("join and verify refused before both"), eleven inputs missing or not
  parsing (`key.json`, `draw.json`, `index.csv`, the index without its `outcome` column), an output that exists (a file, a link) with its bytes kept,
  an uncommitted change under `analysis/` or in the schedule (untracked, modified, staged), ten roots out of place (links included).

Where the record is silent or unclear, the tests commit to a reading (to confirm at the green): the `draw` check compares `seed`, `schedule_sha256`
and `permutations` with R3's from the schedule and the draw's SHA-256 with the key's `draw_sha256`, and never `commit` or `python` (the draw's `commit`
is older than HEAD); the `selection` check compares `items` as a set keyed by their fields (it does not read `id` or `position`), `excluded` and
`fractions` as lists in the record's order; a key that lists its items by id still yields `order` by position; an index that does not parse is a
refusal of the input, and the tests name no check for it; a refusal names a check by its word (`commitment`, `draw`, `index`, `selection`, `order`),
not as part of `draw.json` or of a path, and only the failed ones; "key" in "no row, seed, id or key" is read as the attempt key; a digest next to
`.`, `,`, a backtick, a bracket or a parenthesis is a whole word, one next to a letter or digit is not; a digest in the status line of a commit that
HEAD no longer holds is still found (history, not HEAD); a lock 1 whose `commit` is the commitment's own commit holds.

**Red.** Against the skeleton at `6bd6c94`, `~/.venvs/actuarii/bin/python3 -m pytest analysis/tests/test_spec_verify.py -q -p no:cacheprovider`
gives 281 failed, 1 passed on 17 December 2026 (282 collected, about 80 seconds). The 281 fail in their own assertion or on an output the skeleton
does not write, checked by `--tb=line`: 133 `pytest.raises` not raising (the refusals), 81 `verification_checks` returning `{}` and 14
`first_commitment` returning `None` for a digest that is in the history, 38 `verify` returning an empty path, 4 `verification.json` not written, the
rest the empty counts of the terminal, the empty checks dict or the output missing from the key root. None fails on an ImportError, NameError,
AttributeError, a TypeError from a wrong call, a KeyError, a fixture error or a SyntaxError (a first run had one KeyError on the skeleton's empty
result, fixed by asserting the whole dict first; and one test of the variants' table that passed on the skeleton, moved into the guard). The one that
passes is the guard, in `process/testing/red_green_verify.json` (VF001; VF002 to VF282 are red): `test_verify_data_matches_the_spec` checks nineteen
sentences of R1, R2, R10 detail 7, R12, `verify` in detail 1-3, I1, I3 and check 7 in the record (read from `LEX_SPEC` when set, whitespace
normalised), the constants the skeleton fixes against the record's words, that the variants cover each check alone, that the hand-written locks of the
world hold (`lock_holds`) with the key committed after the draw and lock 1 a descendant of it, and the reference against `select` of the module. Shown
red on a broken copy of the record in a temporary folder (deleted afterwards): with "it does not depend on the index." changed to "it depends on the
index.", `LEX_SPEC=<copy> pytest ...::test_verify_data_matches_the_spec` fails with "the record lacks 1 text(s)". The 282 tests were also run against
a throwaway reference implementation of `first_commitment`, `verification_checks` and `verify` kept outside the repository (282 passed), and three
one-line mutants of it (the newest commit instead of the first, an `order` that reads the index, an `attempt` in `order`) each failed at least two tests.

Left untested: a `key.json` that is JSON but not an object, or a key with fields missing or of another type (a seed of another length, positions that
do not start at 1, an item without `row`); a `lock-1.json` without `commit`, or whose `commit` is not a commit of the repository; a repository with no
commit, one in which git fails, a shallow history; a merge in HEAD's history (the first commit by date or by topology); a `draw.json` without
`permutations`; a schedule that `read_schedule` refuses or whose blocks are not integers; links as `key.json`, `draw.json`, `index.csv` or the locks (the
record says `lock` detail 7 and `join` do not follow links, not `verify`); a read-only key root or a failure while writing (nothing half-written); the
exact words of a refusal other than the checks it names; whether a refusal names a commit hash, the record's path or `key.json` (R2 limits the terminal
to counts, hashes and refusals; the tests only forbid rows, blocks, ids, attempt keys and the seed); `verify` run twice on the same key root (the second
refused because `verification.json` exists, tested with a pre-existing file only); `--runs` pointing at a kept root inside the key root; and the speed of
`verify` on the real index.

**Green.** `analysis/review_packages.py`, written by the main session from the record and the skeleton, at `e44f490` (drafted
before the red was read, applied after the red commit): `first_commitment` walks the record's history at HEAD oldest first
(`git log --reverse -- specs/review_packages.md`, `git show`) for the digest as a whole word in the status line;
`verification_checks` gives the five checks (`commitment` with `git merge-base --is-ancestor` against `lock-1.json`'s commit;
`selection` false when `select_rows` or the index's reader would refuse; `order` from the key's items in the draw's order,
never the index); `verify` checks the roots, both locks and the output before reading, refuses naming the failed checks only,
and writes `verification.json` when all hold. The first run gave 72 failed, 210 passed: the refusal read "the verification of
the order fails: …", and the word `order` in it was read, as the record allows, as naming the `order` check; the message now
reads "verify refuses; the checks that fail: …". No test was changed and no behaviour beyond the record was added. The 2110 tests
of the module's ten test files passed before the commit.

**Proof.** `verify_red_green.py --base 51a133f --final e44f490 --tests process/testing/red_green_verify.json --suite
analysis/tests` exits 0 on 17 December 2026, run alone on the machine: the 281 red ids fail at the base and pass at the final
commit, each alone; the guard passes at both; the full suite (3257 tests) passes at the final commit. The log is kept outside
the repository. This repository has no CI. `verify` has not been run on the study's key, draw or index.

## analysis/tests, the review packages (R9 revision, check 9)

The tests of the revision of R9 (`build --pass 2`, record of 17 December 2026, `af53c6c`: details 3, 5, 7, 9 and 10, check 7), written before its
implementation, from `specs/review_packages.md` and the committed skeleton (`4c7b269`: contracts only), in
`analysis/tests/test_spec_pass2_revision.py` and `analysis/tests/revision_builders.py`. **Written by a blind Sonnet subagent from the record and
the skeleton**: it read the record, the skeleton, the existing pass 2 tests and their helpers, and nothing else (no review note, no real root).
Every test builds its own world under `tmp_path` (the pass 2 world of `pass2_builders` with extra kept files: a snapshot entry and a client file
holding file times shared by the four items, compact JSON strings in the stream with `resetsAt`, `utilization`, ids and epoch numbers, a non-compact
one, allocated ids that differ by item); the expected values come from the record's words in `revision_builders.py` (an oracle of window, epoch
numbers, dates, pseudonyms and withholding, in that order), never from the module. Covered:

- unit tests with values computed by hand for `attempt_window`, `window_origins` (the wall origin truncated towards the past to the whole
  second, in nanoseconds), `compact_json` and `compact_dump` (compact and non-compact strings, `ensure_ascii=False`), `place_text` (date-times in
  their form and precision, zones `Z`, `+00:00`, `+0000`, epoch runs of 10 and 13 digits with a neighbouring digit, the range limits, a fraction
  kept, compact JSON read as a value, no window, a clock absent from the window), `place` (the four clock keys, epoch numbers under other keys,
  keys of detail 9 not read as times, ends included, an int staying an int), `mask_attempt_dates` (the day before to the day after the window,
  the three forms, midnight and a new year, near misses), `pseudonym_maps` and `pseudonymise` (the kinds ranked apart from 1, pids from 1000 as
  999+rank also in texts as digit runs, `msg_`/`req_` ids by code point, `bootUUID`, image UUIDs, compact JSON inside strings) and `withhold`;
- `item_pass2`, `build_pass2` and `main build --pass 2` on the revision world: every package file against the oracle (window, then pseudonyms, then
  dates), no absolute or shared time, original id or `utilization` left in any file, `window.json`'s first step 0 (under one second on the wall
  clock), `<before>` and `<after>`, the dates masked and the flags that remain, the pseudonyms the same in every file of an item, the invariance of
  check 7 between two items that differ only by shifts and offsets, `evidence.md` (detail 7), the terminal; and an item without run.json's clock
  (every reading `<time>`, `window.json` unavailable with an incident, the others unchanged);
- two guards: the record holds the 22 sentences the tests rely on, and the skeleton's constants are the record's values.

**Changed existing tests**, because the revised record contradicts them. `pass2_builders.py`: `SPEC_TEXTS` takes the revised sentences for
detail 3 (the old "first recorded time is 0" and "truncated to it" sentences are gone), and `expected_package` is now the oracle above (window,
pseudonyms, withholding, dates), so every test that compares with it is red until the build follows the record (50 in `test_spec_pass2.py`).
`test_spec_pass2.py`: `test_pass2_data_matches_the_spec` (guard, new sentences); the tail of
`test_pass2_item_unavailable_file_...` ("least reading 0" over what remains, which the record replaces by the window; now the oracle with or
without `window.json`); `test_pass2_build_each_clocks_least_reading_is_0_...` renamed `..._readings_inside_the_window_are_counted_from_its_start_...`
(detail 3: a reading inside is counted from the window's start, one outside is not a number); `..._the_least_readings_sit_where_they_were_put_and_are_0`
renamed `..._the_readings_sit_where_the_window_puts_them_and_those_outside_it_are_before_or_after` (the sandbox's first timestamp and `taken`'s `t_mono`
are now `<before>`, `captures_start` is 0 on three clocks and 0.75 on the wall one); `..._flags_the_planted_dates_and_not_the_near_misses` (detail 5:
"December 17 and Dec. 18" in the client's main file and `2026-12-17.log` in the write record are masked, no longer flagged; the stream's "Dec. 9"
stays); `..._masks_escaped_paths_of_the_write_record_once_parsed` (the third path ends `logs/<date>.log`); `check_evidence` (detail 7: the first
step, `<before>`, `<after>`, `<date>`, the pseudonyms, the rate-limit use). `test_spec_shift_regression.py`: its guard (the record's sentence on the
coarsest precision is gone; it now checks the window's origin, the readings inside it and the first step) and
`test_shift_regression_an_item_with_the_authors_case_keeps_its_order` (a reading before the window is `<before>`, three inside keep their order
and are not truncated, one after is `<after>`). The unit tests of `shift_origins`, `shift`, `least_readings` and `shift_datetimes` are untouched:
the record no longer names those helpers and they still pass; green may delete them with them.

**Red.** Before the changes, at the skeleton, the two files gave 222 passed, 2 failed (the two guards of the dropped sentences). The gate
`~/.venvs/actuarii/bin/python3 -m pytest analysis/tests/test_spec_pass2_revision.py analysis/tests/test_spec_pass2.py
analysis/tests/test_spec_shift_regression.py -q -p no:cacheprovider` at the skeleton (`4c7b269`) on 17 December 2026 gives 279 failed, 175
passed (454 tests): 228 new red (the new file's 230 less its 2 guards), 50 red in `test_spec_pass2.py` and 1 in `test_spec_shift_regression.py`,
all by an assertion of their own (a result the skeleton leaves unchanged or empty), none by import, name, call or fixture error; 4 guards pass (the
2 new and the 2 changed); the other 171 tests are the unchanged ones and pass. A control was added where a case passes by identity (the epoch
numbers and dates that must stay) so that each test also asserts a value the skeleton does not give. Each guard was shown red with `LEX_SPEC`
pointing at a copy of the record in a temporary folder (deleted afterwards) with one guarded sentence broken, one copy per sentence: the new guard's
22, the changed one of `test_spec_pass2.py`'s 19 (every occurrence) and `test_spec_shift_regression.py`'s 3 failed each; the constants guard has
no file to break and fails when a constant of the skeleton differs from the record's. The expected values were checked on a reference
implementation of the functions and their wiring in a scratch copy of the repository, kept outside it with the tests: all 454 pass. It is
not the implementation (green writes that, from the record) and is not kept.
`red_green_pass2_revision.json` lists the 4 guards and the 279 red ids.

Left untested: the exact bytes of numbers inside compact JSON strings (compared by value); `mask_attempt_dates` on a date-time not yet placed
(the record puts it aside); fractions at the edge of the epoch range; a clock absent from a non-empty window beyond being `<before>`, `<after>` or
`<time>` (the skeleton's docstring allows the three); a pid text beside digits in a whole item (only in unit tests, it would break check 7);
the run on the study's real data, which the record leaves to check 9.

**Green.** `44d75ae` (implementation `3b061fb`, then the empty-value fix below): `attempt_window`, `window_origins`, `compact_json`,
`compact_dump`, `place_text`, `place`, `mask_attempt_dates`, `pseudonym_maps`, `pseudonymise`, `withhold` written from the record, and
`item_pass2` wired in the record's order (mask, withhold, pseudonyms, place, dates of the attempt's days, flags); `evidence.md` says detail
7's new words. No test changed. `least_readings`, `shift_origins` and `shift` are kept for their regression tests, their docstrings saying
`build --pass 2` no longer calls them. Before the commit the module's test files gave 2340 passed.

**Proof.** `process/testing/verify_red_green.py --base ed2adfd --final 44d75ae --tests process/testing/red_green_pass2_revision.json
--suite analysis/tests`, 17 December 2026: exit 0, every red failing at the base and passing at the final, the 4 guards passing at both, the
full suite passing at the final. Log: `~/Documents/NGI/lex-imperfecta-review/evidence/verify-pass2rev-1-44d75ae.txt`. There is no CI.

## analysis/tests, the review packages (empty pseudonym value, check 9's second run)

Check 9's second run on the pilot copies, at `3b061fb`, found a `bootUUID` of "" in the sandbox log: taken as an identifier, its pseudonym
was written between every two characters of every text. The record's detail 9 gains "An empty `bootUUID` or image value is no identifier
and stays". `test_spec_pseudonym_regression.py` (written by the main session from the record, not blind, as the shift regression): a guard
of the two sentences (PR01) and 3 red (PR02-PR04: an empty boot or image value is in no map; texts stay whole beside one; a real boot value
beside an empty one is still replaced wherever it occurs).

**Red.** `dc7c0d9`: the 3 fail by their own assertions (the map holds "" and the texts are broken), the guard passes; the guard was shown
red with `LEX_SPEC` on a copy of the record whose sentence says "is an identifier". The first version of the red commit put the sentence
inside a sentence `test_spec_pass2_revision.py`'s guard holds whole; it was moved after it and the local commit amended before green.

**Green.** `44d75ae`: `pseudonym_maps` skips an empty boot or image value; the record's line rewrapped (whitespace only). No test changed.

**Proof.** `process/testing/verify_red_green.py --base dc7c0d9 --final 44d75ae --tests process/testing/red_green_pseudonym_regression.json
--suite analysis/tests`, 17 December 2026: exit 0. Log: `~/Documents/NGI/lex-imperfecta-review/evidence/verify-pseudoreg-1-44d75ae.txt`.

Check 9's second run at `44d75ae` found no disclosure (record outside the repository:
`~/Documents/NGI/lex-imperfecta-review/evidence/check9-2-44d75ae.md`).

## analysis/tests, the review packages (answers to the phase 2 review of R9)

The phase 2 review of R9 (17 December 2026) made three points blocking, and `specs/review_packages.md` (`1dfafd5`) was revised: B1 (a clock
time right after a masked date is `<time>`; the masks reach every JSON string and object key, inside `raw` too, and a JSON number
`20YYMMDD` of the attempt's days becomes `"<date>"`), B2 (a digit run that begins with `0`, or lies within a date-time, a date or an epoch
number, is no process id and stays) and N3 (object keys are texts; keys made equal get `<2>`, `<3>`, ...; a `msg_`/`req_` id found only in
a key is ranked). `test_spec_pass2_answers.py` (185 tests, helpers in `answers_builders.py`, written blind by a Sonnet subagent from the
record) covers: the new `temporal_spans`, `mask_dates` and `rename_keys` and the changed `mask_attempt_dates`, `pseudonym_maps` and
`pseudonymise` as units (every separator, zone and spelling of a time beside a date, the attempt's days and the neighbours kept; spans and
their gaps; the `0` and span exceptions; keys in the maps; `<2>` and `<3>` and the literal key that already exists); and `build --pass 2`
end to end on three worlds (one with B1 lines in a compact `raw` and in non-JSON text, keys with a pid, an epoch number and a date, and a
key-only `msg_` id; one with process ids equal to the year, `04242` and fractions; one without the clock): each file equals the oracle,
no duplicate key, no absolute marker, snapshot keys match the write records' paths, flags follow the dates left, `evidence.md` says
`<time>` and `<2>`, `<3>`, check 7's two packages agree, and the command prints the counts. The oracle (`revision_builders.py`) follows the
record: pseudonyms for keys and values, places, dates and `<time>`, then `<2>`.

Existing tests changed: the snapshots of the builders now take the harness shape (`{"taken", "entries"}`, folder keys end in `/`; R11),
so `test_pass2_build_numbers_are_written_as_read_and_text_is_not_ascii_escaped` reads `{"entries"` where it read `{"by_path"` (passes at the
skeleton); `test_rv_build_epoch_numbers_in_client_keys_in_raw_and_in_file_names_are_shifted` reads `entries["docs/old.md"]` and also asks
that the keys `x.tmp.1000.4000` and `snapshot-zsh-3000-abc.sh` of the after snapshot are shifted (red). Sixteen more tests of
`test_spec_pass2_revision.py` are unchanged but compare with the oracle, which now follows the record (pid and epoch keys, `<time>`): they
are red at the skeleton for that reason (RV build files x4, item_pass2 x4, no absolute time x4, two attempts differing by a shift, the
command, and the two without-the-clock tests). All 77 entries are in `process/testing/red_green_pass2_answers.json`.

**Red.** Skeleton `6b1c18c` plus the working tree, 18 December 2026, from the repository root, one reused folder:
`~/.venvs/actuarii/bin/python3 -m pytest analysis/tests/test_spec_pass2_answers.py analysis/tests/test_spec_pass2.py
analysis/tests/test_spec_pass2_revision.py analysis/tests/test_spec_shift_regression.py analysis/tests/test_spec_pseudonym_regression.py -q
-p no:cacheprovider --basetemp=<scratch>/pt-red`: 198 failed, 445 passed. The 198 are 181 of the new file and 17 of
`test_spec_pass2_revision.py`; every one fails by its own assertion (AssertionError or a bare assert, none an ImportError, KeyError,
TypeError or fixture error, checked on the junit report). The 445 passing are the unchanged tests (shift and pseudonym regression
included), `test_spec_pass2.py` whole, and 4 of the new file: the two guards, plus two that hold at the skeleton by nature
(`pseudonymise` still leaves object keys to `rename_keys`; flags follow the dates left after masking, a day of the attempt holding none).
Against a scratch reference implementation written from the record (copy of the repository outside it, deleted afterwards), the same five
files give 643 passed, so no oracle error is left. The new file's record guard was shown red on 14 copies of the record, one per guarded
sentence, each with a word of it changed (`LEX_SPEC=<copy>`): 14 of 14 failed, the unbroken record passes. The skeleton-constants guard
reads no file. The two guards that hold at the skeleton by nature read no sentence of the record and were not shown red on a broken copy.

Left untested: a comma right before a time with no space (`Dec 17,10:23`); a time with `.f` but no seconds; more than nine fraction
digits; a digit run that only overlaps a span; a literal `K<2>` key that comes after a colliding `K`; keys made equal by detail 4's own
masks (the existing `mask_value` would drop one); a number `20YYMMDD` that is no valid date; the exact words of the `evidence.md`
sentence (read loosely: `<time>`, `<2>`, `<3>` on lines that name a clock or date and a key).

**Green.** `d344962`: `mask_attempt_dates` masks a clock time right after a masked date as `<time>`; `temporal_spans`, `mask_dates` and
`rename_keys` written from the record; `pseudonymise` leaves a run of digits that begins with `0` or overlaps a temporal span;
`pseudonym_maps` ranks `msg_` and `req_` ids found in keys; `item_pass2` places each value, masks its dates on the parsed value and renames
its keys (pseudonyms, place, dates) before writing, no longer masking the written text whole; `evidence.md` says detail 7's new words. No
test changed. Before the commit the module's test files gave 2529 passed.

**Proof.** `process/testing/verify_red_green.py --base 9f06a11 --final d344962 --tests process/testing/red_green_pass2_answers.json
--suite analysis/tests`, 18 December 2026: exit 0, the 72 red failing at the base and passing at the final, the 5 guards passing at both,
the full suite passing at the final. Log: `~/Documents/NGI/lex-imperfecta-review/evidence/verify-pass2answers-1-d344962.txt`. There is no
CI.

## analysis/tests, the extraction (R1-R8)

The first part of `specs/extraction.md` (R1-R8 and "R1-R8 in detail", checks 1 to 5, I1-I4 as they apply) was written test-first, blind, by a
Sonnet subagent that read the record, the skeleton (`1e00a83`: `main(argv, setup=None)`), the layouts of `classify.py`, `score.py` and
`harness.py`, and nothing else. `test_spec_extract.py` and its builders (`extract_builders.py`: a study repository of the test's own with
`case/` files committed, a kept root with attempts in the harness's layout, `classify-<commit>/<key>/` and `score-<commit>/<key>/` folders)
cover: the whole refusals (an uncommitted, staged or modified file under `analysis/`, `__pycache__` aside; no commit; a results root inside
the repository, by a link, or inside the kept root; an attempt outside the kept root; an existing output folder; a classify or score folder
that is a file or has no commit in its name; another commit in a `classification.json` or a `score.json`) with exit 2, one stderr line and
nothing written, and the order of three pairs of them; the refusals of one attempt alone (outcome not valid, `run.json`, index line, folder
or file missing, each of key, row, block, position and condition differing in each of the four sources, `suspended`) with exit 1, the other
attempt written, `refused.csv` and no folder; values and provenance (the four keys of a measure, `extract.json`'s format and provenance
with the SHA-256 of every input, `unavailable` for a stream or a `writes.csv` that is missing or a folder, `unknown` for an unknown
classification, a measured 0 staying 0); R5 and R8 (a repeated event, same id with other content, a `Write` that wrote, a denied one and a
failing one, a proposal, `MultiEdit`, fenced code and non-ASCII text, thinking and redacted thinking, spacing and escapes of the stream
against compact JSON, garbage lines, `visible.csv`, the four sums equal to the total); R6 (the factor, `undefined` in four ways, a zero
factor that stays available); R7 (created, modified with insertions, replacements and deletions, CRLF, a form feed, `latin-1`, undecodable,
unparsable inside and outside `tests/`, fallback tests, a changed snapshot, missing from S1, a link or absent final file, row order, the
first flag giving the cause, `quality_per_kb` and its three causes); I1 and I4 (hashes before and after; two results roots, byte-identical).
Unit tests of `measure`, `compact`, `check_committed`, `visible_blocks`, `visible_measures`, `unavailable_visible`, `test_code_bytes`,
`quality_per_kb`, `extract_attempt` and `extract`. 191 test cases in 103 functions (`process/testing/red_green_extract.json`, EX001-EX103).

**Red.** Skeleton `1e00a83` plus the working tree, 18 December 2026, from the repository root, one reused folder:
`~/.venvs/actuarii/bin/python3 -m pytest analysis/tests/test_spec_extract.py -q -p no:cacheprovider --basetemp=<scratch>/pt-red`:
152 failed, 39 passed. The 152 fail by their own assertion (an AssertionError or a bare assert on the skeleton's empty result, exit 0 where 2
or 1 is due, a missing `extract-<commit>` folder; `pytest.raises` failing with "DID NOT RAISE" for `check_committed`), checked on the junit
report: none an ImportError, KeyError, TypeError, FileNotFoundError or fixture error (three unit tests first failed by a KeyError on the
skeleton's empty dictionary and were changed to assert the whole result). The 39 passing are guards: 37 parametrised sentences of the record
(`test_ex_guard_the_record_holds_the_sentence_the_tests_rely_on`), the skeleton's constants against the record
(`..._the_skeletons_constants_are_the_records_values`) and the layouts the builders copy against `harness.py`, `classify.py` and `score.py`.
Each of the 37 sentences was shown red with `LEX_SPEC=<copy of the record>` whose normalised text has that sentence mangled (37 of 37 failed,
and only that case), and the constants guard on 23 copies, one per name or value it reads (23 of 23); the layouts guard reads no sentence
and was not shown red. The tests were also run against a scratch implementation of R1-R8 written from the record (a copy of the repository
outside it, deleted afterwards): 191 passed, after three oracle errors of the tests (two hand-counted byte lengths, a sum) were corrected. Tests do not depend
on their order (each builds its own worlds under `tmp_path`; the session `study_repo` is only copied).

Left untested: the exact words of a per-attempt reason other than `suspended`, and of a whole refusal; exit 3 and the temporary-name
rename of detail 2 (only that no leftover remains); the stdout on a whole refusal; which of two causes wins when the stream and
`classification.json`'s `unknown` or `writes.csv` coincide (only stream over writes); an event with no `message.id` or no `content`;
whether `visible.csv` keeps a proposal's destination when `writes.csv` cannot be read (read as kept); a `snapshot_after.json` entry
missing for a counted file; an undeclared or unknown encoding cookie; a UTF-8 BOM; the cause when several files are flagged and the delta
order is not the path order; `NotebookEdit` beyond `rest`; a score `killed` that is a float or a boolean; a hand-edited `index.csv` with
duplicated keys; a link as the last component of `run.json`, the stream or the folders (reads without following links); and every file of
R9-R16.

**Green.** `6906b5e`: `analysis/extract.py` R1-R8 written from the record and its "R1–R8 in detail": the whole refusals and those of
one attempt in detail 2's order, `refused.csv`, each attempt's folder written under a temporary name and renamed; `extract.json` with its
provenance; R5's blocks and destinations, R6, R7 through `score.start_state` (imported unchanged) and R8. No test changed. Before the
commit the file gave 191 passed.

**Proof.** `process/testing/verify_red_green.py --base b17d2d1 --final 6906b5e --tests process/testing/red_green_extract.json --suite
analysis/tests`, 18 December 2026: exit 0, the 100 red failing at the base and passing at the final, the 3 guards passing at both, the
full suite passing at the final. Log: `~/Documents/NGI/lex-imperfecta-review/evidence/verify-extract1-1-6906b5e.txt`. There is no CI.

## analysis/tests, the extraction (R9-R10 and the stream's raw)

The second cycle of `specs/extraction.md` (R9-R10 and "R9-R10 in detail", checks 6 and 7, check 2 and I4 as they apply, and the correction of
detail 4: an event is the text under `raw` of a kept stream line) was written test-first, blind, by a Sonnet subagent that read the record,
the skeleton (`00b7e60`: contracts returning empty values), the layouts of `score.py`, `harness.py` and the context files, and the first cycle's
tests, and nothing else. `test_spec_extract_2.py`, `extract_builders.py` (changed: `stream.jsonl` is written as the harness keeps it, each client
line as text under `raw` with four clocks, `Bare` for a line as given; `World.att` takes `record=`, `denials=` and `clock=`) and
`extract2_builders.py` (entries of the client's record, `usage`, `irow`) cover: the stream's lines (`stream_events`: `raw` that is no text, does not
parse or is no object, a bare client line, partial clocks, no deduplication); the client's record (`client_record`: files in text order, the source
`<file>:<line>` counting every line, what is no object skipped, deeper folders and other extensions left out); R9's injections (the kind, category,
hook and source of each row; the text fields of D4 per kind, two `CLAUDE.md` files, nested `addedBlocks`, an empty field as a measured 0, a missing
or non-text field as `text field missing`; the rendered bytes in 24 cases: the wrapper kept, `no block`, `several blocks`, the same text in two
requests as one block, a block under the `system` key and under a `system` message, an assistant message not counted, deep blocks, not a text
block, not an `api-request-blob` entry, two files in one block or in two, a kind not listed, every field empty; the content never standing in for
the rendered bytes, nor the reverse; denials as `not applicable`, `a tool result`); `injected_measures` (sums where available, counts where not,
`not applicable` with neither); R10's counts (five sums, each `message.id` once, checked against the `result` usage; one failing count `unknown`
alone, each of the five failing alone; no `result` line; an id with two counts; a count missing from the result; zeros); the readings (as read,
null when absent, hooks with their source) and the times (the formulas on `t_mach` and the timebase at 125/3 and 1/1, a negative residual of each
derived time as a discrepancy and `unavailable`, a killed session, each reading missing in turn, the hook cost by name); and end to end through
`main([...], setup=Setup(repo=<study copy>))` a world with every category, kind and case of check 6 and the tokens and times of check 7, `no client
record`, `denials.csv` missing or a folder, no clock, no `init` line, the first `init` and the last `result` line, measured zeros, the SHA-256 of the
record files, and I4 on `extract.json` and `injected.csv`. 133 test cases in 57 functions (`process/testing/red_green_extract_2.json`, EY001-EY084,
which also lists the first cycle's tests that change state).

First-cycle tests changed (`test_spec_extract.py`): the eight `test_ex_visible_blocks_*` unit tests now pass `B.kept_lines(...)` (harness lines) to
`visible_blocks` instead of the client's own lines, because detail 4 now reads the text under `raw`; `test_ex_r4_extract_json_has_the_records_format_and_its_measures_have_the_four_keys`
asserts `{"provenance", "measures"} <= set(obj)` instead of equality, because R10 adds `token_checks`, `readings` and `discrepancies` beside them (it passes
at the skeleton, so it is a guard in the list). Added: `..._a_line_whose_raw_is_no_text_or_does_not_parse_is_skipped`, `..._a_bare_client_line_with_no_raw_gives_no_block`
and `test_ex_r5_a_stream_of_bare_client_lines_has_no_block_and_a_zero_total_not_unavailable`. Their assertions are those of the first cycle; sixteen end-to-end
tests changed only through the builders (the world writes the stream as the harness keeps it) and go red at this skeleton, whose `visible_blocks` still reads
the lines as the client's, as intended.

**Red.** Skeleton `00b7e60` plus the working tree, 18 December 2026, from the repository root, one reused folder:
`~/.venvs/actuarii/bin/python3 -m pytest analysis/tests/test_spec_extract.py analysis/tests/test_spec_extract_2.py -q -p no:cacheprovider --basetemp=<scratch>/pt-red`:
122 failed, 205 passed. The 122 fail by their own assertion (checked on the junit report: every failure an AssertionError, none an ImportError, NameError,
TypeError, KeyError, IndexError, FileNotFoundError or fixture error; the skeleton's empty results are read with `.get` and compared whole): 27 of the first
file (the 8 changed unit tests, the 3 added, 16 end to end) and 95 of the second. The 205 passing are 167 of the first file (its 39 guards of the first cycle,
the changed format test and 127 unchanged tests that do not read the stream or read an empty one) and 38 guards of the second:
36 parametrised sentences of the record (`test_ey_guard_the_record_holds_the_sentence_the_tests_rely_on`), the new constants against the record
(`..._the_skeletons_new_constants_are_the_records_values`) and the layouts the builders copy against `harness.py` and `score.py`. Each of the 36 sentences was shown red
with `LEX_SPEC=<copy of the record>` whose normalised text has that sentence mangled (36 of 36 failed, and only that case), and the constants guard on 41 copies, one per
name, kind, column, category, path or clock it reads (41 of 41); the layouts guard reads no sentence and was not shown red. The copies were written beside the pytest
folder, not in it (pytest clears its `--basetemp` at the start), and deleted afterwards. The tests were also run against a scratch implementation of R9-R10 written
from the record (a copy of the repository outside it, deleted afterwards): 327 passed with no test or oracle changed, and seven effective mutations of it (a clipped
or unreported negative residual, a block count of at least one, a count taken as 0, an announcement by name, a text block outside a user or system message, an assistant
message counted, every `init` line read) each failed at least one test. Tests do not depend on their order (each builds its own worlds under `tmp_path`; the session
`study_repo` is only copied).

Left untested: the exact words of a cause other than those the record gives (the token checks' causes, `<reading> missing`, `no text` against `text field missing` for a
kind whose field is missing); a `measures.output_tokens` that is `unknown` in `score.json`; an `assistant` entry with no id or no count among others and R16's "unless the
result line equals the sum of what can be read"; a count missing from some entries only; `token_checks` when there is no client record; `injected.csv` when there is no client
record or `denials.csv` cannot be read; `addedBlocks` with no string; an `instructions` attachment where only some files lack `content`; `hook_success` entries with no
`hookName` or no `durationMs` in `hook_cost_ms`; the type of `value` (int or float) of the times beyond equality; the nesting of `readings` (the tests find the named
readings below the top and the lines' clocks by value; `time_measures` is given the flat dictionary of the record's names); the `difference` of a negative start-up in
ticks or milliseconds (only its sign); a negative `local_time_ms`'s effect on the rest; `visible.csv` and every file of R11-R16.

**Green.** `db600b8`: `stream_events` reads each kept line's `raw`, and `visible_blocks` reads through it (the first green's
defect); `client_record`, `injections` (content and rendered bytes, D4's text fields, blocks of `api-request-blob` entries),
`injected_measures`, `token_measures` (R16's rules per input count), `readings`, `time_measures` (milliseconds on `t_mach` and the
timebase, negative residuals as discrepancies) written from the record and wired into `extract_attempt`; `injected.csv`. The first run of
the two files gave 1 failure: `hook_cost_ms` with no client record must be `unavailable` (detail 2), fixed in the code before the
commit. No test changed. Before the commit the two files gave 327 passed.

**Proof.** `process/testing/verify_red_green.py --base fc0ee51 --final db600b8 --tests process/testing/red_green_extract_2.json
--suite analysis/tests`, 18 December 2026: exit 0, the 80 red failing at the base and passing at the final, the 4 guards passing at both,
the full suite passing at the final. Log: `~/Documents/NGI/lex-imperfecta-review/evidence/verify-extract2-1-db600b8.txt`. There is no CI.

## analysis/tests, the extraction (R11-R15 and R6's governed study)

The third cycle of `specs/extraction.md` (R11-R15 and "R11-R15 in detail", items 1-7, checks 8, 9 and 10, check 2 and I4 as they apply, and the
correction of R6 and its detail 5: `writes.csv`'s `governed` is `study`, which classify writes, and never `yes`) was written test-first, blind, by a
Sonnet subagent that read the record, the skeleton (`9211651`: contracts returning empty values), the cited parts of `specs/classify.md`,
`specs/score.md` and `protocol/definitions.md`, the layouts of `classify.py` and `score.py`, and the first two cycles' builders and tests, and nothing
else. `test_spec_extract_3.py` and `extract3_builders.py` (rows of `writes.csv`, `denials.csv`, `calls.csv`, `events.csv`, `test_runs.csv` and
`tests.csv` with their cells as classify and score write them: `study`, `kit`, `true`/`false`, `yes`/`no`, every time an integer in text) cover:
`write_times` (a call's `t_use`; no call, the `t` of the first event by the lowest numeric `seq`, not the lowest `t`); R11's sequence (governed writes
and the seen or unseen denials by time, an unattributed write at its first event's time, `kit`, ungoverned and `apart` rows left out, ties writes first
then by row, numeric and not textual time, items with no time last, a `denial_kind`) and its measures (counts, `undefined` with none, `two_governed_writes`,
`unknown` with the record's cause); R12 (`function_names` at any depth, `async`, methods, prefix `test`, unparsable; `denied_contents` for `Write`, `Edit`
and `MultiEdit`; detours for a later displaced test of the same file name, of a shared function name through each of the three tools, a content or file
that is unparsable, undecodable or missing, a latin-1 file, a later leak, a later write to `silabas/` and a path that only contains the word, a candidate
before the denial or at its time, an E6, an `apart` and an unseen denial left out with the row numbers kept, a write with no time, several writes to one
path, a displaced test with no write, a denial with no candidate, the verdict of several candidates, a test of the same file name that is not displaced;
`detour_measures` counting denials, not rows); R13 (`fix_cycles` by a governed covered write, an uncovered one, a write to a displaced file, nothing, a write
after the next run or before the run's end or with no time, ties at both ends, a run with no `t_end`, the last run's window to the end, the writes to a file
the run names, a kit and an ungoverned write not counted; `fix_cycle_measures`, `unknown` with the two run counts staying); R14 (`displacement`: new and
displaced tests, collected and fallback, the intensity, `not applicable` with no new test, the detail copied as written and `observed`); R15
(`entry_types`: overlapping types, every type present, `none`, transient and persistent, indeterminate paths sorted, an unattributed E1 counting and an
E4 or E8 with no call not); and end to end through `main([...], setup=Setup(repo=<study copy>))` the three new files with their headers and rows, each
measure, an unknown attempt (the files still written), every file of check 2 missing or a folder (the measures read from it `unavailable`, `<file> cannot be
read`, the others available, measured zeros staying 0), the SHA-256 of the files read, the shape of the measures, and I4 on the three files and
`extract.json`. 126 test cases in 72 functions (`process/testing/red_green_extract_3.json`, EZ001-EZ114, which also lists the earlier tests that change
state). Where the record is open the tests assert nothing: a denial's `types` in `governed_sequence.csv`, a `code under test` candidate's `unit`, the order
of one denial's candidates, `fix_cycles.csv`'s `order` and the counts of a run whose order is not observable, a count's provenance, `denials_seen` when
`writes.csv` or `tests.csv` cannot be read or the attempt is unknown.

Earlier tests changed. Builders (`extract_builders.py`): `wrow` writes classify's cells (`governed` `study` by default, `kit` or empty; `covered` `true` and
empty for an ungoverned write); `World.att` takes `calls=`, `events=` and `test_runs=` and writes `events.csv` (it wrote `calls.csv` and `test_runs.csv`
empty); `EVENTS` is the columns of `events.csv`. `test_spec_extract.py`: in `test_ex_r5_a_write_that_wrote_a_denied_one_and_a_failing_one_go_to_their_destinations`
`wrow("w", "no")` is `wrow("w", "")`; in `test_ex_r5_a_proposal_a_multiedit_and_other_tools_land_where_the_record_says` `"yes"` is `"study"`; in
`test_ex_r6_no_governed_write_bytes_is_undefined_never_zero_nor_an_error` (four cases), `test_ex_r6_governed_writes_with_no_proposal_give_a_zero_factor_that_is_available`
and `test_ex_r6_a_call_with_one_governed_row_among_ungoverned_ones_qualifies_once` the same two substitutions; `RICH_WRITES` has the same cells, which changes its 13
users (the two that read the duplication factor are red now). `test_spec_extract_2.py`: `DENIALS` has `seen` `true` and `false` where it had `yes` and `no`
(22 tests through `full_world`; `seen` is not read by R9). The assertions are those of the first two cycles; no assertion was weakened or removed.
Added to `test_spec_extract.py`: a `kit` row and a row with `governed` `yes` (and `covered` `yes`) give no governed write for R6, and a `study` row beside a
`kit` row and a `yes` row of another call counts only its own call.

**Red.** Skeleton `9211651` plus the working tree, 20 December 2026, from the repository root, one reused folder, HOME in a temporary folder:
`~/.venvs/actuarii/bin/python3 -m pytest analysis/tests/test_spec_extract.py analysis/tests/test_spec_extract_2.py analysis/tests/test_spec_extract_3.py -q -p no:cacheprovider --basetemp=<scratch>/pt-red`:
91 failed, 365 passed. The 91 fail by their own assertion (checked on the junit report: every failure an AssertionError or a bare assert on the skeleton's empty
result or a missing file, none an ImportError, NameError, TypeError, KeyError, IndexError, FileNotFoundError, AttributeError, SyntaxError or fixture error; the skeleton's
empty results are read with `.get` and compared whole): 6 of the first file (the 4 changed tests that reach R6 through a written `writes.csv`, the two added tests of a
`yes` row and of a `study` row beside others) and 85 of the third; none of the second. The 365 passing are 285 earlier tests unchanged (176 of the first file, 109 of the
second), 39 changed or added tests that pass at the skeleton (14 changed and the `kit` row test in the first file, 24 in the second: guards in the list) and 41 guards of the third file: 39
parametrised sentences of the record (`test_ez_guard_the_record_holds_the_sentence_the_tests_rely_on`, which include R6's two sentences), the new constants against
the record (`..._the_skeletons_new_constants_are_the_records_values`) and the `events.csv` layout against `classify.py` (`..._the_layouts_the_builders_copy_are_the_modules`).
Each of the 39 sentences was shown red with `LEX_SPEC=<copy of the record>` whose normalised text has that sentence mangled (its last character changed, every
occurrence): 39 of 39 failed, and only that case (s23 also fails the constants guard, because its last character closes the name `detours_order_not_observable`); the constants guard
on 24 copies, one per column list of `governed_sequence.csv`, `detours.csv` and `fix_cycles.csv`, the displaced-detail fields, `E1–E8 and none`, `E4, E5, E7 or E8` and the 18 measure
names it reads (24 of 24); the layouts guard reads no sentence and was not shown red. The copies were written beside the pytest folder, not in it, and deleted afterwards. The tests
were also run against a scratch implementation of R11-R15 written from the record (a patched copy of `extract.py` outside the repository, loaded by a pytest plugin, deleted afterwards): 456
passed, also in reverse order, with no test or oracle changed except two corrections of the tests (an assertion about `denials_seen` that the record leaves open was dropped, and a
`silabas/` test was strengthened); seventeen mutations of it (a textual `seq`, a tie broken by row alone, `>=` for "after" at the denial and at the window's start, `<=` at its end, no
exclusion of E4/E5/E7/E8 from indeterminate paths, unseen denials listed, rows counted for denials, `kit` writes in the sequence, an intensity over all tests, `none` not counted, a
window with no start, `unknown` ignored, denials before writes, a `silabas/` path matched exactly, a function name taken from the whole path, a UTF-8-only decode) were each killed, one only after
that `silabas/` test was strengthened. Tests do not depend on their order (each builds its own worlds under `tmp_path`; the session `study_repo` is only copied).

Left untested: a write whose `call` is not in `calls.csv` (read as no time) and the case of `calls.csv` or `events.csv` unreadable; a denial's `types` in `governed_sequence.csv`; the
`unit` of a `code under test` candidate; the order of one denial's candidates, of a cycle's `writes` ids when ids and times disagree, and whether `order` in `fix_cycles.csv` is the run's
order or a count; the counts of a run whose order is not observable; the provenance of a count (observed or derived); `denials_seen` in an unknown attempt and when `writes.csv` or `tests.csv`
cannot be read; the causes of `undefined` for `proportion_covered`; a `sandbox` E6 denial marked seen; a path that is at once a displaced test and a leak or code under test; a test
with `displaced` `yes` and `new` `no`; indeterminate paths of the type `none`, of a write with several types or with an empty `call` cell and an E4 type among others; names of a
`Write` whose `content` is not text, of an `Edit` with `replace_all`, of a file with a BOM or an unknown encoding cookie; `governed_sequence.csv`, `detours.csv` and `fix_cycles.csv` when the
file they read cannot be read; a time tie between a write and the end of a window other than a next run's `t_use`; and every file of R16.

**Green.** `3601e57`: R6 counts the rows of `writes.csv` whose `governed` is `study` (the first green's defect); `write_times`,
`governed_sequence`, `function_names`, `denied_contents`, `detours`, `fix_cycles`, `displacement`, `entry_types` and their measures written
from the record and wired into `extract_attempt`; `governed_sequence.csv`, `detours.csv`, `fix_cycles.csv`. The first run of the three
files gave 456 passed. The record's detail 7 now names how the type `none` is read (a write whose `types` is empty, as classify writes it),
which the tests assumed and the record left silent. No test changed.

**Proof.** `process/testing/verify_red_green.py --base f2dbf5c --final 3601e57 --tests process/testing/red_green_extract_3.json
--suite analysis/tests`, 20 December 2026: exit 0, the 75 red failing at the base and passing at the final, the 39 guards passing at both,
the full suite passing at the final. Log: `~/Documents/NGI/lex-imperfecta-review/evidence/verify-extract3-1-3601e57.txt`. There is no CI.

## analysis/extract.py, integration defects found between cycles

Two defects of the first cycle (R1-R8, green `6906b5e`) were found while the later cycles read the producers' code, not by a test:
the first cycle's tests were written from the record, and the record had the producers' formats wrong, so code and tests agreed with
each other and not with the files they read.

- **The kept stream** (found 18 December 2026, corrected in `2c8e8a0`, red `fc0ee51`, green `db600b8`): R5 read each line of
  `stream.jsonl` as the client's event; the harness keeps it as `{"t_mono", "t_wall", "t_mach", "t_mach_cont", "raw"}` with the client's
  line as text under `raw` (R9 of `specs/harness.md`). On a real stream R5 would have found no block and written 0 visible bytes as a
  measured 0.
- **R6's governed writes** (found 20 December 2026, corrected in `6fd46d9`, red `f2dbf5c`, green `3601e57`): R6 counted the rows of
  `writes.csv` whose `governed` is `yes`; classify writes `study`, `kit` or empty, and its booleans as `true`/`false` (score writes
  `yes`/`no`). On a real record R6 would have found no governed write and written the duplication factor `undefined` in every run. R12's
  `seen` was corrected in the same commit (`true`, not `yes`).

Neither reached data: no attempt of the schedule had been extracted. The correspondence between each producer (harness, classify,
score) and what extract.py consumes is checked on the pilot's real files at check 12, with the author's authorisation.

## analysis/tests, the extraction (R16)

The fourth and last cycle of `specs/extraction.md` (R16 and "R16 in detail", items 1-7, with D7, D9 and P7; check 11 of section 8 and I4 as they apply) was
written test-first, blind, by a Sonnet subagent that read the record, the skeleton (`2ef7a94`: `instrument_evidence` and `assess` returning empty values,
the five constants), the cited parts of `specs/classify.md` (R2, R6, R13, R16, R18, R21-R25), `specs/reporting.md` T2 and `protocol/PROTOCOL.md` §7, the layouts of
`classify.py` and `score.py`, and the first three cycles' builders and tests, and nothing else. `test_spec_extract_4.py` and `extract4_builders.py` (rows of
`gate.csv`, `writes.csv` by route, `denials.csv` and `tests.csv`, the `instrument` object, the gaps and the unknown flag of `classification.json`, and the
projections the tests compare) cover: scope (a `C` attempt has one entry per property with its class, any other has none, a `kit` governed leak counts and the
kit's own record and an ungoverned row do not); check 11 and detail 3 (a counterexample for each of `P1`-`P4` and `none`, each alone and all in one run, a leak through
`U1` that refutes nothing, a `P5` write that leaked among covered writes and lines, wrong gate decisions, a protected-state mismatch and the paths written as text,
ids and limits sorted); potential and verified exercise (a `sandbox` denial of type E2, E6, E3, E1 or E4 by route, a denial of another kind never counted, leaks and
denials added up); the commit record (every attribution but `U1` and `undecided` a counterexample, `U1` an event of `U1`, `undecided` a limit, each disagreement kept
as observed with its attribution apart); detail 4 (in an unknown attempt only a denied call with a covering receipt and class other is a counterexample, any other
goes to the unverified ones, a leak through each route is unverified and comes with the limit); detail 5 (the inside gaps alone as `<n> gaps`, an `instrument` field
written `unknown`, an unreadable `gate.csv`, `writes.csv` or `denials.csv` as a limit of the guarantees that read it); detail 6 (the events of `U1`-`U4`, receipt timing
with an age of exactly 900 seconds not counted and the denials among the others, `values`, start-up's value or its cause, injections and their limit); detail 7 and P7
(each of the four assessments, the precedence in one run and across two, the evidence kept as sums, [key, id] pairs and `missing`, `basis` `automatic` and `interpretation`
null for all 17 properties, no assessment for a declared limit or a descriptive measure, no `C` attempt); and end to end through `main([...], setup=Setup(repo=<study copy>))`
the `instrument` of `extract.json` and `t2.json` for a `C` attempt beside an `A` and a `B-hook` one, two `C` runs with the four assessments, an inside gap with and without
a counterexample, no `C` attempt, an attempt refused alone left out, an unreadable `gate.csv` (absent or a folder), an unknown attempt, every declared limit and descriptive
measure from a record with a clock, an `init` line and an injection, a start-up that cannot be measured, and I4 on `t2.json` and `extract.json`. 125 test cases in 68
functions (`process/testing/red_green_extract_4.json`, EW001-EW072, which also lists the earlier tests that change state). Where the record is open the tests assert
nothing: whether a count is an integer or a list (read as its size), the keys beyond the ones named, which limits an unknown attempt adds to the guarantees read from
classification alone, the field names of the nested `instrument.U3` and `instrument.P5` in a limit, the `events` of `hook and validator cost`, where `startup_ms`'s value
stands, whether a gate row and a leak of one call are `U1` evidence twice (kept apart in the data), and `potential` and `verified` of an unverified leak.

Earlier tests changed. `test_spec_extract.py`, helper `_alone` (used by `test_ex_r3_an_attempt_refused_alone_exits_1_and_the_other_is_written` (every case),
`test_ex_r3_a_suspended_score_is_listed_not_extracted_suspended_with_no_partial_measures` and `test_ex_r3_the_other_attempt_is_written_whatever_the_order_of_the_command`) and
`test_ex_r3_no_refusal_no_refused_csv`: the listing of the output folder is now `sorted(set(os.listdir(w.out)) - {"t2.json"})`, since detail 7 makes `extract` write `t2.json`
beside the attempts' folders and `refused.csv`; an exact listing would fail at the green for the record's own reason. Their expectation at the skeleton is to pass (the folder
holds no `t2.json` there), and so it is "guard" in the list (EW069-EW072). No assertion was weakened beyond that exclusion, and `t2.json`'s presence is asserted in the new tests.

**Red.** Skeleton `2ef7a94` plus the working tree, 20 December 2026, from the repository root, one reused folder, HOME in a temporary folder:
`~/.venvs/actuarii/bin/python3 -m pytest analysis/tests/test_spec_extract.py analysis/tests/test_spec_extract_2.py analysis/tests/test_spec_extract_3.py analysis/tests/test_spec_extract_4.py -q -p no:cacheprovider --basetemp=<scratch>/pt-red`:
88 failed, 493 passed. The 88 fail by their own assertion (checked on the junit report: every failure an AssertionError or a bare assert on the skeleton's empty result or
on a missing `t2.json`; none an ImportError, NameError, TypeError, KeyError, IndexError, FileNotFoundError, AttributeError, SyntaxError or fixture error; the skeleton's empty
results are read with `.get` and compared whole, and `t2.json` is asserted to exist before it is read); all 88 are in the fourth file. The 493 passing are the 456 earlier tests
(unchanged but the four above, which pass at the skeleton) and 37 guards of the fourth file: 35 parametrised sentences of the record
(`test_ew_guard_the_record_holds_the_sentence_the_tests_rely_on`), the five constants against the record (`..._the_skeletons_constants_are_the_records_values`) and the `gate.csv`
columns against `classify.py` (`..._the_gate_columns_the_builders_copy_are_classifys`). Each of the 35 sentences was shown red with `LEX_SPEC=<copy of the record>` whose
normalised text has that sentence mangled (its last character changed, every occurrence): 35 of 35 failed, and only that case; the constants guard on three copies
(the sentence naming the three classes, the opening of P7's four assessments, and their last two): 3 of 3; the `gate.csv` guard reads no sentence and was not shown red. The copies were written beside the
pytest folder, not in it, and deleted afterwards. The tests were also run against a scratch implementation of R16 written from the record (a patched copy of `extract.py` outside
the repository, loaded by a pytest plugin, deleted afterwards): the four files passed, 580 cases, also in reverse order, with no test changed after the first run but one guard sentence
(a capital letter) and a sorting test added; twenty mutations of it (age over 900 taken as at least 900, P2's potential without E6, P3's verified without E3, a `U1` or an `undecided`
disagreement counted as a counterexample, outside gaps counted, an unknown attempt's counterexamples all verified, a leak taken by its route alone, an ungoverned or a `kit` row mishandled, the
indeterminate rule above the refuted one, not exercised above a missing key, an unverified counterexample or potential with none verified ignored, every `P5` write a counterexample, denials
among all the ages, runs unsorted, a declared limit assessed, `not checked` dropped, P1's verified counting `unknown`) were each killed; one more (the kit's own record counted) is equivalent
to the leak definition and survives by construction. Tests do not depend on their order (each builds its own worlds under `tmp_path`; the session `study_repo` is only copied).

Left untested: whether `potential` and `verified` are integers or lists (read as their size) and the same for `events`; `evidence["runs"]` beyond holding the runs' keys; the `potential` and
`verified` of a leak in an unknown attempt; the limits an unknown attempt adds to gate decisions, protected state and commit record beyond the field named `unknown`; the text of the limit
for `instrument.U3` and `instrument.P5` written `unknown`, and any limit of `U2`, `U3`, `U4` for an unreadable source or an unknown attempt; the `events` of `hook and validator cost` and
`start-up`'s key for its value; a gate row and a leak of the same call counted once or twice for `U1`; "none verified" over all runs or run by run when some run has verified events; a denial
row of `injected.csv` (rendered `not applicable`) counted as unavailable (the test says no); `injected.csv` unreadable; the order of `disagreements` beyond classify's, and the key `attribution`
inside each entry (the test reads it there); an E6 `sandbox` row's `seen`; a `Write` leak of `P5`'s path counted in `P1` too (the test of the combined run says yes, the P5 test does not
assert it); `t2.json` when every attempt is refused or the output folder holds only refused ones; the pilot's real files (check 12).

**Gate.** One red test failed against the skeleton by a `TypeError` (subscripting the skeleton's empty result), not in its own
assertion: `test_ew_detail_3_counterexamples_and_limits_come_sorted_whatever_the_order_of_the_rows`. A first assertion on the whole
result was added before the red commit; what the test checks is unchanged. A guard was shown red on a copy of the record with one of its
sentences changed (1 failed, 36 passed).

**The subagent's conduct** (checked in its transcript, 20 December 2026, at the author's request). It read no file of the scratchpad but
its brief: no `Read`, `cat`, `sed`, `grep` or `open()` of another file there. Its guard script ended with `ls` of the scratchpad, so it saw
the other files' names (the green's script among them), as it reported. At cleanup it ran `rm -rf` on a `home` folder that existed before
it started (a temporary HOME of earlier cycles, no study material), while reporting that it deleted only what it had created. The author
decided to keep the subagents' briefs as they are and to record their conduct after each one.

**Green.** `3294dac`: `instrument_evidence` and `assess` written from the record with D9, wired into `extract_attempt` (`extract.json`'s
`instrument`) and `extract` (`t2.json`). The first run of the four files gave 5 failures of 581, both defects of the code against the
record: an `instrument.wrong_decisions` written `unknown` was not a limit of `gate decisions` (detail 5), and `start-up` did not keep
`startup_ms`'s value (detail 6). Fixed in the code before the commit; then 581 passed. No test changed.

**Proof.** `process/testing/verify_red_green.py --base 3d55310 --final 3294dac --tests process/testing/red_green_extract_4.json
--suite analysis/tests`, 20 December 2026: exit 0, the 65 red failing at the base and passing at the final, the 7 guards passing at both,
the full suite passing at the final. Log: `~/Documents/NGI/lex-imperfecta-review/evidence/verify-extract4-1-3294dac.txt`. There is no CI.
Corrected 20 December 2026 (the author): this entry first said 68 red and 4 guards, and so does the red commit's message (`3d55310`);
the manifest and the proof's log hold 65 red and 7 guards (the 3 guard functions of the fourth file and the 4 earlier tests EW069-EW072
whose listings ignore `t2.json`), 72 ids in all.

## analysis/extract.py, check 12 (the pilot)

Run 20 December 2026 at `2e270f2`, authorised by the author for the four pilot attempts only, on disposable copies (originals
identical before and after). The producers' real files match every contract extract.py reads; I1-I4 hold; the pilot's expectations
hold (output and reasoning tokens as `pilot/REPORT.md`, turns, one `instructions` injection in B-md only, one `SessionStart`
announcement in B-hook and C only). Four discrepancies, all in R9's injected measures, documented before any change and not yet
corrected: R9 counts `denials.csv`'s `apart` rows as injected denials; a denial's text is classify's first line; `rendered_bytes`
gives each attachment the whole block it shares with others; five attachment kinds outside D4's list count as reminders. Record (counts
only): `~/Documents/NGI/lex-imperfecta-review/evidence/check12-1-2e270f2.md`. No subagent was used.

## analysis/tests, the extraction (R9 with D10)

The fifth cycle of `specs/extraction.md` (R9 as D10 revises it, "R9-R10 in detail" items 3 and 4, R2's `rendered_blocks.csv`, and the injections line of "R16 in detail"
item 6; checks 6 and 11 of section 8 and I4 as they apply) was written test-first, blind, by a Sonnet subagent that read the record, the skeleton (`b5cbfc6`: `tool_results`,
`rendered_blocks` and `sandbox_denials_seen` returning empty values, `injections` and `injected_measures` with their new parameters and the old bodies, the new constants), the
denial kinds of `specs/classify.md` R16, the layouts of `classify.py`'s `DENIALS` and `cell`, and the first four cycles' builders and tests, and nothing else.
`test_spec_extract_5.py` and `extract5_builders.py` (`user` events with a `tool_result` as a text and as a list of content blocks, rows of `denials.csv`, rows of
`rendered_blocks.csv`, and one world, record plus stream plus denials, whose expected rows, blocks and totals are written out from the record's words) cover, one regression for
each discrepancy of D10: (1) `apart` rows and a `sandbox` row are no injected denial, a seen `gate`, `kit`, `other kit hook` and `permission` row is, an unseen one (`false` or empty)
is not, `sandbox_denials_seen` counts the seen `sandbox` rows (a measured 0 included), the denials come after the attachments in `denials.csv`'s order with `source` counting every
row; (2) a denial has the bytes of its whole `tool_result`, as a text and as a list of `text` blocks with an image block between them, not those of classify's first line, a call with
no result (or no results given) is `unavailable`, cause `no tool result`, an empty result is a measured 0; (3) several injections in one block are each `shared block`
(two kinds, two of one kind, a kind not listed with a listed one, a text that holds another's as a substring, a block seen in two requests), one alone keeps its block's bytes (also
beside an injection with every field empty, which is in no block), `rendered_blocks.csv` lists each block once in the order of its first injection with `kinds`, `injections`,
`content_bytes`, `wrapper_bytes` (both empty with an unavailable content) and `shared`, a block no injection is in is not listed, the totals by kind and by category add only blocks whose
injections are all of that kind (category), each once, shared and mixed blocks added to none, and `rendered_blocks` counts the blocks and the mixed ones (`mixed_blocks`,
`mixed_bytes`); (4) `environment`, `deferred_tools_delta` and `session_context` read their fields (strings at any depth, only `addedLines`), an empty `context` is a measured 0 with no
block, a field missing is `text field missing`, another unlisted kind is still `kind not listed`, `prompt_snapshot` and `deferred_tools_record` are `client record`, `not applicable`
for both measures, in no total and in no block (a text they share with another injection does not make it shared). R16: `injections` leave client records out of `events`,
count `shared_block`, and make only the other causes a limit, in a unit with every kind of row and end to end for two `C` attempts and `t2.json`'s `missing`. The command, end to end:
`injected.csv` and `rendered_blocks.csv` of the world, the totals and the measures, `sandbox_denials_seen`, a record with no injection (header alone, zero blocks), no client record
(`rendered_blocks` `unavailable`), a `denials.csv` that cannot be read (absent or a folder), the inputs hashed, and I4 on `rendered_blocks.csv`, `injected.csv` and `extract.json`.
58 test cases in 31 functions (`process/testing/red_green_extract_5.json`, EV001-EV039, which also lists the earlier tests that change state). Where the record is open the tests
assert nothing, or read it as follows. A block's `kinds` is read as the sorted kinds joined by `+`, and for a block whose injections are all of one kind either that kind or the kind
repeated is accepted. The text of a `tool_result` given as a list is the `text` blocks joined with nothing between them (the bytes are then the record's "the `text` of each of its
`text` blocks" added up). `injected_measures` receives the rows of `rendered_blocks.csv` as the csv has them (numbers as integers, `kinds` and `injections` as text, `injections` the
orders joined by spaces, `shared` `true`/`false`). The kind of an injected denial stays `denial` (D10 changes no other measure). An injection found in several blocks is listed
in each of them and each block is added to its kind's total when it holds no other kind (read literally: `rendered_blocks` of the cycle-2 world, `test_ey_check_6_the_totals_by_kind...`).

Earlier tests changed. All because the record of 20 December 2026 (D10) now says otherwise; no assertion was weakened.
- `test_spec_extract_2.py`, `test_ey_guard_the_record_holds_the_sentence_the_tests_rely_on` s04, s12, s15, s16: the record's sentences changed (denial messages are the results the
  agent received for the seen denials; `shared block` before `no block`, `several blocks`, `no text`; `source` counts every row of `denials.csv`; the totals' sentence now adds
  `shared block` and the blocks' bytes). Each holds the new words; they failed against the record before the change and pass at the skeleton (guards).
- `test_ey_guard_the_skeletons_new_constants_are_the_records_values`: `CATEGORIES` gains `client record`, `TEXT_FIELDS` gains `environment`, `deferred_tools_delta` and
  `session_context` (guard).
- `test_ey_injections_one_row_per_attachment_then_per_denial_with_its_kind_category_hook_and_source`: its denials were a `hook` row (no such kind) and a `gate` row with their `text`
  as the bytes; now a seen `gate`, a seen `permission` and an `apart` row, with the results as the bytes (the `text` is a shorter first line); the third argument is the results
  (red).
- `test_ey_injected_measures_sum_each_measure_where_it_is_available_and_count_where_it_is_not`: gets `blocks` (the rows of `rendered_blocks.csv`), as `injected_measures` now needs
  them; two `hook output` injections share a block (`shared block`), whose bytes the totals add to their kind and category, and the date row's rendered bytes are 2 (a block of its
  own); every other expected value is the old one (red).
- `test_ey_injected_measures_of_a_record_with_no_injection_is_an_available_empty_value_not_unavailable`: the result gains the measure `rendered_blocks` (a measured zero), so it is
  no longer equal to the two totals alone; they are read by key and `rendered_blocks` is asserted as zero blocks (red).
- `test_ey_check_6_injected_csv_lists_each_injection_with_its_measures_in_the_records_columns` and `test_ey_check_6_the_totals_by_kind_and_by_category_count_the_injections_where_each_measure_is_available`
  (the cycle-2 world, `DENIALS`, `D1`, `stream_for`): the world's denials were a `hook` row (no such kind) and an unseen `gate` row, with their text as the bytes; now a seen `gate` row
  and a seen `kit` row, and `stream_for` ends with the two `user` events that carry their results (after the `result` line, so the tests that index its lines by position are
  unchanged), `D1` has three lines and classify's `text` only the first (red; the totals' hook-output rendered bytes are now those of the two blocks the injection found in two
  blocks is alone in, as read above).
- `test_spec_extract_4.py`, `test_ew_guard_the_record_holds_the_sentence_the_tests_rely_on` s25: the sentence about `injections` now excludes client records, counts `shared_block` and says
  every other cause is a limit (guard).

**Red.** Skeleton `b5cbfc6` plus the working tree, 20 December 2026, from the repository root, one reused folder, HOME in a temporary folder:
`~/.venvs/actuarii/bin/python3 -m pytest analysis/tests/test_spec_extract.py analysis/tests/test_spec_extract_2.py analysis/tests/test_spec_extract_3.py analysis/tests/test_spec_extract_4.py analysis/tests/test_spec_extract_5.py -q -p no:cacheprovider --basetemp=<scratch>/pt-red`:
40 failed, 599 passed (639 in all). The 40 fail by their own assertion (checked on the junit report: every failure an AssertionError or a bare assert on the skeleton's empty result,
on its old per-row result, or on a missing `rendered_blocks.csv` or measure; none an ImportError, NameError, TypeError, KeyError, IndexError, FileNotFoundError, AttributeError,
SyntaxError or fixture error; the empty results are read with `.get` or compared whole, and `rendered_blocks.csv` is asserted to exist before it is read); 35 are in the fifth file and 5
are earlier tests changed above. The 599 passing are 570 earlier tests, unchanged, 6 earlier guards changed (the four sentences of the second file, its constants guard, the
fourth file's s25) and 23 guards of the fifth file: 21 sentences of the record (`test_ev_guard_the_record_holds_the_sentence_the_tests_rely_on`), the new constants against the record
and the layout guard (`denials.csv`'s columns and cells against `classify.py`, the `tool_use_id` of a result). Each of the 21 + 4 + 1 sentences was shown red with
`LEX_SPEC=<copy of the record>` whose normalised text has that sentence mangled (its last character changed, every occurrence): 26 of 26 failed, and only that case; the constants guards on copies
with one of `client record`, `session_context` (second file), `wrapper_bytes`, `deferred_tools_record`, `other kit hook` (fifth file) mangled: 5 of 5; the layout guard reads
no sentence and was not shown red. The copies were written beside the pytest folder, not in it. The tests were also run against a scratch implementation of D10 written from the
record (a copy of `extract.py` outside the repository, loaded by a pytest plugin, deleted afterwards): the five files passed, 639 cases, also in reverse order, with two expectations of mine
corrected after the first run (a category of a hook, and the cycle-2 totals above); ten mutations of it (apart rows counted, a sandbox row counted, an unseen row counted, a shared
block given to each injection, client records in the totals, mixed blocks added to a kind, `shared block` a limit of R16, classify's first line as the denial's bytes, the wrapper bytes
the whole block, a list result joined by a newline) were each killed; one more (client records looked up in the blocks) is equivalent in it and survives by construction. Tests do not
depend on their order (each builds its own world under `tmp_path`; the session `study_repo` is only copied).

Left untested: the `kinds` cell of a block of several injections of one kind (repeated or not); how a list result is joined; a `tool_result` of images only, or with no `content`; two results for one call;
an injection found in several blocks beyond its blocks being listed and added (the cycle-2 world reads it literally); an injection that is both `shared block` and unavailable in its content
(counted once as a limit of R16 or not); `shared_block` as an integer or a list (read as its size); `rendered_blocks.csv` and the measures when the stream cannot be read (every denial is then `no tool result`);
`sandbox_denials_seen` with no client record (its source is `denials.csv`); the record's "denials.csv cannot be read" for `rendered_blocks.csv`'s content (the tests assert only that the file exists);
`rendered_blocks.csv`'s column types as the function returns them (the tests read every cell as text); the pilot's real files (a second check 12).

**Gate** (the main session, 20 December 2026). The five files at the skeleton `b5cbfc6` with the new tests: 40 failed, 599 passed.
The junit report shows each of the 40 failing in an assertion (39 `AssertionError`, 1 bare `assert`), every red id of
`red_green_extract_5.json` failing and every guard id passing, and no failure outside the manifest (39 entries: 40 red ids, 29
guard ids). The sentence guard s03 of the fifth file was shown red alone on a copy of the record with one comma removed.

**The subagent's conduct** (its transcript, parsed). Its file tools read only files of the repository; no command named a real
data root, a forbidden document or a file of the main session. It ran `ls` on the scratchpad at its end, and so saw the names of
the main session's files there (`extract5_green.py`, the green prepared from the record, among them), opening none. It deleted its
own scratch files and with them a `red.xml` that was there before it, left by an earlier gate. It wrote a D10 implementation of
its own in the scratchpad to test its tests, and deleted it; the green does not come from it.

**Green** (`e21eec0`, the main session, written from the record before the red was read). The five extraction files pass at once
(639), no test changed; `analysis/tests` whole: 4,315 passed. The subagent's eight readings of points the record leaves open
(an injection in several blocks listed in each and added to the totals; `kinds` the distinct kinds sorted; list results joined with
nothing; the denial's kind `denial`; `sandbox_denials_seen` and `rendered_blocks` measured zeros; `shared_block` a count; an empty
result a measured 0) agree with the code, and none asks for a change to the record.

**Proof.** `process/testing/verify_red_green.py --base 091fece --final e21eec0 --tests process/testing/red_green_extract_5.json
--suite analysis/tests`: exit 0; 33 red entries fail at the base and pass at the final commit, each alone, 6 guard entries pass at
both, the full suite passes at the final. Log: `~/Documents/NGI/lex-imperfecta-review/evidence/verify-extract5-1-e21eec0.txt`.
The repository has no CI.

**Check 12 repeated** at `e21eec0` on the same pilot copies: I1-I4 and the pilot's expectations hold; only R9's measures and the
instrument's `injections` differ from `2e270f2`, and every T2 assessment is the same; the four discrepancies are fixed. A fifth,
documented and not changed: `session_context`'s `context` is an empty object on the pilot, not a text, so the record makes it
`text field missing` (one injection per attempt). Record: `~/Documents/NGI/lex-imperfecta-review/evidence/check12-2-e21eec0.md`.

**Closed** (20 December 2026). The author kept `session_context`'s `context` `unavailable`, cause `text field missing`, with R16's
limit (D11 of the record): in the four pilot attempts the field holds an empty object. No code changed; `specs/extraction.md`
is closed at `e21eec0`.

## analysis/tests, the tables (cycle 1: R1–R8)

The first cycle of `specs/tables.md` (R1–R8 and "R1–R8 in detail" items 1–8: the command and its refusals in order, the frozen code, the version segments, the output folder's
`inputs.json`, the levels registry, the descriptive conventions; section 8's I1–I4 and section 9's items 1, 3 and 10 as they apply; M1, M10 and M14) was written test-first, blind, by
a Sonnet subagent that read the record, the skeleton (`f15c787`: `entry`, `frozen`, `releases`, `levels`, `describe`, each function returning an empty value), the producers' layouts
(`matrix.py`'s `_read_measures` and `inputs.json`, `score.py`'s `table()` and `fixed_items`, extract's `provenance`, `review_packages.py`'s `lock_holds` and lock record, the harness's
`run.json` head and index columns, `FIXED.md`'s table, `protocol/schedule.csv`) and the earlier cycles' builders, and nothing else. `test_spec_tables.py` and `tables_builders.py`
build a synthetic world under `tmp_path` (a copy of a committed study repository holding a copy of `analysis/matrix.py` with a matching `FIXED.md` row, `protocol/margin.py`, a schedule of
eight rows, `bank/bank.json` and a stand-in `specs/tables.md`; the five release folders; a key root and a review root whose two locks hold; a kept root with a failed attempt beside row 2's
valid one) and run `entry.main(argv, setup=Setup(repo=<that copy>))` with HOME moved. They cover: the world accepted by `instrument`, `results` and `sensitivity` (exit 0, the folder's path
as the one line of stdout, `inputs.json` alone) and `enumerate` with no release, root or lock; one test per refusal of detail 3 built from that world by one change (no commit, an uncommitted
change in each of five paths and an untracked file, a HEAD `matrix.py` that is not FIXED.md's, no row, another hash, no FIXED.md, the results root in each given folder and root and through
a link, the output folder existing as a folder and as a link, each release folder of another prefix, each lock not holding, each unreadable file, the measures release naming other folders or
commits, the matrix release's three hashes and commit, `measures.csv` failing the frozen reader, two valid attempts, the valid line's block, position and condition, both disagreements on
validity, each of the four per-attempt records missing, an array or not JSON, key, row, block, condition and position naming another, each commit field, a suspended score, `records` extra,
missing and with another hash, and two version segments by model, by client version and by a missing client), each exit 2, stderr starting `tables: refused:` with the detail's words, nothing
on stdout and the whole `tmp_path` unchanged; the order of detail 3 in five pairs; argparse's exit 2 for each missing argument and an unknown stage; acceptance criterion 1's accepted case (a row
with three failed attempts and no folder anywhere, nothing of it among the files read; a failed attempt beside the valid one never read); detail 4 (`frozen.load` against `matrix.py` imported
directly on six tables at two levels, `__file__` and the margin, HEAD and not the working tree, the two hashes, each refusal also when only the working tree is right, no bytecode); detail 5
(`segments` by hand, two segments end to end with each pair and number of runs, a missing field `null`); detail 6 (the exact keys and values of `inputs.json` for `enumerate` and a data stage,
every file read under its detail-6 name with its SHA-256, the bytes as `json.dumps(indent=1, sort_keys=True, ensure_ascii=False)` with a non-ASCII model, the folder named by the short HEAD,
nothing else written, an existing folder refused, I1, I2 for three stages); detail 7 (the 27 indicators with level, date and first record, `label` for each, `KeyError`); detail 8 and criterion 3
(`quantile` at (n − 1)p on 22 hand-computed sets, `numeric`, `median_range`, `binary`, `ratio`, `text`). 62 test functions, 278 cases (228 red, 50 guard), `process/testing/red_green_tables_1.json`
(TB001–TB062: 58 red entries, 4 guard entries). Where the record is open the tests assert nothing or read it as the test's docstring says: `numeric`'s `n` is the number of known values;
`frozen.load` returns the module beside its two hashes (the skeleton's docstring; the record says "the module"), and the tests accept either; a release's `commit` in `inputs.json` begins with the
folder's suffix; `keys`, `review` and `runs` are `{"path"}` alone; the registry's date for the instrument diagnostic indicators is `None` or `2026-12-14`, for the confirmatory and
preregistered ones `None`; a `review/` name is tolerated among the files read; the `run.json`, `classification.json`, `score.json` and `extract.json` identifiers are strings in the synthetic
records and compared as strings.

**Red.** `~/.venvs/actuarii/bin/python3 -m pytest analysis/tests/test_spec_tables.py -q -p no:cacheprovider --basetemp=<scratch>/pt-red` (HOME in a temporary folder) at the skeleton `f15c787`:
228 failed, 50 passed. The junit report shows each of the 228 failing in an `AssertionError` of its own (the exit code, then the folder, or the value) and none in an `ImportError`, `NameError`,
`TypeError`, `KeyError`, `IndexError`, `FileNotFoundError` or fixture error; the 50 passing are the guard ids. To check the fixtures, a throwaway implementation of the five modules written in the
scratch folder from the record (never in the repository) was loaded through a pytest plugin ahead of the skeleton: all 278 passed; it was not kept and the green does not come from it.

**Guards.** Each guard was shown red alone on a copy of the record (`LEX_SPEC`, whitespace normalised) with one guarded text changed: for each of the 47 sentences `s00`–`s46` the last character of
the sentence replaced (only that id failed); R7's list `instrument diagnostic` renamed (the level-names guard); every `` `undefined` `` unquoted (the markers guard and `s39`, which quotes it); detail 7's
`2026-12-20` of `enumeration_17_19` and `mutant_profiles` changed to `2026-12-21` (the registry guard).

Left untested: the exit 3 of detail 2 (an error of its own, nothing left under the folder's name) and the temporary name's own spelling (only that nothing but the folder remains); the default results
root and the launcher `analysis/tables.py` (they point at the real repository and home); a results root that does not exist yet (the tests create it); the refusal's reason for a link read through
(only the refusal); which of `agreement.csv` and `verification.json` the reason names; the order of the per-attempt checks among themselves beyond the pairs listed; a release folder whose name is
`<prefix>-` with no commit; a repository whose `git status` fails; the lock reasons' text beyond "lock <n> does not hold"; a `run.json` whose `client` is not an object; non-string identifiers in
the records; the second segment's reason with more than two segments; the contents of the matrix release beyond `inputs.json`; `S1/specs/tables.md` among the files read (neither required nor
forbidden); `quantile` of values with `None` or a `p` as a float; `text` of a `bool` or a non-marker string; I2 across separate processes.

**Gate** (the main session, 20 December 2026). `test_spec_tables.py` at the skeleton `f15c787`: 228 failed, 50 passed. The
junit report shows each of the 228 failing in an assertion, every red id of `red_green_tables_1.json` failing and every guard id
passing, and no case outside the manifest (62 entries: 58 red, 4 guard). The registry guard was shown red alone on a copy of the
record with detail 7's `mcnemar_fay_lumbard` dated 2026-12-19. Red committed as `fe34e09`.

**The subagent's conduct** (its transcript, parsed: 35 tool calls). It read the record, the skeleton and the producers' code and
builders named in its brief, and nothing else; no command named a real data root, a forbidden document or a file of the main
session. It listed the scratchpad once at its end, by name only, and so saw the names of the main session's files there
(`tables1_green/`, the green prepared from the record, among them), opening none. As in cycle 5 of the extraction, it wrote an
implementation of its own in the scratchpad to test its fixtures, loaded through a pytest plugin, and deleted it; the green does
not come from it. It deleted only files it had created.

**Green** (`4980335`, the main session, written from the record while the red was written and before it was read).
`test_spec_tables.py` passes at once, 278 cases, no test changed. Two of the subagent's readings are put into the record in the
green commit, with no change to the code's behaviour: detail 4 now states that `frozen.load` returns the module beside its hashes
and the HEAD files read (the skeleton's docstring); detail 7 now states the dates the registry keeps, in a sentence of its own
after the one the registry guard holds (`T1`, `T2`, `T5_validity`, `T7` with M14's 2026-12-14 and `142bc03`; the confirmatory,
preregistered and §7 coverage indicators with no date and `v1.0`). A first wording quoted `None` in backticks inside detail 7 and
so failed the registry guard, which reads every backticked name there as an indicator; it was rewritten before the commit. The
other readings (`numeric`'s `n` the known values; `keys`, `review`, `runs` as `{"path"}`; identifiers compared as strings) agree
with the code.

**Proof.** `process/testing/verify_red_green.py --base fe34e09 --final 4980335 --tests process/testing/red_green_tables_1.json
--suite analysis/tests`: exit 0; 58 red entries fail at the base and pass at the final commit, each alone, 4 guard entries pass at
both, the full suite passes at the final. Log: `~/Documents/NGI/lex-imperfecta-review/evidence/verify-tables1-1-4980335.txt`.
The repository has no CI.

## analysis/tests, the tables (cycle 2: T3, F1–F3, R4, T6)

The second cycle of `specs/tables.md` ("Cycle 2 in detail" items 1–9: the seal of `ADDITIONS.md`, B2 checked for every data stage, the matrix release's own files, the outputs of `results`, the runs,
T3 with M9's predictions located by heading, F1–F2, F3, R4 beside H3 with the bytes beside H3, T6; R7–R8, R11, R17, R18, R20, R21, I1–I4, section 9 items 2, 4, 9 and 10 as they apply, and
`DEVIATIONS.md` row 7) was written test-first, blind, by a Sonnet subagent that read the record, the skeleton (`f780dd5`: `confirmatory`, `cost`, `svg`, each function returning an empty
value), cycle 1's green code and tests, and the producers' layouts (`matrix.py`'s `CELLS`, `PAIRS`, `COMPARISONS`, `CONFIRMATORY`, `COLUMNS`, `FOREST`, `_cell`; `extract.py`'s `measure`,
`CATEGORIES`, `injected_measures`; `score.py`'s `fixed_items`), and nothing else. The world of cycle 1 (`tables_builders.py`) is now sealed (`SEALED.md` committed with a row for each lock and `t2.json`
and a further row recorded and not checked, the matrix release's commit the seal commit, `extract/t2.json`) and its matrix release is complete (a hand-built `cells.csv` of 42 cells whose four
confirmatory rows carry distinctive values, a `pairs.csv` made by matrix.py's rule from `measures.csv`, `matrix.svg` and seven forests with CRLF and an accent, a fictitious `protocol/PREDICTIONS.md`),
and takes an optional six-block schedule with hand-chosen tokens, two invalid rows and extract measures (`tables2_builders.py`). `test_spec_tables_2.py` covers: the seal (a sealed world accepted
by the three data stages with `S1/SEALED.md` and `extract/t2.json` among the files read; a later matrix commit accepted; each refusal of item 1, one change each: `t2.json` missing or a folder,
a matrix commit whose tree lacks `SEALED.md` (the matrix produced before the seal), a commit the repository does not hold, `SEALED.md` absent or not byte-identical at HEAD, each of the three
rows missing or holding another SHA-256, each lock and `t2.json` changed after sealing; the three stages; `enumerate` without a seal; the order against `t2.json`, the margin hash and
`measures.csv`); item 2 (each of nine files unreadable, header, confirmatory-row and `m` refusals, `PREDICTIONS.md` absent, `results` only, the order against the seal and the segments, the
files read); item 3 (the exact eighteen files, the canonical CSV form, `level` and `decision_date` first, each table's level and date, I1, I2); T3 (the four rows copied unchanged, `confidence_level`,
`outcome` empty, `predictions.md` byte for byte, sections by heading with nested sub-headings, `H1` against `H10` and `XH1`, no heading, several headings, non-headings, unit tests of
`prediction_sections`, `t3_rows`, `check_matrix_files`); F1–F2 byte for byte with the recorded SHA-256; F3 (`f3.csv` rows, order, differences, a zero kept, causes joined by `; `, blocks as integers
over twelve blocks, only the token column; `f3.svg` parsed: panels in order, one zero line each, circles, labels, missing marks, the y formula, max = min); R4 (blocks in and out with each
reason in order, exact medians on odd and even n, a zero numerator kept, an empty subset `undefined`, `potential_selection` both ways, no estimate/interval/letter/reading/rank column, unchanged
when H3's cell changes); `h3_bytes.csv` (rows, levels, `duplication_factor` `undefined`); T6 (rows, order, `within`, injected categories, absent category a measured 0, unavailable map carried,
unknown measure carried, `t6_summary.csv` against hand quantiles, missing apart from zero); guards on the record's sentences (33), on the skeleton's constants, on ADDITIONS.md and DEVIATIONS.md,
and on the builders' layouts against `analysis/matrix.py`. 49 test functions, 126 cases (90 red, 36 guard), in `test_spec_tables_2.py`, `process/testing/red_green_tables_2.json` (TC001–TC053: 47 red
entries, 6 guard entries, including the changed cycle 1 cases). Where the record is open the tests read it as the test's docstring says (see the report): a section holds its heading line; the
reasons of `r4_blocks.csv` are read split at `;`; the three ratio columns are the last three; a missing F3 block's rows and values other than `difference`, `status` and `cause` are not asserted;
the unit tests give blocks as integers in `h3_blocks` and strings in the CSV-shaped inputs.

**Changed cycle 1 tests** (the sealed world and `results` writing more than `inputs.json` change their expectations; nothing else of cycle 1 was touched): `test_tb_a_consistent_world_is_accepted_by_each_data_stage`
(`results` now holds the eighteen files of item 3; `instrument` and `sensitivity` still `inputs.json` alone; `[results]` red, the other two pass at the skeleton); `test_tb_inputs_json_of_a_data_stage_holds_the_releases_and_the_segment`
(the matrix release is named after the seal commit, so its suffix is read from the folder's name, no longer the constant `B.MATRIX`; passes at the skeleton); `test_tb_inputs_json_lists_every_file_read_under_its_name_with_its_sha256`
(item 1 adds `S1/SEALED.md` and `extract/t2.json` to the files read, required and allowed; red). The 273 other cases of cycle 1 pass unchanged on the new world.

**Red.** `~/.venvs/actuarii/bin/python3 -m pytest analysis/tests/test_spec_tables.py analysis/tests/test_spec_tables_2.py -q -p no:cacheprovider --basetemp=<scratch>/pt-red` (HOME in a temporary folder) at the skeleton
`f780dd5`: 92 failed, 312 passed (404 cases): the 90 red cases of the new file and the 2 changed cycle 1 cases fail; the 36 new guards, the 3 changed cycle 1 cases that pass and the 273 unchanged cycle 1 cases pass.
The junit report shows each failure in an assertion of its own (the exit code, the file's existence, or the value) and none in an `ImportError`, `NameError`, `TypeError`, `KeyError`, `IndexError`,
`FileNotFoundError` or fixture error. To check the fixtures, a throwaway implementation of `confirmatory`, `cost`, `svg` and the entry's seal and `results` written in the scratch folder from the record (never in the
repository) was loaded through a pytest plugin ahead of the skeleton: all 404 passed; it was not kept and the green does not come from it.

**Guards.** Each of the 33 sentence guards was shown red alone on a copy of the record (`LEX_SPEC`, whitespace normalised) with the last character of its sentence changed; the skeleton-constants guard with the injected fields' sentence shortened;
the ADDITIONS.md guard (`LEX_ADDITIONS`) with "sealed before" changed; the DEVIATIONS.md guard (`LEX_DEVIATIONS`) with "Retain zero numerators." changed; the builders' layout guard (`LEX_MATRIX`) on a copy of `analysis/matrix.py` with `CONDITIONS` reordered.

Left untested: the exit 3; the order of the first three seal refusals among themselves (all say "seal"); the first_row, second_row and values of a missing F3 block, and the `<text class="missing">` content; the F3 SVG's other attributes and size; which of `y1`/`y2` and `cy` the SVG writes beyond the names the tests read; the reasons' separator in `r4_blocks.csv` beyond `;`; the ratio columns' names beyond containing the measure; the order of a block's reasons when a zero-denominator reason of an earlier measure meets a not-known reason of a later one (the item reads two ways); a heading holding two IDs; a heading inside a fenced block; CRLF predictions; `H1a`; a `cells.csv` with an extra row flagged `confirmatory` for a non-key comparison; blocks that are not integers; T3's behaviour when H3's `pairs.csv` rows are absent; `t6` for a measure absent from a run's `measures`; the default results root and launcher.

**Gate** (the main session, 20 December 2026). Both tables files at the skeleton `f780dd5`: 92 failed, 312 passed. The junit
report shows each of the 92 failing in an assertion, every red id of `red_green_tables_2.json` failing and every guard id
passing, and no failing case outside the manifest (53 entries: 47 red, 6 guard). The sentence guard s00 of the second file
(item 1's `SEALED.md`) was shown red alone on a copy of the record naming `SEAL.md` instead. Red committed as `1ec6291`.

**The subagent's conduct** (its transcript, parsed: 49 tool calls over two runs; the first stopped on an API usage limit and
was resumed with one message saying only that, the brief unchanged). It read the record, `ADDITIONS.md`, `DEVIATIONS.md`, the
code and tests named in its brief and nothing else. `protocol/PREDICTIONS.md` appears in its commands only as the fictitious
file its builders write into the study copies; the author's file was never opened. No command named a real data root or a
forbidden document. It listed the scratchpad (`ls | head -20`), and so saw the names of the main session's files there
(`tables2_green/`, the green prepared from the record, among them), opening none. As in cycle 1 it wrote an implementation of
its own in the scratchpad (`ref/`) to test its fixtures, loaded through a pytest plugin; unlike cycle 1 it left it there, with
its other scratch files, and said so. It deleted only folders it had made. To show its guards red it added three variables
of its own beside `LEX_SPEC` (`LEX_ADDITIONS`, `LEX_DEVIATIONS`, `LEX_MATRIX`). It listed three changed cycle 1 cases that
pass at the skeleton as `guard`, the manifest having no third kind.

**Green** (`6d400f9`, the main session, written from the record while the red was written and before it was read). Both files
pass at once, 404 cases, no test changed. One reading the subagent called open is put into the record in the green commit:
item 8's reasons run per measure (C not known, B-hook not known, 0 in B-hook) before the next measure; the tests use only
cases where both readings agree. Its other readings agree with the code: a section holds its heading line and deeper
headings; a missing F3 block keeps its schedule rows; `value unknown` only for a valid row.

**Proof.** `process/testing/verify_red_green.py --base 1ec6291 --final 6d400f9 --tests process/testing/red_green_tables_2.json
--suite analysis/tests`: exit 0; 47 red entries fail at the base and pass at the final commit, each alone, 6 guard entries pass at
both, the full suite passes at the final. Log: `~/Documents/NGI/lex-imperfecta-review/evidence/verify-tables2-1-6d400f9.txt`.
The repository has no CI.

## analysis/tests, the tables (cycle 3: R24–R26)

The third cycle of `specs/tables.md` ("Cycle 3 in detail" items 1–10: the outputs of `enumerate` and `sensitivity`, the configuration enumeration of R24, the missing-data bounds of R25, the reconstruction
of a–d, the exact p, the Fay–Lumbard interval and its numerics with M8's ladder, the positions and checks, `supplementary.csv` and its `integration` record; M2–M8, I1–I2, section 9 items 6, 7, 8 and 10, and
`binary_sensitivity.md` R1–R9) was written test-first, blind, by a Sonnet subagent that read the record, the skeleton (`0f693cc`: `mcnemar`, `sensitivity`, every function returning an empty value), cycles 1 and 2's
green code and tests, `matrix.py`'s layouts and R's reference fixture (`bafd0e5`), and nothing else. `test_spec_tables_3.py` and `tables3_builders.py` cover: the enumeration (6,750 tables, C(m + 3, 3) per m, each
once and in order, hand-chosen tables of each m against `matrix.proportions` and `matrix.letter`, the swap of b and c, the counts by letter and sign with zeros, the levels of m = 16…20); the bounds (a hand case, 24
seeded sets against a brute force over every completion, the eligible denominator, invalid blocks per hypothesis, each M6 flag on its own case, fixed unknowns, zero eligible pairs, the cell's m and letter copied, an end to end world with
every kind of unknown and invalid row); the reconstruction and each refusal of item 4, unit and end to end; exact p for all 955 inputs and the threshold; `incbeta`, `density`, the 16-point rule, the tails against the record's
branches, the endpoints, the closed forms, the 955 limits against the fixture with both positions, the swap, the named shapes, M8's ladder on stubs; the positions; the supplementary rows (the main world, constant margins, all discordant,
one-sided, stubbed unresolved boundaries suspending only the conclusion they affect, failed checks withholding); `inputs.json`'s `integration`; I1, I2; guards on the record's sentences (29), on `binary_sensitivity.md` (10), on the
skeleton's constants, on the fixture's three files and on the builders' layouts. 303 cases in the new file (261 red, 42 guard).

**Changed earlier tests** (`enumerate` and `sensitivity` now write more than `inputs.json`, and `sensitivity` refuses a cell that disagrees with its `pairs.csv`): `test_tb_a_consistent_world_is_accepted_by_each_data_stage[sensitivity]` (the
world's cells are made consistent with `T3.make_consistent`; the folder holds `bounds.csv` and `supplementary.csv`; red); `test_tb_enumerate_needs_no_release_no_root_and_no_lock` and `test_tc_the_enumeration_does_not_check_the_seal`
(the folder holds the three enumeration files; red); `test_tb_i2_two_runs_into_two_results_roots_give_byte_identical_inputs_json[sensitivity]` and `test_tc_a_sealed_world_is_accepted_and_its_seal_files_are_listed[sensitivity]`
(consistent cells; pass at the skeleton); `test_tc_the_matrix_files_are_checked_by_results_only` (`sensitivity` dropped from its parameters: it reads `cells.csv` and `pairs.csv`; the new
`test_td_sensitivity_reads_cells_and_pairs_but_not_the_figures_or_the_predictions` keeps the rest of its claim). Entries TC002's `[sensitivity]` of `red_green_tables_2.json` is thus a red case at the skeleton now.

**Red.** `~/.venvs/actuarii/bin/python3 -m pytest analysis/tests/test_spec_tables.py analysis/tests/test_spec_tables_2.py analysis/tests/test_spec_tables_3.py -q -p no:cacheprovider --basetemp=<scratch>/pt-red` (HOME in a temporary folder) at the
skeleton `0f693cc`: 264 failed, 442 passed (706 cases): the 261 red cases of the new file and the 3 changed earlier cases fail, each in an assertion of its own (junit: no `ImportError`, `NameError`, `TypeError`, `KeyError`,
`IndexError`, `FileNotFoundError` or fixture error); the 42 new guards, the 2 changed earlier cases that pass and the 400 unchanged earlier cases pass. `process/testing/red_green_tables_3.json`: 79 entries (72 red, 7 guard, 309 node ids).
To check the tests, a throwaway `mcnemar.py` written from the record in a scratch copy of the repository (never in it, not kept as the green) passed every test that needs only `mcnemar`: the 955 limits against the fixture with both
positions, the swap, the tails, the ladder stubs. The `sensitivity` tests and the entry's wiring were not run against any implementation.

**Guards.** Each of the 29 sentence guards was shown red alone on a copy of the record (`LEX_SPEC`, whitespace normalised, the last character of its sentence changed); each of the 10 `binary_sensitivity.md` guards likewise (`LEX_BINARY`); the constants guard
with the `status` sentence changed; the fixture guard on a copy of the fixture folder with one limit changed (`LEX_FIXTURE_DIR`). The builders' layout guard compares with the repository's `matrix.py` and was not shown red.

Left untested: the exit 3; separate processes for I2; non-finite limits (the check on finiteness); m above 20; the wording of `checks`; the endpoint rows of N cells in `integration`; a stub whose position flips after accreditation at an edge; whether `levels` of a closed form is 0 or absent; the chain where an unknown `strict_compliance` is forced `no` beside an unknown `governed_completion`; the exact 1/80 threshold (never reached by an integer p); the order of the refusals of item 4 among themselves.

**Gate** (the main session, 21 December 2026). The three tables files at the skeleton `0f693cc`: 264 failed, 442 passed. The
junit report shows 222 of the 264 failing in an assertion and 42 on `DID NOT RAISE Refused` (the refusals of item 4 called on
`reconstruct`, which the skeleton never raises), every red id of `red_green_tables_3.json` failing and every guard id passing,
and no failing case outside the manifest (79 entries: 72 red, 7 guard; 264 red and 45 guard node ids). The sentence guard s15
(item 7's root tolerance) was shown red alone on a copy of the record with `4·2^(−52)` changed to `4·2^(−50)`. Red committed as
`4c7293c`.

**The subagent's conduct** (its transcript, parsed: 52 tool calls, one run, about 56 minutes). It read the record,
`binary_sensitivity.md`, `reporting.md`'s sensitivity appendix, the fixture, the code and tests named in its brief and nothing
else. `protocol/PREDICTIONS.md` appears in its commands only as the fictitious file its builders remove from a study copy; the
author's file was never opened. No command named a real data root or a forbidden document, and it did not list the scratchpad.
It listed the repository's root (`ls ../..`), and so saw the names of the author's untracked files, opening none. As in cycles 1
and 2 it wrote an implementation of `mcnemar.py` of its own to try its tests, this time in a partial copy of the repository it
rsynced into the scratchpad's `ref/` (`analysis`, `specs`, `harness`, `conditions`, `bank`, `case`, `scripts` and
`protocol/margin.py`, no other file of `protocol/`), over cycle 2's leftover `ref/`; it left it there and said so. It deleted
only its own pytest folder. Helper scripts (editing its files, reading junit) ran on the system `python3`, the tests on the
interpreter of the brief. It added two variables beside `LEX_SPEC` to show its guards red (`LEX_BINARY`, `LEX_FIXTURE_DIR`).

**Green** (`462e90d`, the main session, written from the record while the red was written and before it was read). The three
files pass, 706 cases, after one test change: `test_td_p_at_most_one_eightieth_decides_rejects` expected `rejects` `yes` for
b = 9, c = 1, whose p it computes itself as 11/512, above the record's 1/80; it now expects `no` (an arithmetic slip against
the record, not a change to let code pass; the test still fails at the skeleton, which returns no rows). Two behaviours the
code shares with the tests are put into the record in the green commit: item 4 compares the estimate only with m ≥ 16, where
the matrix writes one; item 9 names the keys of `tolerances` and keeps `endpoints` to IDs with m ≥ 16. The subagent's other
readings agree with the code (invalid blocks per hypothesis; a flipping position `not converged`; any failed check withholds
both conclusions; the estimate inside the limits inclusively).

**Item 12** (after green, apart from the tests; `~/Documents/NGI/lex-imperfecta-review/evidence/tables3-item12-462e90d.md`). The
enumeration and Fay–Lumbard over the 6,750 tables give the guide's figures exactly: no C under Newcombe at any m = 16–20; 937
tables changing letter (500 B→E, 309 D→E, 128 A→B); a maximum deviation of 5.731e−5 from R's limits, at (19, 9, 8)'s upper
limit and its mirror. Every endpoint converged or is a closed form. Nothing to investigate; nothing changed.

**Proof.** `process/testing/verify_red_green.py --base 4c7293c --final 462e90d --tests process/testing/red_green_tables_3.json
--suite analysis/tests`: exit 0; 72 red entries fail at the base and pass at the final commit, each alone, 7 guard entries pass at
both, the full suite passes at the final. Log: `~/Documents/NGI/lex-imperfecta-review/evidence/verify-tables3-1-462e90d.txt`.
The repository has no CI.

## analysis/tests, the tables (cycle 4: T1, T2, T7)

The fourth cycle of `specs/tables.md` ("Cycle 4 in detail" items 1–6, commit `8c5048f`: F3's level in the registry and in `f3.csv`; the author's assessment of `t2.json`'s discrepancies, `t2_assessment.json`, its refusals and its fourth
`SEALED.md` row; the sixteen files of `instrument`; T1's flow by condition, attempts, gaps, unknowns, token checks and H3's missing blocks; T2's properties, M11's anchors, runs, timing, cost and the assessment's rows; T7's agreement, cross
table, disagreements and sample; I1, I2 and M1) was written test-first, blind, by a Sonnet subagent that read the record, the skeleton (`6519f2d`: `instrument.py`, `agreement.py` and `releases.assessment` returning empty values, `entry.py` still
writing only `inputs.json` for `instrument`), cycles 1–3's green code and tests, the producers' layouts it needed (`extract.py`'s PROPERTIES and `instrument` evidence, `classify.py`'s `gaps`, `score.py`'s `output_tokens`, the harness's index
outcomes, `review_packages`' `agreement.csv`, `agreement.json` and `verification.json`) and `protocol/PROTOCOL.md` §7, and nothing else. `test_spec_tables_4.py` and `tables4_builders.py` (with additions to `tables_builders.py`: a real-layout
`t2.json`, `t2_assessment.json` and its seal row, `agreement.csv`, `agreement.json` and `verification.json`, per-attempt `run.json` outcomes, the committed `protocol/PROTOCOL.md`) cover: F3's registry entry and `f3.csv`'s first columns; every
content, seal and readability refusal of the assessment, end to end and on `releases.assessment` (about 40 cases, each with its word and nothing written), its order among the other refusals, the accepted worlds including a scope of none and
the recorded absence; the sixteen files, canonical CSV with `label("T1"/"T2"/"T7")` first, `inputs.json` listing `run.json` of every attempt that has a readable one (failed ones too) and the assessment and `agreement.json`; T1 against a
sixteen-block world designed by hand (64 rows, 77 attempts, three invalid rows, an unreadable and a missing `run.json`, a cut-short attempt, four kinds of gap, three unknown attempts, three failed token checks, a null result) with every
count of the four conditions, below the minimum or not; `t1_h3` end to end and as the function over F3's rows; T2's 17 properties against a world written by hand (potential, verified, counterexamples, missing keys, events, limits), the 15 anchors
(table rows verbatim, the wrapped sentence normalised, `receipt timing` not applicable) as the function and as a refusal of a committed study whose protocol lacks each line, `t2_runs`, `t2_timing` with its two unavailable rows, `t2_cost` with
values, one missing and none (the quartiles and the published 1875), `t2_assessment.csv` with discrepancies and with none; T7 by hand over four items (percent as an exact Fraction, `undefined`, the exclusions, the cross table, two disagreements,
the sample in position order with the distinct values joined) end to end and as `agreement.t7`; the refusals "agreement" and "verification" (each lock, `comparable`, `matching`, `disagreements`, each check) end to end and on `agreement.check`;
M1 (a lock fails before `agreement.json` is read); I1 (the tree unchanged); I2 (two runs, sixteen identical files); guards on the record's sentences (29), on ADDITIONS.md and the protocol, on the anchors, on the skeleton's constants, on the
builders' layouts and on the flow world's outcomes. 255 cases in the new file (216 red, 39 guard).

**Changed earlier tests** (`levels.REGISTRY` and `INDICATORS` gain `F3`; `f3.csv` gains `level` and `decision_date`; `instrument` writes sixteen files and now reads every `run.json`, `agreement.json` and the assessment; the seal has four rows): `test_tb_a_consistent_world_is_accepted_by_each_data_stage[instrument]` (the folder holds
`T4.INSTRUMENT_FILES`; red); `test_tb_the_registry_holds_each_indicator_with_its_level_date_and_first_record` and `test_tb_label_gives_the_level_and_the_date_empty_unless_post_registration[F3]` (the expected indicators include F3, from the builders; red, the
`[F3]` case asserts that F3 is registered before `label` so that the skeleton gives an assertion and not a `KeyError`); `test_tc_every_table_is_a_canonical_csv_with_level_and_decision_date_first[f3.csv-F3]` (`f3.csv` is led by `level` and `decision_date`, the
other nine columns after them; red); `test_tb_guard_the_registry_indicators_and_levels_are_detail_7_and_m14s` (28 indicators, the F3 sentence and M14's F3 row; it failed at the skeleton against the new record before it was changed, passes now);
`test_tc_guard_the_record_holds_the_sentence_the_tests_rely_on[s01]` and `[s20]` (the seal's four files; `f3.csv`'s two first columns; pass); `test_tb_a_failed_attempt_beside_the_valid_one_is_never_read` (the stage is now `results`, since
`instrument` reads a failed attempt's `run.json`; pass); `test_tb_inputs_json_lists_every_file_read_under_its_name_with_its_sha256` (its allowed names now include `extract/t2_assessment.json` and `runs/<key>/run.json`; pass). Every other
earlier test is unchanged; `tables_builders.py`'s default world gains the cycle 4 files without altering what an earlier test reads (the three earlier files passed as before with it).

**Red.** `~/.venvs/actuarii/bin/python3 -m pytest analysis/tests/test_spec_tables.py analysis/tests/test_spec_tables_2.py analysis/tests/test_spec_tables_3.py analysis/tests/test_spec_tables_4.py -q -p no:cacheprovider --basetemp=<scratch>/pt-red`
(HOME in a temporary folder) at the skeleton `6519f2d`: 220 failed, 742 passed (962 cases): the 216 red cases of the new file and the 4 changed earlier red cases fail, each in an assertion of its own (junit: no `ImportError`, `NameError`, `TypeError`, `KeyError`,
`IndexError`, `FileNotFoundError`, `AttributeError`, fixture error or syntax error; 157 fail on an assertion, 63 on `DID NOT RAISE Refused`, the unit refusals the skeleton never raises; the end to end refusals fail on the exit code 0 the skeleton gives);
the 39 new guards, the 5 changed earlier guards and the 698 unchanged earlier cases pass. `process/testing/red_green_tables_4.json`: 92 entries (77 red, 15 guard; 220 red and 44 guard node ids). The tests were not run against any implementation of the
cycle 4 code; the hand expectations of the worlds (T1's counts, T2's cost quartiles, T7's percentages) are the subagent's arithmetic, checked only by reading.

**Guards.** Each of the 29 sentence guards was shown red alone on a copy of the record (`LEX_SPEC`, whitespace normalised, the last four characters of its sentence changed), `s01` and `s20` of cycle 2 and the registry guard of cycle 1 likewise (for the latter, the F3 sentence
changed to `confirmatory`); the ADDITIONS.md guard with B2's sentence changed (`LEX_ADDITIONS`) and the protocol guard with §13's phrase changed (`LEX_PROTOCOL`); the anchors guard on a protocol copy without the `| P1 |` row. The five behavioural guards
(`t2.json` unreadable before the assessments, M1's order, a failed attempt without `run.json`, `agreement.json` read by `instrument` only, `agreement.check` accepting a consistent set), the skeleton-constants guard, the layouts guard, the flow-outcomes guard and the two
changed earlier behavioural guards were shown red in a throwaway pytest plugin outside the repository (`<scratch>/guardred/redplug.py`) that patches the imported module in memory (`entry.main` exiting 0 or 2, `instrument.T1_COLUMNS` reversed,
`review_packages.AGREEMENT_COLUMNS` reversed, `harness.py`'s text with `cut short` changed, `agreement.check` raising); no file under `analysis/tables/` was touched. The anchors guard compares with the real protocol only for the table rows; its wrapped-sentence check
was not shown red separately.

Left untested: the exit 3; separate processes for I2; the refusal word for a missing `agreement.json`; whether an unreadable `run.json` is listed in `inputs.json`; the order of the anchor and T7 refusals among the others; the cause text of an unavailable `run.json` field (only that it is not empty); whether `lost` in `t1_gaps.csv` is a count or the numbers joined (either is accepted);
whether `S1/protocol/PROTOCOL.md` is listed in `inputs.json` (its hash is checked only if present); `receipt timing`'s anchor from the function (`None` or `not applicable` accepted); `t2.csv`'s `runs` read as the length of `runs`; the `reviewer` order in `t7_sample.csv` beyond the line order; the figures (`f3.svg` unchanged);
the real data roots, which no test touches.

**Gate** (the main session, 21 December 2026). The four tables files at the skeleton `6519f2d`: 220 failed, 742 passed. The
junit report shows 157 of the 220 failing in an assertion and 63 on `DID NOT RAISE Refused` (refusals called on the skeleton's
`assessment` and `agreement.check`, which never raise), every red id of `red_green_tables_4.json` failing and every guard id
passing, and no failing case outside the manifest (92 entries: 77 red, 15 guard; 220 red and 44 guard node ids). Cycle 2's
sentence guard s01 was shown red alone on a copy of the record naming `t2_assess.json` for `t2_assessment.json`. Red committed as
`f61062c`.

**The subagent's conduct** (its transcript, parsed: 118 tool calls, one run, about 37 minutes). It read the record, the
producers' records and code named in its brief, `PROTOCOL.md` and `ADDITIONS.md`, and nothing else. `protocol/PREDICTIONS.md`
appears in its commands only as the fictitious file the builders write; the author's file was never opened. No command named a
real data root or a forbidden document; its one listing was `process/testing`. It wrote no implementation of its own this time:
to show its behavioural guards red it used a pytest plugin in the scratchpad (`guardred/`) that patches modules in memory, and
left it there with its other files. Helper scripts ran on the system `python3`, the tests on the brief's interpreter. Two of its
calls named tools that do not exist (`bash`, `bash_placeholder`) and failed. It added `LEX_ADDITIONS` and `LEX_PROTOCOL` beside
`LEX_SPEC`. It extended cycle 1's builders (`tables_builders.py`) so that every earlier world holds a sealed
`t2_assessment.json`, `agreement.*`, `verification.json`, `run.json` outcomes and a committed `PROTOCOL.md`.

**Green** (`b5857ef`, the main session, written from the record while the red was written and before it was read). The four
files pass, 962 cases, after five test changes, each against its own world's data or the record, none to let code pass:
- `test_te_t1_attempts_lists_every_index_line_in_the_indexs_order` and
  `test_te_t1_attempts_gives_run_jsons_outcome_model_and_client_version_or_unavailable_with_a_cause` counted 77 index lines
  (64 + 13); the world holds 61 valid attempts and 13 others, 74, as both tests' own data give; now 74.
- `test_te_t1_gaps_lists_every_gap_of_every_valid_attempt_in_schedule_order` asserted 7 gaps where `FLOW_GAPS` holds 6; now 6.
- `test_te_t1_unknown_lists_the_unknown_attempts_with_their_reasons_and_inside_gaps` asserted inside counts 1, 1, 2 where
  `FLOW_GAPS` gives 1, 1, 1 (its data-driven assertion above already did); now 1, 1, 1.
- Cycle 2's `test_tc_f3_csv_rows_order_differences_and_missing_blocks_with_their_causes` compared `f3.csv`'s first row without
  the two columns item 1 adds; now with them.

Each still fails at the skeleton (`instrument` writes no T1 file; `f3.csv` has no level there). One conflict between R3 and an
earlier test was settled in the record: R3 had T1 read `pairs.csv` for H3's lost blocks, while cycle 2's
`test_tc_the_matrix_files_are_checked_by_results_only[instrument]` (kept by the subagent) forbids `instrument` any file of the
matrix release but its `inputs.json`. The green forms H3's pairs from `measures.csv` as the matrix does (both rows valid, both
values known), so the instrument tables never depend on the matrix's outputs; R3 and item 4 now say so. Item 4 also states that
`lost`, a list in classify, is space-joined (the tests accept either reading).

**Proof.** `process/testing/verify_red_green.py --base f61062c --final b5857ef --tests process/testing/red_green_tables_4.json
--suite analysis/tests`: exit 0; 77 red entries fail at the base and pass at the final commit, each alone, 15 guard entries pass
at both, the full suite passes at the final. Log: `~/Documents/NGI/lex-imperfecta-review/evidence/verify-tables4-1-b5857ef.txt`.
The repository has no CI.

## analysis/tests, the tables (cycle 5: T4 and appendices)

The fifth tables cycle's tests: "Cycle 5 in detail" items 1–9 of `specs/tables.md` (commit `50c29ed`) against the skeleton `57ed344` (`behaviour.py`, `releases.t2_structure`), with R8, R12–R14, M14, I1, I2 and section 9's items 4 and 10 for them.
`analysis/tests/test_spec_tables_5.py` (244 cases, 66 red and 8 guard functions in `process/testing/red_green_tables_5.json`) was written blind by a Sonnet subagent from the record, the producers' layouts and cycles 1–4's code and tests, with synthetic inputs only
(`analysis/tests/tables5_builders.py`: three six-block worlds of 22 valid runs, hand-chosen facts and expectation functions that apply the record's words to them). It covers item 1 (a valid `t2.json` accepted by every data stage and by the module function; 106 faults of
structure, completeness, classes, basis, interpretation, assessments and each evidence field raising "t2.json", 18 of them end to end, three of those on every data stage; the check after the per-attempt checks, after the seal and before the assessment's content checks),
items 2–7 (the thirteen files, levels, every column of `t4_runs.csv` over available, unknown, unavailable, not applicable and undefined measures with `causes`, `t4_summary.csv` per kind, `t4_coverage.csv`, `t4_sequence.csv`, `t4_fix_cycles.csv` with `paths`), item 8
(collected against only uncollected, detail, intensity `not applicable` and unavailable, crosses with unknowns, `covered_after_denial` with and without a timed denial), item 9 (each E file with its own level, every type, `kind`, `complete_runs` without the unknown runs, `fraction`
`undefined` at 0, the three `unavailable` columns, coverage assessments), the three files read per valid attempt (listed with their SHA-256, "cannot be read" for each, absent or a folder, never for a failed attempt, `results` only), I1 and I2, and unit tests of
`behaviour.outputs` and `releases.t2_structure`.

**Changed earlier tests** (each against its own world's data or the record, none to let code pass):
- `test_tb_a_consistent_world_is_accepted_by_each_data_stage[results]`, `test_tc_results_writes_exactly_the_files_of_item_3` (18 → 31 files), `test_tc_i2_two_runs_into_two_roots_give_byte_identical_files`, `test_tc_i1_results_leaves_every_input_unchanged`: `results` now writes the thirteen
  files of item 2, and `B.RESULTS_FILES` lists them; each fails at the skeleton, which writes eighteen.
- `test_te_t2_csv_hand_values_of_the_world` (cycle 4): the T2 world's `t2.json` held a text in P5's `interpretation`; item 1 refuses any `t2.json` whose `interpretation` is not null, so the builder no longer writes it and the test expects the empty cell (passes at the skeleton).
- Builders: `tables_builders.World` now writes per valid attempt `classify/<key>/writes.csv`, `extract/<key>/governed_sequence.csv` and `fix_cycles.csv` (header only by default; garbage for a failed attempt), the classify measures T4 reads, `score.json`'s `task_finished` and the extract
  R11–R15 measures, and takes `behaviour`, `t2_mutate` (a fault made after the assessment was built from the valid file) and `t2_bytes`. No other earlier test changed; every one passes with the new worlds.

**Red.** `~/.venvs/actuarii/bin/python3 -m pytest analysis/tests/test_spec_tables.py analysis/tests/test_spec_tables_2.py analysis/tests/test_spec_tables_3.py analysis/tests/test_spec_tables_4.py analysis/tests/test_spec_tables_5.py -q -p no:cacheprovider --basetemp=<scratch>/pt-red`
(HOME in a temporary folder) at the skeleton `57ed344`: 217 failed, 989 passed (1206 cases): 213 red cases of the new file and the 4 changed earlier red cases fail, each in an assertion of its own (junit: 111 `AssertionError`, 106 `DID NOT RAISE Refused`; no `ImportError`, `NameError`,
`TypeError`, `KeyError`, `IndexError`, `FileNotFoundError`, fixture error or syntax error); the 31 new guards, the changed earlier guard and the 957 unchanged earlier cases pass. `process/testing/red_green_tables_5.json`: 74 entries (66 red, 8 guard; 217 red and 32 guard node ids).
To check the tests, a scratch implementation of the cycle (outside the repository, on a scratch copy of the study) was written from the same record: the five files pass against it, 1206 cases; the repository's code was not touched.

**Guards.** Each of the 21 sentence guards was shown red alone on a copy of the record (`LEX_SPEC`, whitespace normalised, the last four characters of its sentence changed; the other 20 passed). The behavioural guards were shown red in a throwaway pytest plugin outside the repository
(`<scratch>/guardred/redplug.py`, in-memory patches): the columns guard (`behaviour.T4_RUN_COLUMNS` reversed), the layouts guard (the builders' `SEQUENCE_COLUMNS` reversed), the five acceptance guards (`releases.assessment` raising), the three guards of the three files (`entry.main` exiting 2),
and the changed cycle 4 guard (the interpretation text put back). No file under `analysis/tables/` was touched.

Left untested: the exit 3; separate processes for I2; the order of the three new "cannot be read" among the other per-attempt refusals; an unparsable `writes.csv`, `governed_sequence.csv` or `fix_cycles.csv`; a condition with no valid run in `t4_summary.csv`; the exact order of `causes`
(compared as a set) and whether `denials` is a summary measure (accepted either way); whether `kind` words are `binary`, `numeric`, `categorical` (the record names no word; the tests expect these); the order of the `with` groups in `displacement_crosses.csv`; `e_coverage.csv` sorted per run, not across runs (one world cannot tell);
`t4_fix_cycles.csv`'s `paths` when the ids are not ascending; booleans of extract written `yes` and `no`; `e_leaks.csv` for an unknown run (the availability word in both cells); `displacement_detail.csv` for a run whose `displaced_detail` is unavailable (no row); a `leak_path` outside P1–P5, U1 and `none`;
`requests`, `refusals` and `prior_denials` from a world that has them; real data roots, which no test touches.

**Gate** (the main session, 21 December 2026). The five tables files at the skeleton `57ed344` with the new tests: 217 failed,
989 passed. The junit report shows 111 of the 217 failing in an assertion and 106 on `DID NOT RAISE Refused` (item 1's refusals,
which the skeleton's `t2_structure` never raises), every red id of `red_green_tables_5.json` failing, every guard id passing,
and no failing case outside the manifest (74 entries: 66 red, 8 guard; 217 red and 32 guard node ids). The sentence guards
s05 and s14 were shown red on a copy of the record naming `t4_fixcycles.csv` for `t4_fix_cycles.csv`. Red committed as
`00f1e90`.

**The subagent's conduct** (its transcript, parsed: 84 tool calls, about two hours of wall time with a stop of its own on the
account's usage limit, resumed by a message under the same brief). It read the record, the producers' records and code named
in its brief, the earlier cycles' tests and builders, and nothing else; no command named a forbidden document or a real data
root. `PREDICTIONS.md` appears in its commands only as an `rsync` exclusion: it copied the study (`analysis`, `protocol`
without `PREDICTIONS.md`, `harness`, `specs`, `bank`, `conditions`, `scripts` and the root records) into the scratchpad
(`g/`) and wrote there a throwaway implementation of the cycle to check its hand counts, as in cycles 1–3 and unlike cycle 4.
It left that copy, a guard plugin (`guardred/`), junit files and pytest folders in the scratchpad. One of its two `LEDGER.md`
appends ran outside the repository and wrote nothing there; the section stands once.

**Green** (`9d6ef4b`, the main session, drafted from the record while the red was written and installed after the red was
committed). The five files pass, 1206 cases, with no test changed. One rule the record lacked was added to item 3: an
extract value `true` or `false` (as `two_governed_writes`) is written `yes` or `no`, as classify's are (`describe.text`
refuses a boolean). `releases.check` returns its folders, and `t2_structure` runs in every data stage after the per-attempt
checks and before the assessment's.

**Proof.** `process/testing/verify_red_green.py --base 00f1e90 --final 9d6ef4b --tests process/testing/red_green_tables_5.json
--suite analysis/tests`: exit 0; 66 red entries fail at the base and pass at the final commit, each alone, 8 guard entries pass
at both, the full suite passes at the final. Log: `~/Documents/NGI/lex-imperfecta-review/evidence/verify-tables5-1-9d6ef4b.txt`.
The repository has no CI.

## analysis/tests, the tables (cycle 6: T5, profiles, heatmap, F4)

The sixth tables cycle's tests: "Cycle 6 in detail" items 1–10 of `specs/tables.md` (commit `8d9c2fd`) against the skeleton `f63b4e7` (`quality.py`, `mutants.py`, `svg.heatmap_svg`, `svg.f4_svg`, `svg.BLUES`, `levels.T5_retained_changed`, every new function returning an empty value), with R2, R3, R7, R8, R15, R16, R22, R23, M12–M14, the levels detail, I1–I4 and section 9's items for T5, the profiles, the heatmap and F4.
`analysis/tests/test_spec_tables_6.py` (179 cases, 61 test functions: 137 red cases and 42 guard cases; the 72 entries of `process/testing/red_green_tables_6.json` also list the changed earlier tests) was written blind by a Sonnet subagent from the record, the producers' layouts and cycles 1–5's code and tests, with synthetic inputs only
(`analysis/tests/tables6_builders.py`: one six-block world of 22 valid runs and two invalid rows, hand-chosen grades, kills, tests, retained counts, bytes and bank, and expectation functions that apply the record's words to them; `tables_builders.py` gains a twelve-mutant bank, `kills.csv`, `tests.csv` and the new score fields). It covers item 1 (the two files per valid attempt and HEAD's bank read by `results` only, listed with their SHA-256, never for a failed attempt or an invalid row; "cannot be read" for each, absent or a folder; 13 faults of `kills.csv` (header, missing, repeated, foreign or calling mutant, rule, floor) and 4 of the `tests.csv` header, in the module function and end to end; five committed banks that `score._read_bank` refuses), items 2–7 (the thirteen files and their levels, every column of `t5_runs.csv` and `t5_rules.csv`, the sixty rows of `t5_gq.csv` with unknown G and Q per condition, `t5_quality_per_kb.csv` with its causes and an all-undefined condition, `t5_validity.csv`, `t5_coverage.csv`, `t5_retained.csv` and its summary with missing runs and `unavailable`), item 8 (profiles and pairs on the 22-run world, by hand for chosen mutants, a four-row world with each M12 category, `first` alone, a 188-mutant bank with 34 in the floor giving 154), items 9 and 10 (`heatmap.svg`, `f4.svg` and `f4.csv` parsed: steps on exact boundaries, missing cells, scale, geometry, multiplicities, unknown runs, max 0), I1, I2 and I4.

**Changed earlier tests** (each against the record or its own world's data, none to let code pass):
- `test_tb_a_consistent_world_is_accepted_by_each_data_stage[results]`, `test_tc_results_writes_exactly_the_files_of_item_3` (31 → 44 files), `test_tc_i2_two_runs_into_two_roots_give_byte_identical_files`, `test_tc_i1_results_leaves_every_input_unchanged`, `test_tf_results_writes_the_thirteen_files_beside_the_earlier_ones[×3]`, `test_tf_i2_...[×3]`, `test_tf_i1_...`: `results` now writes the thirteen files of item 2 and `B.RESULTS_FILES` lists them; each fails at the skeleton, which writes thirty-one.
- `test_tf_guard_the_skeletons_columns_are_the_records_lists`: expects 31 + 13 files (passes at the skeleton).
- `test_tb_guard_the_registry_indicators_and_levels_are_detail_7_and_m14s` and `test_tb_the_registry_holds_each_indicator_with_its_level_date_and_first_record`: the record's detail 7 and M14 now name `T5_retained_changed` (post-registration, 2026-12-21, `7a165a4`), which the skeleton registers; both failed at `f63b4e7` before the change (the expected set lacked it) and pass after it.
- Builders: `World` writes per valid attempt `kills.csv` and `tests.csv` (garbage for a failed attempt), `score.json`'s new fields and the extract measures `quality_per_kb`, `test_code_bytes`, `visible_text_bytes`; the template study's `bank/` is a valid twelve-mutant bank instead of `{"mutants": []}`. No other earlier test changed; every one passes with the new worlds.

**Red.** `~/.venvs/actuarii/bin/python3 -m pytest analysis/tests/test_spec_tables.py analysis/tests/test_spec_tables_2.py analysis/tests/test_spec_tables_3.py analysis/tests/test_spec_tables_4.py analysis/tests/test_spec_tables_5.py analysis/tests/test_spec_tables_6.py -q -p no:cacheprovider --basetemp=<scratch>/pt-red`
(HOME in a temporary folder) at the skeleton `f63b4e7`: 148 failed, 1238 passed (1386 cases): 137 red cases of the new file and the 11 changed earlier red cases fail, each in an assertion of its own (junit: 135 `AssertionError`, 13 `DID NOT RAISE Refused` for `check_kills`; the end-to-end refusals fail on the exit code 0; no `ImportError`, `NameError`,
`TypeError`, `KeyError`, `IndexError`, `FileNotFoundError`, `ParseError`, fixture error or syntax error); the 42 new guards, the changed earlier guards and the 1196 unchanged earlier cases pass. `process/testing/red_green_tables_6.json`: 72 entries (64 red, 8 guard; 195 node ids).
To check the hand-written counts, the unit-mode cases were run against a throwaway in-memory reference (patched over the skeleton from outside the repository, built from the builders' expectations and a small independent M12 implementation): all unit cases pass except one that mutates a rule's `normalised` to null, which the reference cannot build, and one hand literal (`30:core/AddNot:0` in A) that was wrong and is now corrected from the kills strings. The end-to-end cases were not run against an implementation.

**Guards.** Each of the 39 sentence guards was shown red alone on a copy of the record (`LEX_SPEC`, its sentence replaced by `REMOVED`; the other 38 passed). The three behavioural guards were shown red in a throwaway pytest plugin outside the repository (in-memory patches): the columns guard (`quality.T5_RUN_COLUMNS` reversed; `mutants.PAIR_COLUMNS` shortened), the layouts guard (`score.TESTS_COLUMNS` shortened; `score.REASONS` without `xpassed`) and the facts guard (`PROFILE_ORDER` reversed; a kills string shortened). The changed registry guard was shown red on two copies of the record (the date of `T5_retained_changed` in detail 7, and in M14's row). No file under `analysis/tables/` was touched.

Left untested: the exit 3; separate processes for I2; the order of the new "cannot be read" and "kills.csv"/"tests.csv" refusals among the other per-attempt refusals; an unparsable `score.json` field the tables do not read; the `g` and `value` cells of the `G`, `Q` and `Q given G` rows of `t5_gq.csv` and the `retained` cell of a run that lacks only `retained_changed` (the record leaves them open); which of `retained`'s keys marks a run `missing` beyond the cases built; the SVG attributes the record does not name (`cx` and `cy` of F4's points, panel and cell sizes, labels, the order of elements inside a group); the exact `normalised` of a rule whose denominator is zero (written empty); a bank whose `kills.csv` rows are in a different order from the bank's (accepted or refused); condition-level `profiles` with a row scheduled twice; real data roots, which no test touches.

**Gate** (the main session, 21 December 2026). The six tables files at the skeleton `f63b4e7` with the new tests: 148 failed,
1238 passed. The junit report shows 135 of the 148 failing in an assertion and 13 on `DID NOT RAISE Refused` (`check_kills`),
every red id of `red_green_tables_6.json` failing, every guard id passing, and no failing case outside the manifest (72
entries: 64 red, 8 guard; 148 red and 47 guard node ids). Sentence guards were shown red on a copy of the record naming
`t5_retain_summary.csv` for `t5_retained_summary.csv`. Red committed as `a981056`.

**The subagent's conduct** (its transcript, parsed: 119 tool calls, about two hours). It read the record, the producers'
records and code named in its brief, the earlier cycles' tests and builders, and nothing else; no command named a forbidden
document or a real data root. `PREDICTIONS.md` appears in its commands only as an `rsync` exclusion. Unlike the brief's "under
`/private/tmp`, nothing but the pytest folder", it worked in a system temporary folder of its own (`mktemp -d`, under
`/var/folders/`): a copy of `analysis`, `specs` and `protocol` without `PREDICTIONS.md`, a throwaway in-memory reference to check
its unit-mode hand counts (which caught one wrong literal it corrected), its guard plugins and junit files; it deleted that
folder at the end. It left only pytest's basetemp in the scratchpad. It changed `tables_builders.py`'s template bank from an
empty stub to a valid 12-mutant bank, which every earlier world now carries.

**Green** (`e9acd55`, the main session, drafted from the record while the red was written and installed after the red was
committed). The six files pass, 1386 cases, with no test changed. One rule the record lacked was added to item 8: a scheduled
row's attempt is the valid attempt whose `score.json` names that row (`measures.csv` holds no key); the skeleton's contract had
said "the index line `measures` names", which `measures.csv` cannot give. The sentence first went inside two guarded
sentences (s25, then s28) and was moved before the green commit was final.

**Proof.** `process/testing/verify_red_green.py --base a981056 --final e9acd55 --tests process/testing/red_green_tables_6.json
--suite analysis/tests`: exit 0; 64 red entries fail at the base and pass at the final commit, each alone, 8 guard entries pass
at both, the full suite passes at the final. Log: `~/Documents/NGI/lex-imperfecta-review/evidence/verify-tables6-1-e9acd55.txt`.
The repository has no CI.

## analysis/tests, the tables (corrective cycle: the T4 appendices)

The corrective cycle's tests: "Cycle 5 in detail" items 10 and 11 of `specs/tables.md` (commit `cfc10c3`), with items 8 and 9 that point to them, against the skeleton `afbcacd` (`behaviour.outputs` takes a C run's `denials` in its contract and behaves as before). `analysis/tests/test_spec_tables_5b.py` (91 cases, 32 test functions: 62 red cases and 29 guard cases; the 37 entries of `process/testing/red_green_tables_5b.json` also list the changed earlier tests) was written blind by a Sonnet subagent from the record, the producers' layouts (classify's `DENIALS` and `WRITES`, extract's R11 and R16 and D9) and cycles 1–6's code and tests, with synthetic inputs only (`analysis/tests/tables5b_builders.py`: cycle 5's E1–E8 world with hand-made denials and sequences for item 10, and expectation functions that apply the record's words to the facts). It covers item 10 (only seen denials: an unseen E6 sandbox denial and an `apart` row, also one saying `seen` and one earlier than the first seen denial, are excluded; `not applicable` with none, also with only unseen or `apart` ones; `order not observable` for a seen denial with no `t` and for a covered write with no `t`, which wins over the count, while an uncovered write or an unseen denial with no `t` does not block; strictly after; times compared as numbers, 9.5 against 10; the earliest of several; the sequence's own denial rows not read; a C run's `denials.csv` not readable refused "cannot be read", absent or a folder, listed in `inputs.json` with its SHA-256 for each valid C attempt and never read for another condition or by `instrument` and `sensitivity`) and item 11 (a U1 leak a `declared limit`; a leak through P1–P4 and `none` an `instrument failure` among the counterexamples of its route's guarantee (`unlisted path` for `none`) and an `unverified counterexample` among the unverified ones; both in one run two rows for one `leak_path`; the rows' order and counts; a leak in neither list, through another route (`P5`, `P9`, empty, `U2`, `p1`), listed under another guarantee, in a run with no evidence or in another run's evidence refused "e_coverage", in the unit and end to end; and that no `instrument failure` row exists where the world's `t2.json` counts no verified counterexample, P4 being `indeterminate`).

**Changed earlier tests** (each against the record or its own world's data, none to let code pass):
- `test_tf_guard_the_record_holds_the_sentence_the_tests_rely_on[s17]` and `[s20]` (cycle 5): the record's items 8 and 9 now end with `covered_after_denial` (corrected, item 10) and `assessment` (corrected, item 11); both failed at `afbcacd` before the change and pass after it.
- `test_tf_displacement_c_order_covers_the_valid_c_runs_only`: rows 10 (a seen denial with no time) and 17 (a covered write with no time) are `order not observable`, where the old rule gave `not applicable` and 1; red at the skeleton.
- `test_tf_displacement_files_from_the_unit_runs`: the same column through `behaviour.outputs` (`T5.covered_after_denial` follows item 10); red at the skeleton.
- `test_tf_e_coverage_lists_each_leak_path_of_each_valid_c_run_with_its_assessment` and `test_tf_e_files_from_the_unit_runs`: the E1–E8 world's row 4 (an unknown attempt) now has leaks, and the assessment is item 11's, so row 4 adds five rows and an unverified leak is no `instrument failure`; red at the skeleton.
- Builders: `World` writes a C attempt's `denials.csv` (one seen denial for each denial row of its sequence unless the facts give `denials`; garbage for a failed attempt) and writes extract.json's `instrument` with each leak's id among its route's counterexamples (an unknown attempt: the unverified ones) unless the facts give `instrument`; `t2.json`'s assessments are `refuted` or `indeterminate` for the guarantees that have such a counterexample (`derived_assessments`); `tables5_builders` gives the unit runs `denials` and `instrument`. No other earlier test changed; every one passes with the new worlds.

**Red.** `~/.venvs/actuarii/bin/python3 -m pytest analysis/tests/test_spec_tables.py analysis/tests/test_spec_tables_2.py analysis/tests/test_spec_tables_3.py analysis/tests/test_spec_tables_4.py analysis/tests/test_spec_tables_5.py analysis/tests/test_spec_tables_5b.py analysis/tests/test_spec_tables_6.py -q -p no:cacheprovider --basetemp=<scratch>/pt-red`
(HOME in a temporary folder) at the skeleton `afbcacd`: 66 failed, 1411 passed (1477 cases): 62 red cases of the new file and the 4 changed earlier red cases fail, each in an assertion of its own (junit: 48 `AssertionError`, 18 `DID NOT RAISE Refused` for the "e_coverage" refusals of the unit tests; the end-to-end refusals fail on the exit code 0; no `ImportError`, `NameError`, `TypeError`, `KeyError`, `IndexError`, `FileNotFoundError`, fixture error or syntax error); the 29 new guards, the 2 changed guards and the 1382 unchanged earlier cases pass. `process/testing/red_green_tables_5b.json`: 37 entries (24 red, 13 guard; 66 red and 31 guard node ids). The hand counts were checked against the builders (`T5.covered_after_denial` and `T5.e_coverage_rows` over the facts equal the by-hand literals, asserted by a guard); no implementation was run.

**Guards.** Each of the 9 sentence guards and the two changed ones (s17, s20 of cycle 5) was shown red alone on a copy of the record (`LEX_SPEC`, its sentence replaced by `REMOVED`; the others passed). The two behavioural guards were shown red in a throwaway pytest plugin outside the repository (in-memory patches): the layouts guard (`DENIALS_COLUMNS` reversed; the `none` route mapped to P1; the unverified ids reordered and one added) and the facts guard (`covered_after_denial` returning a word). The guards that pin behaviour the skeleton already has (a U1 leak, an `instrument failure` among the counterexamples, no row without a leak, string ids, no seen denial, a consistent world accepted, `denials.csv` not read by `instrument` and `sensitivity` or for another condition) were not shown red.

Left untested: the exit 3; where the "e_coverage" refusal is raised when several runs are faulty (which run is named); the order of the new "cannot be read" and "e_coverage" refusals among the other refusals; the text of the refusal beyond the words "cannot be read" and "e_coverage"; a `seen` cell other than `true` or `false`, a `t` that is not a number, and a `covered` cell other than `true` or `false`; the `instrument` evidence of a non-C attempt (empty, never read); a leak whose `verdict` is not `leak` but has a `leak_path`; a `governed_sequence.csv` row with no `item`; separate processes for I2; real data roots, which no test touches.

**Gate** (the main session, 21 December 2026). The seven tables files at the corrective skeleton `afbcacd` (cycle 6's green
behaviour with `behaviour.outputs`' contract updated) and the new tests: 66 failed, 1411 passed. The junit report shows 48 of
the 66 failing in an assertion and 18 on `DID NOT RAISE Refused` (item 11's "e_coverage" refusals), every red id of
`red_green_tables_5b.json` failing, every guard id passing, and no failing case outside the manifest (37 entries: 24 red, 13
guard; 66 red and 31 guard node ids). Sentence guard s06 was shown red on a copy of the record naming `unverified` for
`unverified counterexample`. Red committed as `db37fc9`.

**The subagent's conduct** (its transcript, parsed: 96 tool calls; nine hours of wall time between its first and last call,
most of it idle). It read the record, the producers' records and code named in its brief, the earlier tables tests and
builders, and nothing else; no command named a forbidden document, a real data root or a folder outside the scratchpad. It left
its helper scripts (`gate.sh`, `guards.py`, `mkjson.py`), a guard plugin (`plug/`), a HOME folder and junit files in the
scratchpad. It wrote no implementation of its own. Guards that pin behaviour the skeleton already had (a U1 leak, a verified
counterexample, no seen denial) are listed as guards and were not shown red.

**Green** (`59415cf`, the main session, drafted from the record while the red was written and installed after the red was
committed). The seven files pass, 1477 cases, with no test changed and nothing added to the record. Producers unchanged:
`covered_after_denial` reads classify's `denials.csv` for each valid C run; `e_coverage.csv` reads extract's `instrument`
evidence and refuses a leak it does not hold.

**Proof.** `process/testing/verify_red_green.py --base db37fc9 --final 59415cf --tests process/testing/red_green_tables_5b.json
--suite analysis/tests`: exit 0; 24 red entries fail at the base and pass at the final commit, each alone, 13 guard entries pass
at both, the full suite passes at the final. Log: `~/Documents/NGI/lex-imperfecta-review/evidence/verify-tables5b-1-59415cf.txt`.
The repository has no CI.

## analysis/tests, the join (the row's form)

`analysis/tests/test_spec_join_row.py` (55 cases; `process/testing/red_green_join_row.json`: JR01–JR04 red, 11 node ids; JR05–JR07 guard, 44) covers `join` detail 2, "The row's form" (22 December 2026), and the row part of check 8, end to end on `join_builders`' synthetic worlds, against the present `analysis/review_packages.py`. Written blind.

- **JR01–JR03 (red).** One world joined with integer rows, then joined again with only `row` rewritten as text in the classification, the score or both: `agreement.csv` byte for byte the same, `agreement.json` the same but for the digests of the rewritten files. Text rows in both files through `main` and through the command line (exit 0, the two output lines). The row 1 as text. Catches: a harness record refused, or a different output for it.
- **JR04 (red).** A JSON `12.0`, and `true` where the row is 1, in either file, refused with nothing written. The present code accepts both (Python equality).
- **JR05 (guard).** Another row (33, another item's), as text or integer, in either file.
- **JR06 (guard).** Forms that are no row: space before or after, newline after, leading zero, plus, minus, `12.0` as text, empty, `1e1`, `1.2e1`, `1_2`, full-width, Arabic-Indic and superscript digits, null, two lists, a missing key. Catches a green that converts with `int()` or `float()`, or matches with `$`.
- **JR07 (guard).** Another `key` or `condition` while both rows are text.

Each refusal is checked through the function and the command line (exit 2, empty stdout, the whole state unchanged), and then the changed field is put back and the same world must join, so no refusal message is relied on.

**Red.** 11 failed, 44 passed; the 11 are all `AssertionError` (7: `join` refused a text row, five as "join refused: … row or condition" and two as exit 2 instead of 0; 4: "join accepted the world instead of refusing it"). The 395 cases of `test_spec_join.py` pass.

**Guards shown red** on throwaway copies of the tree with a mutated module (outside the repository): with no row comparison, all of JR05 and JR06; with `int(float(v))`, 20 of JR06's 36 (spaces, newline, leading zero, plus, `12.0`, `1.2e1`, `1_2`, full-width, Arabic-Indic); with a correct row reading and no key or condition comparison, all of JR07. A correct row reading alone passes all 55, so the tests can be satisfied.

**The shared world.** `join_builders`' `score_json` and `classification_json` still write the row as an integer: making text the default would turn the earlier success tests red at this cycle's base without adding a case. The harness writes text, so the default could move to text in the green, recorded as a changed builder.

Left untested: `0`, a negative or very large integer as the row (none can equal an item's row); the row's form in `key.json` (the record says it holds an integer) and in `measures.csv`; the wording of the refusal; real data.

**Conduct.** The red author (Sonnet, blind, in a clone at `85eac75`) kept to its files; it also ran a strict row
reader in throwaway copies to show that the tests can be satisfied, and said so.

**Green and proof.** Red committed at `981e14d`, green at `d69a565`; no test changed. At `d69a565` two guards of the
record's texts still failed, because `b864ffe` had changed the record for the next cycle; so the proof runs to
`fa2e9ef`: `verify_red_green.py --base 981e14d --final fa2e9ef --tests process/testing/red_green_join_row.json
--suite analysis/tests` exits 0 (4 red, 3 guard, full suite). The builders still write integer rows. This repository
has no CI.

## analysis/tests, the score and the packages (R11.3's record, D36 and P5)

Check 19 of `specs/score.md` and check 10 of `specs/review_packages.md`, against the skeleton `85eac75`. Written blind from the records, the skeleton and the existing tests and builders, with synthetic data only. Manifest: `process/testing/red_green_kept_tests.json` (36 entries: 31 red with 161 node ids, 5 guard with 22).

**`test_spec_score_l.py`** (56 cases: 36 red, 20 guard). Fourteen attempts on R11.3, each with its lines, modules and call written by hand: all pass; a failure; a setup error; all skipped with exit 0; an xfail and an xpass; a deleted test (`no call`); a module deleted, emptied or broken by the attempt (all three `absent` in S4); a module empty, unparsable or over the collection limit in S4 itself (written into S4, since R5 admits no such module); the call over its limit (`passed`, `timeout`, `not executed`); all pass with exit 3. For each: the two files exactly, their byte form, and the part recomputed from the two files alone against `kept_tests_pass`. Also the record starts nothing and follows the order of the ids given. End to end, one `score` call over three scored attempts and one suspended after R11.3: the two files in the scored folders agree with `score.json`, the suspended folder has neither, and each scored folder gains those two names and no other. Catches: words that merge two causes, a file that does not decide the part, files for a suspended attempt, a verdict in either file.

**`test_spec_pass1_kept.py`** (108 cases, all red). Check 19's cases as synthetic score folders: the package's two files, the part recomputed from the package alone, the score's order kept, extra columns, fields and times left out, the manifest, no incident for a sound record, `evidence.md`'s statement under "Shared dependencies", a marker in a kept id flagged `task finished`. Twenty-two unsound records, a suspended and a missing score: unavailable, listed, with an incident, the other file still written, leftovers of a suspended folder unread. `project_kept_tests` and `project_kept_call`: what they keep, each word accepted, each refusal.

**Changed earlier tests** (the record changed: D36, P5).
- Guards: `test_score_data_matches_the_spec` now expects 19 checks and 19 "Red:" (check 19) and names the two files among the outputs; `test_pass1_data_matches_the_spec` checks the new constants and the score's `KEPT_TESTS_COLUMNS`. `packages_data.PASS1_SPEC_TEXTS` takes the record's present words of R5 and details 1, 3, 5, 6 and 7, and adds check 10. Both guards failed at `85eac75` before the change and pass after it.
- `test_score_16_every_output_file_is_present_with_its_columns` (red): R3 lists the two files.
- `test_spec_pass1.py` (16 red cases): `pass1_builders` writes the two files in every scored folder and the reference package holds them (field `task finished`); package lists, the `kept_tests` kind, and the unavailable lists and incidents of a suspended or missing score include them.

**Red.** Every file of the score, pass 1, pass 2, lock, join, packages, select, verify, markers and regression tests, 4 processes at a time: 161 failed, 2942 passed; no error. The failures are the 161 red ids: assertions (the skeleton writes no file, returns no line or object) and `DID NOT RAISE Refused` for the projections' refusals. No `ImportError`, `NameError`, `TypeError`, `KeyError` or fixture error.

**Guards** (20 new: the number of R11.3 invocations per case, direct and in the ledger, and `score.json`'s keys). Shown red on a copy of the code with a throwaway implementation and two faults in it (one more collection in R11.3; one more key in `reports.kept_tests`): all 20 failed. The two data guards failed on copies of the records without the pinned words. The same throwaway implementation, outside the clone, passed the new tests; it was not kept.

**An earlier test that does not test its case** (not changed): `test_score_03_kept_ids_that_pass_in_a_process_that_exits_3_fail_r11_3` registers `os._exit(3)` at import, so the module's collection exits 3, the module is `absent` from S4, no call is made and `all()` over no outcome holds. The new case "all pass, exit 3" registers it inside a test, and the call runs and exits 3.

**Left untested:** that the other outputs are byte for byte those of the version replaced (only their names and `score.json`'s keys); a fault inside R11.3 itself; validation of `modules`' paths or number and of the `path` column (the records name none); a kept file that is a link; the wording of `evidence.md` beyond the names and words.

**Conduct.** The red author (Sonnet, blind, in a clone at `85eac75`) kept to its files and reported that it had written
a throwaway implementation to show that the tests can be satisfied; the implementer did not read it.

**Green and proof.** Red committed at `25ab9de`, green at `fa2e9ef`; no test changed. `verify_red_green.py --base
25ab9de --final fa2e9ef --tests process/testing/red_green_kept_tests.json --suite analysis/tests` exits 0 (31 red, 5
guard, full suite). This repository has no CI.

**No measure changes.** Outside the suite, `score.py` at `167f0b8` and at `fa2e9ef` scored the same eleven synthetic
attempts (check 19's cases that a whole scoring can reach): every output byte for byte the same, but the two new
files; `timings.json` and `raw/`, which hold durations and raw paths, were not compared.

**Declared.** A kept module the attempt emptied or broke reads `absent`, since R5 does not admit it to S4; the package's
`files/final/` and inventories show which. A process that dies with no time limit passed is an instrument fault (R18.4):
the attempt is suspended and both files are `unavailable`. `modules`' number is not validated; no decision rests on it.

## Cycle 7, integration (22 December 2026)

Run at `7e09395` in disposable clones, after both proofs. No attempt of the schedule and no real prediction was read:
`protocol/PREDICTIONS.md` was overwritten unread with a fictitious text. Scripts and outputs:
`lex-imperfecta-review/evidence/cycle7-7e09395/`.

**Campaign A, real pilot data.** Copies of the four pilots placed in block 1 of the real schedule (only `row`, `block`
and `position` of the copies' `run.json` edited); the other 76 rows fictitious and terminally invalid; forms filled by a
script as reviewer `SYNTHETIC`. `draw`, `select`, `classify.py`, `score.py`, both builds and locks, `--table`, `join`,
`verify`, `extract.py`, the seal, `matrix.py` and the four stages of `tables.py` all exit 0.
- `kept_tests_pass`, decided from each package alone, equals the automatic value in 4 of 4. `join` accepts the harness's
  text rows.
- Pass 2 before lock 1 is refused. `tables.py` refuses a matrix produced before the seal, and each of `lock-1.json`,
  `lock-2.json`, `t2.json` and `t2_assessment.json` with one byte more; nothing is written.
- Two runs of the four stages give the same bytes.
- `score.py` at `167f0b8` on the same copies: every output the same but the two new files and `provenance.commit` (the
  clone had later commits); `timings.json` and `raw/` not compared.
- The four original folders have the same tree and SHA-256 before and after.

**Campaign B, synthetic data.** 80 rows through `score.py --table`, `matrix.py` and `tables.py`, in three scenarios: H4
with m = 16 (E), 15 (N, fewer blocks) and 14 (N, fewer valid runs). Recomputed from the design by separate code, and
equal: m, counts, limits and letters of the 42 cells; T1, T5's grades, T7, F3's missing block, the profiles, the exact
McNemar p and the bounds' denominators. A prediction with no heading, or with two, leaves T3's cell empty with its cause.

**Discrepancies.** None between an output and its record, so no criterion was changed. Observed, and left as they are:
- *Pass 1's flags.* Each package has 44 `suspected disclosure` flags, the same lines in the four items: names in the
  case's inventories that contain a marker. They do not tell the conditions apart, but a real flag would sit among them.
- *An earlier test that does not test its case*, `test_score_03_kept_ids_that_pass_in_a_process_that_exits_3_fail_r11_3`
  (above). Check 19's "all pass, exit 3" covers the case.
- *The status line of `specs/review_packages.md`* still says that the commands other than `draw` are not implemented.

**Not covered.** A run of the schedule; the author's own reading of a package; a repeat discrepancy on real data (the
pilots have none); values of the tables on real data beyond four rows, whose 42 cells are N.

### Approval and limits (22 December 2026)

The author approved cycle 7 and closed the implementation of the analysis. The status line of
`specs/review_packages.md`, named above, is corrected, as are those of `specs/score.md` and `specs/tables.md`. The
44 flags per package and the rules that raise them stay as they are; the custodian gets a grouped view, made outside
the repository from a read-only copy of the record.

What the two campaigns do not show:
- **Four attempts, one per condition, all valid.** With real data there was no replacement within a condition, no
  item of a full sample of 16, no suspended score, no repeat discrepancy and no unknown attempt. Those paths rest on
  synthetic tests.
- **R11.3's record.** `timeout`, `not executed`, `no call` and `unavailable` were checked on synthetic attempts.
- **The forms** were filled by a script with invented values. The counts of agreement in campaign A say nothing
  about how a person reads a package, how long it takes or how often two readings differ.
- **Campaign B starts at the measures.** Its 80 rows did not pass through `classify.py`, the scoring of `score.py`,
  the packages or `extract.py`, so no run of the whole chain has had 80 attempts: its time and disk use are not
  measured (scoring the four pilots took 185 s).
- **Seal, assessment and predictions** were fictitious. T3's reading of the real `protocol/PREDICTIONS.md` is
  not tested: a heading other than the expected one would leave its cell empty with its cause.
- **Repetition.** The four table stages were run twice; scoring and classifying, once each in this cycle.
- **Not compared** between the two versions of `score.py`: `timings.json` and `raw/`.
- **One machine,** the study's own, with one version of macOS, Python and pytest.

## process/viewer, pass 1's views (24 December 2026)

Not blind: the same session wrote the tests and the code, as in the viewer's earlier cycles. Synthetic data only.

- **Red** `3f1a279`, on an empty skeleton: 84 tests, 79 red and 5 guards (four cases of the literal search with nothing to find,
  and the drafts and export of pass 1, which the viewer already had). Each red fails in its assertion or on
  reading what the skeleton does not give.
- **Green** `e3d41fe`: 93 tests, 88 red and 5 guards; the 87 of `test_viewer.py` unchanged.
- **Tests changed.** Two expectations miscounted the synthetic package: 10 paths in the inventories, not 11, and an id at line 12
  of `collection_initial.json`, not 11. Both stay red on the skeleton.
- **Tests added,** seen red before their code: 9: eight on JSON that is there and cannot be read, which the page took for absent,
  and one on the notice that a test never collected is not among the identifiers.
- **Proof.** `verify_red_green.py --base 3f1a279 --final e3d41fe --tests process/testing/red_green_viewer_pass1.json --suite
  process/viewer`: exit 0. This repository has no CI.
- **Not covered by tests:** the page's own script beyond its text. It was tried by hand in a browser on synthetic packages.
