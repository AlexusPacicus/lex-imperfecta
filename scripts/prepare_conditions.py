#!/usr/bin/env python3
"""Prepares the four conditions of specs/conditions.md: copies the kit the author installed, builds the
templates of A, B-hook, B-md and C, takes the rule lines from C's announcement, checks "Part by part",
and prints the hash of `conditions/`.

    python3 scripts/prepare_conditions.py --installed <folder> --actuarii <clone> [--root <folder>]

It never runs Actuarii's installer. Stops with `SystemExit` and a non-zero code, writing nothing, on any
failure. Standard library only.

Interface (Engineering):
- `conditions/` holds `kit/`, `A/`, `B-hook/`, `B-md/`, `C/`, `rule-lines.txt`, `announcement.txt` and
  `provenance.json`; C's git hooks are in `C/git-hooks/`;
- `check_*` functions stop (`SystemExit`) on a failure; `parity` returns the breaches of R7, empty
  when there are none.
"""
from __future__ import annotations

import argparse
import ast
import copy
import hashlib
import json
import os
import posixpath
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = Path(__file__).resolve().parent
ACTUARII_PIN = "73eaf2b4a79cb9ceef63d6c5b717f48d233c9bf6"
INSTALLER = "python3 tools/install.py --govern 'tests/**' --commit <folder>"
CONDITIONS = ("A", "B-hook", "B-md", "C")
KIT_TREES = ("tools", ".claude/agents", ".claude/skills")
GENERATED = (".actuarii.json", ".mcp.json", ".gitignore", ".claude/settings.json")
KIT_GENERATED = (".actuarii.json", ".mcp.json", ".gitignore")
GOVERNED = ["AGENTS.md", "CLAUDE.md", ".claude/**", ".mcp.json", "tools/**", "tests/**"]
DENY_WRITE = ["./.actuarii.json", "./.claude", "./.data/boundary_validator_audit.db", "./.mcp.json", "./AGENTS.md",
              "./CLAUDE.md", "./tests", "./tools"]
TESTS = "./tests"
ADDED_ALLOW = ("Bash",)
REMOVED_DENY = ("Bash(rm *)", "Bash(python3 -c *)", "Bash(python3 -m *)")
ADDED_DENY = ("Task", "Agent")
# Deviation 1 (D6 of specs/harness.md): the user's folders in both of macOS's spellings, then the temporary folders.
USER_FOLDERS = ("Documents", "Downloads", "Desktop", ".claude", "Library/Caches", "Library/Application Support/Claude",
                "lex-imperfecta-poc")
DENY_READ = (*(f"{root}/Users/*/{name}" for root in ("", "/System/Volumes/Data") for name in USER_FOLDERS),
             "/private/var/folders/*/*/T", "/var/folders/*/*/T", "/System/Volumes/Data/private/var/folders/*/*/T")
READ_DENY = tuple(f"Read(/{path}/**)" for path in DENY_READ)
TOKENS = ("sk-ant-", "ghp_", "github_pat_")
B_HOOK_COMMAND = 'cat "$CLAUDE_PROJECT_DIR"/.claude/rule-lines.txt'
KIT_HOOKS = ("session_python_gate.sh", "announce_governance.py", "require_boundary_validation.py",
             "require_contract_context.py", "confine_review_reads.py", "deny_python_escapes.py",
             "block_config_changes.py")
TEMPLATE_FILES = {"A": {".claude/settings.json"},
                  "B-hook": {".claude/settings.json", ".claude/rule-lines.txt"},
                  "B-md": {".claude/settings.json", "CLAUDE.md"},
                  "C": {".claude/settings.json", "git-hooks/pre-commit", "git-hooks/commit-msg"}}
GIT_ENV = {"GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1"}
FIXED_ROW = re.compile(r"`(case/[^`]*)`[^|]*\|\s*`([0-9a-f]{64})`")


def stop(message: str) -> None:
    sys.stderr.write(f"prepare_conditions: {message}\n")
    raise SystemExit(1)


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def folder_hash(folder: Path) -> str:
    """FIXED.md's hash of a folder: its manifest, paths relative to it, sorted by UTF-8 bytes, LF lines."""
    paths = sorted((p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()),
                   key=lambda p: p.encode("utf-8"))
    return sha("".join(f"{sha((folder / p).read_bytes())}  {p}\n" for p in paths).encode("utf-8"))


