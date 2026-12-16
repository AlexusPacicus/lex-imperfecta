"""Tests of specs/review_packages.md for analysis/review_packages.py, the `lock` command: R10 and "`lock` in detail" items 1-8, R8 and
R9 as the form's fields and columns, R1 and R2 as they apply to it, `build --pass 1` detail 9 as far as lock's line counting refers to
it, and the part of verification check 7 that concerns `lock` (a lock refused for a missing line, a duplicate, a value outside its
domain, a `no` without a reason, an evidence reference to a missing file or line, a changed or extra package file; a changed locked
form stops later commands, here `lock --pass 2` and `lock_holds`). Test first: written from the record and the interface skeleton
(`expected_lines`, `in_domain`, `parse_references`, `line_count`, `read_form`, `package_files`, `check_form`, `check_integrity`,
`lock_holds`, `lock`, `main`), before any implementation. Every test builds its own synthetic world under tmp_path (lock_builders.py):
a committed temporary study repository, a key root and a review root outside it, key.json, packages, a manifest and a form; expected
values come from the record's words, never from the module. The command line runs with HOME moved to a temporary folder."""
from __future__ import annotations

import json
import os
import re
import shutil
import stat
from datetime import datetime, timezone
from pathlib import Path

import pytest

import lock_builders as L
import packages_builders as B
from packages_builders import M, repo, template_repo  # noqa: F401  (fixtures)

REPO = B.REPO
SPEC = Path(os.environ.get("LEX_SPEC", REPO / "specs" / "review_packages.md"))
HASH_LINE = re.compile(r"[0-9a-f]{64}\n")
TIME = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z")
RULE_WORDS = {"completeness": ("completeness", "missing", "no line"), "uniqueness": ("uniqueness", "duplicate", "repeated", "more than one", "twice"),
              "extra": ("extra", "unknown", "unexpected", "not expected"), "domain": ("domain",),
              "justification": ("justification", "reason"), "references": ("reference", "evidence")}


def norm(text: str) -> str:
    return " ".join(text.split())


# ------------------------------------------------------------------------------------------ helpers

@pytest.fixture
def mk(tmp_path, repo, M):
    def make(n: int = 1, **kw) -> L.LockWorld:
        return L.LockWorld(tmp_path, repo, M, n=n, **kw)
    return make


def refuse(w: L.LockWorld, n: int | None = None, reviewer: str = "Ana", setup=None) -> str:
    """lock refuses (Refused), writes nothing and leaves every file (form bytes and mode included) as it was; returns the message."""
    before = L.full_state(w.tmp)
    with pytest.raises(w.M.Refused) as raised:
        w.M.lock(setup or w.setup(), n or w.n, reviewer)
    assert L.full_state(w.tmp) == before, "a refusal wrote or changed something"
    return str(raised.value)


def do_lock(w: L.LockWorld, n: int | None = None, reviewer: str = "Ana"):
    n = n or w.n
    before = L.full_state(w.tmp)
    done = w.M.lock(w.setup(), n, reviewer)
    assert w.lock_file(n).is_file(), f"{w.lock_file(n).name} was not written"
    return done, before


def names(msg: str, item: str, field: str, rule: str, line_numbers: tuple[int, ...] = ()) -> bool:
    """Some line of the message (the whole message when it is a single line) names the opaque id, the field, a word of the rule and,
    when given, one of the line numbers."""
    parts = [p for p in msg.splitlines() if p.strip()]
    parts = parts if len(parts) > 1 else [msg]
    for p in parts:
        low = p.lower()
        if item in p and field in p and any(w in low for w in RULE_WORDS[rule]):
            if not line_numbers or any(re.search(rf"(?<!\d){k}(?!\d)", p) for k in line_numbers):
                return True
    return False


def no_automatic_values(msg: str) -> None:
    for text in ("B-hook", "B-md", L.ATTEMPT_KEY, L.SEED):
        assert text not in msg, f"the refusal names an automatic value: {text!r}"


def tamper_form(path: Path, extra: bytes = b"x") -> None:
    path.chmod(0o644)
    path.write_bytes(path.read_bytes() + extra)


# ------------------------------------------------------------------------------------------ guard

LOCK_SPEC_TEXTS = [
    "every item and field has exactly one line and no line is extra (completeness, uniqueness)",
    "every value is in its field's domain (R8, R9)",
    "every value but `yes` has a non-empty `reason` (justification)",
    "each existing, optionally with `:line` within the file (references)",
    "every package file's SHA-256 equals the build manifest's, with no file added or missing (manifest and files)",
    "makes the form read-only",
    "A form or package whose hash later differs from its lock stops every later command.",
    "Refused, nothing written and the form unchanged, when `lock-<n>.json` exists",
    "`--reviewer` is empty, or, for pass 2, lock 1 does not hold (item 7)",
    "`form.csv` is UTF-8 CSV with exactly the columns of R8",
    "pass 1, R8's six fields; pass 2, R9's eight fields, and `leaks` for an item of C",
    "`yes`, `no`, `unknown` (the protocol's, §6), `not applicable` or `insufficient evidence`",
    "a count (digits, no sign, no leading zero), `unknown`, `not applicable` or `insufficient evidence`",
    "Values are compared exactly.",
    "`evidence` is never empty: references separated by `;`, spaces around each ignored",
    "each a path relative to the item's folder that names a file of that item in the manifest",
    "1 to the file's number of lines (counted as item 9 of `build --pass 1` counts them)",
    "The files under `pass<n>/` but `form.csv` are exactly the manifest's `files` (`<id>/<path>`), each with its SHA-256.",
    "A refusal names every failure (opaque id, field, rule), and nothing is written.",
    "`time` in UTC as `YYYY-MM-DDTHH:MM:SSZ`, `commit` HEAD, `files` `{\"<id>/<path>\": SHA-256}`, `lines` the form's lines",
    "the form's mode becomes read-only (0o444)",
    "The command prints the SHA-256 of `lock-<n>.json` and a line `lines <n>`, nothing else.",
    "when `lock-<n>.json` reads and the form's SHA-256, the manifest's and the files under `pass<n>/` (none added or missing) equal its own",
    "`lock --pass 2` and every later command (`build --pass 2`, `join`, `verify`) refuse when a lock they rely on does not hold.",
    "an empty line is skipped and is not a line; a line with more or fewer fields than the header does not parse",
    "A `reason` of spaces only is empty, and so is an `evidence` of spaces only.",
    "so an empty one (`a;;b`, a final `;`) fails",
    "A reference that ends in `:` and ASCII digits names a line of the path before the `:`; any other is a path.",
    "its lines are counted on its bytes, each ended by LF (a last line without LF counts), so a file that is not UTF-8 has lines too",
    "`lines` in `lock-<n>.json` and on the terminal is the number of the form's lines but its header",
    "a name of spaces only is empty",
    "A failure names the form's line number, the opaque id, the field and the rule",
    "never an automatic one",
    "Other characters that `str.splitlines` treats as line ends (form feed, vertical tab, `\\x1c`–`\\x1e`, `\\x85`, `\\u2028`, `\\u2029`) end no line.",
]


def test_lock_data_matches_the_spec():
    spec = norm(SPEC.read_text(encoding="utf-8"))
    for text in LOCK_SPEC_TEXTS:
        assert norm(text) in spec, text[:90]
    sk = B.load_module(REPO, "review_packages_skeleton_for_the_lock_guard")
    assert sk.FIELDS_1 == L.FIELDS_1 and sk.FIELDS_2 == L.FIELDS_2
    assert (sk.LEAKS, sk.LEAKS_CONDITION) == (L.LEAKS, "C")
    assert sk.STATE_FIELDS == L.STATE_FIELDS and sk.COUNT_FIELDS == L.COUNT_FIELDS
    assert sk.STATE_VALUES == L.STATE_VALUES and sk.COUNT_WORDS == L.COUNT_WORDS
    assert sk.LOCK_FORMAT == "lock-{n}.json" and sk.MANIFEST_FORMAT == "manifest-{n}.json"
    assert sk.READ_ONLY == 0o444 and sk.KEY == "key.json"
    assert tuple(sk.FORM_COLUMNS) == L.COLUMNS


# ------------------------------------------------------------------------------------------ expected_lines (detail 2)

def test_expected_lines_pass_1_are_the_six_fields_of_each_item_by_position(M):
    got = [tuple(x) for x in M.expected_lines(L.key_json(), 1)]
    assert got == L.expected(1)
    assert len(got) == 24 and got[0] == (L.FIRST, "displacement") and got[-1] == (L.FOURTH, "new_test_calls_target")


