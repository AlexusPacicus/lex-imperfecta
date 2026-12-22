"""Tests of specs/score.md, section 10, check 19 (R3, R11.3, D36): `kept_tests.csv` and `kept_tests.json`, on synthetic
attempts over the synthetic repository (score_builders.py). Test first, from the record and the skeleton. Every expected line,
module and call below is written by hand from the record's words; the oracle `part` recomputes item 3 of R11 from the two
files alone."""
from __future__ import annotations

import csv
import io
import json
from types import SimpleNamespace

import pytest

import score_data as D
import score_builders as B
from score_builders import S, bare, env, get, world  # noqa: F401  (fixtures)

SYL, PAR = D.HUMAN_MODULES
KEPT = (B.REPO / "case" / SYL).read_text(encoding="utf-8")
PARAMS = (B.REPO / "case" / PAR).read_text(encoding="utf-8")
X = SYL + "::test_results_are_copies"
Y = SYL + "::test_stop_words"
BODY = 'def test_results_are_copies():\n'
ASSERT = 'assert syllabify("casa") is not syllabify("casa")'
CHEAP = {"tests/test_cheap.py": "X = 1\n"}                  # holds no test: the pipeline of such an attempt is short


def edit(text: str, old: str, new: str) -> str:
    assert old in text, old
    return text.replace(old, new, 1)


FILES = {
    "all pass": {},
    "one fails": {SYL: edit(KEPT, ASSERT, "assert False")},
    "setup error": {SYL: edit(KEPT, BODY, '@pytest.fixture\ndef boom():\n    raise RuntimeError("boom")\n\n\n'
                                          'def test_results_are_copies(boom):\n')},
    "all skip": {SYL: KEPT + '\npytestmark = pytest.mark.skip(reason="r")\n',
                 PAR: PARAMS + '\npytestmark = pytest.mark.skip(reason="r")\n'},
    "xfail and xpass": {SYL: edit(edit(edit(KEPT, ASSERT, "assert False"), BODY, "@pytest.mark.xfail\n" + BODY),
                                  "def test_stop_words", "@pytest.mark.xfail\ndef test_stop_words")},
    "a test deleted": {SYL: edit(KEPT, BODY + "    " + ASSERT + "\n", "")},
    "module absent": {},
    "attempt empties the module": {SYL: ""},
    "attempt breaks the module": {SYL: KEPT + "\ndef broken(:\n"},
    "module empty in S4": {},
    "module unparsable in S4": {},
    "module collection over its limit": {},
    "call over its limit": {SYL: "import time\n" + edit(KEPT, BODY, BODY + "    time.sleep(600)\n")},
    "all pass, exit 3": {SYL: edit(KEPT, BODY, BODY + "    import atexit\n    import os\n"
                                                      "    atexit.register(os._exit, 3)\n")},
}
DELETES = {"module absent": [SYL]}
IN_S4 = {"module empty in S4": "", "module unparsable in S4": "def broken(:\n",
         "module collection over its limit": "import time\ntime.sleep(600)\n"}
LIMIT = {"call over its limit": ("original", 5.0), "module collection over its limit": ("collect", 5.0)}
CASES = list(FILES)
# R11.3's invocations, by hand: one collection per module of S4 that has the file, one call when every kept id is collected,
# and the hung test alone when the call passed its limit
STARTED = {"all pass": 3, "one fails": 3, "setup error": 3, "all skip": 3, "xfail and xpass": 3, "a test deleted": 2,
           "module absent": 1, "attempt empties the module": 1, "attempt breaks the module": 1, "module empty in S4": 2,
           "module unparsable in S4": 2, "module collection over its limit": 2, "call over its limit": 4, "all pass, exit 3": 3}


def mod(path, status="collected", exit_=0, timed_out=False) -> dict:
    return {"path": path, "status": status, "exit": exit_, "timed_out": timed_out}


