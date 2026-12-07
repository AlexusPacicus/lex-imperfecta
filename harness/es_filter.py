#!/usr/bin/env python3
"""Filters the output of eslogger for one attempt (specs/harness.md, R7; from harness/poc/es_filter.py).

The proof of concept's filter plus R7's gap list (D1): every gap in global_seq_num, whatever the
event and before any filtering, goes to --gaps as one JSON line {"kind": "gap", "before": n, "after": m,
"before_time", "before_mach_time", "after_time", "after_mach_time"}; a number that arrives after its
gap was written gets {"kind": "late", "seq", "time", "mach_time"}. With no gap the file stays empty.

The proof of concept's text follows.

    sudo eslogger create write close rename unlink clone truncate copyfile link exchangedata fork exec exit \
        | python3 es_filter.py --work <work> --out <eslogger.jsonl> --stats <stats.jsonl> \
                               --canary <canary> --ready <ready> --end-canary <end> --ended <ended>

Keeps, byte for byte, every line that is
  * a file event (create write close rename unlink clone truncate copyfile link exchangedata) with a
    path under --work, or
  * a process event (fork exec exit), whatever its process.
Drops the rest.

Two canaries, files outside --work that a child process of the harness writes (as Claude Code is a child
of the harness), tell the harness where the filter is: an event on --canary makes the filter create
--ready (the capture is live end to end), and an event on --end-canary makes it create --ended
(everything before it has been read). Neither is kept. The harness writes both from a child process in a
new session (setsid), the way it launches Claude Code. Each --probe NAME=PATH is another canary, written
by another kind of process (the harness itself; a child in the harness's own process group): whether
eslogger reports each one goes into the final stats (probes_seen). In the first two PoC attempts (B1,
B2) no canary written from the harness's process group arrived.

Diagnostics: every line that names a canary's file name, whatever its path, goes to --debug (at most
50 lines), and the final stats count the lines that came in by event type.

Measurement, written to --stats as one JSON object per second and one final object:
lines and bytes in and out, lines that failed to parse, the lag between an event's own time and the
moment the filter read it, lines with escaped slashes (\\/), and gaps in global_seq_num (events
eslogger did not deliver). The final object has the totals and the rates.

Standard library only. Exits on end of input, SIGTERM or SIGINT, after flushing.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import signal
import sys
import time
from datetime import datetime, timezone

FILE_EVENTS = {"create", "write", "close", "rename", "unlink", "clone", "truncate", "copyfile", "link", "exchangedata"}
PROCESS_EVENTS = {"fork", "exec", "exit"}
PROCESS_MARKERS = (b'"fork"', b'"exec"', b'"exit"')
SEQ = re.compile(rb'"global_seq_num"\s*:\s*(\d+)')
TIME = re.compile(rb'"time"\s*:\s*"([^"]+)"')
MACH = re.compile(rb'"mach_time"\s*:\s*(\d+)')
ETYPE = re.compile(rb'"event_type"\s*:\s*(\d+)')
DEBUG_NEEDLES = (b"es_canary", b"es_end_canary")
# NAME=value with a secret-looking name, anywhere inside an argument (Claude Code's sandbox wrapper passes
# its proxy password inside the `sh -c "env ..."` string); the value is replaced, the name kept.
SECRET_ARG = re.compile(r"\b([A-Z][A-Z0-9_]*(?:TOKEN|SECRET|PASSWORD|PASSWD|API_?KEY|ACCESS_KEY|PRIVATE_KEY|CREDENTIAL)"
                        r"[A-Z0-9_]*)=(?!<REDACTED>)([^\s'\"\\]+)", re.I)
DATA_VOLUME = "/System/Volumes/Data"


def norm(path: str) -> str:
    """The same file through the firmlink: /System/Volumes/Data/Users/... is /Users/..."""
    return path[len(DATA_VOLUME):] if path.startswith(DATA_VOLUME + "/") else path


def parse_time(text: str) -> float | None:
    """Seconds since the epoch from eslogger's ISO 8601 time (nanoseconds are cut to microseconds)."""
    try:
        t = text.rstrip("Z")
        if "." in t:
            head, frac = t.split(".", 1)
            t = f"{head}.{frac[:6]}"
        return datetime.fromisoformat(t).replace(tzinfo=timezone.utc).timestamp()
    except ValueError:
        return None


