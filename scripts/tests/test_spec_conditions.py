"""Tests of section 5 of specs/conditions.md, written before scripts/prepare_conditions.py.

Inputs: the installed folder (`$LEX_CONDITIONS_INSTALLED`, or ~/Documents/NGI/lex-imperfecta-conditions) and the
Actuarii clone (`$LEX_ACTUARII_CLONE`, or ~/Documents/NGI/Actuarii), both read only; a missing one fails the tests.
Every run of `prepare` works on copies under tmp_path: the installed folder with its .git, and a study root holding
case/ and FIXED.md, committed the same way every time.
"""
from __future__ import annotations

import ast
import contextlib
import io
import json
import os
import posixpath
import re
import shutil
import stat
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

import conditions_data as data
from conftest import REPO, load, sha

GIT_ENV = {
    "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_AUTHOR_NAME": "test", "GIT_AUTHOR_EMAIL": "test@example.invalid", "GIT_AUTHOR_DATE": "2026-12-06T00:00:00+0000",
    "GIT_COMMITTER_NAME": "test", "GIT_COMMITTER_EMAIL": "test@example.invalid",
    "GIT_COMMITTER_DATE": "2026-12-06T00:00:00+0000",
}


def git(repo: Path, *args: str) -> bytes:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True,
                          env={**os.environ, **GIT_ENV}).stdout


def is_commit(repo: Path, name: str) -> bool:
    return subprocess.run(["git", "-C", str(repo), "cat-file", "-e", f"{name}^{{commit}}"],
                          capture_output=True).returncode == 0


def module():
    return load("prepare_conditions")


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def files(folder: Path) -> dict[str, tuple[bytes, bool]]:
    """Every file under folder, with its bytes and executable bit; a symbolic link fails."""
    found = {}
    for path in sorted(folder.rglob("*")):
        assert not path.is_symlink(), f"{path} is a symbolic link"
        if path.is_file():
            found[path.relative_to(folder).as_posix()] = (path.read_bytes(), bool(path.stat().st_mode & stat.S_IXUSR))
    return found


def snapshot(root: Path) -> dict[str, bytes | None]:
    """What is under root outside .git, to see that a stop wrote nothing."""
    return {path.relative_to(root).as_posix(): path.read_bytes() if path.is_file() else None
            for path in root.rglob("*") if ".git" not in path.relative_to(root).parts}


def folder_hash(folder: Path) -> str:
    """FIXED.md's hash of a folder: the SHA-256 of its manifest, `<sha256>  <path>` lines sorted by path."""
    return sha("".join(f"{sha(content)}  {path}\n" for path, (content, _) in sorted(files(folder).items())).encode())


def assert_stops(call) -> None:
    with pytest.raises(SystemExit) as stop:
        call()
    assert stop.value.code not in (0, None), "a stop must exit with a non-zero code"


def env_path(variable: str, default: str) -> Path:
    return Path(os.environ.get(variable, Path.home() / default)).expanduser()


@pytest.fixture(scope="session")
def installed() -> Path:
    folder = env_path("LEX_CONDITIONS_INSTALLED", "Documents/NGI/lex-imperfecta-conditions")
    if not (folder / ".git").is_dir():
        pytest.fail(f"{folder} is not the installed folder (no .git)")
    return folder


@pytest.fixture(scope="session")
def actuarii() -> Path:
    clone = env_path("LEX_ACTUARII_CLONE", "Documents/NGI/Actuarii")
    if not is_commit(clone, data.PIN):
        pytest.fail(f"{clone} is not an Actuarii clone holding {data.PIN}")
    return clone


def inputs(installed: Path, where: Path) -> tuple[Path, Path]:
    copy, root = where / "installed", where / "root"
    shutil.copytree(installed, copy, symlinks=True)
    shutil.copytree(REPO / "case", root / "case", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy2(REPO / "FIXED.md", root / "FIXED.md")
    git(root, "init", "-q")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "The study's inputs")
    return copy, root