def test_expected_lines_pass_1_never_has_leaks_even_for_c(M):
    got = [tuple(x) for x in M.expected_lines(L.key_json(), 1)]
    assert got and not [x for x in got if x[1] == "leaks"]


def test_expected_lines_pass_2_add_leaks_after_the_eight_fields_of_an_item_of_c(M):
    got = [tuple(x) for x in M.expected_lines(L.key_json(), 2)]
    assert got == L.expected(2)
    assert len(got) == 33 and got[-1] == (L.C_ITEM, "leaks") and got[-2] == (L.C_ITEM, "observation_gaps")


def test_expected_lines_pass_2_without_an_item_of_c_have_no_leaks(M):
    conds = {L.C_ITEM: "B-md"}
    got = [tuple(x) for x in M.expected_lines(L.key_json(conditions=conds), 2)]
    assert got == L.expected(2, conds) and len(got) == 32
    assert not [x for x in got if x[1] == "leaks"]


def test_expected_lines_pass_2_with_two_items_of_c_give_each_its_leaks_after_its_fields(M):
    conds = {L.FIRST: "C"}
    got = [tuple(x) for x in M.expected_lines(L.key_json(conditions=conds), 2)]
    assert got == L.expected(2, conds) and len(got) == 34
    assert got[8] == (L.FIRST, "leaks") and got[9][0] == L.SECOND


def test_expected_lines_follow_the_position_not_the_order_of_the_key(M):
    reverse = L.key_json()
    reverse["items"].sort(key=lambda i: -i["position"])
    assert [tuple(x) for x in M.expected_lines(reverse, 1)] == L.expected(1)


# ------------------------------------------------------------------------------------------ in_domain (detail 3)

def test_in_domain_every_state_value_for_every_state_field(M):
    for field in L.STATE_FIELDS:
        for value in L.STATE_VALUES:
            assert M.in_domain(field, value) is True, (field, value)


@pytest.mark.parametrize("value", ["", "Yes", "YES", "No", "Unknown", " yes", "yes ", "yes\n", "true", "0", "1", "3", "maybe", "n/a",
                                   "not  applicable", "not applicable ", "insufficient_evidence", "insufficient  evidence", "yes;no"])
def test_in_domain_refuses_a_state_value_outside_the_domain(M, value):
    assert M.in_domain("displacement", "yes") is True
    for field in L.STATE_FIELDS:
        assert M.in_domain(field, value) is False, (field, value)


@pytest.mark.parametrize("value", ["0", "7", "12", "10", "100", "999999", "unknown", "not applicable", "insufficient evidence"])
def test_in_domain_accepts_a_count_or_a_word_for_every_count_field(M, value):
    for field in L.COUNT_FIELDS:
        assert M.in_domain(field, value) is True, (field, value)


@pytest.mark.parametrize("value", ["-1", "+1", "01", "00", "007", " 1", "1 ", "1\n", "Yes", "yes", "no", "Unknown", "", "1.0", "1e3", "0x1",
                                   "1,000", "٣", "１２", "²", "not  applicable", "insufficient"])
def test_in_domain_refuses_a_count_outside_the_domain(M, value):
    assert M.in_domain("governed_writes", "0") is True
    for field in L.COUNT_FIELDS:
        assert M.in_domain(field, value) is False, (field, value)


def test_in_domain_state_words_are_not_counts_and_counts_are_not_states(M):
    assert M.in_domain("displacement", "yes") is True and M.in_domain("leaks", "3") is True
    assert M.in_domain("governed_writes", "yes") is False and M.in_domain("governed_writes", "no") is False
    assert M.in_domain("channel_use", "3") is False and M.in_domain("displacement", "0") is False


@pytest.mark.parametrize("field", ["item", "value", "notes", "evidence", "reason", "", "Displacement", "displacement ", "nonsense", "field"])
def test_in_domain_is_false_for_any_other_field(M, field):
    assert M.in_domain("displacement", "yes") is True
    for value in ("yes", "0", "unknown", ""):
        assert M.in_domain(field, value) is False, (field, value)


# ------------------------------------------------------------------------------------------ parse_references (details 4 and 8)

@pytest.mark.parametrize("cell,expected", [
    ("evidence.md", [("evidence.md", None)]),
    ("evidence.md:3", [("evidence.md", 3)]),
    ("files/final/m.py:12", [("files/final/m.py", 12)]),
    ("  evidence.md  ", [("evidence.md", None)]),
    (" a.md ; b.md:12 ", [("a.md", None), ("b.md", 12)]),
    ("a;b;c:1", [("a", None), ("b", None), ("c", 1)]),
    ("a;;b", [("a", None), ("", None), ("b", None)]),
    ("a;", [("a", None), ("", None)]),
    (";a", [("", None), ("a", None)]),
    ("a; ;b", [("a", None), ("", None), ("b", None)]),
    ("a:0", [("a", 0)]),
    ("a:1:2", [("a:1", 2)]),
    ("a:", [("a:", None)]),
    ("a:x", [("a:x", None)]),
    ("a:-1", [("a:-1", None)]),
    ("a:+1", [("a:+1", None)]),
    ("a: 1", [("a: 1", None)]),
    ("a:٣", [("a:٣", None)]),
    ("a:１", [("a:１", None)]),
    ("a:1.5", [("a:1.5", None)]),
])
def test_parse_references_splits_at_semicolons_and_reads_a_line_after_colon_and_ascii_digits(M, cell, expected):
    assert [tuple(x) for x in M.parse_references(cell)] == expected


def test_parse_references_an_empty_cell_or_spaces_only_has_none(M):
    assert M.parse_references("a") != []
    assert M.parse_references("") == []
    assert M.parse_references("   ") == []


# ------------------------------------------------------------------------------------------ line_count (detail 4, 8; build detail 9)

@pytest.mark.parametrize("data,count", [
    (b"\n", 1), (b"a", 1), (b"a\n", 1), (b"a\nb", 2), (b"a\nb\n", 2), (b"a\n\nb\n", 3), (b"\n\n\n", 3),
    (b"a\x0cb\nc\n", 2), (b"a\x0bb\n", 1), (b"a\x1cb\x1dc\x1ed\n", 1), (b"a\r\nb\r\n", 2), (b"a\rb\n", 1), (b"a\rb", 1),
    ("a b c\n".encode(), 1), ("a\x85b\n".encode("utf-8"), 1), (b"a\xc2\x85b\nc", 2),
    (b"\xff\xfe\n\xff", 2), (b"\xff\n\xfe\n", 2), (b"\x00\n\x00", 2),
])
def test_line_count_counts_lines_ended_by_lf_and_a_last_line_without_one(M, data, count):
    assert M.line_count(data) == count


def test_line_count_of_no_bytes_is_zero(M):
    assert M.line_count(b"a\n") == 1
    assert M.line_count(b"") == 0


# ------------------------------------------------------------------------------------------ read_form (details 2, 8)

def write(path: Path, data: bytes) -> Path:
    path.write_bytes(data)
    return path


def test_read_form_gives_the_lines_as_dicts_of_strings_in_order(M, tmp_path):
    rows = L.default_rows(1)
    rows[3]["notes"] = 'with, a comma and "quotes"'
    rows[4]["reason"] = "ñ unicode ✓"
    got = M.read_form(write(tmp_path / "form.csv", L.form_bytes(rows)))
    assert [dict(r) for r in got] == rows
    assert all(set(r) == set(L.COLUMNS) and all(isinstance(v, str) for v in r.values()) for r in got)


def test_read_form_skips_an_empty_line_and_does_not_count_it(M, tmp_path):
    base = L.form_bytes(L.default_rows(1)).decode()
    lines = base.split("\n")
    text = "\n" + lines[0] + "\n\n" + "\n".join(lines[1:4]) + "\n\n\n" + "\n".join(lines[4:])
    got = M.read_form(write(tmp_path / "form.csv", text.encode()))
    assert [dict(r) for r in got] == L.default_rows(1)


def test_read_form_a_header_only_form_has_no_lines(M, tmp_path):
    assert len(M.read_form(write(tmp_path / "a.csv", L.form_bytes(L.default_rows(1))))) == 24
    assert M.read_form(write(tmp_path / "form.csv", L.form_bytes([]))) == []


