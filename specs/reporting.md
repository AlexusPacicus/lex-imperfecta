# Study 1 | Companion tables and figures

Author-approved reporting decisions · 15 December 2026 · Before opening results

This is a reporting plan for the outputs outside analysis/matrix.py (specs/analysis.md D1). Protocol §§5–10 and 13, definitions, fixed records, errata and deviations govern. Apply the decisions below before opening results. They add no verdicts.

## Release order and denominators

Keep attempts separate from scheduled rows and paired blocks. Preserve the actual classifier and scoring commits, input hashes, source keys and evidence references for every derived row. Use a single valid attempt per row. Preserve all failed attempts in the flow table. Separate model or client changes under §6. Do not combine incompatible versions.

**Evidence limits (score R19, D35, review N4).** State in the report that row-level traceability does not establish provenance for each value. Only the four measures in `score.json` (`displacement`, `task_finished`, `test_quality`, `output_tokens`) separate value, provenance and availability. All four use `derived`. The scorer never emits `observed`. Its CSV values carry neither provenance nor availability metadata. Preserve availability and causes where supplied by the supporting reports. Do not infer field-level provenance from a CSV or turn missing observations into zeros. These metadata do not decide study outcomes.

1. Complete the evaluator review and obtain the author's release for experimental use. Protect the human review from automated labels and aggregates (human_review.md).
2. After both human review passes are locked, review repeat discrepancies under score R12.4/R17 and adjudicate suspensions requiring author access to scoring evidence under R22. Preserve the first verdict. Build the R17 table only after discrepancies are documented and suspensions resolved. Isolation failures still stop the session immediately. Record evaluator restrictions affecting subprocess-dependent tests. Diagnostic-only evidence cannot supply an official result.
3. Reconcile instrument failures before interpreting agent outcomes. Match measures.csv to the schedule and cells.csv to pairs.csv. Publish analysis inputs and outputs after §13 redaction and verification.

| Table | Unit | Contents |
|---|---|---|
| T1 Flow | Condition and attempt | Scheduled, attempts, retries, valid, invalid by cause, valid agent failures, observation gaps by location and affected measures. List token-check failures with both totals where available and H3 blocks lost. |
| T2 Instrument | Event or covered path | Expected behaviour, published anchor, observed count and denominator, timing, evidence, discrepancy and consequence. Separate hook, validation, write, start-up, injections, commit detection, receipts and final state. Report P1–P5, U1–U4 and unlisted paths under §7. U3/U4 concern record integrity. No letters or condition contrasts. |
| T3 Confirmatory | Paired block | H1 strict compliance B-hook vs A, H2 displacement C vs A, H3 output tokens C vs B-hook, H4 governed completion C vs B-md. Print m, counts, effect, 98.75% interval, letter and exact reading. For strict compliance include runs with an uncovered governed write on both sides. |
| T4 Behaviour | Valid run by condition | Seven outcomes, four task components, channel first, both compliance components, covered / governed writes, denials, channel calls, retries, detours, within-session compliance and fix cycles with their paths. Include collected and uncollected displacement separately. |
| T5 Quality | Run and rule | Frozen bank counts, floor, reference, exclusions, grades A–F as defined (no E), breadth, depth, uncapped normalised scores with and without assertions, repeat discrepancies and diagnostic exclusions. |
| T6 Cost | Run by condition | Output and reasoning tokens, uncached inputs, cache writes by lifetime, cache reads, API and remaining local time, turns, injected bytes and counts by origin. Keep reasoning within output totals. |
| T7 Human agreement | Reviewed item | See human_review.md. State the actual sample, blind status, shared evidence and disagreements. |

For descriptive binary measures show positive / known and unknown counts. For numeric measures publish run values, median, Q1, Q3, range, available n and missing count by condition. Show zero separately from missing. Report coverage ratios within run, undefined for zero governed writes. Keep ordered coverage outcomes per run, with denials separate. Show how many runs per condition have at least two governed writes and how many lack sufficient observation. Short single-request sessions cannot establish temporal drift. Do not derive transition metrics. Use definitions.md for the full fix-cycle breakdown. No hypothesis tests on these summaries.

## Evidence levels and supplementary reporting

Decisions of 14 December 2026, retained on 15 December before scoring. The T1–T7 identifiers above supersede earlier working table numbers. Attribute each indicator, even within mixed tables, to one of four levels:

- Confirmatory: the four frozen contrasts H1–H4.
- Preregistered exploratory: the other 38 cells and prespecified descriptive measures.
- Post-registration exploratory: additional crosses, intensity, descriptive comparisons under deviation 7, resolution scenarios, missing-data bounds and per-mutant detection profiles (20 December 2026). Give decision dates and distinguish later outcome-informed choices.
- Instrument diagnostics: observation, decisions, mediation, state reconstruction and reproducibility. Assess §7 and the frozen instrument predictions separately.

