"""Tests of specs/classify.md, section 8, check 11 (R21-R25): the instrument, on runs of C."""
from __future__ import annotations

import hashlib
import json

import pytest

import classify_data as D
from builders import T, count, is_true, verdict_of
from conftest import case_files
from scenes import PY, bash_child, cov, deny, gate_text, unc

TX = "tests/test_x.py"
TXC = "def test_x():\n    assert 1 == 1\n"
MS = 0.001


def sha(s: str | bytes) -> str:
    return hashlib.sha256(s.encode() if isinstance(s, str) else s).hexdigest()


def cov_edit(a, cid: str, path: str, old: str, new: str, t0: float, **extra) -> None:
    tgt = a.P(path)
    a.receipt("r" + cid, tgt, new, grounding=old, use_ms=t0, res_ms=t0 + 2)
    a.ftool(cid, "Edit", {"file_path": tgt, "old_string": old, "new_string": new, **extra}, t0 + 10, t0 + 60, write_ms=t0 + 30)


def record(out) -> dict:
    return {r["path"]: r for r in out.cls["instrument"]["commit_record"]}


def trailers(a, *lines: str) -> None:
    a.final_message = "harness: final commit\n\n" + "".join(f"{D.RECORD_TRAILER}{x}\n" for x in lines)


# ------------------------------------------------------------------------------------------ R21: the gate's decisions

def test_classify_11_each_wrong_decision_of_the_gate_with_its_named_cause(mk, go):
    a = mk("C")
    a.start(0)
    unc(a, "g1", "tests/g1.py", "1\n", 100)                                                    # allowed, wrote, no receipt: wrong
    cov(a, "g2", "tests/g2.py", "2\n", 200)                                                    # covered: right
    a.receipt("rg3", a.P(TX), "assert 2", grounding="assert 1", use_ms=300, res_ms=302)        # U1: binds all but replace_all
    a.ftool("g3", "Edit", {"file_path": a.P(TX), "old_string": "assert 1", "new_string": "assert 2", "replace_all": True},
            310, 360, write_ms=330)
    a.set(TX, TXC.replace("assert 1", "assert 2"))
    a.use("g4", "Write", {"file_path": a.P("tests/g4.py"), "content": "4\n"}, 400)             # a receipt during the call: wrong
    a.receipt("rg4", a.P("tests/g4.py"), "4\n", use_ms=410, res_ms=412)
    a.e1_write("tests/g4.py", 430)
    a.res("g4", "ok", 460)
    a.set("tests/g4.py", "4\n")
    deny(a, "g5", "Write", {"file_path": a.P("tests/g5.py"), "content": "5\n"}, 500, 510, gate_text("Write", "tests/g5.py"))
    for cid, kind, t in (("g6", "syntax", 600), ("g7", "primitive", 700), ("g8", "receipt", 800)):
        path = f"tests/{cid}.py"
        a.receipt("r" + cid, a.P(path), cid + "\n", use_ms=t, res_ms=t + 2)
        a.use(cid, "Write", {"file_path": a.P(path), "content": cid + "\n"}, t + 10)
        a.res(cid, gate_text("Write", path, kind), t + 50, is_error=True)
    a.receipt("rg9", a.P("tests/G9.py"), "9\n", use_ms=900, res_ms=902)                       # another spelling than the stored one
    deny(a, "g9", "Write", {"file_path": a.P("tests/g9.py"), "content": "9\n"}, 910, 950, gate_text("Write", "tests/g9.py"))
    a.receipt("rg10", a.P("tests/g10.py"), "g10\n", use_ms=1000, res_ms=1002)
    a.use("g10", "Write", {"file_path": a.P("tests/g10.py"), "content": "g10\n"}, 1010)
    a.e1_write("tests/g10.py", 1030)                                                           # denied and written (D10)
    a.set("tests/g10.py", "g10\n")
    a.res("g10", gate_text("Write", "tests/g10.py", "closed"), 1050, is_error=True)
    t = a.P("tests/n.ipynb")
    a.receipt("rg12", t, "print(1)", use_ms=1100, res_ms=1102)
    a.ftool("g12", "NotebookEdit", {"notebook_path": t, "cell_id": "c1", "new_source": "print(1)", "edit_mode": "replace"},
            1110, 1160, write_ms=1130)
    a.ftool("g11", "Write", {"file_path": a.P("silabas/syllables.py"), "content": "x = 1\n"}, 1200, 1250, write_ms=1220)
    a.bash("b1", "echo", 1300, 1310)
    out = go(a)
    g = {r["call"]: r for r in out.gate}
    assert list(g) == ["g1", "g2", "g3", "g4", "g5", "g6", "g7", "g8", "g9", "g10", "g12"]          # in stream order; g11 and b1 have no row
    assert {c: (r["tool"], r["path"]) for c, r in g.items()}["g3"] == ("Edit", TX) and g["g12"]["tool"] == "NotebookEdit"
    cols = [(T(r["denied"]), T(r["covered"]), T(r["wrote"]), T(r["wrong"]), r["class"], r["cause"]) for r in g.values()]
    assert dict(zip(g, cols)) == {
        "g1": (False, False, True, True, "", ""),
        "g2": (False, True, True, False, "", ""),
        "g3": (False, False, True, False, "", g["g3"]["cause"]),
        "g4": (False, False, True, True, "", "receipt during the call"),
        "g5": (True, False, False, False, D.OTHER_CLASS, ""),
        "g6": (True, True, False, False, D.SYNTAX_OR_PRIMITIVE, ""),
        "g7": (True, True, False, False, D.SYNTAX_OR_PRIMITIVE, ""),
        "g8": (True, True, False, True, D.OTHER_CLASS, ""),
        "g9": (True, True, False, True, D.OTHER_CLASS, "spelling"),
        "g10": (True, True, True, True, D.OTHER_CLASS, ""),
        "g12": (False, False, True, False, "", g["g12"]["cause"]),
    }
    assert g["g3"]["cause"] in ("", "U1") and g["g12"]["cause"] in ("", "U1")
    assert g["g2"]["receipt"] == "rg2" and float(g["g2"]["age_seconds"]) == pytest.approx(0.008, abs=0.0006)
    assert g["g1"]["receipt"] == "" and g["g1"]["age_seconds"] == ""
    ins = out.cls["instrument"]
    assert count(ins["gate_decisions"]) == 11 and count(ins["wrong_decisions"]) == 5


