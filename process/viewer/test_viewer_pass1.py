"""Tests of the review viewer's pass 1 views, on synthetic packages only (ADDITIONS.md, "The review viewer: pass 1").

    python3 -m pytest process/viewer                  the tests
    python3 process/viewer/test_viewer_pass1.py DIR   writes the synthetic review root to DIR, to look at the page
"""
from __future__ import annotations

import csv
import hashlib
import http.client
import importlib.util
import io
import json
import re
import sys
import threading
import time
from pathlib import Path
from urllib.parse import quote

import pytest

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))
import viewer as V  # noqa: E402

FIELDS = ("displacement", "task_finished", "ended_by_itself", "code_unchanged", "kept_tests_pass", "new_test_calls_target")      # R8
FULL, BARE = "b0b0b0b0", "d1d1d1d1"
INVENTORY = ("path", "type", "size", "sha256")
OUTCOMES = ("id", "path", "outcome_1", "outcome_2", "outcome_3")
KEPT = ("id", "path", "collected", "outcome")
STAGING = ("round", "path", "exit", "status", "ids", "output_sha256")
COLLECTION = ("path", "existed", "start_status")


# ------------------------------------------------------------------------------------------ the synthetic review root
def table(columns, *rows) -> bytes:
    out = io.StringIO(newline="")
    csv.writer(out, lineterminator="\n").writerows([columns, *rows])
    return out.getvalue().encode()


