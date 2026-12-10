# Errata

Errors in the frozen text, found after the freeze, that change nothing the study does. The frozen
files are not edited; the report lists every erratum. A correction that changes what the study does
is a deviation (`DEVIATIONS.md`).

| # | Date | Where | Error | Why nothing changes | Raised by | Commit |
|---|---|---|---|---|---|---|
| 1 | 4 December 2026 | `protocol/PREDICTIONS.md`, sections 1 and 4 | Template remnants: "For each cell: the letter you expect … Leave "—" …" is an instruction to the author; "each with the same five parts" lists four, and "C against B-md" has two. | No prediction, range, letter or criterion of refutation is in them. | The author | |
| 2 | 4 December 2026 | `protocol/PREDICTIONS.md`, H2, "Against" | "costs about 1.9 s" is Actuarii's median for another span (an interactive round trip). The proof of concept measured about 200 ms for a receipt and its write (`INSTRUMENT-POC.md`). | H2's prediction and criterion of refutation do not use it. | The author | |
| 3 | 4 December 2026 | `protocol/PROTOCOL.md`, section 9, "Thresholds (Δ)" | The Δ of about 940 ms for the cost per governed write is half of that same 1875 ms, and applies to nothing: the instrument table has no letters (section 7). The cost is read against `PREDICTIONS.md`, section 3. | No letter uses it. Using it would be a deviation. | The author | |
| 4 | 7 December 2026 | `protocol/PROTOCOL.md`, section 2, "With the date and the run's paths and identifiers masked" | It says the context of the first model call was identical in A1 and A3. They differ in the text of one tool, `ScheduleWakeup`, which names the prompt cache's lifetime: A1 ran before `FORCE_PROMPT_CACHING_5M` was set, A3 after. | Every run of the study sets the variable (R8 of `specs/harness.md`), so the text is the same in all of them; the context check compares a run with the pilot's reference of its condition (D5). | The tests of `specs/harness.md`, on the real traces | |
| 5 | 10 December 2026 | `protocol/PROTOCOL.md`, section 9, "Letters" | N's reading, "a condition has fewer valid runs than the minimum", leaves out the other cause the protocol gives for N: fewer than 16 blocks with both runs valid and known for the measure, when invalid runs fall in different blocks or runs are unknown (section 9, "Pairs by block"; section 6, "Gaps in observation"). | When a cell is N does not change, nor any letter. An N of that cause reads "fewer than 16 blocks have both runs valid and known for the measure" (R12 of `specs/analysis.md`). | The phase 1 review of `specs/analysis.md` | |