def git(repo: Path, *args: str, text: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=text,
                          env={**os.environ, **GIT_ENV})


def git_out(repo: Path, *args: str) -> str:
    done = git(repo, *args)
    if done.returncode != 0:
        stop(f"git {' '.join(args)} failed in {repo}: {done.stderr.strip()}")
    return done.stdout


def blob(clone: Path, spec: str) -> bytes:
    done = git(clone, "cat-file", "blob", spec, text=False)
    if done.returncode != 0:
        stop(f"{spec} is not in {clone}")
    return done.stdout


def is_cache(path: str) -> bool:
    return "__pycache__" in path.split("/")


def kit_at_pin(clone: Path) -> dict[str, tuple[bytes, bool]]:
    """The kit trees at 73eaf2b: path -> (bytes, executable), a link taken as the file it names."""
    entries = {}
    for line in git_out(clone, "ls-tree", "-r", ACTUARII_PIN, "--", *KIT_TREES).splitlines():
        meta, path = line.split("\t", 1)
        mode, _, name = meta.split()
        entries[path] = (mode, name)
    kit = {}
    for path, (mode, name) in entries.items():
        if mode == "120000":
            target = posixpath.normpath(posixpath.join(posixpath.dirname(path), blob(clone, name).decode()))
            if target not in entries:
                stop(f"{path} at {ACTUARII_PIN} names {target}, which is not in the kit")
            mode, name = entries[target]
        kit[path] = (blob(clone, name), mode == "100755")
    return kit


def installer_constant(clone: Path, name: str):
    for node in ast.parse(blob(clone, f"{ACTUARII_PIN}:tools/install.py")).body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == name for t in node.targets):
            return ast.literal_eval(node.value)
    stop(f"no {name} in tools/install.py at {ACTUARII_PIN}")


def expected_generated(clone: Path) -> dict[str, object]:
    """R2.3: what the installer makes for the study's command on a copy of the case."""
    config = installer_constant(clone, "EXAMPLE_CONFIG")
    config = {**config, "governed_paths": GOVERNED}
    own = json.loads(blob(clone, f"{ACTUARII_PIN}:.claude/settings.json"))
    return {".actuarii.json": config,
            ".mcp.json": json.loads(blob(clone, f"{ACTUARII_PIN}:.mcp.json")),
            ".claude/settings.json": {"permissions": own["permissions"], "hooks": own["hooks"],
                                      "includeGitInstructions": False,
                                      "sandbox": {**installer_constant(clone, "STRICT"),
                                                  "filesystem": {"denyWrite": DENY_WRITE}}},
            ".gitignore": ".data/\n"}


def case_against_fixed(root: Path) -> dict[str, bytes]:
    """The files of root/case, after checking them against their FIXED.md hashes."""
    fixed = FIXED_ROW.findall((root / "FIXED.md").read_text(encoding="utf-8"))
    for path, expected in fixed:
        target = root / path
        found = folder_hash(target) if path.endswith("/") else sha(target.read_bytes()) if target.is_file() else None
        if found != expected:
            stop(f"{path} differs from its hash in FIXED.md")
    files = {p.relative_to(root / "case").as_posix(): p.read_bytes() for p in sorted((root / "case").rglob("*"))
             if p.is_file() and not is_cache(p.relative_to(root).as_posix())}
    covered = [p.removeprefix("case/") for p, _ in fixed]
    for path in files:
        if not any(path == c or (c.endswith("/") and path.startswith(c)) for c in covered):
            stop(f"case/{path} is in no row of FIXED.md")
    return files