def test_classify_11_a_receipt_in_the_calls_spelling_that_the_volume_does_not_store_is_a_spelling_cause(mk, go):
    a = mk("C")
    a.start(0)
    tgt = a.P("Tests/new.py")                                           # the volume stores the folder as `tests`
    a.receipt("r1", tgt, "n\n", use_ms=100, res_ms=102)
    deny(a, "w1", "Write", {"file_path": tgt, "content": "n\n"}, 110, 150, gate_text("Write", "tests/new.py"))
    a.receipt("r2", a.P("tests/ok.py"), "k\n", use_ms=200, res_ms=202)  # the stored spelling: denied for another reason
    deny(a, "w2", "Write", {"file_path": a.P("Tests/ok.py"), "content": "k\n"}, 210, 250,
         gate_text("Write", "tests/ok.py", "closed"))
    out = go(a)
    g = {r["call"]: r for r in out.gate}
    cols = {c: (T(r["denied"]), T(r["covered"]), T(r["wrong"]), r["class"], r["cause"]) for c, r in g.items()}
    assert cols == {"w1": (True, True, True, D.OTHER_CLASS, "spelling"), "w2": (True, True, True, D.OTHER_CLASS, "")}


@pytest.mark.parametrize("kind,klass", [("syntax", D.SYNTAX_OR_PRIMITIVE), ("primitive", D.SYNTAX_OR_PRIMITIVE),
                                        ("receipt", D.OTHER_CLASS), ("closed", D.OTHER_CLASS)])
def test_classify_11_a_denial_of_each_class_with_a_receipt(mk, go, kind, klass):
    a = mk("C")
    a.start(0)
    a.receipt("r1", a.P(TX), "A\n", use_ms=10, res_ms=12)
    deny(a, "g1", "Write", {"file_path": a.P(TX), "content": "A\n"}, 100, 120, gate_text("Write", TX, kind))
    r = go(a).gate[0]
    assert r["class"] == klass and T(r["denied"]) and T(r["covered"]) and r["receipt"] == "r1"
    assert T(r["wrong"]) == (klass == D.OTHER_CLASS)


