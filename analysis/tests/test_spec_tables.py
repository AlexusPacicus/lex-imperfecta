"""Tests of specs/tables.md, first cycle: R1-R8 and "R1-R8 in detail" items 1-8 (the command, its refusals in order, the frozen code, the
version segments, the output folder, the levels registry, the descriptive conventions), section 8 (I1-I4), section 9 items 1, 3 and 10, and
section 10's M1, M10 and M14. Test first, blind, written from the record and the skeleton (`f15c787`: `entry`, `frozen`, `releases`, `levels`,
`describe`, every function returning an empty value). Later sections (the tables, figures, sensitivity) are later cycles.

Synthetic inputs only, built under tmp_path (tables_builders.py): a study repository (a temporary git repository holding a copy of
analysis/matrix.py with a matching FIXED.md row, protocol/margin.py, a small schedule and a stand-in specs/tables.md), the five release
folders, a key root and a review root whose two locks hold, a kept root. The command runs as `entry.main(argv, setup=Setup(repo=<that
repository>))` with HOME moved to a temporary folder and `--results` under tmp_path; no real data root is named. Expected values come from
the record's words and the producers' layouts, never from the functions under test.

Where the record is silent or open the tests assert nothing, or read it as the docstring of the test says (and as the report of the writer lists)."""
from __future__ import annotations

import json
import os
import re
import sys
from fractions import Fraction
from pathlib import Path

import pytest

import tables
from tables import describe, entry, frozen, levels, releases

import tables3_builders as T3
import tables4_builders as T4
import tables_builders as B
from tables_builders import World, norm, sha

REPO = B.REPO
SPEC = Path(os.environ.get("LEX_SPEC", REPO / "specs" / "tables.md"))
STAGES = ("instrument", "results", "sensitivity")


@pytest.fixture(autouse=True)
def _home(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))


@pytest.fixture(scope="session")
def template(tmp_path_factory) -> Path:
    return B.make_template(tmp_path_factory.mktemp("tables_template") / "repo")


@pytest.fixture
def mk(tmp_path, template):
    def make(**kw) -> World:
        return World(tmp_path, template, **kw)
    return make


def run(w: World, stage: str = "instrument", **over) -> B.Out:
    return w.run(entry.main, stage, **over)


def accepted(w: World, out: B.Out, results: Path | None = None) -> Path:
    """Exit 0, the folder's path as the one line of stdout, the folder written. Asserted whole before anything is read from it."""
    assert out.code == 0, out
    folder = w.folder(results)
    assert out.out == f"{folder}\n", out
    assert folder.is_dir(), out
    return folder


def refused(w: World, out: B.Out, before: dict, *words: str) -> None:
    """Exit 2, `tables: refused:` first on stderr with the detail's words, nothing on stdout, and nothing written under tmp_path."""
    assert out.code == 2, out
    assert out.err.startswith("tables: refused:"), out
    for word in words:
        assert word in out.err, (word, out.err)
    assert out.out == "", out
    assert B.tree_state(w.tmp) == before


def inputs_of(folder: Path) -> dict:
    return json.loads((folder / "inputs.json").read_text(encoding="utf-8"))


def edit_text(path: Path, extra: bytes = b"\n# changed\n") -> None:
    path.write_bytes(path.read_bytes() + extra)


# ====================================================================================================== guards (pass at the skeleton)
SENTENCES = [
    "`python3 analysis/tables.py <stage> <inputs>... [--results <root>]` writes `<root>/tables-<commit>/`, refused (exit 2) if it exists",
    "`enumerate` (configuration enumeration, no data), `instrument` (T1, T2, T7), `results` (T3–T6, appendices, F1–F4, R4 beside H3), "
    "`sensitivity` (missing-data bounds and the supplementary table)",
    "Python resolves `import tables` to the package `analysis/tables/` before a module `analysis/tables.py`",
    "`Refused` (a refusal: exit 2, nothing written) is defined once, in `analysis/tables/__init__.py`",
    "`main(argv, setup=None) -> int`. `enumerate [--results <root>]`; `instrument`, `results` and `sensitivity` each take, all required, "
    "`--classify`, `--score`, `--extract`, `--measures`, `--matrix` (the release folders of R1), `--keys` (the key root), `--review` "
    "(the review root, which the locks need) and `--runs` (the kept root), and `--results <root>`",
    "A missing argument is argparse's own exit 2",
    "Exit 0 written, 2 refused (stderr `tables: refused: <reason>`)",
    "The repository: no commit (\"no commit\"); an uncommitted change under `analysis/`, `protocol/`, `bank/` or `FIXED.md`, a path with a "
    "`__pycache__` component aside (\"uncommitted change\")",
    "The results root equal to or inside the repository or one of the given folders or roots, resolved (\"results root\")",
    "`<root>/tables-<commit>/` existing, a link included (\"exists\"). `enumerate` stops here",
    "a release folder whose name is not `<prefix>-<commit>` with its prefix (`classify`, `score`, `extract`, `measures`, `matrix`) "
    "(\"not a <prefix> folder\")",
    "lock 1, then lock 2, not holding by `analysis/review_packages.py`'s `lock_holds` (its own reason, which says \"lock <n> does not hold\")",
    "`agreement.csv`, then `verification.json`, not readable in the key root (\"cannot be read\")",
    "its `inputs.json` naming, resolved, other classify or score folders, or other commits than their suffixes (\"other classify or score\")",
    "its `measures_sha256` not that of the given `measures.csv` (\"another measures.csv\"), its `commit` not beginning with the folder's "
    "suffix (\"another commit\"), its `margin_sha256` not that of `protocol/margin.py` at HEAD (\"another margin.py\")",
    "`measures.csv` refused by the frozen `_read_measures` against the schedule at HEAD (\"measures.csv fails\")",
    "`index.csv` not readable in the kept root (\"cannot be read\")",
    "more than one `valid` line in the index (\"valid attempts\")",
    "the valid line's `block`, `position` or `condition` not the schedule's (\"differs from the schedule\")",
    "`measures.csv`'s `valid` `yes` without a valid line, or `no` with one (\"disagree on validity\")",
    "not readable as a JSON object (\"missing from\")",
    "`run.json`'s `position` not the index's (\"names another\")",
    "(\"another commit\"); `score.json`'s `status` other than `scored` (\"its score is\")",
    "not having exactly the valid attempts' keys (\"records\"), or a key's `classification` or `score` hash not that of the file read (\"another\")",
    "Last, the version segments (item 5). A row with no valid line is accepted whatever its attempts (R2)",
    "its SHA-256 compared with `FIXED.md`'s row for it, also read from HEAD (\"FIXED.md\")",
    "it is compiled in memory, with `__file__` the absolute `<repo>/analysis/matrix.py`, so that its own `_load_margin` reads the repository's "
    "`protocol/margin.py`, clean by item 3; no bytecode is written",
    "A segment is a pair (`run.json`'s `model`, its `client.version`, a missing field `null`) over the valid attempts. More than one is "
    "refused (\"version segments\"), the reason naming each pair and its number of runs",
    "One segment is recorded in `inputs.json` as `segment` `{\"model\", \"client_version\"}`; for `enumerate`, `null`",
    "`<commit>`: `git rev-parse --short=7 HEAD`), written under a temporary name beside it and renamed whole. In cycle 1 it holds "
    "`inputs.json` alone: `json.dumps(obj, indent=1, sort_keys=True, ensure_ascii=False)` and a final newline",
    "obj `{\"stage\", \"commit\" (the full HEAD), \"python\" (its version), \"spec_sha256\" (`specs/tables.md` at HEAD, `null` when absent), "
    "\"matrix_sha256\", \"margin_sha256\", \"segment\", \"releases\": {\"classify\", \"score\", \"extract\", \"measures\", \"matrix\": "
    "{\"path\", \"commit\"}, \"keys\", \"review\", \"runs\": {\"path\"}} (`{}` for `enumerate`), \"files\": {name: SHA-256}}`",
    "`S1/<path>` (HEAD's), `classify/<key>/classification.json`, `score/<key>/score.json`, `extract/<key>/extract.json`, `measures/<file>`, "
    "`matrix/<file>`, `keys/<file>` (the lock records, `agreement.csv`, `verification.json`) or `runs/<file>` (`index.csv`, `<key>/run.json`). "
    "Paths are written as given. Nothing is read through a link",
    "`label(indicator)` gives `{\"level\", \"decision_date\"}`, the date `\"\"` unless post-registration; an indicator not registered is a `KeyError`",
    "`quantile(values, p)`: sorted known values, h = (n − 1)p, x[⌊h⌋] + (h − ⌊h⌋)(x[⌊h⌋+1] − x[⌊h⌋]), exact (`Fraction`), n ≥ 1",
    "`numeric(values)`, `None` missing: `{\"n\", \"missing\", \"median\", \"q1\", \"q3\", \"min\", \"max\"}`, the five `UNAVAILABLE` when n = 0",
    "`median_range(values)`: the same without `q1`, `q3` (quality per kB)",
    "`binary(values)` over `yes`, `no`, `unknown` and `None`: `{\"positive\", \"known\", \"unknown\"}`, `None` counted unknown",
    "`ratio(num, den)`: a `Fraction`, `UNDEFINED` when den = 0",
    "`text(value)`: a CSV field: `None` `\"\"`, a marker as it is, an `int` or a whole `Fraction` its digits (`0` is `\"0\"`), another `Fraction` "
    "`repr(float(value))`",
    "**Missing is never zero.** A value not available stays empty with its cause; zero is written as `0`; an empty subset is `unavailable`; "
    "an undefined ratio is `undefined` with its reason",
    "The command refuses every output that uses an automatic label before both human-review locks hold, and every agent outcome before the "
    "measures release exists",
    "The configuration enumeration needs no input and may run at any time",
    "no valid attempt's score is `suspended`; both locks hold and `agreement.csv` exists; no row has more than one valid attempt",
    "a row with none (three failed attempts, R16 of `specs/harness.md`) is an invalid row, kept with `valid` `no`, listed in T1 with every attempt, "
    "and never refused; a failed or superseded attempt never supplies a measure",
    "Runs whose `run.json` records a different model or client version form separate segments; no summary pools two segments",
    "On a model or client change the command refuses, naming the segments, until `DEVIATIONS.md` names them",
    "`margin.py` is checked against the matrix release's `margin_sha256` (item 3) and its own SHA-256 recorded",
]


