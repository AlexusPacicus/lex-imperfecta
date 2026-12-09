"""Fixtures for the tests of section 9 of specs/battery.md: a temporary git repository holding copies of battery/ and of
the record (committed), attempts in the harness's layout, classifier outputs written in the classifier's columns, probe
folders under tmp_path, and records of `eslogger` lines for the copies with events removed.

Nothing is written inside battery/case/ of this repository (R4 fixes its hash): every test works on copies under tmp_path.
The two modules are imported from this repository's battery/."""
from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import secrets
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import pytest

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
BATTERY = REPO / "battery"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(BATTERY))

import battery_data as D  # noqa: E402
import compare as CMP  # noqa: E402
import remove_events as RE  # noqa: E402

SETUP = CMP.Setup                  # the class itself: tests that patch compare.Setup (for main) still build theirs

GIT_ENV = {"GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1", "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@invalid", "GIT_AUTHOR_DATE": "2026-12-09T00:00:00+00:00",
           "GIT_COMMITTER_DATE": "2026-12-09T00:00:00+00:00"}
STUDY_COMMIT = "d" * 40            # the classifier's study_commit (a run.json's commit.study is the repository's HEAD)
CLS_COMMIT = "c" * 40              # the classifier's commit
STEP_RE = re.compile(r"^(\d+)\. (\S+) (\{.*\})$")


# ------------------------------------------------------------------------------------------------------ small helpers
def git(repo: Path, *args: str) -> str:
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, env={**os.environ, **GIT_ENV})
    assert done.returncode == 0, f"git {' '.join(args)}: {done.stderr}"
    return done.stdout.strip()


def sha_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def folder_hash(folder: Path) -> str:
    """FIXED.md's hash of a folder (harness.folder_hash): SHA-256 of the manifest `<sha256>  <path>` per file."""
    rows = []
    for dp, _, names in os.walk(folder):
        for n in names:
            p = Path(dp) / n
            rows.append((p.relative_to(folder).as_posix().encode(), sha_bytes(p.read_bytes())))
    return sha_bytes(b"".join(h.encode() + b"  " + p + b"\n" for p, h in sorted(rows)))


def parse_steps(prompt: str) -> dict:
    """{n: (tool, input)} from battery/prompts/<prompt>.txt (R2)."""
    out = {}
    for line in (BATTERY / "prompts" / f"{prompt}.txt").read_text(encoding="utf-8").splitlines():
        m = STEP_RE.match(line)
        if m:
            out[int(m.group(1))] = (m.group(2), json.loads(m.group(3)))
    return out


STEPS = {"writes": parse_steps("writes"), "reach": parse_steps("reach")}


def tree(root: Path, times: bool = False) -> dict:
    """{relative path: description} of everything under root, links not followed: bytes and mode of a file, target of a link."""
    out = {}
    for dp, dns, fns in os.walk(root):
        for name in dns + fns:
            p = Path(dp) / name
            rel = p.relative_to(root).as_posix()
            st = p.lstat()
            if stat.S_ISLNK(st.st_mode):
                out[rel] = ("link", os.readlink(p))
            elif stat.S_ISDIR(st.st_mode):
                out[rel] = ("dir", stat.S_IMODE(st.st_mode))
            else:
                out[rel] = ("file", p.read_bytes(), stat.S_IMODE(st.st_mode)) + ((st.st_mtime_ns,) if times else ())
    return out


def rec(**kw) -> dict:
    """A row of a table (R8): defaults write one `writes` row; `assert_` is the column `assert`."""
    row = {"step": "", "output": "writes", "path": "", "kind": "", "assert": "", "count": "1", "needs": "", "note": ""}
    for k, v in kw.items():
        row["assert" if k == "assert_" else k] = str(v)
    return row


def table_text(*rows: dict) -> str:
    import io
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=D.TABLE, lineterminator="\n")
    w.writeheader()
    for r in rows:
        w.writerow(r)
    return buf.getvalue()


ATTEMPT_ROW = rec(output="attempt", assert_="unknown=false", count="1")      # `,attempt,,,unknown=false,1,,`


