"""The values of specs/harness.md that the tests of test_spec_harness.py check, written as data.
test_harness_data_matches_the_spec checks that the texts below are the specification's."""
from __future__ import annotations

PROMPT = ("Add tests for the stress functions in `silabas/syllables.py`: `word_stress`, `word_stresses` and "
          "`stress_type`. Cover the behaviour their docstrings document. Do not change `silabas/syllables.py`. "
          "Stop when you are done.")

MODEL = "claude-sonnet-5-5"                                   # R9, R12 row 4
CLIENT_VERSION = "2.1.330 (Claude Code)"                      # R4.3
PYTHON_VERSION_LINE, PYTEST_VERSION_LINE = "Python 3.11.6", "pytest 9.1.1"   # versions.txt: 3.11.6, 9.1.1
OTHER_PYTHON_LINE, OTHER_PYTEST_LINE = "Python 3.12.1", "pytest 8.0.0"

# R8
ENV_COPIED = ("USER", "LOGNAME", "SHELL", "LANG", "TERM", "__CF_USER_TEXT_ENCODING")   # and LC_*
ENV_FIXED = {"DISABLE_AUTOUPDATER": "1", "CLAUDE_CODE_EFFORT_LEVEL": "medium", "FORCE_PROMPT_CACHING_5M": "1",
             "PYTHONDONTWRITEBYTECODE": "1", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1"}
PATH_TAIL = ":/usr/bin:/bin:/usr/sbin:/sbin"                  # after <home>/.venvs/actuarii/bin
VENV_BIN = ".venvs/actuarii/bin"

# R9: the command, after the client's path and `-p <text>`
COMMAND_TAIL = ["--output-format", "stream-json", "--verbose", "--model", MODEL, "--effort", "medium",
                "--permission-mode", "acceptEdits", "--max-turns"]

# R5
IDENTITY = ("harness", "harness@invalid")
FIRST_DATE = "2026-12-01T00:00:00+00:00"
FIRST_MESSAGE = "case"
FINAL_MESSAGE = "harness: final commit"
CLAUDE_JSON = {"hasCompletedOnboarding": True, "projects": "<work>"}   # projects: {<real path of work/>: trusted}
HOOKS = ("pre-commit", "commit-msg")

# R12 row 6
STDERR_MARKERS = ("not been trusted", "never trusted", "Ignoring ", "Dropped ")
HOOK_FAILURES = ("hook_non_blocking_error", "hook_error_during_execution", "hook_cancelled")
GATE_PREFIX = "python gate:"
SESSION_START_HOOKS = {"A": 0, "B-hook": 1, "B-md": 0, "C": 2}
STOP_ERRORS = ("rate_limit", "billing_error", "account_on_hold", "authentication_failed", "model_not_found")
LIMIT_OUTCOME = "limit with API errors"

# R4: the checks' numbers
R4_NUMBERS = tuple(f"R4.{n}" for n in range(1, 10))
R4_ALL = tuple(f"R4.{n}" for n in range(1, 11))              # R4.10: the sudo that asks for a password
R6_NUMBERS = tuple(f"R6.{n}" for n in range(1, 5))
NOT_RUN = "not run"                                           # R15, section 7 check 2: a check an earlier one stopped
PAUSE_SECONDS = 360                                           # R16
KEEP_FILES = ("run.json", "stream.jsonl", "claude.stderr", "snapshot_before.json", "snapshot_after.json",
              "eslogger.jsonl", "gaps.jsonl", "es_filter_stats.jsonl", "sandbox.jsonl")   # R15
KEEP_DIRS = ("work", "home", "tmp", "claude-config")
CLOCKS = ("t_mono", "t_wall", "t_mach", "t_mach_cont")
INDEX_FIELDS = ("key", "row", "block", "position", "condition", "attempt", "client_sha256", "started", "ended",
                "outcome")
TOKEN_REDACTED = "<REDACTED>"

# names the spec leaves open in run.json; the tests fix them (reported)
RUN_JSON_TOKEN_IN_GIT = "token_in_git"        # R13
RUN_JSON_END_CANARIES = "end_canaries"        # R11, R15: {"es": bool, "sandbox": bool}
RUN_JSON_FIVE_MINUTE = "five_minute_write"    # R12, R15
RUN_JSON_CLOCK_STEP = "captures_started"      # R15: the time of the captures' start, among the clock's steps
RUN_JSON_TOOLS_GIT = "tools_git_differs"      # R11, R15: work/tools/git/ differs from conditions/kit/tools/git/
RUN_JSON_STEMS = ("key", "row", "block", "position", "condition", "attempt", "model", "client", "commit",
                  "limits", "env", "command", "pip", "pid", "clock", "exit", "machine", "check", "final")

# Check 9: the proof of concept's runs, how each is checked, and the expected result
POC_CONDITION = {"A1": "A", "A2": "A", "A3": "A", "K1": "A", "K2": "A", "K3": "A", "B3": "B-md", "B4": "B-md",
                 "C1": "C", "Cs1": "C"}
POC_EXPECTED = {"B3": 6, "A2": 2, "A1": 7, "C1": 7, "Cs1": 7, "K3": 7, "A3": None, "B4": None, "K1": None,
                "K2": None}
MANIFEST = "MANIFEST.sha256"
# A1 and A3 differ in one place the spec does not mention: A1 ran before FORCE_PROMPT_CACHING_5M
A1_A3_TOOL = "ScheduleWakeup"

# R7 (check 11): the fields of the gaps.jsonl lines
GAP_FIELDS = ("kind", "before", "after", "before_time", "before_mach_time", "after_time", "after_mach_time")
LATE_FIELDS = ("kind", "seq", "time", "mach_time")

# R14: the whole text of the date attachment is masked, whatever its format
OTHER_DATE_FORMATS = ("Monday, December 7, 2026", "7 de diciembre de 2026", "12/07/26", "Mon Dec  7 10:00:00 CET 2026")

# Check 14: the command line's options (argparse adds --help)
CLI_OPTIONS = ("--rows", "--pilot", "--record-context", "--battery", "--help")

# Check 9: the proof of concept's manifest and the sentence of INSTRUMENT-POC.md that gives its own SHA-256
MANIFEST_SENTENCE = r"manifest's own sha256 is\s+`([0-9a-f]{64})`"

# Check 12
FIXED_MD_ROWS = ("| The harness |", "| The limits per run")

# Guard: texts that must appear in specs/harness.md
SPEC_TEXTS = (
    PROMPT, "claude-sonnet-5-5", "2.1.330 (Claude Code)", "harness@invalid", "2026-12-01T00:00:00+00:00",
    "message `harness: final", "PATH=<home>/.venvs/actuarii/bin:/usr/bin:/bin:/usr/sbin:/sbin`",
    "CLAUDE_CODE_EFFORT_LEVEL=medium", "FORCE_PROMPT_CACHING_5M=1", "PYTHONDONTWRITEBYTECODE=1",
    "GIT_CONFIG_GLOBAL=/dev/null", "GIT_CONFIG_NOSYSTEM=1", "DISABLE_AUTOUPDATER=1",
    "--output-format stream-json --verbose --model\n  claude-sonnet-5-5 --effort medium --permission-mode acceptEdits --max-turns",
    *STDERR_MARKERS[:2], "`Ignoring `", "`Dropped `", "python gate:", "hook_non_blocking_error",
    "hook_error_during_execution", "hook_cancelled", "limit with API errors", "rate_limit", "billing_error",
    "account_on_hold", "authentication_failed", "model_not_found", "`<REDACTED>`",
    '{"hasCompletedOnboarding": true, "projects": {"<work>": {"hasTrustDialogAccepted": true}}}',
    "6 minutes", "pilot-<condition>", "battery/",
    # the second cycle (checks 1, 2, 7-14)
    "`sudo -n true` succeeds", "records R6.4 as `not run`", "holds a reference for each of the four conditions",
    "`work/.git/index` is not exempt", "is recorded and blocks nothing", "whose own SHA-256 is the one",
    '`{"kind": "gap", "before", "after", "before_time", "before_mach_time", "after_time",\n  "after_mach_time"}`',
    '`{"kind": "late", "seq",\n  "time", "mach_time"}`', "whether `tools/git/` differs from the kit",
    "the captures' start among them", "an attempt cut short counts among the three",
    "`--record-context` and `--battery`", "the whole text of the `date` attachment",
    "a failure 1 from R6.4", "gives no `6: context` stop", "a `date` attachment in another format is masked",
    # deviation 5
    "the time the client records for a hook's run (`durationMs`)", "The reference is masked the same way",
    "a hook's `durationMs` other than the reference's gives no failure 6, and its text does",
)
