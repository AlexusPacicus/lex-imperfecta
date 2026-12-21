"""specs/tables.md R1–R5 (details 3 and 5): the input releases, their consistency and the version
segments."""
from __future__ import annotations

import csv
import io
import json
import os
from pathlib import Path

from tables import Refused
from tables.frozen import head_file, sha256

RELEASES = ("classify", "score", "extract", "measures", "matrix")            # detail 3: <prefix>-<commit>
ROOTS = ("keys", "review", "runs")                                           # detail 2
LOCKS = (1, 2)


def read(path: Path) -> bytes:
    """A file's bytes, never through a link as its last component (detail 6)."""
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        chunks = []
        while True:
            chunk = os.read(fd, 1 << 20)
            if not chunk:
                return b"".join(chunks)
            chunks.append(chunk)
    finally:
        os.close(fd)


def _object(data: bytes):
    obj = json.loads(data.decode("utf-8"))
    if not isinstance(obj, dict):
        raise ValueError("not a JSON object")
    return obj


def _rows(data: bytes) -> list[dict]:
    return list(csv.DictReader(io.StringIO(data.decode("utf-8"), newline="")))


def segments(runs: list[dict]) -> list[dict]:
    """Detail 5: the distinct (`model`, `client.version`) pairs of the given `run.json` objects (a
    missing field None), in order of first appearance, as [{"model", "client_version", "runs"}],
    `runs` the number of run.json objects with that pair."""
    out: list[dict] = []
    for run in runs:
        client = run.get("client")
        pair = (run.get("model"), client.get("version") if isinstance(client, dict) else None)
        for seg in out:
            if (seg["model"], seg["client_version"]) == pair:
                seg["runs"] += 1
                break
        else:
            out.append({"model": pair[0], "client_version": pair[1], "runs": 1})
    return out


