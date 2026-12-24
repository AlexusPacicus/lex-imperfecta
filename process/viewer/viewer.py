#!/usr/bin/env python3
"""The human reviewer's viewer (ADDITIONS.md, "The review viewer" and "The review viewer: pass 1"; specs/human_review.md;
specs/review_packages.md, R5, R9, R10).

    python3 process/viewer/viewer.py --pass 2 [--review-root R] [--drafts-root D] [--guide G] [--port 8765]

It serves one pass of the review root on 127.0.0.1 and never writes there: drafts go to the drafts root. It reads the
packages and `form.csv` only: no key root, no manifest, no index, no result. It shows records, the relations they state
and literal comparisons. It gives no entry type, attribution, write, coverage, leak, gap count or form value, and it
imports nothing from analysis/. Every derived row keeps the file and line it comes from, in R10's form.
Standard library only.
"""
from __future__ import annotations

import argparse
import csv
import difflib
import hashlib
import io
import json
import os
import re
import secrets
import sys
import tempfile
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

HERE = Path(__file__).resolve().parent
CODE = Path(__file__).read_bytes()                                             # the code this process runs, for its version
REPO = HERE.parents[1]
NGI = Path.home() / "Documents" / "NGI"
COLUMNS = ("item", "field", "value", "evidence", "reason", "notes")
CELLS = COLUMNS[2:]
WORDS = ("unknown", "not applicable", "insufficient evidence")
COUNTS = ("governed_writes", "covered_writes", "unmatched_writes", "observation_gaps", "leaks")
FILE_TOOLS = {"Write": "file_path", "Edit": "file_path", "MultiEdit": "file_path", "NotebookEdit": "notebook_path"}
SAFE = re.compile(r"[A-Za-z0-9_-]+")
ABSENT = object()                                                              # a key that is not there, unlike one that is null


class Refused(Exception):
    pass


class Conflict(Exception):
    """A save on a revision that is no longer the draft's; carries the draft as it stands."""


# ------------------------------------------------------------------------------------------ the package (read only)
def line_count(data: bytes) -> int:
    return data.count(b"\n") + (1 if data and not data.endswith(b"\n") else 0)


def split_lines(data: bytes) -> list[str]:
    """The lines R10 counts: each ended by LF only. Bytes that are not UTF-8 are kept apart as lone
    surrogates, which a browser shows as U+FFFD, so that two different bytes never compare as equal."""
    lines = data.decode("utf-8", errors="surrogateescape").split("\n")
    return lines[:-1] if lines[-1] == "" else lines


class Package:
    """`<review root>/pass<n>/` as it was when the viewer started; a file that changes afterwards is refused."""

    def __init__(self, review_root: Path, n: int):
        self.n, self.folder = n, Path(review_root) / f"pass{n}"
        if not self.folder.is_dir() or self.folder.is_symlink():
            raise Refused(f"{self.folder} is missing or a link")
        self.form = self.folder / "form.csv"
        rows = parse_form(self._read("form.csv"))
        self.expected = [(r["item"], r["field"]) for r in rows]
        if len(set(self.expected)) != len(self.expected) or not all(SAFE.fullmatch(x) for pair in self.expected for x in pair):
            raise Refused("form.csv repeats a line, or holds an item or field that is no plain name")
        self.items = list(dict.fromkeys(i for i, _ in self.expected))
        self.form_filled = any(r[c] for r in rows for c in CELLS)
        self.hashes, self.lines = {}, {}
        for rel in self._names():
            data = self._read(rel)
            self.hashes[rel], self.lines[rel] = hashlib.sha256(data).hexdigest(), line_count(data)
        listing = "".join(f"{h}  {rel}\n" for rel, h in sorted(self.hashes.items()))
        self.id = hashlib.sha256(listing.encode("utf-8", "surrogateescape")).hexdigest()[:16]

    def _names(self) -> list[str]:
        out = []
        for top, dirs, names in os.walk(self.folder):
            for name in dirs + names:
                if (Path(top) / name).is_symlink():
                    raise Refused(f"a link under pass{self.n}/ is not followed: {name}")
            out += [(Path(top) / name).relative_to(self.folder).as_posix() for name in names]
        return sorted(n for n in out if n != "form.csv")

    def _read(self, rel: str) -> bytes:
        try:
            fd = os.open(self.folder / rel, os.O_RDONLY | os.O_NOFOLLOW)
            with os.fdopen(fd, "rb") as f:
                return f.read()
        except OSError as error:
            raise Refused(f"{rel} cannot be read: {error.strerror}")

    def locked(self) -> bool:
        """The lock makes the form read-only (R10); from then on no draft changes here either."""
        return not self.form.stat().st_mode & 0o200

    def files(self, item: str) -> dict[str, bytes]:
        prefix = item + "/"
        names = [n for n in self._names() if n.startswith(prefix)]
        if names != sorted(n for n in self.hashes if n.startswith(prefix)):
            raise Refused(f"the files of {item} are not those the viewer found when it started")
        out = {}
        for name in names:
            data = self._read(name)
            if hashlib.sha256(data).hexdigest() != self.hashes[name]:
                raise Refused(f"{name} changed since the viewer started")
            out[name[len(prefix):]] = data
        return out


# ------------------------------------------------------------------------------------------ the form
def parse_form(data: bytes) -> list[dict]:
    """The form as `lock` reads it (R10 detail 8), but for a leading byte order mark, which spreadsheets add."""
    try:
        text = data.decode("utf-8-sig")
        lines = [r for r in csv.reader(io.StringIO(text, newline="")) if r]
    except (UnicodeDecodeError, csv.Error) as error:
        raise Refused(f"el formulario no es CSV en UTF-8: {error}")
    if not lines or tuple(lines[0]) != COLUMNS:
        raise Refused("la cabecera debe ser exactamente " + ",".join(COLUMNS))
    for i, line in enumerate(lines[1:], 1):
        if len(line) != len(COLUMNS):
            raise Refused(f"la fila {i} tiene {len(line)} campos, no {len(COLUMNS)}")
    return [dict(zip(COLUMNS, line)) for line in lines[1:]]


def faults(row: dict, lines: dict[str, int]) -> list[str]:
    """R10 details 3, 4 and 8, for one line. `lines` gives the number of lines of each file of the item. Form only:
    nothing here says whether an answer is right."""
    out, value = [], row["value"]
    if value == "":
        out.append("value: falta la decisión")
    elif value not in WORDS and not (re.fullmatch(r"0|[1-9][0-9]*", value) if row["field"] in COUNTS else value in ("yes", "no")):
        out.append(f"value: «{value}» no es un valor admitido")
    if not row["evidence"].strip():
        out.append("evidence: falta al menos una referencia")
    else:
        for ref in row["evidence"].split(";"):
            ref = ref.strip()
            found = re.fullmatch(r"(.*):([0-9]+)", ref, re.DOTALL)
            path, line = (found[1], int(found[2])) if found else (ref, None)
            if not ref:
                out.append("evidence: hay una referencia vacía (un ; de más)")
            elif path not in lines:
                out.append(f"evidence: «{ref}» no nombra un archivo del ítem")
            elif line is not None and not 1 <= line <= lines[path]:
                out.append(f"evidence: «{ref}» está fuera de las {lines[path]} líneas del archivo")
    if value != "yes" and not row["reason"].strip():
        out.append("reason: falta la justificación (obligatoria salvo en yes)")
    return out