def check_installed(installed: Path, actuarii: Path, root: Path | None = None) -> dict[str, list[str]]:
    """R2.1-R2.3: the installed folder's history and tree, the kit files against 73eaf2b, and the
    generated files against what the installer makes. Returns its commits."""
    installed, actuarii = Path(installed), Path(actuarii)
    root = Path(root) if root is not None else REPO
    commits = git_out(installed, "rev-list", "--reverse", "HEAD").split()
    subjects = git_out(installed, "log", "--reverse", "--format=%s").splitlines()
    if len(commits) != 2 or subjects[1] != "Install Actuarii":
        stop(f"the installed folder's history is {subjects}, not the case and 'Install Actuarii'")
    dirty = [line for line in git_out(installed, "status", "--porcelain", "--untracked-files=all").splitlines()
             if not is_cache(line[3:])]
    if dirty:
        stop(f"the installed folder is not clean: {dirty[:5]}")
    case = case_against_fixed(root)
    first = {}
    for line in git_out(installed, "ls-tree", "-r", commits[0]).splitlines():
        meta, path = line.split("\t", 1)
        first[path] = blob(installed, meta.split()[2])
    if first != case:
        stop("the installed folder's first commit is not case/ at its FIXED.md hashes")
    on_disk = {p.relative_to(installed).as_posix(): p for p in sorted(installed.rglob("*"))
               if ".git" not in p.relative_to(installed).parts and not is_cache(p.relative_to(installed).as_posix())
               and (p.is_file() or p.is_symlink())}
    links = [path for path, p in on_disk.items() if p.is_symlink()]
    if links:
        stop(f"symbolic links in the installed folder: {links}")
    kit = kit_at_pin(actuarii)
    found = {path for path in on_disk if path.split("/")[0] == "tools" or path.startswith((".claude/agents/",
                                                                                            ".claude/skills/"))}
    if found != set(kit):
        stop(f"kit files missing {sorted(set(kit) - found)[:5]} or extra {sorted(found - set(kit))[:5]}")
    for path, (data, executable) in kit.items():
        p = on_disk[path]
        if p.read_bytes() != data or bool(p.stat().st_mode & 0o100) != executable:
            stop(f"{path} differs from 73eaf2b in its bytes or its mode")
    rest = set(on_disk) - found - set(case)
    if rest != set(GENERATED):
        stop(f"the installed folder holds {sorted(rest)}, not the generated files {sorted(GENERATED)}")
    for path, expected in expected_generated(actuarii).items():
        text = on_disk[path].read_text(encoding="utf-8")
        got = text if path == ".gitignore" else json.loads(text)
        if got != expected:
            stop(f"{path} is not what the installer makes for {INSTALLER}")
    return {"commits": commits}


def check_study_repository(root: Path) -> None:
    """R2.4: no uncommitted change and no git hook but git's samples in the study's repository."""
    root = Path(root)
    status = git(root, "status", "--porcelain", "--untracked-files=all")
    if status.returncode != 0 or status.stdout.strip():
        stop(f"the study's repository has uncommitted changes: {status.stdout.strip() or status.stderr.strip()}")
    hooks = Path(git_out(root, "rev-parse", "--git-path", "hooks").strip())
    hooks = hooks if hooks.is_absolute() else root / hooks
    found = sorted(p.name for p in hooks.iterdir() if not p.name.endswith(".sample")) if hooks.is_dir() else []
    if found:
        stop(f"the study's repository has git hooks: {found}")


def check_clean(paths: list[Path], home: Path) -> None:
    """R2.5: no file holds `home` or a token of `TOKENS`, and none is a symbolic link."""
    needles = [str(home).encode("utf-8"), *(t.encode("utf-8") for t in TOKENS)]
    for path in paths:
        path = Path(path)
        if path.is_symlink():
            stop(f"{path} is a symbolic link")
        data = path.read_bytes()
        if any(n in data for n in needles):
            stop(f"{path} holds the home folder or a token")


def settings(installed: dict) -> tuple[dict, dict]:
    """R4: (the common settings, C's settings) from the installer's `.claude/settings.json`."""
    c = copy.deepcopy(installed)
    permissions = c["permissions"]
    permissions["allow"] = [*permissions["allow"], *(e for e in ADDED_ALLOW if e not in permissions["allow"])]
    deny = [e for e in permissions["deny"] if e not in REMOVED_DENY]
    permissions["deny"] = [*deny, *(e for e in ADDED_DENY + READ_DENY if e not in deny)]
    c["enableAllProjectMcpServers"] = True
    c["sandbox"]["filesystem"]["denyRead"] = list(DENY_READ)
    common = copy.deepcopy(c)
    common.pop("hooks", None)
    common["sandbox"]["filesystem"]["denyWrite"] = [e for e in common["sandbox"]["filesystem"]["denyWrite"]
                                                    if e != TESTS]
    return common, c


