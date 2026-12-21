"""specs/tables.md R19 and "Cycle 4 in detail" item 6: T7."""
from __future__ import annotations

from fractions import Fraction

from tables import Refused
from tables import describe as D

T7_COLUMNS = ("level", "decision_date", "field", "phase", "comparable", "matching", "estimate", "percent", "excluded",
              "disagreements")                                              # item 6
T7_CROSS_COLUMNS = ("level", "decision_date", "field", "human", "automatic", "count")      # item 6
T7_SAMPLE_COLUMNS = ("level", "decision_date", "position", "id", "row", "block", "condition", "phase", "blind_status",
                     "reviewer")                                            # item 6


def _fields(rows: list[dict]) -> list[str]:
    out: list[str] = []
    for r in rows:
        if r.get("field") not in out:
            out.append(r.get("field"))
    return out


def _counts(rows: list[dict], field: str) -> tuple[int, int, list]:
    mine = [r for r in rows if r.get("field") == field]
    comparable = [r for r in mine if r.get("comparable") == "yes"]
    matching = [r for r in comparable if r.get("matches") == "yes"]
    disagreements = [r.get("item") for r in comparable if r.get("matches") != "yes"]
    return len(comparable), len(matching), disagreements


def check(agreement_rows: list[dict], agreement_json: dict, verification: dict, lock_sha256: dict) -> None:
    """Item 6: raises Refused ("agreement" or "verification")."""
    if not isinstance(agreement_json, dict) or not isinstance(agreement_json.get("fields"), dict) \
            or not isinstance(agreement_json.get("inputs"), dict):
        raise Refused("agreement: agreement.json does not parse as join writes it")
    for name, digest in lock_sha256.items():
        if agreement_json["inputs"].get(name) != digest:
            raise Refused(f"agreement: agreement.json names another {name} than the key root's")
    fields = agreement_json["fields"]
    if set(fields) != set(_fields(agreement_rows)):
        raise Refused("agreement: agreement.json and agreement.csv hold other fields")
    for field in _fields(agreement_rows):
        entry = fields[field] if isinstance(fields[field], dict) else {}
        comparable, matching, disagreements = _counts(agreement_rows, field)
        if (entry.get("comparable"), entry.get("matching"), entry.get("disagreements")) != \
                (comparable, matching, disagreements):
            raise Refused(f"agreement: agreement.json's counts for {field} differ from agreement.csv's lines")
    checks = verification.get("checks") if isinstance(verification, dict) else None
    if not isinstance(checks, dict) or not checks or not all(v is True for v in checks.values()):
        raise Refused("verification: verification.json's checks are not all true")


def t7(agreement_rows: list[dict], agreement_json: dict, verification: dict, label) -> dict[str, list[dict]]:
    """Item 6: {"t7.csv", "t7_cross.csv", "t7_disagreements.csv", "t7_sample.csv": rows};
    t7_disagreements.csv keeps agreement.csv's own columns after `level` and `decision_date`."""
    lab = label("T7")
    fields = agreement_json["fields"]
    summary, cross = [], []
    for field in _fields(agreement_rows):
        entry = fields[field]
        comparable, matching = entry.get("comparable"), entry.get("matching")
        excluded = entry.get("excluded") or {}
        row = dict(lab)
        row.update(field=field, phase=entry.get("phase"), comparable=comparable, matching=matching,
                   estimate="no estimate" if entry.get("estimate") is None else entry.get("estimate"),
                   percent=D.UNDEFINED if not comparable else Fraction(100 * matching, comparable),
                   excluded="; ".join(f"{reason} ({excluded[reason]})" for reason in sorted(excluded)),
                   disagreements=len(entry.get("disagreements") or []))
        summary.append(row)
        table = entry.get("cross") or {}
        for human in sorted(table):
            for automatic in sorted(table[human]):
                row = dict(lab)
                row.update(field=field, human=human, automatic=automatic, count=table[human][automatic])
                cross.append(row)
    disagreements = []
    for r in agreement_rows:
        if r.get("comparable") == "yes" and r.get("matches") != "yes":
            row = dict(lab)
            row.update(r)
            disagreements.append(row)
    sample = []
    for entry in sorted(verification.get("order") or [], key=lambda e: e.get("position")):
        lines = [r for r in agreement_rows if r.get("item") == entry.get("id")]
        row = dict(lab)
        row.update({f: entry.get(f) for f in ("position", "id", "row", "block", "condition")})
        for field in ("phase", "blind_status", "reviewer"):
            seen: list[str] = []
            for line in lines:
                if line.get(field) not in seen:
                    seen.append(line.get(field))
            row[field] = "; ".join(str(s) for s in seen)
        sample.append(row)
    return {"t7.csv": summary, "t7_cross.csv": cross, "t7_disagreements.csv": disagreements, "t7_sample.csv": sample}