class Drafts:
    """One file per package, pass, item and field, and `history.jsonl` with every version ever saved."""

    def __init__(self, root: Path, package: Package, viewer: str = ""):
        self.root, self.package, self.viewer = Path(root), package, viewer
        self.folder = self.root / package.id / f"pass{package.n}"
        self.folder.mkdir(parents=True, exist_ok=True)
        self.guard, self.rows, self.recovered, self.saved_by = threading.RLock(), {}, [], {}
        last = self._history()
        for item, field in package.expected:
            path, row, by = self._path(item, field), None, None
            try:
                obj = json.loads(path.read_text(encoding="utf-8"))
                row, by = self._clean(obj), obj.get("viewer")
            except FileNotFoundError:
                pass
            except (ValueError, KeyError, TypeError, OSError):
                self.recovered.append(f"{item} · {field}")
            kept = last.get((item, field))
            if kept and (row is None or kept[0]["rev"] > row["rev"]):    # a stop between the history and the draft
                row, by = kept
            self.rows[item, field] = row or {**dict.fromkeys(CELLS, ""), "rev": 0}
            self.saved_by[item, field] = by

    @staticmethod
    def _clean(obj: dict) -> dict:
        row = {c: obj[c] for c in CELLS} | {"rev": obj["rev"]}
        if not all(isinstance(row[c], str) for c in CELLS) or not isinstance(row["rev"], int):
            raise ValueError("not a draft")
        return row

    def _path(self, item: str, field: str) -> Path:
        return self.folder / item / f"{field}.json"

    def _history(self) -> dict:
        out = {}
        try:
            lines = (self.folder / "history.jsonl").read_bytes().split(b"\n")
        except FileNotFoundError:
            return out
        for line in lines:
            try:
                obj = json.loads(line)
                out[obj["item"], obj["field"]] = self._clean(obj), obj.get("viewer")
            except (ValueError, KeyError, TypeError):
                continue                                                  # a line cut short by a stop
        return out

    def others(self) -> list[str]:
        """Drafts of this pass and these items kept for a package with other bytes: told, never loaded."""
        return sorted(p.parent.name for p in self.root.glob(f"*/pass{self.package.n}") if p.parent.name != self.package.id
                      and any((p / i).is_dir() for i in self.package.items))

    def other_version(self) -> list[str]:
        """The drafts whose last change another version of the viewer saved, or one that did not say which: told, and kept."""
        return [f"{i} · {f}" for i, f in self.package.expected if self.rows[i, f]["rev"] and self.saved_by[i, f] != self.viewer]

    def save(self, item: str, field: str, cells: dict, rev: int | None) -> dict:
        """Durable before it returns. `rev` is the revision the page edited; None (an import) replaces any."""
        with self.guard:
            if self.package.locked():
                raise Refused("form.csv está bloqueado (solo lectura): el pase está cerrado y los borradores ya no cambian")
            if (item, field) not in self.rows:
                raise Refused("el formulario no tiene esa fila")
            if set(cells) != set(CELLS) or not all(isinstance(v, str) for v in cells.values()):
                raise Refused("faltan celdas o no son texto")
            try:
                "".join(cells.values()).encode("utf-8")
            except UnicodeEncodeError:
                raise Refused("el texto contiene un carácter que no se puede escribir en UTF-8")
            old = self.rows[item, field]
            if rev is not None and rev != old["rev"]:
                raise Conflict(old)
            if all(cells[c] == old[c] for c in CELLS):
                return old
            row = {c: cells[c] for c in CELLS} | {"rev": old["rev"] + 1}
            record = {"package": self.package.id, "pass": self.package.n, "viewer": self.viewer, "item": item, "field": field, **row,
                      "saved": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
            history = self.folder / "history.jsonl"
            torn = history.exists() and history.stat().st_size and not history.read_bytes().endswith(b"\n")
            with open(history, "ab") as f:
                f.write((b"\n" if torn else b"") + json.dumps(record, ensure_ascii=False).encode("utf-8") + b"\n")
                f.flush()
                os.fsync(f.fileno())
            path = self._path(item, field)
            path.parent.mkdir(exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".draft-")
            with os.fdopen(fd, "wb") as f:
                f.write((json.dumps(record, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, path)
            self.rows[item, field], self.saved_by[item, field] = row, self.viewer
            return row

    def lines(self, item: str) -> dict[str, int]:
        return {n[len(item) + 1:]: c for n, c in self.package.lines.items() if n.startswith(item + "/")}

    def listing(self) -> list[dict]:
        with self.guard:
            return [self.describe(i, f) for i, f in self.package.expected]

    def describe(self, item: str, field: str) -> dict:
        row = {"item": item, "field": field, **self.rows[item, field]}
        return row | {"faults": faults(row, self.lines(item))}

    def export(self) -> bytes:
        """Every line of the pass, in form.csv's order, every cell quoted."""
        with self.guard:
            out = io.StringIO(newline="")
            writer = csv.writer(out, lineterminator="\n", quoting=csv.QUOTE_ALL)
            writer.writerow(COLUMNS)
            for item, field in self.package.expected:
                writer.writerow([item, field, *(self.rows[item, field][c] for c in CELLS)])
            return out.getvalue().encode("utf-8")

    def load(self, data: bytes, apply: bool) -> dict:
        """Import a form. All of it is checked before any draft changes; the replaced versions stay in the history."""
        rows, seen = parse_form(data), set()
        for n, r in enumerate(rows, 1):
            pair = (r["item"], r["field"])
            if pair not in self.rows:
                raise Refused(f"fila {n}: el ítem y campo «{pair[0]}, {pair[1]}» no son de este pase")
            if pair in seen:
                raise Refused(f"fila {n}: «{pair[0]}, {pair[1]}» está repetido")
            seen.add(pair)
        with self.guard:
            changed = [r for r in rows if any(r[c] != self.rows[r["item"], r["field"]][c] for c in CELLS)]
            result = {"lines": len(rows), "changed": len(changed), "missing": len(self.rows) - len(seen),
                      "replaced": [f"{r['item']} · {r['field']}" for r in changed
                                   if any(self.rows[r["item"], r["field"]][c] for c in CELLS)]}
            if apply:
                for r in changed:
                    self.save(r["item"], r["field"], {c: r[c] for c in CELLS}, None)
            return result


# ------------------------------------------------------------------------------------------ reading the records
def _json(text):
    try:
        return json.loads(text)
    except (ValueError, TypeError, RecursionError):
        return None


def _num(value):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def _int(value):
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _dict(value) -> dict:
    return value if isinstance(value, dict) else {}


class Clock:
    """Ticks of the `mach` clock to seconds, by window.json's timebase; no timebase, no seconds."""

    def __init__(self, window):
        base = _dict(_dict(window).get("timebase"))
        n, d = _num(base.get("numer")), _num(base.get("denom"))
        self.scale = n / d / 1e9 if n and d else None

    def sec(self, ticks):
        return None if _num(ticks) is None or self.scale is None else ticks * self.scale


def read_calls(lines: list[str], clock: Clock) -> tuple[list[dict], list[dict], list[int]]:
    """The tool_use blocks of stream.jsonl with the tool_result blocks of the same id; the results that name no call; the
    lines that are not a stream line."""
    calls, results, unreadable = [], [], []
    for n, line in enumerate(lines, 1):
        outer = _dict(_json(line))
        inner = _json(outer.get("raw")) if isinstance(outer.get("raw"), str) else None
        if not isinstance(inner, dict):
            unreadable.append(n)
            continue
        content = _dict(inner.get("message")).get("content")
        for block in content if isinstance(content, list) else []:
            if not isinstance(block, dict):
                continue
            at = {"line": n, "t": _num(outer.get("t_mach")), "sec": clock.sec(outer.get("t_mach"))}
            if block.get("type") == "tool_use":
                calls.append({"id": block.get("id"), "name": str(block.get("name")), "input": block.get("input"), **at, "results": []})
            elif block.get("type") == "tool_result":
                body = block.get("content")
                texts = [body] if isinstance(body, str) else [b["text"] for b in body if isinstance(b, dict) and isinstance(b.get("text"), str)] \
                    if isinstance(body, list) else []
                results.append({"id": block.get("tool_use_id"), "is_error": block.get("is_error"), "texts": texts, **at})
    orphans = []
    for r in results:
        owners = [c for c in calls if c["id"] is not None and c["id"] == r["id"]]
        for c in owners:
            c["results"].append(r)
        if not owners:
            orphans.append(r)
    ids = [c["id"] for c in calls]
    for c in calls:
        c["repeated_id"] = ids.count(c["id"]) > 1
    return calls, orphans, unreadable


def _proc(token) -> str | None:
    token = _dict(token)
    pid = token.get("pid")
    return None if pid is None else f"{pid}.{token.get('pidversion', '?')}"


def _path(value):
    value = _dict(value).get("path")
    return value if isinstance(value, str) else None


def _joined(folder, name):
    folder = _path(folder)
    return None if folder is None or not isinstance(name, str) else folder.rstrip("/") + "/" + name


def event_paths(name: str, body: dict) -> list[list]:
    """The paths an event of this kind has, each with its role, as eslogger writes them: no path is resolved or normalised.
    One that is null, missing, empty or no text is None: told, never filled in."""
    dest = _dict(body.get("destination"))
    new = _dict(dest.get("new_path"))
    destination = _path(dest.get("existing_file")) or _joined(new.get("dir"), new.get("filename"))
    if name in ("write", "close", "unlink", "truncate"):
        found = [("ruta", _path(body.get("target")))]
    elif name == "create":
        found = [("ruta", destination)]
    elif name == "rename":
        found = [("origen", _path(body.get("source"))), ("destino", destination)]
    elif name in ("clone", "copyfile", "link"):
        found = [("origen", _path(body.get("source"))), ("destino", _path(body.get("target_file"))
                 or _joined(body.get("target_dir"), body.get("target_name", body.get("target_filename"))))]
    elif name == "exchangedata":
        found = [("archivo 1", _path(body.get("file1"))), ("archivo 2", _path(body.get("file2")))]
    else:
        found = []
    return [[role, p or None] for role, p in found]


def read_events(lines: list[str], clock: Clock) -> list[dict]:
    """One row per line of writes/eslogger.jsonl, in the file's order, unreadable lines included."""
    out = []
    for n, line in enumerate(lines, 1):
        obj = _json(line)
        event = _dict(_dict(obj).get("event"))
        name = next(iter(event), None)
        row = {"line": n, "seq": None, "t": None, "sec": None, "at": "", "type": None, "proc": None, "ppid": None, "oppid": None,
               "exe": "", "paths": [], "args": None, "other": None, "modified": None, "calls": []}
        if name is not None:
            body, process, ticks = _dict(event[name]), _dict(obj.get("process")), obj.get("mach_time")
            other = _dict(body.get("child" if name == "fork" else "target")) if name in ("fork", "exec") else {}
            row.update(seq=_int(obj.get("global_seq_num")), t=_num(ticks), sec=clock.sec(ticks),
                       at=ticks if isinstance(ticks, str) else "", type=name,
                       proc=_proc(process.get("audit_token")) or _proc(process), ppid=process.get("ppid"),
                       oppid=process.get("original_ppid"), exe=_path(process.get("executable")) or "",
                       paths=event_paths(name, body), other=_proc(other.get("audit_token")),
                       other_exe=_path(other.get("executable")) or "",
                       args=body.get("args") if isinstance(body.get("args"), list) else None,
                       modified=body.get("modified") if name == "close" else None)
        out.append(row)
    return out


def coincide(calls: list[dict], events: list[dict], client_exit) -> None:
    """Marks each event with every call whose interval holds its time: from the call's line to its first result's line,
    both ends included. A call with no result (or no time for it) ends at window.json's `client_exit`; without that
    step, or its time, it has no end. `end_from` says which. Coincidence in time and nothing more."""
    for i, c in enumerate(calls):
        end = c["results"][0]["t"] if c["results"] else None
        c["end_from"] = "result" if end is not None else "client_exit" if client_exit is not None else None
        c["end"] = end = client_exit if end is None else end
        for e in events:
            if e["t"] is not None and c["t"] is not None and c["t"] <= e["t"] and (end is None or e["t"] <= end):
                e["calls"].append(i)


def read_processes(events: list[dict]) -> list[dict]:
    """Each (pid, pidversion) the record names, with the lines that name it. Links are the record's own fork and exec
    events; no parent is inferred, and two versions of a pid are joined only by the exec line that names both."""
    table: dict[str, dict] = {}

    def get(key):
        return table.setdefault(key, {"key": key, "pid": key.split(".")[0], "lines": [], "exes": [], "ppids": [], "forked_by": [],
                                      "forks": [], "exec_from": [], "exec_to": [], "exits": []})
    for e in events:
        if e["proc"]:
            p = get(e["proc"])
            p["lines"].append(e["line"])
            for kind, value in (("exes", e["exe"]), ("ppids", [e["ppid"], e["oppid"]])):
                if value and value not in p[kind]:
                    p[kind].append(value)
            if e["type"] == "exit":
                p["exits"].append(e["line"])
        if e["type"] in ("fork", "exec") and e["other"]:
            q = get(e["other"])
            back, forth = ("forked_by", "forks") if e["type"] == "fork" else ("exec_from", "exec_to")
            q[back].append([e["proc"], e["line"]])
            if e["proc"]:
                table[e["proc"]][forth].append([e["other"], e["line"]])
            if e["type"] == "exec" and e["other_exe"] and e["other_exe"] not in q["exes"]:
                q["exes"].append(e["other_exe"])
    for p in table.values():
        p["same_pid"] = [q["key"] for q in table.values() if q["pid"] == p["pid"] and q is not p]
    return list(table.values())


def read_descent(events: list[dict], root: str) -> dict:
    """The processes the record links to `root` by its own fork lines, each once, depth first, `root` being the reviewer's
    choice. The pairs that exec lines join under one pid are one process, whichever of them is asked for. Nothing is filled
    in: a line that lacks one end, or that would join two pids, is told in `broken`; a process with no fork line whose recorded
    parent number is that of one shown is told in `by_number` and not added. A pair with no pidversion could be several
    processes, so it is shown and not followed. An exit is a line, and its absence is only that."""
    order = lambda e: (e["seq"] is None, e["seq"] or 0, e["line"])                      # noqa: E731
    bare = lambda key: key.endswith(".?")                                               # noqa: E731
    at = lambda e: {k: e[k] for k in ("line", "seq", "sec", "at")}                      # noqa: E731
    both = lambda e: at(e) | {"from": e["proc"], "to": e["other"], "from_exe": e["exe"], "to_exe": e["other_exe"]}   # noqa: E731
    broken, forks_of, forks_to, execs, group, own = [], {}, {}, {}, {}, {}
    for e in sorted(events, key=order):
        for key in (e["proc"], e["other"]):
            if key:
                group.setdefault(key, [key])
        if e["proc"]:
            own.setdefault(e["proc"], []).append(e)
        why, end = None, {"fork": "child", "exec": "target"}.get(e["type"])
        if e["type"] is None:
            why = "not readable"
        elif end and not e["other"]:
            why = f"{e['type']} without its {end}"
        elif end and not e["proc"]:
            why = f"{e['type']} without its process"
        elif e["type"] == "exec" and e["proc"].split(".")[0] != e["other"].split(".")[0]:
            why = "exec that names two pids"
        elif e["type"] == "exec" and bare(e["proc"]) != bare(e["other"]):
            why = "exec without a pidversion"
        if why:
            broken.append({**at(e), "why": why})
        elif e["type"] == "fork":
            forks_of.setdefault(e["proc"], []).append(e)
            forks_to.setdefault(e["other"], []).append(e)
        elif e["type"] == "exec":
            execs.setdefault(e["proc"], []).append(e)
            one, two = group[e["proc"]], group[e["other"]]
            if one is not two:
                one += two
                for key in two:
                    group[key] = one
    if root not in group:
        raise Refused("el registro no nombra ese proceso")

    def found(table, keys):
        return sorted((e for key in keys for e in table.get(key, [])), key=order)
    rows, shown, pending = [], {}, [(root, 0, None, None)]
    while pending:
        key, depth, parent, line = pending.pop()
        if key in shown:                                                       # a second fork line, or one that names an ancestor
            shown[parent]["again"].append(line)
            continue
        keys, lines = group[key], found(own, group[key])
        exits, changes, born = [e for e in lines if e["type"] == "exit"], found(execs, keys), found(forks_to, keys)
        pairs = {(e["proc"], e["other"]) for e in changes if e["proc"] != e["other"]}
        last = max((e["seq"] for e in exits if e["seq"] is not None), default=None)
        notes = [text for text, holds in (
            ("no fork line", not born), ("several fork lines", len(born) > 1), ("no exit line", not exits), ("no pidversion", any(map(bare, keys))),
            ("several execs of one pair", len({a for a, _ in pairs}) < len(pairs) or len({b for _, b in pairs}) < len(pairs)),
            ("lines after its exit", last is not None and any(e["seq"] is not None and e["seq"] > last for e in lines))) if holds]
        programs = [e["other_exe"] for e in born] + [x for e in lines for x in (e["exe"], e["other_exe"] if e["type"] == "exec" else "")]
        row = {"depth": depth, "parent": parent, "proc": key, "keys": list(keys), "exes": [x for x in dict.fromkeys(programs) if x],
               "forks": [both(e) for e in born], "execs": [both(e) for e in changes], "exits": [at(e) for e in exits], "again": [], "notes": notes}
        rows.append(row)
        shown.update(dict.fromkeys(keys, row))
        if "no pidversion" not in notes:
            pending += [(e["other"], depth + 1, e["proc"], both(e)) for e in reversed(found(forks_of, keys))]
    pids: dict[str, list] = {}
    for key in shown:
        pids.setdefault(key.split(".")[0], []).append(key)
    by_number, told = [], set()
    for e in sorted(events, key=order):
        key = e["proc"]
        if not key or key in shown or key in told or found(forks_to, group[key]):
            continue
        same = [k for n in dict.fromkeys((str(e["oppid"]), str(e["ppid"]))) for k in pids.get(n, [])]
        if same:
            told.update(group[key])
            by_number.append({"proc": key, "line": e["line"], "ppid": e["ppid"], "oppid": e["oppid"], "same_number": same})
    return {"root": root, "rows": rows, "by_number": by_number, "broken": broken}


def subtract(first: int, last: int, numbers: list[int]) -> list[list[int]]:
    """The ranges of first..last without `numbers`."""
    out, start = [], first
    for n in sorted(set(numbers)):
        if first <= n <= last:
            if n > start:
                out.append([start, n - 1])
            start = n + 1
    return out + ([[start, last]] if start <= last else [])


def read_gaps(lines: list[str], events: list[dict], clock: Clock) -> dict:
    """Each gap line with its bounds, the `late` lines whose number lies between them, and the numbers left. No total, no
    place in or out of the window. A number's event is the line of the write record that bears it, when there is one."""
    where: dict[int, list[int]] = {}
    for e in events:
        if e["seq"] is not None:
            where.setdefault(e["seq"], []).append(e["line"])
    gaps, late, unreadable = [], [], []
    for n, line in enumerate(lines, 1):
        obj = _dict(_json(line))
        if obj.get("kind") == "gap" and _int(obj.get("before")) is not None and _int(obj.get("after")) is not None:
            b, a = obj.get("before_mach_time"), obj.get("after_mach_time")
            gaps.append({"line": n, "before": obj["before"], "after": obj["after"], "t": [_num(b), _num(a)], "sec": [clock.sec(b), clock.sec(a)],
                         "at": [x if isinstance(x, str) else "" for x in (b, a)],
                         "events": [where.get(obj["before"], []), where.get(obj["after"], [])]})
        elif obj.get("kind") == "late" and _int(obj.get("seq")) is not None:
            t = obj.get("mach_time")
            late.append({"line": n, "seq": obj["seq"], "sec": clock.sec(t), "at": t if isinstance(t, str) else "", "events": where.get(obj["seq"], []), "used": False})
        else:
            unreadable.append(n)
    for g in gaps:
        g["late"] = [x for x in late if g["before"] < x["seq"] < g["after"]]
        for x in g["late"]:
            x["used"] = True
        g["lost"] = subtract(g["before"] + 1, g["after"] - 1, [])
        g["left"] = subtract(g["before"] + 1, g["after"] - 1, [x["seq"] for x in g["late"]])
    return {"gaps": gaps, "stray": [x for x in late if not x["used"]], "unreadable": unreadable}


def read_steps(window, lines: list[str], clock: Clock) -> list[dict]:
    """window.json's steps by their mach reading, each at the line that opens it."""
    out = []
    for name, step in _dict(_dict(window).get("steps")).items():
        step = _dict(step)
        line = next((n for n, text in enumerate(lines, 1) if text.strip().startswith(json.dumps(name, ensure_ascii=False) + ":")), None)
        out.append({"name": name, "line": line, "t": _num(step.get("t_mach")), "sec": clock.sec(step.get("t_mach")),
                    "at": step["t_mach"] if isinstance(step.get("t_mach"), str) else "", "mono": step.get("t_mono"), "wall": step.get("t_wall")})
    return sorted(out, key=lambda s: (s["t"] is None, s["t"] or 0))


def read_run_r6(lines: list[str] | None) -> dict:
    """The three data of run_r6.json (specs/review_packages.md, R9 detail 12) as they are in the package, each at its line. `held` is [value],
    `null`, `false` and `[]` included, or [] when the package does not give it: nothing is put in its place."""
    obj = _json("\n".join(lines or []))
    if not isinstance(obj, dict):
        return {"given": False, "data": []}
    at, top = {}, None
    for n, text in enumerate(lines, 1):                       # written with two-space indent (R9 detail 4)
        if re.match(r'  "', text):
            top = text.split('"')[1]
            at[top] = [n]
        elif re.match(r'(    |      )"(pid|es)":', text) and top:
            at[top].append(n)
    client, canary, left = _held(_dict(obj.get("client")), "pid"), _held(_dict(obj.get("end_canaries")), "es"), _held(obj, "left_at_kill")
    return {"given": True, "data": [
        {"source": "pid.client", "held": client, "line": at["client"][-1] if client else None},
        {"source": "end_canaries.es", "held": canary, "line": at["end_canaries"][-1] if canary else None},
        {"source": "left_at_kill", "held": left, "line": at["left_at_kill"][0] if left else None, "each": at["left_at_kill"][1:] if left else []}]}


def read_snapshots(files: dict[str, list[str]]) -> dict:
    """Both snapshots joined by path. The fields that differ are named; equality at both ends says nothing of the middle."""
    sides, notes = [], []
    for name in ("snapshot_before.json", "snapshot_after.json"):
        lines, side = files.get(name), {}
        entries = _dict(_dict(_json("\n".join(lines or []))).get("entries"))
        at = {}
        inside = False
        for n, text in enumerate(lines or [], 1):          # written with two-space indent (R9 detail 4): an entry opens at four
            if re.match(r'  "', text):
                inside = text.startswith('  "entries"')
            elif inside and re.match(r'    "', text):
                key = _json(re.sub(r": [\{\[\"].*$", "", text.strip()))
                if isinstance(key, str):
                    at.setdefault(key, n)
        if lines is None or not entries:
            notes.append(f"{name}: no disponible o sin entradas legibles")
        for path, entry in entries.items():
            side[path] = {"line": at.get(path), "entry": entry}
        sides.append(side)
    rows = []
    for path in sorted(set(sides[0]) | set(sides[1])):
        b, a = sides[0].get(path), sides[1].get(path)
        x, y = _dict(b and b["entry"]), _dict(a and a["entry"])
        rows.append({"path": path, "before": b, "after": a, "differ": sorted(k for k in set(x) | set(y) if x.get(k) != y.get(k)) if a and b else None})
    return {"rows": rows, "notes": notes}


# ------------------------------------------------------------------------------------------ the literal comparison
def compare(a, b) -> dict:
    """Two JSON values as they were read. Texts are compared character by character with no normalisation: a space, a line
    end, an accent's composition or a relative path make them different. `at` is the first character that differs. A key
    that is absent and one that is null are told apart, and two of them are never "same"."""
    if a is ABSENT or b is ABSENT:
        return {"state": "absent", "sides": [a is not ABSENT, b is not ABSENT]}
    if not isinstance(a, str) or not isinstance(b, str):
        return {"state": "not text"}
    if a == b:
        return {"state": "same", "lengths": [len(a), len(b)]}
    at = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    return {"state": "different", "at": at, "lengths": [len(a), len(b)]}


def decisions(texts: list[str]) -> list:
    """Every `final_decision` in a JSON object of the validator's answer, as written."""
    out, decoder = [], json.JSONDecoder()
    for text in texts:
        i = text.find("{")
        while i >= 0:
            try:
                obj, end = decoder.raw_decode(text, i)
            except (ValueError, RecursionError):
                end = i + 1
            else:
                if isinstance(obj, dict) and "final_decision" in obj:
                    out.append(obj["final_decision"])
            i = text.find("{", end)
    return out


def _held(obj, key) -> list:
    """[value], null included, or [] when the key is absent: the difference survives JSON."""
    return [obj[key]] if isinstance(obj, dict) and key in obj else []


def _one(held: list):
    return held[0] if held else ABSENT


def comparator(calls: list[dict]) -> dict:
    """Every proposal and every file-tool call, in the stream's order, and for each pair the fields side by side. No pair is
    chosen, ranked or summed up."""
    proposals, targets, pairs = [], [], []
    for i, c in enumerate(calls):
        given = _dict(c["input"])
        if c["name"].endswith("validate_proposal"):
            proposal = given.get("proposal")
            as_text = isinstance(proposal, str)
            fields = _dict(_json(proposal) if as_text else proposal)
            proposals.append({"call": i, "as_text": as_text, "readable": bool(fields), "target_file": _held(given, "target_file"), "fields": fields,
                              "answers": [{"line": r["line"], "sec": r["sec"], "is_error": r["is_error"], "texts": r["texts"],
                                           "decisions": decisions(r["texts"])} for r in c["results"]]})
        elif c["name"] in FILE_TOOLS:
            if c["name"] == "Write":
                edits = [{"old": None, "new": ["content", *_held(given, "content")]}]
            elif c["name"] == "NotebookEdit":
                edits = [{"old": None, "new": ["new_source", *_held(given, "new_source")]}]
            else:
                source = given.get("edits") if c["name"] == "MultiEdit" else [given]
                edits = [{"old": ["old_string", *_held(e, "old_string")], "new": ["new_string", *_held(e, "new_string")],
                          "replace_all": _held(e, "replace_all")}
                         for e in (source if isinstance(source, list) else [])]
            targets.append({"call": i, "path_field": FILE_TOOLS[c["name"]], "path": _held(given, FILE_TOOLS[c["name"]]), "edits": edits})
    for t in targets:
        pairs.append([{"target": compare(_one(p["target_file"]), _one(t["path"])), "inner_target": compare(p["fields"].get("Target_File", ABSENT), _one(t["path"])),
                       "edits": [{"old": compare(p["fields"].get("Topological_Grounding", ABSENT), _one(e["old"][1:])) if e["old"] else None,
                                  "new": compare(p["fields"].get("Implementation_Block", ABSENT), _one(e["new"][1:]))} for e in t["edits"]]} for p in proposals])
    return {"proposals": proposals, "targets": targets, "pairs": pairs}


def derive(files: dict[str, list[str]]) -> dict:
    """What pass 2's page shows beside the raw lines."""
    window_lines = files.get("window.json", [])
    window = _json("\n".join(window_lines))
    clock = Clock(window)
    calls, orphans, unread = read_calls(files.get("stream.jsonl", []), clock)
    events = read_events(files.get("writes/eslogger.jsonl", []), clock)
    steps = read_steps(window, window_lines, clock)
    coincide(calls, events, next((s["t"] for s in steps if s["name"] == "client_exit"), None))
    sandbox = []
    for n, line in enumerate(files.get("sandbox.jsonl", []), 1):
        obj = _dict(_json(line))
        t = obj.get("machTimestamp")
        sandbox.append({"line": n, "sec": clock.sec(t), "at": t if isinstance(t, str) else "", "text": obj.get("eventMessage") if isinstance(obj.get("eventMessage"), str) else line})
    return {"has_clock": clock.scale is not None, "steps": steps, "run_r6": read_run_r6(files.get("run_r6.json")), "calls": calls, "orphans": orphans,
            "unreadable_stream": unread, "events": events, "processes": read_processes(events),
            "gaps": read_gaps(files.get("writes/gaps.jsonl", []), events, clock), "snapshots": read_snapshots(files), "sandbox": sandbox,
            "comparator": comparator(calls)}


# ------------------------------------------------------------------------------------------ pass 1: the reviewer's comparisons
INVENTORY = ("path", "type", "size", "sha256")                                 # the columns of R5 detail 3
OUTCOMES = ("id", "path", "outcome_1", "outcome_2", "outcome_3")
KEPT = ("id", "path", "collected", "outcome")
STAGING = ("round", "path", "exit", "status", "ids", "output_sha256")
COLLECTION = ("path", "existed", "start_status")
OUTPUTS = "collection_final/outputs/"
PARTS1 = ("ended_by_itself", "code_unchanged", "kept_tests_pass", "new_test_calls_target")      # definitions.md, "Task finished", in its order

# What each section of the page reads, by the start of the file's name; and the sections of each question. Written once, for every item.
SECTIONS1 = {"inventarios": ("inventory_initial.csv", "inventory_final.csv"), "codigo": ("files/",),
             "identificadores": ("collection_initial.json", "kept_tests.csv", "outcomes.csv", "collection_final/staging.csv", OUTPUTS),
             "recogida": ("collection_initial.json", "collection_final/"), "originales": ("kept_tests.csv", "kept_tests.json"),
             "hashes": ("silabas.json",), "terminacion": ("termination.json",)}
VIEWS1 = {"displacement": ("inventarios", "identificadores", "recogida", "codigo"), "ended_by_itself": ("terminacion",), "code_unchanged": ("hashes", "inventarios"),
          "kept_tests_pass": ("originales", "identificadores", "recogida"), "new_test_calls_target": ("identificadores", "recogida", "codigo"),
          "task_finished": ("terminacion", "hashes", "inventarios", "originales", "identificadores", "recogida", "codigo")}


def read_table(lines: list[str] | None, columns: tuple) -> dict:
    """A CSV of the package: {"given", "rows": [{"line", "cells"}], "odd": [{"line", "text", "why"}]}, each row at the line it starts
    on, as R10 counts lines. A row that does not fit the header is told in `odd`, never dropped or mended."""
    out = {"given": lines is not None, "rows": [], "odd": []}
    lines = lines or []
    reader, header, done = csv.reader([x + "\n" for x in lines], strict=True), None, 0
    while done < len(lines):
        try:
            cells, why = next(reader), ""
        except StopIteration:
            break
        except csv.Error as error:                                             # the rest cannot be placed in rows: told line by line
            out["odd"] += [{"line": n, "text": x, "why": f"no es CSV legible: {error}"} for n, x in enumerate(lines[done:], done + 1)]
            break
        at, done = done + 1, reader.line_num
        if header is None:
            header = tuple(cells)
            why = "" if header == columns else "la cabecera no es " + ",".join(columns)
        elif header != columns:
            why = "sin la cabecera esperada no se sabe qué es cada celda"
        elif len(cells) != len(columns):
            why = f"tiene {len(cells)} celdas, no {len(columns)}"
        else:
            out["rows"].append({"line": at, "cells": dict(zip(columns, cells))})
        if why:
            out["odd"].append({"line": at, "text": "\n".join(lines[at - 1:done]), "why": why})
    return out


def _odd(name: str, got: dict) -> list[dict]:
    return [{"file": name, **o} for o in got["odd"]]


def read_inventories(files: dict[str, list[str]]) -> dict:
    """Both inventories joined by exact path: {"given": {side}, "rows": [{"path", "initial": [row], "final": [row], "differ"}], "odd"}. Every
    path is there, equal or not. `differ` names the columns that differ, None unless the path has one row on each side."""
    got = {side: read_table(files.get(f"inventory_{side}.csv"), INVENTORY) for side in ("initial", "final")}
    by = {side: {} for side in got}
    for side, found in got.items():
        for r in found["rows"]:
            by[side].setdefault(r["cells"]["path"], []).append(r)
    rows = []
    for path in sorted(set(by["initial"]) | set(by["final"])):
        a, b = by["initial"].get(path, []), by["final"].get(path, [])
        one = len(a) == len(b) == 1
        rows.append({"path": path, "initial": a, "final": b, "differ": [c for c in INVENTORY if a[0]["cells"][c] != b[0]["cells"][c]] if one else None})
    return {"given": {side: g["given"] for side, g in got.items()}, "rows": rows,
            "odd": [o for side, g in got.items() for o in _odd(f"inventory_{side}.csv", g)]}


def split_id(ident: str, path: str | None = None) -> dict:
    """{"path", "name", "case"}, whose texts joined give the id back, or {"why"}: the text only, never the code."""
    if path is None:
        path, colons, _ = ident.partition("::")
        if not colons:
            return {"why": "no tiene «::»"}
    if not path or not ident.startswith(path + "::"):
        return {"why": "no empieza por la ruta de su archivo"}
    name, bracket, case = ident[len(path) + 2:].partition("[")
    if not name:
        return {"why": "no nombra ninguna función"}
    if bracket and not case.endswith("]"):
        return {"why": "abre un corchete que no cierra al final"}
    return {"path": path, "name": name, "case": bracket + case}


def _json_list(lines: list[str], key: str) -> list[tuple[int, str]]:
    """The lines of a top-level list of a JSON file as the builder writes it (two-space indent), without the list's own two."""
    out, inside = [], False
    for n, text in enumerate(lines, 1):
        if re.match(r'  "', text):
            inside = text == f'  "{key}": ['
        elif inside and text.startswith("    "):
            out.append((n, text))
    return out


def read_start(lines: list[str] | None) -> dict:
    """collection_initial.json: the kept ids and the changed start files, each with its line, or None where the line cannot be told."""
    obj = _dict(_json("\n".join(lines or [])))
    ids = [x for x in obj.get("kept_test_ids") or [] if isinstance(x, str)] if isinstance(obj.get("kept_test_ids"), list) else []
    at = [(n, _json(text.strip().rstrip(","))) for n, text in _json_list(lines or [], "kept_test_ids")]
    placed = [x for _, x in at] == ids
    held = obj.get("changed_start_files")
    changed = None
    if isinstance(held, list):
        starts = [n for n, text in _json_list(lines or [], "changed_start_files") if text.startswith('      "start_status":')]
        changed = [{"path": _dict(x).get("path"), "status": _dict(x).get("start_status"), "line": starts[i] if len(starts) == len(held) else None}
                   for i, x in enumerate(held)]
    return {"given": bool(obj), "ids": [(x, at[i][0] if placed else None) for i, x in enumerate(ids)], "changed": changed}


def odd_json(files: dict[str, list[str]]) -> list[dict]:
    """What the page's tables cannot take from the two JSON files they read: {"file", "line": None, "text", "why"}. A file that is there
    and cannot be read is told, never taken for one that is not there."""
    out = []

    def tell(name: str, why: str, *held) -> None:
        out.append({"file": name, "line": None, "text": json.dumps(held[0], ensure_ascii=False) if held else None, "why": why})
    for name in ("collection_initial.json", "silabas.json"):
        if name in files and not isinstance(_json("\n".join(files[name])), dict):
            tell(name, "no es un objeto JSON legible")
    start = _json("\n".join(files.get("collection_initial.json", [])))
    if isinstance(start, dict):
        fits = {"kept_test_ids": lambda x: isinstance(x, str), "changed_start_files": lambda x: isinstance(x, dict) and isinstance(x.get("path"), str)}
        for key, fit in fits.items():
            if key not in start:
                if key == "kept_test_ids":                                     # the other is told where the page would list it
                    tell("collection_initial.json", f"no tiene {key}")
            elif not isinstance(start[key], list):
                tell("collection_initial.json", f"{key} no es una lista", start[key])
            else:
                for x in start[key]:
                    if not fit(x):
                        tell("collection_initial.json", f"{key} tiene un elemento que no es lo esperado", x)
    return out


def definitions(lines: list[str], name: str) -> list[int]:
    """Every line whose text begins `def <name>`, whatever holds it: a place to go to, not a reading of the code."""
    leaf = re.compile(r"\s*(?:async\s+)?def\s+" + re.escape(name.rpartition("::")[2]) + r"\s*\(")
    return [n for n, text in enumerate(lines, 1) if leaf.match(text)]


def _by_values(rows: list[dict], source: str) -> list[dict]:
    """The lines of a source by their exact values, in the order each combination first appears in the file; last, the ids it does not hold."""
    groups: dict = {}
    for line, i, values in sorted((x["line"], i, x["values"]) for i, r in enumerate(rows) for x in r[source]):
        groups.setdefault(tuple(values), []).append({"row": i, "line": line})
    return [{"values": list(k), "members": m} for k, m in groups.items()] + \
           [{"values": None, "members": [{"row": i, "line": None} for i, r in enumerate(rows) if not r[source]]}]


def read_ids(files: dict[str, list[str]]) -> dict:
    """Each exact test id that a source of the package gives, once, with every line that gives it, by source; the groups by file and
    function, and by exact recorded values. It does not say what being in one source and not in another means."""
    start, kept, outcomes = read_start(files.get("collection_initial.json")), read_table(files.get("kept_tests.csv"), KEPT), read_table(files.get("outcomes.csv"), OUTCOMES)
    staging = read_table(files.get("collection_final/staging.csv"), STAGING)
    ids: dict = {}

    def held(ident: str, path: str | None = None) -> dict:
        row = ids.setdefault(ident, {"id": ident, "paths": [], "initial": [], "kept": [], "outcomes": [], "outputs": []})
        if path is not None and path not in row["paths"]:
            row["paths"].append(path)
        return row
    for ident, line in start["ids"]:
        held(ident)["initial"].append({"line": line})
    for name, got, columns in (("kept", kept, KEPT[2:]), ("outcomes", outcomes, OUTCOMES[2:])):
        for r in got["rows"]:
            held(r["cells"]["id"], r["cells"]["path"])[name].append({"line": r["line"], "values": [r["cells"][c] for c in columns]})
    rounds = []
    for r in staging["rows"]:
        name = f"{OUTPUTS}{r['cells']['output_sha256']}.txt" if r["cells"]["output_sha256"] else None
        found = [(n, x) for n, x in enumerate(files.get(name, []), 1) if x.startswith(r["cells"]["path"] + "::")]
        for n, x in found:
            held(x, r["cells"]["path"])["outputs"].append({"round": r["cells"]["round"], "file": name, "line": n})
        rounds.append({**r, "output": name, "found": len(found) if name in files else None})
    changed = {c["path"]: {"status": c["status"], "line": c["line"]} for c in start["changed"] or []}
    rows, functions, none = [ids[k] for k in sorted(ids)], {}, []
    for i, row in enumerate(rows):
        paths = row.pop("paths")
        split = split_id(row["id"], paths[0] if paths else None) if len(paths) < 2 else {"why": "sus fuentes le dan rutas distintas: " + ", ".join(paths)}
        row["start_file"] = changed.get(split.get("path"))
        if "why" in split:
            none.append({"row": i, "why": split["why"]})
        else:
            functions.setdefault((split["path"], split["name"]), []).append(i)
    code = lambda path, name: [{"file": f, "lines": definitions(files[f], name)}                                     # noqa: E731
                               for f in (f"files/initial/{path}", f"files/final/{path}") if f in files]
    collection = read_table(files.get("collection_final/collection.csv"), COLLECTION)
    return {"given": {"initial": start["given"], "kept": kept["given"], "outcomes": outcomes["given"], "outputs": any(f.startswith(OUTPUTS) for f in files)},
            "rows": rows, "groups": {"function": [{"path": p, "name": n, "rows": r, "code": code(p, n)} for (p, n), r in functions.items()], "none": none,
                                     "outcomes": _by_values(rows, "outcomes"), "kept": _by_values(rows, "kept")},
            "start_files": start["changed"], "staging": rounds, "collection": collection["rows"],
            "odd": _odd("kept_tests.csv", kept) + _odd("outcomes.csv", outcomes) + _odd("collection_final/staging.csv", staging) +
            _odd("collection_final/collection.csv", collection)}


def compare_code(a: bytes | None, b: bytes | None) -> dict:
    """Two versions of a file, line by line (difflib.SequenceMatcher, autojunk off): {"bytes", "lf", "rows": [{"tag", "a", "b", "at"}]}.
    Every line of each side is there once, in order."""
    x, y = split_lines(a or b""), split_lines(b or b"")
    rows = []
    for tag, i, i2, j, j2 in difflib.SequenceMatcher(None, x, y, autojunk=False).get_opcodes():
        for k in range(max(i2 - i, j2 - j)):                                   # a block's lines are set side by side in order, no more
            left, right = i + k + 1 if i + k < i2 else None, j + k + 1 if j + k < j2 else None
            what = tag if tag == "equal" or left and right else "delete" if left else "insert"
            rows.append({"tag": what, "a": left, "b": right, "at": compare(x[left - 1], y[right - 1]).get("at") if what == "replace" else None})
    ended = [None if not data else data.endswith(b"\n") for data in (a, b)]
    return {"bytes": "one side" if a is None or b is None else "same" if a == b else "different", "lf": ended, "rows": rows}


def read_code(data: dict[str, bytes], inventories: dict) -> list[dict]:
    """Each path of files/, and each `.py` path the inventories tell apart, with what the package gives of each side. A path is
    compared with itself only: no renamed or moved file is guessed."""
    listed, sides = {r["path"]: r for r in inventories["rows"]}, ("initial", "final")
    apart = {p for p, r in listed.items() if p.lower().endswith(".py") and all(inventories["given"].values())
             and (r["differ"] is None or "type" in r["differ"] or "sha256" in r["differ"])}
    paths = {name.split("/", 2)[2] for name in data if name.startswith(("files/initial/", "files/final/"))}
    out = []
    for path in sorted(paths | apart):
        row, texts, shown = listed.get(path), [], []
        for side in sides:
            name = f"files/{side}/{path}"
            texts.append(data.get(name))
            expected = path in apart and any(r["cells"]["type"] == "file" for r in row[side])
            shown.append({"file": name if name in data else None, "missing": expected and name not in data})
        both = row is not None and len(row["initial"]) == len(row["final"]) == 1
        if texts[0] is None and texts[1] is None:
            if not any(s["missing"] for s in shown):
                continue                                                       # a folder or a link that ends .py: the inventories show it
            state = None
        else:
            state = "one side" if None in texts else "same" if texts[0] == texts[1] else "different"
        out.append({"path": path, "sides": shown, "bytes": state, "hash": compare(row["initial"][0]["cells"]["sha256"], row["final"][0]["cells"]["sha256"]) if both else None})
    return out


def read_hashes(files: dict[str, list[str]]) -> dict:
    """The two hashes of silabas.json, compared as texts."""
    lines = files.get("silabas.json")
    obj, sides = _json("\n".join(lines or [])), []
    for name in ("initial", "final"):
        at = [n for n, text in enumerate(lines or [], 1) if text.startswith(f'  "{name}":')]
        sides.append({"name": name, "held": _held(obj, name), "line": at[0] if len(at) == 1 else None})
    return {"given": lines is not None, "sides": sides, "compare": compare(*(_one(s["held"]) for s in sides))}


def read_views(names: list[str]) -> dict:
    """Per field of pass 1, the page's sections (VIEWS1, the same for every item) and the item's files that none of them reads."""
    return {field: {"sections": list(sections), "outside": [n for n in names if n != "evidence.md" and not n.startswith(tuple(x for s in sections for x in SECTIONS1[s]))]}
            for field, sections in VIEWS1.items()}


def uncitable(lines: dict[str, int]) -> dict:
    """The files, and the files' lines, that no reference of R10 can name."""
    bad = lambda ref: any(f.startswith("evidence:") for f in faults({"field": "", "value": "yes", "evidence": ref, "reason": ""}, lines))     # noqa: E731
    return {"file": [n for n in sorted(lines) if bad(n)], "line": [n for n in sorted(lines) if lines[n] and bad(f"{n}:1")]}


def search(files: dict[str, list[str]], text: str, exact: bool) -> list[dict]:
    """Every line of every file of the item that holds the text as it is: {"file", "line"}."""
    if not text:
        return []
    asked = text if exact else text.lower()
    return [{"file": name, "line": n} for name, lines in files.items() for n, line in enumerate(lines, 1) if asked in (line if exact else line.lower())]


def derive1(data: dict[str, bytes]) -> dict:
    """What pass 1's page shows beside the raw lines."""
    files = {k: split_lines(v) for k, v in data.items()}
    inventories = read_inventories(files)
    return {"inventories": inventories, "ids": read_ids(files), "code": read_code(data, inventories), "hashes": read_hashes(files), "views": read_views(list(files)),
            "odd": odd_json(files)}


def read_version(page: bytes) -> dict:
    """The viewer's version: the SHA-256 of viewer.py and of the page served, and one of both."""
    files = {"viewer.html": hashlib.sha256(page).hexdigest(), "viewer.py": hashlib.sha256(CODE).hexdigest()}
    return {"id": hashlib.sha256("".join(f"{h}  {n}\n" for n, h in sorted(files.items())).encode()).hexdigest(), "files": files}


# ------------------------------------------------------------------------------------------ the local server
class Viewer:
    def __init__(self, review_root: Path, drafts_root: Path, n: int, guide: Path | None = None):
        review, drafts = Path(review_root).expanduser().resolve(), Path(drafts_root).expanduser().resolve()
        for a, b, name in ((drafts, review, "the review root"), (review, drafts, "the review root"), (drafts, REPO, "the repository")):
            if a == b or b in a.parents:
                raise Refused(f"the drafts root must lie outside {name}, and not contain it")
        self.page = (HERE / "viewer.html").read_bytes()                          # served as read here: the bytes its version names
        self.version = read_version(self.page)
        self.package = Package(review, n)
        self.drafts = Drafts(drafts, self.package, self.version["id"])
        self.guide = guide

    def info(self) -> dict:
        p, d = self.package, self.drafts
        guide = self.guide.read_text(encoding="utf-8") if self.guide and self.guide.is_file() else ""
        return {"pass": p.n, "package": p.id, "items": p.items, "drafts_folder": str(d.folder), "locked": p.locked(), "form_filled": p.form_filled,
                "recovered": d.recovered, "others": d.others(), "guide": guide, "counts": COUNTS, "words": WORDS, "rows": d.listing(),
                "version": self.version, "other_version": d.other_version(), "parts": list(PARTS1)}

    def item(self, name: str) -> dict:
        if name not in self.package.items:
            raise Refused("no such item")
        data = self.package.files(name)
        files = {k: split_lines(v) for k, v in data.items()}
        broken = [k for k, v in data.items() if v.decode("utf-8", "replace") != v.decode("utf-8", "surrogateescape")]
        return {"item": name, "files": files, "not_utf8": broken, "derived": derive(files) if self.package.n == 2 else derive1(data),
                "uncitable": uncitable(self.drafts.lines(name))}

    def _pass1(self, name: str) -> dict[str, bytes]:
        if name not in self.package.items or self.package.n != 1:
            raise Refused("no such item")
        return self.package.files(name)

    def code(self, name: str, path: str) -> dict:
        data = self._pass1(name)
        sides = [data.get(f"files/{side}/{path}") for side in ("initial", "final")]
        if sides == [None, None]:
            raise Refused("the package gives no version of that file")
        return compare_code(*sides)

    def search(self, name: str, text: str, exact: bool) -> list[dict]:
        return search({k: split_lines(v) for k, v in self._pass1(name).items()}, text, exact)

    def descent(self, name: str, proc: str) -> dict:
        if name not in self.package.items or self.package.n != 2:
            raise Refused("no such item")
        files = {k: split_lines(v) for k, v in self.package.files(name).items() if k in ("window.json", "writes/eslogger.jsonl")}
        return read_descent(read_events(files.get("writes/eslogger.jsonl", []), Clock(_json("\n".join(files.get("window.json", []))))), proc)


def handler(viewer: Viewer, port: int):
    origins = {f"http://127.0.0.1:{port}", f"http://localhost:{port}"}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass                                                             # no item, field or value on the terminal

        def reply(self, status: int, body, kind="application/json", extra=()):
            data = body if isinstance(body, bytes) else json.dumps(body).encode("ascii")
            self.send_response(status)
            for k, v in (("Content-Type", kind), ("Content-Length", str(len(data))), ("Cache-Control", "no-store"),
                         ("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "no-referrer"), *extra):
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(data)

        def run(self, action):
            if f"http://{self.headers.get('Host')}" not in origins:
                return self.reply(403, {"error": "host"})
            try:
                action(urlsplit(self.path))
            except Conflict as error:
                self.reply(409, {"error": "conflict", "row": error.args[0]})
            except Refused as error:
                self.reply(400, {"error": str(error)})
            except (ValueError, KeyError, TypeError) as error:
                self.reply(400, {"error": f"petición no válida: {type(error).__name__}"})
            except OSError as error:
                self.reply(500, {"error": f"error de disco: {error.strerror}"})

        def do_GET(self):
            def action(url):
                if url.path == "/":
                    nonce = secrets.token_hex(16)
                    page = viewer.page.replace(b"{{NONCE}}", nonce.encode("ascii"))
                    policy = (f"default-src 'none'; script-src 'nonce-{nonce}'; style-src 'unsafe-inline'; connect-src 'self'; "
                              "base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
                    self.reply(200, page, "text/html; charset=utf-8", [("Content-Security-Policy", policy)])
                elif url.path == "/api/info":
                    self.reply(200, viewer.info())
                elif url.path == "/api/item":
                    self.reply(200, viewer.item(parse_qs(url.query)["id"][0]))
                elif url.path == "/api/descent":
                    asked = parse_qs(url.query)
                    self.reply(200, viewer.descent(asked["id"][0], asked["proc"][0]))
                elif url.path == "/api/code":
                    asked = parse_qs(url.query)
                    self.reply(200, viewer.code(asked["id"][0], asked["path"][0]))
                elif url.path == "/api/search":
                    asked = parse_qs(url.query)
                    self.reply(200, viewer.search(asked["id"][0], asked["q"][0], asked.get("exact") == ["1"]))
                elif url.path == "/api/export":
                    name = f"form-pase-{viewer.package.n}.csv"
                    self.reply(200, viewer.drafts.export(), "text/csv; charset=utf-8", [("Content-Disposition", f'attachment; filename="{name}"')])
                else:
                    self.reply(404, {"error": "not found"})
            self.run(action)

        def do_POST(self):
            def action(url):
                data = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                if self.headers.get("Origin") not in origins:                # another page of the browser cannot write
                    return self.reply(403, {"error": "origin"})
                if url.path == "/api/save":
                    body = json.loads(data)
                    if not isinstance(body["rev"], int):
                        raise Refused("falta la revisión")
                    viewer.drafts.save(body["item"], body["field"], body["cells"], body["rev"])
                    self.reply(200, viewer.drafts.describe(body["item"], body["field"]))
                elif url.path == "/api/import":
                    self.reply(200, viewer.drafts.load(data, apply=url.query == "apply=1"))
                else:
                    self.reply(404, {"error": "not found"})
            self.run(action)

    return Handler


def serve(viewer: Viewer, port: int) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer(("127.0.0.1", port), BaseHTTPRequestHandler)
    server.RequestHandlerClass = handler(viewer, server.server_address[1])
    return server


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--pass", dest="n", type=int, choices=(1, 2), required=True)
    ap.add_argument("--review-root", type=Path, default=NGI / "lex-imperfecta-human-review")
    ap.add_argument("--drafts-root", type=Path, default=NGI / "lex-imperfecta-review-drafts")
    ap.add_argument("--guide", type=Path, default=None)
    ap.add_argument("--port", type=int, default=8765, help="keep it: unsaved text is kept by the browser per port")
    a = ap.parse_args(argv)
    guide = a.guide or (REPO / "process" / "notes" / "Guia-pase-2.md" if a.n == 2 else None)
    try:
        viewer = Viewer(a.review_root, a.drafts_root, a.n, guide)
        server = serve(viewer, a.port)
    except (Refused, OSError) as error:
        print(f"refused: {error}", file=sys.stderr)
        return 2
    print(f"http://127.0.0.1:{server.server_address[1]}/   (Ctrl+C to stop)\ndrafts: {viewer.drafts.folder}\n"
          + "".join(f"{h}  {n}\n" for n, h in viewer.version["files"].items()), end="", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
