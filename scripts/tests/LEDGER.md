# TDD ledger of `scripts/tests`

Each test of `test_spec_case.py`: the item of `specs/case.md`, section 7, it checks; what it
catches; its red; and the fault seeded after green that must turn it red, and it alone.

**Red.** Run against the interface skeleton (`prepare_case.py` and `split_tests.py` that write
nothing and find no breach): `pytest scripts/tests` gives 41 failed, 2 passed, on 5 December 2026.
A test is red for its intended reason when it fails in its own assertion, or on reading the very
output it checks, which the skeleton does not write. Item 13 and the guard check the specification,
not the scripts, so they pass against the skeleton; their red is shown on broken copies of the
specification (`LEX_SPEC`): a traceability row naming `R99`, and an altered header.

| Test | Item | Catches | Red against the skeleton | Seeded fault |
|---|---|---|---|---|
| `test_spec_data_matches_the_spec` | guard | the texts written out in `spec_data.py` drift from the specification | passes; red on the altered header (line 80) | — |
| `test_item_01_a_clone_without_the_pinned_commit_is_refused` | 1 | a clone without the pin is accepted | DID NOT RAISE `SystemExit` | to do |
| `test_item_01_another_checkout_and_local_changes_reach_no_output` | 1 | the working tree, not the commit object, reaches an output | no outputs (`[] == [14 paths]`) | to do |
| `test_item_02_byte_outputs_and_constants` | 2 | a BYTE output or `constants.py` differs from the blob `git cat-file` gives | output missing | to do |
| `test_item_03_imports_without_ests_or_anyts` | 3 | the package needs `ests` or `anyts`, or the stub is no `TypeError` | output missing | to do |
| `test_item_04_the_kept_suite_passes_with_a_plain_pytest` | 4 | the kept suite fails, or imports without `conftest.py` | output missing | to do |
| `test_item_05_the_reference_suite_passes` | 5 | a reference test fails against `case/silabas` | output missing | to do |
| `test_item_06_the_unsplit_human_tests_pass_on_the_prepared_code` | 6 | the isolation changed behaviour | output missing | to do |
| `test_item_07_every_assertion_in_one_place` | 7 | an assert missing, repeated or on the wrong side; a `WORD_LISTS` entry misplaced | output missing | to do |
| `test_item_07_collected_ids_are_those_d2_implies` | 7 | a parametrized case lost or added; ids that differ between the sides | output missing | to do |
| `test_item_08_the_kept_tsv_and_both_words_tables` | 8 | a row of the TSV or of either `WORDS` lost, changed or reordered | output missing | to do |
| `test_item_09_the_real_kept_tests_hold_i6_to_i8` | 9 | the real kept tests name stress, or hold a third column or element | no outputs (`[] == [4 files]`) | to do |
| `test_item_09_r14_fires_on_each_file` (16 cases) | 9 | the checker skips a file, or one of `word_stress`, `_analyze`, "stress", "aguda" | `check_kept` finds nothing (`assert []`) | to do |
| `test_item_09_r14_fires_on_a_third_column_and_a_three_element_tuple` | 9 | the checker misses a third TSV column or a three-element tuple | `check_kept` finds nothing | to do |
| `test_item_10_two_processes_give_the_same_hashes` | 10 | an output that depends on the process (set order, hash seed) | output missing | to do |
| `test_item_11_no_ests_import_is_left` | 11 | an `ests` import left in `case/` or `reference/` | no outputs (`0 == 9` files) | to do |
| `test_item_12_prepare_stops_and_leaves_no_output` (3 cases) | 12 | a failure of section 6 that does not stop `prepare_case.py`, or leaves output | DID NOT RAISE `SystemExit` | to do |
| `test_item_12_split_stops_and_leaves_no_output` (4 cases) | 12 | the same for `split_tests.py` | DID NOT RAISE `SystemExit` | to do |
| `test_item_13_every_traceability_row_names_something_that_exists` | 13 | a row of section 8 naming no existing requirement or invariant | passes; red on the `R99` row (line 397) | — |
| `test_item_14_printed_hashes_equal_shasum` | 14 | a printed hash that is not `shasum` over a byte-sorted manifest; a missing row | nothing printed (`set() == {11 paths}`) | to do |
| `test_item_15_fixed_texts_and_d3` | 15 | a fixed text, a D3 line or a `test_stop_words` half changed; a rewrite not printed | output missing | to do |
| `test_item_16_exactly_the_listed_files` | 16 | a file missing or added (`tests/__init__.py`, a cache) | no outputs (`[] == [11 files]`) | to do |
| `test_item_17_provenance` | 17 | ids, pytest version, commits or hashes missing from `case.provenance.json` | output missing | to do |
