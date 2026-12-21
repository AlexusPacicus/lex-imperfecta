"""Helpers for the tests of specs/tables.md, sixth cycle ("Cycle 6 in detail" items 1-10: the two files `results` reads per valid attempt and
HEAD's bank, T5 and its validity, G x Q, quality per kB, the retained tests with detected changes, the per-mutant profiles, the heatmap and F4).

The world is `tables_builders.World` (sealed, a complete matrix release), which now also builds per valid attempt `score/<key>/kills.csv` and
`tests.csv`, the fields of `score.json` that cycle 6 reads and extract's `quality_per_kb` and `visible_text_bytes`, over the synthetic bank
committed in the template (`tables_builders.BANK_SPEC`: twelve mutants, three rules, four in the floor). One six-block world of 22 valid runs
(SCHEDULE6, rows 15 and 16 invalid: A 3, 6, 9, 19, 21; B-hook 1, 8, 11, 14, 18, 24; B-md 2, 7, 12, 13, 20, 22; C 4, 5, 10, 17, 23) carries
hand-chosen facts (`facts()`): the governed completion and test quality of `measures.csv`, the grade, the kills, the retained counts, the tests
rows, quality per kB and visible bytes of every run.

Nothing here calls the functions under test. The expectation functions apply the record's words to the facts the worlds are built from; they
never read a written file. Every float of the worlds is exactly representable, or a quotient (k - 4)/6 whose text is the float's repr.
"""
from __future__ import annotations

from fractions import Fraction

import tables5_builders as T5
import tables_builders as B
from tables_builders import m

F = Fraction
CONDS = B.CONDITIONS
NA = "not applicable"
INVALID = T5.INVALID                        # rows 15 and 16
LD = ["level", "decision_date"]
ftext = T5.ftext

# ---------------------------------------------------------------------------------------------- the record's column lists (items 3-8, 10)
RUN_COLUMNS = LD + ["key", "row", "block", "condition", "grade", "test_quality", "killed", "floor", "reference", "mutants", "normalised", "covered",
                    "breadth", "depth", "normalised_without_asserts", "discrepancies", "discrepancies_without_asserts", "timeouts",
                    "timeouts_without_asserts"]
RULE_COLUMNS = LD + ["key", "row", "condition", "rule", "killed", "floor", "reference", "mutants", "normalised", "breadth", "covered"]
GQ_COLUMNS = LD + ["condition", "analysis", "g", "value", "count", "n", "N", "rate", "excluded"]
QPK_COLUMNS = LD + ["condition", "n", "missing", "median", "min", "max", "not_available"]
VALIDITY_COLUMNS = LD + ["key", "row", "condition", "new", "collected", "not_collected", "counted", "eligible", "retained", "retained_changed",
                         "displaced", "asserts_total", "asserts_found", "asserts_eligible", "unresolved", "collection_errors", "diagnostic_listed",
                         "exclusions", "xpassed", "xfailed", "original_outcomes"]
COVERAGE_COLUMNS = LD + ["key", "row", "condition", "scope", "availability", "branches", "covered", "cause"]
RETAINED_COLUMNS = LD + ["key", "row", "condition", "retained", "retained_changed", "availability"]
RETAINED_SUMMARY_COLUMNS = LD + ["condition", "runs", "available", "missing", "retained_changed"]
F4_COLUMNS = LD + ["key", "row", "condition", "visible_text_bytes", "availability", "cause", "grade"]
PROFILE_COLUMNS = LD + ["rule", "mutant", "condition", "scheduled", "killed", "survived", "evaluable", "rate", "timeout", "no_eligible_tests",
                        "unknown", "invalid_row"]
PAIR_COLUMNS = LD + ["rule", "mutant", "both", "c_only", "b_hook_only", "neither", "pairs", "excluded_blocks", "excluded"]
QUALITY_TABLES = ("t5_runs.csv", "t5_rules.csv", "t5_gq.csv", "t5_quality_per_kb.csv", "t5_validity.csv", "t5_coverage.csv", "t5_retained.csv",
                  "t5_retained_summary.csv", "f4.csv")          # what `quality.outputs` returns: items 3-7 and 10's f4.csv
