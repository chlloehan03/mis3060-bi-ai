# HW06 — DAX Measure Library: AUM & Performance (Wildcat Capital)

## Overview
HW06 builds a library of DAX measures for Wildcat Capital's wealth-management data (the cleaned star schema from HW04/HW05), documents the additivity pattern and business meaning of each measure, answers four design questions, independently reconciles the Power BI results with pandas, and documents a Claude-assisted Draft → Test → Debug → Review workflow for one measure (Measure 9, AUM-Weighted Alpha).

Data source: `hw04/data/clean/` (read only; not modified in HW06).

## Folder layout
```
hw06/
├── README.md
├── powerbi/
│   ├── hw06.pbix                      Power BI report and data model
│   └── measures.md                    DAX for every measure + Part C answers
├── scripts/
│   ├── 01_reconcile_measures.py       independent pandas re-implementation + comparison
│   ├── 02_prepare_powerbi_values.py   converts the Power BI exports to long format
│   ├── 03_test_alpha_edge_cases.py    Measure 9 edge-case tests
│   └── fee_yield_check.py             pandas checks used for Part C Questions B and C
├── reports/
│   ├── powerbi_total_final.csv        Power BI exports (grand total)
│   ├── powerbi_year_final.csv         … by year 2020–2024
│   ├── powerbi_tier_final.csv         … by client tier, 2024
│   ├── powerbi_dec2024_final.csv      … December 2024
│   ├── powerbi_values.csv             exports combined (measure,slice,value)
│   ├── powerbi_values_missing.csv     required combinations absent from exports (header only = none)
│   ├── measure_reconciliation.csv     Power BI vs pandas, 113 rows
│   ├── alpha_edge_tests.csv           Measure 9 edge-case results
│   ├── alpha_edge_tests_console.txt   console output of the edge-case run
│   ├── alpha_client_edge.png          Power BI DAX query: Client 29 and Client 1
│   └── alpha_june_2024.png            Power BI DAX query: June 1, 2024
└── claude/
    ├── model_metadata.md
    ├── dax_session.md
    └── verification.md
```

## Part A — DAX measures and Power BI report
All DAX formulas, additivity patterns and business meanings are in `powerbi/measures.md`; the measures are built in `powerbi/hw06.pbix`.

| # | Measure | Additivity pattern |
|---|---|---|
| 1 | Ending AUM | Last balance (latest snapshot date in context) |
| 2 | Ending Clients | Last balance (distinct count) |
| 3 | Avg AUM per Client | Recomputed ratio |
| 4a / 4b | Ending AUM LY / AUM YoY % | Last balance (SAMEPERIODLASTYEAR) / ratio |
| 5a / 5b | Ending AUM PM / AUM MoM % | Last balance (DATEADD −1 month) / ratio |
| 6 | Avg Monthly AUM | Recomputed average |
| 7 | Fee Yield (bps) | Recomputed ratio |
| 8 | Organic Growth Rate | Recomputed ratio |
| 9 | AUM-Weighted Alpha | Recompute-and-weight (latest snapshot, suspect returns excluded) |
| 10 | Alpha Signal | Classification (±0.02) |
| 11 | Top 10 Client Share | Recomputed ratio |

Supporting measures: **Total Fees**, **Net Flows** (Deposits − Withdrawals), and **AUM (naive SUM)** (intentionally incorrect for a balance; kept to show the over-statement).

## Part B — Reconciliation (Power BI vs pandas)
`01_reconcile_measures.py` recalculates every measure from the clean CSVs (it does not copy Power BI values) and compares them with the Power BI exports on four slices: grand total (all measures), each year 2020–2024, each client tier in 2024, and December 2024. Tolerances: $0.01 currency, 0.0001 ratios and bps, exact for counts and for the text measure Alpha Signal. A BLANK on both sides matches; a BLANK against a number fails; nothing is converted to zero.

**Verified result:** `reports/measure_reconciliation.csv` — **113 / 113 rows TRUE**, 0 mismatches, 0 missing combinations.