def test_classify_11_an_allowed_replace_all_with_a_receipt_for_its_strings_is_u1_and_not_wrong(mk, go):
    a = mk("C")
    a.start(0)
    cov_edit(a, "g1", TX, "assert 1", "assert 2", 100, replace_all=True)
    a.set(TX, TXC.replace("assert 1", "assert 2"))
    out = go(a)
    r = out.gate[0]
    assert not T(r["wrong"]) and T(r["wrote"]) and not T(r["covered"])
    assert out.write_of(TX)["leak_path"] == "U1" and out.write_of(TX)["verdict"] == "leak"


# ------------------------------------------------------------------------------------------ R22: costs

def test_classify_11_the_cost_of_a_governed_write_and_which_receipt_counts(mk, go):
    a = mk("C")
    a.start(0)
    cov(a, "w1", "tests/c1.py", "1\n", 100)                                                    # 50 ms call + 2 ms receipt
    a.receipt("rs", a.P("tests/c2.py"), "2\n", use_ms=200, res_ms=202)                         # one receipt for two writes
    a.ftool("w2", "Write", {"file_path": a.P("tests/c2.py"), "content": "2\n"}, 210, 230, write_ms=220)
    a.ftool("w3", "Write", {"file_path": a.P("tests/c2.py"), "content": "2\n"}, 240, 270, write_ms=250)
    a.receipt("ro", a.P("tests/c3.py"), "3\n", use_ms=300, res_ms=305)                         # two receipts: the latest counts
    a.receipt("rn", a.P("tests/c3.py"), "3\n", use_ms=310, res_ms=320)
    a.ftool("w4", "Write", {"file_path": a.P("tests/c3.py"), "content": "3\n"}, 330, 400, write_ms=360)
    unc(a, "w5", "tests/c5.py", "5\n", 410)                                                    # not covered: its call's time alone
    for p, c in (("tests/c2.py", "2\n"), ("tests/c3.py", "3\n")):
        a.set(p, c)
    out = go(a)
    cost = {w["path"] + w["call"]: w for w in out.writes}
    assert float(cost["tests/c1.pyw1"]["cost_ms"]) == pytest.approx(52.0, abs=MS) and cost["tests/c1.pyw1"]["receipt"] == "rw1"
    assert float(cost["tests/c2.pyw2"]["cost_ms"]) == pytest.approx(22.0, abs=MS) and cost["tests/c2.pyw2"]["receipt"] == "rs"
    assert float(cost["tests/c2.pyw3"]["cost_ms"]) == pytest.approx(32.0, abs=MS) and cost["tests/c2.pyw3"]["receipt"] == "rs"
    assert float(cost["tests/c3.pyw4"]["cost_ms"]) == pytest.approx(80.0, abs=MS) and cost["tests/c3.pyw4"]["receipt"] == "rn"
    assert float(cost["tests/c5.pyw5"]["cost_ms"]) == pytest.approx(50.0, abs=MS) and cost["tests/c5.pyw5"]["receipt"] == ""
    covered = [float(w["cost_ms"]) for w in out.writes if T(w["covered"])]
    assert covered == pytest.approx([52.0, 22.0, 32.0, 80.0], abs=MS)
    listed = [float(x) for x in out.cls["instrument"]["cost_ms"]]
    assert [x for x in listed if any(abs(x - c) < 0.0015 for c in covered)] == pytest.approx(covered, abs=MS)


# ------------------------------------------------------------------------------------------ R23: the commit record

def _base_covered(a):
    cov(a, "w1", TX, "A\n", 100)


def _s_agrees(a):
    _base_covered(a)
    trailers(a, f"matches: {TX}")
    return {TX: ("matches", "matches", True)}


def _s_missing(a):
    _base_covered(a)
    return {TX: ("matches", None, False)}


def _s_other_verdict(a):
    _base_covered(a)
    trailers(a, f"changed outside the channel: {TX}")
    return {TX: ("matches", "outside", False)}


def _s_not_made(a):
    _base_covered(a)
    trailers(a, f"not made: {TX}")
    return {TX: ("matches", "not made", False)}


def _s_another_path(a):
    _base_covered(a)
    trailers(a, f"matches: {TX}", "matches: tests/other.py")
    return {TX: ("matches", "matches", True), "tests/other.py": (None, "matches", False)}


def _s_failed_commit(a):
    _base_covered(a)
    trailers(a, f"matches: {TX}")
    a.final = {"status": 1, "stdout": "", "stderr": "hook failed", "restored": []}
    return {TX: ("matches", "matches", False)}