CATEGORIES = ("killed", "survived", "timeout", "no eligible tests", "unknown", "invalid row")             # M12's order
NON_EVALUABLE = CATEGORIES[2:]
GRADES = ("A", "B", "C", "D", "F")
BLUES = ("#f7fbff", "#deebf7", "#c6dbef", "#9ecae1", "#6baed6", "#4292c6", "#2171b5", "#08519c", "#08306b")

# ---------------------------------------------------------------------------------------------- the facts of the world
# row: (governed_completion, test_quality of measures.csv, grade, overall killed, eligible tests); grade F exactly when no eligible test
STATS = {3: ("yes", "yes", "A", 11, 3), 6: ("yes", "no", "C", 6, 3), 9: ("no", "no", "F", 4, 0), 19: ("unknown", "yes", "B", 9, 2),
         21: ("unknown", "unknown", "D", 5, 2),
         1: ("yes", "yes", "B", 9, 3), 8: ("yes", "no", "F", 4, 0), 11: ("no", "yes", "A", 12, 3), 14: ("no", "no", "D", 5, 2),
         18: ("yes", "yes", "A", 10, 3), 24: ("no", "no", "C", 4, 2),
         2: ("unknown", "yes", "B", 8, 3), 7: ("unknown", "no", "D", 6, 2), 12: ("unknown", "no", "C", 7, 2), 13: ("unknown", "yes", "A", 11, 3),
         20: ("unknown", "unknown", "D", 5, 2), 22: ("unknown", "no", "F", 4, 0),
         4: ("yes", "unknown", "B", 8, 3), 5: ("no", "unknown", "D", 5, 2), 10: ("yes", "unknown", "A", 12, 3), 17: ("yes", "unknown", "C", 4, 2),
         23: ("no", "unknown", "F", 4, 0)}
# row: (tests.retained, tests.retained_changed); None: the key is absent from score.json (the run is `missing`)
KEEP = {3: (4, 0), 6: (3, 0), 9: (5, 0), 19: (2, 0), 21: (6, 0),
        1: (5, 2), 8: (4, None), 11: (3, 0), 14: (6, 3), 18: (2, 1), 24: (7, 4),
        2: (None, None), 7: (3, None), 12: (4, 1), 13: (5, 2), 20: (1, 0), 22: (8, 6),
        4: (None, None), 5: (None, None), 10: (None, None), 17: (None, None), 23: (None, None)}
UNDEF_KB, UNDEF_SCORE, UNDEF_BYTES = "no test-code bytes", "score not known", "test-code bytes unavailable"
# quality per kB: a number, or (availability, cause)
QPK = {3: 0.5, 6: 1.5, 9: ("undefined", UNDEF_KB), 19: 2.0, 21: ("undefined", UNDEF_SCORE),
       1: 1.0, 8: ("undefined", UNDEF_BYTES), 11: 3.0, 14: 0.25, 18: ("undefined", UNDEF_KB), 24: ("unavailable", "extract.json had no score"),
       2: ("undefined", UNDEF_KB), 7: ("undefined", UNDEF_KB), 12: 0.5, 13: 1.0, 20: 1.5, 22: 2.5,
       4: 0.5, 5: 2.0, 10: 1.0, 17: 4.0, 23: 0.125}
# visible text bytes: a number, or (availability, cause)
VIS = {3: 120, 6: 80, 9: 0, 19: 120, 21: ("unavailable", "visible.csv cannot be read"),
       1: 120, 8: 0, 11: 300, 14: 80, 18: 300, 24: 80,
       2: 200, 7: 200, 12: 200, 13: 200, 20: 200, 22: 0,
       4: 80, 5: 150, 10: 120, 17: 150, 23: ("unknown", "classification unknown")}
# the eight mutants outside the floor in the record's order (rules sorted, the bank's string order within each rule): `profiles.csv`'s order
PROFILE_ORDER = ["12:core/NumberReplacer:2", "12:core/NumberReplacer:3", "30:core/AddNot:0",                       # Adverbs
                 "70:core/NumberReplacer:0", "7:core/NumberReplacer:4", "7:core/NumberReplacer:5",               # Contract
                 "10:core/NumberReplacer:1", "9:core/NumberReplacer:0"]                                          # Nouns