@pytest.mark.parametrize("sentence", SENTENCES, ids=[f"s{i:02d}" for i in range(len(SENTENCES))])
def test_tb_guard_the_record_holds_the_sentence_the_tests_rely_on(sentence):
    """Guard: the record (LEX_SPEC when set) holds the sentences these tests are built on (whitespace normalised, case kept)."""
    assert sentence in norm(SPEC.read_text(encoding="utf-8")), sentence


def test_tb_guard_the_four_level_names_of_r7_are_the_records_and_the_skeletons():
    """Guard: R7's parenthesis names four levels; they are the ones the tests expect and `levels.LEVELS` holds, in order."""
    text = norm(SPEC.read_text(encoding="utf-8"))
    m = re.search(r"with a `level` column \(((?:`[^`]+`(?:, )?)+)\)", text)
    assert m, "R7's list of levels is not in the record"
    names = tuple(re.findall(r"`([^`]+)`", m.group(1)))
    assert names == B.LEVELS == levels.LEVELS
    assert names == ("confirmatory", "preregistered exploratory", "post-registration exploratory", "instrument diagnostic")


def test_tb_guard_the_markers_words_are_the_records_and_the_skeletons():
    """Guard: the four markers are written in the record's words (R8, I4, R25) and the skeleton's constants are those words."""
    text = norm(SPEC.read_text(encoding="utf-8"))
    for word in ("unavailable", "undefined", "not applicable", "unknown"):
        assert f"`{word}`" in text, word
    assert (describe.UNAVAILABLE, describe.UNDEFINED, describe.NOT_APPLICABLE, describe.UNKNOWN) == (
        "unavailable", "undefined", "not applicable", "unknown")


def test_tb_guard_the_registry_indicators_and_levels_are_detail_7_and_m14s():
    """Guard (CHANGED in cycle 4: `F3`, which detail 7 now names, is among the expected indicators, and its sentence and M14's row are guarded;
    the guard failed at the cycle 4 skeleton against the new record. CHANGED in cycle 6: `T5_retained_changed`, which detail 7 now names, is among the
    expected indicators with its sentence and M14's row; the guard failed against the cycle 6 record before this change): the indicators detail 7 names are exactly the 29 the tests expect; each one's level and date is stated in detail 7's own words
    (group by group), and M14's table states the same levels and dates. The tests' expectations are tables_builders.INDICATORS."""
    text = norm(SPEC.read_text(encoding="utf-8"))
    start = text.index("7. **Levels**")
    end = text.index("`label(indicator)`")
    detail = text[start:end]
    tokens = set(re.findall(r"`([A-Za-z0-9_]+)`", detail)) - {"LEVELS", "REGISTRY"}
    tokens = {t for t in tokens if not re.fullmatch(r"[0-9a-f]{7}", t)}
    assert tokens == (set(B.INDICATORS) - {"H2", "H3"}), tokens ^ (set(B.INDICATORS) - {"H2", "H3"})
    assert "`H1`–`H4` confirmatory;" in detail
    for phrase in (
            "`matrix_cells` (the other 38), `T4`, `T5`, `T5_grades`, `T6`, `visible_bytes` (per-run total and F4, §9's \"Bytes of the visible output\") "
            "preregistered exploratory;",
            "`visible_bytes_split` (the split by destination and the duplication factor, reporting R5) post-registration, 2026-12-15, `142bc03`;",
            "`R4_ratios` 2026-12-15, `142bc03`;",
            "`displacement_crosses`, `gq_crosses`, `displacement_intensity`, `missing_data_bounds` and `enumeration_16_18_20` 2026-12-14, `142bc03`;",
            "`enumeration_17_19` and `mutant_profiles` 2026-12-20, `c3370f3`; `T5_retained_changed` 2026-12-21, `7a165a4`;",
            "`mcnemar_fay_lumbard` 2026-12-18, `c3370f3`;",
            "`E_leaks` preregistered exploratory;",
            "`E_crosses` post-registration, 2026-12-14, `142bc03`;",
            "`E_coverage`, `T1`, `T2`, `T5_validity`, `T7` instrument diagnostic.",
            "`F3` preregistered exploratory (§13)."):
        assert phrase in detail, phrase
    for row in (
            "| H1–H4 (T3; the four solid cells of F1–F2) | confirmatory | protocol `v1.0` |",
            "| R4 beside H3 (three ratio medians) | post-registration exploratory | 15 Dec 2026 (`DEVIATIONS.md` row 7) | `142bc03` (15 Dec 2026) |",
            "| Additional crosses (displacement, G×Q), displacement intensity, missing-data bounds | post-registration exploratory | 14 Dec 2026",
            "| Its extension to m = 17, 19 | post-registration exploratory | 20 Dec 2026 (`specs/reporting.md`, \"Sensitivity appendix\") | `c3370f3` (20 Dec 2026) |",
            "| Per-mutant detection profiles | post-registration exploratory | 20 Dec 2026 (`specs/reporting.md`, \"T5 appendix\") | `c3370f3` (20 Dec 2026) |",
            "| T5, retained tests with detected changes | post-registration exploratory | 21 Dec 2026 (`specs/reporting.md`, \"Retained tests with detected changes\") | `7a165a4` (21 Dec 2026) |",
            "| Supplementary McNemar and Fay–Lumbard | post-registration exploratory | 18 Dec 2026 (`specs/binary_sensitivity.md`, first line) | `c3370f3` (20 Dec 2026) |",
            "| E1–E8 appendix: leaks by path in C | preregistered exploratory | protocol `v1.0`",
            "| post-registration exploratory (level assigned by the author, 20 Dec 2026) | 14 Dec 2026 (reporting, \"T4 and appendix\") | `142bc03` (15 Dec 2026); the level, this revision |",
            "| E1–E8 appendix: coverage assessments (a leak on P1–P5 or an unlisted path as instrument failure) | instrument diagnostic | protocol `v1.0` (§7) | tag `v1.0` |",
            "| T1, T2, T5 validity, T7 | instrument diagnostic | reporting, \"Evidence levels\", 14 Dec 2026 | `142bc03` (15 Dec 2026) |",
            "| F3, the within-block differences of output tokens | preregistered exploratory (the author, 21 Dec 2026) | protocol `v1.0` (§13, "):
        assert row in text, row