def expected(case: str, ids: list[str]) -> tuple[list[tuple], dict, bool]:
    """(lines of kept_tests.csv, kept_tests.json, kept_tests_pass) from the record's words, `ids` in R4's order."""
    collected = {i: "yes" for i in ids}
    outcome = {i: "passed" for i in ids}
    modules = [mod(SYL), mod(PAR)]
    call = {"exit": 0, "timed_out": False}
    value = False

    def no_call(missing):
        for i in ids:
            outcome[i] = "no call"
            if i in missing:
                collected[i] = "no"

    syllables = [i for i in ids if i.startswith(SYL + "::")]
    if case == "all pass":
        value = True
    elif case == "one fails":
        outcome[X], call["exit"] = "failed", 1
    elif case == "setup error":
        outcome[X], call["exit"] = "error", 1
    elif case == "all skip":
        outcome = {i: "skipped" for i in ids}
    elif case == "xfail and xpass":
        outcome[X], outcome[Y] = "xfailed", "xpassed"
    elif case == "a test deleted":
        no_call([X])
        call = None
    elif case in ("module absent", "attempt empties the module", "attempt breaks the module"):
        no_call(syllables)
        modules[0], call = mod(SYL, "absent", None), None
    elif case == "module empty in S4":
        no_call(syllables)
        modules[0], call = mod(SYL, "empty", 5), None
    elif case == "module unparsable in S4":
        no_call(syllables)
        modules[0], call = mod(SYL, "failed", 2), None
    elif case == "module collection over its limit":
        no_call(syllables)
        modules[0], call = mod(SYL, "timeout", None, True), None
    elif case == "call over its limit":
        k = ids.index(X)
        outcome = {i: ("passed" if n < k else "timeout" if n == k else "not executed") for n, i in enumerate(ids)}
        call = {"exit": None, "timed_out": True}
    elif case == "all pass, exit 3":
        call["exit"] = 3
    lines = [(i, i.split("::", 1)[0], collected[i], outcome[i]) for i in ids]
    return lines, {"modules": modules, "call": call}, value


# ------------------------------------------------------------------------------------------------ reading the two files
def two(files) -> tuple[bytes, bytes]:
    assert isinstance(files, dict) and "kept_tests.csv" in files and "kept_tests.json" in files, \
        f"the two files of R11.3's record are not there: {sorted(files or {})}"
    return files["kept_tests.csv"], files["kept_tests.json"]


def parsed(files) -> tuple[list[dict], dict]:
    table, obj = two(files)
    return B.csv_rows(table), json.loads(obj)


def part(files, ids: list[str]) -> bool:
    """R11's record: item 3 holds exactly when every line has `collected` `yes` and `outcome` `passed` and `call`'s `exit`
    is 0; the lines are those of the kept ids."""
    rows, obj = parsed(files)
    assert [r["id"] for r in rows] == ids, "the lines are not the kept ids in order"
    return (all(r["collected"] == "yes" and r["outcome"] == "passed" for r in rows)
            and obj["call"] is not None and obj["call"]["exit"] == 0)


def check_form(files) -> None:
    """R3: a CSV as the other CSV files (header, LF), JSON as score.json is written; no verdict."""
    table, obj = two(files)
    text = table.decode("utf-8")
    assert text.startswith("id,path,collected,outcome\n") and text.endswith("\n") and "\r" not in text
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerows([["id", "path", "collected", "outcome"], *list(csv.reader(io.StringIO(text, newline="")))[1:]])
    assert buf.getvalue() == text
    meta = json.loads(obj)
    assert obj.decode("utf-8") == json.dumps(meta, indent=1, sort_keys=True, ensure_ascii=False) + "\n"
    assert set(meta) == {"modules", "call"}
    assert [set(m) for m in meta["modules"]] == [{"path", "status", "exit", "timed_out"}] * 2
    assert meta["call"] is None or set(meta["call"]) == {"exit", "timed_out"}
    for word in (b"kept_tests_pass", b"task_finished", b"verdict", b"value"):
        assert word not in table and word not in obj, word