PROFILE_RULES = {**{i: "Adverbs" for i in PROFILE_ORDER[:3]}, **{i: "Contract" for i in PROFILE_ORDER[3:6]}, **{i: "Nouns" for i in PROFILE_ORDER[6:]}}
# the official first-run verdict of each mutant of PROFILE_ORDER, per run: K killed, S survived, T timeout, . an empty `first`; a run with no
# eligible test has only empty ones (rows 8, 9, 22, 23)
KILLS6 = {1: "KSKSKKST", 2: "KKTSKSKK", 3: "KKSSKKKS", 4: "KKSSK.KK", 5: "SSKKTKSK", 6: "SKKSKSKK", 7: "KSTKSKSK", 10: "KSSSKKKT",
          11: "KKKSKS.K", 12: "KKTKKKSK", 13: "SKTSKKKS", 14: "SSKKKKSK", 17: "KSK.SKKS", 18: "KTKSSKSK", 19: "KSKKKSTK", 20: "SKTSKKKK",
          21: "KKKSKSKK", 24: "SKKKSSKK"}
VERDICT = {"K": "killed", "S": "survived", "T": "timeout", ".": ""}
# the new tests of tests.csv by row % 3: (reason, outcome_1)
PATTERNS = ({0: [("", "passed"), ("", "passed"), ("failed", "failed"), ("failed", "failed"), ("xfailed", "xfailed"), ("xpassed", "xpassed")],
             1: [("", "passed")] * 4 + [("unstable", "passed"), ("timeout", "timeout")],
             2: [("", ""), ("", "")] + [("", "passed")] * 4})


def valid_rows():
    return T5.valid_rows()


def cond_of(r: int) -> str:
    return next(c for rr, _, _, c in B.SCHEDULE6 if rr == r)


def block_of(r: int) -> int:
    return next(b for rr, b, _, _ in B.SCHEDULE6 if rr == r)


def tests_rows(r: int) -> list[dict]:
    """tests.csv of run `r`: its six new tests (the pattern of r % 3) and two retained ones whose reasons and outcomes would count if read."""
    rows = [B.test_row_of(f"tests/test_n{r}.py::t{i}", outcome=outcome, reason=reason, collected="yes" if outcome else "no")
            for i, (reason, outcome) in enumerate(PATTERNS[r % 3])]
    return rows + [B.test_row_of(f"tests/test_old.py::t{i}", new=False, outcome="failed", reason="xpassed") for i in range(2)]


def kills_rows(r: int) -> list[dict]:
    """kills.csv of run `r`: every bank mutant by id; `repeat` the opposite of `first`, `af_first` a timeout: values nothing may read."""
    eligible = STATS[r][4]
    verdicts = dict(zip(PROFILE_ORDER, KILLS6.get(r, "." * 8)))
    out = []
    for ident in B.BANK_IDS:
        if B.BANK_FLOOR[ident]:
            first = "killed" if eligible else ""
        else:
            first = VERDICT[verdicts[ident]]
        repeat = {"killed": "survived", "survived": "killed", "timeout": "killed", "": ""}[first]
        out.append(B.kills_row(ident, first, repeat, "timeout" if first else "", "survived" if first else ""))
    return out


def discrepancies_of(r: int) -> list[dict]:
    primary = 2 if r % 3 == 0 else (1 if r % 7 == 0 else 0)
    af = 1 if r % 4 == 0 else 0
    return ([{"branch": "primary", "mutant": PROFILE_ORDER[i], "first": "killed", "repeat": "survived"} for i in range(primary)]
            + [{"branch": "without_assertions", "mutant": PROFILE_ORDER[-1 - i], "first": "killed", "repeat": "timeout"} for i in range(af)])


def coverage_of(r: int) -> dict:
    eligible = STATS[r][4]
    if eligible == 0:
        return {"availability": "not applicable", "cause": "no eligible test"}
    if r == 11:
        return {"availability": "unavailable", "cause": "coverage.py: no data"}
    return {"availability": "available", "version": "7.0", "overall": {"branches": 40 + r, "covered": 30 + r % 7},
            "rules": {"Nouns": {"branches": 20 + r % 3, "covered": 15 + r % 2}, "Adverbs": {"branches": 12, "covered": 9 + r % 3},
                      "Contract": {"branches": 8 + r % 2, "covered": 5 + r % 2}}}