## Part C — Design questions
The four written answers are at the end of `powerbi/measures.md`, section **"Part C: Design Questions"**:
- Question A — Ending AUM vs. sum of client Ending AUM
- Question B — Fee Yield vs. ICE9 Effective Fee Rate
- Question C — AUM-Weighted Alpha and suspect returns
- Question D — Organic Growth Rate by client tier

Supporting pandas checks for Questions B and C: `scripts/fee_yield_check.py`.

## Part D — Claude-assisted workflow (Measure 9: AUM-Weighted Alpha)
**Provenance:** the DAX measures in `measures.md` existed **before** the documented Claude session. That session did not write or debug DAX; it built and debugged the independent Python validation.

| Stage | What was done | Evidence |
|---|---|---|
| Draft | Claude drafted `01` from `measures.md` and the CSVs, reproducing the alpha rules literally (latest date chosen before suspect rows are excluded) | `claude/dax_session.md` |
| Test | 113/113 reconciliation; `03` edge-case tests: **24 PASS, 33 INFO, 0 FAIL** (Test 1: suspect exclusion, Dec 2024 firm and tiers; Test 2: Client 29 all-suspect latest snapshot, Client 1 control) | `reports/measure_reconciliation.csv`, `reports/alpha_edge_tests.csv` |
| Debug | Four testing-pipeline issues, **no DAX errors**: missing Power BI exports; `sys.modules` dynamic-import crash; Power BI BLANK vs pandas NaN comparison; a one-off June command's decimal-rounding error | `claude/dax_session.md` |
| Review | Independent Claude Code review in VS Code (11 Nov 2026; model ID not recorded). Follow-up: Client 29 (alpha and signal BLANK) and Client 1 (In line) run in Power BI; June 1, 2024 Power BI alpha 0.00027120 matched an independent pandas value of 0.0002711987080387 | `claude/verification.md`, `reports/alpha_client_edge.png`, `reports/alpha_june_2024.png` |

**Open limitations (not fixed):** the `03` pandas tests are partly circular; the 0.0001 alpha tolerance was not tightened; multi-month and no-snapshot date contexts are untested; blank alpha values (none in current data) would mis-weight the result; the Test 1 DAX query was not run in Power BI. See `claude/verification.md` §4–5.

## Submission files

**Required deliverables**

| Part | File |
|---|---|
| A | `powerbi/hw06.pbix`, `powerbi/measures.md` |
| B | `scripts/01_reconcile_measures.py`, `reports/measure_reconciliation.csv` |
| C | `powerbi/measures.md` (Part C section) |
| D | `claude/model_metadata.md`, `claude/dax_session.md`, `claude/verification.md` |

**Additional supporting evidence**

`scripts/02_prepare_powerbi_values.py`, `scripts/03_test_alpha_edge_cases.py`, `scripts/fee_yield_check.py`, the four `reports/powerbi_*_final.csv` exports, `reports/powerbi_values.csv`, `reports/powerbi_values_missing.csv`, `reports/alpha_edge_tests.csv`, `reports/alpha_edge_tests_console.txt`, `reports/alpha_client_edge.png`, `reports/alpha_june_2024.png`.

## Reproducing the Python reconciliation
Requirements: Python 3 with pandas (run here with Python 3.13.9, pandas 3.1.0). Run from the repository root (`mis3060-bi-ai/`); all paths are repository-relative.

```
python hw06/scripts/02_prepare_powerbi_values.py   # exports -> reports/powerbi_values.csv
python hw06/scripts/01_reconcile_measures.py       # -> reports/measure_reconciliation.csv
python hw06/scripts/03_test_alpha_edge_cases.py    # -> reports/alpha_edge_tests.csv
```
- `02` must run before `01`. The four `powerbi_*_final.csv` files are manual exports from `hw06.pbix`; the scripts never invent Power BI values.
- `01` exits with code 0 when every row is TRUE and prints every non-matching row otherwise. `03` exits with 1 if any check FAILs.
- To save console output as UTF-8 in PowerShell: `python hw06/scripts/03_test_alpha_edge_cases.py | Out-File -Encoding utf8 hw06/reports/alpha_edge_tests_console.txt`.
