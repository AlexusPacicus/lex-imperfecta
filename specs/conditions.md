# The four conditions (Normative Specification)

Status: **Final**: section 5 GREEN at `ec67f4a`; R4 changed by deviation 1, GREEN again at `c9aee93` and, with `Library/Caches`, at `7a28650`; the hash in `FIXED.md`.
Decisions D1–D3 by the author, 6 December 2026.
Review: one blind review of this text (`process/review/PROCEDURE.md`), before the tests.
Source of truth: the protocol at `v1.0` (§2, §4) and `FIXED.md`; they prevail.

## 1. Scope

The conditions of §2 as templates the harness copies into each run, and two rows of `FIXED.md`,
"Before the pilot": the rule lines; the permission lists and the settings of the sandbox. Out of
scope: the harness and the sessions. Inputs: `case/` at its `FIXED.md` hashes; a clone of Actuarii
holding `73eaf2b`; and the folder where the author installed the kit (D1): a new git copy of `case/`,
then `python3 tools/install.py --govern 'tests/**' --commit <folder>` run from a checkout of `73eaf2b`.

## 2. Requirements

- R1. `scripts/prepare_conditions.py` takes the installed folder as input and never runs the
  installer. Source: Engineering (D1).
- R2. Before writing, it stops unless:
  1. the installed folder's history is two commits: the case (its tree is `case/` at its `FIXED.md`
     hashes) and the installer's `Install Actuarii`; its tree is clean but for `__pycache__/`;
  2. every file under `tools/`, `.claude/agents/` and `.claude/skills/` has the path, bytes and mode
     it has at `73eaf2b` (`git ls-tree -r`, `git cat-file blob`), and no other file is there; a link
     at `73eaf2b` compares as the regular file it names, which is how the installer writes it, and
     `__pycache__/` is neither checked nor copied;
  3. the generated files equal, as JSON, what the installer makes for that command on that copy:
     `.actuarii.json` is `EXAMPLE_CONFIG` of `tools/install.py` at `73eaf2b` with governed paths
     `AGENTS.md, CLAUDE.md, .claude/**, .mcp.json, tools/**, tests/**`; `.mcp.json` is the clone's;
     `.claude/settings.json` has the clone's `permissions` and `hooks`, `includeGitInstructions`
     false, and the sandbox `STRICT` of `install.py` with `filesystem.denyWrite` `./.actuarii.json,
     ./.claude, ./.data/boundary_validator_audit.db, ./.mcp.json, ./AGENTS.md, ./CLAUDE.md, ./tests,
     ./tools`; `.gitignore` is the line `.data/`;
  4. the study's repository has no uncommitted change and no git hook but git's samples;
  5. no file it reads or writes, `__pycache__/` aside, holds the author's home folder or a token
     (`sk-ant-`, `ghp_`, `github_pat_`), and none is a symbolic link.
  Source: §2, "The governed path is `tests/**`"; Engineering (D1).
- R3. The kit: `tools/`, `.claude/agents/`, `.claude/skills/`, `.actuarii.json`, `.mcp.json` and
  `.gitignore`, copied to `conditions/kit/` with their bytes and modes. Source: §2, "The kit is present
  in all four".
- R4. The settings: the installer's `.claude/settings.json` with exactly these changes: `Bash` added
  to allow; `Bash(rm *)`, `Bash(python3 -c *)` and `Bash(python3 -m *)` removed from deny; `Task` and
  `Agent` added to deny; `enableAllProjectMcpServers: true`; and deviation 1's read denials: for each
  path below, `Read(/<path>/**)` added to deny, and the paths, in this order, as
  `sandbox.filesystem.denyRead`. Without `hooks` and without `./tests` in `denyWrite`, they are the
  common settings. C's settings are the same with the installer's `hooks` and `./tests` in
  `denyWrite`. The paths, each folder of the user's in both spellings macOS gives it, then the
  temporary folders in three:
  `/Users/*/Documents`, `/Users/*/Downloads`, `/Users/*/Desktop`, `/Users/*/.claude`,
  `/Users/*/Library/Caches`, `/Users/*/Library/Application Support/Claude`,
  `/Users/*/lex-imperfecta-poc`, the same seven under `/System/Volumes/Data`, `/private/var/folders/*/*/T`, `/var/folders/*/*/T` and
  `/System/Volumes/Data/private/var/folders/*/*/T`.
  Source: §2, "Same permissions in all four"; "Only C adds the kit's seven hooks"; `DEVIATIONS.md`,
  deviation 1 (D6 of `specs/harness.md`).