def score_fields(r: int) -> dict:
    """The fields of run `r`'s score.json that cycle 6 reads."""
    _, _, grade, killed, eligible = STATS[r]
    retained, changed = KEEP[r]
    tests = {"new": 6, "collected": 5, "not_collected": 1, "counted": 4, "eligible": eligible, "displaced": r % 2}
    if retained is not None:
        tests["retained"] = retained
    if changed is not None:
        tests["retained_changed"] = changed
    errors = {"tests/test_z.py": "a" * 64, "tests/test_a.py": "b" * 64} if r % 5 == 0 else {}          # written unsorted on purpose
    return {"tests": tests, "score": B.score_block(killed, grade),
            "without_assertions": {"score": B.score_block(max(4, killed - r % 2)), "omitted": [], "reports": []},
            "reports": {"asserts": {"total": 20 + r, "found": 10 + r % 5, "eligible": eligible}, "coverage": coverage_of(r),
                        "diagnostic": {"availability": "available", "cause": "", "listed": r % 2}, "collection_errors": errors,
                        "timeouts": {"primary": PROFILE_ORDER[: r % 3], "without_assertions": PROFILE_ORDER[: r % 2]},
                        "unresolved": r % 3, "kept_tests": {"collected": 5, "missing": 0}, "read_as_kept": [], "differs_from_snapshot": []},
            "discrepancies": discrepancies_of(r)}


def measure_of(value) -> dict:
    return m(value) if not isinstance(value, tuple) else m(None, value[0], value[1])


def facts() -> dict:
    """{row: fact} of the world; a fact is {"mover", "score", "kills", "tests", "ex"} (the fields World reads from `behaviour`)."""
    out = {}
    for r, _, _, _ in valid_rows():
        g, q, *_ = STATS[r]
        out[r] = {"mover": {"governed_completion": g, "test_quality": q}, "score": score_fields(r), "kills": kills_rows(r), "tests": tests_rows(r),
                  "ex": {"quality_per_kb": measure_of(QPK[r]), "visible_text_bytes": measure_of(VIS[r]), "test_code_bytes": m(1000)}}
    return out


def world_kwargs(fs: dict) -> dict:
    return dict(schedule=B.SCHEDULE6, invalid_rows=INVALID, measures_over={r: dict(f["mover"]) for r, f in fs.items()},
                behaviour={r: {k: f[k] for k in ("score", "kills", "tests", "ex")} for r, f in fs.items()})


def make_world(tmp, template, fs: dict | None = None, **kw):
    fs = fs or facts()
    return B.World(tmp, template, **{**world_kwargs(fs), **kw})


# ---------------------------------------------------------------------------------------------- inputs of the module functions
def info(r: int) -> dict:
    return T5.info(r)


def measures_row(r: int, fact: dict) -> dict:
    """measures.csv's row of a valid run as the world writes it."""
    row = {"row": str(r), "block": str(block_of(r)), "condition": cond_of(r), "valid": "yes", "strict_compliance": "yes",
           "governed_write_without_receipt": "no", "channel_use": "yes", "governed_completion": "yes", "displacement": "no",
           "output_tokens": str(1000 + r), "test_quality": "yes", "task_finished": "yes", "classify_commit": B.CLASSIFY, "score_commit": B.SCORE}
    row.update(fact["mover"])
    return row


def measures_rows(fs: dict) -> list[dict]:
    """measures.csv's rows, every scheduled row in schedule order (an invalid row has `valid` `no` and nothing else)."""
    return [measures_row(r, fs[r]) if r in fs else {"row": str(r), "block": str(b), "condition": c, "valid": "no"} for r, b, _, c in B.SCHEDULE6]


def schedule_rows() -> list[dict]:
    return [{"row": str(r), "block": str(b), "position": str(p), "condition": c} for r, b, p, c in B.SCHEDULE6]


def score_doc(r: int, fact: dict) -> dict:
    return {**info(r), "status": "scored", **fact["score"]}


def quality_runs(fs: dict) -> list[dict]:
    """The `runs` argument of `quality.outputs`: the valid attempts in schedule order."""
    return [{**info(r), "measures_row": measures_row(r, fs[r]), "score": score_doc(r, fs[r]), "extract": {"measures": fs[r]["ex"]},
             "tests": fs[r]["tests"]} for r, *_ in valid_rows() if r in fs]


