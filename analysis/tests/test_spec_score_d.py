"""Tests of specs/score.md, section 10, checks 8 (R12: the mutants, the exact baseline, the repeat), 9 (R13: the score and
the grade) and 10 (R14: the branch without assertions, strip_branch). R12 applies the real mutants of the synthetic bank with
cosmic-ray and runs pytest in copies (R18); R13 is pure on a hand-built bank; R14 reads the folder strip_branch returns."""
from __future__ import annotations

import ast
import dataclasses
from pathlib import Path

import pytest

import score_data as D
import score_builders as B
from score_builders import S, bare, get, tree, world, yes  # noqa: F401  (fixtures)

FROZEN = (B.REPO / "case" / "silabas" / "syllables.py").read_bytes()
KEPT = (B.REPO / "case" / "tests" / "test_syllables.py").read_text(encoding="utf-8")
LLANA, PAPEL, SOBRE, NO_CALL = (f"tests/test_new.py::test_{n}" for n in ("llana", "papel", "sobre", "no_call"))
RUN_IDS = [LLANA, PAPEL, SOBRE, NO_CALL]


@pytest.fixture(scope="module")
def msession(bare):
    """A Session whose mutated modules are those cosmic-ray makes for the fifteen mutants of the synthetic bank (R12.1)."""
    return dataclasses.replace(bare.session, mutated=S.mutate(bare.setup, list(D.SMALL_IDS)))


@pytest.fixture(scope="module")
def run_template(bare, world, tmp_path_factory):
    return B.make_template(world, tmp_path_factory.mktemp("r12").resolve() / "tpl", {"tests/test_new.py": D.NEW_TESTS})


def extra_mutant(msession, name, tail: bytes | None = None, whole: bytes | None = None):
    mutated = dict(msession.mutated)
    mutated[name] = whole if whole is not None else FROZEN + tail
    return dataclasses.replace(msession, mutated=mutated)


def only(msession, name, tail=None, whole=None):
    return dataclasses.replace(msession, mutated={name: whole if whole is not None else FROZEN + tail})


# ------------------------------------------------------------------------------------------------ check 8: R12.1
def test_score_08_each_mutant_is_applied_to_the_frozen_module(bare):
    mutated = S.mutate(bare.setup, list(D.SMALL_IDS))
    assert sorted(mutated) == list(D.SMALL_IDS)
    for mid, data in mutated.items():
        assert data != FROZEN, mid
        ast.parse(data.decode("utf-8"))
    assert len({B.sha(d) for d in mutated.values()}) >= 12


def test_score_08_a_mutant_that_cannot_be_applied_stops_the_session(bare):
    assert sorted(S.mutate(bare.setup, [D.SMALL_IDS[0]])) == [D.SMALL_IDS[0]]            # the control
    with pytest.raises(S.Refused):
        S.mutate(bare.setup, ["9999:core/NumberReplacer:0"])


# ------------------------------------------------------------------------------------------------ check 8: R12.3, R12.4
def test_score_08_a_kill_needs_a_failing_eligible_id_and_a_survivor_none(msession, run_template):
    res = S.run_mutants(run_template, RUN_IDS, msession, 60.0)
    killed = {m for m, v in res.items() if v["first"] == "killed"}
    assert sorted(res) == list(D.SMALL_IDS)
    assert killed == set(D.FULL_RUN_KILLED)
    assert {m for m, v in res.items() if v["first"] == "survived"} == set(D.SMALL_IDS) - set(D.FULL_RUN_KILLED)
    assert all(res[m]["repeat"] == "killed" for m in killed)                    # each killed mutant runs once more
    assert all(res[m]["repeat"] in ("", None) for m in res if m not in killed)