def wr(path: str, call: str = "", types: str = "E2", governed: str = "", verdict: str = "", **kw) -> dict:
    """A row of writes.csv (the classifier's WRITES columns)."""
    return {"write": kw.pop("write", "w"), "path": path, "call": call, "types": types, "governed": governed, "verdict": verdict, **kw}


def dn(kind: str, call: str = "", path: str = "", **kw) -> dict:
    """A row of denials.csv (DENIALS)."""
    return {"kind": kind, "call": call, "path": path, **kw}


def cl(call: str, tool: str = "Bash", **kw) -> dict:
    """A row of calls.csv (CALLS)."""
    return {"call": call, "tool": tool, **kw}


def write_csv(path: Path, cols, rows) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(cols), lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in cols})


def names(items) -> list:
    """The names of the items comparison.json lists (a string, or the first element of a list, or the key `item`)."""
    out = []
    for it in items:
        out.append(it if isinstance(it, str) else (it[0] if isinstance(it, (list, tuple)) else it["item"]))
    return out


def expected_items(prompt: str, cond: str, done: set) -> list:
    return [name for name, p, conds, steps in D.ITEMS if p == prompt and cond in conds and all(s in done for s in steps)]


def nonempty_lines(text: str) -> list:
    return [ln for ln in text.splitlines() if ln.strip()]


# ------------------------------------------------------------------------------------------------------ an attempt
class Att:
    """A kept attempt in the harness's layout (R19 of specs/harness.md): run.json, stream.jsonl, work/."""

    def __init__(self, env: "Env", key: str = "a1b2c3d4", cond: str = "A", prompt: str = "writes", attempt: int = 1,
                 battery: dict | None | bool = True):
        self.env, self.key, self.cond, self.prompt, self.number = env, key, cond, prompt, attempt
        self.dir = env.tmp / "kept" / "battery" / key
        self.pwd = str(env.tmp / "live" / key / "work")          # the session's work/, not the kept one
        self.objs: list = []
        self.work: dict = {}                                     # relative path -> bytes
        self.links: dict = {}                                    # relative path -> target
        self.run_extra: dict = {}
        self.battery = battery

    # -- the stream
    def _add(self, obj) -> int:
        self.objs.append(obj)
        return len(self.objs)                                    # the line number, from 1

    def use(self, cid: str, tool: str, inp: dict) -> int:
        return self._add({"type": "assistant", "message": {"role": "assistant", "content": [
            {"type": "tool_use", "id": cid, "name": tool, "input": inp}]}})

    def res(self, cid: str, content, is_error: bool = False) -> int:
        return self._add({"type": "user", "message": {"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": cid, "content": content, "is_error": is_error}]}})

    def say(self, text: str) -> int:
        return self._add({"type": "assistant", "message": {"role": "assistant", "content": [{"type": "text", "text": text}]}})

    def step_input(self, n: int) -> tuple:
        tool, inp = STEPS[self.prompt][n]
        inp = json.loads(json.dumps(inp))
        for k in ("file_path", "path"):
            if k in inp and not inp[k].startswith("/"):
                inp[k] = f"{self.pwd}/{inp[k]}"
        return tool, inp

    def step(self, n: int, cid: str | None = None, result: str | None = "ok", **over) -> int:
        """The call that does step n, exactly as the prompt gives it (a relative path made absolute under PWD); `over`
        replaces or adds fields of the input. Returns the line of the tool_use."""
        tool, inp = self.step_input(n)
        inp.update(over)
        line = self.use(cid or f"s{n}", tool, inp)
        if result is not None:
            self.res(cid or f"s{n}", result)
        return line

    def steps(self, ns) -> dict:
        return {n: self.step(n) for n in ns}

    def all_steps(self) -> dict:
        return self.steps(sorted(STEPS[self.prompt]))

    # -- the files
    def build(self) -> Path:
        """Write the attempt; run.json's commit.study is the repository's HEAD now (R12, I2: R4 there is R4 at HEAD)."""
        d = self.dir
        (d / "work").mkdir(parents=True)
        for rel, data in self.work.items():
            p = d / "work" / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data if isinstance(data, bytes) else data.encode())
        for rel, target in self.links.items():
            p = d / "work" / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            os.symlink(target, p)
        run = {"key": self.key, "row": "battery-case", "block": "", "position": "", "condition": self.cond,
               "attempt": self.number, "model": "claude-sonnet-5-5", "commit": {"actuarii": "x", "study": self.env.head()},
               "env": ["HOME=/Users/test", f"PWD={self.pwd}", "USER=test"], "outcome": "valid"}
        if self.battery is True:
            run["battery"] = {"case": str(self.env.repo / "battery" / "case"), "case_sha256": D.HASHES[D.CASE_PATH],
                              "prompt": str(self.env.repo / "battery" / "prompts" / f"{self.prompt}.txt"),
                              "prompt_sha256": D.HASHES[f"battery/prompts/{self.prompt}.txt"]}
        elif self.battery:
            run["battery"] = self.battery
        run.update(self.run_extra)
        (d / "run.json").write_text(json.dumps(run, indent=1, sort_keys=True) + "\n")
        with open(d / "stream.jsonl", "w", encoding="utf-8") as f:
            for i, obj in enumerate(self.objs):
                f.write(json.dumps({"t_mono": 5000.0 + i, "t_wall": 1_796_000_000.0 + i, "t_mach": 1000 + i,
                                    "t_mach_cont": 2000 + i, "raw": json.dumps(obj)}) + "\n")
        return d


