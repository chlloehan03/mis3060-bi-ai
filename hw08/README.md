# HW08 — Wildcat Capital Insights

**Student:** Chloe Han
**Course:** MIS3060 Business Intelligence with AI
**Assignment:** HW08 — Wildcat Capital Insights

## 1. Public Streamlit App URL

**[https://wildcat-capital-chloe.streamlit.app/](https://wildcat-capital-chloe.streamlit.app/)**

The app is deployed on Streamlit Community Cloud from the repository root, with `hw08/streamlit_app.py` as the entry file.

## 2. Assignment Overview

Wildcat Capital is a (synthetic) wealth management firm. Its leadership wants to understand where assets under management (AUM) growth comes from: new money from clients (Net Flows), or changes in the value of existing assets (Market Change). In 2024, AUM grew from $10.64B to $12.73B, but only $77.5M of that increase came from Net Flows. The firm also wants to see how advisors price their services and to look at individual client portfolios.

**Intended users:**

- Executive leadership: firm-level growth and its sources.
- Regional managers and advisor team leaders: advisor book size and pricing.
- Financial advisors and relationship managers: individual client portfolios.

**How HW08 builds on earlier work:**

- **HW06** created and reconciled the DAX measure library (Ending AUM, Net Flows, Organic Growth Rate, Fee Yield, AUM-Weighted Alpha and others) against independent pandas calculations.
- **HW07** built a two-page Power BI report: Page 1 "Growth Drivers" and Page 2 "Segment Detail", a drill-through by client tier.
- **ICE13** built a Python data layer that turns the six source CSVs into a monthly table, along with the first KPI functions, such as Effective Fee Rate.
- **HW08** reuses the ICE13 data logic and the HW06/HW07 metric definitions to rebuild the HW07 report as a multipage Streamlit app. It also adds advisor-level and client-level pages, shared filters, automated tests, and an audited AI-assisted executive summary.

The planning documents are [spec.md](spec.md) and [design/powerbi_streamlit_map.md](design/powerbi_streamlit_map.md).

## 3. Application Pages

All pages use the shared sidebar filters (Year, Client Tier, Region) and show the current filter context in a caption under the page title.

### Growth Overview (default page)

- **Business question:** How much did AUM grow, and how much came from Net Flows versus Market Change? Which client tiers and regions contributed?
- **Replaces:** HW07 Page 1, Growth Drivers.
- **Content:**
  - KPI cards for Ending AUM (with the year-over-year change shown as a delta), Net Flows, Market Change and Organic Growth Rate.
  - A waterfall chart from prior-year Ending AUM to current Ending AUM.
  - Stacked bar charts of Net Flows and Market Change by client tier and by region.
  - The Monthly Growth Components table.
- **New functionality:**
  - A monthly Ending AUM trend line.
  - Chart titles generated from the filtered results, for example whether growth was driven by markets or by new money.
  - A message explaining why the prior-year measures are unavailable when 2020 is selected.

### Advisor Explorer

- **Business question:** Which advisors manage the most AUM and clients, and how do their Effective Fee Rates compare with the firm-wide rate?
- **Extends:** HW07 Page 2, Segment Detail. The Power BI drill-through is replaced by explicit advisor selection.
- **New functionality:**
  - **Advisor scorecard:** Advisor, Region, Ending AUM, Ending Clients, Effective Fee Rate, Gap vs. Firm, and a Fee Rate Flag. The gap is measured against the whole firm's Effective Fee Rate for the selected year. The flag shows "Above firm rate" or "Below firm rate" when the gap is more than ±10% of that rate; otherwise it shows "Within band".
  - A chart of the fee rate gap for each advisor.
  - **Cards for a selected advisor:**
    - Book size: Ending AUM, Ending Clients, Avg AUM per Client, Avg Monthly AUM.
    - Pricing and performance: Effective Fee Rate, Gap vs. Firm, Fee Yield, AUM-Weighted Alpha, Alpha Signal.
  - A monthly AUM trend for the selected advisor.
  - The advisor's top 10 clients by Ending AUM.

### Client Explorer

- **Business question:** Which clients match a given size and risk profile, how has a client performed against their benchmark, and which clients may need review?
- **Extends:** HW07 Page 2. HW07 had no client-level page, so this page is new.
- **New functionality:**
  - **Page filters:** Risk profile (multiselect), AUM range (range slider) and a "Hide Suspect Return Values" toggle (on by default).
  - **Summary cards:** Clients listed, Ending AUM, Avg AUM per Client, AUM-Weighted Alpha, and Flagged for review. The alpha card always excludes suspect returns, whatever the toggle setting.
  - **Client table:** one row per client at the last snapshot month, with a review flag ("Suspect return" or "Lagging benchmark") and a **CSV download** button.
  - **Selected client:** cards for Ending AUM, Return YTD, Benchmark Return YTD, Active Alpha YTD and Cash %.
  - **Charts:** a portfolio return versus benchmark chart (suspect months are marked with ✕), and a monthly AUM chart.

### About

- **Business question:** What data and definitions does the app use, how should the results be read, and what are the limitations?
- **Replaces:** nothing directly. HW07 kept similar notes in its README.
- **Content:**
  - Purpose and intended users.
  - The data source table.
  - Official metric definitions and aggregation rules.
  - A live comparison of Fee Yield and Effective Fee Rate.
  - Documented design decisions and limitations.
  - The **2024 Executive Summary — AI-Assisted and Audited**, with a claim audit table that maps all 17 numerical claims to a named metric function or derived calculation and to verified reconciliation evidence (see [Section 12](#12-ai-use)).

## 4. Data and Metric Architecture

### Source data

The app reads six CSV files from [data/wildcat/](data/wildcat/). The row counts below were checked with pandas.

| File | Rows | Grain |
|---|---:|---|
| `dim_advisor.csv` | 25 | One row per advisor |
| `dim_client.csv` | 2,500 | One row per client |
| `dim_benchmark.csv` | 8 | One row per benchmark |
| `fact_portfolio_snapshot.csv` | 129,547 | Client × month (Jan 2020 – Dec 2024) |
| `fact_fees.csv` | 122,197 | Fee charge per client per month |
| `fact_transactions.csv` | 298,572 | One row per transaction |

### Derived tables ([wildcat/data.py](wildcat/data.py))

- **`build_monthly()`** creates a table at the month × client tier × advisor grain: 4,500 rows and 13 columns, January 2020 to December 2024. This follows the ICE13 logic.
  - Each row holds Ending AUM, clients, fees, fee basis and net flows.
  - It also holds the numerator and denominator for AUM-weighted alpha, both calculated only from rows where `is_return_suspect = 0`.
  - Region comes from the advisor on each fact row, as in HW07.
- **`client_snapshots()`** creates a client × month table (129,547 rows) for the Advisor and Client Explorer pages.

### Cached loading and shared filters ([streamlit_app.py](streamlit_app.py))

- **Cached loading:** the data is loaded once with `@st.cache_data` and reused across pages and reruns.
- **Shared filters:** the Year, Client Tier and Region selectboxes have stable widget keys, so selections persist while moving between pages. The defaults are 2024, All and All.
- **Filter context:** the filtered tables are stored in `st.session_state["wc"]`, along with the prior year's data that growth calculations need, and passed to each page.
- **Empty selections:** when a filter combination has no data, pages show a warning instead of empty charts. The About page always stays available.

### Metrics module ([wildcat/metrics.py](wildcat/metrics.py))

All official calculations live in one module with no Streamlit code, so they can be tested on their own. It follows these aggregation rules:

| Measure type | Examples | Rule |
|---|---|---|
| Balance | Ending AUM, Ending Clients | Use the last snapshot month. Never add balances across months. |
| Flow | Total Fees, Net Flows | Sum across the selected period. Net Flows = deposits − withdrawals; other transaction types are excluded. |
| Rate | Fee rates, growth rates, AUM-Weighted Alpha | Recalculate from summed numerators and denominators. Never average pre-computed rates. |
| Prior-year dependent | AUM YoY %, Market Change, Organic Growth Rate | Unavailable (NaN, shown as N/A) for 2020. |

**Effective Fee Rate versus Fee Yield.** Both annualize monthly fees in basis points (× 12 × 10,000), but they divide by different amounts:

- **Effective Fee Rate** = Total Fees × 12 × 10,000 ÷ fee basis. The fee basis is the AUM each fee was actually charged on, so this rate measures pricing. It comes from ICE13 and is used on the Advisor Explorer. The 2024 firm-wide value is 45.53 bps.
- **Fee Yield** = Total Fees × 12 × 10,000 ÷ the sum of monthly snapshot AUM. It measures fee revenue relative to assets held. It is the HW06 measure, and the 2024 firm-wide value is 43.15 bps.

The two values are close but not interchangeable.

## 5. Repository Structure

```
hw08/
├── streamlit_app.py            Entry point: page config, cached data loading, shared filters, navigation
├── app_pages/
│   ├── growth_overview.py      Growth Overview page
│   ├── advisor_explorer.py     Advisor Explorer page
│   ├── client_explorer.py      Client Explorer page
│   └── about.py                About page, including the static audited executive summary
├── wildcat/
│   ├── __init__.py             Package marker (empty)
│   ├── data.py                 Loads the six CSVs; builds the monthly and client-snapshot tables
│   └── metrics.py              Official metric functions and currency formatting (no Streamlit)
├── data/wildcat/               The six source CSVs (committed so the deployed app can read them)
├── tests/
│   └── test_metrics.py         pytest tests of the metrics module against HW06/HW07 values
├── conftest.py                 Empty; marks hw08 as the pytest root so `wildcat` can be imported
├── requirements.txt            streamlit>=1.68, pandas>=2.0, plotly>=5.20, numpy>=1.24
├── .streamlit/config.toml      Light theme (primary color #1F5FAD) for local runs from hw08
├── .gitignore                  Ignores .venv/, __pycache__/, .pytest_cache/ and *.pyc
├── spec.md                     Application specification written before development
├── design/
│   ├── powerbi_page1.png       HW07 Power BI Page 1 (Growth Drivers)
│   ├── powerbi_page2.png       HW07 Power BI Page 2 (Segment Detail)
│   ├── powerbi_streamlit_map.md  Visual-by-visual mapping from HW07 to HW08
│   └── powerbi_streamlit_comparison.png  Side-by-side HW07 vs. HW08 comparison
├── screenshots/                Screenshots of all four app pages (see Section 9)
├── claude/
│   └── ai_use_log.md           AI use log
└── README.md                   This file
```

Outside `hw08/`, the repository root contains `.streamlit/config.toml`. It is an identical copy of the theme file, because Streamlit Community Cloud runs the app from the repository root. The root `.gitignore` also has a rule, `!hw08/data/wildcat/*.csv`, so the data files are committed.

## 6. Local Setup and Testing

Run these Windows PowerShell commands from the repository root:

```powershell
cd hw08

# Create and activate a virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1
# If activation is blocked by the execution policy, run this first (current window only):
#   Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass

# Install the app requirements
python -m pip install --upgrade pip
pip install -r requirements.txt

# Run the app (opens http://localhost:8501)
streamlit run streamlit_app.py
```

To run the tests, stop the app (Ctrl+C) and, in the same activated environment:

```powershell
pip install pytest
pytest -q
```

The app also starts from the repository root with `streamlit run hw08/streamlit_app.py`, which is how Community Cloud runs it.

The app was developed and tested with Python 3.13.9, Streamlit 1.68.0, pandas 3.1.0, Plotly 7.2.0 and NumPy 2.5.4.

## 7. Test Results

Latest result of `pytest -q`, run from `hw08`:

```
..................                                                       [100%]
18 passed in 1.91s
```

### What the tests cover ([tests/test_metrics.py](tests/test_metrics.py))

The file has 11 test functions. Two of them are parametrized, giving 18 test cases in total. Every expected value is typed into the test file, with a comment naming its source row in HW06 or HW07. The tests do not recalculate the expected values with the code being tested.

- **Firm-wide 2024 KPIs:** Ending AUM, Ending Clients, Total Fees, Net Flows, Effective Fee Rate, and the full growth split: Ending AUM LY, AUM Growth, AUM YoY %, Market Change and Organic Growth Rate.
- **Retail segment, 2024:** Ending AUM, Ending Clients, Avg AUM per Client, Total Fees, Fee Yield, AUM-Weighted Alpha, Alpha Signal ("Outperforming"), and the growth split: Ending AUM LY, AUM YoY %, Net Flows, Market Change and Organic Growth Rate.
- **Trap test (`test_ending_aum_is_not_sum_of_monthly_aum`):**
  - Adding the twelve 2024 monthly balances gives $135.46B, the HW06 "AUM (naive SUM)" value.
  - The test confirms that Ending AUM is instead the December balance, $12.73B, and less than one-tenth of the naive sum.
  - It also checks Avg Monthly AUM.
- **First-year test (`test_first_year_2020_prior_year_metrics_are_nan`):**
  - For 2020, Ending AUM LY, AUM Growth, AUM YoY %, Market Change and Organic Growth Rate must be NaN, because there is no 2019 data.
  - Ending AUM and Net Flows must still match HW06.
- **Suspect-return exclusion (`test_weighted_alpha_excludes_suspect_returns`):**
  - AUM-Weighted Alpha must match the HW06 value with suspect returns excluded: 1.45% firm-wide and 2.40% for Retail.
  - It must not match the value with suspect returns included (1.67% firm-wide, 7.62% for Retail), taken from `hw06/reports/alpha_edge_tests.csv`.
  - The firm-wide Alpha Signal must be "In line".
- **Formatting:**
  - `money()` places the minus sign before the dollar sign (for example `-$77.5M`). This is checked with five values.
  - Missing values (NaN, `None` and `pd.NA`) show as "N/A".

### Application smoke tests

These were run with Streamlit's `AppTest` from the repository root. All four pages were run under four filter scenarios:

| Filters | Growth Overview | Advisor Explorer | Client Explorer | About |
|---|---|---|---|---|
| 2024 / All / All | ok, 4 charts | ok, 3 charts | ok, 2 charts, 2,325 clients | ok |
| 2020 / All / All | ok, 1 chart (no prior year) | ok, 3 charts | ok, 2 charts, 1,847 clients | ok |
| 2022 / UHNW / West | ok, 4 charts | ok, 3 charts | ok, 2 charts, 21 clients | ok |
| 2024 / Retail / Midwest | ok, 4 charts | ok, 3 charts | ok, 2 charts, 44 clients | ok |

No page raised an exception. Starting the app from the repository root (`streamlit run hw08/streamlit_app.py`) returned a healthy status and HTTP 200.

### Risk-profile regression checks

After the risk-profile bug was fixed (see [Section 10](#10-final-claude-code-review), finding 3), it was rechecked with `AppTest`:

- **All 13 affected combinations:** each filter combination where a risk profile has no clients was visited, then the filters were switched back to 2024 / All / All. Every time, the Client Explorer listed all **2,325** clients; before the fix it listed 2,254.
- **Deliberate selections kept:** a selection made by the user (Balanced + Aggressive) persisted through filter changes and page navigation. It listed 931 clients, which matches a direct count from the raw CSV data.

## 8. HW06/HW07/HW08 Reconciliation

This section compares values at the default filters: 2024, All Client Tiers, All Regions.

| Measure | HW06 verified value | HW07 Power BI reconciliation | HW08 unrounded value | HW08 displayed |
|---|---|---|---|---|
| Ending AUM | 12,729,572,078.86 | 12,729,572,078.86 | 12,729,572,078.86 | **$12.73B** |
| Net Flows | 77,513,055.26 | 77,513,055.26 | 77,513,055.26 | **$77.5M** |
| Organic Growth Rate | 0.007281659094554338 | 0.0072816591 | 0.007281659094554343 | **0.73%** |

### Sources (line 1 is the header in every file)

| Measure | HW06: `hw06/reports/measure_reconciliation.csv` | HW07: `hw07/reports/kpi_reconciliation.csv` |
|---|---|---|
| Ending AUM | Line 62 (`Ending AUM`, `Year=2024`), match = TRUE | Line 2, match = TRUE |
| Net Flows | Line 71 (`Net Flows`, `Year=2024`), match = TRUE | Line 6, match = TRUE |
| Organic Growth Rate | Line 67 (`Organic Growth Rate`, `Year=2024`), match = TRUE | Line 8, match = TRUE |

- **HW06 values** are from the `pandas_value` column; the Power BI values on the same rows matched.
- **HW07 values** are from the `powerbi_value` column.
- **HW08 unrounded values** come from `wildcat.metrics.growth_split()` at the default filters. The displayed values were read from the Growth Overview KPI cards with `AppTest`.

### Rounding

- **Ending AUM** is shown in billions to two decimals: 12,729,572,078.86 → $12.73B.
- **Net Flows** is shown in millions to one decimal: 77,513,055.26 → $77.5M.
- **Organic Growth Rate** is shown as a percentage to two decimals: 0.0072817 → 0.73%.
- **Small differences in the stored values:**
  - Floating-point noise at the 15th–16th significant digit. The raw HW06 Power BI export shows Ending AUM as 12,729,572,078.859997.
  - Different numbers of decimals in each export. For example, HW06 stored the Power BI Organic Growth Rate as 0.00728166, and HW07 stored it as 0.0072816591.
  - These differences are far below a cent or one basis point.
- **Result:** all three measures match across HW06, HW07 and HW08. The same values are enforced automatically by `test_growth_split_2024` and `test_net_flows_2024` (to within one cent, or a relative tolerance of 1e-9 for rates).

## 9. Application Screenshots

All of the files below exist in the repository.

| Page | Main view | Detail |
|---|---|---|
| Growth Overview | [growth_overview.png](screenshots/growth_overview.png) | [growth_overview_detail.png](screenshots/growth_overview_detail.png) |
| Advisor Explorer | [advisor_explorer.png](screenshots/advisor_explorer.png) | [advisor_explorer_detail.png](screenshots/advisor_explorer_detail.png) |
| Client Explorer | [client_explorer.png](screenshots/client_explorer.png) | [client_explorer_detail.png](screenshots/client_explorer_detail.png) |
| About | [about.png](screenshots/about.png) | [about_metrics.png](screenshots/about_metrics.png), [about_summary.png](screenshots/about_summary.png), [about_audit.png](screenshots/about_audit.png) |

### Growth Overview
![Growth Overview](screenshots/growth_overview.png)

### Advisor Explorer
![Advisor Explorer](screenshots/advisor_explorer.png)

### Client Explorer
![Client Explorer](screenshots/client_explorer.png)

### About
![About](screenshots/about.png)

### HW07 Power BI vs. HW08 Streamlit

On the left is the HW07 Power BI Growth Drivers page. On the right is the HW08 Streamlit Growth Overview. Both use 2024 with all tiers and regions.

![HW07 Power BI vs. HW08 Streamlit comparison](design/powerbi_streamlit_comparison.png)

## 10. Final Claude Code Review

Before submission, Claude Code reviewed the whole `hw08/` folder. It ran the tests, ran the smoke tests, and checked which files git would commit. The review reported seven findings. Each was reviewed, and fixes were approved for findings 1, 2, 3, 5 and 7. Finding 4 is resolved by this README, and finding 6 was accepted as a known limitation.

| # | Finding | Severity | Decision | Correction | Verification |
|---|---|---|---|---|---|
| 1 | The six data CSVs were ignored by git. The root `.gitignore` ignores `*.csv`, and its `!hw*/*.csv` exception only reaches one folder deep, so `hw08/data/wildcat/` was excluded. The deployed app would fail with `FileNotFoundError`. | Critical | Fix | Added `!hw08/data/wildcat/*.csv` to the root `.gitignore`. | `git add --dry-run hw08` now lists all six CSV files. |
| 2 | The Streamlit version floor was too low. `requirements.txt` said `streamlit>=1.50`, but the app uses `persist_state` and `st.metric(delta_arrow=...)`, which Streamlit 1.50 does not have. | High | Fix | Changed it to `streamlit>=1.68`, the version tested. | Tests and smoke tests pass on 1.68.0. |
| 3 | Risk-profile bug in the Client Explorer. The risk-profile options were rebuilt from the filtered data. After visiting a filter combination with no "Unknown" clients (13 such combinations), returning to 2024 / All / All listed 2,254 clients instead of 2,325, without the user touching the risk filter. | Medium | Fix | Risk-profile options now come from the complete client data (`ctx["risk_profiles"]` in `streamlit_app.py`), so they no longer change with the shared filters. | All 13 combinations pass, returning to 2,325 clients. A deliberate selection still persists (931 clients, which matches the raw data). See Section 7. |
| 4 | `README.md` was empty. | Medium | Fix | This README. | Section and file references were checked against the repository. |
| 5 | AI use log: Interaction 7's verification sentence was cut off, and Interaction 14 used a different heading level and different section labels. | Low | Fix | Finished the sentence and reformatted Interaction 14 to match the other entries. | Checked by reading the log. |
| 6 | Negative dollar amounts in the Monthly Growth Components table show as `$-67,642,272` instead of `-$67,642,272`. | Cosmetic | Accept as a known limitation | None (see Section 11). | The values are correct; only the sign placement differs. |
| 7 | Screenshot filename typo: `advisore_explorer.png`. | Cosmetic | Fix | Renamed it to `advisor_explorer.png`. The image itself is unchanged. | The file exists under its new name and is linked in Section 9. |

**After the fixes:**

- `pytest -q` passed (18 tests).
- The four-page smoke tests passed in all four scenarios.
- The app started from the repository root with HTTP 200.
- `.venv/`, `__pycache__/` and `.pytest_cache/` are confirmed ignored by git.
- No screenshots needed to be retaken. The default view was not affected by the risk-profile bug.

The review also suggested optional improvements, which were not made: moving the duplicated flag band and alpha logic into one place, and adding tests for the UHNW and 2022 figures in the executive summary. These are listed in Section 11.

## 11. Known Limitations

- **Synthetic data.** Wildcat Capital, its clients, advisors and transactions are course data. The results show the analysis method; they are not real firm or market performance.
- **Market Change is a residual.** It is calculated as Ending AUM − prior-year Ending AUM − Net Flows. It therefore combines investment returns with fees and any other cash effects, and is not a pure measure of investment performance.
- **Suspect returns.**
  - Observations with `is_return_suspect = 1` may be unreliable.
  - AUM-Weighted Alpha always excludes them.
  - The Client Explorer toggle only controls whether the raw values are shown, clearly marked as unreliable. Their AUM is still counted in balances.
- **First year.** The data starts in January 2020, so AUM YoY %, Market Change and Organic Growth Rate are unavailable for 2020, and the waterfall chart is not shown.
- **Fee rate gaps are not performance ratings.** Retail accounts pay much higher rates than UHNW accounts, so an advisor's gap compared with the firm mostly reflects their client mix. The ±10% flag band is a design choice for this app, not an official HW06 measure.
- **Duplicated logic.**
  - The flag band (`FLAG_BAND = 0.10`) is defined in both `app_pages/advisor_explorer.py` and `app_pages/about.py`, and must be changed in both places.
  - The Client Explorer calculates its alpha card with its own weighted-alpha function instead of `metrics.weighted_alpha`. The results were checked to be identical, but the logic is repeated.
- **About page row counts are typed in.** The source file row counts on the About page are written into the page, not calculated. They are correct for the current CSVs but would need updating if the data changed.
- **Two theme files.** `hw08/.streamlit/config.toml` (local runs from `hw08`) and the root `.streamlit/config.toml` (Community Cloud) are identical copies and must be kept in sync by hand.
- **Negative currency formatting.** The Monthly Growth Components table on the Growth Overview shows negative Market Change values as `$-67,642,272`. KPI cards and the `money()` function use `-$67.6M`. The values are correct; only the sign placement is inconsistent.
- **Effective Fee Rate test value.**
  - The expected 2024 Effective Fee Rate (45.53231990736434 bps) comes from the "Effective Fee Rate (bps)" column of the HW06 Power BI year export (`hw06/reports/powerbi_year_final.csv`, line 6).
  - It agrees with the ICE13 formula, which gives 45.532319907364425 bps from the ICE13 data layer.
  - It was **not** among the 113 measure rows reconciled in `hw06/reports/measure_reconciliation.csv`, so it has less independent verification than the other tested values.
- **Test coverage of the executive summary.** The UHNW figures and the 2022 decline quoted in the summary are verified against HW06 reconciliation rows in the claim audit, but they are not covered by pytest.

## 12. AI Use

Claude Code was used throughout HW08 to implement the data and metrics layers, the four pages, the tests, the comparison image and the final review. Each interaction is recorded in [claude/ai_use_log.md](claude/ai_use_log.md), including:

- the prompt;
- what was implemented;
- how I independently checked the result;
- errors I found and the corrections I made.

**Executive summary on the About page.**

- The "2024 Executive Summary — AI-Assisted and Audited" is a 134-word summary for the managing director. It was drafted with AI assistance, then edited and approved by me.
- It is **static text** stored in `app_pages/about.py`. The app does not call any AI service when it runs.
- It always describes firm-wide 2024 results, and a note on the page explains that it does not change with the sidebar filters.
- Under the summary, an expander holds a claim audit table. For each of the 17 numerical claims in the summary, it lists:
  - the **Metric Function** in `wildcat/metrics.py` that calculates it, such as `growth_split()`, `ending_aum()`, `net_flows()` or `fee_yield_bps()`. The two percentage shares (claims 5 and 10) are marked as derived calculations from those functions' outputs.
  - the metric definition;
  - the exact verified value;
  - the source row in the HW06 or HW07 reconciliation file. Every cited row has match = TRUE.
- Each function was checked to return the audited value for its claim.
