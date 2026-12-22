"""Tests of specs/review_packages.md, `join` detail 2, "The row's form" (22 December 2026), and the row part of check 8 of section 8.

`key.json` holds the row as an integer; the harness writes it as text (`"12"`), and the classification (in `provenance`) and the
score copy it. A JSON integer from 1, or a text of ASCII digits with no leading zero, names that row; anything else is no row and is
refused as a `row` that differs; `key` and `condition` are compared as written. The worlds are join_builders.py's, which write the row
as an integer; these tests change it in the two files that `join` compares. Everything runs end to end through `join`.

A refusal is checked twice: nothing is written or changed, and the same world with the changed field put back to the builder's value
joins, so the changed field is the only cause of the refusal (no message is relied on).
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

import join_builders as J

CLS, SCORE = "classification.json", "score.json"
FILES = [pytest.param(CLS, id="cls"), pytest.param(SCORE, id="score")]
ABSENT = object()                       # the key `row` is not in the object


@pytest.fixture(scope="module")
def row_template(tmp_path_factory) -> Path:
    """A committed study repository holding the record, never modified: tests work on copies."""
    return J.template_repo_for_join(tmp_path_factory.mktemp("join_row_study") / "repo")


# ------------------------------------------------------------------------------------------ changing the two files
def part(obj: dict, name: str) -> dict:
    """The object of `name` that holds `key`, `row` and `condition`."""
    return obj["provenance"] if name == CLS else obj


def setter(name: str, field: str, value):
    """A cls_edit or score_edit: puts `value` in `field` (ABSENT removes it)."""
    def edit(obj: dict) -> dict:
        if value is ABSENT:
            del part(obj, name)[field]
        else:
            part(obj, name)[field] = value
        return obj
    return edit


def as_text(name: str):
    """A cls_edit or score_edit: the row as the harness writes it."""
    def edit(obj: dict) -> dict:
        target = part(obj, name)
        assert type(target["row"]) is int
        target["row"] = str(target["row"])
        return obj
    return edit


def path_of(w: J.JoinWorld, it: J.Item, name: str) -> Path:
    return (w.classify if name == CLS else w.score) / it.attempt / name


def rewrite(w: J.JoinWorld, it: J.Item, name: str, edit) -> None:
    """Changes one built file in place (the classify and score folders are under no lock)."""
    path = path_of(w, it, name)
    obj = edit(json.loads(path.read_bytes().decode("utf-8")))
    path.write_bytes(J.classify_json_bytes(obj))


def joined(w: J.JoinWorld):
    """Runs `join`, which must succeed: a refusal is an assertion failure that says so."""
    try:
        return w.M.join(w.setup())
    except w.M.Refused as exc:
        raise AssertionError(f"join refused: {exc}") from None


def outputs(w: J.JoinWorld) -> tuple[bytes, dict]:
    csv_path, json_path = w.key / J.AGREEMENT, w.key / J.AGREEMENT_JSON
    assert csv_path.is_file() and json_path.is_file(), "an output was not written"
    return csv_path.read_bytes(), json.loads(json_path.read_bytes().decode("utf-8"))


def assert_row_refused(w: J.JoinWorld) -> None:
    before = w.state()
    try:
        w.M.join(w.setup())
    except w.M.Refused:
        pass
    else:
        raise AssertionError("join accepted the world instead of refusing it")
    assert w.state() == before, "the function changed something while refusing"
    proc = w.cli()
    assert proc.returncode == 2 and proc.stdout == "", (proc.returncode, proc.stdout, proc.stderr)
    assert w.state() == before, "the command changed something while refusing"


# ================================================================================ the harness's text is the integer's row
@pytest.mark.parametrize("names", [pytest.param((CLS, SCORE), id="both"), pytest.param((CLS,), id="cls"),
                                   pytest.param((SCORE,), id="score")])
def test_row_as_text_joins_as_the_integer_does(tmp_path, row_template, names):
    # one world, joined with integers, then joined again with only `row` rewritten as text in the named files
    w = J.make_join_world(tmp_path, row_template)
    joined(w)
    int_csv, int_json = outputs(w)
    assert int_csv == w.agreement_bytes()
    (w.key / J.AGREEMENT).unlink()
    (w.key / J.AGREEMENT_JSON).unlink()
    changed = set()
    for it in w.items:
        for name in names:
            old = path_of(w, it, name).read_bytes()
            rewrite(w, it, name, as_text(name))
            new = json.loads(path_of(w, it, name).read_bytes())
            assert part(new, name)["row"] == str(it.row)
            restored = json.loads(path_of(w, it, name).read_bytes())
            part(restored, name)["row"] = it.row
            assert restored == json.loads(old), "something but the row's form changed"
            changed.add(f"{'classify' if name == CLS else 'score'}/{it.attempt}/{name}")
    joined(w)
    text_csv, text_json = outputs(w)
    assert text_csv == int_csv
    assert text_json["fields"] == int_json["fields"]
    assert sorted(text_json["inputs"]) == sorted(int_json["inputs"])
    assert {n for n, digest in text_json["inputs"].items() if digest != int_json["inputs"][n]} == changed
    assert {n: text_json["inputs"][n] for n in changed} == {
        n: J.sha(((w.classify if n.startswith("classify/") else w.score) / n.split("/", 1)[1]).read_bytes()) for n in changed}


def text_rows(items: list) -> None:
    for it in items:
        it.cls_edit, it.score_edit = as_text(CLS), as_text(SCORE)


@pytest.mark.parametrize("entry", ["main", "cli"])
def test_row_as_text_joins_through_the_command_line(tmp_path, row_template, capsys, entry):
    w = J.make_join_world(tmp_path, row_template, edit=text_rows)
    for it in w.items:
        assert [part(json.loads(path_of(w, it, n).read_bytes()), n)["row"] for n in (CLS, SCORE)] == [str(it.row)] * 2
    if entry == "main":
        code = w.M.main(["join", "--classify", str(w.classify), "--score", str(w.score), "--measures", str(w.measures),
                         "--key-root", str(w.key), "--review-root", str(w.review)], setup=w.setup())
        out, err = capsys.readouterr()
    else:
        proc = w.cli()
        code, out, err = proc.returncode, proc.stdout, proc.stderr
    assert code == 0, (code, err)
    data, _ = outputs(w)
    assert data == w.agreement_bytes()
    n = w.counts()
    assert out.splitlines() == [J.sha(data), f"items {n['items']} lines {n['lines']} comparable {n['comparable']} "
                                             f"disagreements {n['disagreements']}"]


@pytest.mark.parametrize("name", FILES)
def test_row_one_as_text_joins(tmp_path, row_template, name):
    # the smallest row the record allows
    def edit(items):
        items[0].row = 1
        setattr(items[0], "cls_edit" if name == CLS else "score_edit", as_text(name))
    w = J.make_join_world(tmp_path, row_template, edit=edit)
    joined(w)
    assert outputs(w)[0] == w.agreement_bytes()


# ============================================================================================================ refusals
def refused_then_joins(tmp_path, row_template, name: str, field: str, value, row: int | None = None) -> None:
    """The first item's `field` in file `name` is `value` (its row `row`, when given): refused; put back, it joins."""
    def edit(items):
        if row is not None:
            items[0].row = row
        setattr(items[0], "cls_edit" if name == CLS else "score_edit", setter(name, field, value))
    w = J.make_join_world(tmp_path, row_template, edit=edit)
    it = w.items[0]
    good = {"row": it.row, "key": it.attempt, "condition": it.cond}
    assert_row_refused(w)
    rewrite(w, it, name, setter(name, field, good[field]))
    joined(w)