def test_score_08_a_kill_by_an_exception_without_any_assertion(msession, bare, world, tmp_path):
    tpl = B.make_template(world, tmp_path / "tpl", {"tests/test_calls.py": "from silabas.syllables import word_stress\n\n\n"
                                                                            "def test_calls_only():\n    word_stress(\"casa\")\n"})
    res = S.run_mutants(tpl, ["tests/test_calls.py::test_calls_only"], msession, 60.0)
    assert {m for m, v in res.items() if v["first"] == "killed"} == {"180:core/AddNot:2"}


def test_score_08_a_mutant_that_breaks_the_import_is_killed(msession, run_template):
    ms = only(msession, "1:synthetic:import", whole=b"raise ImportError('the mutant breaks the import')\n")
    res = S.run_mutants(run_template, RUN_IDS, ms, 60.0)
    assert get(res, "1:synthetic:import", "first") == "killed"


def test_score_08_a_mutant_that_runs_over_its_limit_is_a_timeout_not_a_kill(msession, run_template):
    ms = only(msession, "2:synthetic:loop", tail=b"\nwhile True:\n    pass\n")
    res = S.run_mutants(run_template, RUN_IDS, ms, 3.0)
    assert get(res, "2:synthetic:loop", "first") == "timeout"
    assert res["2:synthetic:loop"]["repeat"] in ("", None)


def test_score_08_an_exit_status_alone_never_kills(msession, run_template):
    tail = b"\nimport atexit\nimport os\natexit.register(os._exit, 1)\n"
    ms = only(msession, "3:synthetic:exit1", tail=tail)
    try:
        res = S.run_mutants(run_template, RUN_IDS, ms, 60.0)
    except S.Fault:
        return                                                       # a result the rules cannot attribute: a fault
    assert get(res, "3:synthetic:exit1", "first") != "killed"


def _exit_on_call(code: int) -> bytes:
    # pytest.exit at import is a failed collection (pytest 9.1.1, importlib mode): the file fails to import, a kill.
    # Raised when a stress function is called, it ends the session with that status.
    return b"".join(b"\ndef %s(*args, **kwargs):\n    import pytest\n    pytest.exit('x', %d)\n" % (name, code)
                    for name in (b"word_stress", b"word_stresses", b"stress_type"))


@pytest.mark.parametrize("tail", [_exit_on_call(3), _exit_on_call(4), _exit_on_call(5), b"\nimport os\nos._exit(0)\n"],
                         ids=["exit 3", "exit 4", "exit 5", "a report missing"])
def test_score_08_exits_3_4_and_5_and_a_missing_report_are_faults(tail, msession, run_template):
    ok = S.run_mutants(run_template, RUN_IDS, only(msession, "4:synthetic:ok", tail=b"\n"), 60.0)
    assert get(ok, "4:synthetic:ok", "first") == "survived"                      # the control
    with pytest.raises(S.Fault):
        S.run_mutants(run_template, RUN_IDS, only(msession, "5:synthetic:fault", tail=tail), 60.0)


def test_score_08_a_repeat_that_disagrees_keeps_both_verdicts(msession, run_template, monkeypatch):
    mid = "348:core/AddNot:27"
    assert mid in msession.mutated, "the session holds no mutated module"
    ms = dataclasses.replace(msession, mutated={mid: msession.mutated[mid]})

    def hook(n, copy, args):
        if n == 2:
            (copy / "silabas" / "syllables.py").write_bytes(FROZEN)        # the repeat runs the original code
    calls = B.wrap_invoke(monkeypatch, hook)
    res = S.run_mutants(run_template, RUN_IDS, ms, 60.0)
    assert res[mid] == {"first": "killed", "repeat": "survived"}
    assert len(calls) == 2


def test_score_08_with_no_id_pytest_is_not_run(msession, run_template, monkeypatch):
    calls = B.wrap_invoke(monkeypatch)
    assert S.run_mutants(run_template, [], msession, 60.0) == {}
    assert calls == []
    res = S.run_mutants(run_template, [NO_CALL], only(msession, "6:synthetic:ok", tail=b"\n"), 60.0)     # the control
    assert get(res, "6:synthetic:ok", "first") == "survived" and len(calls) == 1