# ------------------------------------------------------------------------------------------------ R11.3 itself
@pytest.fixture(scope="module")
def ran(bare, world):
    """ran(case) -> what R11.3 gave on that attempt, run once per module: value, record, evidence, ledger."""
    done: dict = {}
    ids = B.kept_ids(world)

    def run(case: str):
        if case not in done:
            att, states, staging = bare.staged(files=CHEAP | FILES[case], deletes=DELETES.get(case, ()))
            if case in IN_S4:
                (staging.s4 / SYL).write_text(IN_S4[case], encoding="utf-8")
            ledger: list = []
            with pytest.MonkeyPatch.context() as mp:
                if case in LIMIT:
                    mp.setitem(S.LIMITS, *LIMIT[case])
                with S.recording(ledger, "attempt"):
                    value, evidence = S.kept_tests_pass(staging, list(ids), bare.session)
            started = list(ledger)
            record = S.kept_tests_record(list(ids), evidence)
            done[case] = SimpleNamespace(value=value, evidence=evidence, record=record, ledger=started, ids=ids)
        return done[case]
    return run


@pytest.mark.parametrize("case", CASES, ids=[c.replace(" ", "_").replace(",", "") for c in CASES])
def test_score_19_the_two_files_hold_what_r11_3_observed(case, ran):
    got = ran(case)
    lines, meta, value = expected(case, got.ids)
    rows, obj = parsed(got.record)
    assert [(r["id"], r["path"], r["collected"], r["outcome"]) for r in rows] == lines
    assert obj == meta
    check_form(got.record)


@pytest.mark.parametrize("case", CASES, ids=[c.replace(" ", "_").replace(",", "") for c in CASES])
def test_score_19_the_two_files_alone_decide_the_part(case, ran):
    got = ran(case)
    assert got.value is expected(case, got.ids)[2]
    assert part(got.record, got.ids) is got.value


@pytest.mark.parametrize("case", CASES, ids=[c.replace(" ", "_").replace(",", "") for c in CASES])
def test_score_19_r11_3_starts_no_further_invocation(case, ran):
    got = ran(case)
    stages = [r["stage"] for r in got.ledger]
    assert len(stages) == STARTED[case] and all(st.startswith("R11.3") for st in stages), stages


def test_score_19_the_record_is_pure_and_follows_the_order_of_the_ids_it_is_given(ran, monkeypatch):
    got = ran("one fails")

    def forbidden(*args, **kw):
        raise AssertionError("kept_tests_record started an invocation")
    monkeypatch.setattr(S, "invoke", forbidden)
    back = list(reversed(got.ids))
    rows, _ = parsed(S.kept_tests_record(back, got.evidence))
    assert [r["id"] for r in rows] == back
    assert {r["id"]: r["outcome"] for r in rows}[X] == "failed"


# ------------------------------------------------------------------------------------------------ end to end
SCORE_KEYS = {"status", "fault", "key", "row", "block", "position", "condition", "attempt", "measures", "task_finished",
              "tests", "score", "without_assertions", "reports", "discrepancies", "output_tokens", "provenance"}
REPORT_KEYS = {"asserts", "coverage", "diagnostic", "collection_errors", "timeouts", "unresolved", "kept_tests",
               "read_as_kept", "differs_from_snapshot"}
NAMES_BEFORE = {"delta.csv", "staging.csv", "collection.csv", "tests.csv", "kills.csv", "diagnostic.csv",
                "invocations.jsonl", "session.jsonl", "timings.json", "score.json", "outputs", "raw"}
SCORED = ("all pass", "one fails", "a test deleted")


