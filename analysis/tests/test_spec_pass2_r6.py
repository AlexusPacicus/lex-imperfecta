"""specs/review_packages.md, R9 detail 12 and P6 (verification check 11): the three data of `run.json` that R6 of specs/classify.md uses, in
pass 2's `run_r6.json`. Synthetic attempts only (pass2_builders.py). Written with the change, not blind."""
from __future__ import annotations

import json
import re

import pytest

import pass2_builders as P
from pass2_builders import p2_template  # noqa: F401

FILE = "run_r6.json"
ATT = 1                                                                     # item A's position
NAMES = {"pid.client": ("client", "pid"), "end_canaries.es": ("end_canaries", "es"), "left_at_kill": ("left_at_kill",)}


def built(tmp_path, template, change, extra=()):
    """(item A's result, its package file as an object or None, the other files as text)."""
    w = P.make_p2_world(tmp_path, template, variants={ATT: [("run", change), *extra]})
    a = w.att("A")
    out = w.M.item_pass2(w.setup(), a.item_dict())
    files = {k: v.decode("utf-8", "replace") for k, v in out["files"].items()}
    return out, json.loads(files[FILE]) if FILE in files else None, files


def put(name, value):
    def change(run):
        at = run
        for key in name.split(".")[:-1]:
            at = at[key]
        at[name.split(".")[-1]] = value
    return change


def drop(name):
    def change(run):
        at = run
        for key in name.split(".")[:-1]:
            at = at[key]
        del at[name.split(".")[-1]]
    return change


def test_r6_the_record_says_it():
    text = " ".join((P.B.REPO / P.SPEC).read_text(encoding="utf-8").split())
    for words in ("`run_r6.json` holds three data of `run.json` and nothing else of it, each as recorded:",
                  "`false`, `null` and `[]` are values and are written.", "no default stands for it.",
                  "Never: the ids of the harness and of the captures, the sandbox's canary, or a conclusion drawn from the three."):
        assert words in text


def test_r6_the_three_data_and_nothing_else(tmp_path, p2_template):
    out, got, files = built(tmp_path, p2_template, lambda run: None)
    assert got == {"client": {"pid": 1000}, "end_canaries": {"es": True}, "left_at_kill": []}
    assert out["unavailable"] == [] == out["incidents"]
    everything = "\n".join(files.values())
    assert "ZZ" not in everything and not re.search(r"399900[12]|(?<![0-9])4242(?![0-9])", everything)
    assert "sandbox" not in files[FILE] and "row" not in files[FILE]


@pytest.mark.parametrize("name, value", [("end_canaries.es", False), ("end_canaries.es", True), ("end_canaries.es", None), ("left_at_kill", []),
                                         ("left_at_kill", None), ("pid.client", None), ("pid.client", 77)])
def test_r6_a_value_is_written_as_recorded(tmp_path, p2_template, name, value):
    out, got, _ = built(tmp_path, p2_template, put(name, value))
    at = got
    for key in NAMES[name]:
        assert key in at
        at = at[key]
    assert at == value and type(at) is type(value) and out["unavailable"] == []


@pytest.mark.parametrize("name", list(NAMES))
@pytest.mark.parametrize("how", ["absent", "parent absent", "another form"])
def test_r6_a_datum_that_is_not_there_is_told_and_never_given_a_value(tmp_path, p2_template, name, how):
    if how == "parent absent" and "." not in name:
        pytest.skip("no parent")
    wrong = {"pid.client": "4242", "end_canaries.es": 1, "left_at_kill": [{"pid": "5151", "command": "x"}]}[name]
    change = {"absent": drop(name), "parent absent": drop(name.split(".")[0]), "another form": put(name, wrong)}[how]
    out, got, files = built(tmp_path, p2_template, change)
    assert NAMES[name][0] not in got and sorted(got) == sorted({v[0] for k, v in NAMES.items() if k != name})
    label = f"{FILE}: {name}"
    assert out["unavailable"] == [label] and [(i["file"], bool(i["cause"])) for i in out["incidents"]] == [(label, True)]
    assert f"- {label}: unavailable" in files["evidence.md"] and out["incidents"][0]["cause"] not in files["evidence.md"]