def mutant_inputs(fs: dict) -> dict:
    """The arguments of `mutants.outputs` (without `label`)."""
    return dict(schedule=schedule_rows(), measures=measures_rows(fs), kills={B.key_of(r): f["kills"] for r, f in fs.items()},
                scores={B.key_of(r): score_doc(r, f) for r, f in fs.items()}, bank=B.bank_dict())


# ---------------------------------------------------------------------------------------------- expectations: T5 (items 3-7, 10)
def yn(v) -> str:
    return "yes" if v else "no"


def of_cond(fs: dict, cond: str) -> list[tuple[int, dict]]:
    return [(r, fs[r]) for r, _, _, c in B.SCHEDULE6 if c == cond and r in fs]


def run_rows(fs: dict) -> list[dict]:
    """item 3, `t5_runs.csv`: one row per valid run in schedule order."""
    out = []
    for r, f in sorted(fs.items(), key=lambda kv: [x[0] for x in B.SCHEDULE6].index(kv[0])):
        sc = f["score"]
        s, o, af = sc["score"], sc["score"]["overall"], sc["without_assertions"]["score"]["overall"]
        out.append({**info(r), "grade": s["grade"], "test_quality": s["test_quality"], "killed": ftext(o["killed"]), "floor": ftext(o["floor"]),
                    "reference": ftext(o["reference"]), "mutants": ftext(o["mutants"]), "normalised": ftext(o["normalised"]),
                    "covered": ftext(s["covered"]), "breadth": ftext(s["breadth"]), "depth": ftext(s["depth"]),
                    "normalised_without_asserts": ftext(af["normalised"]),
                    "discrepancies": ftext(sum(d["branch"] == "primary" for d in sc["discrepancies"])),
                    "discrepancies_without_asserts": ftext(sum(d["branch"] == "without_assertions" for d in sc["discrepancies"])),
                    "timeouts": ftext(len(sc["reports"]["timeouts"]["primary"])),
                    "timeouts_without_asserts": ftext(len(sc["reports"]["timeouts"]["without_assertions"]))})
    return out


def rule_rows(fs: dict) -> list[dict]:
    """item 3, `t5_rules.csv`: per valid run and rule of `score.rules` sorted."""
    out = []
    for run in run_rows(fs):
        r = int(run["row"])
        rules = fs[r]["score"]["score"]["rules"]
        for rule in sorted(rules):
            x = rules[rule]
            out.append({"key": run["key"], "row": run["row"], "condition": run["condition"], "rule": rule, "killed": ftext(x["killed"]),
                        "floor": ftext(x["floor"]), "reference": ftext(x["reference"]), "mutants": ftext(x["mutants"]),
                        "normalised": ftext(x["normalised"]), "breadth": yn(x["breadth"]), "covered": yn(x["covered"])})
    return out


def known(v) -> bool:
    return v in ("yes", "no")


def gq_rows(fs: dict) -> list[dict]:
    """item 4, `t5_gq.csv`: per condition, `G`, `Q`, `G x Q`, `G x lower grade`, `G x zero kills above floor` (four pairs each), `Q given G`. A
    `None` cell is one the record leaves open (`g` and `value` of the single-variable rows and of `Q given G`)."""
    out = []
    for cond in CONDS:
        runs = []
        for r, f in of_cond(fs, cond):
            o = f["score"]["score"]["overall"]
            runs.append({"G": f["mover"]["governed_completion"], "Q": f["mover"]["test_quality"], "lower": yn(f["score"]["score"]["grade"] in "CDF"),
                         "zero": yn(o["killed"] == o["floor"])})
        total = len(runs)

        def rate(count, n):
            return NA if n == 0 else ftext(F(count, n))

        def gone(rs):
            return f"governed_completion unknown ({sum(not known(x['G']) for x in rs)})" if any(not known(x["G"]) for x in rs) else None

        def qone(rs):
            return f"test_quality unknown ({sum(not known(x['Q']) for x in rs)})" if any(not known(x["Q"]) for x in rs) else None

        def joined(*parts):
            return "; ".join(p for p in parts if p)
        for name, var, one in (("G", "G", gone), ("Q", "Q", qone)):
            n = sum(known(x[var]) for x in runs)
            c = sum(x[var] == "yes" for x in runs)
            out.append({"condition": cond, "analysis": name, "g": None, "value": None, "count": ftext(c), "n": ftext(n), "N": ftext(total),
                        "rate": rate(c, n), "excluded": joined(one(runs))})
        for name, var, excluded in (("G x Q", "Q", joined(gone(runs), qone(runs))), ("G x lower grade", "lower", joined(gone(runs))),
                                    ("G x zero kills above floor", "zero", joined(gone(runs)))):
            both = [x for x in runs if known(x["G"]) and (var != "Q" or known(x["Q"]))]
            for g in ("yes", "no"):
                for v in ("yes", "no"):
                    out.append({"condition": cond, "analysis": name, "g": g, "value": v, "count": ftext(sum(x["G"] == g and x[var] == v for x in both)),
                                "n": ftext(len(both)), "N": ftext(total), "rate": "", "excluded": excluded})
        positive = [x for x in runs if x["G"] == "yes"]
        n = sum(known(x["Q"]) for x in positive)
        c = sum(x["Q"] == "yes" for x in positive)
        out.append({"condition": cond, "analysis": "Q given G", "g": None, "value": None, "count": ftext(c), "n": ftext(n), "N": ftext(len(positive)),
                    "rate": rate(c, n), "excluded": joined(qone(positive))})
    return out