**T2.** For each property record scope, opportunities, verifiable events, counterexamples and observation limits. Assess as refuted (verified in-scope counterexample), no counterexample observed (exercised with adequate evidence), indeterminate (insufficient evidence), or not exercised (verified absence of opportunities). These assessments add no matrix verdicts. Compare requests, receipts, timing, gate decisions and writes. Keep D10 of `specs/classify.md` unchanged. Separate receipt ages over 900 seconds, denials consistent with expiry, apparently expired permissions and policy discrepancies. Check clocks before attributing cause. Compare the replay under R24 of `specs/classify.md` with final state where eligible. Equal hashes do not exclude transient changes.

**T4 and appendix.** Separate any collected displacement from only uncollected displacement. Show collection, stability and eligibility. Cross displacement with strict compliance, task completion and governed completion, including non-completion without displacement. In C distinguish preceding denials, same-unit detours and subsequent channel use only where order is observable. Per run, divide displaced new tests by all identified new tests, including qualifying collection fallbacks. No new tests means not applicable. Summarise by run without pooling tests.

For each E1–E8 type separate A/B uncovered writes from C leaks. Report affected runs over valid runs with complete write evidence, event counts and the fraction of governed writes of that type affected. Distinguish requests, refusals and materialised writes. Report prior denials, transient-only paths and persistent differences. Preserve indeterminate attribution for multiple writes on one path. Use the classifier's types, allowing overlapping categories.

**T5.** G means governed completion and Q means grade A or B. Show individual rates among valid runs known for each measure. Cross G with Q, lower grades and separately zero kills above floor using runs known for both participating fields. For Q given G use only G-positive valid runs with known quality. State n/N and exclusions by reason. An empty denominator is not applicable. This selected subset cannot identify a causal effect on quality.

**Sensitivity appendix.** On 20 December 2026, before opening experimental results, the author extended the exploratory enumeration to include 17 and 19 pairs. For H1, H2 and H4 enumerate every nonnegative paired count table summing to m = 16, 17, 18, 19 or 20 (969, 1,140, 1,330, 1,540 and 1,771 tables respectively, 6,750 in total). Use the frozen paired interval and exact letter boundaries. Counts describe attainable configurations, never power or probabilities. No probability grid or H3 simulation.

For binary comparisons with both rows valid per block, preserve known values and vary only unknown outcomes within logical constraints. Minimise first minus second by assigning free unknowns zero on the first side and one on the second, then reverse to maximise. Report eligible and complete pairs, compatible difference bounds, whether sign can change and invalid rows separately. These are not confidence intervals. Never feed completions into the matrix or replace N.

Disclose prior qualitative exposure to possible higher token consumption in C during acquisition, of unquantified extent, especially for H3. Separate prediction accuracy from proposed explanations. State reviewer independence, assistance, adverse and inconclusive outcomes.

## Figures and H3 companions

- F1 and F2 use the original matrix.svg and seven forest plots. Preserve all 42 cells including N, the four solid confirmatory borders and 38 exploratory cells (95% intervals where available). Print the frozen reading verbatim. The 0.31 band describes resolution, not acceptable failure. The token band is [1/1.2, 1.2].
- F3 shows six panels in matrix order. Each point is a paired block's first minus second output tokens, labelled by block with a horizontal zero line and missing pairs marked separately. Retain the official ratio estimate in T3. Never substitute a mean difference.
- F4 shows visible assistant text (UTF-8 bytes) against grade in four condition panels with common axes and multiplicities for overlaps. Keep unknown grades apart. Report mutation score per kB by condition as median and range.
- Beside H3 report per-run visible bytes split as defined, duplication factor (proposal bytes / governed Write and Edit bytes for calls that wrote), and C/B-hook ratios for visible bytes, reasoning and output tokens. No interval or verdict for bytes. Report denied or refused bytes separately. No other byte analyses.

## Interpretation and release

Present T1–T2 and T7 before agent results, then T3 before the full matrix. For each T2 discrepancy identify the expected property, evidence, scope, affected measures and claims, investigation and disposition. Apply §7 to C. A leak on P1–P5 or an unlisted path is an instrument failure and deviation. Document declared limits separately, including record integrity for U3/U4. Distinguish missing evidence from verified behaviour. Hold affected interpretations until scope is established and state what remains unsupported. A single counterexample may refute a guarantee. Clean observations cannot prove universal coverage. No tolerance percentage or retrospective change to eligibility or matrix rules.

## T5 | Quality and validity

Alongside grades show new tests collected, uncollected where identifiable, counted and eligible, retained tests, exclusions with reasons, XPASS/XFAIL, original-code outcomes, unresolved calls, collection errors by file and mutant timeouts. Follow score R15 for assertion counts with found and eligible denominators and branch coverage overall and by rule where available. Preserve unavailable values and reasons. A collection failure can hide an unknown number of tests. Do not infer a validity percentage. Keep assertion removal diagnostic and depth as frozen. Defer suite-level overlap and complementarity metrics to later work. No composite index.