# another row, as text or as integer: 33 is another item's row (the first item's is 12)
@pytest.mark.parametrize("name", FILES)
@pytest.mark.parametrize("value", [pytest.param("33", id="text"), pytest.param(33, id="int")])
def test_another_row_is_refused(tmp_path, row_template, name, value):
    refused_then_joins(tmp_path, row_template, name, "row", value)


# forms that are no row, each written for the first item, whose row is 12
NO_ROW = {
    "space-before": " 12", "space-after": "12 ", "newline-after": "12\n", "leading-zero": "012", "plus": "+12", "minus": "-12",
    "decimal-point": "12.0", "empty": "", "exponent-ten": "1e1", "exponent": "1.2e1", "underscore": "1_2",
    "full-width": "\uff11\uff12", "arabic-indic": "\u0661\u0662", "superscript": "\u00b9\u00b2",
    "null": None, "list-int": [12], "list-text": ["12"], "absent": ABSENT,
}


@pytest.mark.parametrize("name", FILES)
@pytest.mark.parametrize("form", list(NO_ROW))
def test_a_form_that_is_no_row_is_refused(tmp_path, row_template, name, form):
    refused_then_joins(tmp_path, row_template, name, "row", NO_ROW[form])


# a JSON number with a decimal point and a boolean, which Python calls equal to the item's integer
@pytest.mark.parametrize("name", FILES)
@pytest.mark.parametrize("value,row", [pytest.param(12.0, None, id="float"), pytest.param(True, 1, id="true")])
def test_a_float_or_a_boolean_equal_to_the_row_is_refused(tmp_path, row_template, name, value, row):
    refused_then_joins(tmp_path, row_template, name, "row", value, row)


@pytest.mark.parametrize("name", FILES)
@pytest.mark.parametrize("field,value", [pytest.param("key", "20261201T0900-r12a2", id="key"),
                                         pytest.param("condition", "C", id="condition")])
def test_another_key_or_condition_with_a_text_row_is_refused(tmp_path, row_template, name, field, value):
    # the row is the item's, as text, in both files; only `field` differs, in one. The control puts `field` and, so that this
    # stays a test of `field` alone, the integer row back.
    def edit(items):
        it = items[0]
        it.cls_edit, it.score_edit = as_text(CLS), as_text(SCORE)
        first = it.cls_edit if name == CLS else it.score_edit
        setattr(it, "cls_edit" if name == CLS else "score_edit", lambda obj: setter(name, field, value)(first(obj)))
    w = J.make_join_world(tmp_path, row_template, edit=edit)
    it = w.items[0]
    assert_row_refused(w)
    for other in (CLS, SCORE):
        rewrite(w, it, other, setter(other, "row", it.row))
    rewrite(w, it, name, setter(name, field, it.attempt if field == "key" else it.cond))
    joined(w)
