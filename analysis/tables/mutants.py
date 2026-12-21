"""specs/tables.md R16, M12 and "Cycle 6 in detail" items 1 and 8: the per-mutant profiles."""
from __future__ import annotations

import csv
import io
from fractions import Fraction

from tables import Refused, describe

LD = ("level", "decision_date")
PROFILE_COLUMNS = LD + ("rule", "mutant", "condition", "scheduled", "killed", "survived", "evaluable", "rate",
                        "timeout", "no_eligible_tests", "unknown", "invalid_row")                    # item 8
PAIR_COLUMNS = LD + ("rule", "mutant", "both", "c_only", "b_hook_only", "neither", "pairs", "excluded_blocks",
                     "excluded")                                                                   # item 8
CATEGORIES = ("killed", "survived", "timeout", "no eligible tests", "unknown", "invalid row")      # M12's six
KILLS_COLUMNS = ("mutant", "rule", "floor", "first", "repeat", "af_first", "af_repeat")          # score's, frozen
CONDITIONS = ("A", "B-hook", "B-md", "C")                                    # the frozen CONDITIONS
FIELD = {"killed": "killed", "survived": "survived", "timeout": "timeout", "no eligible tests": "no_eligible_tests",
         "unknown": "unknown", "invalid row": "invalid_row"}


def check_kills(kills: bytes, bank: dict) -> list[dict]:
    """Item 1: one attempt's `kills.csv` parsed and checked against the bank ({"ids", "rule",
    "floor"}, as `score._read_bank` returns it); raises Refused ("kills.csv"); returns its rows."""
    try:
        reader = csv.DictReader(io.StringIO(kills.decode("utf-8"), newline=""))
        header = tuple(reader.fieldnames or ())
        rows = list(reader)
    except (UnicodeDecodeError, csv.Error) as exc:
        raise Refused(f"kills.csv does not parse ({exc})")
    if header != KILLS_COLUMNS:
        raise Refused("kills.csv: its header is not KILLS_COLUMNS")
    names = [r.get("mutant") for r in rows]
    if sorted(names) != sorted(bank["ids"]) or len(set(names)) != len(names):
        raise Refused("kills.csv: its mutants are not the bank's, each once")
    for r in rows:
        i = r["mutant"]
        if r.get("rule") != bank["rule"][i] or r.get("floor") != ("yes" if bank["floor"][i] else "no"):
            raise Refused(f"kills.csv: {i}'s rule or floor differs from the bank's")
    return rows


def _category(row: dict, measures_row: dict, kills: dict, scores: dict, mutant: str) -> str:
    key = row.get("key")
    if measures_row.get("valid") != "yes" or key is None or key not in kills:
        return "invalid row"
    first = kills[key].get(mutant, "")
    if first in ("killed", "survived", "timeout"):
        return first
    eligible = (scores[key].get("tests") or {}).get("eligible")
    return "no eligible tests" if eligible == 0 else "unknown"


def outputs(schedule: list[dict], measures: list[dict], kills: dict, scores: dict, bank: dict,
            label) -> dict[str, list[dict]]:
    """Item 8: {"profiles.csv": rows, "profiles_pairs.csv": rows}. schedule: protocol/schedule.csv's
    rows; measures: measures.csv's rows; kills: {key: checked rows}; scores: {key: score.json};
    bank: as `check_kills`'s. A scheduled row's valid attempt is the one whose score.json names
    that row."""
    by_row = {m.get("row"): m for m in measures}
    key_of = {str(s.get("row")): key for key, s in scores.items() if isinstance(s, dict)}
    schedule = [{**row, "key": key_of.get(str(row["row"]))} for row in schedule]
    first = {key: {r["mutant"]: r.get("first", "") for r in rows} for key, rows in kills.items()}
    mutants = [i for i in bank["ids"] if not bank["floor"][i]]
    ordered = [i for rule in sorted({bank["rule"][i] for i in mutants}) for i in mutants if bank["rule"][i] == rule]
    profiles, pairs = [], []
    for mutant in ordered:
        rule = bank["rule"][mutant]
        cats = {}
        for row in schedule:
            cats[(row["condition"], row["block"])] = _category(row, by_row.get(row["row"], {}), first, scores, mutant)
        for condition in CONDITIONS:
            mine = [c for (cond, _), c in cats.items() if cond == condition]
            n = {c: mine.count(c) for c in CATEGORIES}
            k, s = n["killed"], n["survived"]
            profiles.append({**label("mutant_profiles"), "rule": rule, "mutant": mutant, "condition": condition,
                             "scheduled": str(len(mine)), "killed": str(k), "survived": str(s),
                             "evaluable": str(k + s),
                             "rate": describe.UNAVAILABLE if k + s == 0 else describe.text(Fraction(k, k + s)),
                             **{FIELD[c]: str(n[c]) for c in CATEGORIES[2:]}})
        counts = {"both": 0, "c_only": 0, "b_hook_only": 0, "neither": 0}
        excluded, blocks = {"C": {}, "B-hook": {}}, 0
        for block in sorted({b for (_, b) in cats}, key=int):
            c, h = cats.get(("C", block)), cats.get(("B-hook", block))
            ok = {"killed", "survived"}
            if c in ok and h in ok:
                counts[{(True, True): "both", (True, False): "c_only", (False, True): "b_hook_only",
                        (False, False): "neither"}[(c == "killed", h == "killed")]] += 1
                continue
            blocks += 1
            for side, cat in (("C", c), ("B-hook", h)):
                if cat not in ok and cat is not None:
                    excluded[side][cat] = excluded[side].get(cat, 0) + 1
        reasons = [f"{side} {cat} ({excluded[side][cat]})" for side in ("C", "B-hook") for cat in CATEGORIES
                   if cat in excluded[side]]
        pairs.append({**label("mutant_profiles"), "rule": rule, "mutant": mutant,
                      **{k: str(v) for k, v in counts.items()}, "pairs": str(sum(counts.values())),
                      "excluded_blocks": str(blocks), "excluded": "; ".join(reasons)})
    return {"profiles.csv": profiles, "profiles_pairs.csv": pairs}