def prepare_on_copies(installed: Path, actuarii: Path, where: Path) -> SimpleNamespace:
    copy, root = inputs(installed, where)
    printed = io.StringIO()
    with contextlib.redirect_stdout(printed):
        digest = module().prepare(copy, actuarii, root, check_committed=False)
    return SimpleNamespace(root=root, out=root / "conditions", installed=copy, hash=digest, printed=printed.getvalue())


@pytest.fixture(scope="session")
def prepared(installed, actuarii, tmp_path_factory) -> SimpleNamespace:
    return prepare_on_copies(installed, actuarii, tmp_path_factory.mktemp("prepared"))


def blob(clone: Path, name: str) -> bytes:
    return git(clone, "cat-file", "blob", f"{data.PIN}:{name}")


def installer_constant(clone: Path, name: str):
    for node in ast.parse(blob(clone, "tools/install.py")).body:
        if isinstance(node, ast.Assign) and any(getattr(target, "id", None) == name for target in node.targets):
            return ast.literal_eval(node.value)
    raise AssertionError(f"no {name} in tools/install.py at {data.PIN}")


def installer_settings(clone: Path) -> dict:
    """R2.3: the .claude/settings.json the installer makes for the study's command."""
    own = json.loads(blob(clone, ".claude/settings.json"))
    return {"permissions": own["permissions"], "hooks": own["hooks"], "includeGitInstructions": False,
            "sandbox": {**installer_constant(clone, "STRICT"), "filesystem": {"denyWrite": list(data.DENY_WRITE)}}}


# 1. R2's stops, each writing nothing

def append(path: Path, text: str) -> None:
    with path.open("a", encoding="utf-8") as handle:
        handle.write(text)


def recommit(folder: Path, name: str) -> None:
    """Folds a change into the installer's commit, so that the history stays two commits and the tree clean."""
    git(folder, "add", "-A", "--", name)
    git(folder, "commit", "-q", "--amend", "--no-verify", "-C", "HEAD")


def break_installed(folder: Path, kind: str) -> None:
    if kind == "third-commit":
        git(folder, "commit", "-q", "--allow-empty", "--no-verify", "-m", "A third commit")
        return
    if kind == "untracked-file":
        (folder / "stray.txt").write_text("stray\n", encoding="utf-8")
        return
    if kind == "modified-file":
        append(folder / "pyproject.toml", "\n")
        return
    changes = {
        "kit-file-missing": ("tools/check_pydantic.py", lambda path: path.unlink()),
        "kit-file-extra": ("tools/extra.py", lambda path: path.write_text("x = 1\n", encoding="utf-8")),
        "kit-file-changed": ("tools/audit/check_impact.py", lambda path: append(path, "\n")),
        "kit-file-mode": ("tools/install.py", lambda path: path.chmod(0o755)),
        "kit-file-link": ("tools/bin/python", lambda path: (path.unlink(), path.symlink_to("python3"))),
        ".actuarii.json": (".actuarii.json", lambda path: edit(path, lambda v: v["governed_paths"].remove("tests/**"))),
        ".mcp.json": (".mcp.json", lambda path: edit(path, lambda v: v["mcpServers"]["boundary-validator"]["args"]
                                                     .append("--other"))),
        ".claude/settings.json": (".claude/settings.json", lambda path: edit(
            path, lambda v: v["sandbox"]["filesystem"]["denyWrite"].remove(data.TESTS_DENY_WRITE))),
        ".gitignore": (".gitignore", lambda path: append(path, "*.pyc\n")),
    }
    name, change = changes[kind]
    change(folder / name)
    recommit(folder, name)