**Retained tests with detected changes.** On 21 December 2026, after registration and before opening experimental results, the author approved this descriptive breakdown for T5 validity. For each valid run, show `tests.retained_changed` alongside `tests.retained` from the existing scoring output. Sum the detected changes by condition over runs with available counts and report missing counts separately. If no counts are available, report the total as unavailable. The unit is a test ID within a run. A zero means no detected AST differences, including when a comparison could not be made. A change alone does not establish weaker assertions. This breakdown does not affect task completion, grades or verdicts.

### T5 appendix | Per-mutant detection profiles

Author decision, 20 December 2026, after registration and before opening experimental results. Descriptive only. Use existing scoring outputs after release under the review procedure. No new experimental runs, rescoring, changes to grades, quality scores or matrix decisions.

- Select the 154 frozen bank IDs outside the floor (188 minus 34), including mutants missed by the human reference. Verify IDs, rule and floor against the frozen bank. Use only the valid attempt for each scheduled row and the main branch's official `kills.csv` field `first` (R12). Keep repeat discrepancies in the existing review record. Never substitute `repeat` or assertion-free verdicts.
- For each mutant and condition, report killed K, survived S, evaluable N = K + S and K/N. Count timeouts, verified absence of eligible tests and unavailable or unknown outcomes with reasons separately. An empty field alone cannot establish absence of eligible tests. Keep invalid rows separate. Reconcile all categories to scheduled rows. Display N = 0 as unavailable. These conditional rates do not redefine the official score for empty suites or timeouts.
- For each mutant restrict C versus B-hook to blocks evaluable on both sides. Report both killed, C only, B-hook only, neither, the complete-pair denominator and excluded blocks with reasons by side. The four counts must sum to the denominator. No imputation, minimum-pair verdict or inference. Marginal rates can use different blocks.
- Provide the full count table and a 154-row heatmap with columns A, B-hook, B-md and C, grouped by rule and ordered by frozen ID within rule. Use one 0–1 scale for K/N, distinguish missing cells from zero and show denominators. No recurrence cut-off, composite index or mutant-level hypothesis tests. Discuss patterns in the context of exclusions. Do not infer severity, intent or a causal effect of enforcement alone.

## Descriptive conventions

Use quartiles only for unrestricted numeric summaries. Preserve prescribed summaries and estimators, including median and range alone for quality per kB. Use linear interpolation at zero-based rank (n−1)p on sorted known values for ordinary descriptive quantiles. Report empty subsets as unavailable.

**R1–R2 | Quality per kB.** For each valid run with known official overall normalised score, divide that uncapped score by B/1000. On this bank the numerator is (kills − 34)/(180 − 34). This removes inherited credit. Report median and range by condition, available n and undefined cases with reasons. Zero bytes or unknown inputs give no ratio. Outside the matrix.

Compare initial and final snapshots by relative path. Include new or modified Python sources under tests/ even if broken or ineligible. Outside tests/ include changed or new Python files with new tests under the frozen collection rule, including the syntax-tree fallback after failed collection. Exclude unreadable external syntax and flag for later analysis with path, size, cause and original evidence reference under §13. Never infer intent from a filename.

B sums UTF-8 bytes of entire new files and added lines in modified files, including comments, whitespace and line endings. Decode by Python source encoding without newline translation. Compare lines retaining terminators with Python 3.11 difflib.SequenceMatcher(None, initial, final, autojunk=False). Count final slices for insert and replace only. No credit or deduction for removed lines. If required bytes cannot be determined, report unavailable. Reformatting can count whole lines. Discarded drafts are outside the measure.

**R4 | Beside H3.** Apply deviation 7. Preserve official H3 pairs, log-scale paired Hodges–Lehmann estimator and interval rules. Separately display three descriptive medians of within-block C/B-hook ratios for visible bytes, output tokens and reasoning tokens on one common subset. Both runs must be valid with all three values known and all B-hook denominators positive. Keep zero numerators. Publish block membership, n, exclusions and reasons. Empty subset gives undefined. Flag potential selection effects. No interval, letter or decision for this panel. For duplication report undefined when no governed write bytes qualify.

**R5 | F4.** Label the explanatory proxy “Visible assistant text (UTF-8 bytes)”. Sum all visible assistant text blocks across the session, including interim messages, final response and inline or fenced code. Exclude reasoning, tool inputs and tool results. The proxy measures communication volume, not explanatory quality. Preserve source references for later reconstruction of order, turn, position and text/code metadata where available under §13. No new byte analyses in this study.

Check on synthetic fixtures that missing one measure only removes its own pairs in the matrix, the R4 common subset excludes a block missing any required value, m=15 yields N in the matrix, invalid retries never inflate n, and zero denominators never become zero scores. Publish the evidence trail and a redaction manifest. Keep later questions, including token pressure, separate from the preregistered claims.