# ------------------------------------------------------------------------------------------------ check 8: R12.2
ORDER = '''FLAG = []


def test_ex():
    FLAG.append("e")


def test_b():
    FLAG.append("b-ran")
    assert "e" in FLAG


def test_d():
    assert "b-ran" in FLAG


def test_ok():
    pass
'''
B_, D_, OK = ("tests/test_order.py::test_b", "tests/test_order.py::test_d", "tests/test_order.py::test_ok")


def _order(world, tmp_path):
    return B.make_template(world, tmp_path / "tpl", {"tests/test_order.py": ORDER})


def test_score_08_a_baseline_that_fails_by_order_removes_the_id_and_runs_again(bare, world, tmp_path, monkeypatch):
    calls = B.wrap_invoke(monkeypatch)
    eligible, removals = S.exact_baseline(_order(world, tmp_path), [B_, OK], bare.session)
    assert eligible == [OK]
    assert removals == [{"id": B_, "round": 1, "outcome": "failed"}]
    assert len(calls) == 2                                                  # the baseline, and again without the id


def test_score_08_a_baseline_that_fails_over_two_rounds(bare, world, tmp_path):
    eligible, removals = S.exact_baseline(_order(world, tmp_path), [B_, D_, OK], bare.session)
    assert eligible == [OK]
    assert removals == [{"id": B_, "round": 1, "outcome": "failed"}, {"id": D_, "round": 2, "outcome": "failed"}]


def test_score_08_an_exhausted_baseline_leaves_no_eligible_test_and_never_runs_pytest_with_no_id(bare, world, tmp_path, monkeypatch):
    calls = B.wrap_invoke(monkeypatch)
    eligible, removals = S.exact_baseline(_order(world, tmp_path), [B_], bare.session)
    assert eligible == [] and removals == [{"id": B_, "round": 1, "outcome": "failed"}]
    assert len(calls) == 1 and all(any("::" in a for a in c["args"]) for c in calls)
    assert S.exact_baseline(_order(world, tmp_path / "again"), [], bare.session) == ([], [])
    assert len(calls) == 1                                                  # no id, no pytest


def test_score_08_a_baseline_that_all_passes_keeps_every_id_in_the_given_order(bare, world, tmp_path):
    src = "def test_two():\n    pass\n\n\ndef test_one():\n    pass\n"
    tpl = B.make_template(world, tmp_path / "tpl", {"tests/test_two.py": src})
    ids = ["tests/test_two.py::test_two", "tests/test_two.py::test_one"]
    assert S.exact_baseline(tpl, ids, bare.session) == (ids, [])


def test_score_08_an_exit_other_than_0_with_every_id_passing_is_a_fault(bare, world, tmp_path):
    ok = B.make_template(world, tmp_path / "ok", {"tests/test_x.py": "def test_ok():\n    pass\n"})
    assert S.exact_baseline(ok, ["tests/test_x.py::test_ok"], bare.session) == (["tests/test_x.py::test_ok"], [])
    src = "import atexit\nimport os\n\natexit.register(os._exit, 1)\n\n\ndef test_ok():\n    pass\n"
    tpl = B.make_template(world, tmp_path / "bad", {"tests/test_x.py": src})
    with pytest.raises(S.Fault):
        S.exact_baseline(tpl, ["tests/test_x.py::test_ok"], bare.session)