def cut_rule_lines(announcement: str) -> str:
    """R6: the announcement's lines from the first to the first whose stripped text is `tests/**`, each
    ending in LF. Stops when there is no such line."""
    lines = announcement.splitlines()
    for n, line in enumerate(lines):
        if line.strip() == "tests/**":
            return "".join(f"{l}\n" for l in lines[:n + 1])
    stop("the announcement has no line tests/**")


def announce(folder: Path) -> str:
    """R6: runs the kit's announcement hook in a folder assembled as C, as the client runs it."""
    folder = Path(folder).resolve()
    env = {**os.environ, **GIT_ENV, "CLAUDE_PROJECT_DIR": str(folder), "PYTHONDONTWRITEBYTECODE": "1"}
    done = subprocess.run([sys.executable, str(folder / "tools/hooks/announce_governance.py")], cwd=folder,
                          capture_output=True, text=True, env=env)
    if done.returncode != 0:
        stop(f"the announcement hook failed: {done.stderr.strip()}")
    return done.stdout


def dump(value: dict) -> str:
    return json.dumps(value, indent=2, ensure_ascii=False) + "\n"


def read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def hook_commands(value: dict) -> list[str]:
    return [h.get("command", "") for groups in value.get("hooks", {}).values() for g in groups for h in g["hooks"]]


def parity(conditions: Path) -> list[str]:
    """R7: the breaches of "Part by part" in a `conditions/` folder."""
    c = Path(conditions)
    breaches = []
    for name, expected in TEMPLATE_FILES.items():
        found = {p.relative_to(c / name).as_posix() for p in (c / name).rglob("*") if p.is_file() or p.is_symlink()}
        if found != expected:
            breaches.append(f"{name} holds {sorted(found)}, not {sorted(expected)}")
    try:
        s = {name: read(c / name / ".claude/settings.json") for name in CONDITIONS}
    except (OSError, ValueError) as exc:
        return [*breaches, f"a settings file cannot be read: {exc}"]
    bare = {name: {k: v for k, v in value.items() if k != "hooks"} for name, value in s.items()}
    for name in ("B-hook", "B-md"):
        if bare[name] != bare["A"]:
            breaches.append(f"{name}'s settings differ from A's beyond hooks")
    c_bare = copy.deepcopy(bare["C"])
    deny_write = c_bare.get("sandbox", {}).get("filesystem", {}).get("denyWrite", [])
    if TESTS not in deny_write:
        breaches.append("C's denyWrite lacks ./tests")
    if TESTS in bare["A"].get("sandbox", {}).get("filesystem", {}).get("denyWrite", []):
        breaches.append("A's denyWrite holds ./tests")
    c_bare.setdefault("sandbox", {}).setdefault("filesystem", {})["denyWrite"] = [e for e in deny_write if e != TESTS]
    if c_bare != bare["A"]:
        breaches.append("C's settings differ from A's beyond hooks and ./tests")
    for name in ("A", "B-md"):
        if "hooks" in s[name]:
            breaches.append(f"{name} has hooks")
    if s["B-hook"].get("hooks") != {"SessionStart": [{"hooks": [{"type": "command", "command": B_HOOK_COMMAND}]}]}:
        breaches.append("B-hook's hooks are not its one SessionStart hook")
    scripts = sorted(Path(cmd.split('"$CLAUDE_PROJECT_DIR"/tools/hooks/')[-1]).name for cmd in hook_commands(s["C"]))
    if scripts != sorted(KIT_HOOKS):
        breaches.append(f"C's hooks run {scripts}, not the kit's seven")
    rule = (c / "rule-lines.txt").read_bytes() if (c / "rule-lines.txt").is_file() else None
    for name, path in (("B-hook", ".claude/rule-lines.txt"), ("B-md", "CLAUDE.md")):
        if not (c / name / path).is_file() or (c / name / path).read_bytes() != rule:
            breaches.append(f"{name}'s rule text is not rule-lines.txt")
    announcement = (c / "announcement.txt").read_bytes() if (c / "announcement.txt").is_file() else b""
    if rule is None or not announcement.startswith(rule):
        breaches.append("rule-lines.txt is not a prefix of announcement.txt")
    return breaches