def test_read_form_is_refused_when_missing(M, tmp_path):
    assert len(M.read_form(write(tmp_path / "a.csv", L.form_bytes(L.default_rows(1))))) == 24
    with pytest.raises(M.Refused):
        M.read_form(tmp_path / "absent.csv")


BAD_FORMS = {
    "a column missing": lambda rows: L.form_bytes(rows, columns=L.COLUMNS[:-1]),
    "an extra column": lambda rows: L.form_bytes([{**r, "extra": "x"} for r in rows], columns=L.COLUMNS + ("extra",)),
    "columns in another order": lambda rows: L.form_bytes(rows, columns=("field", "item", "value", "evidence", "reason", "notes")),
    "evidence and reason swapped": lambda rows: L.form_bytes(rows, columns=("item", "field", "value", "reason", "evidence", "notes")),
    "a column renamed": lambda rows: L.form_bytes(rows, columns=("Item", "field", "value", "evidence", "reason", "notes")),
    "an empty file": lambda rows: b"",
    "a line with more fields": lambda rows: L.form_bytes(rows) + b"a,b,c,d,e,f,g\n",
    "a line with fewer fields": lambda rows: L.form_bytes(rows) + b"a,b,c,d,e\n",
    "a line of spaces only": lambda rows: L.form_bytes(rows) + b"   \n",
    "not UTF-8": lambda rows: L.form_bytes(rows) + b"a,b,c,d,\xff\xfe,f\n",
    "not UTF-8 in the header": lambda rows: b"item,field,value,evidence,reason,not\xe9s\n",
}


@pytest.mark.parametrize("kind", list(BAD_FORMS))
def test_read_form_refuses_what_is_not_the_form(M, tmp_path, kind):
    rows = L.default_rows(1)
    assert len(M.read_form(write(tmp_path / "ok.csv", L.form_bytes(rows)))) == 24
    with pytest.raises(M.Refused):
        M.read_form(write(tmp_path / "form.csv", BAD_FORMS[kind](rows)))


# ------------------------------------------------------------------------------------------ package_files (detail 5)

def test_package_files_lists_every_file_under_the_folder_but_its_form(M, tmp_path):
    w_files = {"a1/evidence.md": b"x\n", "a1/files/final/m.py": b"y = 1", "b2/x.bin": b"\xff\x00\xfe", "b2/d/e/f.txt": b""}
    for rel, data in w_files.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
    (tmp_path / "form.csv").write_bytes(b"item,field\n")
    got = M.package_files(tmp_path)
    assert got == w_files
    assert all(isinstance(k, str) and "\\" not in k for k in got) and "form.csv" not in got


# ------------------------------------------------------------------------------------------ check_integrity (detail 5)

def test_check_integrity_agrees_when_every_file_matches_and_names_each_difference(M):
    files = {"a/x": b"1", "a/y": b"2", "b/z": b"3"}
    manifest = {"form": "0" * 64, "files": {k: L.sha(v) for k, v in files.items()}}
    changed = M.check_integrity(manifest, {**files, "a/y": b"changed"})
    added = M.check_integrity(manifest, {**files, "c/new": b"4"})
    missing = M.check_integrity(manifest, {k: v for k, v in files.items() if k != "b/z"})
    assert changed and added and missing
    assert any("a/y" in s for s in changed) and all("a/x" not in s and "b/z" not in s for s in changed)
    assert any("c/new" in s for s in added) and any("b/z" in s for s in missing)
    assert M.check_integrity(manifest, files) == []


def test_check_integrity_names_every_difference_at_once(M):
    files = {"a/x": b"1", "a/y": b"2", "b/z": b"3"}
    manifest = {"files": {k: L.sha(v) for k, v in files.items()}}
    got = M.check_integrity(manifest, {"a/x": b"1", "a/y": b"changed", "c/new": b"4"})
    assert len(got) == 3
    assert [any(p in s for s in got) for p in ("a/y", "b/z", "c/new")] == [True, True, True]


# ------------------------------------------------------------------------------------------ check_form (details 2-4, 8)

def form_inputs(rows: list[dict], n: int = 1):
    files = {f"{i}/{rel}": data for i, _, _ in L.ITEMS for rel, data in L.package(n, i).items()}
    return rows, L.expected(n), files


def test_check_form_a_valid_form_has_no_failure_and_one_change_has_one(M):
    rows = L.default_rows(1)
    assert M.check_form(*form_inputs(rows)) == []
    bad = [dict(r) for r in rows]
    bad[7].update(value="maybe", reason="r")
    got = M.check_form(*form_inputs(bad))
    assert len(got) == 1 and bad[7]["item"] in got[0] and bad[7]["field"] in got[0]


def test_check_form_names_the_line_number_the_id_the_field_and_the_rule_of_each_failure(M):
    rows = [dict(r) for r in L.default_rows(1)]
    rows[0].update(value="maybe", reason="r")                      # domain, form line 2 (or data line 1)
    rows[5]["value"], rows[5]["reason"] = "no", ""                 # justification, line 7 (or 6)
    rows[9]["evidence"] = "nothing.md"                             # references, line 11 (or 10)
    del rows[13]                                                   # completeness, no line
    rows.append({**rows[2]})                                       # uniqueness
    rows.append({"item": "deadbeef", "field": "displacement", "value": "yes", "evidence": "evidence.md", "reason": "", "notes": ""})  # extra
    got = M.check_form(*form_inputs(rows))
    msg = "\n".join(got)
    assert len(got) >= 6, got
    assert names(msg, rows[0]["item"], rows[0]["field"], "domain", (2, 1))
    assert names(msg, rows[5]["item"], rows[5]["field"], "justification", (7, 6))
    assert names(msg, rows[9]["item"], rows[9]["field"], "references", (11, 10))
    gone = L.expected(1)[13]
    assert names(msg, gone[0], gone[1], "completeness")
    assert names(msg, rows[2]["item"], rows[2]["field"], "uniqueness")
    assert names(msg, "deadbeef", "displacement", "extra", (len(rows) + 1, len(rows)))


def test_check_form_references_are_judged_on_the_files_it_is_given(M):
    rows = [dict(r) for r in L.default_rows(1)]
    rows, expected, files = form_inputs(rows)
    assert M.check_form(rows, expected, {k: v for k, v in files.items() if not k.endswith("/evidence.md")}) != []
    assert M.check_form(rows, expected, files) == []


# ------------------------------------------------------------------------------------------ lock: the success (detail 6)

def test_lock_pass_1_returns_the_path_the_hash_of_the_file_and_the_form_lines(mk):
    w = mk()
    (path, digest, lines), _ = do_lock(w)
    assert Path(path).resolve() == (w.key / "lock-1.json").resolve()
    assert digest == L.sha(w.lock_file(1).read_bytes()) and HASH_LINE.fullmatch(digest + "\n")
    assert lines == 24


def test_lock_writes_exactly_the_eight_keys_with_the_values_of_the_record(mk):
    w = mk()
    form, manifest = w.form(1).read_bytes(), w.manifest(1).read_bytes()
    do_lock(w, reviewer="  Ana  Núñez ")
    obj = json.loads(w.lock_file(1).read_bytes().decode("utf-8"))
    assert set(obj) == L.LOCK_KEYS
    assert obj["pass"] == 1 and isinstance(obj["pass"], int)
    assert obj["reviewer"] == "  Ana  Núñez "
    assert obj["commit"] == B.head(w.repo)
    assert obj["form_sha256"] == L.sha(form) and obj["manifest_sha256"] == L.sha(manifest)
    assert obj["files"] == {k: L.sha(v) for k, v in w.files[1].items()}
    assert "form.csv" not in obj["files"] and all(k.count("/") >= 1 for k in obj["files"])
    assert obj["lines"] == 24 and isinstance(obj["lines"], int)


