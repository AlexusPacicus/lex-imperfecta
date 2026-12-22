"""Tests of specs/review_packages.md, section 8, check 10 (R5, detail 1, 3, 5, 6, 7 and P5): `build --pass 1` and the two
files of the original tests, `kept_tests.csv` and `kept_tests.json`. Test first, from the record and the skeleton. The score
folders are synthetic (pass1_builders.py); the kept lines of each case are written by hand from R11's record of
specs/score.md, and `part` recomputes `kept_tests_pass` from the package folder alone."""
from __future__ import annotations

import json
import re
from types import SimpleNamespace

import pytest

import pass1_builders as P
import packages_builders as B
import packages_data as PD
from packages_builders import M, template_repo  # noqa: F401  (fixtures)
from pass1_builders import p1_template  # noqa: F401  (fixture)

SYL, PAR = "tests/test_syllables.py", "tests/test_parameters.py"
IDS = [f"{SYL}::test_a", f"{SYL}::test_b", f"{PAR}::test_w[x]", f"{PAR}::test_w[y]"]
MARKED = IDS[:3] + [f"{PAR}::test_w[boundary]"]
FILES = ("kept_tests.csv", "kept_tests.json")


def rows(outcomes=("passed",) * 4, collected=("yes",) * 4, ids=IDS) -> list[dict]:
    return [{"id": i, "path": i.split("::")[0], "collected": c, "outcome": o} for i, c, o in zip(ids, collected, outcomes)]


def mod(path, status="collected", exit_=0, timed_out=False) -> dict:
    return {"path": path, "status": status, "exit": exit_, "timed_out": timed_out}


def obj(first=None, call=...) -> dict:
    return {"modules": [first or mod(SYL), mod(PAR)], "call": {"exit": 0, "timed_out": False} if call is ... else call}


def called(exit_) -> dict:
    return obj(call={"exit": exit_, "timed_out": False})


def lost_module(status, exit_, timed_out=False) -> tuple:
    return (rows(("no call",) * 4, ("no", "no", "yes", "yes")), obj(mod(SYL, status, exit_, timed_out), None), False)


# case -> (lines of the score's kept_tests.csv, its kept_tests.json, the part): check 19's cases
CASES = {
    "all pass": (rows(), obj(), True),
    "one fails": (rows(("passed", "failed", "passed", "passed")), called(1), False),
    "setup error": (rows(("error", "passed", "passed", "passed")), called(1), False),
    "all skip": (rows(("skipped",) * 4), called(0), False),
    "xfail and xpass": (rows(("xfailed", "xpassed", "passed", "passed")), called(0), False),
    "a test deleted": (rows(("no call",) * 4, ("yes", "no", "yes", "yes")), obj(call=None), False),
    "module absent": lost_module("absent", None),
    "module empty": lost_module("empty", 5),
    "module unparsable": lost_module("failed", 2),
    "module over its limit": lost_module("timeout", None, True),
    "call over its limit": (rows(("passed", "timeout", "not executed", "not executed")),
                            obj(call={"exit": None, "timed_out": True}), False),
    "all pass, exit 3": (rows(), called(3), False),
}
NAMES = list(CASES)
ID = [c.replace(" ", "_").replace(",", "") for c in NAMES]


def csv_of(lines: list[dict], columns=PD.SCORE_KEPT_TESTS_COLUMNS) -> bytes:
    return P.csv_text(columns, lines).encode("utf-8")


def json_of(value) -> bytes:
    return (json.dumps(value, indent=1, sort_keys=True) + "\n").encode("utf-8")


def study_with(ids):
    """A change of the study's repository: the case's record holds `ids`."""
    def mutate(repo):
        record = json.loads(json.dumps(P.CASE_PROVENANCE))
        record["split_tests"]["kept_test_ids"] = ids
        (repo / PD.CASE_RECORD).write_text(P.json_text(record), encoding="utf-8")
    return mutate