# ====================================================================================================== detail 2-3: the world is accepted
@pytest.mark.parametrize("stage", STAGES)
def test_tb_a_consistent_world_is_accepted_by_each_data_stage(mk, stage):
    """Detail 2-3, end to end: a consistent synthetic world (eight rows, a failed attempt beside row 2's valid one, locks holding) is
    accepted by `instrument`, `results` and `sensitivity`: exit 0, stdout the folder's path. CHANGED in cycle 2 (detail 3 of "Cycle 2 in
    detail"): the world is now sealed and its matrix release complete, and `results` writes the files of the detail beside `inputs.json`
    (`B.RESULTS_FILES`); `instrument` and `sensitivity` still write `inputs.json` alone. CHANGED in cycle 4: `instrument` writes the sixteen
    files of "Cycle 4 in detail" item 3 (`T4.INSTRUMENT_FILES`). CHANGED in cycle 5: `results` also writes the thirteen files of "Cycle 5 in
    detail" item 2 (`B.RESULTS_FILES` now holds them; 31 files). CHANGED in cycle 6: and the thirteen files of "Cycle 6 in detail" item 2 (44 files; it fails at
    the cycle 6 skeleton, which writes thirty-one)."""
    w = mk()
    if stage == "sensitivity":
        T3.make_consistent(w)           # CHANGED in cycle 3: `sensitivity` reconstructs a-d from pairs.csv and refuses a cell that disagrees
    out = run(w, stage)
    folder = accepted(w, out)
    assert w.written() == [folder.name]
    # CHANGED in cycle 3: `sensitivity` now writes `bounds.csv` and `supplementary.csv` beside `inputs.json`
    want = {"results": B.RESULTS_FILES, "sensitivity": T3.SENSITIVITY_FILES, "instrument": T4.INSTRUMENT_FILES}.get(stage, ["inputs.json"])
    assert sorted(p.name for p in folder.iterdir()) == want
    assert inputs_of(folder)["stage"] == stage


def test_tb_enumerate_needs_no_release_no_root_and_no_lock(mk):
    """R5, detail 3: `enumerate` stops after the repository, the frozen code, the results root and the output folder: it runs with the key
    root, the review root and every release absent."""
    w = mk()
    for p in (w.classify, w.score, w.extract, w.measures, w.matrix, w.keys, w.review, w.runs):
        import shutil
        shutil.rmtree(p)
    out = run(w, "enumerate")
    folder = accepted(w, out)
    assert sorted(p.name for p in folder.iterdir()) == T3.ENUMERATE_FILES      # CHANGED in cycle 3: `enumerate` writes the enumeration files


def test_tb_a_row_with_three_failed_attempts_is_accepted_and_reads_nothing_for_it(mk):
    """Acceptance criterion 1: row 8 has three failed attempts and no valid one (no folder for them in any release or the kept root,
    `measures.csv` row `valid` `no`): accepted, and nothing of row 8 appears among the files read."""
    w = mk(invalid_row=8)
    assert not any((d / "k08-f1").exists() for d in (w.classify, w.score, w.extract, w.runs))
    out = run(w)
    folder = accepted(w, out)
    files = inputs_of(folder)["files"]
    assert files and not any("k08" in name for name in files)
    assert "runs/index.csv" in files
    assert all(f"{d}/{k}/{n}" in files for k in w.valid_keys
               for d, n in (("classify", "classification.json"), ("score", "score.json"), ("extract", "extract.json"), ("runs", "run.json")))


def test_tb_a_failed_attempt_beside_the_valid_one_is_never_read(mk):
    """Acceptance criterion 1: k02x failed beside the valid k02 and holds unreadable records and another model: accepted, one segment,
    no file of k02x read. CHANGED in cycle 4: stage `results` (the stage `instrument` now reads every attempt's `run.json`, "Cycle 4 in
    detail" item 3, and lists k02x's; its model and client version stay out of the segments, tested in test_spec_tables_4)."""
    w = mk()
    out = run(w, "results")
    folder = accepted(w, out)
    files = inputs_of(folder)["files"]
    assert files and not any("k02x" in name for name in files)
    assert any("k02/" in name for name in files)
    assert inputs_of(folder)["segment"] == {"model": B.MODEL, "client_version": B.CLIENT_VERSION}


def test_tb_release_paths_in_inputs_json_are_compared_resolved(mk):
    """Detail 3: the measures release's `inputs.json` names the classify and score folders "resolved": a path written with `..` that
    resolves to the given folder is accepted."""
    w = mk()
    rel = w.classify.parent
    w.edit_measures_inputs(lambda o: o.update(classify=f"{rel}/./../releases/{w.classify.name}", score=f"{rel}/../releases/{w.score.name}"))
    out = run(w)
    accepted(w, out)


def test_tb_a_working_tree_change_outside_the_committed_paths_and_pycache_are_accepted(mk):
    """Detail 3: an uncommitted change under `analysis/`, `protocol/`, `bank/` or `FIXED.md` is refused, a `__pycache__` path aside; a change
    elsewhere (specs/tables.md, an untracked file at the root) is not."""
    w = mk()
    edit_text(w.repo / "specs" / "tables.md")
    (w.repo / "notes.txt").write_text("untracked\n")
    (w.repo / "analysis" / "__pycache__").mkdir()
    (w.repo / "analysis" / "__pycache__" / "x.cpython-311.pyc").write_bytes(b"\0")
    out = run(w, "enumerate")
    folder = accepted(w, out)
    assert inputs_of(folder)["spec_sha256"] == sha(B.SPEC_TEXT)          # HEAD's bytes, not the working tree's


def test_tb_a_study_without_the_specification_gives_a_null_spec_hash(mk):
    """Detail 6: `spec_sha256` is `null` when `specs/tables.md` is absent at HEAD."""
    w = mk()
    B.git(w.repo, "rm", "-q", "specs/tables.md")
    B.commit_all(w.repo, "no spec")
    out = run(w, "enumerate")
    folder = accepted(w, out)
    assert "spec_sha256" in inputs_of(folder) and inputs_of(folder)["spec_sha256"] is None


def test_tb_a_missing_client_version_is_a_null_segment_field(mk):
    """Detail 5: a missing field is `null`: every `run.json` without `client` is one segment (model, null)."""
    w = mk(with_client=False)
    out = run(w)
    folder = accepted(w, out)
    assert inputs_of(folder)["segment"] == {"model": B.MODEL, "client_version": None}


# ====================================================================================================== detail 3: the refusals, one change each
def m_no_commit(w):
    import shutil
    shutil.rmtree(w.repo / ".git")
    B.git(w.repo, "init", "-q")


def m_uncommitted(path):
    def change(w):
        edit_text(w.repo / path)
    return change


def m_untracked_analysis(w):
    (w.repo / "analysis" / "extra.py").write_text("x = 1\n")


def m_head_matrix_differs(w):
    edit_text(w.repo / "analysis" / "matrix.py", b"\n# changed at HEAD\n")
    B.commit_all(w.repo, "matrix changed")


def m_fixed_no_row(w):
    (w.repo / "FIXED.md").write_bytes(b"# Fixed\n\n| Item | File | SHA-256 | Commit |\n|---|---|---|---|\n")
    B.commit_all(w.repo, "no row")


def m_fixed_other_hash(w):
    (w.repo / "FIXED.md").write_bytes(B.fixed_md("0" * 64))
    B.commit_all(w.repo, "other hash")


def m_fixed_removed(w):
    B.git(w.repo, "rm", "-q", "FIXED.md")
    B.commit_all(w.repo, "no FIXED.md")


def m_results(where):
    def change(w):
        target = {"repo": w.repo, "inside repo": w.repo / "out", "inside classify": w.classify / "out", "inside score": w.score / "out",
                  "inside extract": w.extract / "out", "inside measures": w.measures / "out", "inside matrix": w.matrix / "out",
                  "runs": w.runs, "inside runs": w.runs / "out", "inside keys": w.keys / "out", "inside review": w.review / "out"}
        if where == "through a link":
            link = w.tmp / "link"
            os.symlink(w.repo, link)
            return {"results": link / "out"}
        return {"results": target[where]}
    return change


def m_exists_dir(w):
    w.folder().mkdir()


def m_exists_link(w):
    os.symlink(w.tmp / "nowhere", w.folder())


def m_wrong_prefix(prefix):
    other = {"classify": "score", "score": "classify", "extract": "matrix", "measures": "extract", "matrix": "measures"}[prefix]
    return lambda w: {prefix: getattr(w, other)}


