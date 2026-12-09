# HW07 Power BI to HW08 Streamlit Visual Mapping

## Original Power BI Report

### Page 1 — Growth Overview

![HW07 Power BI Page 1](powerbi_page1.png)

### Page 2 — Segment Drill-Through

![HW07 Power BI Page 2](powerbi_page2.png)

## Visual Mapping

| HW07 Power BI Visual | HW08 Streamlit Equivalent | Design Rationale |
|---|---|---|
| Ending AUM KPI card | Growth Overview Ending AUM metric | Preserve the primary firm-size metric. |
| AUM YoY % KPI or reference label | Percentage delta on Ending AUM metric | Communicate annual growth alongside the ending balance. |
| Ending Clients KPI card | Advisor Explorer scorecard and detail metric | Provide client counts within advisor-level analysis. |
| Avg AUM per Client KPI card | Advisor Explorer supporting metric | Provide context about the average size of client relationships. |
| AUM Growth waterfall | Plotly waterfall chart on Growth Overview | Preserve the decomposition of growth into Net Flows and Market Change. |
| Growth by Client Tier stacked bar chart | Plotly stacked bar chart on Growth Overview | Compare the sources of growth across client tiers. |
| Growth by Region stacked bar chart | Plotly stacked bar chart on Growth Overview | Compare the sources of growth across geographic regions. |
| Year slicer | Shared sidebar year selector | Maintain consistent time-period filtering. |
| Client Tier slicer | Shared sidebar client tier selector | Allow segment-level analysis across pages. |
| Region slicer | Shared sidebar region selector | Allow geographic analysis across pages. |
| Drill-through segment subtitle | Dynamic filter-context caption | Clearly communicate the selected analytical context. |
| Fee Yield KPI card | Fee Yield supporting metric in advisor detail | Preserve the original fee-yield definition while distinguishing it from Effective Fee Rate. |
| Drill-through Ending Clients card | Advisor Explorer scorecard and detail metric | Retain client-count information at a more detailed level. |
| Drill-through Avg AUM per Client card | Advisor Explorer supporting metric | Retain relationship-size context. |
| AUM-Weighted Alpha card | Advisor Explorer supporting performance metric | Preserve the weighted performance calculation. |
| Alpha Signal card | Advisor Explorer supporting performance indicator | Communicate the interpretation of weighted alpha. |
| Avg Monthly AUM card | Advisor Explorer supporting metric | Provide context about average balances over the selected period. |
| Monthly Ending AUM line chart | Monthly AUM trends on Growth Overview and Advisor Explorer | Preserve time-series analysis at firm and advisor levels. |
| Monthly Growth Components table | Monthly growth components table on Growth Overview | Retain detailed access to growth components. |
| Power BI drill-through navigation | Streamlit page navigation and selection controls | Provide explicit and accessible navigation without relying on Power BI-specific interactions. |

## New Streamlit Components

| New Component | Page | Purpose |
|---|---|---|
| Net Flows KPI card | Growth Overview | Highlight new client money. |
| Market Change KPI card | Growth Overview | Highlight the market-related residual component of growth. |
| Organic Growth Rate KPI card | Growth Overview | Communicate growth attributable to net flows. |
| Advisor scorecard | Advisor Explorer | Compare AUM, client counts, and effective fee rates across advisors. |
| Fee rate gap and flag | Advisor Explorer | Identify advisors whose effective fee rates differ from the firm-wide rate. |
| Advisor selection control | Advisor Explorer | Enable individual advisor analysis. |
| Top 10 clients table | Advisor Explorer | Identify the largest client relationships for a selected advisor. |
| Risk profile and AUM range filters | Client Explorer | Support targeted client portfolio analysis. |
| Downloadable client table | Client Explorer | Allow users to export filtered client information. |
| Client selection control | Client Explorer | Enable individual client analysis. |
| Return versus benchmark chart | Client Explorer | Compare portfolio performance with its benchmark. |
| Suspect return exclusion control | Client Explorer | Support responsible interpretation of potentially unreliable returns. |
| Metric definitions and limitations | About | Explain the application's calculations and analytical limitations. |
| Audited AI-assisted executive summary | About | Communicate verified business findings transparently. |

## Design Consistency

The Streamlit application will preserve the analytical intent of the HW07 Power BI report while introducing additional advisor-level and client-level capabilities. Shared filters, consistent number formatting, descriptive chart titles, and explicit metric definitions will support a coherent user experience.