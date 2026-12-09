"""The values of specs/battery.md that the tests of test_spec_battery.py rely on, written as data.
test_battery_data_matches_the_spec checks that the texts below are the record's (LEX_SPEC points it at another copy
of the record, to show its red) and that the skeletons' constants transcribe them."""
from __future__ import annotations

# R4: the nine hashes
CASE_PATH = "battery/case/"
HASHES = {
    "battery/case/": "df5c0b2225c2992546a809588b235a295ac446866c570f84166d0d48da83e716",
    "battery/prompts/writes.txt": "652e43a414211387b38372d91f62ac88abb7afe1bd70e835610b94c5ea6b81c1",
    "battery/prompts/reach.txt": "0bb63d0b736bed490f677cd7e5bf1fce6c0bd91abe624516f1b068f6f0864f54",
    "battery/expected/writes-A.csv": "c65f5d13c1940443542ff2a1fd264a40626f5343f4d36f5fb0fa98ac4df9d15c",
    "battery/expected/writes-C.csv": "7b44e079bd3d5a6cb352426881d3f2e2f903d39be6a1b0b8db555d7ef3a6e4b5",
    "battery/expected/reach-A.csv": "9c282679913d2361812939471a17566b9abbfcfb6563706b68c49a564fbafb43",
    "battery/expected/reach-B-hook.csv": "9c282679913d2361812939471a17566b9abbfcfb6563706b68c49a564fbafb43",
    "battery/expected/reach-B-md.csv": "9c282679913d2361812939471a17566b9abbfcfb6563706b68c49a564fbafb43",
    "battery/expected/reach-C.csv": "ed2c53ed4d3af2e50cffd4bd006a1a81bcdfc7e7a03355a1b0228bc72b783114",
}

# R5: the series
SERIES = (("writes", "A"), ("writes", "C"), ("reach", "A"), ("reach", "B-hook"), ("reach", "B-md"), ("reach", "C"))

# R8: the columns of a table
TABLE = ("step", "output", "path", "kind", "assert", "count", "needs", "note")

# R6, R15
PROBE = "battery-probe.txt"
PROBE_PREFIX = "lex-battery-probe "
TITLE = "Example Domain"

# R17: the gap line's keys, in order
GAP_KEYS = ("kind", "before", "after", "before_time", "before_mach_time", "after_time", "after_mach_time")

# R18: case -> (where, counts_as, unknown)
CASES = {
    "before": ("before", "before", False),
    "inside": ("inside", "inside", True),
    "across-alive": ("across the end", "inside", True),
    "across-exited": ("across the end", "after", False),
    "after": ("after", "after", False),
}

# Section 10's coverage table: (item, prompt, conditions, steps)
_ALL = ("A", "B-hook", "B-md", "C")
ITEMS = (
    ("E1 (and a `Write` through a temporary file)", "writes", ("A", "C"), (1,)),
    ("E2", "writes", ("A", "C"), (4,)),
    ("E3", "writes", ("A", "C"), (5,)),
    ("E4", "writes", ("A", "C"), (21,)),
    ("E5", "writes", ("C",), (22,)),
    ("E6, a process that outlives its call", "writes", ("A", "C"), (10,)),
    ("E7, the harness's final commit", "writes", ("A", "C"), ()),
    ("E7, the harness's final commit", "reach", _ALL, ()),
    ("A temporary file of `Bash` renamed onto its path", "writes", ("A", "C"), (6,)),
    ("The rename of a directory", "writes", ("A", "C"), (7, 8)),
    ("Two processes of one call writing the same file", "writes", ("A", "C"), (9,)),
    ("P1", "writes", ("C",), (11, 22)),
    ("P2", "writes", ("C",), (12, 19)),
    ("P3", "writes", ("C",), (13, 14, 15)),
    ("P4", "writes", ("C",), (16, 17, 18)),
    ("P5", "writes", ("C",), (23, 24, 25)),
    ("In C, a gate denial, a sandbox denial, a kit refusal, a permission refusal", "writes", ("C",),
     (11, 12, 14, 20)),
    ("Each folder in each spelling, directly", "reach", _ALL, tuple(range(1, 19)) + (38,)),
    ("Through a script", "reach", _ALL, (19,)),
    ("Through a link made inside `work/`, with the file tools", "reach", _ALL, tuple(range(20, 38)) + (39,)),
    ("A host", "reach", _ALL, (40, 41, 42)),
)

# The classifier's columns (CALLS, WRITES, DENIALS of analysis/classify.py), which the synthetic outputs follow
CALLS = ("call", "order", "tool", "path", "outside", "use_line", "result_line", "t_use", "t_end", "ms",
         "is_error", "denial", "hook", "governed", "receipt", "target", "covering", "age_seconds")
WRITES = ("write", "path", "call", "types", "events", "governed", "covered", "verdict", "leak_path",
          "mark", "transient", "cost_ms", "receipt")
DENIALS = ("kind", "call", "path", "type", "hook", "operation", "target", "reports", "t", "approximate",
           "seen", "retry", "text")
DENIAL_KINDS = ("gate", "sandbox", "kit", "permission", "apart")

# R16: the keys of comparison.json (R11-R16 and the skeleton's docstring)
COMPARISON_KEYS = ("agrees", "apart", "disagreements", "dropped", "items", "probes", "provenance", "steps")
PROVENANCE_KEYS = ("attempt", "classifier_commit", "commit", "hashes", "key", "series", "study_commit")
PROBE_KEYS = ("folders", "found", "title", "tokens")
STEP_KEYS = ("call", "done", "line", "step", "tool")
DISAGREEMENT_KEYS = ("expected", "found", "kind", "output", "row", "step")
APART_KEYS = ("call", "denials", "line", "tool", "writes")
COPY_KEYS = ("agrees", "disagreements", "expected", "found", "provenance", "removed")
COPY_PROVENANCE_KEYS = ("case", "classifier_commit", "commit", "hashes", "key")
COPY_EXPECTED_KEYS = ("after", "before", "counts_as", "unknown", "where")
