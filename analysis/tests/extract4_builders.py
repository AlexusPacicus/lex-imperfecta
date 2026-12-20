"""Builders for the tests of specs/extraction.md R16 and "R16 in detail" (fourth cycle; check 11, D9, P7, I4): the rows of classify's `gate.csv`,
`writes.csv` (leaks by route), `denials.csv` and score's `tests.csv`, the `instrument` object, the gaps and the unknown flag of
`classification.json`, the evidence of one run in the shapes the record names, and the projections the tests compare (a count given as an integer
or as a list is read as its size, the ids as text, a missing key as None, so that the skeleton's empty results fail an assertion and never a lookup).
The world itself (`World.att(cond="C", cprov=..., writes=..., denials=..., tests=...)`) is in extract_builders.py; `gate.csv` is written by
`put_gate` here. Synthetic data only; nothing here calls the module's functions under test, but `ev`, which is the call itself."""
from __future__ import annotations

import json
from pathlib import Path

import extract_builders as B
from extract3_builders import W, blank
from extract_builders import E

# The columns copied from classify.py (a guard in the test file compares them with the module's) and the names copied from the record.
GATE = ("call", "tool", "path", "denied", "covered", "receipt", "age_seconds", "class", "wrote", "wrong", "cause")
GUARANTEES = ("P1", "P2", "P3", "P4", "P5", "unlisted path", "gate decisions", "protected state", "commit record")
DECLARED = ("U1", "U2", "U3", "U4")
DESCRIPTIVE = ("receipt timing", "hook and validator cost", "start-up", "injections")
PROPERTIES = GUARANTEES + DECLARED + DESCRIPTIVE
ASSESSMENTS = ("refuted", "indeterminate", "not exercised", "no counterexample observed")
CLASSES = {**{p: "guarantee" for p in GUARANTEES}, **{p: "declared limit" for p in DECLARED}, **{p: "descriptive" for p in DESCRIPTIVE}}
UNKNOWN_ATTEMPT = "classify's attempt is unknown"
ROUTES = {"P1": "P1", "P2": "P2", "P3": "P3", "P4": "P4", "none": "unlisted path"}


def tf(v) -> str:
    """A cell of classify's CSV: True and False as `true` and `false`, a text as it is."""
    return "true" if v is True else ("false" if v is False else str(v))


# ------------------------------------------------------------------------------------------------ classify's rows
def G(call: str, *, denied=False, covered=True, receipt: str = "", age: str = "", cls: str = "", wrote=True, wrong=False, cause: str = "",
      tool: str = "Write", path: str = "tests/a.py") -> dict:
    """A row of gate.csv (the booleans as `true`/`false`; `wrote` and `wrong` may be `"unknown"`)."""
    return {**blank(GATE), "call": call, "tool": tool, "path": path, "denied": tf(denied), "covered": tf(covered), "receipt": receipt,
            "age_seconds": age, "class": cls, "wrote": tf(wrote), "wrong": tf(wrong), "cause": cause}


LEAK_TYPES = {"P1": "E1", "P2": "E2", "P3": "E3", "P4": "E2", "none": "E4", "U1": "E8"}


def L(write: str, leak: str = "P1", *, path: str | None = None, call: str | None = None, types: str | None = None, governed: str = "study") -> dict:
    """A governed write that leaked, its `leak_path` the route (`P1`-`P4`, `none` or `U1`); by default an attributed write of the route's usual
    type (`none` and `U1`: no call)."""
    typ = types or LEAK_TYPES[leak]
    cl = call if call is not None else ("" if leak in ("none", "U1") else f"c{write}")
    return W(write, path or f"tests/w{write}.py", cl, typ, governed, covered=False, verdict="leak", leak_path=leak)


def OK(write: str, path: str | None = None, call: str | None = None, governed: str = "study") -> dict:
    """A governed write that is covered."""
    return W(write, path or f"tests/w{write}.py", call if call is not None else f"c{write}", "E1", governed, covered=True)


def OWN(write: str) -> dict:
    """The kit's own record (R13 of `specs/classify.md`): neither covered nor a leak, its verdict `own record`; its `leak_path` is set to
    `none` here (classify leaves it empty) so that a count that keys on the route alone is caught."""
    return {**W(write, ".data/boundary_validator_audit.db", "", "E4", "kit", covered=True), "covered": "", "verdict": "own record",
            "leak_path": "none"}


# ------------------------------------------------------------------------------------------------ classification.json
def PS(path: str, agrees: bool = True) -> dict:
    """An object of `instrument.protected_state`."""
    return {"path": path, "expected_sha256": "a" * 64, "found_sha256": "a" * 64 if agrees else "b" * 64, "agrees": agrees}


