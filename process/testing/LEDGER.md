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