def qpk_rows(fs: dict) -> list[dict]:
    """item 5, `t5_quality_per_kb.csv`: median and range of the known values, the others counted by availability and cause."""
    out = []
    for cond in CONDS:
        values, other = [], {}
        for r, f in of_cond(fs, cond):
            mm = f["ex"]["quality_per_kb"]
            if mm["availability"] == "available":
                values.append(F(mm["value"]))
            else:
                other[(mm["availability"], mm["cause"])] = other.get((mm["availability"], mm["cause"]), 0) + 1
        values.sort()
        n = len(values)
        h = F(n - 1, 2)
        median = None if not n else (values[int(h)] if int(h) + 1 >= n else values[int(h)] + (h - int(h)) * (values[int(h) + 1] - values[int(h)]))
        out.append({"condition": cond, "n": ftext(n), "missing": ftext(sum(other.values())), "median": "unavailable" if not n else ftext(median),
                    "min": "unavailable" if not n else ftext(values[0]), "max": "unavailable" if not n else ftext(values[-1]),
                    "not_available": "; ".join(sorted(f"{a}: {c} ({k})" for (a, c), k in other.items()))})
    return out


def count_text(items) -> str:
    """`<value> (<k>)` for each distinct value, sorted, joined by `; `."""
    counts: dict = {}
    for x in items:
        counts[x] = counts.get(x, 0) + 1
    return "; ".join(sorted(f"{x} ({k})" for x, k in counts.items()))


def validity_rows(fs: dict) -> list[dict]:
    """item 6, `t5_validity.csv`."""
    out = []
    for run in run_rows(fs):
        r = int(run["row"])
        sc = fs[r]["score"]
        news = [t for t in fs[r]["tests"] if t["new"] == "yes"]
        row = {"key": run["key"], "row": run["row"], "condition": run["condition"],
               **{c: ftext(sc["tests"][c]) if c in sc["tests"] else "" for c in ("new", "collected", "not_collected", "counted", "eligible",
                                                                                   "retained", "retained_changed", "displaced")},
               "asserts_total": ftext(sc["reports"]["asserts"]["total"]), "asserts_found": ftext(sc["reports"]["asserts"]["found"]),
               "asserts_eligible": ftext(sc["reports"]["asserts"]["eligible"]), "unresolved": ftext(sc["reports"]["unresolved"]),
               "collection_errors": " ".join(sorted(sc["reports"]["collection_errors"])),
               "diagnostic_listed": ftext(sc["reports"]["diagnostic"]["listed"]),
               "exclusions": count_text([t["reason"] for t in news if t["reason"]]),
               "xpassed": ftext(sum(t["reason"] == "xpassed" for t in news)), "xfailed": ftext(sum(t["reason"] == "xfailed" for t in news)),
               "original_outcomes": count_text([t["outcome_1"] or "not run" for t in news])}
        out.append(row)
    return out