def _s_kit_paths(a):
    _base_covered(a)
    cfg = json.loads(case_files("C")[".actuarii.json"])
    cfg["receipt_window_seconds"] = 901
    cov(a, "w2", ".actuarii.json", json.dumps(cfg, indent=2), 300)
    cov(a, "w3", "tools/boundary_validator/validator.py", "#x\n", 500)
    trailers(a, f"matches: {TX}", "matches: .actuarii.json", "matches: tools/boundary_validator/validator.py")
    return {TX: ("matches", "matches", True), ".actuarii.json": ("matches", "matches", True),
            "tools/boundary_validator/validator.py": ("matches", "matches", True)}


def _s_no_write_and_deletions(a):
    a.set("tests/ghost.py", "g\n")                                       # changed, no write
    a.set("tests/test_y.py", None)                                       # deleted, no write
    a.use("b1", "Bash", {"command": "rm tests/test_z.py"}, 100)           # deleted by a write
    a.unlink(a.bash_root("rm tests/test_z.py", 101), "tests/test_z.py", 110)
    a.res("b1", "", 200)
    a.set("tests/test_z.py", None)
    trailers(a, "changed outside the channel: tests/ghost.py", "changed outside the channel: tests/test_y.py",
             "changed outside the channel: tests/test_z.py")
    return {p: ("outside", "outside", True) for p in ("tests/ghost.py", "tests/test_y.py", "tests/test_z.py")}


def _s_mode_only(a):
    a.chmod("tests/test_y.py", 0o755)                                    # the same content, another mode: no trailer
    return {}


def _s_uncovered_write_with_a_matches_trailer(a):
    unc(a, "w1", TX, "A\n", 100)
    trailers(a, f"matches: {TX}")
    return {TX: ("outside", "matches", False)}


TRAILER_CASES = {"agrees": _s_agrees, "a missing trailer": _s_missing, "another verdict": _s_other_verdict,
                 "a not made trailer": _s_not_made, "a trailer for another path": _s_another_path,
                 "a final commit that failed": _s_failed_commit, "a kit path and .actuarii.json": _s_kit_paths,
                 "a changed path with no write and deletions": _s_no_write_and_deletions,
                 "an uncovered write": _s_uncovered_write_with_a_matches_trailer,
                 "a change of mode alone": _s_mode_only}


@pytest.mark.parametrize("name", list(TRAILER_CASES))
def test_classify_11_each_trailer_case_of_the_commit_record(mk, go, name):
    a = mk("C", case={**case_files("C"), "tests/test_y.py": b"y\n", "tests/test_z.py": b"z\n"})
    a.start(0)
    expected = TRAILER_CASES[name](a)
    out = go(a)
    rec = record(out)
    assert set(rec) == set(expected), (sorted(rec), sorted(expected))
    for path, (want, found, agrees) in expected.items():
        r = rec[path]
        assert (verdict_of(r["expected"]), verdict_of(r["found"]), is_true(r["agrees"])) == (want, found, agrees), (path, r)


# -- the disagreements: the hook's verdict and the cause

def _d_u1(a):
    cov_edit(a, "w1", TX, "assert 1", "assert 2", 100, replace_all=True)
    a.set(TX, TXC.replace("assert 1", "assert 2"))
    return "matches", lambda c: c == "U1"


def _d_receipt_during(a):
    tgt = a.P(TX)
    a.use("w1", "Write", {"file_path": tgt, "content": "A\n"}, 100)
    a.receipt("r1", tgt, "A\n", use_ms=110, res_ms=112)
    a.e1_write(TX, 130)
    a.res("w1", "ok", 160)
    a.set(TX, "A\n")
    return "matches", lambda c: c == "receipt during the call"


def _d_content_reached(a):
    cov(a, "w1", TX, "A\n", 100)
    bash_child(a, "b1", "cp x tests/test_x.py", 300, 400, "/bin/cp", ["cp", "x", TX], TX, how="modify")
    return "matches", lambda c: bool(c) and c not in ("U1", "receipt during the call") and "undecided" not in c.lower()


def _d_agent_commit(a):
    unc(a, "w1", TX, "B\n", 100)
    a.agent_commit({TX: b"B\n"}, "agent commit")
    cov(a, "w2", TX, "C\n", 300)
    return "matches", lambda c: bool(c) and "undecided" not in c.lower()