def check(setup, args, matrix) -> dict:
    """Detail 3 after `enumerate`'s refusals: every release read and checked in order; raises
    Refused with the detail's words. Returns {"releases", "files", "segment"} for detail 6."""
    import review_packages as RP                    # its lock_holds, reused (R10 detail 7 there)
    repo = Path(setup.repo)
    files: dict[str, str] = {}
    releases: dict[str, dict] = {}
    folders = {name: Path(getattr(args, name)) for name in RELEASES}
    commits = {}
    for prefix, folder in folders.items():
        name = folder.name
        if not name.startswith(prefix + "-") or len(name) == len(prefix) + 1:
            raise Refused(f"{folder} is not a {prefix} folder")
        commits[prefix] = name[len(prefix) + 1:]
        releases[prefix] = {"path": str(folder), "commit": commits[prefix]}
    keys, review, runs = (Path(getattr(args, name)) for name in ROOTS)
    for name in ROOTS:
        releases[name] = {"path": str(getattr(args, name))}

    lock_setup = RP.Setup(repo=repo, key_root=keys, review_root=review, kept_root=runs)
    for n in LOCKS:                                 # M1: both locks before any automatic label
        try:
            RP.lock_holds(lock_setup, n)
        except RP.Refused as exc:
            raise Refused(str(exc))
    for n in LOCKS:
        name = RP.LOCK_FORMAT.format(n=n)
        files[f"keys/{name}"] = sha256(read(keys / name))
    for name in (RP.AGREEMENT, RP.VERIFICATION):
        try:
            files[f"keys/{name}"] = sha256(read(keys / name))
        except OSError as exc:
            raise Refused(f"{name} cannot be read in the key root {keys} ({exc})")

    measures = folders["measures"]
    try:
        measures_csv = read(measures / "measures.csv")
        measures_inputs_bytes = read(measures / "inputs.json")
        measures_inputs = _object(measures_inputs_bytes)
    except (OSError, ValueError) as exc:
        raise Refused(f"the measures release's measures.csv or inputs.json cannot be read in {measures} ({exc})")
    files["measures/measures.csv"] = sha256(measures_csv)
    files["measures/inputs.json"] = sha256(measures_inputs_bytes)
    for prefix in ("classify", "score"):
        named = measures_inputs.get(prefix)
        if not isinstance(named, str) or Path(named).resolve() != folders[prefix].resolve() \
                or measures_inputs.get(f"{prefix}_commit") != commits[prefix]:
            raise Refused(f"the measures release names other classify or score folders or commits ({prefix})")

    try:
        matrix_inputs_bytes = read(folders["matrix"] / "inputs.json")
        matrix_inputs = _object(matrix_inputs_bytes)
    except (OSError, ValueError) as exc:
        raise Refused(f"the matrix release's inputs.json cannot be read in {folders['matrix']} ({exc})")
    files["matrix/inputs.json"] = sha256(matrix_inputs_bytes)
    if matrix_inputs.get("measures_sha256") != sha256(measures_csv):
        raise Refused("the matrix release was made from another measures.csv")
    if not str(matrix_inputs.get("commit", "")).startswith(commits["matrix"]):
        raise Refused(f"the matrix release's inputs.json records another commit than {folders['matrix'].name}")
    margin = head_file(repo, "protocol/margin.py")
    if margin is None or matrix_inputs.get("margin_sha256") != sha256(margin):
        raise Refused("the matrix release was made with another margin.py than HEAD's")
    seal(repo, keys, folders["extract"], str(matrix_inputs.get("commit", "")), files)

    schedule_bytes = head_file(repo, "protocol/schedule.csv")
    if schedule_bytes is None:
        raise Refused("protocol/schedule.csv is not in HEAD")
    files["S1/protocol/schedule.csv"] = sha256(schedule_bytes)
    schedule = _rows(schedule_bytes)
    try:
        matrix._read_measures(measures_csv, schedule)
    except matrix.Refused as exc:
        raise Refused(f"measures.csv fails specs/analysis.md's R1 or R2: {exc}")
    measures_list = _rows(measures_csv)
    measures_rows = {row.get("row"): row for row in measures_list}
    validity = {row.get("row"): row.get("valid") for row in measures_list}

    try:
        index_bytes = read(runs / "index.csv")
        index = _rows(index_bytes)
    except (OSError, UnicodeDecodeError, csv.Error) as exc:
        raise Refused(f"index.csv cannot be read in the kept root {runs} ({exc})")
    files["runs/index.csv"] = sha256(index_bytes)

    valid = []                                      # (schedule row, index line), schedule order
    for row in schedule:
        lines = [line for line in index if line.get("row") == row["row"] and line.get("outcome") == "valid"]
        if len(lines) > 1:
            raise Refused(f"row {row['row']} has {len(lines)} valid attempts")
        if lines:
            line = lines[0]
            if (line.get("block"), line.get("position"), line.get("condition")) != \
                    (row["block"], row["position"], row["condition"]):
                raise Refused(f"row {row['row']}: the index line of {line.get('key')} differs from the schedule")
        if (validity.get(row["row"]) == "yes") != bool(lines):
            raise Refused(f"row {row['row']}: measures.csv and the index disagree on validity")
        if lines:
            valid.append((row, lines[0]))

    records, read_bytes, runs_out, objects = {}, {}, [], {}
    for row, line in valid:
        key = line["key"]
        sources = (("run.json", runs / key / "run.json", f"runs/{key}/run.json", "the kept root"),
                   ("classification.json", folders["classify"] / key / "classification.json",
                    f"classify/{key}/classification.json", folders["classify"].name),
                   ("score.json", folders["score"] / key / "score.json", f"score/{key}/score.json",
                    folders["score"].name),
                   ("extract.json", folders["extract"] / key / "extract.json", f"extract/{key}/extract.json",
                    folders["extract"].name))
        objs = {}
        for name, path, label, where in sources:
            try:
                data = read(path)
                objs[name] = _object(data)
            except (OSError, ValueError) as exc:
                raise Refused(f"{key}: {name} missing from {where} ({exc})")
            files[label] = sha256(data)
            read_bytes[(key, name)] = data
        want = (key, line.get("row"), line.get("block"), line.get("condition"))
        run, cj, sj, ej = (objs[n] for n in ("run.json", "classification.json", "score.json", "extract.json"))
        for name, rec in (("run.json", run), ("classification.json", cj.get("provenance")),
                          ("score.json", sj), ("extract.json", ej.get("provenance"))):
            rec = rec if isinstance(rec, dict) else {}
            got = tuple(str(rec.get(field)) for field in ("key", "row", "block", "condition"))
            if got != tuple(str(v) for v in want) or \
                    (name == "run.json" and str(rec.get("position")) != str(line.get("position"))):
                raise Refused(f"{key}: {name} names another key, row, block, condition or position than the index")
        for name, obj, prefix in (("classification.json", cj, "classify"), ("score.json", sj, "score"),
                                  ("extract.json", ej, "extract")):
            prov = obj.get("provenance") if isinstance(obj.get("provenance"), dict) else {}
            if not str(prov.get("commit", "")).startswith(commits[prefix]):
                raise Refused(f"{key}: {name} records another commit than {folders[prefix].name}")
        eprov = ej.get("provenance") if isinstance(ej.get("provenance"), dict) else {}
        for prefix in ("classify", "score"):
            if eprov.get(f"{prefix}_commit") != commits[prefix]:
                raise Refused(f"{key}: extract.json records another commit than {folders[prefix].name}")
        if sj.get("status") != "scored":
            raise Refused(f"{key}: its score is {sj.get('status')}")
        records[key] = run
        objects[key] = {"classification": cj, "score": sj, "extract": ej}
        mrow = measures_rows[row["row"]]
        runs_out.append({"key": key, "row": row["row"], "block": row["block"], "condition": row["condition"],
                         "classify_commit": mrow.get("classify_commit", ""), "score_commit": mrow.get("score_commit", ""),
                         "measures": ej.get("measures") if isinstance(ej.get("measures"), dict) else {}})

    recorded = measures_inputs.get("records")
    if not isinstance(recorded, dict) or set(recorded) != set(records):
        raise Refused("the measures release's records are not the valid attempts")
    for key in records:
        entry = recorded[key] if isinstance(recorded[key], dict) else {}
        for field, name in (("classification", "classification.json"), ("score", "score.json")):
            if entry.get(field) != sha256(read_bytes[(key, name)]):
                raise Refused(f"{key}: the measures release recorded another {name}")

    t2_structure(read(folders["extract"] / "t2.json"), [r["key"] for r in runs_out if r["condition"] == "C"])
    measure_names = set(matrix.COLUMNS) | {name for run in runs_out for name in run["measures"]}
    assessed = assessment(folders["extract"], read(folders["extract"] / "t2.json"), measure_names, files)

    segs = segments(list(records.values()))
    if len(segs) > 1:
        raise Refused("version segments: " + "; ".join(
            f"model {s['model']}, client {s['client_version']} ({s['runs']} runs)" for s in segs))
    segment = {"model": segs[0]["model"], "client_version": segs[0]["client_version"]} if segs else None
    return {"releases": releases, "files": files, "segment": segment, "runs": runs_out,
            "measures": measures_list, "schedule": schedule, "matrix_folder": folders["matrix"],
            "pairs_blocks": None, "index": index, "objects": objects, "t2": _object(read(folders["extract"] / "t2.json")),
            "assessment": assessed, "folders": folders}