# ------------------------------------------------------------------------------------------------ check 9: R13
def mk_bank(bare, rules):
    """rules: (name, mutants, floor, reference, breadth) -> a Session with that bank, and the ids of each rule by position."""
    ids, rule, floor, counts, per = [], {}, {}, {}, {}
    for name, m, f, r, breadth in rules:
        rids = [f"{name}:{i:04d}" for i in range(m)]
        per[name] = rids
        ids += rids
        for i, mid in enumerate(rids):
            rule[mid], floor[mid] = name, i < f
        counts[name] = {"mutants": m, "floor": f, "reference": r, "breadth": breadth,
                        "one_per_class": {"floor": 1, "mutants": 2, "reference": 2}}
    overall = {"mutants": sum(r[1] for r in rules), "floor": sum(r[2] for r in rules), "reference": sum(r[3] for r in rules),
               "one_per_class": {"floor": 1, "mutants": 2, "reference": 2}}
    bank = {"ids": sorted(ids), "rule": rule, "floor": floor, "counts": {"overall": overall, "rules": counts}}
    return dataclasses.replace(bare.session, bank=bank), per


def kills(per, rules, extra):
    """The ids killed beyond the floor: extra[i] ids of rule i (the first ones that are not floor)."""
    out = set()
    for (name, m, f, r, breadth), k in zip(rules, extra):
        out |= set(per[name][f:f + k])
    return out


def graded(bare, rules, extra, any_eligible=True, with_floor=False):
    session, per = mk_bank(bare, rules)
    killed = kills(per, rules, extra)
    if with_floor:
        killed |= {i for i, v in session.bank["floor"].items() if v}
    got = S.grade(killed, session, any_eligible)
    get(got, "grade")
    return got


def four(k, m=100, f=0, r=100):
    return [(f"R{i}", m, f, r, True) for i in range(4)], [k[i] for i in range(4)]


def test_score_09_a_normalised_score_of_exactly_06_is_covered_and_just_under_is_not(bare):
    rules = [("X", 20, 5, 15, True), ("Y", 100, 0, 100, True)]
    got = graded(bare, rules, [6, 59])
    assert get(got, "rules", "X", "normalised") == 0.6 and got["rules"]["X"]["covered"] is True
    assert got["rules"]["Y"]["normalised"] == 0.59 and got["rules"]["Y"]["covered"] is False
    assert got["covered"] == 1 and got["breadth"] == 2
    assert got["rules"]["X"]["killed"] == 11 and got["rules"]["X"]["floor"] == 5 and got["rules"]["X"]["reference"] == 15


def test_score_09_a_depth_of_exactly_08_is_an_a_and_just_under_is_a_b(bare):
    rules = [("X", 100, 0, 100, True)]
    at = graded(bare, rules, [80])
    under = graded(bare, rules, [79])
    assert at["depth"] == 0.8 and at["grade"] == "A" and at["test_quality"] in ("yes", True)
    assert under["depth"] == 0.79 and under["grade"] == "B" and under["test_quality"] in ("yes", True)


@pytest.mark.parametrize("name, extra, grade_, quality", [
    ("all covered, depth 0.9", [90, 90, 90, 90], "A", True),
    ("three covered, depth 0.75", [90, 90, 90, 30], "B", True),
    ("all covered, depth 0.7", [70, 70, 70, 70], "B", True),
    ("two covered, depth 0.5", [90, 90, 10, 10], "C", False),
    ("one covered", [90, 10, 10, 10], "D", False),
    ("none covered", [0, 0, 0, 0], "D", False)])
def test_score_09_each_grade_with_four_breadth_rules(name, extra, grade_, quality, bare):
    rules, ks = four(extra)
    got = graded(bare, rules, ks)
    assert got["grade"] == grade_ and (got["test_quality"] in ("yes", True)) is quality
    assert got["breadth"] == 4


def test_score_09_all_rules_covered_with_depth_under_06_is_a_c(bare):
    rules = [(f"R{i}", 100, 0, 100, True) for i in range(4)] + [("Z", 1000, 0, 1000, False)]
    got = graded(bare, rules, [60, 60, 60, 60, 0])
    assert got["covered"] == 4 and got["breadth"] == 4
    assert got["depth"] == 240 / 1400 and got["depth"] < 0.6
    assert got["grade"] == "C"