def file_paths(name: str, ev: dict) -> list[str]:
    """Every path a file event names, as eslogger reports it."""
    def path(f):
        return f.get("path") if isinstance(f, dict) else None

    def destination(e):
        d = e.get("destination") or {}
        if "existing_file" in d:
            return path(d["existing_file"])
        np = d.get("new_path")
        if isinstance(np, dict):
            base = path(np.get("dir"))
            if base is not None:
                return base.rstrip("/") + "/" + str(np.get("filename", ""))
        return None

    out: list[str | None] = []
    if name in ("write", "close", "unlink", "truncate"):
        out.append(path(ev.get("target")))
    elif name == "create":
        out.append(destination(ev))
    elif name == "rename":
        out += [path(ev.get("source")), destination(ev)]
    elif name in ("clone", "copyfile", "link"):
        out.append(path(ev.get("source")))
        out.append(path(ev.get("target_file")))          # copyfile onto an existing file
        base = path(ev.get("target_dir"))
        leaf = ev.get("target_name", ev.get("target_filename"))
        if base is not None and leaf:
            out.append(base.rstrip("/") + "/" + str(leaf))
    elif name == "exchangedata":
        out += [path(ev.get("file1")), path(ev.get("file2"))]
    return [p for p in out if p]


def event_clocks(line: bytes) -> dict:
    """The `time` and `mach_time` of an eslogger line, as written."""
    tm, mt = TIME.search(line), MACH.search(line)
    return {"time": tm.group(1).decode() if tm else None, "mach_time": int(mt.group(1)) if mt else None}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--stats", required=True)
    ap.add_argument("--canary", required=True)
    ap.add_argument("--ready", required=True)
    ap.add_argument("--end-canary", required=True)
    ap.add_argument("--ended", required=True)
    ap.add_argument("--probe", action="append", default=[], help="NAME=PATH, repeatable")
    ap.add_argument("--debug", default=None)
    ap.add_argument("--gaps", default=None, help="R7: gaps.jsonl")
    a = ap.parse_args()

    work = os.path.realpath(a.work).rstrip("/")
    canary, end_canary = os.path.realpath(a.canary), os.path.realpath(a.end_canary)
    probes = {os.path.realpath(v.split("=", 1)[1]): v.split("=", 1)[0] for v in a.probe}
    probes_seen = {name: False for name in probes.values()}
    debug = open(a.debug, "wb") if a.debug else None
    debug_lines = 0
    type_counts: dict[int, int] = {}
    type_names: dict[int, str] = {}
    data_volume_paths = 0
    # A create names its directory and its file apart, so a canary is looked for by its file name.
    needles = [work.encode(), work.replace("/", "\\/").encode()]

    class Stop(Exception):
        pass

    def on_signal(signum, frame):
        raise Stop()

    signal.signal(signal.SIGTERM, on_signal)
    signal.signal(signal.SIGINT, on_signal)

    out = open(a.out, "wb")
    stats = open(a.stats, "w", encoding="utf-8")
    t0 = time.time()
    totals = {"in": 0, "out": 0, "in_bytes": 0, "out_bytes": 0, "parse_errors": 0, "escaped_slash_lines": 0,
              "seq_gaps": 0, "seq_missing": 0, "lines_without_seq": 0}
    bucket = dict.fromkeys(("in", "out", "in_bytes", "out_bytes", "parse_errors", "seq_missing"), 0)
    bucket_lag_max = 0.0
    bucket_start = int(t0)
    max_in_per_s = 0
    last_seq = None
    last_line = b""
    missing: list[list[int]] = []        # ranges [first, last] of numbers not yet arrived
    gaps = open(a.gaps, "w", encoding="utf-8") if a.gaps else None
    ready_done = ended_done = False
    last_flush = t0
    stdin = sys.stdin.buffer

    def flush_bucket(now: float) -> None:
        nonlocal bucket, bucket_lag_max, bucket_start, max_in_per_s
        rec = {"second": bucket_start, **bucket, "lag_max_s": round(bucket_lag_max, 3)}
        stats.write(json.dumps(rec) + "\n")
        stats.flush()
        max_in_per_s = max(max_in_per_s, bucket["in"])
        bucket = dict.fromkeys(bucket, 0)
        bucket_lag_max = 0.0
        bucket_start = int(now)

    stopped_by = "end of input"
    try:
        loop = True
        while loop:
            line = stdin.readline()
            if not line:
                break
            now = time.time()
            if int(now) != bucket_start:
                flush_bucket(now)
            n = len(line)
            totals["in"] += 1
            totals["in_bytes"] += n
            bucket["in"] += 1
            bucket["in_bytes"] += n
            if b"\\/" in line:
                totals["escaped_slash_lines"] += 1
            m = SEQ.search(line)
            if m:
                seq = int(m.group(1))
                if gaps is not None:
                    if last_seq is not None and seq > last_seq + 1:
                        before, after = event_clocks(last_line), event_clocks(line)
                        gaps.write(json.dumps({"kind": "gap", "before": last_seq, "after": seq,
                                               "before_time": before["time"], "before_mach_time": before["mach_time"],
                                               "after_time": after["time"], "after_mach_time": after["mach_time"]}) + "\n")
                        gaps.flush()
                        missing.append([last_seq + 1, seq - 1])
                    elif last_seq is not None and seq <= last_seq and any(lo <= seq <= hi for lo, hi in missing):
                        gaps.write(json.dumps({"kind": "late", "seq": seq, **event_clocks(line)}) + "\n")
                        gaps.flush()
                if last_seq is not None and seq > last_seq + 1:
                    totals["seq_gaps"] += 1
                    totals["seq_missing"] += seq - last_seq - 1
                    bucket["seq_missing"] += seq - last_seq - 1
                if last_seq is None or seq > last_seq:
                    last_seq = seq
                    last_line = line
            else:
                totals["lines_without_seq"] += 1

            if debug is not None and debug_lines < 50 and any(dn in line for dn in DEBUG_NEEDLES):
                try:
                    dobj = json.loads(line)
                    dex = (dobj.get("event") or {}).get("exec")
                    if isinstance(dex, dict):
                        dex.pop("env", None)
                    debug.write((json.dumps(dobj, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8"))
                except ValueError:
                    debug.write(b'{"unparsed": true}\n')
                debug.flush()
                debug_lines += 1
            et = ETYPE.search(line)
            if et:
                num = int(et.group(1))
                type_counts[num] = type_counts.get(num, 0) + 1
                if num not in type_names:
                    try:
                        type_names[num] = next(iter(json.loads(line)["event"]))
                    except (ValueError, KeyError, TypeError, StopIteration):
                        type_names[num] = "?"
            has_path = any(nd in line for nd in needles) or any(dn in line for dn in DEBUG_NEEDLES)
            if not has_path and not any(mk in line for mk in PROCESS_MARKERS):
                continue
            try:
                obj = json.loads(line)
                name = next(iter(obj["event"]))
            except (ValueError, KeyError, TypeError, StopIteration):
                totals["parse_errors"] += 1
                bucket["parse_errors"] += 1
                continue
            keep = False
            if name in PROCESS_EVENTS:
                keep = True
            elif name in FILE_EVENTS and has_path:
                for p in file_paths(name, obj["event"][name]):
                    if p.startswith(DATA_VOLUME + "/"):
                        data_volume_paths += 1
                        p = norm(p)
                    if p in probes:
                        probes_seen[probes[p]] = True
                    elif p == canary and not ready_done:
                        open(a.ready, "w").write(f"{now}\n")
                        ready_done = True
                    elif p == end_canary and not ended_done:
                        out.flush()
                        open(a.ended, "w").write(f"{now}\n")
                        ended_done = True
                    elif p == work or p.startswith(work + "/"):
                        keep = True
            if keep:
                if name == "exec":
                    # The environment of every exec on the machine carries secrets (in the PoC: the
                    # session's OAuth token, an OpenAI key, the desktop app's tokens). Never kept; args stay.
                    ex = obj["event"]["exec"]
                    if isinstance(ex, dict):
                        args = ex.get("args") or []
                        masked = [SECRET_ARG.sub(lambda m: m.group(1) + "=<REDACTED>", a) if isinstance(a, str) else a
                                  for a in args]
                        if "env" in ex or masked != args:
                            ex.pop("env", None)
                            if args:
                                ex["args"] = masked   # Claude Code's sandbox wrapper passes its proxy password
                            line = (json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
                            n = len(line)
                out.write(line)
                totals["out"] += 1
                totals["out_bytes"] += n
                bucket["out"] += 1
                bucket["out_bytes"] += n
                tm = TIME.search(line)
                if tm:
                    t_ev = parse_time(tm.group(1).decode())
                    if t_ev is not None:
                        bucket_lag_max = max(bucket_lag_max, now - t_ev)
            if now - last_flush > 0.2:
                out.flush()
                last_flush = now

    except Stop:
        stopped_by = "signal"

    end = time.time()
    flush_bucket(end)
    out.flush()
    out.close()
    if gaps is not None:
        gaps.close()
    duration = max(end - t0, 1e-9)
    final = {"final": True, **totals, "duration_s": round(duration, 3),
             "rate_in_per_s": round(totals["in"] / duration, 1), "rate_out_per_s": round(totals["out"] / duration, 1),
             "max_in_per_s": max_in_per_s, "ready_seen": ready_done, "end_seen": ended_done,
             "probes_seen": probes_seen, "debug_lines": debug_lines, "data_volume_paths": data_volume_paths,
             "in_by_event_type": {f"{n} {type_names.get(n, '?')}": c for n, c in sorted(type_counts.items())},
             "stopped_by": stopped_by}
    stats.write(json.dumps(final) + "\n")
    stats.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