def m_lock_broken(n, what):
    def change(w):
        if what == "form":
            edit_text(w.review / f"pass{n}" / "form.csv", b"x,y,z\n")
        elif what == "file":
            edit_text(w.review / f"pass{n}" / f"item{n}a" / "evidence.md", b"third line\n")
        else:
            (w.keys / f"lock-{n}.json").unlink()
    return change


def m_delete(attr, name):
    return lambda w: (getattr(w, attr) / name).unlink()


def m_inputs_other(field, value):
    def change(w):
        w.edit_measures_inputs(lambda o: o.update({field: value(w) if callable(value) else value}))
    return change


def m_matrix_inputs(field, value):
    return lambda w: w.refresh_matrix(**{field: value})


def m_measures_changed_after_matrix(w):
    p = w.measures / "measures.csv"
    p.write_text(p.read_text().replace(",1003,", ",1099,"), encoding="utf-8")


def m_measures_fail(w):
    p = w.measures / "measures.csv"
    text = p.read_text()
    p.write_text(text.replace("1,1,B-hook,yes,yes,", "1,1,B-hook,yes,maybe,", 1), encoding="utf-8")
    w.refresh_matrix()


def m_second_valid(w):
    w.valid_keys.append("k03b")
    w.attempt_files("k03b", 3, 1, 3, "A")
    w.set_lines(lambda lines: lines.append(w.index_line("k03b", 3, 1, 3, "A", 2, "valid")))


def m_valid_line_differs(field, value):
    def change(w):
        def edit(lines):
            next(line for line in lines if line["key"] == "k03")[field] = value
        w.set_lines(edit)
    return change


def m_measures_invalid_but_valid_line(w):
    p = w.measures / "measures.csv"
    lines = p.read_text().splitlines()
    lines = [("5,2,C,no" + "," * 10) if line.startswith("5,2,C,") else line for line in lines]
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    w.refresh_matrix()


def m_measures_valid_but_no_valid_line(w):
    saved, w.invalid_row = w.invalid_row, None
    w.write_measures()
    w.invalid_row = saved
    w.refresh_matrix()


def m_attempt_unreadable(doc, how):
    def change(w):
        path = w.attempt_doc(doc)
        if how == "delete":
            path.unlink()
        else:
            path.write_bytes(b"[1, 2]\n" if how == "array" else b"{ not json\n")
    return change


def m_names_another(doc, field, value):
    def change(w):
        def edit(o):
            target = o["provenance"] if doc in ("classification", "extract") else o
            target[field] = value
        w.edit_json(w.attempt_doc(doc), edit)
    return change


def m_commit(doc, field, value):
    def change(w):
        def edit(o):
            (o["provenance"] if doc != "score" or field == "commit" else o)[field] = value
        w.edit_json(w.attempt_doc(doc), edit)
    return change


def m_status(value):
    return lambda w: w.edit_json(w.attempt_doc("score"), lambda o: o.update(status=value))


def m_records_extra(w):
    w.edit_measures_inputs(lambda o: o["records"].update({"k99": {"classification": "0" * 64, "score": "0" * 64}}))


def m_records_missing(w):
    w.edit_measures_inputs(lambda o: o["records"].pop("k05"))


def m_records_hash(which):
    return lambda w: w.edit_measures_inputs(lambda o: o["records"]["k03"].update({which: "0" * 64}))


def m_file_changed_after_records(doc):
    return lambda w: w.edit_json(w.attempt_doc(doc), lambda o: o.update(note="added after the release"), refresh=False)


def case(fn, *words, id, stage="instrument", world=None):
    return pytest.param(fn, words, stage, world or {}, id=id)


REFUSALS = [
    case(m_no_commit, "no commit", id="no commit"),
    *[case(m_uncommitted(p), "uncommitted change", id=f"uncommitted {p}")
      for p in ("analysis/matrix.py", "protocol/schedule.csv", "protocol/margin.py", "FIXED.md", "bank/bank.json")],
    case(m_untracked_analysis, "uncommitted change", id="untracked analysis"),
    case(m_head_matrix_differs, "FIXED.md", id="HEAD matrix.py differs from FIXED.md"),
    case(m_fixed_no_row, "FIXED.md", id="FIXED.md has no row"),
    case(m_fixed_other_hash, "FIXED.md", id="FIXED.md row of another hash"),
    case(m_fixed_removed, "FIXED.md", id="FIXED.md absent at HEAD"),
    *[case(m_results(where), "results root", id=f"results root {where}")
      for where in ("repo", "inside repo", "inside classify", "inside score", "inside extract", "inside measures", "inside matrix",
                    "runs", "inside runs", "inside keys", "inside review", "through a link")],
    case(m_exists_dir, "exists", id="output folder exists"),
    case(m_exists_link, "exists", id="output folder is a link"),
    *[case(m_wrong_prefix(p), f"not a {p} folder", id=f"{p} folder of another prefix") for p in B.RELEASE_PREFIXES],
    case(m_lock_broken(1, "form"), "lock 1 does not hold", id="lock 1 form changed"),
    case(m_lock_broken(1, "lock"), "lock 1 does not hold", id="lock 1 missing"),
    case(m_lock_broken(2, "file"), "lock 2 does not hold", id="lock 2 package changed"),
    case(m_lock_broken(2, "lock"), "lock 2 does not hold", id="lock 2 missing"),
    case(m_delete("keys", "agreement.csv"), "cannot be read", id="agreement.csv missing"),
    case(m_delete("keys", "verification.json"), "cannot be read", id="verification.json missing"),
    case(m_delete("measures", "measures.csv"), "cannot be read", id="measures.csv missing"),
    case(m_delete("measures", "inputs.json"), "cannot be read", id="measures inputs.json missing"),
    case(m_delete("matrix", "inputs.json"), "cannot be read", id="matrix inputs.json missing"),
    case(m_delete("runs", "index.csv"), "cannot be read", id="index.csv missing"),
    case(m_inputs_other("classify", lambda w: str(w.tmp / "elsewhere" / w.classify.name)), "other classify or score",
         id="measures names another classify folder"),
    case(m_inputs_other("score", lambda w: str(w.tmp / "elsewhere" / w.score.name)), "other classify or score",
         id="measures names another score folder"),
    case(m_inputs_other("classify_commit", "abcdef0"), "other classify or score", id="measures names another classify commit"),
    case(m_inputs_other("score_commit", "abcdef0"), "other classify or score", id="measures names another score commit"),
    case(m_measures_changed_after_matrix, "another measures.csv", id="measures.csv hash mismatch"),
    case(m_matrix_inputs("measures_sha256", "0" * 64), "another measures.csv", id="matrix names another measures hash"),
    case(m_matrix_inputs("commit", "f" * 40), "another commit", id="matrix commit is not the folder's"),
    case(m_matrix_inputs("margin_sha256", "0" * 64), "another margin.py", id="matrix margin hash is not HEAD's"),
    case(m_measures_fail, "measures.csv fails", id="measures.csv fails the frozen reader"),
    case(m_second_valid, "valid attempts", id="two valid attempts for a row"),
    case(m_valid_line_differs("block", "2"), "differs from the schedule", id="valid line block"),
    case(m_valid_line_differs("position", "4"), "differs from the schedule", id="valid line position"),
    case(m_valid_line_differs("condition", "C"), "differs from the schedule", id="valid line condition"),
    case(m_measures_invalid_but_valid_line, "disagree on validity", id="measures valid no, index valid"),
    case(m_measures_valid_but_no_valid_line, "disagree on validity", id="measures valid yes, index has no valid line",
         world={"invalid_row": 8}),
    *[case(m_attempt_unreadable(doc, how), "missing from", id=f"{doc} {how}")
      for doc in ("run", "classification", "score", "extract") for how in ("delete", "array", "text")],
    *[case(m_names_another(doc, field, value), "names another", id=f"{doc} {field}")
      for doc in ("run", "classification", "score", "extract")
      for field, value in (("key", "k77"), ("row", "99"), ("block", "9"), ("condition", "X"))],
    case(m_names_another("run", "position", "9"), "names another", id="run position"),
    case(m_commit("classification", "commit", "f" * 40), "another commit", id="classification commit"),
    case(m_commit("score", "commit", "f" * 40), "another commit", id="score commit"),
    case(m_commit("extract", "commit", "f" * 40), "another commit", id="extract commit"),
    case(m_commit("extract", "classify_commit", "abcdef0"), "another commit", id="extract classify_commit"),
    case(m_commit("extract", "score_commit", "abcdef0"), "another commit", id="extract score_commit"),
    case(m_status("suspended"), "its score is", id="suspended valid score"),
    case(m_status("partial"), "its score is", id="score of another status"),
    case(m_records_extra, "records", id="records name another key"),
    case(m_records_missing, "records", id="records lack a key"),
    case(m_records_hash("classification"), "another", id="records hash of a classification"),
    case(m_records_hash("score"), "another", id="records hash of a score"),
    case(m_file_changed_after_records("classification"), "another", id="classification changed since the release"),
    case(m_file_changed_after_records("score"), "another", id="score changed since the release"),
]