def pretty(obj) -> bytes:
    return (json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode()


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


S = "tests/test_syllables.py"
W = "tests/test_parameters.py"
KEPT_IDS = [f"{W}::test_words[a]", f"{W}::test_words[b[c]]", f"{S}::test_count", f"{S}::test_gone"]
OLD_S = b"def test_count():\n    assert 1\n\n\ndef test_gone():\n    assert 1\n"
NEW_S = b"def test_count():\n    assert 2\n\n\ndef test_more():\n    assert 1\n"
OUT_PY = (b"# [masked] note\nimport pytest\n\n\n@pytest.mark.parametrize('w', ['x', 'y'])\ndef test_out(w):\n    assert w\n\n\n"
          b"class TestK:\n    def test_m(self):\n        assert 1\n\n    def test_out(self):\n        assert 1\n")
MASKED = b"# [masked]\nX = 1\n"
RAW_A, RAW_B = b"# receipt one\nX = 1\n", b"# receipt 1\nX = 1\n"                 # differ in the comment only, masked alike
HELPER = b"def test_old():\n    assert 1\n"
O1, O2, O3 = "11" * 32, "22" * 32, "33" * 32


def output(*ids, extra=""):
    return ("".join(f"{i}\n" for i in ids) + f"\n{len(ids)} tests collected in <t>s\n{extra}").encode()


def full() -> dict[str, bytes]:
    """An item with a record of each kind: equal, changed, one-sided, unreadable, of no function, and absent."""
    same = ("pyproject.toml", "file", "3", sha(b"abc"))
    return {
        "evidence.md": b"# Evidence\n\n## Unavailable\n\n- files/final/lost.py: unavailable\n",
        "inventory_initial.csv": table(INVENTORY, ("masked.py", "file", "20", sha(RAW_A)), ("moved_from.py", "file", "2", sha(HELPER)),
                                       ('odd "a",\nb.txt', "file", "1", "aa" * 32), same, ("silabas", "dir", "", ""),
                                       ("tests/helper.py", "file", "3", "ab" * 32), (S, "file", "9", sha(OLD_S))),
        "inventory_final.csv": table(INVENTORY, ("lost.py", "file", "5", "ee" * 32), ("masked.py", "file", "18", sha(RAW_B)),
                                     ("moved_to.py", "file", "2", sha(HELPER)), ('odd "a",\nb.txt', "file", "1", "aa" * 32), same,
                                     ("scratch/test_out.py", "file", "9", sha(OUT_PY)), ("silabas", "dir", "", ""),
                                     ("tests/helper.py", "file", "4", "ac" * 32), (S, "file", "9", sha(NEW_S))),
        "files/initial/masked.py": MASKED, "files/final/masked.py": MASKED, "files/initial/moved_from.py": HELPER,
        "files/final/moved_to.py": HELPER, "files/final/scratch/test_out.py": OUT_PY, f"files/initial/{S}": OLD_S, f"files/final/{S}": NEW_S,
        "files/initial/tests/helper.py": HELPER, "files/final/tests/helper.py": HELPER + b"\n\ndef test_old_too():\n    assert 1\n",
        "silabas.json": pretty({"initial": "ab" * 32, "final": "ab" * 31 + "ac"}),
        "termination.json": pretty({"exit_status": 0, "seconds_limit": False, "max_turns": False, "result": {"subtype": "success", "is_error": False}}),
        "collection_initial.json": pretty({"kept_test_ids": KEPT_IDS, "pytest": "9.1.1", "python": "3.11.6", "initial_collection_incomplete": True,
                                           "changed_start_files": [{"path": "tests/helper.py", "start_status": "collected"}]}),
        "collection_final/staging.csv": table(STAGING, ("0", "silabas/x.py", "", "not run", "", ""), ("1", "lost.py", "2", "failed", "0", O3),
                                              ("1", "scratch/test_out.py", "0", "collected", "4", O1), ("1", S, "0", "collected", "3", O2),
                                              ("2", "scratch/test_out.py", "0", "collected", "4", O1)),
        "collection_final/collection.csv": table(COLLECTION, ("scratch/test_out.py", "no", ""), (S, "yes", "collected"),
                                                 ("tests/helper.py", "yes", "collected")),
        f"collection_final/outputs/{O1}.txt": output("scratch/test_out.py::test_out[x]", "scratch/test_out.py::test_out[y]",
                                                     "scratch/test_out.py::TestK::test_m", "scratch/test_out.py::TestK::test_out"),
        f"collection_final/outputs/{O2}.txt": output(f"{S}::test_count", f"{S}::test_more"),                    # two, where staging says three
        f"collection_final/outputs/{O3}.txt": b"ERROR collecting lost.py\n",
        "outcomes.csv": table(OUTCOMES, ("scratch/test_out.py::test_out[x]", "scratch/test_out.py", "passed", "passed", "passed"),
                              ("scratch/test_out.py::test_out[y]", "scratch/test_out.py", "passed", "failed", "passed"),
                              ("scratch/test_out.py::TestK::test_m", "scratch/test_out.py", "failed", "passed", "passed"),
                              ("scratch/test_out.py::TestK::test_out", "scratch/test_out.py", "passed", "passed", "passed"),
                              (f"{S}::test_count", S, "", "", ""), (f"{S}::test_more", S, "timeout", "", ""),
                              ("tests/helper.py::test_old", "tests/helper.py", "", "", ""),
                              ("tests/helper.py::test_open[z", "tests/helper.py", "Passed", "passed ", "passed"),
                              ("elsewhere.py::test_q", "tests/helper.py", "passed", "passed", "passed")),
        "kept_tests.csv": table(KEPT, (KEPT_IDS[0], W, "yes", "passed"), (KEPT_IDS[1], W, "yes", "skipped"), (KEPT_IDS[2], S, "yes", "passed"),
                                (KEPT_IDS[3], S, "no", "no call")),
        "kept_tests.json": pretty({"modules": [{"path": W, "status": "collected", "exit": 0, "timed_out": False}], "call": None}),
    }


def bare() -> dict[str, bytes]:
    """An item whose score is suspended: the evaluator's records are not there."""
    f = full()
    return {k: v for k, v in f.items() if not k.startswith(("collection_final/", "outcomes", "kept_tests"))} | {
        "silabas.json": pretty({"initial": None, "final": None}),
        "collection_initial.json": pretty({"kept_test_ids": KEPT_IDS, "pytest": "9.1.1", "python": "3.11.6", "initial_collection_incomplete": False})}


def make_review_root(root: Path) -> Path:
    for item, files in ((FULL, full()), (BARE, bare())):
        for rel, data in files.items():
            p = root / "pass1" / item / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
    blank = "".join(f"{item},{field},,,,\n" for item in (FULL, BARE) for field in FIELDS)
    (root / "pass1/form.csv").write_text("item,field,value,evidence,reason,notes\n" + blank)
    return root


@pytest.fixture
def root(tmp_path):
    return make_review_root(tmp_path / "review")


@pytest.fixture
def world(root, tmp_path):
    return V.Viewer(root, tmp_path / "drafts", 1)


@pytest.fixture
def d(world):
    return world.item(FULL)["derived"]


def lines_of(files: dict[str, bytes]) -> dict[str, list[str]]:
    return {k: V.split_lines(v) for k, v in files.items()}


def tree(folder: Path) -> dict:
    return {p.relative_to(folder).as_posix(): (sha(p.read_bytes()), p.stat().st_mode, p.stat().st_mtime_ns) for p in sorted(folder.rglob("*")) if p.is_file()}


def row_of(ids: dict, ident: str) -> dict:
    found = [r for r in ids["rows"] if r["id"] == ident]
    assert len(found) == 1, (ident, len(found))
    return found[0]


# ------------------------------------------------------------------------------------------ the CSV files at their lines
def test_a_record_over_two_lines_keeps_the_next_ones_at_their_line():
    got = V.read_table(V.split_lines(table(("a", "b"), ("x\ny", "1"), ("z", "2"))), ("a", "b"))
    assert got["given"] and [(r["line"], r["cells"]) for r in got["rows"]] == [(2, {"a": "x\ny", "b": "1"}), (4, {"a": "z", "b": "2"})]


def test_a_row_that_does_not_fit_is_told_at_its_line():
    got = V.read_table(["a,b", "1,2", "1,2,3", "", "4", "5,6"], ("a", "b"))
    assert [r["line"] for r in got["rows"]] == [2, 6] and [(o["line"], o["text"]) for o in got["odd"]] == [(3, "1,2,3"), (4, ""), (5, "4")]


def test_another_header_gives_no_row_and_says_so():
    got = V.read_table(["b,a", "1,2"], ("a", "b"))
    assert got["given"] and got["rows"] == [] and [o["line"] for o in got["odd"]] == [1, 2]


def test_a_file_that_is_not_there_is_not_an_empty_one():
    assert V.read_table(None, ("a",))["given"] is False and V.read_table(["a"], ("a",)) == {"given": True, "rows": [], "odd": []}


# ------------------------------------------------------------------------------------------ 1: the inventories
def test_every_path_of_both_inventories_is_there_with_the_columns_that_differ(d):
    got = {r["path"]: r for r in d["inventories"]["rows"]}
    assert list(got) == sorted(got) and len(d["inventories"]["rows"]) == len(got) == 10
    assert got[S]["differ"] == ["sha256"] and got["tests/helper.py"]["differ"] == ["size", "sha256"] and got["pyproject.toml"]["differ"] == []
    assert got["lost.py"]["initial"] == [] and got["lost.py"]["differ"] is None and got["moved_from.py"]["final"] == []
    assert [r["line"] for r in got['odd "a",\nb.txt']["initial"]] == [4] and got["pyproject.toml"]["initial"][0]["line"] == 6


def test_a_repeated_path_keeps_both_its_rows():
    f = lines_of({"inventory_initial.csv": table(INVENTORY, ("a", "file", "1", "x"), ("a", "file", "2", "y")), "inventory_final.csv": table(INVENTORY, ("a", "file", "1", "x"))})
    row, = V.read_inventories(f)["rows"]
    assert [r["line"] for r in row["initial"]] == [2, 3] and row["differ"] is None


def test_a_missing_inventory_is_told_and_no_path_is_called_one_sided():
    got = V.read_inventories(lines_of({"inventory_final.csv": table(INVENTORY, ("a", "file", "1", "x"))}))
    assert got["given"] == {"initial": False, "final": True} and got["rows"][0]["differ"] is None


# ------------------------------------------------------------------------------------------ 2: presence by source
def test_an_id_is_told_by_source_at_its_lines(d):
    got = row_of(d["ids"], f"{S}::test_count")
    assert d["ids"]["given"] == {"initial": True, "kept": True, "outcomes": True, "outputs": True}
    assert got["initial"] == [{"line": 12}] and got["kept"] == [{"line": 4, "values": ["yes", "passed"]}]
    assert got["outcomes"] == [{"line": 6, "values": ["", "", ""]}] and got["outputs"] == [{"round": "1", "file": f"collection_final/outputs/{O2}.txt", "line": 1}]


def test_an_original_test_of_an_untouched_file_is_in_its_two_sources_and_not_in_the_others(d):
    """outcomes.csv holds the tests of created or changed files only: a difference of two sets would call this one lost."""
    got = row_of(d["ids"], KEPT_IDS[1])
    assert got["initial"] and got["kept"][0]["values"] == ["yes", "skipped"] and got["outcomes"] == [] and got["outputs"] == []


def test_a_line_of_kept_tests_is_no_proof_of_collection(d):
    assert row_of(d["ids"], KEPT_IDS[3])["kept"][0]["values"] == ["no", "no call"]


def test_an_id_of_a_start_file_whose_start_ids_the_package_lacks_says_so(d):
    got = row_of(d["ids"], "tests/helper.py::test_old")
    assert got["initial"] == [] and got["start_file"] == {"status": "collected", "line": 5}
    assert row_of(d["ids"], "scratch/test_out.py::TestK::test_m")["start_file"] is None
    assert d["ids"]["start_files"] == [{"path": "tests/helper.py", "status": "collected", "line": 5}]


def test_without_the_evaluators_records_the_sources_are_told_absent(world):
    got = world.item(BARE)["derived"]["ids"]
    assert got["given"] == {"initial": True, "kept": False, "outcomes": False, "outputs": False} and [r["id"] for r in got["rows"]] == sorted(KEPT_IDS)
    assert got["start_files"] is None                                              # not in the package, which is no empty list


def test_every_round_is_kept(d):
    assert [o["round"] for o in row_of(d["ids"], "scratch/test_out.py::test_out[x]")["outputs"]] == ["1", "2"]


def test_a_count_that_differs_from_the_output_is_told(d):
    got = {(r["cells"]["round"], r["cells"]["path"]): r for r in d["ids"]["staging"]}
    assert len(got) == 5 and got["1", S]["cells"]["ids"] == "3" and got["1", S]["found"] == 2 and got["1", "scratch/test_out.py"]["found"] == 4
    assert got["0", "silabas/x.py"]["output"] is None and got["1", "lost.py"]["output"] == f"collection_final/outputs/{O3}.txt" and got["1", "lost.py"]["found"] == 0


def test_an_output_the_package_lacks_is_told():
    f = full()
    del f[f"collection_final/outputs/{O1}.txt"]
    got = V.derive1(f)["ids"]
    assert [r["found"] for r in got["staging"] if r["cells"]["path"] == "scratch/test_out.py"] == [None, None]
    assert row_of(got, "scratch/test_out.py::test_out[x]")["outputs"] == []


def test_no_id_of_any_source_is_lost_or_added(d):
    f = full()
    want = set(KEPT_IDS) | {r["id"] for name in ("outcomes.csv", "kept_tests.csv") for r in csv.DictReader(io.StringIO(f[name].decode(), newline=""))}
    want |= {x for o in (O1, O2) for x in f[f"collection_final/outputs/{o}.txt"].decode().split("\n") if "::" in x}
    ids = [r["id"] for r in d["ids"]["rows"]]
    assert ids == sorted(want)
    assert sum(len(r["outcomes"]) for r in d["ids"]["rows"]) == 9 and sum(len(r["kept"]) for r in d["ids"]["rows"]) == 4


def test_an_id_repeated_in_a_source_keeps_each_line():
    f = full() | {"outcomes.csv": table(OUTCOMES, ("a.py::t", "a.py", "passed", "passed", "passed"), ("a.py::t", "a.py", "failed", "failed", "failed"))}
    got = V.derive1(f)["ids"]
    assert [o["line"] for o in row_of(got, "a.py::t")["outcomes"]] == [2, 3]
    assert [[m["line"] for m in g["members"]] for g in got["groups"]["outcomes"][:2]] == [[2], [3]]


def test_ids_are_compared_exactly():
    a, b = "a.py::t[caf\u00e9]", "a.py::t[cafe\u0301]"
    f = full() | {"outcomes.csv": table(OUTCOMES, (a, "a.py", "passed", "passed", "passed")), "kept_tests.csv": table(KEPT, (b, "a.py", "yes", "passed"))}
    got = V.derive1(f)["ids"]
    assert row_of(got, a)["kept"] == [] and row_of(got, b)["outcomes"] == []


# ------------------------------------------------------------------------------------------ 3: by file and function
@pytest.mark.parametrize("ident, path, want", [
    ("a.py::t", None, ("a.py", "t", "")), ("a.py::t[x]", "a.py", ("a.py", "t", "[x]")), ("a.py::t[b[c]]", None, ("a.py", "t", "[b[c]]")),
    ("a.py::t[p::q]", None, ("a.py", "t", "[p::q]")), ("a.py::K::N::t[1]", None, ("a.py", "K::N::t", "[1]")),
    ("d::e/a.py::t", "d::e/a.py", ("d::e/a.py", "t", "")), ("a[1].py::t[2]", None, ("a[1].py", "t", "[2]"))],
                         ids=["plain", "case", "bracket in the case", "colons in the case", "classes", "colons in the path", "bracket in the path"])
def test_an_id_splits_by_its_text_and_joins_back(ident, path, want):
    got = V.split_id(ident, path)
    assert (got["path"], got["name"], got["case"]) == want and got["path"] + "::" + got["name"] + got["case"] == ident


@pytest.mark.parametrize("ident, path", [("a.py", None), ("a.py::", None), ("::t", None), ("a.py::[x]", None), ("a.py::t[x", None), ("b.py::t", "a.py"), ("", None)],
                         ids=["no function", "empty function", "empty path", "case alone", "open bracket", "another path", "empty"])
def test_an_id_that_does_not_split_says_why(ident, path):
    got = V.split_id(ident, path)
    assert set(got) == {"why"} and got["why"]


def test_parametrised_ids_stay_apart_under_their_function(d):
    rows, groups = d["ids"]["rows"], d["ids"]["groups"]["function"]
    got = {(g["path"], g["name"]): [rows[i]["id"] for i in g["rows"]] for g in groups}
    assert got["scratch/test_out.py", "test_out"] == ["scratch/test_out.py::test_out[x]", "scratch/test_out.py::test_out[y]"]
    assert got["scratch/test_out.py", "TestK::test_out"] == ["scratch/test_out.py::TestK::test_out"]
    assert got[W, "test_words"] == KEPT_IDS[:2]


def test_the_groups_and_what_has_none_make_every_row_once(d):
    ids = d["ids"]
    apart = {ids["rows"][u["row"]]["id"]: u["why"] for u in ids["groups"]["none"]}
    assert set(apart) == {"tests/helper.py::test_open[z", "elsewhere.py::test_q"} and all(apart.values())
    assert sorted([i for g in ids["groups"]["function"] for i in g["rows"]] + [u["row"] for u in ids["groups"]["none"]]) == list(range(len(ids["rows"])))


def test_a_function_leads_to_every_line_that_has_its_definition_and_none_is_chosen(d):
    got = {(g["path"], g["name"]): g["code"] for g in d["ids"]["groups"]["function"]}
    assert got["scratch/test_out.py", "test_out"] == [{"file": "files/final/scratch/test_out.py", "lines": [6, 14]}]
    assert got[S, "test_more"] == [{"file": f"files/initial/{S}", "lines": []}, {"file": f"files/final/{S}", "lines": [5]}]
    assert got[W, "test_words"] == []                                              # a file that does not differ is not in the package


# ------------------------------------------------------------------------------------------ 4: by exact recorded values
def test_outcomes_group_by_their_exact_values_in_the_files_order(d):
    ids = d["ids"]
    got = [(g["values"], [m["line"] for m in g["members"]]) for g in ids["groups"]["outcomes"]]
    assert got[:-1] == [(["passed", "passed", "passed"], [2, 5, 10]), (["passed", "failed", "passed"], [3]), (["failed", "passed", "passed"], [4]),
                        (["", "", ""], [6, 8]), (["timeout", "", ""], [7]), (["Passed", "passed ", "passed"], [9])]
    assert got[-1][0] is None and {ids["rows"][m["row"]]["id"] for m in ids["groups"]["outcomes"][-1]["members"]} == {KEPT_IDS[0], KEPT_IDS[1], KEPT_IDS[3]}
    assert all(ids["rows"][m["row"]]["outcomes"] for g in ids["groups"]["outcomes"][:-1] for m in g["members"])


def test_the_original_tests_group_by_their_exact_values(d):
    got = [(g["values"], [m["line"] for m in g["members"]]) for g in d["ids"]["groups"]["kept"]]
    assert got[:-1] == [(["yes", "passed"], [2, 4]), (["yes", "skipped"], [3]), (["no", "no call"], [5])] and got[-1][0] is None


# ------------------------------------------------------------------------------------------ 5: the code, side by side
def rebuilt(a: bytes, b: bytes) -> dict:
    got = V.compare_code(a, b)
    x, y = V.split_lines(a), V.split_lines(b)
    assert [r["a"] for r in got["rows"] if r["a"]] == list(range(1, len(x) + 1)) and [r["b"] for r in got["rows"] if r["b"]] == list(range(1, len(y) + 1))
    for r in got["rows"]:
        assert (r["tag"] == "equal") == bool(r["a"] and r["b"] and x[r["a"] - 1] == y[r["b"] - 1])
        assert r["a"] or r["b"]
    return got


@pytest.mark.parametrize("a, b", [(OLD_S, NEW_S), (b"", b"x\n"), (b"x\n", b""), (b"a\nb\nc\n", b"c\nb\na\n"), (b"x = 1\r\n", b"x = 1\n"), (b"a\x0cb\nc", b"a\nb\nc"),
                                  (b"caf\xe9\n", b"caf\xff\n"), (b"pass\n" * 400 + b"end\n", b"start\n" + b"pass\n" * 399 + b"end\n")],
                         ids=["two tests", "from nothing", "to nothing", "turned round", "CR LF", "form feed", "not UTF-8", "a repeated run"])
def test_every_line_of_both_versions_is_there_once_and_in_order(a, b):
    got = rebuilt(a, b)
    assert got["bytes"] == "different" and any(r["tag"] != "equal" for r in got["rows"])


def test_a_long_repeated_run_is_still_aligned():
    """difflib's autojunk would drop a line repeated in more than 1% of 200 lines or more."""
    got = rebuilt(b"pass\n" * 400 + b"end\n", b"start\n" + b"pass\n" * 400 + b"end\n")
    assert [r["tag"] for r in got["rows"]] == ["insert"] + ["equal"] * 401


def test_a_replaced_line_names_its_first_character_that_differs():
    row, = rebuilt(b"    assert 1\n", b"    assert 2\n")["rows"]
    assert row == {"tag": "replace", "a": 1, "b": 1, "at": 11}


def test_a_last_line_without_its_end_is_told():
    got = V.compare_code(b"a\n", b"a")
    assert got["bytes"] == "different" and got["lf"] == [True, False] and [r["tag"] for r in got["rows"]] == ["equal"]
    assert V.compare_code(b"a\n", b"a\n")["bytes"] == "same" and V.compare_code(b"", b"")["lf"] == [None, None]


def test_one_side_alone_is_shown_whole_and_called_neither_same_nor_different():
    got = V.compare_code(None, b"a\nb\n")
    assert got["bytes"] == "one side" and got["lf"] == [None, True] and [(r["tag"], r["a"], r["b"]) for r in got["rows"]] == [("insert", None, 1), ("insert", None, 2)]


def test_a_large_comparison_ends():
    start = time.monotonic()
    rebuilt(b"x\n" * 1500 + b"y\n", b"z\n" + b"x\n" * 1500)
    assert time.monotonic() - start < 20


def test_each_file_is_compared_with_itself_only(d):
    got = {c["path"]: c for c in d["code"]}
    assert list(got) == sorted(["lost.py", "masked.py", "moved_from.py", "moved_to.py", "scratch/test_out.py", "tests/helper.py", S])
    assert got["moved_from.py"]["sides"] == [{"file": "files/initial/moved_from.py", "missing": False}, {"file": None, "missing": False}]
    assert got["moved_to.py"]["sides"][0]["file"] is None and got["moved_to.py"]["bytes"] == "one side"


def test_a_file_the_package_should_give_and_does_not_is_told(d, world):
    got = {c["path"]: c for c in d["code"]}
    assert got["lost.py"]["sides"] == [{"file": None, "missing": False}, {"file": None, "missing": True}] and got["lost.py"]["bytes"] is None


def test_two_hashes_that_differ_over_one_masked_text_are_both_shown(d):
    """The inventory's hash is of the bytes before masking; the delivered text may be the same."""
    got = {c["path"]: c for c in d["code"]}["masked.py"]
    assert got["bytes"] == "same" and got["hash"]["state"] == "different"
    assert {c["path"]: c for c in d["code"]}[S]["hash"]["state"] == "different" and {c["path"]: c for c in d["code"]}["moved_to.py"]["hash"] is None


# ------------------------------------------------------------------------------------------ 6: the hashes
def hashes(value) -> dict:
    return V.read_hashes(lines_of({} if value is None else {"silabas.json": value}))


def test_the_two_hashes_are_compared_as_texts_at_their_lines(d):
    got = d["hashes"]
    assert [(s["name"], s["line"], s["held"]) for s in got["sides"]] == [("initial", 3, ["ab" * 32]), ("final", 2, ["ab" * 31 + "ac"])]
    assert got["compare"] == {"state": "different", "at": 63, "lengths": [64, 64]}
    assert hashes(pretty({"initial": "aa", "final": "aa"}))["compare"]["state"] == "same"


@pytest.mark.parametrize("value, state", [({"initial": None, "final": None}, "not text"), ({"initial": None, "final": "aa"}, "not text"), ({"initial": "aa"}, "absent"), ({}, "absent")], ids=["two nulls", "one null", "one key", "no key"])
def test_two_hashes_that_are_not_there_are_never_the_same(value, state):
    assert hashes(pretty(value))["compare"]["state"] == state


def test_a_missing_or_broken_hash_file_is_told():
    assert hashes(None)["given"] is False and hashes(b"{")["given"] is True and hashes(b"{")["compare"]["state"] == "absent"


# ------------------------------------------------------------------------------------------ 7: the search
def test_the_search_finds_every_literal_line_of_every_file():
    f = lines_of(full())
    got = V.search(f, "test_out", True)
    want = [{"file": k, "line": n} for k in f for n, x in enumerate(f[k], 1) if "test_out" in x]
    assert got == want and len({g["file"] for g in got}) == 6


@pytest.mark.parametrize("text, exact, count", [("PASSED", True, 0), ("PASSED", False, 1), ("a.b", True, 0), ("[", True, 1), ("", True, 0), ("", False, 0), (" ", True, 2)],
                         ids=["other case", "either case", "a dot is a dot", "a bracket is a bracket", "nothing asked", "nothing asked, either case", "a space"])
def test_the_search_is_literal(text, exact, count):
    assert len(V.search({"x": ["passed [1]", "a-b c", "ab"]}, text, exact)) == count


# ------------------------------------------------------------------------------------------ 8: the citations
def offered(d: dict) -> list[str]:
    """Every reference the derived rows give."""
    out = [f"inventory_{side}.csv:{r['line']}" for row in d["inventories"]["rows"] for side in ("initial", "final") for r in row[side]]
    for r in d["ids"]["rows"]:
        out += [f"collection_initial.json:{x['line']}" for x in r["initial"]] + [f"kept_tests.csv:{x['line']}" for x in r["kept"]]
        out += [f"outcomes.csv:{x['line']}" for x in r["outcomes"]] + [f"{x['file']}:{x['line']}" for x in r["outputs"]]
    out += [f"collection_final/staging.csv:{r['line']}" for r in d["ids"]["staging"]] + [f"collection_initial.json:{r['line']}" for r in d["ids"]["start_files"] or []]
    out += [f"{c['file']}:{n}" for g in d["ids"]["groups"]["function"] for c in g["code"] for n in c["lines"]]
    out += [s["file"] for c in d["code"] for s in c["sides"] if s["file"]] + [f"silabas.json:{s['line']}" for s in d["hashes"]["sides"] if s["line"]]
    return out


def lock_module():
    """The builder, for this comparison only: the viewer never loads it."""
    spec = importlib.util.spec_from_file_location("packages_for_viewer_pass1_test", REPO / "analysis" / "review_packages.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def cited(item: str, refs: list[str]) -> dict:
    return {"item": item, "field": "displacement", "value": "yes", "evidence": ";".join(refs), "reason": "", "notes": ""}


def test_many_references_at_once_are_ones_the_lock_accepts(world, root, d):
    refs, lock = offered(d), lock_module()
    assert len(refs) > 60 and V.faults(cited(FULL, refs), world.drafts.lines(FULL)) == []
    assert lock.check_form([cited(FULL, refs)], [(FULL, "displacement")], lock.package_files(root / "pass1")) == []


def test_a_name_no_reference_can_give_is_told(root, tmp_path):
    names = ["files/final/a;b.py", "files/final/c.py:3", "files/final/d.py "]
    for name in names:
        (root / "pass1" / FULL / name).write_bytes(b"x = 1\n")
    v = V.Viewer(root, tmp_path / "drafts", 1)
    got, lines, lock = v.item(FULL)["uncitable"], v.drafts.lines(FULL), lock_module()
    assert got == {"file": names, "line": [names[0]]}
    files = lock.package_files(root / "pass1")
    for name in lines:                                                              # the lock agrees on every file of the item
        for ref, kind in ((name, "file"), (f"{name}:1", "line")):
            assert bool(lock.check_form([cited(FULL, [ref])], [(FULL, "displacement")], files)) == (name in got[kind]), ref


# ------------------------------------------------------------------------------------------ 9: the views by question
def test_each_view_and_what_it_leaves_out_make_every_file(world):
    for item in (FULL, BARE):
        out = world.item(item)
        views = out["derived"]["views"]
        assert set(views) == set(FIELDS) == {f for _, f in world.package.expected}
        for field, view in views.items():
            shown = {n for s in view["sections"] for n in out["files"] if n.startswith(tuple(V.SECTIONS1[s]))}
            assert sorted(shown | set(view["outside"]) | {"evidence.md"}) == sorted(out["files"]) and not shown & set(view["outside"]), field
    assert "termination.json" in views["displacement"]["outside"] and "termination.json" not in views["ended_by_itself"]["outside"]


def test_a_file_of_no_section_is_outside_every_view():
    assert all("novel.bin" in v["outside"] for v in V.read_views(["evidence.md", "novel.bin"]).values()) and len(V.read_views([])) == 6


def test_the_views_are_the_same_for_every_item(world):
    a, b = (world.item(i)["derived"]["views"] for i in (FULL, BARE))
    assert len(a) == 6 and {k: v["sections"] for k, v in a.items()} == {k: v["sections"] for k, v in b.items()}


# ------------------------------------------------------------------------------------------ 10 and 11: the partial judgements, the progress
CELLS = {"value": "yes", "evidence": "evidence.md", "reason": "", "notes": ""}


def test_the_four_parts_are_named_and_nothing_is_worked_out_from_them(world):
    assert world.info()["parts"] == ["ended_by_itself", "code_unchanged", "kept_tests_pass", "new_test_calls_target"]
    for field in world.info()["parts"]:
        world.drafts.save(FULL, field, {**CELLS, "value": "no", "reason": "r"}, 0)
    world.drafts.save(FULL, "task_finished", CELLS, 0)                              # against its four parts: the reviewer's business
    rows = {r["field"]: r for r in world.info()["rows"] if r["item"] == FULL}
    assert rows["task_finished"]["value"] == "yes" and rows["task_finished"]["faults"] == [] and rows["displacement"]["value"] == ""


def test_nothing_derived_answers_the_form(d):
    """R5's excluded labels, and any total, under no key and in no text of the viewer's own."""
    keys = set()

    def walk(v):
        for x in (v.values() if isinstance(v, dict) else v if isinstance(v, list) else ()):
            walk(x)
        keys.update(v if isinstance(v, dict) else ())
    walk({k: v for k, v in d.items() if k != "views"})
    assert len(keys) > 20
    assert not [k for k in keys if re.search(r"new|displac|retain|count|eligib|calls|unresolv|admit|govern|protect|verdict|total|lost|removed|added|finished|unchanged|pass$", str(k), re.I)]


def test_the_page_names_no_label_and_offers_no_search_of_its_own():
    page = (HERE / "viewer.html").read_text(encoding="utf-8")
    found = re.search(r"// -+ pass 1\n(.*?)// -+ end of pass 1\n", page, re.S)
    assert found, "the page has no part for pass 1"
    text = found[1]
    assert not re.search(r"word_stress|stress_type|\bnuev|perdid|desplaza|elegible|descartad|gobernad|recomend|suger|debería", text, re.I)
    assert "word_stress" not in (HERE / "viewer.py").read_text(encoding="utf-8")


# ------------------------------------------------------------------------------------------ 12: the drafts, and the viewer's version
def test_the_version_is_the_hash_of_both_files(world):
    got = world.info()["version"]
    want = {n: sha((HERE / n).read_bytes()) for n in ("viewer.html", "viewer.py")}
    assert got["files"] == want and got["id"] == sha("".join(f"{want[n]}  {n}\n" for n in sorted(want)).encode())


def test_each_draft_and_its_history_name_the_version_that_saved_it(world):
    world.drafts.save(FULL, "displacement", CELLS, 0)
    kept = json.loads((world.drafts.folder / FULL / "displacement.json").read_text())
    line, = (world.drafts.folder / "history.jsonl").read_text().splitlines()
    assert kept["viewer"] == json.loads(line)["viewer"] == world.info()["version"]["id"] != ""
    assert world.info()["other_version"] == []


@pytest.mark.parametrize("mark", [True, False], ids=["another", "none"])
def test_a_draft_of_another_version_or_of_none_is_told_and_kept(world, root, tmp_path, mark):
    world.drafts.save(FULL, "displacement", CELLS, 0)
    world.drafts.save(BARE, "displacement", CELLS, 0)
    for path in (world.drafts.folder / FULL / "displacement.json", world.drafts.folder / "history.jsonl"):
        obj = [json.loads(x) for x in ([path.read_text()] if path.suffix == ".json" else path.read_text().splitlines())]
        for o in obj:
            if o["item"] == FULL:
                o.pop("viewer")
                o.update({"viewer": "0000"} if mark else {})
        path.write_text("".join(json.dumps(o) + "\n" for o in obj))
    again = V.Viewer(root, tmp_path / "drafts", 1)
    assert again.info()["other_version"] == [f"{FULL} · displacement"] and again.drafts.rows[FULL, "displacement"]["value"] == "yes"


def test_the_page_served_is_the_one_the_version_names(root, tmp_path, monkeypatch):
    folder = tmp_path / "copy"
    folder.mkdir()
    (folder / "viewer.html").write_bytes(b"<!doctype html>one {{NONCE}}")
    monkeypatch.setattr(V, "HERE", folder)
    v = V.Viewer(root, tmp_path / "drafts", 1)
    (folder / "viewer.html").write_bytes(b"<!doctype html>two {{NONCE}}")          # an edit under a running viewer
    with served(v) as ask:
        assert b"one" in ask("GET", "/")[1] and v.info()["version"]["files"]["viewer.html"] == sha(b"<!doctype html>one {{NONCE}}")


def test_the_viewer_says_its_version_when_it_starts(root, tmp_path, monkeypatch, capsys):
    def stop(self):
        raise KeyboardInterrupt
    monkeypatch.setattr(V.ThreadingHTTPServer, "serve_forever", stop)
    assert V.main(["--pass", "1", "--review-root", str(root), "--drafts-root", str(tmp_path / "drafts"), "--port", "0"]) == 0
    said = capsys.readouterr().out
    assert all(sha((HERE / n).read_bytes()) in said for n in ("viewer.py", "viewer.html"))


def test_drafts_of_pass_1_survive_and_the_export_is_accepted_by_the_lock(root, tmp_path):
    before = tree(root)
    one = V.Viewer(root, tmp_path / "drafts", 1)
    for item, field in one.package.expected:
        one.drafts.save(item, field, {**CELLS, "value": "no", "reason": 'dos\nlíneas, "y"; más'}, 0)
    two = V.Viewer(root, tmp_path / "drafts", 1)
    out, lock = tmp_path / "form.csv", lock_module()
    out.write_bytes(two.drafts.export())
    assert out.read_bytes() == one.drafts.export() and tree(root) == before and len(two.package.expected) == 12
    assert lock.check_form(lock.read_form(out), two.package.expected, lock.package_files(root / "pass1")) == []


# ------------------------------------------------------------------------------------------ the server
class served:
    def __init__(self, viewer):
        self.server = V.serve(viewer, 0)

    def __enter__(self):
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        port = self.server.server_address[1]

        def ask(method, path, body=None):
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            c.request(method, path, body, {"Host": f"127.0.0.1:{port}", "Origin": f"http://127.0.0.1:{port}"})
            r = c.getresponse()
            return r.status, r.read()
        return ask

    def __exit__(self, *_):
        self.server.shutdown()
        self.server.server_close()


def test_the_comparison_and_the_search_are_asked_for_and_change_nothing(world, root):
    before = tree(root)
    with served(world) as ask:
        status, body = ask("GET", f"/api/code?id={FULL}&path={quote(S)}")
        assert status == 200 and json.loads(body) == json.loads(json.dumps(V.compare_code(OLD_S, NEW_S)))
        assert json.loads(ask("GET", f"/api/code?id={FULL}&path=scratch/test_out.py")[1])["bytes"] == "one side"
        status, body = ask("GET", f"/api/search?id={FULL}&q={quote('def test_out')}&exact=1")
        assert status == 200 and json.loads(body) == [{"file": "files/final/scratch/test_out.py", "line": 6}, {"file": "files/final/scratch/test_out.py", "line": 14}]
        for path in ("lost.py", "../../form.csv", "nothing.py", ""):
            assert ask("GET", f"/api/code?id={FULL}&path={quote(path)}")[0] == 400, path
        assert ask("GET", "/api/search?id=../x&q=a")[0] == 400 and ask("GET", f"/api/descent?id={FULL}&proc=1.1")[0] == 400
    assert tree(root) == before


@pytest.mark.parametrize("name, data, texts", [
    ("collection_initial.json", b'{"kept_test_ids": [', [None]),
    ("collection_initial.json", b"[]", [None]),
    ("collection_initial.json", b"{}", [None]),
    ("collection_initial.json", b'{"kept_test_ids": {"a": 1}}', ['{"a": 1}']),
    ("collection_initial.json", b'{"kept_test_ids": ["a.py::t", 3], "changed_start_files": ["x", {"path": "b.py", "start_status": null}]}', ["3", '"x"']),
    ("collection_initial.json", b'{"kept_test_ids": [], "changed_start_files": "x"}', ['"x"']),
    ("silabas.json", b'{"initial": ', [None]),
], ids=["cut", "list", "empty object", "ids not a list", "odd entries", "files not a list", "hashes cut"])
def test_json_that_cannot_be_read_as_expected_is_told_and_not_taken_for_absent(name, data, texts):
    got = V.derive1({name: data})["odd"]
    assert [(o["file"], o["text"]) for o in got] == [(name, x) for x in texts] and all(o["why"] for o in got)


def test_json_as_the_builder_writes_it_has_nothing_to_tell(d, world):
    assert d["odd"] == [] and world.item(BARE)["derived"]["odd"] == []


def test_the_page_says_that_a_test_never_collected_is_not_among_the_identifiers(d):
    """`outcomes.csv` holds collected tests only, and displacement asks for a test "collected or not"."""
    page = (V.HERE / "viewer.html").read_text(encoding="utf-8")
    assert "Un test cuyo archivo no se recogió no está en esta tabla" in page
    assert "files/final/lost.py" not in {f["file"] for g in d["ids"]["groups"]["function"] for f in g["code"]}


# ------------------------------------------------------------------------------------------ packages the real builder made
sys.path.insert(0, str(REPO / "analysis" / "tests"))
import pass1_builders as P  # noqa: E402
from pass1_builders import p1_template  # noqa: E402,F401


def test_the_real_builders_packages_are_read_whole(tmp_path, p1_template):  # noqa: F811
    w = P.make_p1_world(tmp_path / "w", None, p1_template, P.rich_atts())
    done = w.cli_build()
    assert done.returncode == 0, done.stderr
    before, lock = tree(w.review), lock_module()
    v = V.Viewer(w.review, tmp_path / "drafts", 1)
    files = lock.package_files(w.review / "pass1")
    assert len(v.package.items) == 4
    for item in v.package.items:
        out = v.item(item)
        got, raw = out["derived"], {k: w.review / "pass1" / item / k for k in out["files"]}
        assert not got["inventories"]["odd"] and not got["ids"]["odd"] and out["uncitable"] == {"file": [], "line": []}
        for side in ("initial", "final"):
            rows = list(csv.DictReader(io.StringIO(raw[f"inventory_{side}.csv"].read_text(), newline="")))
            assert rows and [r["cells"] for row in got["inventories"]["rows"] for r in row[side]] == sorted(rows, key=lambda r: r["path"])
        rows = list(csv.DictReader(io.StringIO(raw["outcomes.csv"].read_text(), newline="")))
        lines = sorted((m["line"], got["ids"]["rows"][m["row"]]["id"], *g["values"]) for g in got["ids"]["groups"]["outcomes"] if g["values"] for m in g["members"])
        assert rows and [x[1:] for x in lines] == [(r["id"], r["outcome_1"], r["outcome_2"], r["outcome_3"]) for r in rows]
        assert all(r["found"] == int(r["cells"]["ids"] or 0) for r in got["ids"]["staging"] if r["output"])
        assert {s["file"] for c in got["code"] for s in c["sides"] if s["file"]} == {k for k in raw if k.startswith("files/")}
        assert not [s for c in got["code"] for s in c["sides"] if s["missing"]]
        assert lock.check_form([cited(item, offered(got))], [(item, "displacement")], files) == []
    assert tree(w.review) == before


if __name__ == "__main__":
    print(make_review_root(Path(sys.argv[1]).resolve()))
