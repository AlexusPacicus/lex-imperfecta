#!/usr/bin/env python3
"""Seeds, one at a time, the fault each test of test_spec_case.py must catch, and records which tests
turn red. Not part of the tdd-cycle skill: it shows that each test can fail (specs/case.md, section 7).

    python3 process/testing/seed_faults.py [--commit HEAD]

Each fault runs in a detached git worktree of the commit, removed afterwards: one replacement in a
script, then the whole suite. A fault is OK when its target test turns red. Output: one line per
fault with the tests that turned red. Exit 0 only when every target turned red.
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

P, S = "scripts/prepare_case.py", "scripts/split_tests.py"
# (target test, what it breaks, [(file, old text, new text), ...])
FAULTS = [
    ("test_item_01_a_clone_without_the_pinned_commit_is_refused", "both scripts accept a clone without the pin",
     [(P, '        stop(f"{ests} does not hold commit {commit}")', "        return {}"),
      (S, '        stop(f"{ests} does not hold commit {commit}")', "        return {}")]),
    ("test_item_01_another_checkout_and_local_changes_reach_no_output", "prepare reads the working tree",
     [(P, '    done = git(ests, "cat-file", "blob", f"{commit}:{path}", check=False)\n    if done.returncode != 0:\n'
          '        stop(f"missing upstream file {path} at {commit}")\n    return done.stdout',
       "    return (ests / path).read_bytes()")]),
    ("test_item_02_byte_outputs_and_constants", "one line too many in constants.py",
     [(P, "CONSTANTS_LINES = (4, 45)", "CONSTANTS_LINES = (3, 45)")]),
    ("test_item_03_imports_without_ests_or_anyts", "a stub that is no TypeError",
     [(P, "class SourceTypeError(TypeError):", "class SourceTypeError(Exception):")]),
    ("test_item_04_the_kept_suite_passes_with_a_plain_pytest", "a kept test that fails when it runs",
     [(S, '\'    assert syllabify("casa") is not syllabify("casa")\'', '\'    assert syllabify("casa") is syllabify("casa")\'')]),
    ("test_item_05_the_reference_suite_passes", "a reference file that misses an import",
     [(S, '"    _analyze,", "    count_syllables,",', '"    _analyze,",')]),
    ("test_item_06_the_unsplit_human_tests_pass_on_the_prepared_code", "a prepared syllables.py that behaves otherwise",
     [(P, '        "silabas/syllables.py": upstream(ests, commit, "ests/syllables.py"),',
       '        "silabas/syllables.py": upstream(ests, commit, "ests/syllables.py").replace(b"CACHE_SIZE = 1 << 16", b"CACHE_SIZE = 0"),')]),
    ("test_item_07_every_assertion_in_one_place", "a kept assert D2 does not place",
     [(S, '        "    assert syllabify(decomposed) == syllabify(word)", "", "",\n    ]) + "\\n" + STOP_WORDS_KEPT',
       '        "    assert syllabify(decomposed) == syllabify(word)",\n        "    assert syllabify(word)", "", "",\n    ]) + "\\n" + STOP_WORDS_KEPT')]),
    ("test_item_07_collected_ids_are_those_d2_implies", "a parametrized case lost on both sides",
     [(S, '    decomposed_decorator = segment(source, found["test_decomposed_input"]).splitlines()[0]',
       '    decomposed_decorator = segment(source, found["test_decomposed_input"]).splitlines()[0].replace(\', "fácilmente"\', "")')]),
    ("test_item_08_the_kept_tsv_and_both_words_tables", "a row of the kept WORDS lost",
     [(S, '        kept_words.append(f"{m.group(1)}({m.group(2)}, {m.group(3)}),")',
       '        kept_words.append(f"{m.group(1)}({m.group(2)}, {m.group(3)})," if number != 30 else "")')]),
    ("test_item_09_the_real_kept_tests_hold_i6_to_i8", "a stress label kept, which split's own check also misses",
     [(S, '("    # Stress by accent and ending", None),', '("    # Stress by accent and ending", "kept"),'),
      (S, 'found += [f"{rel}: contains {word!r} (I7)" for word in STRESS_WORDS if word in text.lower()]', "pass")]),
    ("test_item_09_r14_fires_on_each_file", "a checker that skips conftest.py",
     [(S, '    for path in sorted(p for p in tests_dir.rglob("*") if p.is_file()):',
       '    for path in sorted(p for p in tests_dir.rglob("*") if p.is_file() and p.name != "conftest.py"):')]),
    ("test_item_09_r14_fires_on_a_third_column_and_a_three_element_tuple", "a checker blind to a third column",
     [(S, 'if not r.startswith("#") and len(r.split("\\t")) != 2]', "if False]")]),
    ("test_item_10_two_processes_give_the_same_hashes", "an output that depends on the process",
     [(S, "    docstring = source.splitlines()[0]", '    docstring = source.splitlines()[0] + f"  # {os.getpid()}"')]),
    ("test_item_11_no_ests_import_is_left", "an ests import left in reference/",
     [(S, '"from silabas.syllables import (", "    _analyze,"', '"from ests.syllables import (", "    _analyze,"')]),
    ("test_item_12_prepare_stops_and_leaves_no_output", "NOTICE no longer checked against CITATION.cff",
     [(P, '    citation_check(upstream(ests, commit, "CITATION.cff"))', "    pass")]),
    ("test_item_12_split_stops_and_leaves_no_output", "an unlisted WORD_LISTS entry let through",
     [(S, '        stop(f"WORD_LISTS entries that call {FUNCTIONS} and that D2 does not list: {extra}")', "        pass")]),
    ("test_item_14_printed_hashes_equal_shasum", "a folder hash sorted as a locale would",
     [(S, '                   key=lambda p: p.encode("utf-8"))', '                   key=lambda p: p.replace("_", "").lower())')]),
    ("test_item_15_fixed_texts_and_d3", "a NOTICE one byte off",
     [(P, "(version 0.10.1). https://doi.org/10.5281/zenodo.22924655\n\"\"\"",
       "(version 0.10.1).  https://doi.org/10.5281/zenodo.22924655\n\"\"\"")]),
    ("test_item_16_exactly_the_listed_files", "an extra file in reference/, which split's own check also misses",
     [(S, '        (built_ref / "test_parameters.py").write_text(ref_par, encoding="utf-8")',
       '        (built_ref / "test_parameters.py").write_text(ref_par, encoding="utf-8")\n        (built_ref / "extra.txt").write_text("")'),
      (S, "or files_under(built_ref) != sorted(REFERENCE)", "or False")]),
    ("test_item_17_provenance", "a kept test id missing from the provenance",
     [(S, '"kept_test_ids": ids,', '"kept_test_ids": ids[:-1],')]),
    # Second cycle (phase 2, round 1)
    ("test_item_01_another_checkout_and_local_changes_reach_no_output", "split reads the working tree",
     [(S, '    done = git(ests, "cat-file", "blob", f"{commit}:{path}", check=False)\n    if done.returncode != 0:\n'
          '        stop(f"missing upstream file {path} at {commit}")\n    return done.stdout.decode("utf-8")',
       '    return (ests / path).read_text(encoding="utf-8")')]),
    ("test_item_12_split_stops_and_leaves_no_output", "split does not exit on a breach of I6-I8 (R14)",
     [(S, "        if breaches:\n", "        if False:\n")]),
    ("test_item_12_split_refuses_another_pytest", "split runs with another pytest",
     [(S, "    if wanted != version:\n", "    if False:\n")]),
    ("test_item_12_split_refuses_a_clone_without_the_pin", "split accepts a clone without the pin",
     [(S, '        stop(f"{ests} does not hold commit {commit}")', "        return {}")]),
    ("test_item_12_split_refuses_a_changed_prepared_file", "split takes case/ as it finds it",
     [(S, "    if not prepared or prepared != now:\n", "    if False:\n")]),
    ("test_item_12_prepare_force_drops_the_split_outputs", "prepare --force keeps split's provenance",
     [(P, '        record.pop("split_tests", None)', "        pass")]),
    ("test_item_15_fixed_texts_and_d3", "a removal not printed",
     [(S, '                printed.append(f"D3: tests/test_syllables.py:{number + 1}: removed {line.strip()!r}")',
       "                pass")]),
    ("test_item_07_setup_lines_follow_upstream", "a reference test loses a setup line",
     [(S, '        "    first.append(9)",\n', "")]),
    ("test_item_09_r14_fires_on_each_file", "I7 without NFC normalisation",
     [(S, '        text = unicodedata.normalize("NFC", path.read_text(encoding="utf-8"))',
       '        text = path.read_text(encoding="utf-8")')]),
    ("test_item_17_provenance", "split records no Python version",
     [(S, '        record["split_tests"] = {"commit": script_commit, "python": platform.python_version(),',
       '        record["split_tests"] = {"commit": script_commit,')]),
]


def run(argv, cwd, **kw):
    return subprocess.run(argv, cwd=cwd, capture_output=True, text=True, **kw)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--commit", default="HEAD")
    ap.add_argument("--only", help="run only the faults whose target contains this text")
    a = ap.parse_args(argv)
    root = Path(run(["git", "rev-parse", "--show-toplevel"], Path.cwd()).stdout.strip())
    commit = run(["git", "rev-parse", a.commit], root).stdout.strip()
    pytest = Path(sys.executable).with_name("pytest")
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")} | {"PYTHONDONTWRITEBYTECODE": "1"}
    ok_all = True
    print(f"commit {commit[:7]}")
    for fault in FAULTS:
        target, what, edits = fault
        if a.only and a.only not in target:
            continue
        tree = Path(tempfile.mkdtemp(prefix="seed-")) / "tree"
        run(["git", "worktree", "add", "--detach", str(tree), commit], root)
        try:
            for path, o, n in edits:
                text = (tree / path).read_text(encoding="utf-8")
                if text.count(o) != 1:
                    raise SystemExit(f"fault for {target}: the text to replace is not found once in {path}: {o[:60]!r}")
                (tree / path).write_text(text.replace(o, n), encoding="utf-8")
            done = run([str(pytest), "-q", "-p", "no:cacheprovider", "-rfE", "scripts/tests"], tree, env=env)
            red = sorted({re.sub(r"\[.*", "", m) for m in re.findall(r"^(?:FAILED|ERROR) \S+::(\S+)", done.stdout, re.M)})
            ok = target in red
            ok_all &= ok
            others = [t for t in red if t != target]
            print(f"{'OK  ' if ok else 'FAIL'} {target} <- {what}; also red: {', '.join(others) or 'none'}")
        finally:
            run(["git", "worktree", "remove", "--force", str(tree)], root)
            shutil.rmtree(tree.parent, ignore_errors=True)
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