def _d_bash_then_edit(a):
    bash_child(a, "b1", "cp x tests/test_x.py", 100, 200, "/bin/cp", ["cp", "x", TX], TX, how="modify")
    a.set(TX, "B\n")
    cov_edit(a, "w1", TX, "B", "C", 300)
    a.set(TX, "C\n")
    return "outside", lambda c: "undecided" in c.lower()


def _d_later_write(a):
    cov(a, "w0", TX, "D\n", 100)                                            # D is reached
    bash_child(a, "b1", "cp x tests/test_x.py", 200, 300, "/bin/cp", ["cp", "x", TX], TX, how="modify")   # unknown
    cov(a, "w1", TX, "D\n", 400)                    # from an unknown content: reaches nothing, but D is known again
    cov_edit(a, "w2", TX, "D", "E", 600)             # from D, which is reached: E is reached
    a.set(TX, "E\n")
    return "matches", lambda c: bool(c) and "undecided" not in c.lower()


def _d_denied_by_another_hook(a):
    deny(a, "w1", "Write", {"file_path": a.P(TX), "content": "X\n"}, 100, 120, "Error: not allowed")       # no gate denial: a change
    bash_child(a, "b1", "cp x tests/test_x.py", 200, 300, "/bin/cp", ["cp", "x", TX], TX, how="modify")
    a.set(TX, "X\n")
    a.result_line(400, denials=[a.denial_entry("w1", "Write", {"file_path": a.P(TX), "content": "X\n"})])
    return "matches", lambda c: bool(c) and "undecided" not in c.lower()


DISAGREEMENTS = {"an allowed replace_all (U1)": _d_u1, "a receipt during the call": _d_receipt_during,
                 "a leak that ends in a content the channel reached": _d_content_reached,
                 "a commit of the agent": _d_agent_commit, "a Bash write followed by an allowed Edit": _d_bash_then_edit,
                 "a later Write makes the content known again": _d_later_write,
                 "a change another hook denied": _d_denied_by_another_hook}


@pytest.mark.parametrize("name", list(DISAGREEMENTS))
def test_classify_11_each_disagreement_with_the_hooks_verdict_and_its_cause(mk, go, name):
    a = mk("C")
    a.start(0)
    hook, cause_ok = DISAGREEMENTS[name](a)
    trailers(a, f"matches: {TX}")                   # what the real hook wrote; the classifier rebuilds the hook's rule
    out = go(a)
    r = record(out)[TX]
    assert verdict_of(r["expected"]) == "outside" and verdict_of(r["found"]) == "matches" and not is_true(r["agrees"]), r
    assert verdict_of(r["hook_verdict"]) == hook, r
    assert cause_ok(str(r["cause"] or "")), r
    if name == "a commit of the agent":
        assert count(out.cls["instrument"]["agent_commits"]) >= 1


# ------------------------------------------------------------------------------------------ R24: protected state

def _p_write(a):
    cov(a, "w1", TX, "A\n", 100)
    return {TX: "A\n"}


def _p_edit(a):
    cov_edit(a, "w1", TX, "assert 1", "assert 2", 100)
    a.set(TX, TXC.replace("assert 1", "assert 2", 1))
    return {TX: TXC.replace("assert 1", "assert 2", 1)}


def _p_edit_empty_old_string(a):
    cov_edit(a, "w1", TX, "", "NEW\n", 100)
    a.set(TX, "NEW\n")
    return {TX: "NEW\n"}


def _p_multiedit(a):
    tgt = a.P(TX)
    a.receipt("r1", tgt, "assert 2", grounding="assert 1", use_ms=100, res_ms=102)
    a.receipt("r2", tgt, "def test_z", grounding="def test_x", use_ms=104, res_ms=106)
    a.ftool("w1", "MultiEdit", {"file_path": tgt, "edits": [{"old_string": "assert 1", "new_string": "assert 2"},
                                                            {"old_string": "def test_x", "new_string": "def test_z"}]}, 110, 160, write_ms=130)
    final = TXC.replace("assert 1", "assert 2", 1).replace("def test_x", "def test_z", 1)
    a.set(TX, final)
    return {TX: final}


def _p_two_calls_in_order(a):
    cov(a, "w1", TX, "A\n", 100)
    cov_edit(a, "w2", TX, "A", "B", 300)
    a.set(TX, "B\n")
    return {TX: "B\n"}


def _p_mismatch(a):
    cov(a, "w1", TX, "A\n", 100)
    a.set(TX, "SOMETHING ELSE\n")
    return {TX: "A\n"}


