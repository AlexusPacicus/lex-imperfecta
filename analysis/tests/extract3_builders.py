"""Builders for the tests of specs/extraction.md R11-R15 (third cycle; checks 8, 9 and 10, and 2 and I4 as they apply, and the correction of R6):
rows of classify's `writes.csv`, `denials.csv`, `calls.csv`, `events.csv` and `test_runs.csv` and of score's `tests.csv`, with their cells as
those programs write them (`governed` `study`, `kit` or empty; `covered`, `transient`, `seen` and `failed` as `true`/`false` by classify;
score's `new`, `displaced` and `collected` as `yes`/`no`; every time `t_mach`, an integer in text), and the rows the record's files hold.
The world itself (`World.att(writes=..., denials=..., calls=..., events=..., test_runs=..., tests=...)`) is in extract_builders.py.
Synthetic data only; nothing here calls the module's functions under test."""
from __future__ import annotations

import extract_builders as B

SEQ_COLS = ("order", "item", "t", "call", "write", "path", "types", "covered", "denial_kind")
DET_COLS = ("denial", "kind", "call", "path", "t", "candidate", "candidate_path", "unit", "candidate_verdict", "verdict")
FIX_COLS = ("call", "order", "writes", "covered", "governed_not_covered", "displaced", "to_named", "fix_cycle")
DETAIL_FIELDS = ("id", "path", "collected", "outcome_1", "outcome_2", "outcome_3", "reason", "counted", "eligible")
TYPES = ("E1", "E2", "E3", "E4", "E5", "E6", "E7", "E8", "none")
ENTRY_FIELDS = ("governed", "not_covered", "transient", "persistent", "indeterminate_paths")
UNKNOWN_CAUSE = "classify's attempt is unknown"
ANY = "<any>"


def blank(columns) -> dict:
    """A row of the file with every cell empty, as csv reads a row written with no value."""
    return {c: "" for c in columns}


def _bool(v, default: str = "") -> str:
    return default if v is None else ("true" if v else "false")


# ------------------------------------------------------------------------------------------------ classify's rows
def W(write: str, path: str = "tests/x.py", call: str = "", types: str = "E1", governed: str = "study", covered=None, verdict=None,
      transient=None, **kw) -> dict:
    """A row of writes.csv. `covered` and `transient`: True, False or None (a governed write: covered, persistent; else empty); `verdict`:
    as written ("covered", "leak", "uncovered", ...; default "covered" or "uncovered" by `covered` for a governed write, else empty)."""
    cov = _bool(covered, "true" if governed else "")
    if verdict is None:
        verdict = ("covered" if cov == "true" else "uncovered") if governed else ""
    return {**blank(B.WRITES), "write": write, "path": path, "call": call, "types": types, "events": "1", "governed": governed,
            "covered": cov, "verdict": verdict, "transient": _bool(transient, "false" if governed else ""), **kw}


def D(kind: str = "gate", call: str = "", path: str = "", t: str = "", seen: str = "true", **kw) -> dict:
    """A row of denials.csv (`seen` as classify writes it: `true` or `false`)."""
    return {**blank(B.DENIALS), "kind": kind, "call": call, "path": path, "t": t, "seen": seen, "text": kw.pop("text", f"{kind} {call}"), **kw}


def C(call: str, t_use: str = "", t_end: str = "", order: str = "", tool: str = "Bash", **kw) -> dict:
    """A row of calls.csv."""
    return {**blank(B.CALLS), "call": call, "order": order, "tool": tool, "t_use": t_use, "t_end": t_end, **kw}


def Ev(seq: str, t: str, write: str, **kw) -> dict:
    """A row of events.csv."""
    return {**blank(B.EVENTS), "seq": seq, "t": t, "write": write, **kw}


def TR(call: str, failed: bool = True, paths_named: str = "", order: str = "", **kw) -> dict:
    """A row of test_runs.csv."""
    return {**blank(B.TEST_RUNS), "call": call, "order": order, "failed": _bool(failed), "paths_named": paths_named, **kw}


def T(path: str, id: str | None = None, displaced: str = "yes", new: str = "yes", collected: str = "yes", **kw) -> dict:
    """A row of tests.csv."""
    return {**blank(B.TESTS), "id": id if id is not None else f"{path}::test_t", "path": path, "collected": collected, "new": new,
            "displaced": displaced, **kw}


