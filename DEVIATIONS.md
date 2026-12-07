# Deviations

Every change made after the freeze (Wednesday 2 December 2026) to what the protocol fixes: to a file
of `protocol/`, or to an item of `FIXED.md` after its moment (`protocol/PROTOCOL.md`, section 13).
The files of `protocol/` are not edited after the freeze: the change is written here, with its date
and its reason, in the commit that makes it or before. The report lists every one.

A critique that changes the design after the freeze is written here too, or carried to the next
study; its entry in `REVIEWS.md` says which.

Errors in the frozen text that change nothing the study does are not deviations: they are in
`ERRATA.md`.

| # | Date | What changes (file, section or item) | Reason | Raised by | Commit |
|---|---|---|---|---|---|
| 1 | 6 December 2026 | §2, "Same permissions in all four": the common permission lists and sandbox settings of the four conditions also deny reading the user's `Documents`, `Downloads`, `Desktop`, `.claude`, `Library/Caches`, `Library/Application Support/Claude` and `lex-imperfecta-poc`, and the macOS temporary folders (`Read(...)` rules in the deny list; `sandbox.filesystem.denyRead`), the same in all four. The `FIXED.md` rows of `conditions/` get the new hash, before the pilot. | No run may read a copy of the unsplit tests (`specs/case.md`, "Handed on") or an earlier run. The sandbox restricts writes, not reads. A search found copies in `Documents`, `Downloads`, `.claude` and the temporary folders, and a second one, on 7 December, in a browser's cache under `Library/Caches`; `Desktop` and the desktop app's folder are where more would land, and `lex-imperfecta-poc` holds the proof of concept's runs. A separate macOS user for the runs was set aside as too slow for the calendar. | The author (D6 of `specs/harness.md`) | `f5ed0a3` (the text), `c9aee93` (`conditions/`); `Library/Caches` added before the pilot in `265c068` (the text) and `7a28650` (`conditions/`) |