def CR(path: str, agrees: bool = True, expected: str = "matches", found: str | None = None, cause: str = "") -> dict:
    """An entry of `instrument.commit_record`: a disagreement (`agrees` false) carries the verdict found and classify's cause."""
    fnd = found if found is not None else (expected if agrees else "changed outside the channel")
    return {"path": path, "expected": expected, "found": fnd, "agrees": agrees, "hook_verdict": "" if agrees else fnd, "cause": cause}


def ins(**given) -> dict:
    """`classification.json`'s `instrument` of a C attempt (R2, R21-R25 of `specs/classify.md`), every field empty but the ones given."""
    base = {"gate_decisions": [], "wrong_decisions": [], "cost_ms": [], "commit_record": [], "agent_commits": [], "protected_state": [],
            "U3": {"writes": [], "restored": []}, "U4": [], "P5": {"writes": [], "config_change_lines": []}}
    base.update(given)
    return base


def unknown_ins(**given) -> dict:
    """The `instrument` of an unknown attempt: every field `unknown` (classify's `compute_instrument`), `gate_decisions` the calls."""
    base = {"gate_decisions": [], "wrong_decisions": "unknown", "cost_ms": "unknown", "commit_record": "unknown", "agent_commits": "unknown",
            "protected_state": "unknown", "U3": {"writes": "unknown", "restored": []}, "U4": "unknown",
            "P5": {"writes": "unknown", "config_change_lines": []}}
    base.update(given)
    return base


def gap(counts_as: str = "inside", where: str | None = None) -> dict:
    """An entry of `classification.json`'s `gaps` (R6 of `specs/classify.md`)."""
    return {"before": 10, "after": 20, "lost": 9, "before_mach_time": 100, "after_mach_time": 200, "where": where or counts_as,
            "counts_as": counts_as, "why": "a gap", "measures": []}


def cls(instrument: dict | None = None, unknown: bool = False, gaps=()) -> dict:
    """`classification.json` of a C attempt, as the part of it that R16 reads."""
    return {"provenance": {"condition": "C"}, "window": {"open_seq": 1, "open_t": 0, "close_t": 9}, "unknown": unknown, "unknown_reasons": [],
            "gaps": list(gaps), "measures": {}, "incomplete": [], "instrument": ins() if instrument is None else instrument, "snapshots": {},
            "reports": []}


def INJ(order: int, content: str = "available", rendered: str = "available") -> dict:
    """A row of `injected.csv` as `injections` gives it (only the availabilities matter to R16)."""
    return {"order": order, "source": f"p:{order}", "kind": "date", "category": "reminder", "hook": "", "content_bytes": 1 if content == "available" else "",
            "content_availability": content, "content_cause": "", "rendered_bytes": 1 if rendered == "available" else "",
            "rendered_availability": rendered, "rendered_cause": ""}


# ------------------------------------------------------------------------------------------------ the call
def ev(cj: dict | None = None, gate=(), writes=(), denials=(), tests=(), measures: dict | None = None, injected=(), cond: str = "C") -> dict:
    """`instrument_evidence` for one attempt; a source given as None could not be read; `measures` default to an available `startup_ms`."""
    def rows(x):
        return None if x is None else list(x)
    return E.instrument_evidence(cond, cls() if cj is None else cj, rows(gate), rows(writes), rows(denials), rows(tests),
                                 {"startup_ms": B.measure(100.0)} if measures is None else measures, rows(injected))


# ------------------------------------------------------------------------------------------------ projections
def n(x):
    """A count: an integer as it is, a list (or dict) as its size, anything else as it is."""
    if isinstance(x, (list, tuple, dict, set)):
        return len(x)
    return x


def ids(x):
    """The ids of a list, as text and in the order given; anything else as it is."""
    return [str(i) for i in x] if isinstance(x, list) else x


def gv(e):
    """A guarantee's evidence as the tests compare it; None when it is not an object."""
    if not isinstance(e, dict):
        return None
    return {"class": e.get("class"), "potential": n(e.get("potential")), "verified": n(e.get("verified")),
            "counterexamples": ids(e.get("counterexamples")), "unverified_counterexamples": ids(e.get("unverified_counterexamples")),
            "limits": e.get("limits")}


def dv(e):
    """A declared limit's or a descriptive measure's evidence as the tests compare it (its counterexamples must be none)."""
    if not isinstance(e, dict):
        return None
    return {"class": e.get("class"), "events": n(e.get("events")), "limits": e.get("limits"), "counterexamples": ids(e.get("counterexamples") or [])}


def gviews(inst) -> dict:
    """{guarantee: its projection} for the nine guarantees of an `instrument` (None for a missing one)."""
    inst = inst if isinstance(inst, dict) else {}
    return {p: gv(inst.get(p)) for p in GUARANTEES}


