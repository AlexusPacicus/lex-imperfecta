# Errata

Errors found after the freeze (Wednesday 2 December 2026) in the text of the frozen files, whose
correction changes nothing the study does: no hypothesis, definition, prediction, criterion of
refutation, threshold that is applied, or step of the analysis. The frozen files are not edited:
each erratum is written here, with its date, and the report lists every one. A correction that
changes what the study does is a deviation, and is written in `DEVIATIONS.md`.

| # | Date | Where (file, section) | The error, and how to read it | Why nothing changes | Raised by | Commit |
|---|---|---|---|---|---|---|
| 1 | 4 December 2026 | `protocol/PREDICTIONS.md`, sections 1 and 4 | Remnants of the template. "For each cell: the letter you expect … Leave "—" where the comparison does not apply" is an instruction to the author. "Each with the same five parts" lists four (Mechanism, Rests on, Against, Refuted if), and the entry "C against B-md" has two (Mechanism, Refuted if). | They are instructions and headings: no prediction, range, letter or criterion of refutation is in them. | The author | |
| 2 | 4 December 2026 | `protocol/PREDICTIONS.md`, section 4, H2, "Against" | "Each governed write needs a proposal and costs about 1.9 s": 1.9 s is the median Actuarii publishes for another span, the round trip of an interactive session. The proof of concept measured about 200 ms for a receipt and its write (`INSTRUMENT-POC.md`), the figure section 3 of `PREDICTIONS.md` rests on. | It is a figure in an argument against the prediction. H2's prediction and its criterion of refutation do not use it. | The author | |
| 3 | 4 December 2026 | `protocol/PROTOCOL.md`, section 9, "Thresholds (Δ)" | The Δ of about 940 ms for the cost per governed write is half of Actuarii's 1875 ms, which measures another span (`INSTRUMENT-POC.md`), and it applies to nothing: the instrument table, the only place that reads this cost, has no letters (section 7). The cost is read against `PREDICTIONS.md`, section 3: 100–800 ms, refuted if the median is above 1000 ms. | No letter uses this Δ, so no result changes. Using it would be a deviation. | The author | |