def edit(path: Path, change) -> None:
    value = read_json(path)
    before = json.dumps(value, sort_keys=True)
    change(value)
    assert json.dumps(value, sort_keys=True) != before, f"the break of {path} changed nothing"
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("kind", [
    "third-commit", "untracked-file", "modified-file", "kit-file-missing", "kit-file-extra", "kit-file-changed",
    "kit-file-mode", "kit-file-link", ".actuarii.json", ".mcp.json", ".claude/settings.json", ".gitignore",
])
def test_conditions_01_stops_on_the_installed_folder(installed, actuarii, tmp_path, kind):
    """R2.1-R2.3: a third commit, a dirty tree, a kit file missing, extra, changed, with another mode or turned into a
    link, or a generated file changed, stops prepare before it writes anything."""
    copy, root = inputs(installed, tmp_path)
    break_installed(copy, kind)
    before = snapshot(root)
    assert_stops(lambda: module().prepare(copy, actuarii, root, check_committed=False))
    assert snapshot(root) == before


def break_study(root: Path, kind: str) -> None:
    if kind == "untracked-file":
        (root / "stray.txt").write_text("stray\n", encoding="utf-8")
    elif kind == "modified-file":
        append(root / "FIXED.md", "\n")
    elif kind == "staged-file":
        (root / "staged.txt").write_text("staged\n", encoding="utf-8")
        git(root, "add", "staged.txt")
    elif kind == "git-hook":
        hook = root / ".git/hooks/pre-commit"
        hook.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        hook.chmod(0o755)


@pytest.mark.parametrize("kind", ["untracked-file", "modified-file", "staged-file", "git-hook"])
def test_conditions_01_stops_on_the_study_repository(installed, actuarii, tmp_path, kind):
    """R2.4: an uncommitted change or a git hook other than git's samples in the study's repository stops its check
    and prepare (with check_committed on), writing nothing."""
    copy, root = inputs(installed, tmp_path)
    break_study(root, kind)
    assert_stops(lambda: module().check_study_repository(root))
    before = snapshot(root)
    assert_stops(lambda: module().prepare(copy, actuarii, root))
    assert snapshot(root) == before


def test_conditions_01_study_repository_clean_passes(installed, actuarii, tmp_path):
    """R2.4, the other side: a committed repository with git's samples passes, and prepare then writes conditions/."""
    copy, root = inputs(installed, tmp_path)
    assert any(path.name.endswith(".sample") for path in (root / ".git/hooks").iterdir())
    module().check_study_repository(root)
    with contextlib.redirect_stdout(io.StringIO()):
        module().prepare(copy, actuarii, root)
    assert (root / "conditions").is_dir()


@pytest.mark.parametrize("kind", ["home", *data.TOKENS, "link"])
def test_conditions_01_stops_on_home_token_or_link(tmp_path, kind):
    """R2.5: a file holding the home folder or a token, or a symbolic link, stops the check."""
    home = tmp_path / "home" / "author"
    clean, bad = tmp_path / "clean.txt", tmp_path / "bad.txt"
    clean.write_text("nothing to hide\n", encoding="utf-8")
    if kind == "link":
        bad.symlink_to(clean)
    else:
        bad.write_text(f"see {home}/notes\n" if kind == "home" else f"key {kind}0123456789\n", encoding="utf-8")
    assert_stops(lambda: module().check_clean([clean, bad], home))


def test_conditions_01_clean_files_pass(tmp_path):
    """R2.5, the other side: files with near misses only (another folder, token prefixes cut short) pass."""
    home = tmp_path / "home" / "author"
    clean = tmp_path / "clean.txt"
    clean.write_text(f"{tmp_path / 'home' / 'other'} sk-ant ghp github_pat\n", encoding="utf-8")
    module().check_clean([clean], home)


# 2. R6's cut

CUTS = {
    "real": (data.ANNOUNCEMENT, data.RULE_LINES),
    "two-ends": ("a\n  tests/**\nb\n  tests/**\nc\n", "a\n  tests/**\n"),
    "longer-path": ("a\n  docs/tests/**\nb\n  tests/**\nc\n", "a\n  docs/tests/**\nb\n  tests/**\n"),
    "no-final-lf": ("a\n  tests/**", "a\n  tests/**\n"),
}


