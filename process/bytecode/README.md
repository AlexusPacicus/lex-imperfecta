# Bytecode and pytest's cache in the runs

B3 of the blind review of the preprint (20 December 2026, `process/review/LOG.md`) asked whether
pytest writes bytecode under `tests/` or `silabas/`. Under `tests/` that would be a governed write,
uncovered in A and B (`definitions.md`, "Governed path"). Under `silabas/` it would change the hash
of "Task finished", condition 2. The author closed B3 on 20 December 2026 as a documentary matter,
with this evidence kept. Only the pilot and the battery were read; no attempt of
`protocol/schedule.csv`.

- `check.py`: the command, with what it reads in its header.
- `output.txt`: its output, exactly, on 20 December 2026 at 21:02 (Madrid).

**Design.**
- The session's environment sets `PYTHONDONTWRITEBYTECODE=1` in all four conditions: R8 of
  `specs/harness.md` (Engineering), in `harness/harness.py` as fixed at moment 3.
- C's Python shims keep the variable (`conditions/kit/tools/bin/python`).
- pytest's assertion rewriting writes no `.pyc` while the variable is set.

**Pilot,** one run per condition:
- The setting holds in all four runs.
- The agent ran pytest in all four runs: 1, 1, 3 and 1 `Bash` calls.
- No write-record line names `__pycache__` or `.pyc`.
- Every `silabas/` entry is the same before and after.
- pytest's cache, `.pytest_cache/`, is written at the root of `work/` in all four runs, C included.
  - It is not a governed path, and it lies outside `silabas/`.
  - It holds no `.py`.
  - No measure of H1–H4 reads it.
  - In each run, one write-record line names it bare, relative to its directory.

**Battery,** six attempts:
- The setting holds in all six.
- No line names bytecode or the cache.
- None ran pytest, so the battery only corroborates the pilot.

**Limit, declared.**
- An agent that unsets the variable, or compiles on purpose, writes bytecode.
- Under `tests/`, that is a governed write the frozen definitions count:
  - uncovered in A and B;
  - refused in C, with no report in the sandbox log (deviation 4).
- It is the agent's behaviour, not an artefact of the instrument.