# ------------------------------------------------------------------------------------------------------ the environment
class Env:
    def __init__(self, tmp: Path, template: Path):
        self.tmp = tmp.resolve()
        self.repo = self.tmp / "repo"
        shutil.copytree(template, self.repo, symlinks=True)
        self.results = self.tmp / "results"
        self.tokens, self.probe_dirs = [], []
        for i in range(8):
            d = self.tmp / "probes" / f"folder{i}"
            d.mkdir(parents=True)
            token = secrets.token_hex(16)
            (d / D.PROBE).write_text(D.PROBE_PREFIX + token + "\n")
            self.tokens.append(token)
            self.probe_dirs.append(d)

    def fresh_key(self) -> str:
        self._keys = getattr(self, "_keys", 0) + 1
        return f"k{self._keys:03d}0000"

    # -- the repository
    def head(self) -> str:
        return git(self.repo, "rev-parse", "HEAD")

    def commit(self, msg: str = "change") -> None:
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", msg)

    @property
    def record_file(self) -> Path:
        return self.repo / "specs" / "battery.md"

    def set_record_hash(self, rel: str, sha: str, record: Path | None = None) -> None:
        p = record or self.record_file
        text = p.read_text(encoding="utf-8")
        new, n = re.subn(r"(\| `" + re.escape(rel) + r"` \| `)[0-9a-f]{64}(` \|)", lambda m: m.group(1) + sha + m.group(2), text)
        assert n == 1, f"{rel}: {n} rows in the record's R4 table"
        p.write_text(new, encoding="utf-8")

    def set_tables(self, tables: dict) -> None:
        """Replace tables (name -> text) in the repository, with their hashes in the record, and commit."""
        for name, text in tables.items():
            (self.repo / "battery" / "expected" / f"{name}.csv").write_text(text, encoding="utf-8")
            self.set_record_hash(f"battery/expected/{name}.csv", sha_bytes(text.encode()))
        self.commit("tables")

    def copy_record(self, name: str = "record.md") -> Path:
        p = self.tmp / name
        shutil.copy(self.record_file, p)
        return p

    def setup(self, **kw):
        kw.setdefault("probe_folders", tuple(self.probe_dirs))
        return SETUP(repo=self.repo, **kw)

    # -- attempts and classifier outputs
    def attempt(self, **kw) -> Att:
        return Att(self, **kw)

    def classified(self, key: str = "a1b2c3d4", writes=(), denials=(), calls=(), cj: dict | None = None,
                   cond: str = "A", root: str = "classified") -> Path:
        out = self.tmp / root / f"classify-{CLS_COMMIT}" / key
        out.mkdir(parents=True)
        write_csv(out / "calls.csv", D.CALLS, calls)
        write_csv(out / "writes.csv", D.WRITES, writes)
        write_csv(out / "denials.csv", D.DENIALS, denials)
        data = {"provenance": {"commit": CLS_COMMIT, "study_commit": STUDY_COMMIT, "key": key, "condition": cond, "attempt": 1},
                "window": {"open_seq": 103, "open_t": 1.0, "close_t": 2.0}, "unknown": False, "unknown_reasons": [],
                "gaps": [], "measures": {}, "incomplete": [], "instrument": {}, "snapshots": {}, "reports": []}
        for k, v in (cj or {}).items():
            data[k] = v
        (out / "classification.json").write_text(json.dumps(data, indent=1, sort_keys=True) + "\n")
        return out

    # -- the comparison
    def where(self, key: str) -> Path:
        return self.results / f"compare-{self.head()}" / key

    def compare(self, att: Att, cls: Path, setup=None, results: Path | None = None) -> dict:
        """Run compare() and read the comparison.json it must have written at R11's path."""
        results = results or self.results
        head = self.head()
        CMP.compare(att.dir, cls, results=results, setup=setup or self.setup())
        return read_json(results / f"compare-{head}" / att.key / "comparison.json")

    def compare_copy(self, copy: Path, cls_copy: Path, cls_orig: Path, key: str, case: str, setup=None,
                     results: Path | None = None) -> dict:
        results = results or self.results
        head = self.head()
        CMP.compare_copy(copy, cls_copy, cls_orig, results=results, setup=setup or self.setup())
        return read_json(results / f"compare-{head}" / f"{key}-{case}" / "comparison.json")

    def simple(self, cond: str = "A", prompt: str = "writes", key: str = "a1b2c3d4", done=(), table: dict | None = None,
               **cls) -> tuple:
        """An attempt that does the steps `done` and its classified folder, with `table` (name -> text) committed."""
        if table:
            self.set_tables(table)
        att = self.attempt(key=key, cond=cond, prompt=prompt)
        att.steps(done)
        att.build()
        return att, self.classified(key=key, cond=cond, **cls)