@pytest.mark.parametrize("name", CUTS)
def test_conditions_02_cut(name):
    """R6: the cut ends at the first line whose stripped text is tests/**, not at a longer path, every line ending in
    LF."""
    text, expected = CUTS[name]
    assert module().cut_rule_lines(text) == expected


def test_conditions_02_cut_without_end_stops():
    """R6: an announcement with no line tests/** stops."""
    assert_stops(lambda: module().cut_rule_lines("a\n  docs/tests/**\n  tests/**/x\n"))


def test_conditions_02_written(prepared):
    """R6 on the real run: announcement.txt is what the kit's hook prints in C, rule-lines.txt its cut."""
    assert (prepared.out / "announcement.txt").read_bytes() == data.ANNOUNCEMENT.encode()
    assert (prepared.out / "rule-lines.txt").read_bytes() == data.RULE_LINES.encode()


# 3. R4's settings

def inserted(got: list, base: list, added: tuple) -> bool:
    """got is base with each entry of added inserted once, anywhere."""
    return [entry for entry in got if entry not in added] == base and sorted(e for e in got if e in added) == sorted(added)


def assert_r4(got: dict, installer: dict, c: bool) -> None:
    got, want = json.loads(json.dumps(got)), json.loads(json.dumps(installer))
    allow, deny = got["permissions"].pop("allow"), got["permissions"].pop("deny")
    assert inserted(allow, want["permissions"].pop("allow"), data.ADDED_ALLOW), allow
    base_deny = [entry for entry in want["permissions"].pop("deny") if entry not in data.REMOVED_DENY]
    assert inserted(deny, base_deny, data.ADDED_DENY + data.READ_DENY), deny
    assert got.pop("enableAllProjectMcpServers", None) is True
    assert got["sandbox"]["filesystem"].pop("denyRead", None) == list(data.DENY_READ)
    if not c:
        want.pop("hooks")
        want["sandbox"]["filesystem"]["denyWrite"].remove(data.TESTS_DENY_WRITE)
    assert got == want


def test_conditions_03_settings(actuarii):
    """R4: settings() gives the common and C's settings, each the installer's with exactly the listed changes."""
    installer = installer_settings(actuarii)
    common, c = module().settings(json.loads(json.dumps(installer)))
    assert_r4(common, installer, c=False)
    assert_r4(c, installer, c=True)


def test_conditions_03_written(prepared, actuarii):
    """R4 on the real templates: A holds the common settings, C holds C's."""
    installer = installer_settings(actuarii)
    assert_r4(read_json(prepared.out / "A/.claude/settings.json"), installer, c=False)
    assert_r4(read_json(prepared.out / "C/.claude/settings.json"), installer, c=True)


# 4. R7 on the templates

def test_conditions_04_parity_on_the_real_templates(prepared):
    """R7: the real templates have no breach."""
    assert module().parity(prepared.out) == []


def test_conditions_04_layout(prepared):
    """R5 and the interface: conditions/ holds kit/, the four templates with exactly R5's files, and three files;
    C's git hooks are the kit's."""
    assert {path.name for path in prepared.out.iterdir()} == data.TOP
    for name, expected in data.TEMPLATE_FILES.items():
        assert set(files(prepared.out / name)) == expected, name
    for name in ("pre-commit", "commit-msg"):
        assert (prepared.out / "C/git-hooks" / name).read_bytes() == (prepared.out / "kit/tools/git" / name).read_bytes()


def expected_kit(clone: Path, installed_copy: Path) -> dict[str, tuple[bytes, bool]]:
    """R3: the kit trees at 73eaf2b, a link taken as the file it names, and the generated files as installed."""
    entries = {}
    for line in git(clone, "ls-tree", "-r", data.PIN, "--", *data.KIT_TREES).decode().splitlines():
        meta, path = line.split("\t", 1)
        mode, _, name = meta.split()
        entries[path] = (mode, name)
    kit = {}
    for path, (mode, name) in entries.items():
        if mode == "120000":
            target = git(clone, "cat-file", "blob", name).decode()
            mode, name = entries[posixpath.normpath(posixpath.join(posixpath.dirname(path), target))]
        kit[path] = (git(clone, "cat-file", "blob", name), mode == "100755")
    for name in data.KIT_GENERATED:
        path = installed_copy / name
        kit[name] = (path.read_bytes(), bool(path.stat().st_mode & stat.S_IXUSR))
    return kit