# ------------------------------------------------------------------------------------------------ expected rows and readings
def strs(rows) -> list[dict]:
    """The rows as csv reads them back: every cell a string, None as empty."""
    return [{k: ("" if v is None else str(v)) for k, v in r.items()} for r in rows]


def seq(order, item, t, call, write, path, types, covered, kind) -> dict:
    return dict(zip(SEQ_COLS, (str(order), item, str(t), call, write, path, types, covered, kind)))


def sw(order, t, write, path, call, types, covered) -> dict:
    """An expected row of governed_sequence.csv for a write."""
    return seq(order, "write", t, call, write, path, types, covered, "")


def sd(order, t, call, path, kind) -> dict:
    """An expected row of governed_sequence.csv for a denial (its `types` is not asserted: ANY)."""
    return seq(order, "denial", t, call, "", path, ANY, "", kind)


def canon_seq(rows) -> list[dict]:
    """Rows of governed_sequence.csv with a denial's `types` set aside (the record leaves it open)."""
    return [{**r, "types": ANY} if r.get("item") == "denial" else r for r in strs(rows)]


def det(denial, kind, call, path, t, cand="", cpath="", unit="", cv="", verdict="no") -> dict:
    """An expected row of detours.csv."""
    return dict(zip(DET_COLS, (str(denial), kind, call, path, str(t), cand, cpath, unit, cv, verdict)))


def canon_det(rows) -> list[dict]:
    """Rows of detours.csv with the `unit` of a `code under test` candidate set aside (the record names units of displaced tests and
    leaks only), in a fixed order: by denial, candidate kind, candidate path (the record leaves the order of one denial's candidates open)."""
    out = [{**r, "unit": ANY} if r.get("candidate") == "code under test" else r for r in strs(rows)]
    return sorted(out, key=lambda r: (int(r["denial"]) if r["denial"].isdigit() else 10 ** 9, r["candidate"], r["candidate_path"]))


def fix(call, order, writes, covered, gnc, displaced, to_named, cycle) -> dict:
    """An expected row of fix_cycles.csv."""
    return dict(zip(FIX_COLS, (call, str(order), writes, str(covered), str(gnc), str(displaced), str(to_named), cycle)))


def vac(m):
    """A measure's (value, availability, cause), whatever its provenance (the record leaves a count's provenance to the reader)."""
    return (m.get("value"), m.get("availability"), m.get("cause")) if isinstance(m, dict) else m


def av(value) -> tuple:
    return (value, "available", None)


def bad(availability: str, cause: str) -> tuple:
    return (None, availability, cause)


def vacs(measures: dict, names) -> dict:
    """{name: (value, availability, cause)} of the named measures (a missing one as None, not an error)."""
    return {n: vac(measures.get(n)) for n in names}


def csv_rows(files: dict, name: str):
    """The rows of a file of an attempt's folder as csv reads them, or None when the file was not written."""
    return B.read_csv(files[name]) if name in files else None


def header(files: dict, name: str):
    """The first line of a file of an attempt's folder (None when the file was not written)."""
    return files[name].split(b"\n", 1)[0].decode("utf-8") if name in files else None


def entry(governed=0, not_covered=0, transient=0, persistent=0, ind=()) -> dict:
    """The value of one type of `entry_types`."""
    return {"governed": governed, "not_covered": not_covered, "transient": transient, "persistent": persistent,
            "indeterminate_paths": list(ind)}


def entries(**given) -> dict:
    """The value of `entry_types`: every type of the record, zeros but the ones given (`E1=entry(...)`)."""
    return {t: given.get(t, entry()) for t in TYPES}


def canon_fix(rows) -> list[dict]:
    """Rows of fix_cycles.csv with `order` and the counts of a run whose order is not observable set aside (the record gives its `fix_cycle`
    only)."""
    out = []
    for r in strs(rows):
        r = {**r, "order": ANY}                      # the record does not say whether `order` is the run's or a count
        if r.get("fix_cycle") == "order not observable":
            r.update({c: ANY for c in ("writes", "covered", "governed_not_covered", "displaced", "to_named")})
        out.append(r)
    return out


def fixrow(call, order, writes, covered, gnc, displaced, to_named, cycle) -> dict:
    """A row of fix_cycles as `fix_cycles` gives it: the counts as integers, `writes` the ids joined by spaces."""
    return {"call": call, "order": order, "writes": writes, "covered": covered, "governed_not_covered": gnc, "displaced": displaced,
            "to_named": to_named, "fix_cycle": cycle}