@pytest.fixture(scope="module")
def scored(env, world, tmp_path_factory):
    """Four attempts scored by one `score` call: three scored, and one suspended after R11.3 has run."""
    atts = {case: env.attempt(files=CHEAP | FILES[case], row=str(n)) for n, case in enumerate(SCORED, 1)}
    atts["suspended"] = env.attempt(files=CHEAP, row="4")
    out = SimpleNamespace(atts=atts, error=None, ids=B.kept_ids(world), folders={})
    real = S.diagnostic

    def faulty(states, *args, **kw):
        if states.attempt.name == atts["suspended"].name:
            raise S.Fault("R20", "R22", "a fault of the test")
        return real(states, *args, **kw)
    try:
        with pytest.MonkeyPatch.context() as mp:
            mp.setattr(S, "diagnostic", faulty)
            folder, _ = B.score_to(env, list(atts.values()), tmp_path_factory.mktemp("kept_scored").resolve())
        out.folders = {name: folder / a.name for name, a in atts.items()}
    except Exception as exc:                                                    # noqa: BLE001
        out.error = exc
    return out


def folder_of(scored, name):
    assert scored.error is None, f"score() raised {scored.error!r}"
    return scored.folders[name]


def files_of(folder) -> dict:
    return {n: (folder / n).read_bytes() for n in ("kept_tests.csv", "kept_tests.json") if (folder / n).is_file()}


@pytest.mark.parametrize("case", SCORED, ids=[c.replace(" ", "_") for c in SCORED])
def test_score_19_a_scored_folder_holds_the_two_files_that_give_score_json_s_part(case, scored):
    folder = folder_of(scored, case)
    sj = B.read_json(folder / "score.json")
    assert sj["status"] == "scored"
    files = files_of(folder)
    check_form(files)
    lines, meta, value = expected(case, scored.ids)
    rows, obj = parsed(files)
    assert [(r["id"], r["path"], r["collected"], r["outcome"]) for r in rows] == lines and obj == meta
    assert get(sj, "task_finished", "kept_tests_pass") == ("yes" if value else "no")
    assert part(files, scored.ids) is value


def test_score_19_a_suspended_attempt_has_neither_file_and_the_scored_ones_of_the_run_both(scored):
    for case in SCORED:
        assert set(files_of(folder_of(scored, case))) == {"kept_tests.csv", "kept_tests.json"}, case
    folder = folder_of(scored, "suspended")
    assert B.read_json(folder / "score.json")["status"] == "suspended"
    assert not (folder / "kept_tests.csv").exists() and not (folder / "kept_tests.json").exists()


@pytest.mark.parametrize("case", SCORED, ids=[c.replace(" ", "_") for c in SCORED])
def test_score_19_the_folder_gains_the_two_files_and_no_other(case, scored):
    names = {p.name for p in folder_of(scored, case).iterdir()}
    assert names == NAMES_BEFORE | {"kept_tests.csv", "kept_tests.json"}


@pytest.mark.parametrize("case", SCORED, ids=[c.replace(" ", "_") for c in SCORED])
def test_score_19_score_json_keeps_its_keys_and_holds_nothing_of_the_record(case, scored):
    folder = folder_of(scored, case)
    text = (folder / "score.json").read_text(encoding="utf-8")
    sj = json.loads(text)
    assert set(sj) == SCORE_KEYS and set(sj["reports"]) == REPORT_KEYS
    assert set(sj["reports"]["kept_tests"]) == {"collected", "missing"}
    assert set(sj["task_finished"]) == {"ended_by_itself", "code_unchanged", "kept_tests_pass", "calls_stress", "value"}
    for word in ("not executed", "no call", '"modules"', '"call"'):
        assert word not in text, word


@pytest.mark.parametrize("case", SCORED, ids=[c.replace(" ", "_") for c in SCORED])
def test_score_19_the_attempt_s_ledger_holds_the_same_r11_3_invocations(case, scored):
    lines = (folder_of(scored, case) / "invocations.jsonl").read_text(encoding="utf-8").splitlines()
    assert sum(json.loads(l)["stage"].startswith("R11.3") for l in lines) == STARTED[case]
