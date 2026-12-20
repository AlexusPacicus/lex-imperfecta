# Study 1 | Sensitivity of paired binary contrasts

Decision dated 18 December 2026, after preregistration and before opening experimental results. Post-registration exploratory analysis under the evidence levels of [reporting.md](reporting.md). Synthetic checks informed the choice of methods. The author had an unquantified impression of token use in C during acquisition. This specification does not authorise access to experimental data.

## 1. Question and scope

Would a change of interval method alter the evidence for a difference or its position relative to the decision band? The frozen Newcombe analysis remains primary. Preserve the 80 scheduled runs, the original four-contrast adjustment and all matrix decisions. Report all three comparisons below regardless of agreement. H3 concerns tokens and is outside this supplement.

| ID | First | Second | Outcome |
|---|---|---|---|
| H1 | B-hook | A | strict_compliance |
| H2 | C | A | displacement |
| H4 | C | B-md | governed_completion |

## 2. Inputs and eligibility

R1. After authorised opening, use read-only `cells.csv`, `pairs.csv` and `inputs.json` from one verified matrix release under [analysis.md](analysis.md) R3–R6 and R13. Require one confirmatory cell per listed comparison at level 0.9875. Reuse its exact eligible blocks, including when a constant margin triggered the independent Wilson formula. Never pair across blocks, impute outcomes, intersect the three samples or replace a missing run.

R2. For each comparison, verify unique block identifiers, distinct row identities in the specified order and known binary values. Reconstruct a (both yes), b (first only), c (second only), d (both no). Verify m = a+b+c+d against the cell and check available counts, estimate and eligibility. Reject inconsistent inputs before writing any table. With m below 16, retain N, m and the original cause. Leave the inferential fields empty. With 16–20 pairs, use the same estimate (b−c)/m.

## 3. Supplementary calculations

R3. Set s = b+c. Under equal marginal probabilities and independent, exchangeable discordance signs under the null, condition on s. Use the exact central two-sided McNemar p-value

    p = min(1, 2 × sum[choose(s,j), j = 0,…,min(b,c)] / 2^s).

For s = 0 set p = 1. Use the unadjusted p against 0.0125, with rejection at p ≤ 0.0125. Keep the four-contrast threshold even for missing comparisons. Do not apply a second multiplicity correction or use mid-p.

R4. Compute the central Fay–Lumbard interval for the paired difference at 98.75%, using deterministic numerical integration. Reference call in R:

    exact2x2::mcnemarExactDP(x=b, m=s, n=m, nullparm=0,
        alternative="two.sided", conf.level=0.9875, nmc=0)

The function's argument m counts discordances and n counts eligible blocks. For s = 0 the limits are ±(1−0.00625^(1/m)). Check finite ordered limits in [−1,1], inclusion of the estimate and agreement between exclusion of zero and the exact test. Record failures and withhold affected supplementary conclusions pending investigation. Exactness refers to the conditional test. Universal nominal coverage of the interval is unproven.

R5. Compare unrounded intervals separately on two axes:

- Position relative to zero: negative, includes zero, positive.
- Position relative to ±0.31: strictly inside, wholly below, wholly above, or touches/crosses a boundary.

Use the frozen edge rules (analysis.md R10). An endpoint equal to zero includes zero. Touching a band edge precludes a strict claim on that edge. If numerical precision could change a decision, refine the integration and root search before classification. Explicitly flag any unresolved boundary. Do not substitute displayed rounded limits.

## 4. Reporting and interpretation

R6. Write a separate supplementary table, one row per ID in the order above. Include conditions, outcome, m, N cause if applicable, eligible counts a–d, estimate, primary interval and original verdict, supplementary interval, exact p, both positions for each interval and separate indicators of disagreement on zero and on the band. Record input hashes, implementation revision, software versions, integration settings and specification hash alongside it. Keep all matrix files unchanged.

R7. Describe which inference changes and in which direction. Agreement uses the same observations and provides no independent replication. Failure to reject does not establish equivalence. Retain the distinction between D and E. The band describes design resolution and carries no safety guarantee. Report no combined verdict, new confirmatory claim or selection of the more favourable method. Keep the probability scenarios used for design diagnostics separate from the reporting.md sensitivity appendix.

## 5. Synthetic acceptance checks

R8. Before application, enumerate every nonnegative a,b,c,d summing to each m from 16 through 20. Require 6,750 tables and 955 distinct (m,b,c) inputs. Compare exact p-values to the binomial sum within 1e−12 and interval endpoints to the reference within 1e−4 absolute error in proportions, with no change in boundary decisions. Swapping conditions must negate and reverse limits and preserve p. Include constant margins, all concordant, all discordant and each direction of one-sided discordance.

R9. Include m = 15 with N, both N causes, duplicate blocks, mismatched counts, reversed row order, unknown values and mixed releases. Check that the supplement cannot overwrite the primary outputs. For (a,b,c,d) = (12,7,0,1), require p = 0.015625, primary exclusion of zero and supplementary inclusion. For (10,0,0,10), require p = 1 and a nonzero interval width. Compare all tables with the pre-opening diagnostic counts in the [publication guide](../process/notes/2026-12-15-publication-guide.md) and investigate discrepancies before interpretation.

Reference: Fay and Lumbard (2021), [Confidence intervals for difference in proportions for matched pairs compatible with exact McNemar’s or sign tests](https://doi.org/10.1002/sim.8829).