SEAL = "SEALED.md"                                                            # cycle 2 detail 1
ASSESSMENT = "t2_assessment.json"                                            # cycle 4 item 2
DISCREPANCIES = ("refuted", "indeterminate")                                 # cycle 4 item 2
SEALED_ITEMS = ("lock-1.json", "lock-2.json", "t2.json", "t2_assessment.json")     # cycle 4 item 2


def seal(repo: Path, keys: Path, extract: Path, matrix_commit: str, files: dict) -> None:
    """Cycle 2 detail 1 (ADDITIONS.md, B2): both locks and t2.json sealed in SEALED.md, in the tree of
    the matrix release's commit and unchanged at HEAD. Raises Refused; adds the files read."""
    from score import fixed_items
    from tables.frozen import git
    try:
        t2 = read(extract / "t2.json")
    except OSError as exc:
        raise Refused(f"t2.json cannot be read in {extract} ({exc})")
    files["extract/t2.json"] = sha256(t2)
    try:
        assessed = read(extract / ASSESSMENT)
    except OSError as exc:
        raise Refused(f"{ASSESSMENT} cannot be read in {extract} ({exc})")
    files[f"extract/{ASSESSMENT}"] = sha256(assessed)
    sealed = None
    if matrix_commit:
        done = git(repo, "cat-file", "blob", f"{matrix_commit}:{SEAL}")
        sealed = done.stdout if done.returncode == 0 else None
    if sealed is None:
        raise Refused(f"no seal: {SEAL} is not in the matrix release's commit, so the matrix was not produced after the seal")
    at_head = head_file(repo, SEAL)
    if at_head != sealed:
        raise Refused(f"the seal at HEAD is absent or differs from the one in the matrix release's commit ({SEAL})")
    files[f"S1/{SEAL}"] = sha256(at_head)
    items = fixed_items(sealed.decode("utf-8", "replace"))
    actual = {"lock-1.json": sha256(read(keys / "lock-1.json")), "lock-2.json": sha256(read(keys / "lock-2.json")),
              "t2.json": sha256(t2), ASSESSMENT: sha256(assessed)}
    for name in SEALED_ITEMS:
        if items.get(name) != actual[name]:
            raise Refused(f"the seal has no row for {name}, or another SHA-256 than the file read")


