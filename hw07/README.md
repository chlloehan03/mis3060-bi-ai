# HW07: Where Did 2024 Growth Come From?

## Assignment Overview

MIS3060 — Business Intelligence with AI

This assignment develops a two-page Power BI dashboard for Wildcat Capital's managing director to answer the following business question:

**Where did 2024 growth come from — markets or new money — and which client segments and regions drove it?**

The dashboard separates AUM growth into Net Flows and Market Change and allows users to explore individual client segments through drill-through functionality.

## Repository Structure

| File or Folder | Purpose |
|---|---|
| `README.md` | Assignment documentation and verification results |
| `design_plan.md` | Dashboard design decisions, wireframes, visual selection, and formatting |
| `design/` | Dashboard wireframes and AI-generated visual prototypes |
| `data/growth_extract.csv` | Growth data by year, client tier, and advisor region |
| `data/README.md` | Growth extract data dictionary and aggregation rules |
| `scripts/00_make_extract.py` | Python script that generates the growth extract |
| `scripts/01_reconcile_kpis.py` | Independent KPI reconciliation script |
| `reports/powerbi_values.csv` | Exported Power BI measure values |
| `reports/kpi_reconciliation.csv` | Power BI and pandas comparison results |
| `dashboard/` | Final Power BI dashboard and screenshots |
| `claude/` | AI design critique and before-and-after screenshots |
| `executive_summary.md` | Executive summary and claim verification |

## Growth Extract Generation

The growth extract was generated from the original HW04 clean CSV files using pandas. Each row represents a unique combination of calendar year, client tier, and advisor region.

The extract contains 75 rows representing five years, three client tiers, and five advisor regions.

To regenerate the extract, run the following command from the repository root:

`python hw07/scripts/00_make_extract.py`

Market Change is calculated as Ending AUM minus Ending AUM LY minus Net Flows. It represents the portion of AUM change not explained by net new money and should not be interpreted as a pure investment return.

Additional column definitions and aggregation rules are documented in `data/README.md`.

### Claude Code Review of the Growth Extract

Claude Code reviewed `00_make_extract.py`. It confirmed the 75-row grain, December snapshot balances, the prior-year lookup, the HW06 Net Flows definition, the blank first-year values, and the Market Change calculation. It also made a failed run write `growth_extract.FAILED.csv` instead of overwriting a good extract, documented a blank-handling edge case, set LF line endings, and removed the draft labels.

Region is assigned through each fact row's own advisor ID, matching the active relationships in my HW07 Power BI model:

`fact[advisor_id] → dim_advisor[advisor_id] → dim_advisor[region]`

Client tier is assigned through `fact[client_id] → dim_client[client_id]`. During the review, Claude Code had recommended routing region through `dim_client[advisor_id]` based on my HW05 model; my manual check of the HW07 model showed that recommendation was wrong, and it was reversed (see *Model Relationships (Manually Verified)* below). The extract was regenerated after this correction and verified against the independent pandas calculations and exported Power BI values.

## Dashboard Design

The dashboard consists of two pages:

- **Growth Drivers:** Firm-wide KPIs, the overall contribution of Net Flows and Market Change, and growth contributions by client tier and advisor region.
- **Segment Detail:** Client segment KPIs, monthly AUM trends, and the top 10 clients by Ending AUM.

The design process, visual selection rationale, wireframes, interaction plan, and Claude-generated prototypes are documented in `design_plan.md` and the `design/` folder.

## Part D: KPI Verification and Reconciliation

### Reconciliation Method

Claude Desktop drafted `scripts/01_reconcile_kpis.py` by extending the validated reconciliation logic from HW06. The script independently calculates dashboard measures using the original HW04 clean CSV files and compares them against values exported directly from Power BI's DAX Query view.

The reconciliation covers:

- Eight firm-wide measures for 2024.
- Net Flows and Market Change for all three client tiers.
- Net Flows and Market Change for all five advisor regions.
- Six Segment Detail measures for the Retail client tier in 2024.

The script reuses the HW06 reconciliation logic without modifying the original HW06 script. Therefore, the HW06 script and HW04 clean source files must remain available in the repository.

### How to Run the Reconciliation

From the repository root, run:

`python hw07/scripts/01_reconcile_kpis.py`

The script reads `hw07/reports/powerbi_values.csv` and generates `hw07/reports/kpi_reconciliation.csv`.

### Initial Reconciliation Issues and Resolution

The initial reconciliation produced 23 matching rows and seven mismatches. Claude Desktop identified that Excel had rounded several exported Power BI currency values, causing differences greater than the required $0.01 tolerance.

To resolve this issue, I exported the DAX query results with ten decimal places and copied them directly into VS Code rather than saving them through Excel. The initial direct export contained tab delimiters instead of commas, which prevented the reconciliation script from correctly identifying the measure and slice columns. I corrected the delimiters using Find and Replace in VS Code.

After these corrections, all 30 reconciliation rows matched within tolerance. No measure calculations or reconciliation tolerances were changed to force a match.

### Claude Code Review

Claude Code independently reviewed and reran the reconciliation script. It also recalculated key measures directly from the original HW04 source files without importing the HW06 calculation logic or using the growth extract.

The review confirmed:

- All 30 KPI reconciliation rows matched within tolerance.
- All 16 growth extract comparisons passed.
- Ending AUM and Ending AUM LY used the appropriate snapshot dates.
- AUM-Weighted Alpha correctly excluded suspect return records and used the final snapshot.
- Missing, duplicate, unparseable, and unexpected Power BI rows were reported rather than silently corrected.
- The original HW06 tolerances remained unchanged.

Claude Code flagged the region relationship path in the initial reconciliation script. The script assigned regions using each fact table's own advisor ID; Claude Code recommended changing this to `client_id → dim_client[advisor_id] → dim_advisor[region]` because those fact-to-advisor relationships were inactive in my HW05 model. That change was made at first, but my manual check of the HW07 model showed the original fact-table path is the correct one for HW07, so the recommendation was reversed (see below). Both scripts now use the same path: region through each fact row's `advisor_id` → `dim_advisor`, and tier through `dim_client`. No numerical results changed at any point because the fact-table advisor IDs and the clients' assigned advisor IDs agree for every record.

Additional improvements included enforcing the expected number of unique extract rows, comparing extract values against both pandas and Power BI, removing draft labels, and deleting temporary Python cache files.

Claude Code could not independently inspect the compressed HW07 Power BI model relationships or confirm the origin of the exported Power BI values. I verified the relationships myself in Manage Relationships, and the values were personally exported from Power BI's DAX Query view.

### Model Relationships (Manually Verified)

I inspected **Manage Relationships** in my HW07 Power BI model. These relationships are active:

- `fact_fees[advisor_id]` → `dim_advisor[advisor_id]`
- `fact_portfolio_snapshot[advisor_id]` → `dim_advisor[advisor_id]`
- `fact_transactions[advisor_id]` → `dim_advisor[advisor_id]`

There is no relationship between `dim_client` and `dim_advisor` in the HW07 model. The HW07 model therefore differs from my HW05 model, where `dim_client → dim_advisor` was active and the fact-to-advisor relationships were inactive.

Claude Code's recommendation to assign regions through `dim_client` was based on the HW05 model, because it could not read the relationships inside the HW07 `.pbix`. I identified that this assumption was incorrect for HW07 and had both scripts corrected to join each fact table's `advisor_id` directly to `dim_advisor`, while client tier continues to come from `dim_client`.

Both scripts keep an advisor consistency diagnostic that compares each fact row's `advisor_id` with the client's assigned advisor in `dim_client`. It reports 0 differing rows in snapshots, transactions and fees, which is why the region values were identical under either path. After the correction, the extract was regenerated and the reconciliation rerun with the results below.

### Final Reconciliation Results

| Verification | Result |
|---|---|
| Expected KPI rows | 30 |
| Matching KPI rows | 30 |
| Numerical mismatches | 0 |
| Missing Power BI values | 0 |
| Duplicate rows | 0 |
| Unparseable values | 0 |
| Unexpected rows | 0 |
| Currency tolerance | $0.01 |
| Ratio tolerance | 0.0001 |
| Basis point tolerance | 0.0001 |
| Count and text tolerance | Exact match |

All 30 reconciliation rows passed. The final reconciliation output was identical before and after the Claude Code corrections.

### Growth Extract Verification

The 2024 portion of `data/growth_extract.csv` contains 15 unique rows representing three client tiers and five advisor regions.

The extract was aggregated separately by client tier and advisor region. Net Flows and Market Change were compared against both the independently calculated pandas values and the exported Power BI values.

| Verification | Result |
|---|---|
| Expected 2024 extract rows | 15 |
| Actual 2024 extract rows | 15 |
| Missing combinations | 0 |
| Duplicate combinations | 0 |
| Unexpected combinations | 0 |
| Client tier comparisons | 6/6 passed |
| Advisor region comparisons | 10/10 passed |
| Total extract comparisons | 16/16 passed |
| Largest absolute difference | $0.000008 |

Claude Code also tested modified copies of the extract to confirm that the verification fails when a row is missing, a row is duplicated, or a required value is blank.

The final results confirm that the growth extract, independent pandas calculations, and exported Power BI values are consistent within the required tolerances.

### Dashboard Filter and Interaction Audit

#### Page 1: Growth Drivers

- The Year slicer is set to 2024.
- The Region slicer is set to All.
- No additional restrictive page-level or report-level filters are applied.
- No unintended visual-level filters restrict the KPI cards, waterfall chart, or stacked bar charts.
- The waterfall uses the Growth Component Value measure to switch between Net Flows and Market Change, both of which were independently reconciled.
- Default visual interactions allow users to explore growth contributions across client tiers and regions.

#### Page 2: Segment Detail

- The drill-through field is `dim_client[client_tier]`.
- Keep all filters is enabled, allowing the year and region filter context to carry over from Page 1.
- The verified drill-through context is Retail, Year = 2024, and Region = All.
- The Top 10 Clients table uses a visual-level Top N filter of 10 based on Ending AUM.
- The client table is sorted by Ending AUM in descending order.
- The Top N filter is restricted to the client table and does not restrict the other segment KPIs.
- No additional unintended filters are applied.
- The back button allows users to return to Growth Drivers.

#### Audit Conclusion

Both dashboard pages were manually inspected in Power BI. The filters and interactions support the intended dashboard functionality. No unintended filters were identified that would silently alter the reconciled KPI values in the verified filter contexts.