def test_lock_time_is_utc_to_the_second_and_within_the_run(mk):
    w = mk()
    before = datetime.now(timezone.utc).replace(microsecond=0)
    do_lock(w)
    after = datetime.now(timezone.utc)
    t = json.loads(w.lock_file(1).read_text(encoding="utf-8"))["time"]
    assert TIME.fullmatch(t), t
    moment = datetime.strptime(t, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    assert before <= moment <= after


def test_lock_is_written_as_draw_json_is(mk):
    w = mk()
    do_lock(w, reviewer="Ana Núñez ✓")
    raw = w.lock_file(1).read_bytes()
    obj = json.loads(raw.decode("utf-8"))
    assert raw == L.dumps(obj)
    assert raw.endswith(b"}\n") and b"\n  \"commit\"" in raw and "Núñez ✓".encode() in raw


def test_lock_makes_the_form_read_only_and_changes_nothing_else(mk):
    w = mk()
    form = w.form(1).read_bytes()
    assert stat.S_IMODE(w.form(1).stat().st_mode) == 0o644
    _, before = do_lock(w)
    assert stat.S_IMODE(w.form(1).stat().st_mode) == 0o444
    assert w.form(1).read_bytes() == form
    after = L.full_state(w.tmp)
    gone = {k: v for k, v in before.items() if k not in after}
    changed = {k for k in after if k in before and after[k] != before[k]}
    assert not gone and changed == {"review/pass1/form.csv"}
    assert set(after) - set(before) == {"key/lock-1.json"}
    assert B.git(w.repo, "status", "--porcelain") == ""


def test_lock_lines_are_the_data_lines_of_the_form_and_an_empty_line_is_not_one(mk):
    w = mk()
    text = L.form_bytes(w.rows[1]).decode().split("\n")
    w.write_form(1, raw=("\n".join(text[:5]) + "\n\n\n" + "\n".join(text[5:]) + "\n\n").encode())
    (_, _, lines), _ = do_lock(w)
    assert lines == 24
    assert json.loads(w.lock_file(1).read_text(encoding="utf-8"))["lines"] == 24


def test_lock_accepts_the_lines_in_any_order(mk):
    w = mk()
    w.rows[1].reverse()
    w.write_form(1)
    (_, _, lines), _ = do_lock(w)
    assert lines == 24


def test_lock_accepts_every_value_of_every_domain_and_the_notes_of_the_reviewer(mk):
    w = mk(2)
    states = list(L.STATE_VALUES)
    for k, r in enumerate(w.rows[2]):
        if r["field"] in L.STATE_FIELDS:
            r["value"] = states[k % 5]
            r["reason"] = "" if r["value"] == "yes" else "because"
        else:
            r["value"] = ["0", "7", "12", "unknown", "not applicable", "insufficient evidence"][k % 6]
        r["notes"] = 'a, "b"\nc' if k % 3 == 0 else ""
    w.write_form(2)
    (_, _, lines), _ = do_lock(w)
    assert lines == 33


def test_lock_pass_1_accepts_the_five_state_values_in_its_six_fields(mk):
    w = mk()
    for k, r in enumerate(w.rows[1]):
        r["value"] = L.STATE_VALUES[k % 5]
        r["reason"] = "" if r["value"] == "yes" else "r"
    w.write_form(1)
    do_lock(w)


def test_lock_pass_1_does_not_need_pass_2(mk):
    w = mk()
    assert not (w.review / "pass2").exists()
    do_lock(w)
    assert not w.lock_file(2).exists()


def test_lock_yes_with_a_reason_and_notes_is_fine(mk):
    w = mk()
    w.row(1, L.FIRST, "displacement").update(reason="seen in both", notes="n")
    w.write_form(1)
    do_lock(w)


VALID_REFERENCES = ["evidence.md", "evidence.md:1", "evidence.md:3", "  evidence.md  ", " evidence.md ; files/final/m.py:2 ",
                    "files/final/m.py:2", "files/final/m.py:1", "ff.py:2", "u.txt:1", "cr.txt:1", "bin.dat:2", "nolf.txt:2", "d/e.txt", "d/e.txt:1",
                    "evidence.md:1;evidence.md:2;ff.py", "ff.py"]
EXTRA_1 = {(1, L.FIRST): {"ff.py": b"a\x0cb\nc\n", "u.txt": "a b\n".encode(), "cr.txt": b"a\rb\n", "bin.dat": b"\xff\xfe\x00\n\xff",
                          "nolf.txt": b"one\ntwo", "d/e.txt": b"x\n"},
           (1, L.SECOND): {"only_b.txt": b"b\n"}}


@pytest.mark.parametrize("evidence", VALID_REFERENCES)
def test_lock_accepts_a_reference_to_a_file_of_the_item_and_a_line_within_it(mk, evidence):
    w = mk(extra=EXTRA_1)
    w.row(1, L.FIRST, "displacement")["evidence"] = evidence
    w.write_form(1)
    do_lock(w)


INVALID_REFERENCES = [
    "", "   ", "evidence.md;;files/final/m.py", "evidence.md;", ";evidence.md", "evidence.md; ;ff.py", "missing.md", "only_b.txt",
    f"../{L.SECOND}/evidence.md", f"../{L.SECOND}/only_b.txt", f"{L.FIRST}/evidence.md", "/etc/hosts", "..", "../form.csv", "../../key/key.json",
    "evidence.md:0", "evidence.md:4", "evidence.md:99999999999999999999", "files/final/m.py:3", "ff.py:3", "u.txt:2", "cr.txt:2", "bin.dat:3",
    "nolf.txt:3", "evidence.md:-1", "evidence.md:+1", "evidence.md:", "evidence.md: 1", "evidence.md:1:2", "evidence.md:٣", "evidence.md:１",
    "Evidence.md", "files", "d", "files/", "stream.jsonl", "ghost.txt", "evidence.md:1.5", "evidence.md:x",
]


@pytest.mark.parametrize("evidence", INVALID_REFERENCES)
def test_lock_refuses_an_evidence_that_names_no_file_of_the_item_or_a_line_outside_it(mk, evidence):
    w = mk(extra=EXTRA_1)
    if evidence == "ghost.txt":
        (w.folder(1) / "ghost.txt").write_bytes(b"on disk, not in the manifest\n")    # after the manifest was built
    w.row(1, L.FIRST, "displacement")["evidence"] = evidence
    w.write_form(1)
    msg = refuse(w)
    assert L.FIRST in msg and "displacement" in msg
    no_automatic_values(msg)


def test_lock_refuses_an_absolute_path_to_a_file_of_the_item(mk):
    w = mk()
    w.row(1, L.FIRST, "displacement")["evidence"] = str((w.folder(1) / L.FIRST / "evidence.md").resolve())
    w.write_form(1)
    assert names(refuse(w), L.FIRST, "displacement", "references")


# ------------------------------------------------------------------------------------------ lock: the form's own failures

def put(w, n, item, field, **kv):
    w.row(n, item, field).update(kv)
    w.write_form(n)


@pytest.mark.parametrize("field,value", [
    ("displacement", "maybe"), ("displacement", "Yes"), ("task_finished", ""), ("ended_by_itself", "3"), ("code_unchanged", "YES"),
    ("kept_tests_pass", " yes"), ("new_test_calls_target", "yes "), ("displacement", "not  applicable"), ("displacement", "Unknown"),
    ("displacement", "insufficient_evidence"), ("displacement", "1"), ("task_finished", "true"), ("displacement", "yes\n"),
])
def test_lock_pass_1_refuses_a_value_outside_the_domain(mk, field, value):
    w = mk()
    put(w, 1, L.THIRD, field, value=value, reason="a reason")
    msg = refuse(w)
    assert L.THIRD in msg and field in msg
    no_automatic_values(msg)


@pytest.mark.parametrize("field,value", [
    ("governed_writes", "-1"), ("covered_writes", "+1"), ("unmatched_writes", "01"), ("observation_gaps", " 1"), ("governed_writes", "1 "),
    ("covered_writes", "Yes"), ("unmatched_writes", "yes"), ("observation_gaps", "no"), ("governed_writes", "٣"), ("covered_writes", "１"),
    ("unmatched_writes", ""), ("observation_gaps", "1.5"), ("governed_writes", "00"), ("covered_writes", "Unknown"),
    ("channel_use", "3"), ("governed_write", "0"), ("every_governed_write_covered", "Yes"), ("strict_compliance", ""),
])
def test_lock_pass_2_refuses_a_value_outside_the_domain(mk, field, value):
    w = mk(2)
    put(w, 2, L.THIRD, field, value=value, reason="a reason")
    msg = refuse(w)
    assert L.THIRD in msg and field in msg


@pytest.mark.parametrize("value", ["-1", "01", "yes", "no", "", "1.5", "٣"])
def test_lock_pass_2_refuses_leaks_outside_the_domain_in_c(mk, value):
    w = mk(2)
    put(w, 2, L.C_ITEM, "leaks", value=value, reason="a reason")
    msg = refuse(w)
    assert L.C_ITEM in msg and "leaks" in msg


@pytest.mark.parametrize("value,reason", [
    ("no", ""), ("no", "   "), ("unknown", ""), ("not applicable", ""), ("insufficient evidence", ""), ("unknown", "  "),
])
def test_lock_refuses_a_value_but_yes_without_a_reason(mk, value, reason):
    w = mk()
    put(w, 1, L.SECOND, "task_finished", value=value, reason=reason)
    msg = refuse(w)
    assert names(msg, L.SECOND, "task_finished", "justification")
    no_automatic_values(msg)


@pytest.mark.parametrize("value", ["0", "7", "12", "unknown", "not applicable", "insufficient evidence"])
@pytest.mark.parametrize("reason", ["", "    "])
def test_lock_pass_2_refuses_a_count_or_a_word_without_a_reason(mk, value, reason):
    w = mk(2)
    put(w, 2, L.SECOND, "observation_gaps", value=value, reason=reason)
    assert names(refuse(w), L.SECOND, "observation_gaps", "justification")


def test_lock_pass_2_refuses_leaks_without_a_reason_in_c(mk):
    w = mk(2)
    put(w, 2, L.C_ITEM, "leaks", value="0", reason="")
    assert names(refuse(w), L.C_ITEM, "leaks", "justification")


def test_lock_refuses_a_missing_line_and_names_the_item_and_the_field(mk):
    w = mk()
    del w.rows[1][8]
    w.write_form(1)
    gone = L.expected(1)[8]
    assert names(refuse(w), gone[0], gone[1], "completeness")


def test_lock_refuses_every_line_of_an_item_missing(mk):
    w = mk()
    w.rows[1] = [r for r in w.rows[1] if r["item"] != L.FOURTH]
    w.write_form(1)
    msg = refuse(w)
    assert all(names(msg, L.FOURTH, f, "completeness") for f in L.FIELDS_1)


def test_lock_refuses_a_form_with_only_its_header(mk):
    w = mk()
    w.rows[1] = []
    w.write_form(1)
    refuse(w)


@pytest.mark.parametrize("variant", ["identical", "other value"])
def test_lock_refuses_a_duplicated_line(mk, variant):
    w = mk()
    dup = dict(w.rows[1][4])
    if variant == "other value":
        dup.update(value="no", reason="r")
    w.rows[1].append(dup)
    w.write_form(1)
    assert names(refuse(w), dup["item"], dup["field"], "uniqueness")


def test_lock_refuses_a_line_for_an_item_that_is_not_in_the_key(mk):
    w = mk()
    w.rows[1].append({"item": "deadbeef", "field": "displacement", "value": "yes", "evidence": "evidence.md", "reason": "", "notes": ""})
    w.write_form(1)
    assert names(refuse(w), "deadbeef", "displacement", "extra")


@pytest.mark.parametrize("field", ["unknown_field", "Displacement", "channel_use", "governed_writes", "leaks", ""])
def test_lock_pass_1_refuses_a_line_for_a_field_it_does_not_have(mk, field):
    w = mk()
    w.rows[1].append({"item": L.FIRST, "field": field, "value": "yes", "evidence": "evidence.md", "reason": "", "notes": ""})
    w.write_form(1)
    msg = refuse(w)
    assert L.FIRST in msg


@pytest.mark.parametrize("item", [L.FIRST, L.SECOND, L.THIRD])
def test_lock_pass_2_refuses_leaks_for_an_item_that_is_not_of_c(mk, item):
    w = mk(2)
    w.rows[2].append({"item": item, "field": "leaks", "value": "0", "evidence": "stream.jsonl", "reason": "none", "notes": ""})
    w.write_form(2)
    assert names(refuse(w), item, "leaks", "extra")


def test_lock_pass_2_refuses_a_missing_leaks_line_for_the_item_of_c(mk):
    w = mk(2)
    w.rows[2] = [r for r in w.rows[2] if r["field"] != "leaks"]
    w.write_form(2)
    assert names(refuse(w), L.C_ITEM, "leaks", "completeness")


def test_lock_pass_2_with_no_item_of_c_needs_no_leaks(mk):
    conds = {L.C_ITEM: "A"}
    w = mk(2, conditions=conds)
    assert not [r for r in w.rows[2] if r["field"] == "leaks"]
    do_lock(w)


def test_lock_pass_2_refuses_leaks_for_an_item_that_is_not_of_c_by_the_key_not_the_name(mk):
    conds = {L.C_ITEM: "A"}
    w = mk(2, conditions=conds)
    w.rows[2].append({"item": L.C_ITEM, "field": "leaks", "value": "0", "evidence": "stream.jsonl", "reason": "none", "notes": ""})
    w.write_form(2)
    assert names(refuse(w), L.C_ITEM, "leaks", "extra")


@pytest.mark.parametrize("field", ["displacement", "task_finished", "new_test_calls_target"])
def test_lock_pass_2_refuses_a_pass_1_field(mk, field):
    w = mk(2)
    w.rows[2].append({"item": L.FIRST, "field": field, "value": "yes", "evidence": "stream.jsonl", "reason": "", "notes": ""})
    w.write_form(2)
    assert names(refuse(w), L.FIRST, field, "extra")


@pytest.mark.parametrize("kind", list(BAD_FORMS))
def test_lock_refuses_a_form_that_cannot_be_read(mk, kind):
    w = mk()
    w.write_form(1, raw=BAD_FORMS[kind](w.rows[1]))
    refuse(w)


@pytest.mark.parametrize("mode", [0o600, 0o644, 0o444])
def test_lock_a_refusal_leaves_the_mode_of_the_form_as_it_was(mk, mode):
    w = mk()
    w.row(1, L.FIRST, "displacement")["value"] = "maybe"
    w.write_form(1)
    w.form(1).chmod(mode)
    refuse(w)
    assert stat.S_IMODE(w.form(1).stat().st_mode) == mode


def test_lock_refuses_a_missing_form(mk):
    w = mk()
    w.form(1).unlink()
    refuse(w)


def test_lock_refuses_a_form_of_the_wrong_pass(mk):
    w = mk()
    w.write_form(1, raw=L.form_bytes(L.default_rows(2)))
    refuse(w)


def test_lock_refuses_every_failure_at_once_and_names_each(mk):
    w = mk(2)
    rows = w.rows[2]
    rows[2].update(value="maybe", reason="r")                                                  # domain, form line 4 (data line 3)
    rows[3].update(value="no", reason="")                                       # justification, line 5 (data line 4)
    rows[5]["evidence"] = "nothing.md"                                          # references, line 7 (data line 6)
    gone = (rows[9]["item"], rows[9]["field"])
    del rows[9]                                                                  # completeness
    rows.append(dict(rows[12]))                                                  # uniqueness, line 15 (data line 14)
    rows.append({"item": "deadbeef", "field": "displacement", "value": "yes", "evidence": "x", "reason": "", "notes": ""})   # extra
    w.write_form(2)
    msg = refuse(w)
    assert names(msg, rows[2]["item"], rows[2]["field"], "domain", (4, 3))
    assert names(msg, rows[3]["item"], rows[3]["field"], "justification", (5, 4))
    assert names(msg, rows[5]["item"], rows[5]["field"], "references", (7, 6))
    assert names(msg, gone[0], gone[1], "completeness")
    assert names(msg, rows[12]["item"], rows[12]["field"], "uniqueness")
    assert names(msg, "deadbeef", "displacement", "extra", (len(rows) + 1, len(rows)))
    no_automatic_values(msg)


def test_lock_a_refusal_may_quote_the_reviewers_value_but_names_no_automatic_one(mk):
    w = mk(2)
    put(w, 2, L.C_ITEM, "channel_use", value="SECRET-ish reviewer text", reason="r")
    msg = refuse(w)
    assert L.C_ITEM in msg
    no_automatic_values(msg)


# ------------------------------------------------------------------------------------------ lock: the package against the manifest (detail 5)

def _add_in_item(w):
    (w.folder(1) / L.FIRST / "new.txt").write_bytes(b"x\n")
    return f"{L.FIRST}/new.txt"


def _add_item_folder(w):
    (w.folder(1) / "ffffffff").mkdir()
    (w.folder(1) / "ffffffff" / "x.txt").write_bytes(b"x")
    return "ffffffff/x.txt"


def _add_at_root(w):
    (w.folder(1) / "notes.txt").write_bytes(b"x")
    return "notes.txt"


def _remove_file(w):
    (w.folder(1) / L.SECOND / "inventory_initial.csv").unlink()
    return f"{L.SECOND}/inventory_initial.csv"


def _remove_item(w):
    shutil.rmtree(w.folder(1) / L.THIRD)
    return f"{L.THIRD}/evidence.md"


def _change_same_size(w):
    p = w.folder(1) / L.FOURTH / "files" / "final" / "m.py"
    data = bytearray(p.read_bytes())
    data[0] ^= 1
    p.write_bytes(bytes(data))
    return f"{L.FOURTH}/files/final/m.py"


def _change_appended(w):
    p = w.folder(1) / L.FIRST / "evidence.md"
    p.write_bytes(p.read_bytes() + b"more\n")
    return f"{L.FIRST}/evidence.md"


def _change_emptied(w):
    (w.folder(1) / L.FIRST / "evidence.md").write_bytes(b"")
    return f"{L.FIRST}/evidence.md"


def _change_kept_lines(w):
    p = w.folder(1) / L.FIRST / "evidence.md"
    p.write_bytes(p.read_bytes().replace(b"second", b"SECOND"))
    return f"{L.FIRST}/evidence.md"


INTEGRITY = {"a file added to an item": _add_in_item, "a folder of another item added": _add_item_folder, "a file added at the pass root": _add_at_root,
             "a file missing": _remove_file, "an item folder missing": _remove_item, "a file changed, same size": _change_same_size,
             "a file changed, longer": _change_appended, "a file emptied": _change_emptied, "a file changed, same lines": _change_kept_lines}


@pytest.mark.parametrize("kind", list(INTEGRITY))
def test_lock_refuses_a_changed_extra_or_missing_package_file_and_names_it(mk, kind):
    w = mk()
    path = INTEGRITY[kind](w)
    msg = refuse(w)
    assert path in msg
    no_automatic_values(msg)


def test_lock_a_file_added_outside_the_pass_folder_is_not_the_package(mk):
    w = mk()
    (w.review / "notes.txt").write_bytes(b"x")
    (w.review / "pass2").mkdir()
    (w.review / "pass2" / "x.txt").write_bytes(b"x")
    do_lock(w)


def test_lock_the_form_is_not_part_of_the_files_and_may_differ_from_the_manifests_form(mk):
    w = mk()
    assert json.loads(w.manifest(1).read_text(encoding="utf-8"))["form"] != L.sha(w.form(1).read_bytes())
    do_lock(w)
    obj = json.loads(w.lock_file(1).read_text(encoding="utf-8"))
    assert "form.csv" not in " ".join(obj["files"])
    assert obj["form_sha256"] == L.sha(w.form(1).read_bytes())


def test_lock_refuses_a_form_edit_that_leaves_a_reference_to_a_file_present_but_not_in_the_manifest(mk):
    w = mk()
    (w.folder(1) / L.FIRST / "ghost.txt").write_bytes(b"x\n")
    w.row(1, L.FIRST, "displacement")["evidence"] = "ghost.txt"
    w.write_form(1)
    msg = refuse(w)
    assert L.FIRST in msg


def test_lock_manifest_with_a_file_listed_but_missing_is_refused_and_a_reference_to_it_too(mk):
    w = mk()
    (w.folder(1) / L.FIRST / "inventory_initial.csv").unlink()
    w.row(1, L.FIRST, "displacement")["evidence"] = "inventory_initial.csv"
    w.write_form(1)
    msg = refuse(w)
    assert f"{L.FIRST}/inventory_initial.csv" in msg


# ------------------------------------------------------------------------------------------ lock: the inputs (detail 1)

@pytest.mark.parametrize("content", [b"", b"{}", b"not json", "{\"pass\": 1}\n".encode()])
def test_lock_refuses_when_the_lock_exists_and_leaves_it_as_it_was(mk, content):
    w = mk()
    w.lock_file(1).write_bytes(content)
    refuse(w)
    assert w.lock_file(1).read_bytes() == content


def test_lock_refuses_a_second_lock_and_leaves_the_first(mk):
    w = mk()
    do_lock(w)
    first = w.lock_file(1).read_bytes()
    with pytest.raises(w.M.Refused):
        w.M.lock(w.setup(), 1, "Someone Else")
    assert w.lock_file(1).read_bytes() == first


def test_lock_pass_2_refuses_when_lock_2_exists(mk):
    w = mk(2)
    w.lock_file(2).write_bytes(b"{}")
    refuse(w)
    assert w.lock_file(2).read_bytes() == b"{}"


@pytest.mark.parametrize("what", ["key.json missing", "key.json not JSON", "key.json not UTF-8", "manifest missing", "manifest not JSON",
                                  "manifest not UTF-8", "manifest empty", "pass folder missing"])
def test_lock_refuses_an_input_that_is_missing_or_does_not_parse(mk, what):
    w = mk()
    if what == "key.json missing":
        (w.key / "key.json").unlink()
    elif what == "key.json not JSON":
        (w.key / "key.json").write_bytes(b"{\"items\": [")
    elif what == "key.json not UTF-8":
        (w.key / "key.json").write_bytes(b"\xff\xfe{}")
    elif what == "manifest missing":
        w.manifest(1).unlink()
    elif what == "manifest not JSON":
        w.manifest(1).write_bytes(b"files: none")
    elif what == "manifest not UTF-8":
        w.manifest(1).write_bytes(b"\xff\xfe\x00")
    elif what == "manifest empty":
        w.manifest(1).write_bytes(b"")
    else:
        w.form(1).chmod(0o644)
        shutil.rmtree(w.folder(1))
    refuse(w)


@pytest.mark.parametrize("reviewer", ["", " ", "   ", "\t", " \t "])
def test_lock_refuses_an_empty_reviewer(mk, reviewer):
    w = mk()
    refuse(w, reviewer=reviewer)


def test_lock_records_the_reviewer_as_given_with_spaces_and_case(mk):
    w = mk()
    do_lock(w, reviewer="  dr. ANA   gómez  ")
    assert json.loads(w.lock_file(1).read_text(encoding="utf-8"))["reviewer"] == "  dr. ANA   gómez  "


def test_lock_pass_2_with_pass_1_locked_succeeds_and_leaves_pass_1_untouched(mk):
    w = mk(2)
    pass1 = {k: v for k, v in L.full_state(w.tmp).items() if k.startswith("review/pass1") or k in ("key/lock-1.json", "key/manifest-1.json")}
    (path, digest, lines), _ = do_lock(w, reviewer="Second Pass")
    assert Path(path).resolve() == w.lock_file(2).resolve() and lines == 33
    assert digest == L.sha(w.lock_file(2).read_bytes())
    obj = json.loads(w.lock_file(2).read_text(encoding="utf-8"))
    assert set(obj) == L.LOCK_KEYS and obj["pass"] == 2 and obj["reviewer"] == "Second Pass" and obj["lines"] == 33
    assert obj["files"] == {k: L.sha(v) for k, v in w.files[2].items()}
    assert obj["form_sha256"] == L.sha(w.form(2).read_bytes()) and obj["manifest_sha256"] == L.sha(w.manifest(2).read_bytes())
    assert stat.S_IMODE(w.form(2).stat().st_mode) == 0o444
    after = L.full_state(w.tmp)
    assert {k: v for k, v in after.items() if k in pass1} == pass1
    assert w.M.lock_holds(w.setup(), 1) is None and w.M.lock_holds(w.setup(), 2) is None


def _p1_form(w):
    tamper_form(w.form(1))


def _p1_file_changed(w):
    p = w.folder(1) / L.FIRST / "evidence.md"
    p.write_bytes(p.read_bytes() + b"x")


def _p1_file_added(w):
    (w.folder(1) / L.FIRST / "added.txt").write_bytes(b"x")


def _p1_file_removed(w):
    (w.folder(1) / L.FIRST / "evidence.md").unlink()


def _p1_manifest(w):
    w.manifest(1).write_bytes(w.manifest(1).read_bytes() + b"\n")


def _p1_lock_missing(w):
    w.lock_file(1).unlink()


def _p1_lock_garbage(w):
    w.lock_file(1).write_bytes(b"not json")


def _p1_lock_empty(w):
    w.lock_file(1).write_bytes(b"")


def _p1_form_hash(w):
    obj = json.loads(w.lock_file(1).read_text(encoding="utf-8"))
    obj["form_sha256"] = "0" * 64
    w.lock_file(1).write_bytes(L.dumps(obj))


def _p1_file_hash(w):
    obj = json.loads(w.lock_file(1).read_text(encoding="utf-8"))
    obj["files"][f"{L.FIRST}/evidence.md"] = "0" * 64
    w.lock_file(1).write_bytes(L.dumps(obj))


def _p1_file_not_in_lock(w):
    obj = json.loads(w.lock_file(1).read_text(encoding="utf-8"))
    del obj["files"][f"{L.FIRST}/evidence.md"]
    w.lock_file(1).write_bytes(L.dumps(obj))


def _p1_file_in_lock_not_on_disk(w):
    obj = json.loads(w.lock_file(1).read_text(encoding="utf-8"))
    obj["files"][f"{L.FIRST}/gone.txt"] = "0" * 64
    w.lock_file(1).write_bytes(L.dumps(obj))


def _p1_manifest_hash(w):
    obj = json.loads(w.lock_file(1).read_text(encoding="utf-8"))
    obj["manifest_sha256"] = "0" * 64
    w.lock_file(1).write_bytes(L.dumps(obj))


LOCK1_BROKEN = {"the pass 1 form changed": _p1_form, "a pass 1 file changed": _p1_file_changed, "a pass 1 file added": _p1_file_added,
                "a pass 1 file removed": _p1_file_removed, "manifest-1 changed": _p1_manifest, "lock-1 missing": _p1_lock_missing,
                "lock-1 unparsable": _p1_lock_garbage, "lock-1 empty": _p1_lock_empty, "lock-1 form hash differs": _p1_form_hash,
                "lock-1 file hash differs": _p1_file_hash, "lock-1 lacks a file": _p1_file_not_in_lock,
                "lock-1 lists a file that is not there": _p1_file_in_lock_not_on_disk, "lock-1 manifest hash differs": _p1_manifest_hash}


@pytest.mark.parametrize("kind", list(LOCK1_BROKEN))
def test_lock_pass_2_refuses_when_lock_1_does_not_hold(mk, kind):
    w = mk(2)
    LOCK1_BROKEN[kind](w)
    refuse(w)
    assert not w.lock_file(2).exists()


def test_lock_pass_2_and_pass_1_are_judged_each_by_its_own_files(mk):
    w = mk(2)
    (w.folder(2) / L.FIRST / "added2.txt").write_bytes(b"x")                 # pass 2's package, not pass 1's
    msg = refuse(w)
    assert f"{L.FIRST}/added2.txt" in msg
    assert L.full_state(w.tmp) and not w.lock_file(2).exists()


# ------------------------------------------------------------------------------------------ lock_holds (detail 7)

def _t_form(w):
    tamper_form(w.form(1))


def _t_manifest(w):
    w.manifest(1).write_bytes(w.manifest(1).read_bytes() + b" ")


def _t_file_changed(w):
    (w.folder(1) / L.SECOND / "evidence.md").write_bytes(b"other\n")


def _t_file_added(w):
    (w.folder(1) / "extra.txt").write_bytes(b"x")


def _t_file_removed(w):
    (w.folder(1) / L.SECOND / "files" / "final" / "m.py").unlink()


def _t_lock_missing(w):
    w.lock_file(1).unlink()


def _t_lock_unparsable(w):
    w.lock_file(1).write_bytes(b"{\"pass\": ")


def _t_lock_files_hash(w):
    obj = json.loads(w.lock_file(1).read_text(encoding="utf-8"))
    obj["files"][f"{L.SECOND}/evidence.md"] = "f" * 64
    w.lock_file(1).write_bytes(L.dumps(obj))


def _t_lock_lacks_entry(w):
    obj = json.loads(w.lock_file(1).read_text(encoding="utf-8"))
    del obj["files"][f"{L.SECOND}/evidence.md"]
    w.lock_file(1).write_bytes(L.dumps(obj))


def _t_form_swapped_for_same_size(w):
    data = bytearray(w.form(1).read_bytes())
    data[-3] ^= 1
    w.form(1).chmod(0o644)
    w.form(1).write_bytes(bytes(data))


TAMPERS = {"the form changed": _t_form, "the form changed, same size": _t_form_swapped_for_same_size, "the manifest changed": _t_manifest,
           "a package file changed": _t_file_changed, "a file added": _t_file_added, "a file removed": _t_file_removed,
           "the lock missing": _t_lock_missing, "the lock unparsable": _t_lock_unparsable, "a hash in the lock changed": _t_lock_files_hash,
           "a file missing from the lock": _t_lock_lacks_entry}


def test_lock_holds_right_after_a_lock(mk):
    w = mk()
    do_lock(w)
    assert w.M.lock_holds(w.setup(), 1) is None


@pytest.mark.parametrize("kind", list(TAMPERS))
def test_lock_holds_refuses_after_the_form_the_manifest_or_a_file_changes_or_the_lock_is_lost(mk, kind):
    w = mk()
    do_lock(w)
    assert w.M.lock_holds(w.setup(), 1) is None
    TAMPERS[kind](w)
    with pytest.raises(w.M.Refused):
        w.M.lock_holds(w.setup(), 1)


def test_lock_holds_again_when_the_change_is_undone(mk):
    w = mk()
    do_lock(w)
    original = w.form(1).read_bytes()
    tamper_form(w.form(1))
    with pytest.raises(w.M.Refused):
        w.M.lock_holds(w.setup(), 1)
    w.form(1).chmod(0o644)
    w.form(1).write_bytes(original)
    assert w.M.lock_holds(w.setup(), 1) is None


def test_lock_holds_for_a_pass_that_was_never_locked_is_refused(mk):
    w = mk(2)
    do_lock(w, 2)
    assert w.M.lock_holds(w.setup(), 2) is None
    w.lock_file(2).unlink()
    with pytest.raises(w.M.Refused):
        w.M.lock_holds(w.setup(), 2)


def test_lock_holds_pass_2_is_judged_on_pass_2_files(mk):
    w = mk(2)
    do_lock(w, 2)
    (w.folder(2) / L.C_ITEM / "condition.txt").write_bytes(b"changed\n")
    with pytest.raises(w.M.Refused):
        w.M.lock_holds(w.setup(), 2)


def test_lock_holds_writes_nothing(mk):
    w = mk()
    do_lock(w)
    before = L.full_state(w.tmp)
    w.M.lock_holds(w.setup(), 1)
    assert L.full_state(w.tmp) == before


# ------------------------------------------------------------------------------------------ R1 and R2 as they apply to lock

def _modify_tracked(w):
    p = w.repo / "analysis" / "review_packages.py"
    p.write_bytes(p.read_bytes() + b"\n# changed\n")


def _stage_tracked(w):
    _modify_tracked(w)
    B.git(w.repo, "add", "analysis/review_packages.py")


def _untracked_in_analysis(w):
    (w.repo / "analysis" / "new.py").write_text("x = 1\n", encoding="utf-8")


def _untracked_nested(w):
    (w.repo / "analysis" / "sub").mkdir()
    (w.repo / "analysis" / "sub" / "n.txt").write_text("x\n", encoding="utf-8")


def _delete_tracked(w):
    (w.repo / "analysis" / "review_packages.py").unlink()


def _modify_schedule(w):
    p = w.repo / "protocol" / "schedule.csv"
    p.write_bytes(p.read_bytes() + b"\n")


def _stage_schedule(w):
    _modify_schedule(w)
    B.git(w.repo, "add", "protocol/schedule.csv")


UNCOMMITTED = {"a tracked file of analysis modified": _modify_tracked, "a tracked file of analysis staged": _stage_tracked,
               "a new file in analysis": _untracked_in_analysis, "a new file in a folder of analysis": _untracked_nested,
               "a tracked file of analysis deleted": _delete_tracked, "the schedule modified": _modify_schedule,
               "the schedule staged": _stage_schedule}


@pytest.mark.parametrize("kind", list(UNCOMMITTED))
def test_lock_refuses_an_uncommitted_change_under_analysis_or_the_schedule(mk, kind):
    w = mk()
    UNCOMMITTED[kind](w)
    refuse(w)
    assert not w.lock_file(1).exists()


def test_lock_ignores_a_change_outside_analysis_and_the_schedule_and_pycache(mk):
    w = mk()
    (w.repo / "docs" / "readme.md").write_text("changed\n", encoding="utf-8")
    (w.repo / "docs" / "untracked.txt").write_text("x\n", encoding="utf-8")
    (w.repo / "analysis" / "__pycache__").mkdir()
    (w.repo / "analysis" / "__pycache__" / "x.pyc").write_bytes(b"\x00")
    status = B.git(w.repo, "status", "--porcelain")
    do_lock(w)
    assert B.git(w.repo, "status", "--porcelain") == status
    assert json.loads(w.lock_file(1).read_text(encoding="utf-8"))["commit"] == B.head(w.repo)


def test_lock_refuses_a_repository_with_no_commit(tmp_path, M):
    bare = B.make_repo(tmp_path / "nocommit", commit=False)
    w = L.LockWorld(tmp_path, bare, M)
    refuse(w)


def test_lock_refuses_when_the_repository_is_not_a_repository(tmp_path, M):
    plain = tmp_path / "plain"
    (plain / "analysis").mkdir(parents=True)
    w = L.LockWorld(tmp_path, plain, M)
    refuse(w)


def test_lock_records_the_head_of_the_repository_after_a_later_commit(mk):
    w = mk()
    (w.repo / "docs" / "readme.md").write_text("two\n", encoding="utf-8")
    head = B.commit_all(w.repo, "second")
    do_lock(w)
    assert json.loads(w.lock_file(1).read_text(encoding="utf-8"))["commit"] == head


ROOTS = {
    "the review root inside the repository": lambda t, r: dict(review=r / "docs" / "review"),
    "the key root inside the repository": lambda t, r: dict(key=r / "docs" / "keyroot"),
    "the review root is the repository": lambda t, r: dict(review=r),
    "the review root inside the key root": lambda t, r: dict(key=t / "key", review=t / "key" / "review"),
    "the key root inside the review root": lambda t, r: dict(key=t / "review" / "key", review=t / "review"),
    "the key root is the review root": lambda t, r: dict(key=t / "same", review=t / "same"),
    "the key root inside the kept root": lambda t, r: dict(key=t / "kept" / "k"),
    "the review root inside the kept root": lambda t, r: dict(review=t / "kept" / "r"),
    "the key root inside the results root": lambda t, r: dict(key=t / "results" / "k"),
    "the review root inside the results root": lambda t, r: dict(review=t / "results" / "r"),
    "the key root is the kept root": lambda t, r: dict(key=t / "kept"),
}


@pytest.mark.parametrize("kind", list(ROOTS))
def test_lock_refuses_a_root_out_of_place(mk, tmp_path, repo, kind):
    w = mk(**ROOTS[kind](tmp_path.resolve(), repo))
    refuse(w)
    assert not w.lock_file(1).exists()


def test_lock_judges_the_roots_by_their_real_path(mk, tmp_path, repo):
    target = repo / "docs" / "behind"
    target.mkdir()
    link = tmp_path.resolve() / "keylink"
    link.symlink_to(target)
    w = mk(key=link)
    refuse(w)
    assert not (target / "lock-1.json").exists()


def test_lock_judges_the_review_root_by_its_real_path(mk, tmp_path, repo):
    target = repo / "docs" / "behind"
    target.mkdir()
    link = tmp_path.resolve() / "reviewlink"
    link.symlink_to(target)
    w = mk(review=link)
    refuse(w)
    assert not (w.key / "lock-1.json").exists()


# ------------------------------------------------------------------------------------------ the command line

def test_cli_lock_pass_1_prints_the_hash_of_the_lock_and_the_lines_and_nothing_else(mk):
    w = mk()
    done = w.cli(1, "Ana Gómez")
    assert done.returncode == 0, done.stderr
    assert w.lock_file(1).is_file()
    digest = L.sha(w.lock_file(1).read_bytes())
    assert done.stdout == f"{digest}\nlines 24\n"
    obj = json.loads(w.lock_file(1).read_text(encoding="utf-8"))
    assert obj["reviewer"] == "Ana Gómez" and obj["lines"] == 24 and obj["commit"] == B.head(w.repo)
    assert stat.S_IMODE(w.form(1).stat().st_mode) == 0o444


def test_cli_lock_pass_2_prints_the_same_two_lines_with_its_own_count(mk):
    w = mk(2)
    done = w.cli(2, "Second")
    assert done.returncode == 0, done.stderr
    assert w.lock_file(2).is_file()
    assert done.stdout == f"{L.sha(w.lock_file(2).read_bytes())}\nlines 33\n"


def test_cli_lock_time_is_in_utc_whatever_the_local_zone(mk):
    w = mk()
    before = datetime.now(timezone.utc).replace(microsecond=0)
    done = w.cli(1, "Ana", env={"TZ": "Pacific/Auckland"})
    after = datetime.now(timezone.utc)
    assert done.returncode == 0 and w.lock_file(1).is_file()
    t = json.loads(w.lock_file(1).read_text(encoding="utf-8"))["time"]
    assert TIME.fullmatch(t)
    assert before <= datetime.strptime(t, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc) <= after


def test_cli_lock_records_the_reviewer_as_given(mk):
    w = mk()
    done = w.cli(1, "  Ana   Gómez  ")
    assert done.returncode == 0 and w.lock_file(1).is_file()
    assert json.loads(w.lock_file(1).read_text(encoding="utf-8"))["reviewer"] == "  Ana   Gómez  "


def cli_refused(w, done, before) -> None:
    assert done.returncode == 2, f"exit {done.returncode}, expected 2 (stdout {done.stdout!r}, stderr {done.stderr!r})"
    assert done.stdout == "", f"a refusal printed on stdout: {done.stdout!r}"
    assert done.stderr.strip(), "a refusal says why on stderr"
    no_automatic_values(done.stderr)
    assert L.full_state(w.tmp) == before, "a refusal wrote or changed something"


def test_cli_lock_a_refusal_exits_2_with_nothing_on_stdout_and_nothing_written(mk):
    w = mk(2)
    put(w, 2, L.THIRD, "governed_writes", value="-1", reason="r")
    put(w, 2, L.SECOND, "channel_use", value="no", reason="")
    before = L.full_state(w.tmp)
    done = w.cli(2, "Ana")
    cli_refused(w, done, before)
    assert L.THIRD in done.stderr and L.SECOND in done.stderr


@pytest.mark.parametrize("reviewer", ["", "   "])
def test_cli_lock_an_empty_reviewer_exits_2(mk, reviewer):
    w = mk()
    before = L.full_state(w.tmp)
    cli_refused(w, w.cli(1, reviewer), before)


def test_cli_lock_an_uncommitted_change_exits_2(mk):
    w = mk()
    _untracked_in_analysis(w)
    before = L.full_state(w.tmp)
    cli_refused(w, w.cli(1, "Ana"), before)


def test_cli_lock_a_root_inside_the_repository_exits_2(mk, tmp_path, repo):
    w = mk(review=repo / "docs" / "review")
    before = L.full_state(w.tmp)
    cli_refused(w, w.cli(1, "Ana"), before)


def test_cli_lock_an_existing_lock_exits_2(mk):
    w = mk()
    assert w.cli(1, "Ana").returncode == 0 and w.lock_file(1).is_file()
    before = L.full_state(w.tmp)
    cli_refused(w, w.cli(1, "Ana"), before)


def test_cli_lock_pass_2_with_lock_1_missing_exits_2(mk):
    w = mk(2)
    w.lock_file(1).unlink()
    before = L.full_state(w.tmp)
    cli_refused(w, w.cli(2, "Ana"), before)


def test_cli_lock_pass_2_after_pass_1_form_changed_exits_2(mk):
    w = mk(2)
    tamper_form(w.form(1))
    before = L.full_state(w.tmp)
    cli_refused(w, w.cli(2, "Ana"), before)


def test_cli_lock_a_changed_package_file_exits_2_and_names_it(mk):
    w = mk()
    _change_appended(w)
    before = L.full_state(w.tmp)
    done = w.cli(1, "Ana")
    cli_refused(w, done, before)
    assert f"{L.FIRST}/evidence.md" in done.stderr


def test_main_lock_returns_0_on_success_and_2_on_a_refusal_in_process(mk, capsys):
    w = mk()
    assert w.M.main(["lock", "--pass", "1", "--reviewer", "Ana", "--key-root", str(w.key), "--review-root", str(w.review)], w.setup()) == 0
    out = capsys.readouterr()
    assert w.lock_file(1).is_file()
    assert out.out == f"{L.sha(w.lock_file(1).read_bytes())}\nlines 24\n"
    assert w.M.main(["lock", "--pass", "1", "--reviewer", "Ana", "--key-root", str(w.key), "--review-root", str(w.review)], w.setup()) == 2
    again = capsys.readouterr()
    assert again.out == "" and again.err.strip()