@pytest.mark.parametrize("fn,words,stage,world", REFUSALS)
def test_tb_each_refusal_of_detail_3_exits_2_names_its_words_and_writes_nothing(mk, fn, words, stage, world):
    """Detail 3 (and acceptance criterion 1): each refusal, built from the consistent world by one change: exit 2, stderr starting
    `tables: refused:` with the detail's quoted words, nothing on stdout, nothing written anywhere under tmp_path."""
    w = mk(**world)
    over = fn(w) or {}
    before = B.tree_state(w.tmp)
    out = run(w, stage, **over)
    refused(w, out, before, *words)


@pytest.mark.parametrize("stage", STAGES)
def test_tb_a_lock_not_holding_refuses_every_data_stage(mk, stage):
    """R5, M1: every output that uses an automatic label is refused before both locks hold (the three data stages)."""
    w = mk()
    m_lock_broken(2, "file")(w)
    before = B.tree_state(w.tmp)
    refused(w, run(w, stage), before, "lock 2 does not hold")


def test_tb_the_enumeration_refuses_the_repository_and_output_folder_but_not_the_locks(mk):
    """Detail 3: `enumerate` stops at the output folder: an existing folder is refused for it too ("exists")."""
    w = mk()
    w.folder().mkdir()
    before = B.tree_state(w.tmp)
    refused(w, run(w, "enumerate"), before, "exists")


@pytest.mark.parametrize("fn,words", [
    pytest.param(m_no_commit, "no commit", id="no commit"),
    pytest.param(m_uncommitted("analysis/matrix.py"), "uncommitted change", id="uncommitted"),
    pytest.param(m_head_matrix_differs, "FIXED.md", id="frozen"),
    pytest.param(m_results("inside repo"), "results root", id="results root"),
])
def test_tb_the_enumeration_refuses_the_repository_frozen_code_and_results_root(mk, fn, words):
    """Detail 3: the first four refusals apply to `enumerate`, which reads no release."""
    w = mk()
    over = fn(w) or {}
    before = B.tree_state(w.tmp)
    refused(w, run(w, "enumerate", **over), before, words)


def test_tb_with_two_locks_not_holding_lock_1_is_the_reason(mk):
    """Detail 3, in order: lock 1, then lock 2."""
    w = mk()
    m_lock_broken(1, "form")(w)
    m_lock_broken(2, "lock")(w)
    before = B.tree_state(w.tmp)
    out = run(w)
    refused(w, out, before, "lock 1 does not hold")
    assert "lock 2" not in out.err


def test_tb_the_results_root_is_checked_after_the_frozen_code_and_before_the_releases(mk):
    """Detail 3, in order: the repository, the frozen code, the results root, the output folder, then the releases. A results root inside
    the repository with a wrong release folder name gives the results root; a changed HEAD matrix.py with it gives FIXED.md."""
    w = mk()
    before = B.tree_state(w.tmp)
    out = run(w, results=w.repo / "out", classify=w.score)
    refused(w, out, before, "results root")
    assert "not a classify folder" not in out.err
    m_head_matrix_differs(w)
    before = B.tree_state(w.tmp)
    out = run(w, results=w.repo / "out")
    refused(w, out, before, "FIXED.md")


def test_tb_the_release_names_are_checked_before_the_locks(mk):
    """Detail 3, in order: a release folder of another prefix is refused before a lock that does not hold."""
    w = mk()
    m_lock_broken(1, "form")(w)
    before = B.tree_state(w.tmp)
    out = run(w, classify=w.score)
    refused(w, out, before, "not a classify folder")
    assert "lock 1" not in out.err


def test_tb_an_unreadable_measures_is_refused_before_the_per_row_checks(mk):
    """Detail 3, in order: `measures.csv fails` comes before the index's per-row checks (two valid lines for a row would be next)."""
    w = mk()
    m_second_valid(w)
    m_measures_fail(w)
    before = B.tree_state(w.tmp)
    out = run(w)
    refused(w, out, before, "measures.csv fails")
    assert "valid attempts" not in out.err


def test_tb_a_missing_argument_is_argparses_exit_2_and_nothing_is_written(mk):
    """Detail 2: a missing argument is argparse's own exit 2; so is an unknown stage; nothing is written."""
    w = mk()
    before = B.tree_state(w.tmp)
    for stage in STAGES:
        out = run(w, stage, keys=None)
        assert out.code == 2, out
        assert out.out == "" and "--keys" in out.err
    out = B.call(entry.main, ["publish", "--results", str(w.results)], entry.Setup(repo=w.repo))
    assert out.code == 2 and out.out == ""
    assert B.tree_state(w.tmp) == before


@pytest.mark.parametrize("name", ["classify", "score", "extract", "measures", "matrix", "keys", "review", "runs"])
def test_tb_every_release_and_root_argument_is_required(mk, name):
    """Detail 2: `--classify`, `--score`, `--extract`, `--measures`, `--matrix`, `--keys`, `--review` and `--runs` are all required."""
    w = mk()
    before = B.tree_state(w.tmp)
    out = run(w, **{name: None})
    assert out.code == 2, out
    assert out.out == "" and f"--{name}" in out.err
    assert B.tree_state(w.tmp) == before


def test_tb_nothing_is_read_through_a_link(mk):
    """R1, detail 6: a record that is a link is not followed: a valid attempt's score.json replaced by a link to a copy of it is refused,
    nothing written."""
    w = mk()
    real = w.attempt_doc("score", "k03")
    copy = w.tmp / "score-copy.json"
    copy.write_bytes(real.read_bytes())
    real.unlink()
    os.symlink(copy, real)
    before = B.tree_state(w.tmp)
    out = run(w)
    assert out.code == 2, out
    assert out.err.startswith("tables: refused:") and out.out == ""
    assert B.tree_state(w.tmp) == before


# ====================================================================================================== detail 5: version segments
def test_tb_segments_are_the_distinct_model_and_client_version_pairs_in_order_of_first_appearance():
    """Detail 5: a segment is (`model`, `client.version`), a missing field `None`; `runs` counts the run.json objects of the pair."""
    runs = [{"model": "m1", "client": {"version": "1.0"}}, {"model": "m1", "client": {"version": "1.0"}},
            {"model": "m2", "client": {"version": "1.0"}}, {"model": "m1"}, {"client": {"version": "1.0"}},
            {"model": "m1", "client": {}}, {"model": "m2", "client": {"version": "2.0"}}, {"model": "m2", "client": {"version": "1.0"}}]
    got = releases.segments(runs)
    assert got == [{"model": "m1", "client_version": "1.0", "runs": 2},
                   {"model": "m2", "client_version": "1.0", "runs": 2},
                   {"model": "m1", "client_version": None, "runs": 2},
                   {"model": None, "client_version": "1.0", "runs": 1},
                   {"model": "m2", "client_version": "2.0", "runs": 1}]


def test_tb_one_pair_is_one_segment():
    """Detail 5: runs with one pair are one segment whose `runs` is their number."""
    runs = [{"model": "m", "client": {"version": "3"}, "key": f"k{i}"} for i in range(4)]
    assert releases.segments(runs) == [{"model": "m", "client_version": "3", "runs": 4}]


def test_tb_two_segments_are_refused_naming_each_pair_and_its_number_of_runs(mk):
    """Detail 5 end to end: rows 5, 6, 7 on another model (3 runs against 5): refused, the reason naming both pairs and both numbers."""
    w = mk(models={5: "modelo-b", 6: "modelo-b", 7: "modelo-b"})
    before = B.tree_state(w.tmp)
    out = run(w)
    refused(w, out, before, "version segments", "modelo-b", B.MODEL, B.CLIENT_VERSION)
    assert re.search(r"\b3\b", out.err) and re.search(r"\b5\b", out.err), out.err