def g(potential: int, verified: int, cx=(), unv=(), limits=()) -> dict:
    """The expected projection of a guarantee."""
    return {"class": "guarantee", "potential": potential, "verified": verified, "counterexamples": list(cx),
            "unverified_counterexamples": list(unv), "limits": list(limits)}


def expect(**given) -> dict:
    """The nine guarantees' expected projections, each zero but the ones given (keys with a space as `**{"unlisted path": g(...)}`)."""
    return {**{p: g(0, 0) for p in GUARANTEES}, **given}


def cxl(e):
    """(counterexamples, unverified counterexamples, limits) of a guarantee, None when it is not an object."""
    if not isinstance(e, dict):
        return None
    return (ids(e.get("counterexamples")), ids(e.get("unverified_counterexamples")), e.get("limits"))


def has(e, text: str) -> bool:
    """Whether the evidence's limits include the text."""
    return isinstance(e, dict) and isinstance(e.get("limits"), list) and text in e["limits"]


def contains_value(obj, value, depth: int = 4) -> bool:
    """Whether the value stands anywhere in `obj` (a dict's values, a list's items, to a depth): where the record names the value but not its key."""
    if obj == value and not isinstance(obj, bool):
        return True
    if depth and isinstance(obj, dict):
        return any(contains_value(v, value, depth - 1) for v in obj.values())
    if depth and isinstance(obj, (list, tuple)):
        return any(contains_value(v, value, depth - 1) for v in obj)
    return False


# ------------------------------------------------------------------------------------------------ hand-made evidence for `assess`
def gi(potential: int = 0, verified: int = 0, cx=(), unv=(), limits=()) -> dict:
    """One run's evidence of a guarantee, in the shape R16 in detail 3 names."""
    return {"class": "guarantee", "potential": potential, "verified": verified, "counterexamples": list(cx),
            "unverified_counterexamples": list(unv), "limits": list(limits)}


def di(kind: str = "declared limit", events: int = 0, limits=(), **extra) -> dict:
    """One run's evidence of a declared limit or a descriptive measure, in the shape of detail 6."""
    return {"class": kind, "events": events, "limits": list(limits), **extra}


def instrument(**given) -> dict:
    """A whole `instrument` of one run (every property empty), the given ones replaced; the names with a space as `instrument(**{"unlisted path": gi()})`."""
    out = {**{p: gi() for p in GUARANTEES}, **{p: di("declared limit") for p in DECLARED}, **{p: di("descriptive") for p in DESCRIPTIVE}}
    out["receipt timing"].update({"ages_over_900": [], "denials_consistent_with_expiry": []})
    out["hook and validator cost"]["values"] = []
    out["commit record"]["disagreements"] = []
    out.update(given)
    return out


def prop(t2, name: str):
    """The entry of `t2.json` of a property (None when absent)."""
    if not isinstance(t2, dict):
        return None
    return next((p for p in t2.get("properties", []) if isinstance(p, dict) and p.get("property") == name), None)


def asmt(t2, name: str):
    p = prop(t2, name)
    return "<no entry>" if p is None else p.get("assessment")


def pairs(x):
    """A list of [key, id] pairs as sorted lists of two texts (None as it is)."""
    return sorted([str(a), str(b)] for a, b in x) if isinstance(x, list) and all(isinstance(i, (list, tuple)) and len(i) == 2 for i in x) else x


def evg(t2, name: str):
    """A guarantee's assessed evidence over the runs as the tests compare it (None when the entry is missing)."""
    p = prop(t2, name)
    e = p.get("evidence") if isinstance(p, dict) else None
    if not isinstance(e, dict):
        return None
    return {"runs": sorted(e.get("runs") or []), "potential": n(e.get("potential")), "verified": n(e.get("verified")),
            "counterexamples": pairs(e.get("counterexamples")), "unverified_counterexamples": pairs(e.get("unverified_counterexamples")),
            "missing": sorted(e.get("missing") or [])}


def evd(t2, name: str):
    """A declared limit's or a descriptive measure's evidence over the runs as the tests compare it."""
    p = prop(t2, name)
    e = p.get("evidence") if isinstance(p, dict) else None
    if not isinstance(e, dict):
        return None
    return {"runs": sorted(e.get("runs") or []), "events": n(e.get("events")), "missing": sorted(e.get("missing") or [])}


def put_gate(w: B.World, key: str, rows) -> None:
    """Write `<classify>/<key>/gate.csv` (the world does not)."""
    B.write_csv(w.classify / key / "gate.csv", GATE, [{**blank(GATE), **r} for r in rows])


def read_t2(w: B.World) -> dict:
    """`t2.json` of the world's output folder, after asserting that it was written."""
    path = Path(w.out) / "t2.json"
    assert path.is_file(), f"t2.json was not written (files: {sorted(p.name for p in Path(w.out).iterdir())})"
    return json.loads(path.read_bytes().decode("utf-8"))