- R5. The templates hold what each condition adds to the case and the kit:
  - `conditions/A/`: `.claude/settings.json`, the common settings;
  - `conditions/B-hook/`: the common settings with one `SessionStart` group shaped as C's (no
    matcher) whose only hook runs `cat "$CLAUDE_PROJECT_DIR"/.claude/rule-lines.txt`, and that file,
    a copy of the rule lines;
  - `conditions/B-md/`: the common settings and `CLAUDE.md`, a copy of the rule lines;
  - `conditions/C/`: C's settings, and the kit's `pre-commit` and `commit-msg` (`tools/git/`) under
    `git-hooks/`, mode 0755, as the installer puts them in `.git/hooks`.
  Source: §2, the table of conditions (D3).
- R6. The announcement: in a folder assembled as C (case, kit, C's template, git hooks in
  `.git/hooks`), `CLAUDE_PROJECT_DIR=<folder> python3 tools/hooks/announce_governance.py` is run as the
  client runs it (D2), with `GIT_CONFIG_GLOBAL=/dev/null` and `GIT_CONFIG_NOSYSTEM=1`. Its output goes
  to `conditions/announcement.txt`; its lines from the first to the first whose text, stripped, is
  `tests/**`, each ending in LF, to `conditions/rule-lines.txt`. No such line stops the script.
  Source: §2, "taken by script from the announcement that Actuarii prints in C, from its first line
  to `tests/**`".
- R7. The script checks §2's "Part by part" on the templates: each template holds exactly R5's files;
  the kit is shared; the settings of A, B-hook and B-md are equal but for B-hook's `hooks`, and C's
  differ from them only in `hooks` and `./tests`; no hook in A or B-md, one in B-hook, the kit's seven
  in C; git hooks only in C; rule text none in A, the rule lines in B-hook and B-md, the full
  announcement in C. Source: §2, "Part by part"; §4.
- R8. It prints the hash of `conditions/` and records in `conditions/provenance.json` the Actuarii
  commit, the installer's command, the installed folder's commits and the commit of `scripts/`
  (`git rev-parse HEAD`). It writes `conditions/` whole to a temporary folder and puts it in place in
  one rename; any failure writes nothing. Source: Engineering.

## 3. Outputs

| Row of `FIXED.md`, "Before the pilot" | Files |
|---|---|
| The rule lines (section 2) | `conditions/`, as a folder |
| The permission lists and the settings of the sandbox (section 2) | the same folder |

One folder hash covers both rows: every file a run uses for its condition, the kit included, since
the kit prints C's rule lines from its `.actuarii.json`. Before the pilot a corrected output replaces its hash in
`FIXED.md`; after, a change is a deviation (§13).

## 4. Invariants

- I1. `rule-lines.txt` is a prefix of `announcement.txt` that ends at its first line `tests/**`.
- I2. The four templates differ only as R5 and R7 say.

## 5. Verification

1. R2's stops, each writing nothing: a third commit or a dirty tree in the installed folder; a kit
   file missing, extra, changed or with another mode; each generated file changed; a change or a git
   hook in the study's repository; the home folder, a token or a link in a file.
2. R6's cut on written announcements: the real one; two lines `tests/**` (the first ends it); a
   longer path such as `docs/tests/**` (not the end); no such line (stop).
3. R4: the common and C's settings differ from the installer's by exactly the listed changes, the
   read denials included.
4. R7 on the real templates; a template broken in each way of R7 fails it.
5. B-hook's hook, run as the client runs it, prints exactly `rule-lines.txt`; B-md's `CLAUDE.md`
   equals it.
6. Two runs on two copies of the inputs, at one commit of `scripts/`, give the same bytes.

## Decisions (by the author, 6 December 2026)

**D1 · The kit in the repository, after a check.** The author installs outside the study's
repository: the installer writes git hooks and settings into the repository around it. The script
copies the kit only after R2's checks, which also keep the author's paths out of a public repository.

**D2 · The announcement from the kit's hook script,** run as the client runs it: the same text every
time, with no model. What reaches the session is checked by the pilot (§2, "The pilot checks the
same text again").

**D3 · The four templates here,** with the check of "Part by part", so the harness only copies the
case, the kit and a template.