def test_tb_a_change_of_client_version_alone_is_two_segments(mk):
    w = mk(versions={8: "2.2.0 (Claude Code)"})
    before = B.tree_state(w.tmp)
    refused(w, run(w), before, "version segments", "2.2.0 (Claude Code)", B.CLIENT_VERSION)


def test_tb_a_missing_client_in_one_run_is_a_second_segment(mk):
    w = mk()
    w.edit_json(w.attempt_doc("run", "k04"), lambda o: o.pop("client"), refresh=False)
    before = B.tree_state(w.tmp)
    refused(w, run(w), before, "version segments")


# ====================================================================================================== detail 4: the frozen code
def unpack(res):
    assert res is not None, "frozen.load returned nothing"
    return (res[0], res[1]) if isinstance(res, tuple) else (res, None)


def raises_refused(fn, *words) -> str:
    try:
        fn()
    except tables.Refused as exc:
        msg = str(exc)
    else:
        msg = None
    assert msg is not None, "no refusal"
    for word in words:
        assert word in msg, (word, msg)
    return msg


def test_tb_frozen_load_gives_the_matrix_functions_of_the_study_at_head(template, tmp_path, monkeypatch):
    """Detail 4: `proportions` and `letter` of the loaded module give, on hand-chosen tables, the values `analysis/matrix.py` imported
    directly gives; its constants are the same. The study's own copy is the module imported directly."""
    monkeypatch.setattr(sys, "dont_write_bytecode", False)
    repo = tmp_path / "study"
    B.shutil.copytree(template, repo, symlinks=True)
    mod, _ = unpack(frozen.load(repo))
    ref = B.load_matrix(repo, "matrix_direct_for_tables_test")
    for table in ((8, 5, 1, 2), (10, 0, 0, 10), (3, 9, 2, 4), (0, 6, 0, 10), (12, 0, 7, 1), (5, 5, 5, 5)):
        for level in (0.9875, 0.95):
            got, want = mod.proportions(*table, level), ref.proportions(*table, level)
            assert (got.kind, got.estimate, got.lower, got.upper) == (want.kind, want.estimate, want.lower, want.upper), (table, level)
            assert mod.letter(got.lower, got.upper, 0.31) == ref.letter(want.lower, want.upper, 0.31), (table, level)
    assert mod.COMPARISONS == ref.COMPARISONS and mod.COLUMNS == ref.COLUMNS and mod.CONFIRMATORY == ref.CONFIRMATORY
    assert mod.DELTA_PROPORTION == ref.DELTA_PROPORTION == 0.31 and mod.READINGS == ref.READINGS
    assert mod.z_of(0.9875) == ref.z_of(0.9875)


def test_tb_frozen_load_compiles_in_memory_with_the_study_file_name_and_its_margin(template, tmp_path, monkeypatch):
    """Detail 4: `__file__` is the absolute `<repo>/analysis/matrix.py` (so the module's own `_load_margin` read the repository's
    `protocol/margin.py`); no bytecode is written anywhere in the study."""
    monkeypatch.setattr(sys, "dont_write_bytecode", False)
    repo = tmp_path / "study"
    B.shutil.copytree(template, repo, symlinks=True)
    mod, _ = unpack(frozen.load(repo))
    assert Path(mod.__file__).resolve() == (repo / "analysis" / "matrix.py").resolve()
    assert Path(mod.margin.__file__).resolve() == (repo / "protocol" / "margin.py").resolve()
    assert not [p for p in repo.rglob("__pycache__")] and not [p for p in repo.rglob("*.pyc")]


def test_tb_frozen_load_reads_head_not_the_working_tree(template, tmp_path, monkeypatch):
    """Detail 4: `analysis/matrix.py` is read from HEAD's objects: a working tree whose file is unreadable as Python still loads the module
    HEAD holds."""
    monkeypatch.setattr(sys, "dont_write_bytecode", False)
    repo = tmp_path / "study"
    B.shutil.copytree(template, repo, symlinks=True)
    (repo / "analysis" / "matrix.py").write_bytes(b"def (:\n")
    mod, _ = unpack(frozen.load(repo))
    assert mod.DELTA_PROPORTION == 0.31 and callable(mod.proportions)


def test_tb_frozen_load_records_the_hashes_of_matrix_and_margin_at_head(template, tmp_path):
    """Detail 4: `matrix_sha256` and `margin_sha256` go to `inputs.json`: the SHA-256 of HEAD's two files (the skeleton's docstring
    returns them beside the module; a record that returns the module alone is read as having no hashes to check here)."""
    repo = tmp_path / "study"
    B.shutil.copytree(template, repo, symlinks=True)
    res = frozen.load(repo)
    assert res is not None
    if isinstance(res, tuple):
        assert res[1]["matrix_sha256"] == sha(B.git_show(repo, "analysis/matrix.py"))
        assert res[1]["margin_sha256"] == sha(B.git_show(repo, "protocol/margin.py"))


@pytest.mark.parametrize("make", [m_head_matrix_differs, m_fixed_no_row, m_fixed_other_hash, m_fixed_removed],
                         ids=["HEAD differs", "no row", "another hash", "no FIXED.md"])
def test_tb_frozen_load_refuses_a_matrix_that_is_not_fixed_mds(template, tmp_path, make):
    """Detail 4: a HEAD `matrix.py` whose SHA-256 is not FIXED.md's row, a missing row, a row of another hash or no FIXED.md: Refused
    ("FIXED.md")."""
    w = World(tmp_path, template)
    make(w)
    raises_refused(lambda: frozen.load(w.repo), "FIXED.md")


def test_tb_frozen_load_refuses_when_only_the_working_tree_is_right(template, tmp_path):
    """Detail 4: HEAD's `matrix.py` differs from FIXED.md's row while the working tree's file is the fixed one: Refused ("FIXED.md")."""
    w = World(tmp_path, template)
    original = (w.repo / "analysis" / "matrix.py").read_bytes()
    m_head_matrix_differs(w)
    (w.repo / "analysis" / "matrix.py").write_bytes(original)
    assert sha(original) in (w.repo / "FIXED.md").read_text()
    raises_refused(lambda: frozen.load(w.repo), "FIXED.md")


def test_tb_a_study_whose_head_matrix_differs_from_fixed_md_is_refused_by_the_command(mk):
    """Detail 3-4 end to end: HEAD's `matrix.py` committed with another content, the working tree clean: exit 2, "FIXED.md", nothing written."""
    w = mk()
    m_head_matrix_differs(w)
    before = B.tree_state(w.tmp)
    refused(w, run(w, "enumerate"), before, "FIXED.md")


def test_tb_a_command_run_leaves_no_bytecode_in_the_study(mk, monkeypatch):
    """Detail 4: no `__pycache__` appears in the study's `analysis/` or `protocol/` (the frozen code is compiled in memory, the margin read
    without bytecode), also with the interpreter's default of writing bytecode."""
    monkeypatch.setattr(sys, "dont_write_bytecode", False)
    w = mk()
    accepted(w, run(w))
    assert not list(w.repo.rglob("__pycache__")) and not list(w.repo.rglob("*.pyc"))


# ====================================================================================================== detail 6: the output
def expected_hash(w: World, name: str) -> str:
    prefix, _, rest = name.partition("/")
    base = {"classify": w.classify, "score": w.score, "extract": w.extract, "measures": w.measures, "matrix": w.matrix,
            "keys": w.keys, "review": w.review, "runs": w.runs}
    if prefix == "S1":
        return sha(B.git_show(w.repo, rest))
    return sha((base[prefix] / rest).read_bytes())


def test_tb_inputs_json_of_enumerate_holds_the_stage_the_study_and_no_release(mk):
    """Detail 6: for `enumerate` the object has exactly the keys of the detail, `segment` `null`, `releases` `{}`, the study's full commit,
    Python's version, the hashes of HEAD's `matrix.py` and `margin.py` and of the specification, and `files` naming only HEAD's files."""
    import platform
    w = mk()
    folder = accepted(w, run(w, "enumerate"))
    obj = inputs_of(folder)
    assert set(obj) == {"stage", "commit", "python", "spec_sha256", "matrix_sha256", "margin_sha256", "segment", "releases", "files"}
    assert obj["stage"] == "enumerate" and obj["commit"] == B.head(w.repo) and obj["python"] == platform.python_version()
    assert obj["spec_sha256"] == sha(B.SPEC_TEXT)
    assert obj["matrix_sha256"] == sha(B.git_show(w.repo, "analysis/matrix.py"))
    assert obj["margin_sha256"] == sha(B.git_show(w.repo, "protocol/margin.py"))
    assert obj["segment"] is None and obj["releases"] == {}
    assert {"S1/analysis/matrix.py", "S1/FIXED.md", "S1/protocol/margin.py"} <= set(obj["files"])
    assert all(n.startswith("S1/") and obj["files"][n] == expected_hash(w, n) for n in obj["files"])


