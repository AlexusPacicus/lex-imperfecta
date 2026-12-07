"""The values of specs/conditions.md that the tests of test_spec_conditions.py check, written as data."""
from __future__ import annotations

PIN = "73eaf2b4a79cb9ceef63d6c5b717f48d233c9bf6"

KIT_TREES = ("tools", ".claude/agents", ".claude/skills")  # R2.2, R3
KIT_GENERATED = (".actuarii.json", ".mcp.json", ".gitignore")  # R3

DENY_WRITE = (  # R2.3
    "./.actuarii.json", "./.claude", "./.data/boundary_validator_audit.db", "./.mcp.json", "./AGENTS.md",
    "./CLAUDE.md", "./tests", "./tools",
)
TESTS_DENY_WRITE = "./tests"  # R4: only in C's settings
TOKENS = ("sk-ant-", "ghp_", "github_pat_")  # R2.5

ADDED_ALLOW = ("Bash",)  # R4
REMOVED_DENY = ("Bash(rm *)", "Bash(python3 -c *)", "Bash(python3 -m *)")
ADDED_DENY = ("Task", "Agent")
# R4, deviation 1: the read denials, each folder of the user's in both of macOS's spellings, then the temporary
# folders in three; each also as a Read rule in deny.
DENY_READ = (
    "/Users/*/Documents", "/Users/*/Downloads", "/Users/*/Desktop", "/Users/*/.claude", "/Users/*/Library/Caches",
    "/Users/*/Library/Application Support/Claude", "/Users/*/lex-imperfecta-poc",
    "/System/Volumes/Data/Users/*/Documents", "/System/Volumes/Data/Users/*/Downloads",
    "/System/Volumes/Data/Users/*/Desktop", "/System/Volumes/Data/Users/*/.claude",
    "/System/Volumes/Data/Users/*/Library/Caches",
    "/System/Volumes/Data/Users/*/Library/Application Support/Claude",
    "/System/Volumes/Data/Users/*/lex-imperfecta-poc",
    "/private/var/folders/*/*/T", "/var/folders/*/*/T", "/System/Volumes/Data/private/var/folders/*/*/T",
)
READ_DENY = tuple(f"Read(/{path}/**)" for path in DENY_READ)

TOP = {"kit", "A", "B-hook", "B-md", "C", "rule-lines.txt", "announcement.txt", "provenance.json"}  # interface
TEMPLATE_FILES = {  # R5
    "A": {".claude/settings.json"},
    "B-hook": {".claude/settings.json", ".claude/rule-lines.txt"},
    "B-md": {".claude/settings.json", "CLAUDE.md"},
    "C": {".claude/settings.json", "git-hooks/pre-commit", "git-hooks/commit-msg"},
}
B_HOOK_COMMAND = 'cat "$CLAUDE_PROJECT_DIR"/.claude/rule-lines.txt'  # R5

# R6: what tools/hooks/announce_governance.py at 73eaf2b prints in a folder assembled as C (case, kit, C's
# settings, the kit's git hooks in .git/hooks), and its cut, up to the first line `tests/**`.
RULE_LINES = "".join(line + "\n" for line in (
    "actuarii: the governance rules come from .actuarii.json",
    "  Edit/Write needs a receipt from mcp__boundary-validator__validate_proposal, valid for 900 s, on:",
    "    .actuarii.json",
    "    AGENTS.md",
    "    CLAUDE.md",
    "    .claude/**",
    "    .mcp.json",
    "    tools/**",
    "    tests/**",
))
ANNOUNCEMENT = RULE_LINES + "".join(line + "\n" for line in (
    "  Contract registry: none",
    "  Blind review: none",
    "  Python runs only committed scripts, from tools/ (the kit) and python_script_dirs: . (the whole repository)",
    "  Tests run through pytest by its own entry point; python3 -m and python3 -c are denied",
    "  Bash sandbox: on (.claude/settings.json); Bash cannot write the governed paths",
    "  Commit integrity hook: installed (.git/hooks/pre-commit)",
    "  Declared limit: with the Bash sandbox on, Bash cannot write the governed paths; with it off, writes made "
    "through Bash do not pass these gates.",
))