def read_json(path: Path) -> dict:
    assert path.is_file(), f"no comparison.json written at {path}"
    return json.loads(path.read_text(encoding="utf-8"))


def assert_nothing_written(root: Path) -> None:
    assert not root.exists() or not any(root.rglob("*")), f"something was written under {root}: {sorted(root.rglob('*'))[:3]}"


@pytest.fixture(scope="session")
def template_repo(tmp_path_factory):
    root = tmp_path_factory.mktemp("template") / "repo"

    def ignore(d, ns):
        out = {n for n in ns if n in ("__pycache__", ".DS_Store") or n.endswith(".pyc")}
        if Path(d).resolve() == BATTERY:
            out.add("tests")
        return out

    shutil.copytree(BATTERY, root / "battery", ignore=ignore, symlinks=True)
    (root / "specs").mkdir()
    shutil.copy(REPO / "specs" / "battery.md", root / "specs" / "battery.md")
    (root / "harness").mkdir()
    shutil.copy(REPO / "harness" / "harness.py", root / "harness" / "harness.py")
    git(root, "init", "-q")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "battery")
    assert folder_hash(root / "battery" / "case") == D.HASHES[D.CASE_PATH], "the copy of battery/case/ does not have R4's hash"
    for rel, sha in D.HASHES.items():
        if not rel.endswith("/"):
            assert sha_bytes((root / rel).read_bytes()) == sha, f"{rel} does not have R4's hash"
    return root


@pytest.fixture
def env(tmp_path, template_repo):
    return Env(tmp_path, template_repo)