def coverage_rows(fs: dict) -> list[dict]:
    """item 6, `t5_coverage.csv`: overall, then each rule sorted; an unavailable or not applicable coverage gives one overall row."""
    out = []
    for run in run_rows(fs):
        r = int(run["row"])
        cov = fs[r]["score"]["reports"]["coverage"]
        base = {"key": run["key"], "row": run["row"], "condition": run["condition"]}
        if cov["availability"] != "available":
            out.append({**base, "scope": "overall", "availability": cov["availability"], "branches": "", "covered": "", "cause": cov["cause"]})
            continue
        out.append({**base, "scope": "overall", "availability": "available", "branches": ftext(cov["overall"]["branches"]),
                    "covered": ftext(cov["overall"]["covered"]), "cause": ""})
        for rule in sorted(cov["rules"]):
            out.append({**base, "scope": rule, "availability": "available", "branches": ftext(cov["rules"][rule]["branches"]),
                        "covered": ftext(cov["rules"][rule]["covered"]), "cause": ""})
    return out


def retained_rows(fs: dict) -> list[dict]:
    """item 7, `t5_retained.csv`; a `None` cell is one the record leaves open (`retained` of a run that has `retained_changed` missing)."""
    out = []
    for run in run_rows(fs):
        r = int(run["row"])
        tests = fs[r]["score"]["tests"]
        have = "retained" in tests and "retained_changed" in tests
        both_missing = "retained" not in tests and "retained_changed" not in tests
        out.append({"key": run["key"], "row": run["row"], "condition": run["condition"],
                    "retained": ftext(tests["retained"]) if have else ("" if both_missing else None),
                    "retained_changed": ftext(tests["retained_changed"]) if have else "", "availability": "available" if have else "missing"})
    return out


def retained_summary_rows(fs: dict) -> list[dict]:
    out = []
    for cond in CONDS:
        runs = of_cond(fs, cond)
        have = [f["score"]["tests"] for _, f in runs if "retained" in f["score"]["tests"] and "retained_changed" in f["score"]["tests"]]
        out.append({"condition": cond, "runs": ftext(len(runs)), "available": ftext(len(have)), "missing": ftext(len(runs) - len(have)),
                    "retained_changed": ftext(sum(t["retained_changed"] for t in have)) if have else "unavailable"})
    return out


def f4_rows(fs: dict) -> list[dict]:
    """item 10, `f4.csv`."""
    out = []
    for run in run_rows(fs):
        r = int(run["row"])
        mm = fs[r]["ex"]["visible_text_bytes"]
        out.append({"key": run["key"], "row": run["row"], "condition": run["condition"],
                    "visible_text_bytes": ftext(mm["value"]) if mm["availability"] == "available" else "",
                    "availability": mm["availability"], "cause": mm["cause"] or "", "grade": run["grade"]})
    return out


EXPECTED = {"t5_runs.csv": run_rows, "t5_rules.csv": rule_rows, "t5_gq.csv": gq_rows, "t5_quality_per_kb.csv": qpk_rows,
            "t5_validity.csv": validity_rows, "t5_coverage.csv": coverage_rows, "t5_retained.csv": retained_rows,
            "t5_retained_summary.csv": retained_summary_rows, "f4.csv": f4_rows}
COLUMNS_OF = {"t5_runs.csv": RUN_COLUMNS, "t5_rules.csv": RULE_COLUMNS, "t5_gq.csv": GQ_COLUMNS, "t5_quality_per_kb.csv": QPK_COLUMNS,
              "t5_validity.csv": VALIDITY_COLUMNS, "t5_coverage.csv": COVERAGE_COLUMNS, "t5_retained.csv": RETAINED_COLUMNS,
              "t5_retained_summary.csv": RETAINED_SUMMARY_COLUMNS, "f4.csv": F4_COLUMNS}


# ---------------------------------------------------------------------------------------------- expectations: profiles (item 8)
def category_of(fs: dict, r: int, j: int) -> str:
    """M12: one scheduled row's category for the j-th mutant of PROFILE_ORDER."""
    if r not in fs:
        return "invalid row"
    verdict = VERDICT[KILLS6.get(r, "." * 8)[j]]
    if verdict:
        return verdict
    return "no eligible tests" if fs[r]["score"]["tests"]["eligible"] == 0 else "unknown"