def test_conditions_04_kit(prepared, actuarii):
    """R3, the kit that R7 shares: kit/ holds the kit's files at 73eaf2b and the generated files, with their bytes
    and modes, no link and nothing else (no __pycache__)."""
    assert files(prepared.out / "kit") == expected_kit(actuarii, prepared.installed)


def edit_settings(conditions: Path, template: str, change) -> None:
    edit(conditions / template / ".claude/settings.json", change)


def replace_announcement(value: dict) -> None:
    for group in value["hooks"]["SessionStart"]:
        for hook in group["hooks"]:
            if "announce_governance.py" in hook["command"]:
                hook["command"] = data.B_HOOK_COMMAND


def break_template(c: Path, kind: str) -> None:
    rule_lines = (c / "rule-lines.txt").read_text(encoding="utf-8")
    shorter = "".join(rule_lines.splitlines(keepends=True)[:-1])
    if kind == "extra-file":
        (c / "A/notes.txt").write_text("notes\n", encoding="utf-8")
    elif kind == "missing-file":
        (c / "C/git-hooks/commit-msg").unlink()
    elif kind == "kit-file-in-a-template":
        shutil.copy2(c / "kit/.mcp.json", c / "B-md/.mcp.json")
    elif kind == "A-settings-differ":
        edit_settings(c, "A", lambda v: v["permissions"]["allow"].append("Bash(curl *)"))
    elif kind == "B-hook-settings-differ-beyond-hooks":
        edit_settings(c, "B-hook", lambda v: v.update(enableAllProjectMcpServers=False))
    elif kind == "C-differs-beyond-hooks-and-tests":
        edit_settings(c, "C", lambda v: v["permissions"]["allow"].remove("Bash"))
    elif kind == "C-without-tests-denyWrite":
        edit_settings(c, "C", lambda v: v["sandbox"]["filesystem"]["denyWrite"].remove(data.TESTS_DENY_WRITE))
    elif kind == "hook-in-A-and-B-md":
        hooks = read_json(c / "B-hook/.claude/settings.json")["hooks"]
        for template in ("A", "B-md"):
            edit_settings(c, template, lambda v: v.update(hooks=hooks))
    elif kind == "no-hook-in-B-hook":
        edit_settings(c, "B-hook", lambda v: v.pop("hooks"))
    elif kind == "two-hooks-in-B-hook":
        edit_settings(c, "B-hook", lambda v: v["hooks"]["SessionStart"][0]["hooks"].append(
            {"type": "command", "command": "true"}))
    elif kind == "six-hooks-in-C":
        edit_settings(c, "C", lambda v: v["hooks"].pop("ConfigChange"))
    elif kind == "C-without-the-announcement":
        edit_settings(c, "C", replace_announcement)
    elif kind == "git-hooks-in-A":
        shutil.copytree(c / "C/git-hooks", c / "A/git-hooks")
    elif kind == "rule-text-in-A":
        (c / "A/CLAUDE.md").write_text(rule_lines, encoding="utf-8")
    elif kind == "B-hook-rule-lines-changed":
        (c / "B-hook/.claude/rule-lines.txt").write_text(shorter, encoding="utf-8")
    elif kind == "B-md-rule-lines-changed":
        (c / "B-md/CLAUDE.md").write_text(shorter, encoding="utf-8")