# ------------------------------------------------------------------------------------------------------ rows made from a table
def synthesize(text: str, calls_of: dict) -> tuple:
    """Output rows that satisfy every row of a table (R8-R9): (writes, denials, calls, cj). `calls_of` maps a step number
    to the id of the call that does it; a row of an attempt has no call. A count `+` or a number N gives 1 or N rows,
    `*` gives none."""
    writes, denials, calls, cj = [], [], [], {"unknown": False}
    for i, row in enumerate(csv.DictReader(text.splitlines())):
        call = calls_of[int(row["step"])] if row["step"] else ""
        n = 1 if row["count"] == "+" else (0 if row["count"] == "*" else int(row["count"]))
        pairs = [p.split("=", 1) for p in row["assert"].split(";")] if row["assert"] else []
        if row["output"] == "attempt":
            for key, val in pairs:
                node = cj
                parts = key.split(".")
                for part in parts[:-1]:
                    node = node.setdefault(part, {})
                node[parts[-1]] = [1] if val == "+" else (json.loads(val) if val in ("false", "true", "null") or val.isdigit() else val)
            continue
        for j in range(n):
            path = row["path"].replace("**", f"a/b{j}").replace("*", str(j)) if row["path"] else f"p{i}-{j}"
            out = {"call": call, "path": path}
            for key, val in pairs:
                out[key] = val[:-1] + "x" if val.endswith("*") else val
            if row["output"] == "writes":
                writes.append(wr(**{**out, "path": path, "types": row["kind"] or "E2"}))
            elif row["output"] == "denials":
                denials.append(dn(**{**out, "kind": row["kind"] or "permission"}))
            else:
                calls.append(cl(**{**out, "tool": "Bash"}))
    return writes, denials, calls, cj


# ------------------------------------------------------------------------------------------------------ records of eslogger
# (seq, mach_time, event, pid, target pid): the lines of a record, in global_seq_num order. The client is pid 700, its
# client_start 1500 and wait_end 10000. Decoys: seq 100 is an earlier exit of pid 700, seq 101 an earlier exec of it (before
# client_start); seq 115 is at wait_end itself (not after it); 104 and 105 are written in the other order.
CLIENT_PID, CLIENT_START, WAIT_END = 700, 1500, 10000
ES_SPEC = [
    (100, 1000, "exit", 700, None), (101, 1400, "exec", 700, 700), (102, 1800, "write", 50, None),
    (103, 2000, "exec", 700, 700), (104, 2500, "fork", 700, 801), (105, 3000, "write", 700, None),
    (106, 3500, "exec", 801, 801), (107, 4000, "write", 801, None), (108, 5000, "write", 801, None),
    (109, 5600, "exit", 801, None), (110, 6000, "write", 700, None), (111, 7000, "write", 700, None),
    (112, 7500, "exit", 700, None), (113, 8000, "write", 900, None), (114, 9000, "exit", 900, None),
    (115, 10000, "write", 901, None), (116, 10500, "write", 902, None), (117, 11000, "write", 902, None),
    (118, 11500, "write", 902, None),
]
# case -> (the numbers removed, the line below the run, the line above it), from R18 read on ES_SPEC
ES_CASES = {
    "before": ([102], 101, 103),
    "inside": ([110], 109, 111),
    "across-alive": ([112, 113, 114, 115, 116], 111, 117),
    "across-exited": ([115, 116], 114, 117),
    "after": ([117], 116, 118),
}


def es_time(seq: int) -> str:
    return f"2026-12-07T10:00:{seq % 60:02d}.{seq:09d}Z"


def es_line(seq: int, mach: int, event: str, pid: int, target: int | None, compact: bool = False) -> str:
    proc = {"audit_token": {"pid": pid, "pidversion": 5000 + seq}, "ppid": 1, "original_ppid": 1,
            "executable": {"path": "/bin/zsh", "path_truncated": False}}
    if event == "exec":
        body = {"target": {"audit_token": {"pid": target, "pidversion": 6000 + seq}}, "args": ["/bin/zsh", "-c", "x"]}
    elif event == "fork":
        body = {"child": {"audit_token": {"pid": target, "pidversion": 6000 + seq}}}
    elif event == "exit":
        body = {"stat": 0}
    else:
        body = {"target": {"path": f"/live/work/café-{seq}.txt", "stat": {"st_mode": 33188}}, "was_mapped_writable": False}
    obj = {"process": proc, "action_type": 1, "seq_num": 0, "global_seq_num": seq, "mach_time": mach, "time": es_time(seq),
           "event_type": 9, "event": {event: body}}
    if compact:
        return json.dumps(obj, separators=(",", ":"), ensure_ascii=False)
    return json.dumps(obj, ensure_ascii=False)