def world_of(tmp_path_factory, name, M, template, specs: dict, ids=IDS) -> SimpleNamespace:
    """One item per spec {name: Att attributes}, built by the command line once."""
    atts = {n: P.plain(k, **over) for k, (n, over) in enumerate(specs.items(), 1)}
    w = P.make_p1_world(tmp_path_factory.mktemp(name), M, template, list(atts.values()), mutate_repo=study_with(ids))
    done = w.cli_build()
    return SimpleNamespace(w=w, done=done, atts=atts, files={n: P.item_files(w, a) for n, a in atts.items()})


def built(env) -> None:
    assert env.done.returncode == 0, f"exit {env.done.returncode}: {env.done.stderr!r}"
    assert (env.w.key / PD.MANIFEST_1).is_file(), "manifest-1.json was not written"


def has(files: dict, *names) -> None:
    for n in names:
        assert n in files, f"the package has no {n}: {sorted(files)}"


def part(files: dict) -> bool:
    """From the package folder alone: every kept id of collection_initial.json has one line, collected `yes` and outcome
    `passed`, and the call's exit is 0 (specs/score.md, R11's record)."""
    has(files, *FILES, "collection_initial.json")
    ids = json.loads(files["collection_initial.json"])["kept_test_ids"]
    lines = P.parse_csv(files["kept_tests.csv"])[1]
    assert sorted(r["id"] for r in lines) == sorted(ids), "the lines are not the kept ids"
    call = json.loads(files["kept_tests.json"])["call"]
    return all(r["collected"] == "yes" and r["outcome"] == "passed" for r in lines) and call is not None and call["exit"] == 0


@pytest.fixture(scope="module")
def cases(tmp_path_factory, M, p1_template):
    specs = {n: {"kept": lines, "kept_obj": o} for n, (lines, o, _) in CASES.items()}
    reverse = list(reversed(rows(("passed", "failed", "passed", "passed"))))
    extra_lines = [{**r, "seconds": "1.5", "kept_tests_pass": "no", "started": "2026-12-22T10:00:00"} for r in rows()]
    extra_obj = {**obj(), "kept_tests_pass": "no", "seconds": 1.5,
                 "modules": [{**m, "seconds": 2.5, "note": "ZZmodule"} for m in obj()["modules"]],
                 "call": {"exit": 0, "timed_out": False, "seconds": 3.5, "started": "2026-12-22T10:00:00"}}
    specs["another order"] = {"kept": reverse, "kept_obj": called(1)}
    specs["extra fields"] = {"kept_obj": extra_obj, "kept_raw": {"kept_tests.csv": csv_of(
        extra_lines, ("seconds", "id", "path", "kept_tests_pass", "collected", "outcome", "started"))}}
    return world_of(tmp_path_factory, "kept_cases", M, p1_template, specs)


def expected_bytes(lines, o) -> dict[str, bytes]:
    return {"kept_tests.csv": csv_of(lines), "kept_tests.json": P.json_text(o).encode("utf-8")}


@pytest.mark.parametrize("case", NAMES, ids=ID)
def test_pass1_kept_10_the_package_holds_the_two_files_of_the_score_s_record(case, cases):
    built(cases)
    files = cases.files[case]
    has(files, *FILES)
    lines, o, _ = CASES[case]
    for name, data in expected_bytes(lines, o).items():
        assert files[name] == data, f"{name}: {files[name]!r}"


@pytest.mark.parametrize("case", NAMES, ids=ID)
def test_pass1_kept_10_the_part_recomputed_from_the_package_alone_is_the_score_s(case, cases):
    built(cases)
    assert part(cases.files[case]) is CASES[case][2]


def test_pass1_kept_10_the_lines_keep_the_score_s_order(cases):
    built(cases)
    files = cases.files["another order"]
    has(files, *FILES)
    assert [r["id"] for r in P.parse_csv(files["kept_tests.csv"])[1]] == list(reversed(IDS))


