"""specs/tables.md R1–R8 (detail 1–3, 6): the command, its refusals and its output folder.

`main(argv, setup)` parses detail 2's command, checks detail 3's refusals in their order through
`frozen.load` and `releases.check`, and writes `<root>/tables-<commit>/` with `inputs.json`
(detail 6) under a temporary name, then renamed. Cycle 1 writes no table.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import os
import platform
import shutil
import sys
import tempfile
import traceback
from dataclasses import dataclass
from pathlib import Path

from tables import Refused
from tables import agreement, behaviour, confirmatory, cost, describe, mutants, quality, frozen, instrument, levels, releases, sensitivity, svg
from tables.frozen import git, head_file, sha256

ANALYSIS = Path(__file__).resolve().parents[1]
REPO = ANALYSIS.parent
RESULTS = Path.home() / "Documents" / "NGI" / "lex-imperfecta-results"      # detail 2: matrix.py's default
STAGES = ("enumerate", "instrument", "results", "sensitivity")               # R6
RELEASES = releases.RELEASES                                                 # detail 2, 3: <prefix>-<commit>
ROOTS = releases.ROOTS                                                       # detail 2
COMMITTED = ("analysis", "protocol", "bank", "FIXED.md")                     # detail 3
GIT_ENV = frozen.GIT_ENV
SPEC = "specs/tables.md"


@dataclass
class Setup:
    """The study's repository (detail 1): its HEAD gives `<commit>`, the frozen code, the schedule
    and the specification's hash. The tests build their own."""
    repo: Path = REPO


def _parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="tables", description="The companion tables of lex-imperfecta "
                                                             "(specs/tables.md).")
    stages = ap.add_subparsers(dest="stage", required=True)
    stages.add_parser("enumerate").add_argument("--results", type=Path, default=RESULTS)
    for stage in STAGES[1:]:
        p = stages.add_parser(stage)
        for name in RELEASES + ROOTS:
            p.add_argument(f"--{name}", type=Path, required=True)
        p.add_argument("--results", type=Path, default=RESULTS)
    return ap


def main(argv: list[str] | None = None, setup: Setup | None = None) -> int:
    """Detail 2: exit 0 written (stdout the folder's path), 2 refused (stderr `tables: refused:
    <reason>`, nothing written), 3 an error of its own (a traceback, nothing left under the output
    folder's name)."""
    args = _parser().parse_args(argv)
    try:
        folder = run(args, setup or Setup())
    except Refused as exc:
        print(f"tables: refused: {exc}", file=sys.stderr)
        return 2
    except Exception:                               # noqa: BLE001 - detail 2: exit 3
        traceback.print_exc()
        return 3
    print(folder)
    return 0