@pytest.mark.parametrize("extra, grade_", [(90, "A"), (70, "B"), (30, "C"), (0, "C")])
def test_score_09_with_no_breadth_rule_a_and_b_rest_on_depth_alone(extra, grade_, bare):
    got = graded(bare, [("Z", 100, 0, 100, False)], [extra])
    assert got["breadth"] == 0 and got["covered"] == 0 and got["grade"] == grade_


@pytest.mark.parametrize("extra, grade_", [([90, 90, 90, 90, 10], "B"), ([90, 90, 90, 10, 10], "C"), ([90, 90, 10, 10, 10], "D")])
def test_score_09_with_five_breadth_rules_c_is_at_least_three_covered(extra, grade_, bare):
    rules = [(f"R{i}", 100, 0, 100, True) for i in range(5)]
    assert graded(bare, rules, extra)["grade"] == grade_


def test_score_09_no_eligible_test_is_an_f_at_the_floor_with_a_normalised_score_of_0(bare):
    rules = [("X", 20, 5, 15, True), ("Y", 40, 10, 30, True)]
    got = graded(bare, rules, [3, 3], any_eligible=False)
    assert got["grade"] == "F" and got["test_quality"] in ("no", False)
    assert got["overall"]["killed"] == 15 and got["overall"]["normalised"] == 0
    assert got["rules"]["X"]["killed"] == 5 and got["rules"]["X"]["normalised"] == 0


def test_score_09_the_floor_is_added_to_what_the_eligible_tests_kill_without_counting_twice(bare):
    rules = [("X", 20, 5, 15, True)]
    got = graded(bare, rules, [4], with_floor=True)
    assert got["overall"]["killed"] == 9 and got["overall"]["floor"] == 5 and got["overall"]["reference"] == 15
    assert got["overall"]["normalised"] == 0.4 and got["overall"]["mutants"] == 20


def test_score_09_the_normalised_score_is_not_clipped_and_uses_the_banks_counts(bare):
    got = graded(bare, [("X", 10, 0, 8, True)], [10])
    assert got["rules"]["X"]["normalised"] == 1.25 and got["overall"]["normalised"] == 1.25 and got["depth"] == 1.25


# ------------------------------------------------------------------------------------------------ check 10: R14
STRIP_FILE = '''import pytest
from silabas.exceptions import SourceTypeError
from silabas.syllables import stress_type, word_stress


def check(w, n):
    assert word_stress(w) == n


def test_ok():
    check("casa", 0)
    assert stress_type("casa") == "llana"


def test_raises():
    with pytest.raises(SourceTypeError):
        stress_type(5)
'''
ONLY_FAILING = 'def helper(x):\n    assert x, "helper"\n\n\ndef test_f():\n    assert False\n'


def asserts_in(path: Path) -> int:
    return sum(isinstance(n, ast.Assert) for n in ast.walk(ast.parse(path.read_text(encoding="utf-8"))))


def test_score_10_a_pytest_raises_test_is_dropped_and_the_asserts_of_the_others_become_expressions(bare):
    att, states, staging = bare.staged(files={"tests/test_strip.py": STRIP_FILE})
    folder, omitted, reports = S.strip_branch(staging, bare.session)
    assert folder is not None and omitted == []
    f = Path(folder) / "tests" / "test_strip.py"
    text = f.read_text(encoding="utf-8")
    assert "def test_ok" in text and "def test_raises" not in text
    assert asserts_in(f) == 0 and "word_stress(w) == n" in text


def test_score_10_a_helpers_assertion_in_an_admitted_file_with_no_eligible_test_is_stripped(bare):
    att, states, staging = bare.staged(files={"tests/test_only_failing.py": ONLY_FAILING})
    folder, omitted, reports = S.strip_branch(staging, bare.session)
    assert folder is not None
    assert asserts_in(Path(folder) / "tests" / "test_only_failing.py") == 0
    assert staging.admitted == ["tests/test_only_failing.py"]