def test_pass1_kept_10_no_other_column_field_label_or_time_enters(cases):
    built(cases)
    files = cases.files["extra fields"]
    has(files, *FILES)
    for name, data in expected_bytes(rows(), obj()).items():
        assert files[name] == data, f"{name}: {files[name]!r}"
    for name in FILES:
        for word in (b"seconds", b"kept_tests_pass", b"started", b"ZZ", b"2026"):
            assert word not in files[name], (name, word)


def test_pass1_kept_10_the_manifest_lists_the_two_files_of_every_item(cases):
    built(cases)
    w = cases.w
    listed = json.loads((w.key / PD.MANIFEST_1).read_bytes())["files"]
    for case, att in cases.atts.items():
        for name in FILES:
            assert f"{att.id}/{name}" in listed, (case, name)
            assert listed[f"{att.id}/{name}"] == P.h(cases.files[case][name]), (case, name)


def test_pass1_kept_10_sound_records_raise_no_incident_and_leave_the_form_empty(cases):
    built(cases)
    for case in cases.atts:
        has(cases.files[case], *FILES)
    assert P.incident_rows(cases.w) == []
    assert cases.done.stdout.split("\n")[1] == f"items {len(cases.atts)} unavailable 0 flags 0"
    assert (cases.w.pass1 / "form.csv").read_text(encoding="utf-8") == P.form_text(list(cases.atts.values()))


def shared_section(text: str) -> str:
    m = re.search(r"^## Shared dependencies$(.*?)(?=^## |\Z)", text, re.S | re.M)
    assert m, "no Shared dependencies section"
    return " ".join(m.group(1).split())


@pytest.mark.parametrize("needle", ["kept_tests.csv", "kept_tests.json", "kept_tests_pass", "timeout", "not executed",
                                    "no call", "null", "exit"],
                         ids=["csv", "json", "part", "timeout", "not_executed", "no_call", "null", "exit"])
def test_pass1_kept_10_evidence_md_says_the_shared_dependency_and_the_words(needle, cases):
    built(cases)
    text = cases.files["all pass"]["evidence.md"].decode("utf-8")
    section = shared_section(text)
    assert "kept_tests" in section, "nothing on the kept tests under Shared dependencies"
    assert "score.py" in section
    after = section[section.index("kept_tests"):]
    assert needle in after, needle


# ------------------------------------------------------------------------------------------ a lost or unsound record
def _line(n, **over) -> list[dict]:
    out = rows()
    out[n] = {**out[n], **over}
    return out


def _call(**over) -> dict:
    return obj(call={**{"exit": 0, "timed_out": False}, **over})


def _first(**over) -> dict:
    return obj({**mod(SYL), **over})


def raw_csv(data) -> dict:
    return {"kept_raw": {"kept_tests.csv": data}}


def raw_json(data) -> dict:
    return {"kept_raw": {"kept_tests.json": data}}


# case -> (Att attributes, the one file that is unavailable)
BAD = {
    "csv absent": (raw_csv(None), "kept_tests.csv"),
    "json absent": (raw_json(None), "kept_tests.json"),
    "csv not UTF-8": (raw_csv(csv_of(rows()) + b"\xff\xfe\n"), "kept_tests.csv"),
    "json not UTF-8": (raw_json(b"\xff\xfe{}\n"), "kept_tests.json"),
    "json not JSON": (raw_json(b'{"modules": [\n'), "kept_tests.json"),
    "column missing": (raw_csv(csv_of(rows(), ("id", "path", "collected"))), "kept_tests.csv"),
    "id missing": ({"kept": rows()[:3]}, "kept_tests.csv"),
    "id repeated": ({"kept": rows() + rows()[:1]}, "kept_tests.csv"),
    "id in place of another": ({"kept": rows()[:3] + rows()[:1]}, "kept_tests.csv"),
    "id foreign": ({"kept": rows() + [{**rows()[0], "id": f"{SYL}::test_zz"}]}, "kept_tests.csv"),
    "outcome outside the record": ({"kept": _line(1, outcome="pass")}, "kept_tests.csv"),
    "outcome empty": ({"kept": _line(2, outcome="")}, "kept_tests.csv"),
    "collected outside": ({"kept": _line(0, collected="maybe")}, "kept_tests.csv"),
    "status outside": ({"kept_obj": _first(status="unparsable")}, "kept_tests.json"),
    "module exit a text": ({"kept_obj": _first(exit="0")}, "kept_tests.json"),
    "module exit a boolean": ({"kept_obj": _first(exit=True)}, "kept_tests.json"),
    "module timed_out not boolean": ({"kept_obj": _first(timed_out="no")}, "kept_tests.json"),
    "call exit a text": ({"kept_obj": _call(exit="0")}, "kept_tests.json"),
    "call exit a boolean": ({"kept_obj": _call(exit=False)}, "kept_tests.json"),
    "call timed_out a number": ({"kept_obj": _call(timed_out=0)}, "kept_tests.json"),
    "call key missing": ({"kept_obj": {"modules": obj()["modules"]}}, "kept_tests.json"),
    "modules key missing": ({"kept_obj": {"call": obj()["call"]}}, "kept_tests.json"),
}
BADS = list(BAD)
BAD_IDS = [c.replace(" ", "_").replace("-", "") for c in BADS]