def assessment(extract: Path, t2: bytes, measure_names: set, files: dict) -> dict:
    """Cycle 4 item 2: `<extract>/t2_assessment.json` read and checked against `t2.json`; raises
    Refused ("cannot be read", "assessment"); returns the parsed object and adds the file read."""
    try:
        data = read(Path(extract) / ASSESSMENT)
    except OSError as exc:
        raise Refused(f"{ASSESSMENT} cannot be read in {extract} ({exc})")
    files[f"extract/{ASSESSMENT}"] = sha256(data)

    def no(why: str):
        raise Refused(f"assessment: {ASSESSMENT} {why}")
    try:
        obj = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        no("does not parse")
    if not isinstance(obj, dict) or set(obj) != {"t2_sha256", "status", "discrepancies"}:
        no("is not an object with exactly t2_sha256, status and discrepancies")
    if obj["t2_sha256"] != sha256(t2):
        no("assesses another t2.json")
    try:
        t2_obj = json.loads(t2.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        no("assesses a t2.json that does not parse")
    properties = t2_obj.get("properties") if isinstance(t2_obj, dict) else None
    properties = [p for p in properties if isinstance(p, dict)] if isinstance(properties, list) else []
    found = [p for p in properties if p.get("assessment") in DISCREPANCIES]
    entries = obj["discrepancies"]
    if not isinstance(entries, list):
        no("has no list of discrepancies")
    status = obj["status"]
    if not ((status == "no discrepancies" and entries == [] and not found)
            or (status == "assessed" and entries)):
        no(f"has status {status!r} against {len(entries)} entries and {len(found)} discrepancies in t2.json")
    if [e.get("property") if isinstance(e, dict) else None for e in entries] != [p.get("property") for p in found]:
        no("does not assess t2.json's discrepancies, each once, in its order")
    runs = set(t2_obj["runs"]) if isinstance(t2_obj, dict) and isinstance(t2_obj.get("runs"), list) else set()
    for entry, prop in zip(entries, found):
        name = prop.get("property")
        if entry.get("assessment") != prop.get("assessment"):
            no(f"gives {name} another assessment than t2.json's")
        text = entry.get("interpretation")
        if not isinstance(text, str) or not text.strip():
            no(f"has no interpretation for {name}")
        for field, allowed in (("measures", measure_names), ("attempts", runs)):
            value = entry.get(field)
            if not isinstance(value, list) or not all(isinstance(v, str) for v in value) \
                    or len(set(value)) != len(value) or not set(value) <= set(allowed):
                no(f"has {field} for {name} that are not a list of distinct known names")
    return obj


def t2_structure(t2: bytes, c_keys: list[str]) -> dict:
    """Cycle 5 item 1: `t2.json` parsed and checked in structure and completeness against the valid C
    attempts' keys; raises Refused ("t2.json"); returns the parsed object."""
    import extract as X                             # PROPERTIES and D9's classes, extract's own

    def no(why: str):
        raise Refused(f"t2.json: {why}")

    def count(v) -> bool:
        return isinstance(v, int) and not isinstance(v, bool) and v >= 0

    try:
        obj = json.loads(t2.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        no("does not parse")
    if not isinstance(obj, dict) or set(obj) != {"runs", "properties"}:
        no("is not an object with exactly runs and properties")
    runs = obj["runs"]
    if not isinstance(runs, list) or not all(isinstance(k, str) for k in runs) or runs != sorted(set(runs)):
        no("its runs are not distinct keys in ascending order")
    if runs != sorted(c_keys):
        no("its runs are not the valid C attempts")
    keys = set(runs)

    def pairs(v) -> bool:
        return isinstance(v, list) and all(isinstance(x, list) and len(x) == 2 and x[0] in keys for x in v)

    props = obj["properties"]
    if not isinstance(props, list) or [p.get("property") if isinstance(p, dict) else None for p in props] \
            != list(X.PROPERTIES):
        no("its properties are not PROPERTIES, each once, in order")
    for p in props:
        name = p["property"]
        if set(p) != {"property", "class", "assessment", "basis", "evidence", "interpretation"}:
            no(f"{name}: its keys are not the six")
        guarantee = name in X.GUARANTEES
        cls = "guarantee" if guarantee else "declared limit" if name in X.DECLARED_LIMITS else "descriptive"
        if p["class"] != cls:
            no(f"{name}: class {p['class']!r}, not {cls!r}")
        if p["basis"] != "automatic":
            no(f"{name}: basis is not automatic")
        if p["interpretation"] is not None:
            no(f"{name}: interpretation is filled")
        if (p["assessment"] not in X.ASSESSMENTS) if guarantee else (p["assessment"] is not None):
            no(f"{name}: assessment {p['assessment']!r}")
        ev = p["evidence"]
        if not isinstance(ev, dict) or ev.get("runs") != runs:
            no(f"{name}: its evidence's runs are not t2.json's")
        if guarantee:
            ok = set(ev) == {"runs", "potential", "verified", "counterexamples", "unverified_counterexamples", "missing"} \
                and count(ev["potential"]) and count(ev["verified"]) and pairs(ev["counterexamples"]) \
                and pairs(ev["unverified_counterexamples"])
        else:
            want = {"runs", "events", "missing"}
            if name == "receipt timing":
                want |= {"ages_over_900", "denials_consistent_with_expiry"}
            ok = set(ev) == want and count(ev["events"]) and all(pairs(ev[f]) for f in want - {"runs", "events", "missing"})
        ok = ok and isinstance(ev.get("missing"), list) and all(k in keys for k in ev["missing"])
        if not ok:
            no(f"{name}: its evidence is not D9's")
    return obj
