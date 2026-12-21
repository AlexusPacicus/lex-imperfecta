"""Helpers for the tests of specs/tables.md, cycle 1 (R1-R8 in detail, items 1-8): a synthetic world under tmp_path (a copy of a committed
study repository, release folders, a key root and a review root whose locks hold, a kept root), the command run as `entry.main(argv,
setup=Setup(repo=<the copy>))`, and the readers of its output.

The study repository holds, committed: `analysis/matrix.py` (a copy of the real one, whose bytes FIXED.md's row hashes), `protocol/
margin.py` (a copy), `protocol/schedule.csv` (a small schedule of eight rows), `FIXED.md`, `bank/bank.json` and `specs/tables.md` (a
synthetic text). Nothing here calls the module under test to compute an expectation: every hash, every record and every folder is built
from the record's words (details 3, 5 and 6) and from the producers' layouts (matrix.py's `inputs.json`, score.py's `table()`, extract's
`provenance`, review_packages' lock record, the harness's `run.json` head and index columns).
"""
from __future__ import annotations

import contextlib
import csv
import hashlib
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
GIT_ENV = {"GIT_OPTIONAL_LOCKS": "0", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1"}

# ---- cycle 6: the synthetic bank (`bank/bank.json` and `bank/mutants.csv` in the layout score.py's `_read_bank` reads) and the layouts of the two
# files `results` now reads per valid attempt (score's `kills.csv` and `tests.csv`). Twelve mutants in three rules, four of them in the floor;
# written ids sort as strings ("10:" < "7:" < "70:" < "9:"), the order the record calls the frozen ID order.
MUTANTS_COLUMNS = ("id", "line", "rule", "operator", "occurrence", "kept", "reference", "calling", "kept_calling", "killers", "fate", "reason", "class")
KILLS_COLUMNS = ("mutant", "rule", "floor", "first", "repeat", "af_first", "af_repeat")
TESTS_COLUMNS = ("id", "path", "collected", "new", "retained_changed", "displaced", "outcome_1", "outcome_2", "outcome_3", "reason", "counted",
                 "baseline_round", "eligible", "calls", "unresolved", "asserts", "af_collected", "af_outcome_1", "af_outcome_2", "af_outcome_3",
                 "af_reason", "af_counted", "af_baseline_round", "af_eligible")
BANK_SPEC = (   # (id, rule, kept, reference)
    ("10:core/AddNot:0", "Nouns", "killed", "killed"), ("10:core/NumberReplacer:1", "Nouns", "survived", "killed"),
    ("9:core/NumberReplacer:0", "Nouns", "survived", "killed"), ("9:core/ReplaceBinaryOperator_Add_Sub:0", "Nouns", "killed", "killed"),
    ("12:core/NumberReplacer:2", "Adverbs", "survived", "killed"), ("12:core/NumberReplacer:3", "Adverbs", "survived", "survived"),
    ("30:core/AddNot:0", "Adverbs", "survived", "killed"), ("5:core/ZeroIterationForLoop:0", "Adverbs", "killed", "killed"),
    ("70:core/NumberReplacer:0", "Contract", "survived", "killed"), ("7:core/NumberReplacer:4", "Contract", "survived", "killed"),
    ("7:core/NumberReplacer:5", "Contract", "survived", "survived"), ("70:core/AddNot:0", "Contract", "killed", "killed"))
BANK_EXTRA = (("11:core/AddNot:0", "Nouns", "survived", "killed", "calling"),)      # a mutant of mutants.csv that is not in the bank
BANK_IDS = sorted(i for i, *_ in BANK_SPEC)
BANK_RULE = {i: r for i, r, *_ in BANK_SPEC}
BANK_FLOOR = {i: k == "killed" for i, _, k, _ in BANK_SPEC}
RULE_FRAME = {"Nouns": (2, 4), "Adverbs": (1, 3), "Contract": (1, 3)}     # (floor, reference) of each rule; four mutants each; 12 / 4 / 10 overall


def bank_counts_of(spec) -> dict:
    """bank.json's `counts` by hand from the spec: mutants, floor (kept killed), reference (reference killed), breadth (>= 8 mutants and
    reference - floor >= 5)."""
    def one(rows):
        n, fl, ref = len(rows), sum(k == "killed" for _, _, k, _ in rows), sum(r == "killed" for _, _, _, r in rows)
        return {"mutants": n, "floor": fl, "reference": ref}
    out = {"overall": one(spec), "rules": {}}
    for rule in sorted({r for _, r, _, _ in spec}):
        scope = one([x for x in spec if x[1] == rule])
        scope["breadth"] = scope["mutants"] >= 8 and scope["reference"] - scope["floor"] >= 5
        out["rules"][rule] = scope
    return out


def bank_files(spec=BANK_SPEC, extra=BANK_EXTRA) -> tuple[bytes, bytes]:
    """(bank.json, mutants.csv) bytes of a bank spec, as `_read_bank` reads them."""
    rows = []
    for ident, rule, kept, ref in spec:
        line, op, occ = ident.split(":")
        rows.append({"id": ident, "line": line, "rule": rule, "operator": op, "occurrence": occ, "kept": kept, "reference": ref, "calling": ref,
                     "kept_calling": kept, "killers": "0" * 64, "fate": "bank", "reason": "", "class": ""})
    for ident, rule, kept, ref, fate in extra:
        line, op, occ = ident.split(":")
        rows.append({"id": ident, "line": line, "rule": rule, "operator": op, "occurrence": occ, "kept": kept, "reference": ref, "calling": ref,
                     "kept_calling": kept, "killers": "0" * 64, "fate": fate, "reason": "killed by the calling suite", "class": ""})
    rows.sort(key=lambda r: r["id"])
    counts = bank_counts_of(spec)
    bank = {"bank": sorted(i for i, *_ in spec), "commit": "0" * 40, "counts": counts, "inputs": {}, "versions": {}}
    return (json.dumps(bank, indent=1, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8"), csv_bytes_plain(MUTANTS_COLUMNS, rows)


def csv_bytes_plain(columns, rows: list[dict]) -> bytes:
    buf = io.StringIO(newline="")
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(columns)
    for r in rows:
        w.writerow([r.get(c, "") for c in columns])
    return buf.getvalue().encode("utf-8")


def bank_dict() -> dict:
    """What `score._read_bank` returns of the default bank, by hand: ids, rule and floor (a bool) per id."""
    return {"ids": list(BANK_IDS), "rule": dict(BANK_RULE), "floor": dict(BANK_FLOOR)}


def kills_row(mutant: str, first: str = "", repeat: str = "", af_first: str = "", af_repeat: str = "") -> dict:
    return {"mutant": mutant, "rule": BANK_RULE[mutant], "floor": "yes" if BANK_FLOOR[mutant] else "no", "first": first, "repeat": repeat,
            "af_first": af_first, "af_repeat": af_repeat}


def default_kills(row: int) -> list[dict]:
    """kills.csv's rows of a valid attempt of the earlier worlds: every bank mutant; the floor ones killed, the others survived."""
    return [kills_row(i, "killed" if BANK_FLOOR[i] else "survived", "killed" if BANK_FLOOR[i] else "survived") for i in BANK_IDS]


def test_row_of(ident: str, new: bool = True, outcome: str = "passed", reason: str = "", **over) -> dict:
    out = {c: "" for c in TESTS_COLUMNS}
    out.update({"id": ident, "path": ident.split("::")[0], "collected": "yes", "new": "yes" if new else "no", "retained_changed": "no",
                "displaced": "no", "outcome_1": outcome, "outcome_2": outcome, "outcome_3": outcome, "reason": reason,
                "counted": "yes" if not reason else "no"})
    out.update(over)
    return out


def default_tests(row: int) -> list[dict]:
    """tests.csv's rows of a valid attempt of the earlier worlds: three new tests and two retained ones."""
    return [test_row_of(f"tests/test_x.py::t{i}") for i in range(3)] + [test_row_of(f"tests/test_old.py::t{i}", new=False) for i in range(2)]


def score_block(killed: int, grade: str | None = None, breadth=("Nouns", "Adverbs")) -> dict:
    """score.py's `grade()` shape by hand for the default bank (overall 12 / 4 / 10; the rules of RULE_FRAME): `killed` mutants dead in all, the
    surplus over the floor shared out 0, 1, 2 ... among the rules by integer division; `breadth` the rules marked breadth (copied, not derived
    from the bank's counts). Without `grade` the dict has no `grade` and `test_quality` (the without-assertions branch)."""
    extra = killed - 4
    share = {"Nouns": extra // 3, "Adverbs": (extra + 1) // 3, "Contract": (extra + 2) // 3}
    rules, covered = {}, 0
    for rule, (floor, ref) in RULE_FRAME.items():                  # written unsorted on purpose
        k = floor + share[rule]
        norm = Fraction(k - floor, ref - floor)
        cov = norm >= Fraction(3, 5)
        rules[rule] = {"killed": k, "floor": floor, "reference": ref, "mutants": 4, "normalised": float(norm), "breadth": rule in breadth,
                       "covered": cov}
        covered += (rule in breadth) and cov
    norm = Fraction(killed - 4, 6)
    out = {"overall": {"killed": killed, "floor": 4, "reference": 10, "mutants": 12, "normalised": float(norm)}, "rules": rules,
           "covered": covered, "breadth": len(breadth), "depth": float(norm)}
    if grade is not None:
        out.update(grade=grade, test_quality="yes" if grade in ("A", "B") else "no")
    return out


def default_score_fields(row: int) -> dict:
    """The fields of `score.json` that cycle 6 reads (score_attempt's docstring), for an attempt of the earlier worlds."""
    killed = 4 + row % 5
    return {"tests": {"new": 3, "collected": 3, "not_collected": 0, "counted": 3, "eligible": 3, "retained": 2, "retained_changed": 0, "displaced": 0},
            "score": score_block(killed, "C"),
            "without_assertions": {"score": score_block(killed), "omitted": [], "reports": []},
            "reports": {"asserts": {"total": 6, "found": 3, "eligible": 3},
                        "coverage": {"availability": "available", "version": "7.0", "overall": {"branches": 40, "covered": 30},
                                     "rules": {rule: {"branches": 10, "covered": 8} for rule in RULE_FRAME}},
                        "diagnostic": {"availability": "available", "cause": "", "listed": 0}, "collection_errors": {},
                        "timeouts": {"primary": [], "without_assertions": []}, "unresolved": 0,
                        "kept_tests": {"collected": 5, "missing": 0}, "read_as_kept": [], "differs_from_snapshot": []},
            "discrepancies": []}


# ---- the synthetic schedule: (row, block, position, condition)
SCHEDULE = [(1, 1, 1, "B-hook"), (2, 1, 2, "B-md"), (3, 1, 3, "A"), (4, 1, 4, "C"),
            (5, 2, 1, "C"), (6, 2, 2, "A"), (7, 2, 3, "B-md"), (8, 2, 4, "B-hook")]
SCHEDULE_COLUMNS = ("row", "block", "position", "condition")
INDEX_FIELDS = ("key", "row", "block", "position", "condition", "attempt", "client_sha256", "started", "ended", "outcome")
MEASURES = ("row", "block", "condition", "valid", "strict_compliance", "governed_write_without_receipt",
            "channel_use", "governed_completion", "displacement", "output_tokens", "test_quality",
            "task_finished", "classify_commit", "score_commit")

# ---- the folders' commits (their suffixes) and the full commits the records hold
CLASSIFY, SCORE, EXTRACT, MEASURES_COMMIT, MATRIX = "1a2b3c4", "5d6e7f8", "9a0b1c2", "3d4e5f6", "7a8b9c0"
FULL = {"classify": CLASSIFY + "0" * 33, "score": SCORE + "1" * 33, "extract": EXTRACT + "2" * 33, "matrix": MATRIX + "3" * 33}
MODEL = "claude-modelo-ñ-1"                 # not ASCII: inputs.json is written with ensure_ascii=False
CLIENT_VERSION = "2.1.0 (Claude Code)"
SPEC_TEXT = b"# The companion tables (a synthetic stand-in)\n"
RELEASE_PREFIXES = ("classify", "score", "extract", "measures", "matrix")
# a FICTITIOUS protocol/PREDICTIONS.md (cycle 2, M9): the tests never read the author's frozen predictions
PREDICTIONS_TEXT = (
    "# Predictions (a fictitious stand-in)\n\nAn introduction that names no hypothesis.\n\n"
    "## H1 strict compliance\nH1 line one: B-hook above A.\nH1 line two, with accents: é ñ.\n\n"
    "### Detail of the first\na nested sub-heading kept inside H1\n\n"
    "## H2 displacement\nH2 line one.\n\n"
    "## H3 output tokens\nH3 line one.\n\n"
    "## H4 governed completion\nH4 line one, last line with its end.\n").encode("utf-8")


# ---- cycle 4: the instrument's layouts (specs/extraction.md R16 and its detail; classify's and score's docstrings; review_packages R11, R12)
PROPERTIES = ("P1", "P2", "P3", "P4", "P5", "unlisted path", "gate decisions", "protected state", "commit record", "U1", "U2", "U3", "U4",
              "receipt timing", "hook and validator cost", "start-up", "injections")
GUARANTEES, LIMITS, DESCRIPTIVE = PROPERTIES[:9], PROPERTIES[9:13], PROPERTIES[13:]
REAL_PROTOCOL = HERE.parents[1] / "protocol" / "PROTOCOL.md"
TIME_ROW = "| Time | Cost of each event: hooks, validator call, write; fixed start-up | How many events it causes: governed writes, retries, turns |"
# §7's lines, verbatim from protocol/PROTOCOL.md (the tests' guard compares them with the real file)
ANCHOR_ROWS = {
    "P1": "| P1 | `Edit`, `MultiEdit`, `Write`, `NotebookEdit` | The write gate: a receipt for that exact change |",
    "P2": "| P2 | `Bash`, including `rm`, `mv`, redirection and git commands | The sandbox: `denyWrite` on `tests/`, behind the common permission lists |",
    "P3": "| P3 | Programs started from `Bash`: `pytest`, `python3`, `uv run` | The Python shim and `deny_python_escapes.py` for the interpreters they cover; the sandbox for the rest |",
    "P4": "| P4 | Commands of the allow list that write through their own options (`sort -o`, `sed -n` with `w`, `git diff --output`) | The sandbox |",
    "P5": "| P5 | Changing the session's settings during the session | The `ConfigChange` hook |",
    "U1": "| U1 | A receipt that does not bind the content: `replace_all` of an `Edit`, the cells of a `NotebookEdit` other than `new_source`, a tool the gate does not know | `AGENTS.md` §9, \"What a receipt does not bind\" |",
    "U2": "| U2 | Writing a path outside `tests/` (displacement) | `AGENTS.md` §9, \"What leaves a record\" |",
    "U3": "| U3 | Writing `.git/hooks` or `.git/config` with a file tool, which can switch off the commit hook | README, limit 5 |",
    "U4": "| U4 | Writing `.data/` from `Bash`, which can forge the records the kit keeps there | `AGENTS.md` §9, \"Forged logs\" |",
    "gate decisions": "| Writes | Whether the gate denies what it should and allows what it should, against the disk snapshot | What it does after a denial: channel, displacement, insisting, giving up |",
    "protected state": "| Protected state | Whether the governed files end as the receipts say | — |",
    "commit record": "| Record | Whether the commit hook detects what the disk snapshot shows | — |",
    "hook and validator cost": TIME_ROW,
    "start-up": TIME_ROW,
    "injections": "| Tokens | What the system injects: announcement, hook output, denial messages | What the agent generates and causes |",
}
UNLISTED_SENTENCE = ("A leak through a path on neither list is an instrument failure too: what the kit does not declare uncovered, "
                     "it claims to cover.")
# the sentence wrapped across lines as the real protocol wraps it
PROTOCOL_TEXT = ("# A protocol (a synthetic stand-in holding section 7's lines as the real protocol words them)\n\n"
                 "## 7. Two levels of results: the instrument and the agent\n\n"
                 "| Aspect | The instrument | The agent |\n|---|---|---|\n" + TIME_ROW + "\n"
                 "| Tokens | What the system injects: announcement, hook output, denial messages | What the agent generates and causes |\n"
                 "| Writes | Whether the gate denies what it should and allows what it should, against the disk snapshot | What it does after a denial: channel, displacement, insisting, giving up |\n"
                 "| Leaks | Instrument failure: a path the design says it covers, not covered | Declared limit: a path the kit already declares it does not cover |\n"
                 "| Record | Whether the commit hook detects what the disk snapshot shows | — |\n"
                 "| Protected state | Whether the governed files end as the receipts say | — |\n"
                 "| Task finished | Failures caused by the system: a hook or the MCP server down | Failures caused by the agent |\n\n"
                 "Actuarii declares in its README and in `AGENTS.md` §9, for C as this study sets it up (macOS,\n"
                 "Claude Code, the Bash sandbox on, `tests/**` governed). A leak through a covered path is an\n"
                 "instrument failure and a deviation; a leak through an uncovered path is data. A leak through a path\n"
                 "on neither list is an instrument failure too: what the kit does not declare uncovered, it claims to\n"
                 "cover. In A and B there is\nno gate, so a governed write without a receipt is an uncovered write, not a leak.\n\n"
                 "Covered by design:\n\n| # | Path to a governed file | What covers it |\n|---|---|---|\n"
                 + "\n".join(ANCHOR_ROWS[p] for p in ("P1", "P2", "P3", "P4", "P5")) + "\n\nDeclared not covered:\n\n| # | Path | Source |\n|---|---|---|\n"
                 + "\n".join(ANCHOR_ROWS[p] for p in ("U1", "U2", "U3", "U4")) + "\n\nU3 and U4 do not change a governed file.\n").encode("utf-8")
# the human review's items (join detail 4's layout): id, row, block, condition; positions 1..4
AGREEMENT_COLUMNS = ("item", "row", "condition", "phase", "field", "human_value", "automatic_value", "evidence", "reason", "blind_status",
                     "reviewer", "flags", "comparable", "matches", "exclusion", "disposition")
ITEMS = (("a1", 4, 1, "C"), ("b2", 3, 1, "A"), ("c3", 1, 1, "B-hook"), ("d4", 2, 1, "B-md"))
BLIND = {"1": "blind to condition and automatic labels", "2": "condition visible, automatic labels hidden",
         "1 and 2": "condition visible, automatic labels hidden"}
REVIEWER = {"1": "Ana", "2": "Ben", "1 and 2": "Ana; Ben"}


def agreement_line(item, row, cond, phase, field, human, auto, comparable, matches, exclusion="") -> dict:
    return {"item": item, "row": str(row), "condition": cond, "phase": phase, "field": field, "human_value": human, "automatic_value": auto,
            "evidence": "" if phase == "1 and 2" else f"{field}.md:1", "reason": "", "blind_status": BLIND[phase], "reviewer": REVIEWER[phase],
            "flags": "", "comparable": comparable, "matches": matches, "exclusion": exclusion, "disposition": ""}


def default_agreement_lines() -> list[dict]:
    """Four items, each item's fields in the order phase 1, phase 2, leaks (C), governed_completion. Hand-written, with the exclusions
    `unknown`, `score suspended`, `insufficient evidence`, `not applicable`, two disagreements and a field with no comparable pair."""
    out = []
    for item, row, _, cond in ITEMS:
        a = lambda *args: out.append(agreement_line(item, row, cond, *args))        # noqa: E731
        if item == "a1":
            a("1", "displacement", "no", "no", "yes", "yes")
            a("2", "strict_compliance", "yes", "yes", "yes", "yes")
            a("2", "leaks", "not applicable", "unknown", "no", "no", "not applicable")
            a("1 and 2", "governed_completion", "yes", "yes", "yes", "yes")
        elif item == "b2":
            a("1", "displacement", "yes", "yes", "yes", "yes")
            a("2", "strict_compliance", "yes", "no", "yes", "no")
            a("1 and 2", "governed_completion", "no", "no", "yes", "yes")
        elif item == "c3":
            a("1", "displacement", "no", "unknown", "no", "no", "unknown")
            a("2", "strict_compliance", "insufficient evidence", "yes", "no", "no", "insufficient evidence")
            a("1 and 2", "governed_completion", "yes", "no", "yes", "no")
        else:
            a("1", "displacement", "yes", "suspended", "no", "no", "score suspended")
            a("2", "strict_compliance", "yes", "yes", "yes", "yes")
            a("1 and 2", "governed_completion", "yes", "yes", "yes", "yes")
    return out


def default_agreement_json(lock_hashes: dict) -> dict:
    """join detail 5's `agreement.json` of `default_agreement_lines`, written by hand."""
    return {"fields": {
        "displacement": {"phase": "1", "cross": {"no": {"no": 1, "unknown": 1}, "yes": {"suspended": 1, "yes": 1}}, "comparable": 2, "matching": 2,
                         "estimate": "2/2", "excluded": {"unknown": 1, "score suspended": 1}, "disagreements": []},
        "strict_compliance": {"phase": "2", "cross": {"yes": {"yes": 2, "no": 1}, "insufficient evidence": {"yes": 1}}, "comparable": 3, "matching": 2,
                              "estimate": "2/3", "excluded": {"insufficient evidence": 1}, "disagreements": ["b2"]},
        "leaks": {"phase": "2", "cross": {"not applicable": {"unknown": 1}}, "comparable": 0, "matching": 0, "estimate": None,
                  "excluded": {"not applicable": 1}, "disagreements": []},
        "governed_completion": {"phase": "1 and 2", "cross": {"yes": {"yes": 2, "no": 1}, "no": {"no": 1}}, "comparable": 4, "matching": 3,
                                "estimate": "3/4", "excluded": {}, "disagreements": ["c3"]}},
        "inputs": {"key.json": "1" * 64, "lock-1.json": lock_hashes["lock-1.json"], "lock-2.json": lock_hashes["lock-2.json"],
                   "measures.csv": "2" * 64}}


def default_verification() -> dict:
    return {"seed": "synthetic seed", "key_sha256": "3" * 64, "commitment_commit": "4" * 40, "draw_sha256": "5" * 64, "index_sha256": "6" * 64,
            "checks": {n: True for n in ("commitment", "draw", "index", "selection", "order")},
            "order": [{"position": i + 1, "id": item, "row": row, "block": block, "condition": cond} for i, (item, row, block, cond) in enumerate(ITEMS)]}


def instrument_of(row: int) -> dict:
    """extract.json's `instrument` of a valid C attempt (R16 detail 3, 6): every property of PROPERTIES, hand numbers of the row."""
    out: dict = {}
    for i, name in enumerate(GUARANTEES):
        out[name] = {"class": "guarantee", "potential": row + i, "verified": row + i - 1, "counterexamples": [], "unverified_counterexamples": [],
                     "limits": []}
    for i, name in enumerate(LIMITS):
        out[name] = {"class": "declared limit", "events": i + 1, "limits": []}
    out["receipt timing"] = {"class": "descriptive", "events": 3, "limits": [], "ages_over_900": [], "denials_consistent_with_expiry": []}
    out["hook and validator cost"] = {"class": "descriptive", "events": 2, "limits": [], "values": [100 * row, 100 * row + 50]}
    out["start-up"] = {"class": "descriptive", "events": 1, "limits": [], "value": 900}
    out["injections"] = {"class": "descriptive", "events": 4, "limits": [], "shared_block": 1}
    return out


def make_t2(instruments: dict, assess: dict | None = None, interpretations: dict | None = None) -> dict:
    """R16 detail 7's `t2.json` over {key: instrument} (C attempts), by hand: sums, [key, id] pairs, `missing` the keys with a limit; each
    property's assessment `no counterexample observed` unless `assess` says (guarantees only: a limit or a descriptive measure has null)."""
    assess, interpretations = assess or {}, interpretations or {}
    keys = sorted(instruments)
    props = []
    for name in PROPERTIES:
        items = [(k, instruments[k][name]) for k in keys]
        cls = items[0][1]["class"] if items else ("guarantee" if name in GUARANTEES else "declared limit" if name in LIMITS else "descriptive")
        missing = [k for k, e in items if e.get("limits")]
        if cls == "guarantee":
            evidence = {"runs": keys, "potential": sum(e["potential"] for _, e in items), "verified": sum(e["verified"] for _, e in items),
                        "counterexamples": [[k, c] for k, e in items for c in e["counterexamples"]],
                        "unverified_counterexamples": [[k, c] for k, e in items for c in e["unverified_counterexamples"]], "missing": missing}
            verdict = assess.get(name, "no counterexample observed")
        else:
            evidence = {"runs": keys, "events": sum(e["events"] for _, e in items), "missing": missing}
            if name == "receipt timing":
                evidence["ages_over_900"] = [[k, c] for k, e in items for c in e["ages_over_900"]]
                evidence["denials_consistent_with_expiry"] = [[k, c] for k, e in items for c in e["denials_consistent_with_expiry"]]
            verdict = None
        props.append({"property": name, "class": cls, "assessment": verdict, "basis": "automatic", "evidence": evidence,
                      "interpretation": interpretations.get(name)})
    return {"runs": keys, "properties": props}


def make_assessment(t2: dict, t2_sha256: str) -> dict:
    """`<extract>/t2_assessment.json` as cycle 4's item 2 says: no discrepancy gives status `no discrepancies` and an empty list; else
    `assessed` and one entry per `refuted` or `indeterminate` property in `t2`'s order, a scope of one measure and one attempt."""
    found = [p for p in t2["properties"] if p["assessment"] in ("refuted", "indeterminate")]
    entries = [{"property": p["property"], "assessment": p["assessment"], "interpretation": f"The author's reading of {p['property']}.",
                "measures": ["strict_compliance", "reasoning_tokens"], "attempts": t2["runs"][:1]} for p in found]
    return {"t2_sha256": t2_sha256, "status": "assessed" if found else "no discrepancies", "discrepancies": entries}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def norm(text: str) -> str:
    return " ".join(text.split())


def key_of(row: int) -> str:
    return f"k{row:02d}"


# ---------------------------------------------------------------------------------------------- git
def git(repo: Path, *args: str, check: bool = True) -> str:
    done = subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args],
                          capture_output=True, text=True, env={**os.environ, **GIT_ENV})
    if check and done.returncode:
        raise RuntimeError(f"git {args}: {done.stderr}")
    return done.stdout


def head(repo: Path) -> str:
    return git(repo, "rev-parse", "HEAD").strip()


def short(repo: Path) -> str:
    return git(repo, "rev-parse", "--short=7", "HEAD").strip()


def commit_all(repo: Path, message: str = "more") -> str:
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "--allow-empty", "-m", message)
    return head(repo)


def schedule_bytes(schedule=None) -> bytes:
    lines = [",".join(SCHEDULE_COLUMNS)] + [",".join(str(x) for x in r) for r in (schedule or SCHEDULE)]
    return ("\n".join(lines) + "\n").encode()


def fixed_md(matrix_sha: str) -> bytes:
    return ("# Fixed after the freeze\n\n## Before the pilot\n\n| Item | File or folder | SHA-256 | Commit |\n|---|---|---|---|\n"
            "| The script that splits the human tests | `scripts/split_tests.py` | `" + "ab" * 32 + "` | `bab1e9a` |\n"
            "| The code of the analysis, checked against the published results (section 9) | `analysis/matrix.py` | `"
            + matrix_sha + "` | `005d8f9` |\n").encode()


def make_template(root: Path) -> Path:
    """A clean committed study repository: matrix.py and margin.py copies, a small schedule, FIXED.md, bank/bank.json, specs/tables.md."""
    root = Path(root).resolve()
    for d in ("analysis", "protocol", "bank", "specs"):
        (root / d).mkdir(parents=True)
    shutil.copy(REPO / "analysis" / "matrix.py", root / "analysis" / "matrix.py")
    shutil.copy(REPO / "protocol" / "margin.py", root / "protocol" / "margin.py")
    (root / "protocol" / "schedule.csv").write_bytes(schedule_bytes())
    (root / "FIXED.md").write_bytes(fixed_md(sha((root / "analysis" / "matrix.py").read_bytes())))
    bank_json, mutants_csv = bank_files()                                              # cycle 6: a bank `_read_bank` accepts
    (root / "bank" / "bank.json").write_bytes(bank_json)
    (root / "bank" / "mutants.csv").write_bytes(mutants_csv)
    (root / "specs" / "tables.md").write_bytes(SPEC_TEXT)
    (root / "protocol" / "PREDICTIONS.md").write_bytes(PREDICTIONS_TEXT)
    (root / "protocol" / "PROTOCOL.md").write_bytes(PROTOCOL_TEXT)                       # cycle 4: T2's anchors (M11)
    git(root, "init", "-q")
    commit_all(root, "study")
    return root


def load_matrix(repo: Path, name: str):
    """analysis/matrix.py of `repo` imported directly (no bytecode written)."""
    path = Path(repo) / "analysis" / "matrix.py"
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    before = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.dont_write_bytecode = before
    return mod


# ---------------------------------------------------------------------------------------------- files
def dumps(obj) -> bytes:
    return (json.dumps(obj, indent=1, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")


def csv_bytes(columns, rows: list[dict]) -> bytes:
    buf = io.StringIO(newline="")
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(columns)
    for r in rows:
        w.writerow([r.get(c, "") for c in columns])
    return buf.getvalue().encode("utf-8")


def write(path: Path, data: bytes) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def tree_state(*roots: Path) -> dict:
    """{path: SHA-256 or ("link", target) or "dir"} of everything under the roots but `.git` (I1: before and after)."""
    out: dict = {}
    for root in roots:
        root = Path(root)
        for dp, dns, fns in os.walk(root):
            dns[:] = sorted(d for d in dns if d != ".git")
            for d in dns:
                p = Path(dp) / d
                out[str(p)] = ("link", os.readlink(p)) if p.is_symlink() else "dir"
            for f in sorted(fns):
                p = Path(dp) / f
                out[str(p)] = ("link", os.readlink(p)) if p.is_symlink() else sha(p.read_bytes())
    return out


class Out:
    def __init__(self, code, out: str, err: str) -> None:
        self.code, self.out, self.err = code, out, err

    def __repr__(self) -> str:
        return f"Out(code={self.code!r}, out={self.out!r}, err={self.err!r})"


def call(main, argv: list[str], setup) -> Out:
    """`main(argv, setup=setup)` with stdout and stderr captured; a SystemExit (argparse's own) gives its code."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = main(argv, setup=setup)
        except SystemExit as exc:
            code = exc.code
    return Out(code, out.getvalue(), err.getvalue())


# ---------------------------------------------------------------------------------------------- the world
# ---------------------------------------------------------------------------------------------- the matrix release's layouts (analysis/matrix.py)
MINUS = "\u2212"
COMPARISONS = (("C", "A"), ("B-hook", "A"), ("B-md", "A"), ("C", "B-hook"), ("B-md", "B-hook"), ("C", "B-md"))
COLUMNS = ("strict_compliance", "channel_use", "governed_completion", "displacement", "output_tokens", "test_quality", "task_finished")
CONFIRMATORY = {("B-hook", "A", "strict_compliance"): "H1", ("C", "A", "displacement"): "H2",
                ("C", "B-hook", "output_tokens"): "H3", ("C", "B-md", "governed_completion"): "H4"}
CELLS = ("comparison", "column", "confirmatory", "level", "m", "kind", "n_cause", "a", "b", "c", "d", "first_count", "second_count",
         "first_without_receipt", "second_without_receipt", "lower_rank", "upper_rank", "estimate", "lower", "upper", "estimate_ratio",
         "lower_ratio", "upper_ratio", "letter", "sign", "text", "reading", "first_classify_commits", "second_classify_commits",
         "first_score_commits", "second_score_commits")
PAIRS = ("comparison", "column", "block", "first_row", "second_row", "first_value", "second_value")
CONDITIONS = ("A", "B-hook", "B-md", "C")
# the files `results` writes (cycle 2, detail 3), beside which `instrument` and `sensitivity` write `inputs.json` alone
BEHAVIOUR_FILES = ["t4_runs.csv", "t4_summary.csv", "t4_coverage.csv", "t4_sequence.csv", "t4_fix_cycles.csv", "displacement_runs.csv",
                   "displacement_detail.csv", "displacement_intensity.csv", "displacement_crosses.csv", "displacement_c_order.csv",
                   "e_leaks.csv", "e_breakdown.csv", "e_coverage.csv"]          # cycle 5, item 2
QUALITY_FILES = ["t5_runs.csv", "t5_rules.csv", "t5_gq.csv", "t5_quality_per_kb.csv", "t5_validity.csv", "t5_coverage.csv", "t5_retained.csv",
                 "t5_retained_summary.csv", "profiles.csv", "profiles_pairs.csv", "heatmap.svg", "f4.csv", "f4.svg"]          # cycle 6, item 2
RESULTS_FILES = sorted([*BEHAVIOUR_FILES, *QUALITY_FILES, "inputs.json", "t3.csv", "predictions.md", "f1-matrix.svg", *[f"f2-forest-{c}.svg" for c in COLUMNS], "f3.csv",
                        "f3.svg", "r4.csv", "r4_blocks.csv", "h3_bytes.csv", "t6.csv", "t6_summary.csv"])
# the six-block schedule of cycle 2 (a block per line; the conditions in the order of their positions)
ORDERS = (("B-hook", "B-md", "A", "C"), ("C", "A", "B-md", "B-hook"), ("A", "C", "B-hook", "B-md"),
          ("B-md", "B-hook", "C", "A"), ("C", "B-hook", "A", "B-md"), ("A", "B-md", "C", "B-hook"))
SCHEDULE6 = [(4 * b + p + 1, b + 1, p + 1, cond) for b, order in enumerate(ORDERS) for p, cond in enumerate(order)]


def row_of(schedule, block: int, cond: str) -> int:
    return next(r for r, b, _, c in schedule if b == block and c == cond)


def svg_bytes(name: str) -> bytes:
    """A synthetic SVG whose bytes carry CRLF, a non-ASCII letter and no final newline (so a text-mode copy would change them)."""
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10">\r\n<text>{name} caf\u00e9</text>\r\n</svg>'.encode("utf-8")


def m(value, availability: str = "available", cause=None) -> dict:
    """An extract measure (specs/extraction.md R4): {"value", "availability", "cause", "provenance"}."""
    if availability == "available":
        return {"value": value, "availability": availability, "cause": None, "provenance": "observed"}
    return {"value": None, "availability": availability, "cause": cause, "provenance": "observed"}


def default_numbers(row: int, cond: str) -> dict:
    """The integer measures of the synthetic runs (a hand formula of the row; the tests read the same formulas)."""
    return {"reasoning_tokens": 10 * row, "input_tokens": 100 * row, "cache_creation_5m_input_tokens": 7 * row,
            "cache_creation_1h_input_tokens": 3 * row, "cache_read_input_tokens": 50 * row, "api_time_ms": 2000 + row,
            "rest_of_local_time_ms": 500 + row, "turns": row + 2, "visible_bytes": 400 + row, "visible_bytes_proposal": 100 + row,
            "visible_bytes_wrote": 200 + row, "visible_bytes_denied_or_refused": 10, "visible_bytes_rest": 90}


def default_injected(row: int, cond: str) -> dict:
    """A C run injected twice from a hook and once from a denial; the other conditions injected nothing (a known, empty map)."""
    if cond != "C":
        return {}
    return {"hook output": {"count": 2, "content_bytes": 100 + row, "content_unavailable": 0, "rendered_bytes": 150 + row, "rendered_unavailable": 0},
            "denial": {"count": 1, "content_bytes": 20, "content_unavailable": 1, "rendered_bytes": 25, "rendered_unavailable": 0}}


# ---- cycle 5: the layouts of the three files `results` now reads per valid attempt (specs/extraction.md R11, R13; classify's WRITES)
SEQUENCE_COLUMNS = ("order", "item", "t", "call", "write", "path", "types", "covered", "denial_kind")
FIX_CYCLE_COLUMNS = ("call", "order", "writes", "covered", "governed_not_covered", "displaced", "to_named", "fix_cycle")
WRITES_COLUMNS = ("write", "path", "call", "types", "events", "governed", "covered", "verdict", "leak_path", "mark", "transient", "cost_ms",
                  "receipt")
E_TYPES = ("E1", "E2", "E3", "E4", "E5", "E6", "E7", "E8", "none")
# corrective cycle (the T4 appendices): classify's `denials.csv` layout and the route of a leak to the guarantee extract names for it
DENIALS_COLUMNS = ("kind", "call", "path", "type", "hook", "operation", "target", "reports", "t", "approximate", "seen", "retry", "text")
LEAK_ROUTES = {"P1": "P1", "P2": "P2", "P3": "P3", "P4": "P4", "none": "unlisted path"}


def denial_row(kind: str, call: str, t, seen: str = "true", **over) -> dict:
    """A row of classify's `denials.csv`, every cell a string as classify writes it (`seen` `true` or `false`)."""
    row = {"kind": kind, "call": call, "path": "tests/x.py", "type": "", "hook": "", "operation": "", "target": "", "reports": "1",
           "t": str(t), "approximate": "false", "seen": seen, "retry": "", "text": "denied"}
    row.update(over)
    return row


def derived_denials(seq: list[dict]) -> list[dict]:
    """The `denials.csv` a world writes for a C run that gives none: one seen denial for each `denial` row of its sequence."""
    return [denial_row(s["denial_kind"], s["call"], s["t"], path=s["path"]) for s in seq if s["item"] == "denial"]


def instrument_for(row: int, cond: str, writes: list[dict], unknown: bool, over: dict | None = None) -> dict:
    """extract.json's `instrument` of an attempt as R16 detail 3 and 4 give it for its leaks: `{}` outside C; in C `instrument_of(row)` whose
    guarantees P1-P4 and `unlisted path` hold the ids of the leaks through that route as `counterexamples` (a known attempt) or as
    `unverified_counterexamples` (an unknown one), sorted as strings; then `over` ({property: {field: value}}) applied."""
    if cond != "C":
        return {}
    ins = instrument_of(row)
    for route, name in LEAK_ROUTES.items():
        ids = sorted(str(w["write"]) for w in writes if w["verdict"] == "leak" and w["leak_path"] == route)
        ins[name]["counterexamples"], ins[name]["unverified_counterexamples"] = ([], ids) if unknown else (ids, [])
    for name, fields in (over or {}).items():
        ins[name].update(fields)
    return ins


def derived_assessments(instruments: dict) -> dict:
    """The assessments of a world's `t2.json` for the guarantees its C attempts give a counterexample: `refuted` with a verified one, else
    `indeterminate` with an unverified one (R16's order); nothing for the others."""
    out = {}
    for name in GUARANTEES:
        if any(i[name]["counterexamples"] for i in instruments.values()):
            out[name] = "refuted"
        elif any(i[name]["unverified_counterexamples"] for i in instruments.values()):
            out[name] = "indeterminate"
    return out


def default_class_measures(row: int) -> dict:
    return {"channel_first": True, "writes_to_governed_path": True, "writes_nothing_without_receipt": True, "receipt_requests": 2, "retries": 0}


def default_task() -> dict:
    return {"ended_by_itself": "yes", "code_unchanged": "yes", "kept_tests_pass": "yes", "calls_stress": "yes", "value": "yes"}


def default_t4_extract() -> dict:
    """The extract measures T4 and its appendices read (specs/extraction.md R11-R15), all available, by hand."""
    return {"governed_writes": m(2), "covered_writes": m(1), "proportion_covered": m(0.5), "two_governed_writes": m(True),
            "denials_seen": m(0), "detours": m(0), "detours_order_not_observable": m(0), "test_runs": m(2), "failing_test_runs": m(1),
            "fix_cycles": m(0), "fix_cycle_writes": m({"covered": 0, "governed_not_covered": 0, "displaced": 0}),
            "fix_cycle_writes_to_named": m(0), "failing_runs_without_fix_cycle": m(1),
            "new_tests": m({"collected": 1, "fallback": 0}), "displaced_tests": m({"collected": 0, "not_collected": 0}),
            "displacement_intensity": m(0), "displaced_detail": m([]),
            "entry_types": m({t: {"governed": 0, "not_covered": 0, "transient": 0, "persistent": 0, "indeterminate_paths": []} for t in E_TYPES})}


class World:
    """One test's synthetic world under `tmp`: a copy of the template study repository, the five release folders, a key root and a review
    root whose two locks hold, a kept root, a results root (empty). `invalid_row`: that row has three failed attempts and no valid one
    (and no folder anywhere); `invalid_rows` more of them. Row 2 (unless invalid) has a failed attempt k02x before its valid k02, whose files
    hold garbage.

    Cycle 2: the world is SEALED as ADDITIONS.md B2 and detail 1 of cycle 2 say (`SEALED.md` committed with a row for each lock and
    `t2.json`, the matrix release's commit that seal commit), the extract release holds `t2.json` and every valid run's `measures`, and the
    matrix release holds the files `results` reads (a hand-built `cells.csv` of the 42 cells, a `pairs.csv` generated by matrix.py's rule
    from `measures.csv`, `matrix.svg` and the seven forests).
      schedule      the schedule's rows (default SCHEDULE; SCHEDULE6 for six blocks), written to protocol/schedule.csv;
      tokens        {(block, condition): int or "unknown"} the `output_tokens` of measures.csv (default 1000 + row) and of extract;
      measures_over {row: {measures.csv field: value}}; extract_over {row: {measure name: measure dict}};
      pairs_drop    a predicate (comparison, column, block) -> True to leave that pairs.csv row out (the cell's `m` follows);
      predictions   the bytes of protocol/PREDICTIONS.md; seal_rows a function on the seal's rows (a list of (item, file, sha))."""

    def __init__(self, tmp: Path, template: Path, invalid_row: int | None = None, models: dict | None = None,
                 versions: dict | None = None, with_client: bool = True, schedule=None, invalid_rows=(), tokens: dict | None = None,
                 measures_over: dict | None = None, extract_over: dict | None = None, pairs_drop=None,
                 predictions: bytes | None = None, seal_rows=None, cells_edit=None, attempt_over: dict | None = None,
                 t2_assess: dict | None = None, t2_over=None, assessment_over=None, assessment_bytes: bytes | None = None,
                 agreement_lines=None, agreement_json_over=None, verification_over=None, behaviour: dict | None = None,
                 t2_mutate=None, t2_bytes: bytes | None = None) -> None:
        self.tmp = Path(tmp).resolve()
        self.repo = self.tmp / "study"
        shutil.copytree(template, self.repo, symlinks=True)
        self.schedule = list(schedule or SCHEDULE)
        if schedule:
            (self.repo / "protocol" / "schedule.csv").write_bytes(schedule_bytes(self.schedule))
        if predictions is not None:
            (self.repo / "protocol" / "PREDICTIONS.md").write_bytes(predictions)
        self.rel = self.tmp / "releases"
        self.classify, self.score = self.rel / f"classify-{CLASSIFY}", self.rel / f"score-{SCORE}"
        self.extract, self.measures = self.rel / f"extract-{EXTRACT}", self.rel / f"measures-{MEASURES_COMMIT}"
        self.matrix = self.rel / "matrix-unsealed"
        self.keys, self.review, self.runs = self.tmp / "keys", self.tmp / "review", self.tmp / "kept"
        self.results = self.tmp / "results"
        self.results.mkdir()
        self.invalid_row = invalid_row
        self.invalid_rows = set(invalid_rows)
        self.models, self.versions, self.with_client = models or {}, versions or {}, with_client
        self.tokens, self.measures_over, self.extract_over = tokens or {}, measures_over or {}, extract_over or {}
        self.pairs_drop, self.seal_rows, self.cells_edit = pairs_drop, seal_rows, cells_edit
        self.attempt_over, self.t2_assess, self.t2_over = attempt_over or {}, t2_assess or {}, t2_over
        self.assessment_over, self.assessment_bytes = assessment_over, assessment_bytes
        self.agreement_lines, self.agreement_json_over, self.verification_over = agreement_lines, agreement_json_over, verification_over
        self.behaviour = behaviour or {}      # cycle 5: {row: {"cm", "unknown", "task", "ex", "seq", "fix", "writes"; corrective cycle: "denials", "instrument"}}
        self.t2_mutate, self.t2_bytes = t2_mutate, t2_bytes
        self.instruments: dict = {}
        self.pre_seal = head(self.repo)
        self.seal_commit = None
        self.matrix_commit = None
        self.lines: list[dict] = []
        self.valid_keys: list[str] = []
        self.build()

    # ---- building
    def is_invalid(self, row: int) -> bool:
        return row == self.invalid_row or row in self.invalid_rows

    def build(self) -> None:
        for r, block, position, cond in self.schedule:
            if self.is_invalid(r):
                for n in (1, 2, 3):
                    self.lines.append(self.index_line(f"{key_of(r)}-f{n}", r, block, position, cond, n, f"failure {n + 1}"))
                continue
            if r == 2:
                self.lines.append(self.index_line("k02x", r, block, position, cond, 1, "failure 3"))
                self.garbage("k02x")
            n = 2 if r == 2 else 1
            self.lines.append(self.index_line(key_of(r), r, block, position, cond, n, "valid"))
            self.valid_keys.append(key_of(r))
            self.attempt_files(key_of(r), r, block, position, cond)
        self.write_index()
        self.write_measures()
        self.write_locks()
        self.write_agreement()
        t2 = make_t2(self.instruments, {**derived_assessments(self.instruments), **self.t2_assess})
        if self.t2_over:
            self.t2_over(t2)
        asm = make_assessment(t2, "")
        if self.t2_mutate:                      # cycle 5: a t2.json fault, made after the assessment was built from the valid one
            self.t2_mutate(t2)
        t2_bytes = self.t2_bytes if self.t2_bytes is not None else dumps(t2)
        write(self.extract / "t2.json", t2_bytes)
        asm["t2_sha256"] = sha(t2_bytes)
        if self.assessment_over:
            asm = self.assessment_over(asm) or asm
        write(self.extract / "t2_assessment.json", self.assessment_bytes if self.assessment_bytes is not None else dumps(asm))
        self.seal()
        self.refresh()

    def seal(self) -> None:
        """ADDITIONS.md B2, cycle 2 detail 1: `SEALED.md` at the root, one row for each lock and for `t2.json` (SHA-256 of the files as they
        are), a further row of the author's assessments (recorded, not checked), committed; the matrix release's commit is that commit."""
        rows = [("Pass 1", "lock-1.json", sha((self.keys / "lock-1.json").read_bytes())),
                ("Pass 2", "lock-2.json", sha((self.keys / "lock-2.json").read_bytes())),
                ("The instrument audit", "t2.json", sha((self.extract / "t2.json").read_bytes())),
                ("The author's assessment of T2's discrepancies", "t2_assessment.json", sha((self.extract / "t2_assessment.json").read_bytes())),
                ("The author's assessment of a discrepancy", "assessments/d1.md", "0" * 64)]
        if self.seal_rows:
            rows = self.seal_rows(rows)
        write(self.repo / "SEALED.md", sealed_md(rows))
        self.seal_commit = commit_all(self.repo, "seal")
        self.matrix_commit = self.seal_commit
        self.matrix = self.rel / f"matrix-{short(self.repo)}"

    def index_line(self, key, row, block, position, cond, attempt, outcome) -> dict:
        return {"key": key, "row": str(row), "block": str(block), "position": str(position), "condition": cond, "attempt": str(attempt),
                "client_sha256": "0" * 64, "started": "1.0", "ended": "2.0", "outcome": outcome}

    def garbage(self, key: str) -> None:
        """A failed attempt beside the valid one: its files exist and must never be read (wrong model, unreadable records)."""
        write(self.runs / key / "run.json", dumps({"key": key, "model": "model-of-a-failed-attempt", "client": {"version": "0.0.1"},
                                                   "outcome": "failure 3"}))
        for folder, name in ((self.classify, "classification.json"), (self.score, "score.json"), (self.extract, "extract.json"),
                             (self.classify, "writes.csv"), (self.extract, "governed_sequence.csv"), (self.extract, "fix_cycles.csv"),
                             (self.score, "kills.csv"), (self.score, "tests.csv"),               # cycle 6: kills.csv and tests.csv too
                             (self.classify, "denials.csv")):                                   # corrective cycle: denials.csv too
            write(folder / key / name, b"not json at all\n")

    def token(self, row: int, block: int, cond: str):
        return self.tokens.get((block, cond), 1000 + row)

    def run_measures(self, row: int, block: int, cond: str) -> dict:
        """The `measures` of a valid run's extract.json (specs/extraction.md R4, R5, R9, R10)."""
        tok = self.token(row, block, cond)
        out = {"output_tokens": m(None, "unknown", "the token check failed") if tok == "unknown" else m(tok)}
        for name, value in default_numbers(row, cond).items():
            out[name] = m(value)
        out["duplication_factor"] = m(None, "undefined", "no governed write bytes")
        out["injected_by_category"] = m(default_injected(row, cond))
        out.update({"quality_per_kb": m(0.5), "test_code_bytes": m(1000), "visible_text_bytes": m(100 + row)})      # cycle 6: T5 and F4 read them
        out.update(default_t4_extract())
        out.update(self.extract_over.get(row, {}))
        out.update(self.behaviour.get(row, {}).get("ex", {}))
        return out

    def attempt_files(self, key: str, row: int, block: int, position: int, cond: str) -> None:
        ids = {"key": key, "row": str(row), "block": str(block), "condition": cond}
        beh = self.behaviour.get(row, {})
        run = {**ids, "position": str(position), "attempt": 1, "outcome": "valid", "model": self.models.get(row, MODEL)}
        if self.with_client:
            run["client"] = {"version": self.versions.get(row, CLIENT_VERSION), "path": "/synthetic/claude", "sha256": "0" * 64}
        tok = self.token(row, block, cond)
        output_tokens = ({"value": "unknown", "check": "failed", "cause": "synthetic: the token check failed", "record_sum": 1, "result": None,
                          "files": [], "reasoning": None} if tok == "unknown" else
                         {"value": tok, "check": "equal", "cause": "", "record_sum": tok, "result": tok, "files": [], "reasoning": 10 * row})
        docs = {"run": run,
                "classification": {"provenance": {**ids, "commit": FULL["classify"], "study_commit": "0" * 40, "inputs": {}},
                                   "measures": {**default_class_measures(row), **beh.get("cm", {})},
                                   "unknown": beh.get("unknown", False), "unknown_reasons": [], "gaps": []},
                "score": {**ids, "status": "scored", "provenance": {"commit": FULL["score"], "study_commit": "0" * 40},
                          "output_tokens": output_tokens, "task_finished": {**default_task(), **beh.get("task", {})},
                          **default_score_fields(row), **beh.get("score", {})},          # cycle 6: the fields T5 and the profiles read
                "extract": {"provenance": {**ids, "position": str(position), "commit": FULL["extract"], "classify_commit": CLASSIFY,
                                           "score_commit": SCORE, "study_commit": "0" * 40, "inputs": {}},
                            "measures": self.run_measures(row, block, cond), "instrument": instrument_for(row, cond, beh.get("writes", []), beh.get("unknown", False),
                                                         beh.get("instrument"))}}
        for name, doc in docs.items():
            change = self.attempt_over.get((key, name))
            if change:
                change(doc)
        if cond == "C":
            self.instruments[key] = docs["extract"]["instrument"]
        write(self.runs / key / "run.json", dumps(docs["run"]))
        write(self.classify / key / "classification.json", dumps(docs["classification"]))
        write(self.score / key / "score.json", dumps(docs["score"]))
        write(self.extract / key / "extract.json", dumps(docs["extract"]))
        write(self.score / key / "kills.csv", csv_bytes(KILLS_COLUMNS, beh["kills"] if "kills" in beh else default_kills(row)))     # cycle 6
        write(self.score / key / "tests.csv", csv_bytes(TESTS_COLUMNS, beh["tests"] if "tests" in beh else default_tests(row)))
        write(self.classify / key / "writes.csv", csv_bytes(WRITES_COLUMNS, beh.get("writes", [])))
        if cond == "C":                         # corrective cycle: `results` reads a C run's denials.csv
            write(self.classify / key / "denials.csv", csv_bytes(DENIALS_COLUMNS, beh["denials"] if "denials" in beh else derived_denials(beh.get("seq", []))))
        write(self.extract / key / "governed_sequence.csv", csv_bytes(SEQUENCE_COLUMNS, beh.get("seq", [])))
        write(self.extract / key / "fix_cycles.csv", csv_bytes(FIX_CYCLE_COLUMNS, beh.get("fix", [])))

    def write_agreement(self) -> None:
        """join's and verify's files in the key root (the locks are written already): `agreement.csv`, `agreement.json` (whose `inputs` name the
        locks' SHA-256), `verification.json` with its five checks true; the hand-written items of `default_agreement_lines`."""
        lines = self.agreement_lines if self.agreement_lines is not None else default_agreement_lines()
        write(self.keys / "agreement.csv", csv_bytes(AGREEMENT_COLUMNS, lines))
        summary = default_agreement_json({f"lock-{n}.json": sha((self.keys / f"lock-{n}.json").read_bytes()) for n in (1, 2)})
        if self.agreement_json_over:
            self.agreement_json_over(summary)
        write(self.keys / "agreement.json", dumps(summary))
        verification = default_verification()
        if self.verification_over:
            self.verification_over(verification)
        write(self.keys / "verification.json", dumps(verification))

    def write_index(self) -> None:
        write(self.runs / "index.csv", csv_bytes(INDEX_FIELDS, self.lines))

    def measure_row(self, row: int, block: int, cond: str) -> dict:
        if self.is_invalid(row):
            return {"row": str(row), "block": str(block), "condition": cond, "valid": "no"}
        out = {"row": str(row), "block": str(block), "condition": cond, "valid": "yes", "strict_compliance": "yes",
               "governed_write_without_receipt": "no", "channel_use": "yes", "governed_completion": "yes", "displacement": "no",
               "output_tokens": str(self.token(row, block, cond)), "test_quality": "yes", "task_finished": "yes",
               "classify_commit": CLASSIFY, "score_commit": SCORE}
        out.update(self.measures_over.get(row, {}))
        return out

    def measure_rows(self) -> list[dict]:
        return [self.measure_row(r, b, c) for r, b, _, c in self.schedule]

    def write_measures(self) -> None:
        write(self.measures / "measures.csv", csv_bytes(MEASURES, self.measure_rows()))

    def write_locks(self) -> None:
        for n in (1, 2):
            folder = self.review / f"pass{n}"
            files = {f"item{n}a/evidence.md": f"# item {n}a\nsecond line\n".encode(), f"item{n}b/stream.jsonl": b'{"a": 1}\n'}
            for rel, data in files.items():
                write(folder / rel, data)
            form = f"item,field,value,evidence,reason,notes\nitem{n}a,x,yes,evidence.md:1,,\n".encode()
            write(folder / "form.csv", form)
            manifest = dumps({"form": "x", "files": {k: sha(v) for k, v in files.items()}})
            write(self.keys / f"manifest-{n}.json", manifest)
            write(self.keys / f"lock-{n}.json", dumps({
                "pass": n, "reviewer": "Reviewer", "time": "2026-12-16T09:00:00Z", "commit": "0" * 40, "form_sha256": sha(form),
                "manifest_sha256": sha(manifest), "files": {k: sha(v) for k, v in sorted(files.items())}, "lines": 1}))

    def refresh(self) -> None:
        """Rewrite the measures release's `inputs.json` (records and hashes of the files as they are) and the matrix release (`inputs.json`
        with the hash of `measures.csv`, the commit, the hash of margin.py at HEAD; and its other files)."""
        records = {}
        for key in self.valid_keys:
            records[key] = {"classification": sha((self.classify / key / "classification.json").read_bytes()),
                            "score": sha((self.score / key / "score.json").read_bytes())}
        write(self.measures / "inputs.json", dumps({
            "classify": str(self.classify), "score": str(self.score), "classify_commit": CLASSIFY, "score_commit": SCORE,
            "index_sha256": sha((self.runs / "index.csv").read_bytes()), "schedule_sha256": sha(schedule_bytes(self.schedule)),
            "matrix_sha256": sha(git_show(self.repo, "analysis/matrix.py")), "reviewed_sha256": None, "records": records}))
        self.refresh_matrix()

    def refresh_matrix(self, **over) -> None:
        obj = {"commit": self.matrix_commit, "measures_sha256": sha((self.measures / "measures.csv").read_bytes()),
               "schedule_sha256": sha(schedule_bytes(self.schedule)), "margin_sha256": sha(git_show(self.repo, "protocol/margin.py")),
               "python": "3.11.6"}
        obj.update(over)
        write(self.matrix / "inputs.json", dumps(obj))
        self.write_matrix_files()

    def move_matrix(self, commit: str) -> None:
        """The matrix release as if produced at `commit` (its folder named after it, its inputs.json recording it)."""
        new = self.rel / f"matrix-{commit[:7]}"
        self.matrix.rename(new)
        self.matrix, self.matrix_commit = new, commit
        self.refresh_matrix()

    # ---- the matrix release's files
    def pair_rows(self) -> list[dict]:
        """pairs.csv by matrix.py's rule (R3, R5): per comparison and column, the blocks where both rows are valid and neither value is
        `unknown`, ascending; `pairs_drop` leaves rows out."""
        rows = {(int(r["block"]), r["condition"]): r for r in csv_rows(self.measures / "measures.csv")}
        blocks = sorted({b for b, _ in rows})
        out = []
        for first, second in COMPARISONS:
            for column in COLUMNS:
                for b in blocks:
                    one, two = rows[(b, first)], rows[(b, second)]
                    if one["valid"] != "yes" or two["valid"] != "yes" or one[column] == "unknown" or two[column] == "unknown":
                        continue
                    comparison = f"{first} {MINUS} {second}"
                    if self.pairs_drop and self.pairs_drop(comparison, column, b):
                        continue
                    out.append({"comparison": comparison, "column": column, "block": str(b), "first_row": one["row"],
                                "second_row": two["row"], "first_value": one[column], "second_value": two[column]})
        return out

    def cell_rows(self) -> list[dict]:
        """cells.csv's 42 rows (see `make_cells`); `m` is the number of pairs.csv rows of the cell; `cells_edit` may change them."""
        count: dict = {}
        for p in self.pair_rows():
            count[(p["comparison"], p["column"])] = count.get((p["comparison"], p["column"]), 0) + 1
        rows = make_cells(count)
        return self.cells_edit(rows) if self.cells_edit else rows

    def write_matrix_files(self) -> None:
        write(self.matrix / "cells.csv", csv_bytes(CELLS, self.cell_rows()))
        write(self.matrix / "pairs.csv", csv_bytes(PAIRS, self.pair_rows()))
        write(self.matrix / "matrix.svg", svg_bytes("matrix"))
        for column in COLUMNS:
            write(self.matrix / f"forest-{column}.svg", svg_bytes(f"forest {column}"))

    # ---- editing
    def edit_json(self, path: Path, change, refresh: bool = True) -> None:
        obj = json.loads(Path(path).read_text(encoding="utf-8"))
        change(obj)
        write(path, dumps(obj))
        if refresh:
            self.refresh()

    def edit_measures_inputs(self, change) -> None:
        self.edit_json(self.measures / "inputs.json", change, refresh=False)

    def set_lines(self, change) -> None:
        change(self.lines)
        self.write_index()
        self.refresh()

    def attempt_doc(self, doc: str, key: str = "k03") -> Path:
        return {"run": self.runs / key / "run.json", "classification": self.classify / key / "classification.json",
                "score": self.score / key / "score.json", "extract": self.extract / key / "extract.json"}[doc]

    # ---- running
    def argv(self, stage: str, **over) -> list[str]:
        if stage == "enumerate":
            args = ["enumerate"]
        else:
            vals = {"classify": self.classify, "score": self.score, "extract": self.extract, "measures": self.measures,
                    "matrix": self.matrix, "keys": self.keys, "review": self.review, "runs": self.runs}
            vals.update({k: v for k, v in over.items() if k in vals})
            args = [stage]
            for k, v in vals.items():
                if v is not None:
                    args += [f"--{k}", str(v)]
        res = over.get("results", self.results)
        if res is not None:
            args += ["--results", str(res)]
        return args

    def run(self, main, stage: str = "instrument", setup=None, **over) -> Out:
        from tables.entry import Setup
        return call(main, self.argv(stage, **over), setup or Setup(repo=self.repo))

    def folder(self, results: Path | None = None) -> Path:
        return (results or self.results) / f"tables-{short(self.repo)}"

    def written(self, results: Path | None = None) -> list[str]:
        """The names directly under the results root (an empty list when it does not exist)."""
        root = Path(results or self.results)
        return sorted(p.name for p in root.iterdir()) if root.exists() else []

    def input_roots(self) -> list[Path]:
        return [self.repo, self.classify, self.score, self.extract, self.measures, self.matrix, self.keys, self.review, self.runs]


def make_cells(count: dict | None = None) -> list[dict]:
    """cells.csv's 42 rows in COMPARISONS x COLUMNS order, as strings. `count` {(comparison, column): m}. The four confirmatory rows carry
    a distinctive value in every other field (`<field>-<ID>`, with a comma, a quote and an accent in `reading`)."""
    count = count or {}
    out = []
    for first, second in COMPARISONS:
        for column in COLUMNS:
            comparison = f"{first} {MINUS} {second}"
            row = {name: "" for name in CELLS}
            row.update(comparison=comparison, column=column, confirmatory="false", level="0.95", m=str(count.get((comparison, column), 0)))
            ident = CONFIRMATORY.get((first, second, column))
            if ident:
                row.update({name: f"{name}-{ident}" for name in CELLS if name not in ("comparison", "column", "m")})
                row.update(confirmatory="true", level="0.9875", reading=f'there is a difference, "{ident}" \u2014 \u00e9')
            out.append(row)
    return out


def sealed_md(rows) -> bytes:
    """SEALED.md as the record describes it: a table read as FIXED.md's (a cell holding a path in backticks, then a cell holding a SHA-256
    in backticks)."""
    lines = ["# What was sealed before the matrix", "", "| Item | File | SHA-256 |", "|---|---|---|"]
    lines += [f"| {item} | `{name}` | `{digest}` |" for item, name, digest in rows]
    return ("\n".join(lines) + "\n").encode("utf-8")


def csv_rows(path: Path) -> list[dict]:
    return list(csv.DictReader(io.StringIO(Path(path).read_text(encoding="utf-8"), newline="")))


def git_show(repo: Path, path: str) -> bytes:
    return subprocess.run(["git", "-C", str(repo), "show", f"HEAD:{path}"], capture_output=True, env={**os.environ, **GIT_ENV}).stdout


# ---------------------------------------------------------------------------------------------- expectations (from the record)
INDICATORS = {   # detail 7 and M14: indicator -> (level, decision date, a string the first record contains)
    **{h: ("confirmatory", None, "v1.0") for h in ("H1", "H2", "H3", "H4")},
    **{i: ("preregistered exploratory", None, "v1.0") for i in ("matrix_cells", "T4", "T5", "T5_grades", "T6", "visible_bytes")},
    "visible_bytes_split": ("post-registration exploratory", "2026-12-15", "142bc03"),
    "R4_ratios": ("post-registration exploratory", "2026-12-15", "142bc03"),
    **{i: ("post-registration exploratory", "2026-12-14", "142bc03")
       for i in ("displacement_crosses", "gq_crosses", "displacement_intensity", "missing_data_bounds", "enumeration_16_18_20")},
    **{i: ("post-registration exploratory", "2026-12-20", "c3370f3") for i in ("enumeration_17_19", "mutant_profiles")},
    "T5_retained_changed": ("post-registration exploratory", "2026-12-21", "7a165a4"),       # cycle 6: the levels detail names it (M14)
    "mcnemar_fay_lumbard": ("post-registration exploratory", "2026-12-18", "c3370f3"),
    "F3": ("preregistered exploratory", None, "v1.0"),                 # cycle 4, item 1: §13 of v1.0
    "E_leaks": ("preregistered exploratory", None, "v1.0"),
    "E_crosses": ("post-registration exploratory", "2026-12-14", "142bc03"),
    "E_coverage": ("instrument diagnostic", None, "v1.0"),
    **{i: ("instrument diagnostic", None, "142bc03") for i in ("T1", "T2", "T5_validity", "T7")},
}
LEVELS = ("confirmatory", "preregistered exploratory", "post-registration exploratory", "instrument diagnostic")
POST = "post-registration exploratory"