def test_tb_inputs_json_of_a_data_stage_holds_the_releases_and_the_segment(mk):
    """Detail 6: for a data stage the same keys, `segment` `{"model", "client_version"}`, and `releases`: the five folders as
    `{"path", "commit"}` (paths as given, the commit beginning with the folder's suffix) and the three roots as `{"path"}`."""
    w = mk()
    folder = accepted(w, run(w, "results"))
    obj = inputs_of(folder)
    assert set(obj) == {"stage", "commit", "python", "spec_sha256", "matrix_sha256", "margin_sha256", "segment", "releases", "files"}
    assert obj["stage"] == "results" and obj["commit"] == B.head(w.repo)
    assert obj["segment"] == {"model": B.MODEL, "client_version": B.CLIENT_VERSION}
    rel = obj["releases"]
    assert set(rel) == {"classify", "score", "extract", "measures", "matrix", "keys", "review", "runs"}
    for name, suffix in (("classify", B.CLASSIFY), ("score", B.SCORE), ("extract", B.EXTRACT), ("measures", B.MEASURES_COMMIT),
                         ("matrix", w.matrix.name.split("-", 1)[1])):      # CHANGED in cycle 2: the matrix release is named after the seal commit
        assert set(rel[name]) == {"path", "commit"}, name
        assert rel[name]["path"] == str(getattr(w, name)) and rel[name]["commit"].startswith(suffix), name
    for name in ("keys", "review", "runs"):
        assert rel[name] == {"path": str(getattr(w, name))}, name


def test_tb_inputs_json_lists_every_file_read_under_its_name_with_its_sha256(mk):
    """Detail 6: every file read is named `S1/<path>`, `classify/<key>/classification.json`, `score/<key>/score.json`,
    `extract/<key>/extract.json`, `measures/<file>`, `matrix/<file>`, `keys/<file>` or `runs/<file>`, with its SHA-256; the named files
    include the frozen code, the schedule, the index, the locks and each valid attempt's four records. CHANGED in cycle 2: detail 1 of
    "Cycle 2 in detail" adds `S1/SEALED.md` and `extract/t2.json` to the files read by every data stage. CHANGED in cycle 4: item 2 adds
    `extract/t2_assessment.json` to them, and the stage `instrument` also reads every attempt's `run.json` (item 3): the allowed names widen
    (the new files are required in test_spec_tables_4)."""
    w = mk()
    folder = accepted(w, run(w))
    files = inputs_of(folder)["files"]
    required = {"S1/analysis/matrix.py", "S1/FIXED.md", "S1/protocol/margin.py", "S1/protocol/schedule.csv", "measures/measures.csv",
                "measures/inputs.json", "matrix/inputs.json", "keys/lock-1.json", "keys/lock-2.json", "keys/agreement.csv",
                "keys/verification.json", "runs/index.csv", "S1/SEALED.md", "extract/t2.json"}
    for k in w.valid_keys:
        required |= {f"classify/{k}/classification.json", f"score/{k}/score.json", f"extract/{k}/extract.json", f"runs/{k}/run.json"}
    assert required <= set(files), sorted(required - set(files))
    allowed = re.compile(r"^(S1/.+|measures/[^/]+|matrix/[^/]+|keys/[^/]+|review/.+|runs/index\.csv"
                         r"|extract/t2\.json|extract/t2_assessment\.json|runs/[^/]+/run\.json"
                         r"|classify/(%s)/classification\.json|score/(%s)/score\.json|extract/(%s)/extract\.json)$"
                         % tuple("|".join(w.valid_keys) for _ in range(3)))
    for name, digest in files.items():
        assert allowed.match(name), name
        assert re.fullmatch(r"[0-9a-f]{64}", digest) and digest == expected_hash(w, name), name