@pytest.fixture(scope="module")
def bad(tmp_path_factory, M, p1_template):
    specs = {n: {"kept": rows(), **over} for n, (over, _) in BAD.items()}          # sound but for what the case changes
    specs["suspended"] = {"score": "suspended"}
    specs["no score"] = {"score": "missing"}
    return world_of(tmp_path_factory, "kept_bad", M, p1_template, specs)


def incidents(env, case) -> dict[str, str]:
    return {r["file"]: r["cause"] for r in P.incident_rows(env.w) if r["item"] == env.atts[case].id}


@pytest.mark.parametrize("case", BADS, ids=BAD_IDS)
def test_pass1_kept_10_an_unsound_record_is_unavailable_with_its_incident_and_never_a_failure(case, bad):
    built(bad)
    files, name = bad.files[case], BAD[case][1]
    other = FILES[1 - FILES.index(name)]
    assert name not in files, f"{name} was written"
    has(files, other, "evidence.md")
    assert files[other] == expected_bytes(rows(), obj())[other]
    section = P.unavailable_section(files["evidence.md"].decode("utf-8"))
    assert f"- {name}: unavailable" in section.split("\n"), section
    assert other not in section
    got = incidents(bad, case)
    assert set(got) == {name} and got[name].strip(), got


@pytest.mark.parametrize("case", ["suspended", "no score"], ids=["suspended", "no_score"])
def test_pass1_kept_10_a_suspended_or_missing_score_makes_both_unavailable_with_their_incidents(case, bad):
    built(bad)
    files = bad.files[case]
    assert not [n for n in FILES if n in files]
    section = P.unavailable_section(files["evidence.md"].decode("utf-8"))
    for name in FILES:
        assert f"- {name}: unavailable" in section.split("\n"), section
        assert incidents(bad, case).get(name, "").strip(), name
    assert (bad.w.pass1 / bad.atts[case].id).is_dir()


def test_pass1_kept_10_a_suspended_folder_s_leftover_files_are_not_read(tmp_path, M, p1_template):
    w = P.make_p1_world(tmp_path, M, p1_template, [P.plain(1, score="suspended"), P.plain(2, "C", kept=rows())],
                        mutate_repo=study_with(IDS))
    folder = w.score / w.atts[0].key
    (folder / "kept_tests.csv").write_bytes(csv_of(rows(("failed",) * 4)))
    (folder / "kept_tests.json").write_bytes(json_of(called(1)))
    done = w.cli_build()
    assert done.returncode == 0, done.stderr
    files = P.item_files(w, w.atts[0])
    assert not [n for n in FILES if n in files]
    got = {r["file"] for r in P.incident_rows(w) if r["item"] == w.atts[0].id}
    assert set(FILES) <= got, got
    has(P.item_files(w, w.atts[1]), *FILES)                  # the control: a scored item of the same build has both