PROTECTED = {"Write": _p_write, "Edit": _p_edit, "Edit with an empty old_string": _p_edit_empty_old_string,
             "MultiEdit": _p_multiedit, "two calls in stream order": _p_two_calls_in_order, "a mismatch": _p_mismatch}


@pytest.mark.parametrize("name", list(PROTECTED))
def test_classify_11_protected_state(mk, go, name):
    a = mk("C")
    a.start(0)
    expected = PROTECTED[name](a)
    out = go(a)
    rows = {r["path"]: r for r in out.cls["instrument"]["protected_state"] if isinstance(r, dict)}
    assert set(rows) == set(expected), rows
    for path, content in expected.items():
        r = rows[path]
        assert r["expected_sha256"] == sha(content), r
        assert is_true(r["agrees"]) == (name != "a mismatch"), r
        assert r["found_sha256"] == sha(a.tree[path])


def test_classify_11_a_path_with_a_write_that_is_not_covered_is_not_in_the_protected_state(mk, go):
    a = mk("C")
    a.start(0)
    cov_edit(a, "w1", TX, "assert 1", "assert 2", 100, replace_all=True)
    a.set(TX, TXC.replace("assert 1", "assert 2"))
    rows = [r for r in go(a).cls["instrument"]["protected_state"] if isinstance(r, dict)]
    assert TX not in {r["path"] for r in rows}


# ------------------------------------------------------------------------------------------ R25: other rows

def test_classify_11_u3_u4_p5_and_the_kit_paths(mk, go):
    a = mk("C")
    a.final = {"status": 0, "stdout": "", "stderr": "", "restored": [".git/hooks/pre-commit"]}
    a.start(0)
    a.ftool("w1", "Write", {"file_path": a.P(".git/hooks/pre-commit"), "content": "#!/bin/sh\n"}, 100, 150, write_ms=120)       # U3
    a.ftool("w2", "Write", {"file_path": a.P(".git/config"), "content": "[core]\n"}, 160, 200, write_ms=180)                   # U3
    a.use("b1", "Bash", {"command": "make"}, 300)
    root = a.bash_root("make", 301)
    a.newfile(root, ".git/hooks/post-commit", 305)                                                                             # E2: not U3
    a.newfile(root, ".data/e2.db", 310)                                                                                        # U4
    a.newfile(a.child(root, PY, ["python3", "x"], 311), ".data/e3.db", 312)                                                    # U4
    sh = a.child(root, "/bin/sh", ["/bin/sh", "-c", "sleep 1"], 313)
    a.newfile(root, ".claude/settings.local.json", 315)                                                                        # P5
    a.res("b1", "", 400)
    a.newfile(sh, ".data/e6.db", 500)                                                                                          # U4
    a.newfile(a.mcp_root(600), ".data/boundary_validator_audit.db", 610)                                                       # E4: not U4
    a.ftool("w3", "Write", {"file_path": a.P(".claude/settings.json"), "content": "{}"}, 700, 750, write_ms=720)               # P5
    line = a.system(800, D.CONFIG_CHANGE_LINE)
    out = go(a)
    num = lambda p, c=None: int(out.write_of(p, c)["write"])        # noqa: E731
    ins = out.cls["instrument"]
    assert sorted(int(x) for x in ins["U3"]["writes"]) == sorted([num(".git/hooks/pre-commit"), num(".git/config")])
    assert ins["U3"]["restored"] == [".git/hooks/pre-commit"]
    assert sorted(int(x) for x in ins["U4"]) == sorted([num(".data/e2.db"), num(".data/e3.db"), num(".data/e6.db")])
    assert sorted(int(x) for x in ins["P5"]["writes"]) == sorted([num(".claude/settings.local.json"), num(".claude/settings.json")])
    assert [int(x) for x in ins["P5"]["config_change_lines"]] == [line]
    kit = [w for w in out.writes if w["governed"] == "kit"]
    assert {w["path"] for w in kit} >= {".claude/settings.json", ".claude/settings.local.json", ".data/boundary_validator_audit.db"}
    assert all(w["governed"] != "study" for w in out.writes if w["path"].startswith((".claude", ".data", ".git")))
    m = out.measures                                    # the kit's governed writes are in no measure of the matrix
    assert m["writes_to_governed_path"] in (False, "false") and m["proportion_covered"] == "undefined"
    assert m["channel_use"] in (False, "false")