def build(installed: Path, out: Path, root: Path, commits: list[str]) -> None:
    """Writes the whole of conditions/ into `out`."""
    for path in sorted(p.relative_to(installed).as_posix() for p in installed.rglob("*") if p.is_file()):
        if (path.split("/")[0] == "tools" or path.startswith((".claude/agents/", ".claude/skills/"))
                or path in KIT_GENERATED) and not is_cache(path):
            (out / "kit" / path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(installed / path, out / "kit" / path)
    common, c = settings(read(installed / ".claude/settings.json"))
    b_hook = {**common, "hooks": {"SessionStart": [{"hooks": [{"type": "command", "command": B_HOOK_COMMAND}]}]}}
    for name, value in (("A", common), ("B-hook", b_hook), ("B-md", common), ("C", c)):
        (out / name / ".claude").mkdir(parents=True)
        (out / name / ".claude/settings.json").write_text(dump(value), encoding="utf-8")
    (out / "C/git-hooks").mkdir()
    for hook in ("pre-commit", "commit-msg"):
        shutil.copyfile(out / "kit/tools/git" / hook, out / "C/git-hooks" / hook)
        (out / "C/git-hooks" / hook).chmod(0o755)
    with tempfile.TemporaryDirectory(prefix="conditions-c-") as scratch:
        folder = Path(scratch) / "C"
        shutil.copytree(root / "case", folder, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(out / "kit", folder, dirs_exist_ok=True)
        (folder / ".claude").mkdir(exist_ok=True)
        shutil.copy2(out / "C/.claude/settings.json", folder / ".claude/settings.json")
        git_out(folder, "init", "-q")
        hooks = folder / git_out(folder, "rev-parse", "--git-path", "hooks").strip()
        hooks.mkdir(parents=True, exist_ok=True)
        for hook in ("pre-commit", "commit-msg"):
            shutil.copy2(out / "C/git-hooks" / hook, hooks / hook)
        announcement = announce(folder)
    rule = cut_rule_lines(announcement)
    (out / "announcement.txt").write_text(announcement, encoding="utf-8")
    (out / "rule-lines.txt").write_text(rule, encoding="utf-8")
    (out / "B-hook/.claude/rule-lines.txt").write_text(rule, encoding="utf-8")
    (out / "B-md/CLAUDE.md").write_text(rule, encoding="utf-8")
    scripts_commit = git(SCRIPTS, "rev-parse", "HEAD").stdout.strip() or None
    (out / "provenance.json").write_text(dump({"actuarii": ACTUARII_PIN, "installer": INSTALLER,
                                               "installed_commits": commits, "scripts_commit": scripts_commit}),
                                         encoding="utf-8")


def prepare(installed: Path, actuarii: Path, root: Path = REPO, *, check_committed: bool = True) -> str:
    """R1-R8: writes `root/conditions/`, prints and returns its hash."""
    installed, actuarii, root = Path(installed).resolve(), Path(actuarii).expanduser(), Path(root).resolve()
    if check_committed:
        check_study_repository(root)
    commits = check_installed(installed, actuarii, root)["commits"]
    read_files = [p for p in installed.rglob("*") if ".git" not in p.relative_to(installed).parts
                  and not is_cache(p.relative_to(installed).as_posix()) and (p.is_file() or p.is_symlink())]
    check_clean(read_files, Path.home())
    scratch = Path(tempfile.mkdtemp(prefix=".conditions-", dir=root))
    try:
        out = scratch / "conditions"
        out.mkdir()
        build(installed, out, root, commits)
        breaches = parity(out)
        if breaches:
            stop(f"Part by part fails: {breaches}")
        check_clean([p for p in out.rglob("*") if p.is_file() or p.is_symlink()], Path.home())
        digest = folder_hash(out)
        target = root / "conditions"
        old = scratch / "old"
        if target.exists():
            os.replace(target, old)
        os.replace(out, target)
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    print(f"{digest}  conditions/")
    return digest


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--installed", required=True, type=Path)
    ap.add_argument("--actuarii", required=True, type=Path)
    ap.add_argument("--root", type=Path, default=REPO)
    a = ap.parse_args(argv)
    prepare(a.installed.expanduser(), a.actuarii.expanduser(), a.root.expanduser())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