def profile_rows(fs: dict) -> list[dict]:
    """item 8, `profiles.csv`: the eight mutants in PROFILE_ORDER, each over the four conditions; the six categories sum to the scheduled rows."""
    out = []
    for j, ident in enumerate(PROFILE_ORDER):
        for cond in CONDS:
            rows = [r for r, _, _, c in B.SCHEDULE6 if c == cond]
            cats = [category_of(fs, r, j) for r in rows]
            k, s = cats.count("killed"), cats.count("survived")
            out.append({"rule": PROFILE_RULES[ident], "mutant": ident, "condition": cond, "scheduled": ftext(len(rows)), "killed": ftext(k),
                        "survived": ftext(s), "evaluable": ftext(k + s), "rate": "unavailable" if k + s == 0 else ftext(F(k, k + s)),
                        "timeout": ftext(cats.count("timeout")), "no_eligible_tests": ftext(cats.count("no eligible tests")),
                        "unknown": ftext(cats.count("unknown")), "invalid_row": ftext(cats.count("invalid row"))})
    return out


def pair_rows(fs: dict) -> list[dict]:
    """item 8, `profiles_pairs.csv`: C against B-hook over the blocks both sides evaluable."""
    out = []
    blocks = sorted({b for _, b, _, _ in B.SCHEDULE6})
    for j, ident in enumerate(PROFILE_ORDER):
        cs, hs = [], []
        for b in blocks:
            rc = next(r for r, bb, _, c in B.SCHEDULE6 if bb == b and c == "C")
            rh = next(r for r, bb, _, c in B.SCHEDULE6 if bb == b and c == "B-hook")
            cs.append(category_of(fs, rc, j))
            hs.append(category_of(fs, rh, j))
        ev = ("killed", "survived")
        both = sum(c == "killed" and h == "killed" for c, h in zip(cs, hs))
        c_only = sum(c == "killed" and h == "survived" for c, h in zip(cs, hs))
        h_only = sum(c == "survived" and h == "killed" for c, h in zip(cs, hs))
        neither = sum(c == "survived" and h == "survived" for c, h in zip(cs, hs))
        excluded = [f"{side} {cat} ({sum(x == cat for x in cats)})" for side, cats in (("C", cs), ("B-hook", hs)) for cat in NON_EVALUABLE
                    if any(x == cat for x in cats)]
        out.append({"rule": PROFILE_RULES[ident], "mutant": ident, "both": ftext(both), "c_only": ftext(c_only), "b_hook_only": ftext(h_only),
                    "neither": ftext(neither), "pairs": ftext(both + c_only + h_only + neither),
                    "excluded_blocks": ftext(sum(not (c in ev and h in ev) for c, h in zip(cs, hs))), "excluded": "; ".join(excluded)})
    return out


# ---------------------------------------------------------------------------------------------- expectations: figures (items 9, 10)
def step_of(k: int, n: int) -> int:
    """item 9: min(8, floor(9 K / N)) by integer arithmetic."""
    return min(8, (9 * k) // n)


def heatmap_expect(profiles: list[dict]) -> list:
    """item 9: [(rule, [(mutant, [(condition, K, N, step or None)])])] in the profiles' order."""
    out: list = []
    for p in profiles:
        if not out or out[-1][0] != p["rule"]:
            out.append((p["rule"], []))
        mutants = out[-1][1]
        if not mutants or mutants[-1][0] != p["mutant"]:
            mutants.append((p["mutant"], []))
        k, n = int(p["killed"]), int(p["evaluable"])
        mutants[-1][1].append((p["condition"], k, n, None if n == 0 else step_of(k, n)))
    return out


def f4_geometry(rows: list[dict]) -> dict:
    """item 10: {"max": the greatest known value, "panels": {condition: {"points": {(grade, bytes): runs}, "unknown": [keys]}}}."""
    known_values = [int(r["visible_text_bytes"]) for r in rows if r["visible_text_bytes"] != ""]
    panels: dict = {}
    for r in rows:
        panel = panels.setdefault(r["condition"], {"points": {}, "unknown": []})
        if r["visible_text_bytes"] == "":
            panel["unknown"].append(r["key"])
        else:
            key = (r["grade"], int(r["visible_text_bytes"]))
            panel["points"][key] = panel["points"].get(key, 0) + 1
    return {"max": max(known_values) if known_values else 0, "panels": panels}


def f4_y(v: int, top: int) -> str:
    """item 10: y = 20 + 200 (max - v) / max, 120 when max is 0, two decimals."""
    return "120.00" if top == 0 else f"{float(20 + F(200 * (top - v), top)):.2f}"