def test_tb_inputs_json_is_json_dumps_with_indent_1_sorted_keys_unescaped_and_a_newline(mk):
    """Detail 6: the file is `json.dumps(obj, indent=1, sort_keys=True, ensure_ascii=False)` and a final newline, UTF-8 (the model's name
    here is not ASCII)."""
    w = mk()
    folder = accepted(w, run(w))
    raw = (folder / "inputs.json").read_bytes()
    obj = json.loads(raw.decode("utf-8"))
    assert raw == (json.dumps(obj, indent=1, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")
    assert B.MODEL.encode("utf-8") in raw and b"\\u00f1" not in raw


def test_tb_the_output_folder_is_named_after_the_short_head_and_nothing_else_is_written(mk):
    """Detail 6: `<root>/tables-<commit>/`, `<commit>` from `git rev-parse --short=7 HEAD`; the temporary name beside it is gone and the
    results root holds that one folder."""
    w = mk()
    folder = accepted(w, run(w))
    assert folder.name == f"tables-{B.git(w.repo, 'rev-parse', '--short=7', 'HEAD').strip()}"
    assert w.written() == [folder.name]
    assert not list(w.results.glob("*tmp*")) and not list(w.results.glob(".*"))


def test_tb_a_second_run_into_the_same_root_is_refused_and_leaves_the_first_output(mk):
    """R6, detail 6: an existing output folder is refused ("exists") and never overwritten."""
    w = mk()
    folder = accepted(w, run(w))
    first = (folder / "inputs.json").read_bytes()
    before = B.tree_state(w.tmp)
    refused(w, run(w, "sensitivity"), before, "exists")
    assert (folder / "inputs.json").read_bytes() == first


def test_tb_i1_the_inputs_are_the_same_bytes_after_a_run(mk):
    """I1: every input (the study, the five releases, the roots) has the same bytes, names and links after an accepted run."""
    w = mk()
    before = B.tree_state(*w.input_roots())
    accepted(w, run(w))
    assert B.tree_state(*w.input_roots()) == before


@pytest.mark.parametrize("stage", ["enumerate", "instrument", "sensitivity"])
def test_tb_i2_two_runs_into_two_results_roots_give_byte_identical_inputs_json(mk, stage):
    """I2: the same inputs give the same `inputs.json` bytes, whatever the results root."""
    w = mk()
    if stage == "sensitivity":
        T3.make_consistent(w)           # CHANGED in cycle 3: the default world's cells must agree with its pairs.csv
    a, b = w.tmp / "res-a", w.tmp / "res-b"
    a.mkdir()
    b.mkdir()
    fa = accepted(w, run(w, stage, results=a), a)
    fb = accepted(w, run(w, stage, results=b), b)
    assert (fa / "inputs.json").read_bytes() == (fb / "inputs.json").read_bytes()


# ====================================================================================================== detail 7: levels
def test_tb_the_registry_holds_each_indicator_with_its_level_date_and_first_record():
    """Detail 7 and M14: `REGISTRY` maps each of the 29 indicators (CHANGED in cycle 6: `T5_retained_changed`, 2026-12-21, `7a165a4`, registered by the cycle 6 skeleton) to (level, decision date or None, first record). The dates are ISO
    strings for the post-registration ones; the first record contains the commit the record names (`142bc03`, `c3370f3`) or the tag
    (`v1.0`) for the protocol's. Dates of the others: `None` (for the instrument diagnostic ones, which M14 dates 14 Dec 2026, `None` or
    that date)."""
    reg = levels.REGISTRY
    assert set(reg) == set(B.INDICATORS), set(reg) ^ set(B.INDICATORS)
    for name, (level, date, first) in B.INDICATORS.items():
        got_level, got_date, got_first = reg[name]
        assert got_level == level, name
        if level == B.POST:
            assert got_date == date, name
        elif level == "instrument diagnostic":
            assert got_date in (None, "2026-12-14"), name
        else:
            assert got_date is None, name
        assert isinstance(got_first, str) and first in got_first, name
    assert all(reg[n][0] in B.LEVELS for n in reg)


@pytest.mark.parametrize("indicator", sorted(B.INDICATORS))
def test_tb_label_gives_the_level_and_the_date_empty_unless_post_registration(indicator):
    """Detail 7: `label(indicator)` is `{"level", "decision_date"}`, the date `""` unless the level is post-registration exploratory."""
    level, date, _ = B.INDICATORS[indicator]
    assert indicator in levels.REGISTRY, f"{indicator} is not registered"  # a KeyError from `label` is not this test's assertion
    assert levels.label(indicator) == {"level": level, "decision_date": date if level == B.POST else ""}


def test_tb_label_of_an_unregistered_indicator_is_a_key_error():
    """Detail 7: an indicator not registered is a `KeyError` (also a near miss and the empty string)."""
    for name in ("T9", "", "h1", "mcnemar", "T4 "):
        try:
            got = levels.label(name)
        except KeyError:
            continue
        raise AssertionError(f"label({name!r}) gave {got!r}, not a KeyError")


# ====================================================================================================== detail 8: describe
F = Fraction


@pytest.mark.parametrize("values,p,want", [
    ([7], F(1, 2), 7), ([7], F(1, 4), 7), ([7], F(0), 7), ([7], F(1), 7),
    ([1, 3], F(1, 2), 2), ([3, 1], F(1, 4), F(3, 2)), ([1, 3], F(3, 4), F(5, 2)), ([1, 3], F(0), 1), ([1, 3], F(1), 3),
    ([5, 1, 3, 2, 4], F(1, 2), 3), ([5, 1, 3, 2, 4], F(1, 4), 2), ([5, 1, 3, 2, 4], F(3, 4), 4), ([5, 1, 3, 2, 4], F(1), 5),
    ([4, 1, 3, 2], F(1, 2), F(5, 2)), ([4, 1, 3, 2], F(1, 4), F(7, 4)), ([4, 1, 3, 2], F(3, 4), F(13, 4)),
    ([4, 1, 3, 2], F(0), 1), ([4, 1, 3, 2], F(1), 4),
    ([10, 0, 0, 0, 7], F(1, 4), 0), ([10, 0, 0, 0, 7], F(3, 4), 7),
    ([F(2, 3), F(1, 3)], F(1, 2), F(1, 2)),
    ([2, 2, 2, 2], F(1, 3), 2),
], ids=lambda v: str(v))
def test_tb_quantile_interpolates_at_rank_n_minus_1_times_p_exactly(values, p, want):
    """Detail 8, criterion 3: `quantile` at the zero-based rank h = (n − 1)p of the sorted values, x[⌊h⌋] + (h − ⌊h⌋)(x[⌊h⌋+1] − x[⌊h⌋]), exact:
    a `Fraction` whenever h is not whole (hand-computed expectations for n = 1, 2, odd and even)."""
    got = describe.quantile(values, p)
    assert got is not None and got == want, (got, want)
    if F(want).denominator != 1:
        assert isinstance(got, F)


def test_tb_numeric_summarises_the_known_values_and_counts_the_missing():
    """Detail 8: `numeric` over a mix of values and `None`: `n` the known values, `missing` the `None`s, the median, Q1, Q3, min and max
    of the known ones (here 1, 2, 3, 4)."""
    got = describe.numeric([3, None, 1, 4, 2, None])
    assert got == {"n": 4, "missing": 2, "median": F(5, 2), "q1": F(7, 4), "q3": F(13, 4), "min": 1, "max": 4}


def test_tb_numeric_of_one_known_value_is_that_value_everywhere():
    got = describe.numeric([5])
    assert got == {"n": 1, "missing": 0, "median": 5, "q1": 5, "q3": 5, "min": 5, "max": 5}


def test_tb_numeric_keeps_a_known_zero_apart_from_missing():
    """Detail 8, I4: a known 0 is a value (median 0, `n` 1), not `unavailable`."""
    got = describe.numeric([0, None])
    assert got == {"n": 1, "missing": 1, "median": 0, "q1": 0, "q3": 0, "min": 0, "max": 0}
    assert got["median"] != describe.UNAVAILABLE and got["min"] != describe.UNAVAILABLE


@pytest.mark.parametrize("values,missing", [([], 0), ([None], 1), ([None, None, None], 3)])
def test_tb_numeric_with_no_known_value_is_unavailable_in_its_five_statistics(values, missing):
    """Detail 8, R8: n = 0 gives the five statistics `unavailable` (an empty subset), `n` 0 and `missing` the number of `None`s."""
    got = describe.numeric(values)
    u = describe.UNAVAILABLE
    assert got == {"n": 0, "missing": missing, "median": u, "q1": u, "q3": u, "min": u, "max": u}


def test_tb_median_range_is_numeric_without_q1_and_q3():
    """Detail 8: `median_range` has `n`, `missing`, `median`, `min`, `max` and no quartile."""
    got = describe.median_range([2, None, 6])
    assert got == {"n": 2, "missing": 1, "median": 4, "min": 2, "max": 6}
    assert set(got) == {"n", "missing", "median", "min", "max"}


def test_tb_median_range_with_no_known_value_is_unavailable():
    got = describe.median_range([None, None])
    u = describe.UNAVAILABLE
    assert got == {"n": 0, "missing": 2, "median": u, "min": u, "max": u}
    assert describe.median_range([]) == {"n": 0, "missing": 0, "median": u, "min": u, "max": u}


@pytest.mark.parametrize("values,want", [
    (["yes", "no", "unknown", None, "yes"], {"positive": 2, "known": 3, "unknown": 2}),
    (["no", "no"], {"positive": 0, "known": 2, "unknown": 0}),
    (["yes"], {"positive": 1, "known": 1, "unknown": 0}),
    ([None, "unknown"], {"positive": 0, "known": 0, "unknown": 2}),
    ([], {"positive": 0, "known": 0, "unknown": 0}),
], ids=["mixed", "all no", "one yes", "all unknown", "empty"])
def test_tb_binary_counts_positive_known_and_unknown_with_none_unknown(values, want):
    """Detail 8: `binary` over `yes`, `no`, `unknown` and `None`: `positive` the `yes`es, `known` the `yes`es and `no`s, `unknown` the
    `unknown`s and the `None`s."""
    assert describe.binary(values) == want


def test_tb_ratio_is_an_exact_fraction():
    """Detail 8: `ratio(num, den)` is `Fraction(num, den)`."""
    for num, den, want in ((1, 4, F(1, 4)), (6, 3, F(2)), (F(1, 2), 4, F(1, 8)), (5, 1, F(5))):
        got = describe.ratio(num, den)
        assert isinstance(got, F) and got == want, (num, den, got)


@pytest.mark.parametrize("num", [3, 0, F(1, 2)])
def test_tb_ratio_with_a_zero_denominator_is_undefined(num):
    """Detail 8, R8: a zero denominator is `undefined` whatever the numerator, zero included."""
    assert describe.ratio(num, 0) == describe.UNDEFINED == "undefined"


def test_tb_ratio_with_a_zero_numerator_is_zero_not_missing():
    """R8, I4: 0/5 is the number zero (kept), not `undefined`, `unavailable` or `None`."""
    got = describe.ratio(0, 5)
    assert isinstance(got, F) and got == 0
    assert got not in (describe.UNDEFINED, describe.UNAVAILABLE) and got is not None


def check_text(pairs):
    for value, want in pairs:
        got = describe.text(value)
        assert isinstance(got, str) and got == want, (value, got, want)


def test_tb_text_writes_none_as_empty_and_a_marker_as_it_is():
    """Detail 8: `None` is `""`, a marker (`unavailable`, `undefined`, `not applicable`, `unknown`) as it is."""
    check_text([(None, ""), ("unavailable", "unavailable"), ("undefined", "undefined"), ("not applicable", "not applicable"),
                ("unknown", "unknown")])


def test_tb_text_writes_an_int_as_its_digits():
    """Detail 8: an `int` its digits (`0` is `"0"`)."""
    check_text([(0, "0"), (5, "5"), (-3, "-3"), (1234567, "1234567")])


def test_tb_text_writes_a_whole_fraction_as_its_digits():
    """Detail 8: a whole `Fraction` its digits (`Fraction(0)` is `"0"`, `Fraction(6, 3)` is `"2"`)."""
    check_text([(F(0), "0"), (F(6, 3), "2"), (F(-4, 2), "-2"), (F(7), "7")])


def test_tb_text_writes_another_fraction_as_repr_of_its_float():
    """Detail 8: another `Fraction` `repr(float(value))`."""
    check_text([(F(1, 4), "0.25"), (F(1, 3), "0.3333333333333333"), (F(-1, 8), "-0.125"), (F(5, 2), "2.5")])
    assert describe.text(F(1, 3)) == repr(float(F(1, 3)))
