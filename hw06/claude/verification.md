# HW06 Part D — Verification: Measure 9 (AUM-Weighted Alpha)

**Rule tested:** on the latest snapshot date in the filter context, exclude `is_return_suspect = 1`, then compute SUM(aum × active_alpha_ytd) / SUM(aum). Alpha Signal: ≥ 0.02 Outperforming, ≤ −0.02 Lagging, otherwise In line. The DAX predates this session and was not changed.

## 1. Reconciliation (Power BI vs. independent pandas)
`measure_reconciliation.csv`: **113 / 113 TRUE** across all measures. Alpha matched on all 9 slices (Total, 2020–2024, 2024 × HNW/Retail/UHNW); largest |diff| = 4.7 × 10⁻⁹ against a 0.0001 tolerance.

## 2. Edge-case and spot tests (real results)

| Test | Result | Source |
|---|---|---|
| Dec 2024, firm: 2,325 rows, 148 suspect; alpha 0.014480 excl. vs 0.016678 incl. | PASS (filter moves alpha +0.22 pp; matches Question C) | `alpha_edge_tests.csv` |
| Dec 2024, Retail: all 148 suspect rows are Retail; 0.024041 excl. vs 0.076224 incl. | PASS (HNW and UHNW: 0 suspect, no change) | `alpha_edge_tests.csv` |
| Client 29, 2024: latest row (Dec 1) suspect, alpha 0.6714 | pandas BLANK; **Power BI alpha and signal BLANK**; no fallback to its 2024-02-01 valid alpha 0.106621 | `alpha_edge_tests.csv`, `alpha_client_edge.png` |
| Client 1 (control), 2024 | pandas 0.016054, In line; Power BI shows **0.02** (2-dp display) and **In line** | same |
| June 1, 2024 (DAX query view) | Power BI 0.00027120, In line. Independent pandas: 2,325 rows, 77 suspect, 2,248 valid, **0.0002711987080387** → 0.00027120 at 8 dp. Match | `alpha_june_2024.png` |

**Finding from Client 1:** the visual displays 0.02 while the signal says "In line". That is correct (0.016054 < 0.02) but a reader could think it should be "Outperforming" — alpha should be formatted with at least 4 decimals or as a percentage.

## 3. Debug summary
All four issues were in the **testing pipeline**, not the DAX: missing Power BI exports (process), `sys.modules` dynamic-import crash (Claude's code), BLANK vs `NaN` comparison giving 2 false FALSEs (Claude's code), and a `decimal.InvalidOperation` in a one-off June command (Claude's code). Details in `dax_session.md`.

## 4. Independent Claude Code review — criticisms and response
*Criticisms as summarised by me; original review text: TO ATTACH.*

| Criticism | Assessment |
|---|---|
| **Circular pandas tests** | Valid. `03` Checks A, I, J reuse `01`'s alpha code, and `01`, `03` and the tests were all written by the same Claude session from the same reading of the DAX — a shared misreading would pass. The non-circular anchors are the Power BI values themselves: 113 reconciled rows, Client 29 / Client 1, and the June check (which did not use `01`). |
| **Loose tolerance** | Valid. 0.0001 on alpha is ~1 bp and equals 0.5% of the ±0.02 signal threshold; observed gaps were ~10⁻⁹, so a 1 × 10⁻⁶ tolerance would have passed and been far more discriminating. The Question C checks use ±0.00005 only because those figures were rounded. |
| **Limited date-context coverage** | Valid. Year slices all resolve to a Dec 1 snapshot; only Dec 2024, June 1 2024 and single clients were tested. Untested: multi-month ranges ending mid-year, a context whose last date has no snapshot (e.g. 2024-12-31 only), tiers with different last dates. |
| **Blank alpha values** | Valid and untested. The data has no blank `active_alpha_ytd`, but if a valid row had blank alpha with real AUM, its AUM would stay in the denominator and pull alpha toward 0. Both DAX and pandas behave this way; neither flags it. |

## 5. Critical review of Claude's work
- **Helpful:** literal reading of the DAX (date chosen before suspect filter) produced the decisive Client 29 test, which Power BI confirmed; self-review caught a cent-rounding output bug before it shipped; it consistently refused to fabricate missing values.
- **Weaknesses:** two of the three code bugs were Claude's own and were found only when I ran the scripts; it predicted results from reasoning that I had to confirm by running; the tolerance it accepted was looser than the evidence warranted; the Test 1 DAX query it printed has not been run in Power BI.
- **Conclusion:** AUM-Weighted Alpha is verified for the tested contexts against Power BI and an independent calculation; the open gaps above are documented rather than claimed as passed.