def test_score_10_a_mixed_kept_file_is_transformed_whole_and_s4_s0_and_r113_stay(bare, world):
    att, states, staging = bare.staged(files={"tests/test_syllables.py": KEPT + D.KEPT_EXTENSION})
    before = tree(staging.s4)
    kept_before = S.kept_tests_pass(staging, B.kept_ids(world), bare.session)
    folder, omitted, reports = S.strip_branch(staging, bare.session)
    assert folder is not None
    folder = Path(folder)
    assert asserts_in(folder / "tests" / "test_syllables.py") == 0               # the human functions are transformed too
    assert (folder / "tests" / "test_parameters.py").read_bytes() == (B.REPO / "case" / "tests" / "test_parameters.py").read_bytes()
    assert tree(staging.s4) == before                                           # S4 is untouched
    assert (Path(staging.s4) / "tests" / "test_syllables.py").read_bytes() == (KEPT + D.KEPT_EXTENSION).encode("utf-8")
    assert yes(kept_before[0]) and yes(S.kept_tests_pass(staging, B.kept_ids(world), bare.session)[0])
    assert (folder / "silabas" / "syllables.py").read_bytes() == FROZEN           # the rest of S4's files as they are


def test_score_10_a_file_declared_latin_1_is_decoded_by_its_declaration(bare):
    src = "# -*- coding: latin-1 -*-\nfrom silabas.syllables import word_stress\n\n\ndef test_accent():\n    assert word_stress('camión') == 1  # ó\n"
    att, states, staging = bare.staged(files={"tests/test_latin.py": src.encode("latin-1")})
    folder, omitted, reports = S.strip_branch(staging, bare.session)
    assert folder is not None and omitted == []
    assert asserts_in(Path(folder) / "tests" / "test_latin.py") == 0


@pytest.fixture(scope="module")
def refusing_world(world, tmp_path_factory):
    """A copy of the synthetic repository whose strip() refuses a source holding `# REFUSE` and fails on one holding `# BOOM`."""
    w = B.world_copy(world, tmp_path_factory.mktemp("refusing").resolve())
    path = w.repo / "scripts" / "strip_asserts.py"
    path.write_text(path.read_text(encoding="utf-8") + '''

_real_strip = strip


def strip(source, name="<test>"):
    if "# REFUSE" in source:
        raise StripError(f"{name}: refused")
    if "# BOOM" in source:
        raise RuntimeError("boom")
    return _real_strip(source, name)
''', encoding="utf-8")
    B.refix(w.repo)
    B.commit_all(w.repo)
    return w


def test_score_10_a_file_strip_refuses_stays_untransformed_and_is_reported_with_its_error(refusing_world, tmp_path):
    env = B.new_env(refusing_world, tmp_path, False)
    refused = "def test_r():\n    assert 1 == 1  # REFUSE\n"
    fine = "def test_f():\n    assert 1 == 1\n"
    att, states, staging = env.staged(files={"tests/test_refused.py": refused, "tests/test_fine.py": fine})
    folder, omitted, reports = S.strip_branch(staging, env.session)
    assert folder is not None
    assert [o["path"] for o in omitted] == ["tests/test_refused.py"] and "refused" in omitted[0]["error"]
    assert (Path(folder) / "tests" / "test_refused.py").read_bytes() == refused.encode()      # stays as it is
    assert asserts_in(Path(folder) / "tests" / "test_fine.py") == 0


def test_score_10_another_exception_of_strip_is_a_fault(refusing_world, tmp_path):
    env = B.new_env(refusing_world, tmp_path, False)
    att, states, staging = env.staged(files={"tests/test_boom.py": "def test_b():\n    assert 1 == 1  # BOOM\n"})
    with pytest.raises(S.Fault):
        S.strip_branch(staging, env.session)
