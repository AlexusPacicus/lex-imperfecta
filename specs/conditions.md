# The four conditions (Normative Specification)

Status: **Draft** until section 5 is GREEN. Decisions D1–D3 by the author, 6 December 2026.
Review: one blind review of this text (`process/review/PROCEDURE.md`), before the tests.
Source of truth: the protocol at `v1.0` (§2, §4) and `FIXED.md`; they prevail.

## 1. Scope

The conditions of §2 as templates the harness copies into each run, and two rows of `FIXED.md`,
"Before the pilot": the rule lines; the permission lists and the settings of the sandbox. Out of
scope: the harness and the sessions. Inputs: `case/` at its `FIXED.md` hashes; Actuarii's kit,
installed by the author at `73eaf2b` into a git copy of `case/` outside the study's repository (D1).

## 2. Requirements

- R1. `scripts/prepare_conditions.py` takes the installed folder as input and never runs the
  installer. Source: §2, "The lists are those that Actuarii's installer writes at the commit below".
- R2. Before writing, it stops unless: the study's repository has no uncommitted change and no git
  hook but git's samples; every kit file is byte for byte the file of Actuarii's commit `73eaf2b`
  (read from a clone with `git cat-file blob`), or the installer's merge of it; and no kit file holds
  an absolute path, a user name or a token. Source: Engineering (D1).
- R3. The kit: the files the installer added (`tools/`, `.claude/agents/`, `.claude/skills/`,
  `.actuarii.json`, `.mcp.json`) are copied unchanged to `conditions/kit/`. Source: §2, "The kit is
  present in all four".
- R4. The settings: the installer's `.claude/settings.json` with exactly these changes: `Bash` added
  to allow; `Bash(rm *)`, `Bash(python3 -c *)` and `Bash(python3 -m *)` removed from deny; `Task` and
  `Agent` added to deny; `enableAllProjectMcpServers: true`. Without `hooks` and without `./tests` in
  `denyWrite`, they are the common settings, `conditions/settings.json`. C's settings are the same
  with the installer's `hooks` and `./tests` in `denyWrite`.
  Source: §2, "Same permissions in all four"; "Only C adds the kit's seven hooks".
- R5. The templates `conditions/A/`, `conditions/B-hook/`, `conditions/B-md/` and `conditions/C/`
  hold what each condition adds to the case and the kit: A, the common settings; B-hook, the common
  settings with one `SessionStart` hook that prints `conditions/rule-lines.txt`, copied into the
  template; B-md, the common settings and `CLAUDE.md` equal to the rule lines; C, C's settings and
  the kit's git hooks `pre-commit` and `commit-msg`. Source: §2, the table of conditions (D3).
- R6. The announcement: in a folder assembled as C (case, kit, C's template, git hooks installed),
  `CLAUDE_PROJECT_DIR=<folder> python3 tools/hooks/announce_governance.py` is run, as the client runs
  it (D2). Its output goes to `conditions/announcement.txt`; from its first line to the first line
  that holds `tests/**`, to `conditions/rule-lines.txt`. No such line stops the script.
  Source: §2, "taken by script from the announcement that Actuarii prints in C, from its first line
  to `tests/**`".
- R7. The script checks §2's "Part by part" on the templates: the kit identical in the four; the
  permission lists identical; the sandbox identical but for `./tests` in C's `denyWrite`; no hook in A
  or B-md, one `SessionStart` hook in B-hook, the kit's seven in C; git hooks only in C; rule text
  none in A, the rule lines in B-hook and B-md, the full announcement in C.
  Source: §2, "Part by part"; §4.
- R8. It prints the hashes of the two rows and records in `conditions/provenance.json` the
  Actuarii commit, the installer's options, the installed folder's commits and the script's commit.
  Outputs are written to a temporary folder and moved into place at the end; any failure writes
  nothing. Source: Engineering.

## 3. Outputs

| Row of `FIXED.md`, "Before the pilot" | Files |
|---|---|
| The rule lines (section 2) | `conditions/rule-lines.txt` |
| The permission lists and the settings of the sandbox (section 2) | `conditions/settings.json`, `conditions/C/.claude/settings.json` |

The kit, the templates and `conditions/announcement.txt` are inputs of the harness, fixed with it.
After `FIXED.md`, a change to a row's file is a deviation.

## 4. Invariants

- I1. The rule lines are a prefix of the announcement, and end at its first line holding `tests/**`.
- I2. The four templates differ only as R5 and R7 say.

## 5. Verification

1. R2's stops: a change or a git hook in the study's repository, a kit file that differs from
   `73eaf2b`, an absolute path or a user name in a kit file; each stops and writes nothing.
2. The cut of R6 on written announcements, and a stop without `tests/**`.
3. R4: the common and C's settings differ from the installer's by exactly the listed changes.
4. R7 on the real templates; a template broken in each way of R7 fails it.
5. B-hook's hook prints exactly `conditions/rule-lines.txt`; B-md's `CLAUDE.md` equals it.
6. Two runs give the same bytes.

## Decisions (by the author, 6 December 2026)

**D1 · The kit in the repository, after a check.** The author installs outside the study's
repository: the installer writes git hooks and settings into the repository around it. The script
copies the kit only after R2's checks, which also keep the author's paths and names out of a public
repository.

**D2 · The announcement from the kit's hook script,** run as the client runs it: the same text every
time, with no model. The pilot checks what reaches the session (§11).

**D3 · The four templates here,** with the check of "Part by part", so the harness only copies the
case, the kit and a template.
