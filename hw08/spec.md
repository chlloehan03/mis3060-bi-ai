# HW08 — Wildcat Capital Streamlit Application Specification

## 1. Application Purpose

The purpose of this application is to translate the Wildcat Capital Power BI report developed in HW07 into an interactive, publicly accessible Streamlit application. The application will allow users to investigate the sources of AUM growth, evaluate advisor performance, and explore individual client portfolios.

The application will preserve the verified business logic established in HW06 and HW07 while expanding the analytical capabilities of the original Power BI report.

## 2. Intended Users and Business Questions

### Page 1 — Growth Overview

**Intended users:** Executive leadership and senior management.

**Business questions:**

- How much has the firm's AUM grown compared with the previous year?
- How much of this growth came from net client flows versus market changes?
- Which client tiers and geographic regions contributed most to growth?
- How has AUM changed throughout the selected year?
- Is the firm generating meaningful organic growth?

### Page 2 — Advisor Explorer

**Intended users:** Regional managers and advisor team leaders.

**Business questions:**

- Which advisors manage the most AUM and serve the most clients?
- How do advisor effective fee rates compare with the firm-wide rate?
- Which advisors have potentially unusual fee rates?
- How has an individual advisor's AUM changed over time?
- Which clients account for the largest portion of an advisor's AUM?

### Page 3 — Client Explorer

**Intended users:** Financial advisors and client relationship managers.

**Business questions:**

- Which clients meet selected portfolio size and risk profile criteria?
- What are the portfolio characteristics of an individual client?
- How has a client's portfolio performed relative to its benchmark?
- Are any client return observations flagged as potentially unreliable?
- Which clients may require further review?

### Page 4 — About

**Intended users:** All application users.

**Business questions:**

- What data sources and metric definitions are used?
- How should users interpret the application's calculations?
- What limitations should users consider?
- What are the primary findings from the verified 2024 results?

## 3. Translation from HW07 Power BI

The Growth Overview page will preserve the primary analytical purpose of the HW07 Power BI report, including the decomposition of AUM growth into Net Flows and Market Change.

The original Power BI drill-through experience will be expanded into dedicated Advisor Explorer and Client Explorer pages. These pages will provide more detailed analysis through interactive selections, additional filters, and individual advisor and client views.

A detailed visual-by-visual mapping is provided in `design/powerbi_streamlit_map.md`.

## 4. Proposed Additions and Changes

- Add a monthly AUM trend to the Growth Overview page to provide additional historical context.
- Display Net Flows, Market Change, and Organic Growth Rate as prominent KPI cards to emphasize the sources of growth.
- Add an advisor scorecard to compare advisor performance and effective fee rates.
- Replace reliance on Power BI drill-through interactions with explicit advisor and client selection controls.
- Add client risk profile and AUM range filters to support more targeted portfolio exploration.
- Add a downloadable client table for further analysis.
- Add an option to exclude suspect return observations from relevant client analysis.
- Add an About page containing metric definitions, data limitations, and an audited AI-assisted executive summary.

These changes will expand the original report from a firm-level growth analysis into a broader decision-support application.

## 5. Data Sources and Grain

The application will use six Wildcat Capital CSV files:

- `dim_advisor.csv`
- `dim_client.csv`
- `dim_benchmark.csv`
- `fact_portfolio_snapshot.csv`
- `fact_fees.csv`
- `fact_transactions.csv`

The primary analytical table will contain one row per month, client tier, and advisor. This table is expected to contain 4,500 rows covering January 2020 through December 2024.

A separate client snapshot table will retain client-month detail for individual portfolio analysis.

### Balance, Flow, and Rate Measures

AUM and client counts are balance measures. Ending values must be calculated using the final applicable snapshot month rather than summing balances across months.

Fees and Net Flows are additive flow measures and can be summed across the selected time period. Net Flows include deposits minus withdrawals and exclude other transaction types.

Rate measures must be recalculated using their underlying numerators and denominators rather than averaging previously calculated rates.

Market Change will be calculated as the residual difference between Ending AUM, prior-year Ending AUM, and Net Flows. It should not be interpreted as a direct measurement of investment returns.

AUM-Weighted Alpha will exclude observations flagged as suspect returns.

Prior-year-dependent growth metrics will be unavailable for 2020 because the dataset does not contain 2019 observations.

## 6. Filter Design

### Shared Filters

The following filters will appear in the sidebar and persist across application pages:

- Year
- Client Tier
- Region

The default selection will be 2024, all client tiers, and all regions.

Prior-year growth calculations will retain access to the previous year's data while applying the selected client tier and region filters.

### Page-Specific Filters

**Growth Overview:** No additional filters are planned.

**Advisor Explorer:** Advisor selection for detailed analysis.

**Client Explorer:** Risk profile, AUM range, suspect return exclusion, and individual client selection.

**About:** No additional filters are required.

Each page will display the current shared filter context. When a filter combination produces no applicable data, the application will display a warning instead of attempting to generate misleading or invalid visualizations.

## 7. Visual Design Principles

The application will use a consistent, professional visual style with one primary accent color, readable metric formatting, and descriptive chart titles.

Bar charts will use zero-based