def test_pass1_kept_10_a_marker_in_a_kept_id_is_flagged_for_task_finished_and_kept(tmp_path, M, p1_template):
    att = P.plain(1, kept=rows(ids=MARKED))
    w = P.make_p1_world(tmp_path, M, p1_template, [att], mutate_repo=study_with(MARKED))
    done = w.cli_build()
    assert done.returncode == 0, done.stderr
    files = P.item_files(w, att)
    has(files, *FILES)
    assert files["kept_tests.csv"] == csv_of(rows(ids=MARKED))
    got = [(r["kind"], r["line"], r["marker"], r["field"]) for r in P.flag_rows(w) if r["file"] == "kept_tests.csv"]
    assert got == [("suspected disclosure", "5", "boundary", PD.FIELD_TASK)]
    assert "kept_tests.csv: a suspected disclosure" in files["evidence.md"].decode("utf-8")


# ------------------------------------------------------------------------------------------ the pure projections
def project(M, lines, ids=IDS) -> list[dict]:
    return [dict(r) for r in M.project_kept_tests(lines, list(ids))]


def test_pass1_kept_10_project_kept_tests_keeps_four_columns_in_the_order_of_the_rows(M):
    lines = [{**r, "seconds": "1", "kept_tests_pass": "no"} for r in reversed(rows(("passed", "failed", "error", "skipped")))]
    got = project(M, lines)
    assert got == list(reversed(rows(("passed", "failed", "error", "skipped"))))
    assert all(tuple(r) == PD.KEPT_TESTS_PROJECTED for r in got)


@pytest.mark.parametrize("word", ["passed", "failed", "error", "skipped", "xfailed", "xpassed", "timeout", "not executed",
                                  "no call"], ids=lambda w: w.replace(" ", "_"))
def test_pass1_kept_10_project_kept_tests_takes_each_word_of_the_record(word, M):
    assert project(M, _line(2, outcome=word)) == _line(2, outcome=word)


@pytest.mark.parametrize("case", [c for c, (over, name) in BAD.items() if name == "kept_tests.csv" and "kept" in over],
                         ids=lambda c: c.replace(" ", "_"))
def test_pass1_kept_10_project_kept_tests_refuses(case, M):
    with pytest.raises(M.Refused):
        M.project_kept_tests(BAD[case][0]["kept"], list(IDS))


def test_pass1_kept_10_project_kept_tests_refuses_a_missing_column(M):
    with pytest.raises(M.Refused):
        M.project_kept_tests([{k: v for k, v in r.items() if k != "outcome"} for r in rows()], list(IDS))


@pytest.mark.parametrize("case", NAMES, ids=ID)
def test_pass1_kept_10_project_kept_call_gives_the_record_s_object(case, M):
    o = CASES[case][1]
    assert M.project_kept_call(json.loads(json.dumps(o))) == o


def test_pass1_kept_10_project_kept_call_drops_every_other_field(M):
    extra = {**obj(), "kept_tests_pass": "no", "modules": [{**m, "seconds": 1} for m in obj()["modules"]],
             "call": {"exit": 0, "timed_out": False, "seconds": 2}}
    assert M.project_kept_call(extra) == obj()


BAD_OBJECTS = {**{c: over["kept_obj"] for c, (over, _) in BAD.items() if "kept_obj" in over},
               "not an object": [], "modules not a list": {"modules": {}, "call": None},
               "a module not an object": {"modules": ["x", mod(PAR)], "call": None},
               "a module key missing": {"modules": [{"path": SYL, "status": "collected", "exit": 0}, mod(PAR)], "call": None},
               "call not an object": obj(call=0), "call without exit": obj(call={"timed_out": False})}


@pytest.mark.parametrize("case", list(BAD_OBJECTS), ids=lambda c: c.replace(" ", "_"))
def test_pass1_kept_10_project_kept_call_refuses(case, M):
    with pytest.raises(M.Refused):
        M.project_kept_call(BAD_OBJECTS[case])