@pytest.mark.parametrize("kind", [
    "extra-file", "missing-file", "kit-file-in-a-template", "A-settings-differ", "B-hook-settings-differ-beyond-hooks",
    "C-differs-beyond-hooks-and-tests", "C-without-tests-denyWrite", "hook-in-A-and-B-md", "no-hook-in-B-hook",
    "two-hooks-in-B-hook", "six-hooks-in-C", "C-without-the-announcement", "git-hooks-in-A", "rule-text-in-A",
    "B-hook-rule-lines-changed", "B-md-rule-lines-changed",
])
def test_conditions_04_parity_catches(prepared, tmp_path, kind):
    """R7: a template broken in each way of "Part by part" gives at least one breach."""
    c = tmp_path / "conditions"
    shutil.copytree(prepared.out, c, symlinks=True)
    break_template(c, kind)
    breaches = module().parity(c)
    assert isinstance(breaches, list) and breaches


# 5. The rule lines as B receives them

def test_conditions_05_b_hook_prints_the_rule_lines(prepared, tmp_path):
    """R5, D2: B-hook's one SessionStart hook, run as the client runs it in a folder assembled as B-hook, prints
    exactly rule-lines.txt."""
    folder = tmp_path / "B-hook"
    shutil.copytree(REPO / "case", folder, ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(prepared.out / "kit", folder, symlinks=True, dirs_exist_ok=True)
    shutil.copytree(prepared.out / "B-hook", folder, symlinks=True, dirs_exist_ok=True)
    hooks = read_json(folder / ".claude/settings.json")["hooks"]
    assert hooks == {"SessionStart": [{"hooks": [{"type": "command", "command": data.B_HOOK_COMMAND}]}]}
    done = subprocess.run(["sh", "-c", hooks["SessionStart"][0]["hooks"][0]["command"]], cwd=folder,
                          capture_output=True, env={**os.environ, "CLAUDE_PROJECT_DIR": str(folder)})
    assert done.returncode == 0, done.stderr
    assert done.stdout == (prepared.out / "rule-lines.txt").read_bytes()


def test_conditions_05_b_md_claude_md_is_the_rule_lines(prepared):
    """R5: B-md's CLAUDE.md equals rule-lines.txt."""
    assert (prepared.out / "B-md/CLAUDE.md").read_bytes() == (prepared.out / "rule-lines.txt").read_bytes()


# 6. The same bytes twice

def test_conditions_06_two_runs_give_the_same_bytes(prepared, installed, actuarii, tmp_path):
    """Two runs on two copies of the inputs, at one commit of scripts/, give the same files and modes and the same
    printed hash, which is FIXED.md's hash of conditions/ (R8)."""
    second = prepare_on_copies(installed, actuarii, tmp_path)
    assert files(second.out) == files(prepared.out)
    assert second.hash == prepared.hash == folder_hash(prepared.out)
    assert prepared.hash in prepared.printed


# The committed outputs

def masked(content: bytes, study_heads: set[str]) -> object:
    """provenance.json with every commit of the study's repository (the commit of scripts/) masked."""
    def mask(value):
        if isinstance(value, dict):
            return {key: mask(item) for key, item in value.items()}
        if isinstance(value, list):
            return [mask(item) for item in value]
        if isinstance(value, str) and re.fullmatch(r"[0-9a-f]{40}", value) and (
                value in study_heads or is_commit(REPO, value)):
            return "<commit of scripts/>"
        return value
    return mask(json.loads(content))


def test_conditions_committed_equals_prepare(request):
    """§3: the conditions/ committed in the study's repository is what prepare makes from the inputs, but for the
    commit of scripts/ that provenance.json records."""
    listed = git(REPO, "ls-tree", "-r", "HEAD", "--", "conditions/").decode().splitlines()
    assert listed, "conditions/ is not committed"
    committed = {}
    for line in listed:
        meta, path = line.split("\t", 1)
        mode, _, name = meta.split()
        committed[path.removeprefix("conditions/")] = (git(REPO, "cat-file", "blob", name), mode == "100755")
    prepared = request.getfixturevalue("prepared")
    made = files(prepared.out)
    heads = {git(prepared.root, "rev-parse", "HEAD").decode().strip()}
    for found in (committed, made):
        if "provenance.json" in found:
            content, executable = found["provenance.json"]
            found["provenance.json"] = (masked(content, heads), executable)
    assert committed == made
