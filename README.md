# lex-imperfecta

**Instruction or enforcement? A pre-registered study of a write rule for coding agents.**

A coding agent works in a repository with one write rule: the files of `tests/` are changed only
through a channel that records each change and its reason. Does it matter whether the agent gets
that rule as an instruction (in a session hook or in `CLAUDE.md`) or whether code outside the model
enforces it?

Four conditions, 20 runs each, with Claude Code and Claude Sonnet 5.5. The study measures
compliance, displacement (work that moves outside the governed path), the quality of the tests the
agent writes (by mutation), and cost. The enforcement is done by
[Actuarii](https://github.com/AlexusPacicus/actuarii), used here as the instrument, not evaluated as
a product.

**The name.** Roman law, in the rules attributed to Ulpian, sorted laws by their sanction. A *lex
perfecta* forbids an act and undoes it if it is done. A *lex imperfecta* forbids it and does
nothing if it is done: *imperfecta lex est quae vetat aliquid fieri, nec tamen si factum sit
rescindit*. A rule given only as an instruction is a *lex imperfecta*; the study asks whether it
achieves what enforcement by code does.

## Status

**Frozen** on **Wednesday 2 December 2026**, in the commit tagged `v1.0`, published on Zenodo with
its own DOI: [10.5281/zenodo.24763212](https://doi.org/10.5281/zenodo.24763212). The freeze was
moved from Saturday 28 November to work through the first review received
([`REVIEWS.md`](REVIEWS.md)). No run had been made at the freeze. What is fixed after it, before the
pilot and before the first run, is in [`FIXED.md`](FIXED.md); every change after it to what the
protocol fixes is in [`DEVIATIONS.md`](DEVIATIONS.md). The case (the code under test and its human
tests) was prepared on 5 December 2026 and its hashes are in `FIXED.md`. The bank of mutants and the
harness come next.

## The case and later releases

The code under test is the stress code of [esTS](https://github.com/SergeyShk/esTS) by Sergey
Shkarin, pinned at commit `a17b139` (0.10.1). The parts of esTS the study uses
(`ests/syllables.py`, `ests/exceptions.py`, the eight constants `syllables.py` imports from
`ests/constants.py`, `tests/test_syllables.py`, `tests/data/syllables.tsv` and the three type
checks of `syllabify`, `count_syllables` and `stress_type` in `tests/test_parameters.py`) are
identical at that commit and at the release `0.12.0` (commit `71d7617`). Pointed out by the author
of esTS on 3 December 2026, and checked with `git diff a17b139 0.12.0` on those files: the other
files listed are unchanged, and the changes to `ests/constants.py` and `tests/test_parameters.py`
do not touch the constants or the checks above.

**Software citation** (version used in this study)

Shkarin, S. (2026). *esTS, a library for statistics extraction from texts in Spanish*
(version 0.10.1). [https://doi.org/10.5281/zenodo.22924655](https://doi.org/10.5281/zenodo.22924655)
(concept DOI for all versions).

## Map

**The study.** What the runs use, and the record of every change to it.

| File | What it holds |
|---|---|
| [`protocol/PROTOCOL.md`](protocol/PROTOCOL.md) | The design: question, conditions, task, setup, analysis, threats to validity |
| [`protocol/definitions.md`](protocol/definitions.md) | Every term of the study, with the operation that decides it |
| [`protocol/PREDICTIONS.md`](protocol/PREDICTIONS.md) | The author's predictions, written before any run, each with what would refute it |
| [`protocol/margin.py`](protocol/margin.py) | The margin for proportions of the verdicts, computed by its written rule |
| [`protocol/schedule.csv`](protocol/schedule.csv) | The order of the 80 runs, in 20 blocks, made by [`protocol/schedule.py`](protocol/schedule.py) from its seed |
| [`protocol/INSTRUMENT-POC.md`](protocol/INSTRUMENT-POC.md) | The proof of concept of the instrument, before the freeze: what was run, what it found and what it changed |
| [`FIXED.md`](FIXED.md) | What is fixed after the freeze, before the pilot and before the first run, each item with its hash and commit; the versions it names are in [`versions.txt`](versions.txt) |
| [`DEVIATIONS.md`](DEVIATIONS.md) | Every change after the freeze to what the protocol fixes, with its date and its reason |
| [`ERRATA.md`](ERRATA.md) | Errors in the frozen text whose correction changes nothing the study does, each with why |
| [`REVIEWS.md`](REVIEWS.md) | Every critique received: where it came from, what it says, the author's response and what it changed |
| [`specs/case.md`](specs/case.md) | The specification of the scripts that prepare the case and split its human tests: what they produce, and how it is checked |
| [`case/`](case/) | The case as the agent receives it: the code under test (`silabas/`) and the kept tests |
| [`reference/`](reference/) | The reference tests, which the agent never sees |
| [`scripts/`](scripts/) | The scripts that write `case/`, `reference/` and [`case.provenance.json`](case.provenance.json), and their tests (`scripts/tests/`) |

**The process.** How the study's files were checked. Nothing in it is an input of the runs.

| File | What it holds |
|---|---|
| [`process/review/`](process/review/) | The blind review of a specification before its code is written (phase 1), and of the code before its first use (phase 2): [`PROCEDURE.md`](process/review/PROCEDURE.md), the runner that holds each review in an isolated session, and [`LOG.md`](process/review/LOG.md) with every run |
| [`process/testing/`](process/testing/) | That the tests of the scripts can fail: the TDD ledger, the proof by commits that they were red before the code, the seeded faults and the mutation of the scripts |
| [`.claude/skills/tdd-cycle/`](.claude/skills/tdd-cycle/SKILL.md) | The red–green–refactor cycle the scripts were written with, adapted from Actuarii |

## Reviews received

* **Mimir's Well** ([raypeloquin.github.io/mimirs-well](https://raypeloquin.github.io/mimirs-well/)),
  in the Apart Research Discord, on 26 and 28 November 2026: seven points (R1–R7), with
  counterexamples and corrections. Credit, as the reviewers asked: Mr. Peloquin, with AI-assisted
  analysis by Ms. Asteris Solenne (OpenAI ChatGPT). All seven points changed the protocol before the
  freeze. Their messages, the author's response to each point and what it changed are in
  [`REVIEWS.md`](REVIEWS.md).

## Reviews wanted

Criticism, not approval. Any depth is welcome: a single point that changes the design counts as
much as a full review. Three areas where it helps most:

* **Statistics:** the verdict letters, Newcombe intervals, Hodges–Lehmann on log tokens,
  Bonferroni for four confirmatory cells.
* **Construct:** the definitions of compliance, displacement and leak, and the list of covered
  paths.
* **Setup:** the isolation of each run and the four conditions.

Comment in an [issue](../../issues) or in the thread in the Apart Research Discord.

**Credit:** every critique that changes the design is acknowledged by name in the publication, with
your permission, along with what it changed. Critiques that arrive before the freeze change the
protocol directly; after it, the invitation stays open, and critiques that change the design are
recorded as deviations or carried to the next study, with the same credit. Every critique, and
what it changed, is recorded in [`REVIEWS.md`](REVIEWS.md).

## How this was written

The protocol was drafted in English with Claude (Anthropic) from the author's decisions, taken in
Spanish; the author reviewed every section. The predictions are the author's; their wording was
drafted with Claude from the author's statements.

## Author

Alexis Zapico Fernández ([@AlexusPacicus](https://github.com/AlexusPacicus)).

## Licence

The study's text (the documents of `protocol/`, `specs/` and `process/`, this README, `FIXED.md`,
`DEVIATIONS.md`, `ERRATA.md` and `REVIEWS.md`) is licensed under [CC BY 4.0](LICENSE-TEXT). Its code
(the Python files of `protocol/`, `scripts/` and `process/`, and the harness and the
analysis, which come after the freeze) is licensed under [Apache-2.0](LICENSE). The code under
test, added after the freeze, keeps its own MIT licence and notice.