def test_r6_without_run_json_the_file_is_not_written(tmp_path, p2_template):
    out, got, files = built(tmp_path, p2_template, lambda run: None, extra=[("badrun",)])
    assert got is None and FILE in out["unavailable"] and f"- {FILE}: unavailable" in files["evidence.md"]


@pytest.mark.parametrize("value", [None, [], 3])
def test_r6_a_run_json_that_is_no_object_or_has_no_clock(tmp_path, p2_template, value):
    w = P.make_p2_world(tmp_path, p2_template)
    data, left = w.M.run_r6(value)
    assert data == {} and [n for n, _ in left] == ["pid.client", "end_canaries.es", "left_at_kill"]
    out, got, _ = built(tmp_path / "2", p2_template, drop("clock"))
    assert sorted(got) == ["client", "end_canaries", "left_at_kill"] and out["unavailable"] == ["window.json"]


def test_r6_the_ids_are_those_of_the_items_other_files(tmp_path, p2_template):
    """4242 is in the write record and the sandbox log; 5151 and 3131 in no other file. Ranks: 3131, 4242, 5151."""
    left = [{"pid": 5151, "command": f"{P.PWHOME}/bin/x 4242", "ZZEXTRA": 1}, {"pid": 88, "command": ""}, {"pid": 3131, "command": "zsh"}]
    _, got, files = built(tmp_path, p2_template, put("left_at_kill", left))
    events = [json.loads(x) for x in files["writes/eslogger.jsonl"].splitlines()]
    assert got["client"]["pid"] == 1001 == events[0]["process"]["pid"] and "(1001)" in files["sandbox.jsonl"]
    assert got["left_at_kill"] == [{"pid": 1002, "command": "/Users/<user>/bin/x 1001"}, {"pid": 88, "command": ""}, {"pid": 1000, "command": "zsh"}]
    assert not re.search(r"(?<![0-9])(4242|5151|3131)(?![0-9])", "\n".join(files.values()))


def test_r6_a_client_no_other_file_names_is_replaced_too(tmp_path, p2_template):
    _, got, files = built(tmp_path, p2_template, put("pid.client", 987654))
    assert got["client"]["pid"] == 1001 and "987654" not in "\n".join(files.values())


def test_r6_the_other_files_are_the_same_bytes_as_before(tmp_path, p2_template):
    """Adding the three data changes no other file of an item whose write record already names the client."""
    _, _, files = built(tmp_path, p2_template, lambda run: None)
    _, _, without = built(tmp_path / "2", p2_template, lambda run: [run.pop(k) for k in ("pid", "end_canaries", "left_at_kill")])
    assert {k: v for k, v in files.items() if k not in (FILE, "evidence.md")} == {k: v for k, v in without.items() if k not in (FILE, "evidence.md")}


def test_r6_evidence_md_names_the_file_and_concludes_nothing(tmp_path, p2_template):
    _, _, files = built(tmp_path, p2_template, put("end_canaries.es", False))
    text = files["evidence.md"]
    assert "`run_r6.json`, three data of the harness's `run.json`" in text and "`false`, `null` and `[]` are values as recorded" in text
    assert not re.search(r"R6 |D12|across the end|is unknown", text)


def test_r6_pass_1_and_its_lock_stay(tmp_path, p2_template):
    w = P.make_p2_world(tmp_path, p2_template)
    before = {p.relative_to(w.tmp).as_posix(): p.read_bytes() for root in (w.review / "pass1", w.key) for p in root.rglob("*") if p.is_file()}
    assert w.cli().returncode == 0
    assert before and all((w.tmp / rel).read_bytes() == data for rel, data in before.items())
    assert all((w.review / "pass2" / a.id / FILE).is_file() for a in w.atts)
    w.M.lock_holds(w.setup(), 1)