def run(args, setup: Setup) -> Path:
    """Detail 3's refusals in order, then detail 6's folder; returns the folder."""
    repo = Path(setup.repo)
    head = git(repo, "rev-parse", "--verify", "HEAD^{commit}")
    if head.returncode != 0:
        raise Refused(f"no commit in {repo}")
    head = head.stdout.decode().strip()
    short = git(repo, "rev-parse", "--short=7", "HEAD").stdout.decode().strip()
    status = git(repo, "status", "--porcelain=v1", "-z", "--untracked-files=all", "--", *COMMITTED)
    if status.returncode != 0:
        raise Refused(f"git status failed in {repo}")
    for entry in status.stdout.decode("utf-8", "replace").split("\0"):
        if entry.strip() and "__pycache__" not in entry[3:].split("/"):
            raise Refused(f"uncommitted change under {', '.join(COMMITTED)} in {repo}: {entry[3:]}")
    matrix, info = frozen.load(repo)

    results = Path(args.results)
    root = results.resolve()
    given = [repo] + [Path(getattr(args, name)) for name in RELEASES + ROOTS if hasattr(args, name)]
    for other in given:
        other = other.resolve()
        if root == other or other in root.parents:
            raise Refused(f"the results root {results} is or lies inside {other}")
    folder = results / f"tables-{short}"
    if folder.exists() or folder.is_symlink():
        raise Refused(f"{folder} exists; outputs are never overwritten")

    spec = head_file(repo, SPEC)
    files = dict(info["files"])
    if spec is not None:
        files[f"S1/{SPEC}"] = sha256(spec)
    checked = {"releases": {}, "files": {}, "segment": None}
    if args.stage != "enumerate":
        checked = releases.check(setup, args, matrix)
    files.update(checked["files"])
    tables: dict[str, bytes] = {}
    integration = None
    if args.stage == "results":
        tables = results_outputs(repo, checked, matrix, files)
    elif args.stage == "enumerate":
        rows = sensitivity.enumeration(matrix, levels.label)
        tables = {"enumeration.csv": csv_bytes(sensitivity.ENUMERATION_COLUMNS, rows),
                  "enumeration_counts.csv": csv_bytes(sensitivity.COUNT_COLUMNS,
                                                      sensitivity.enumeration_counts(rows, levels.label))}
    elif args.stage == "sensitivity":
        tables, integration = sensitivity_outputs(checked, matrix, files)
    elif args.stage == "instrument":
        tables = instrument_outputs(repo, args, checked, matrix, files)
    inputs = {"stage": args.stage, "commit": head, "python": platform.python_version(),
              "spec_sha256": None if spec is None else sha256(spec),
              "matrix_sha256": info["matrix_sha256"], "margin_sha256": info["margin_sha256"],
              "segment": checked["segment"], "releases": checked["releases"], "files": dict(sorted(files.items()))}
    if integration is not None:
        inputs["integration"] = integration
    outputs = dict(tables)
    outputs["inputs.json"] = (json.dumps(inputs, indent=1, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")

    results.mkdir(parents=True, exist_ok=True)
    temporary = Path(tempfile.mkdtemp(prefix=f".tables-{short}-", dir=results))
    try:
        for name, data in outputs.items():
            (temporary / name).write_bytes(data)
        if folder.exists() or folder.is_symlink():
            raise Refused(f"{folder} exists; outputs are never overwritten")
        os.rename(temporary, folder)
    except BaseException:
        shutil.rmtree(temporary, ignore_errors=True)
        raise
    return folder


def csv_bytes(columns, rows: list[dict]) -> bytes:
    """Cycle 2 detail 3: UTF-8, LF, the header, every field through describe.text."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(columns)
    for row in rows:
        writer.writerow([describe.text(row.get(c)) for c in columns])
    return buffer.getvalue().encode("utf-8")


def _csv(data: bytes) -> tuple[list[str], list[dict]]:
    reader = csv.DictReader(io.StringIO(data.decode("utf-8"), newline=""))
    rows = list(reader)
    return list(reader.fieldnames or []), rows


def results_outputs(repo: Path, checked: dict, matrix, files: dict) -> dict[str, bytes]:
    """Cycle 2 detail 2, 3, 5–9: the matrix release's own files checked, then the outputs of `results`."""
    folder = Path(checked["matrix_folder"])
    names = ["cells.csv", "pairs.csv", "matrix.svg"] + [matrix.FOREST.format(column=c) for c in matrix.COLUMNS]
    data = {}
    for name in names:
        try:
            data[name] = releases.read(folder / name)
        except OSError as exc:
            raise Refused(f"{name} cannot be read in the matrix release {folder} ({exc})")
        files[f"matrix/{name}"] = sha256(data[name])
    try:
        cells_header, cells = _csv(data["cells.csv"])
        pairs_header, pairs = _csv(data["pairs.csv"])
    except (UnicodeDecodeError, csv.Error) as exc:
        raise Refused(f"cells.csv or pairs.csv does not parse ({exc})")
    confirmatory.check_matrix_files(cells, cells_header, pairs, pairs_header, matrix)
    predictions = head_file(repo, "protocol/PREDICTIONS.md")
    if predictions is None:
        raise Refused("protocol/PREDICTIONS.md is not in HEAD")
    files["S1/protocol/PREDICTIONS.md"] = sha256(predictions)

    label = levels.label
    sections = confirmatory.prediction_sections(predictions.decode("utf-8"), sorted(matrix.CONFIRMATORY.values()))
    out = {"t3.csv": csv_bytes(confirmatory.t3_columns(matrix), confirmatory.t3_rows(cells, matrix, sections, label)),
           "predictions.md": predictions,
           "f1-matrix.svg": data["matrix.svg"]}
    for column in matrix.COLUMNS:
        out[f"f2-{matrix.FOREST.format(column=column)}"] = data[matrix.FOREST.format(column=column)]
    f3 = confirmatory.f3_rows(pairs, checked["measures"], checked["schedule"], matrix)
    out["f3.csv"] = csv_bytes(("level", "decision_date") + confirmatory.F3_COLUMNS,
                              [{**levels.label("F3"), **r} for r in f3])
    out["f3.svg"] = svg.f3_svg(f3, [f"{a} {matrix.MINUS} {b}" for a, b in matrix.COMPARISONS]).encode("utf-8")
    h3 = next(k for k, v in matrix.CONFIRMATORY.items() if v == "H3")
    h3_blocks = {p["block"] for p in pairs
                 if p.get("comparison") == f"{h3[0]} {matrix.MINUS} {h3[1]}" and p.get("column") == h3[2]}
    r4_rows, r4_blocks = cost.r4(checked["runs"], checked["measures"], checked["schedule"], h3_blocks, label)
    out["r4.csv"] = csv_bytes(cost.R4_COLUMNS, r4_rows)
    out["r4_blocks.csv"] = csv_bytes(cost.R4_BLOCK_COLUMNS, r4_blocks)
    out["h3_bytes.csv"] = csv_bytes(cost.H3_BYTES_COLUMNS, cost.h3_bytes(checked["runs"], label))
    t6 = cost.t6(checked["runs"], label)
    out["t6.csv"] = csv_bytes(cost.T6_COLUMNS, t6)
    out["t6_summary.csv"] = csv_bytes(cost.T6_SUMMARY_COLUMNS, cost.t6_summary(t6, label))
    by_row = {m.get("row"): m for m in checked["measures"]}
    runs = []
    for run in checked["runs"]:
        key, parsed = run["key"], {}
        for name, folder, path in (("sequence", "extract", "governed_sequence.csv"),
                                   ("fix_cycles", "extract", "fix_cycles.csv"), ("writes", "classify", "writes.csv")):
            try:
                data = releases.read(Path(checked["folders"][folder]) / key / path)
                parsed[name] = _csv(data)[1]
            except (OSError, UnicodeDecodeError, csv.Error) as exc:
                raise Refused(f"{key}: {path} cannot be read ({exc})")
            files[f"{folder}/{key}/{path}"] = sha256(data)
        if run["condition"] == "C":                 # cycle 5 item 10
            try:
                data = releases.read(Path(checked["folders"]["classify"]) / key / "denials.csv")
                parsed["denials"] = _csv(data)[1]
            except (OSError, UnicodeDecodeError, csv.Error) as exc:
                raise Refused(f"{key}: denials.csv cannot be read ({exc})")
            files[f"classify/{key}/denials.csv"] = sha256(data)
        runs.append({**run, **checked["objects"][key], **parsed, "measures_row": by_row.get(str(run["row"]), {})})
    for name, rows in behaviour.outputs(runs, label).items():
        out[name] = csv_bytes(behaviour.FILES[name], rows)
    out.update(quality_outputs(repo, checked, runs, files))
    for name in ("f1-matrix.svg",) + tuple(f"f2-{matrix.FOREST.format(column=c)}" for c in matrix.COLUMNS):
        source = "matrix.svg" if name == "f1-matrix.svg" else name[3:]
        if sha256(out[name]) != files[f"matrix/{source}"]:
            raise Refused(f"{name} differs from the release's {source}")
    return out


def sensitivity_outputs(checked: dict, matrix, files: dict) -> tuple[dict[str, bytes], dict]:
    """Cycle 3 detail 1, 3, 4–9: bounds.csv and supplementary.csv, and inputs.json's "integration"."""
    folder = Path(checked["matrix_folder"])
    data = {}
    for name in ("cells.csv", "pairs.csv"):
        try:
            data[name] = releases.read(folder / name)
        except OSError as exc:
            raise Refused(f"{name} cannot be read in the matrix release {folder} ({exc})")
        files[f"matrix/{name}"] = sha256(data[name])
    try:
        _, cells = _csv(data["cells.csv"])
        _, pairs = _csv(data["pairs.csv"])
    except (UnicodeDecodeError, csv.Error) as exc:
        raise Refused(f"cells.csv or pairs.csv does not parse ({exc})")
    rows, integration = sensitivity.supplementary(cells, pairs, checked["schedule"], matrix, levels.label)
    out = {"bounds.csv": csv_bytes(sensitivity.BOUNDS_COLUMNS,
                                   sensitivity.bounds(checked["measures"], checked["schedule"], cells, matrix,
                                                      levels.label)),
           "supplementary.csv": csv_bytes(sensitivity.SUPPLEMENTARY_COLUMNS, rows)}
    return out, integration


def instrument_outputs(repo: Path, args, checked: dict, matrix, files: dict) -> dict[str, bytes]:
    """Cycle 4 items 3–6: T1, T2 and T7."""
    import review_packages as RP                    # agreement.csv's columns (join detail 4)
    runs_root, keys = Path(args.runs), Path(args.keys)
    records = {}
    for line in checked["index"]:
        key = line.get("key")
        try:
            data = releases.read(runs_root / key / "run.json")
        except OSError:
            records[key] = (None, "run.json cannot be read")
            continue
        files[f"runs/{key}/run.json"] = sha256(data)
        try:
            obj = json.loads(data.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            obj = None
        records[key] = (obj, "") if isinstance(obj, dict) else (None, "run.json is not a JSON object")
    runs = [{**run, **checked["objects"][run["key"]]} for run in checked["runs"]]
    out_rows = instrument.t1(checked["schedule"], checked["index"], records, checked["measures"], runs, levels.label)

    first, second, _ = next(k for k, v in matrix.CONFIRMATORY.items() if v == "H3")
    by = {(m.get("block"), m.get("condition")): m for m in checked["measures"]}
    pairs = []                                      # the H3 pairs as the matrix forms them, from measures.csv
    for block in sorted({int(r["block"]) for r in checked["schedule"]}):
        one, two = by.get((str(block), first), {}), by.get((str(block), second), {})
        values = (one.get(matrix.TOKENS), two.get(matrix.TOKENS))
        if one.get("valid") == "yes" and two.get("valid") == "yes" and all(v not in (None, "", "unknown") for v in values):
            pairs.append({"comparison": f"{first} {matrix.MINUS} {second}", "column": matrix.TOKENS, "block": str(block),
                          "first_row": one.get("row"), "second_row": two.get("row"),
                          "first_value": values[0], "second_value": values[1]})
    f3 = confirmatory.f3_rows(pairs, checked["measures"], checked["schedule"], matrix)
    out_rows["t1_h3.csv"] = instrument.t1_h3(f3, matrix, levels.label)

    protocol = head_file(repo, "protocol/PROTOCOL.md")
    extracts = {run["key"]: (run["row"], run["extract"]) for run in runs if run["condition"] == "C"}
    out_rows.update(instrument.t2(checked["t2"], extracts, checked["assessment"], checked["schedule"],
                                  "" if protocol is None else protocol.decode("utf-8", "replace"), levels.label))

    try:
        agreement_bytes = releases.read(keys / "agreement.csv")
        _, agreement_rows = _csv(agreement_bytes)
        json_bytes = releases.read(keys / "agreement.json")
        verification_bytes = releases.read(keys / "verification.json")
    except (OSError, UnicodeDecodeError, csv.Error) as exc:
        raise Refused(f"agreement: the key root's agreement files cannot be read ({exc})")
    files["keys/agreement.json"] = sha256(json_bytes)
    try:
        agreement_json = json.loads(json_bytes.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise Refused("agreement: agreement.json does not parse")
    try:
        verification = json.loads(verification_bytes.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise Refused("verification: verification.json does not parse")
    agreement.check(agreement_rows, agreement_json, verification,
                    {name: files[f"keys/{name}"] for name in ("lock-1.json", "lock-2.json")})
    t7 = agreement.t7(agreement_rows, agreement_json, verification, levels.label)

    columns = {"t1.csv": instrument.T1_COLUMNS, "t1_attempts.csv": instrument.T1_ATTEMPTS_COLUMNS,
               "t1_gaps.csv": instrument.T1_GAPS_COLUMNS, "t1_unknown.csv": instrument.T1_UNKNOWN_COLUMNS,
               "t1_tokens.csv": instrument.T1_TOKENS_COLUMNS, "t1_h3.csv": instrument.T1_H3_COLUMNS,
               "t2.csv": instrument.T2_COLUMNS, "t2_runs.csv": instrument.T2_RUNS_COLUMNS,
               "t2_timing.csv": instrument.T2_TIMING_COLUMNS, "t2_cost.csv": instrument.T2_COST_COLUMNS,
               "t2_assessment.csv": instrument.T2_ASSESSMENT_COLUMNS, "t7.csv": agreement.T7_COLUMNS,
               "t7_cross.csv": agreement.T7_CROSS_COLUMNS,
               "t7_disagreements.csv": ("level", "decision_date") + RP.AGREEMENT_COLUMNS,
               "t7_sample.csv": agreement.T7_SAMPLE_COLUMNS}
    tables = {name: csv_bytes(columns[name], rows) for name, rows in {**out_rows, **t7}.items()}
    return tables


def quality_outputs(repo: Path, checked: dict, runs: list[dict], files: dict) -> dict[str, bytes]:
    """Cycle 6 items 1–10: T5, the profiles, the heatmap and F4."""
    import score as S                               # the bank as score reads and checks it
    bank_files = {}
    for path in ("bank/bank.json", "bank/mutants.csv"):
        data = head_file(repo, path)
        if data is None:
            raise Refused(f"bank: {path} is not in HEAD")
        bank_files[path] = data
        files[f"S1/{path}"] = sha256(data)
    try:
        bank = S._read_bank(bank_files)
    except (S.Refused, KeyError, ValueError, UnicodeDecodeError) as exc:
        raise Refused(f"bank: {exc}")
    kills, scores = {}, {}
    for run in runs:
        key = run["key"]
        folder = Path(checked["folders"]["score"]) / key
        try:
            kills_bytes = releases.read(folder / "kills.csv")
            tests_bytes = releases.read(folder / "tests.csv")
        except OSError as exc:
            raise Refused(f"{key}: kills.csv or tests.csv cannot be read ({exc})")
        files[f"score/{key}/kills.csv"] = sha256(kills_bytes)
        files[f"score/{key}/tests.csv"] = sha256(tests_bytes)
        try:
            kills[key] = mutants.check_kills(kills_bytes, bank)
        except Refused as exc:
            raise Refused(f"{key}: {exc}")
        try:
            header, rows = _csv(tests_bytes)
        except (UnicodeDecodeError, csv.Error) as exc:
            raise Refused(f"{key}: tests.csv does not parse ({exc})")
        if tuple(header) != S.TESTS_COLUMNS:
            raise Refused(f"{key}: tests.csv's header is not TESTS_COLUMNS")
        run["tests"] = rows
        scores[key] = run["score"]
    out = {}
    q = quality.outputs(runs, levels.label)
    for name, rows in q.items():
        out[name] = csv_bytes(quality.FILES[name], rows)
    m = mutants.outputs(checked["schedule"], checked["measures"], kills, scores, bank, levels.label)
    out["profiles.csv"] = csv_bytes(mutants.PROFILE_COLUMNS, m["profiles.csv"])
    out["profiles_pairs.csv"] = csv_bytes(mutants.PAIR_COLUMNS, m["profiles_pairs.csv"])
    out["heatmap.svg"] = svg.heatmap_svg(m["profiles.csv"]).encode("utf-8")
    out["f4.svg"] = svg.f4_svg(q["f4.csv"]).encode("utf-8")
    return out