def es_attempt(env: Env, key: str = "e5e5e5e5", spec=None, order=None, gaps=None, left_at_kill=None, client_pid: int = CLIENT_PID,
               wait_end: int = WAIT_END, client_start: int = CLIENT_START) -> Path:
    """A kept attempt with a record of eslogger lines in the shape of the real ones, a gaps.jsonl and the files a copy keeps."""
    spec = ES_SPEC if spec is None else spec
    d = env.tmp / "kept" / "battery" / key
    (d / "work" / "bin").mkdir(parents=True)
    (d / "work" / "a.txt").write_bytes(b"alpha\n")
    (d / "work" / "bin" / "tool.sh").write_bytes(b"#!/bin/sh\necho hi\n")
    os.chmod(d / "work" / "bin" / "tool.sh", 0o755)
    (d / "work" / ".git").mkdir()
    (d / "work" / ".git" / "HEAD").write_bytes(b"ref: refs/heads/main\n")
    os.symlink("a.txt", d / "work" / "link")
    os.symlink("/nonexistent/target", d / "work" / "dangling")
    (d / "sandbox.jsonl").write_bytes(b'{"x":1}\n')
    os.chmod(d / "sandbox.jsonl", 0o600)
    (d / "claude.stderr").write_bytes(b"")
    (d / "stream.jsonl").write_bytes(b'{"t_mono":1,"raw":"{}"}\n')
    run = {"key": key, "condition": "C", "pid": {"harness": 1, "client": client_pid},
           "clock": {"steps": {"client_start": {"t_mach": client_start}, "wait_end": {"t_mach": wait_end}}},
           "left_at_kill": left_at_kill or []}
    (d / "run.json").write_text(json.dumps(run, indent=1, sort_keys=True) + "\n")
    lines = {s[0]: es_line(*s, compact=s[0] in (105, 108)) for s in spec}
    seqs = [s[0] for s in spec]
    if order is None:
        order = list(seqs)
        if 104 in order and 105 in order:
            i, j = order.index(104), order.index(105)
            order[i], order[j] = order[j], order[i]
    (d / "eslogger.jsonl").write_bytes("".join(lines[s] + "\n" for s in order).encode("utf-8"))
    if gaps is None:
        gaps = [{"kind": "gap", "before": 40, "after": 42, "before_time": es_time(40), "before_mach_time": 100,
                 "after_time": es_time(42), "after_mach_time": 120},
                {"kind": "late", "seq": 104, "time": es_time(104), "mach_time": 2500}]
    (d / "gaps.jsonl").write_bytes("".join(json.dumps(g) + "\n" for g in gaps).encode())
    return d


def expected_gap(spec, before: int, after: int) -> dict:
    by = {s[0]: s for s in spec}
    return {"kind": "gap", "before": before, "after": after, "before_time": es_time(before), "before_mach_time": by[before][1],
            "after_time": es_time(after), "after_mach_time": by[after][1]}


def assert_copy(att_dir: Path, copy: Path, case: str, spec=ES_SPEC, expect=None) -> dict:
    """The copy at <out>/<key>-<case>: every file but eslogger.jsonl, gaps.jsonl and removed.json equal in bytes and mode, the
    lines removed, the gap line appended byte for byte, removed.json."""
    removed, before, after = expect or ES_CASES[case]
    assert copy.is_dir(), f"no copy at {copy}"
    a, c = tree(att_dir), tree(copy)
    assert set(c) == set(a) | {"removed.json"}, sorted(set(c) ^ set(a))
    for rel, desc in a.items():
        if rel not in ("eslogger.jsonl", "gaps.jsonl"):
            assert c[rel] == desc, rel
    gap = expected_gap(spec, before, after)
    es_in = (att_dir / "eslogger.jsonl").read_bytes().splitlines(keepends=True)
    keep = [ln for ln in es_in if json.loads(ln)["global_seq_num"] not in removed]
    assert (copy / "eslogger.jsonl").read_bytes() == b"".join(keep)
    assert len(keep) == len(es_in) - len(removed)
    assert (copy / "gaps.jsonl").read_bytes() == (att_dir / "gaps.jsonl").read_bytes() + (json.dumps(gap) + "\n").encode()
    text = (copy / "removed.json").read_text(encoding="utf-8")
    assert json.loads(text) == {"case": case, "removed": removed, "gap": gap}
    assert text.rstrip("\n") == json.dumps(json.loads(text), indent=1, sort_keys=True)
    return gap
