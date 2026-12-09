"""About page: purpose, data sources, metric definitions, design decisions and limitations.

This page never stops on empty filters; it stays available whatever the shared filter selection.
"""

import pandas as pd
import streamlit as st

from wildcat.metrics import ALPHA_THRESHOLD, effective_fee_rate_bps, fee_yield_bps

# Fee Rate Flag band used on the Advisor Explorer page (kept in sync with FLAG_BAND there).
FLAG_BAND = 0.10

# Audited AI-assisted executive summary (static text, reviewed by the author; 134 words).
# Figures are firm-wide 2024 values verified against hw06/reports/measure_reconciliation.csv and
# hw07/reports/kpi_reconciliation.csv. Nothing here is generated or read from files at runtime.
EXECUTIVE_SUMMARY = """Wildcat Capital’s AUM increased by 19.6% in 2024, from $10.64B to $12.73B. Market Change accounted for $2.01B (96.3%) of the $2.08B increase, while Net Flows contributed $77.5M. Organic growth was only 0.73%, highlighting the firm’s limited growth from net new money. Market Change is a residual and should not be interpreted as pure investment performance.

Growth patterns varied across client tiers. UHNW clients accounted for $9.65B (75.8%) of Ending AUM but generated only 0.10% organic growth and a fee yield of 36.1 bps. Despite its smaller asset base of $533.5M, Retail achieved 9.87% organic growth and an 82.8 bps fee yield, with Net Flows exceeding Market Change.

Given the firm’s dependence on Market Change and its 7.0% AUM decline in 2022, management should prioritize strengthening UHNW net inflows while maintaining Retail’s organic growth momentum."""

# Claim audit: every number in the summary, the wildcat/metrics.py function that calculates it, its definition,
# exact verified value and source row. "HW06 line n" = hw06/reports/measure_reconciliation.csv,
# "HW07 line n" = hw07/reports/kpi_reconciliation.csv (line 1 is the header; every cited row has match = TRUE).
AUDIT_COLUMNS = ["#", "Claim", "Metric Function", "Metric definition", "Exact verified value", "Source"]
AUDIT_ROWS = [
    (1, "AUM increased by 19.6%", "growth_split() → aum_yoy",
     "AUM YoY % = (Ending AUM − Ending AUM LY) ÷ Ending AUM LY", "0.19582957976434134",
     "HW06 line 64 (AUM YoY %, Year=2024); HW07 line 4"),
    (2, "from $10.64B", "growth_split() → ending_aum_ly",
     "Ending AUM LY: Ending AUM at the last 2023 snapshot", "10,644,971,737.00",
     "HW06 line 63 (Ending AUM LY, Year=2024); HW07 line 3"),
    (3, "to $12.73B", "ending_aum()",
     "Ending AUM: sum of AUM at the last 2024 snapshot", "12,729,572,078.86",
     "HW06 line 62 (Ending AUM, Year=2024); HW07 line 2"),
    (4, "Market Change accounted for $2.01B", "growth_split() → market_change",
     "Market Change = Ending AUM − Ending AUM LY − Net Flows (residual)", "2,007,087,286.60",
     "HW07 line 7 (Market Change, Year=2024)"),
    (5, "(96.3%)", "Derived: growth_split() market_change ÷ aum_growth",
     "Derived: Market Change ÷ AUM Growth", "0.9628163472",
     "Calculated from HW07 lines 7 and 5"),
    (6, "of the $2.08B increase", "growth_split() → aum_growth",
     "AUM Growth = Ending AUM − Ending AUM LY", "2,084,600,341.86",
     "HW07 line 5 (AUM Growth, Year=2024)"),
    (7, "Net Flows contributed $77.5M", "net_flows()",
     "Net Flows = deposits − withdrawals", "77,513,055.26",
     "HW06 line 71 (Net Flows, Year=2024); HW07 line 6"),
    (8, "Organic growth was only 0.73%", "growth_split() → organic_growth_rate",
     "Organic Growth Rate = Net Flows ÷ Ending AUM LY", "0.007281659094554338",
     "HW06 line 67 (Organic Growth Rate, Year=2024); HW07 line 8"),
    (9, "UHNW clients accounted for $9.65B", "ending_aum() (UHNW tier)",
     "Ending AUM, UHNW tier", "9,647,598,426.64",
     "HW06 line 99 (Ending AUM, Year=2024, Tier=UHNW)"),
    (10, "(75.8%) of Ending AUM", "Derived: ending_aum() UHNW ÷ ending_aum() firm",
     "Derived: UHNW Ending AUM ÷ firm Ending AUM", "0.7578886680",
     "Calculated from HW06 lines 99 and 62"),
    (11, "only 0.10% organic growth", "growth_split() → organic_growth_rate (UHNW tier)",
     "Organic Growth Rate, UHNW tier", "0.0010042865201503285",
     "HW06 line 104 (Organic Growth Rate, Year=2024, Tier=UHNW)"),
    (12, "fee yield of 36.1 bps", "fee_yield_bps() (UHNW tier)",
     "Fee Yield = Total Fees × 12 × 10,000 ÷ sum of monthly snapshot AUM", "36.14221284927203",
     "HW06 line 103 (Fee Yield (bps), Year=2024, Tier=UHNW)"),
    (13, "asset base of $533.5M", "ending_aum() (Retail tier)",
     "Ending AUM, Retail tier", "533,452,497.89",
     "HW06 line 86 (Ending AUM, Year=2024, Tier=Retail); HW07 line 12"),
    (14, "Retail achieved 9.87% organic growth", "growth_split() → organic_growth_rate (Retail tier)",
     "Organic Growth Rate, Retail tier", "0.09867011379237657",
     "HW06 line 91 (Organic Growth Rate, Year=2024, Tier=Retail)"),
    (15, "82.8 bps fee yield", "fee_yield_bps() (Retail tier)",
     "Fee Yield, Retail tier", "82.81053646543552",
     "HW06 line 90 (Fee Yield (bps), Year=2024, Tier=Retail)"),
    (16, "Net Flows exceeding Market Change (Retail)", "growth_split() → net_flows vs. market_change (Retail tier)",
     "Retail Net Flows compared with Retail Market Change", "44,184,047.61 > 41,472,801.61",
     "HW07 lines 10 and 11; HW06 line 97"),
    (17, "7.0% AUM decline in 2022", "growth_split() → aum_yoy (year 2022)",
     "AUM YoY %, 2022", "−0.07014200632004175",
     "HW06 line 42 (AUM YoY %, Year=2022)"),
]
AUDIT_TABLE = pd.DataFrame(AUDIT_ROWS, columns=AUDIT_COLUMNS)


def md(text):
    """Escape dollar signs so Streamlit markdown does not render them as LaTeX."""
    return text.replace("$", r"\$")


ctx = st.session_state["wc"]

st.title("About")
st.caption(ctx["caption"])

# --- Purpose and users ------------------------------------------------------------------
st.subheader("Purpose and intended users")
st.markdown(
    "This application translates the Wildcat Capital HW07 Power BI report into an interactive Streamlit app. "
    "It explains where AUM growth came from, compares advisors on size and pricing, and lets users explore "
    "individual client portfolios. Calculations reproduce the measures verified in HW06 and HW07."
)
st.markdown(md("""
| Page | Intended users | Main questions |
|---|---|---|
| Growth Overview | Executive leadership | How much did AUM grow, and how much came from net flows versus market change? Which tiers and regions contributed? |
| Advisor Explorer | Regional managers, team leaders | Which advisors manage the most AUM and clients? How do their fee rates compare with the firm? |
| Client Explorer | Advisors, relationship managers | Which clients match a size and risk profile? How has a client performed against their benchmark? |
| About | All users | What data and definitions are used, and what are the limitations? |
"""))
st.markdown(
    "**Shared filters** (sidebar): Year, Client Tier and Region apply to every page and persist while you "
    "navigate. Growth calculations still read the prior year, filtered by the same tier and region."
)

# --- Data sources -------------------------------------------------------------------------
st.subheader("Data sources")
st.markdown(md("""
| File | Rows | Grain | Used for |
|---|---:|---|---|
| `dim_advisor.csv` | 25 | One row per advisor | Advisor name and region |
| `dim_client.csv` | 2,500 | One row per client | Client name, client tier, risk profile |
| `dim_benchmark.csv` | 8 | One row per benchmark | Benchmark name for each portfolio |
| `fact_portfolio_snapshot.csv` | 129,547 | Client × month (Jan 2020 – Dec 2024) | AUM balances, YTD returns, benchmark returns, active alpha, suspect-return flag |
| `fact_fees.csv` | 122,197 | Fee charge per client per month | Fee amounts and the AUM basis they were charged on |
| `fact_transactions.csv` | 298,572 | One row per transaction | Deposits and withdrawals for Net Flows (other types excluded) |
"""))
st.caption(
    "The app builds a monthly table at the month × client tier × advisor grain (4,500 rows) and a client-month "
    "snapshot table. Region comes from the advisor_id on each fact row, as in HW07."
)

# --- Official metric definitions -------------------------------------------------------------
st.subheader("Official metric definitions")
st.caption("Implemented in wildcat/metrics.py and reconciled to the HW06 DAX measures and HW07 report.")
st.markdown(md(f"""
| Metric | Definition | Type |
|---|---|---|
| Ending AUM | Sum of client AUM at the last snapshot month in the selection | Balance |
| Ending Clients | Number of clients at the last snapshot month | Balance |
| Avg AUM per Client | Ending AUM ÷ Ending Clients | Ratio |
| Avg Monthly AUM | Sum of monthly AUM ÷ number of snapshot months | Average of balances |
| Total Fees | Sum of fee amounts in the period | Flow |
| Net Flows | Deposits − withdrawals in the period | Flow |
| AUM YoY % | (Ending AUM − prior-year Ending AUM) ÷ prior-year Ending AUM | Rate |
| Market Change | Ending AUM − prior-year Ending AUM − Net Flows | Residual |
| Organic Growth Rate | Net Flows ÷ prior-year Ending AUM | Rate |
| Effective Fee Rate (bps) | Total Fees × 12 × 10,000 ÷ total fee basis (AUM the fees were charged on) | Rate |
| Fee Yield (bps) | Total Fees × 12 × 10,000 ÷ sum of monthly snapshot AUM | Rate |
| AUM-Weighted Alpha | Σ(AUM × active alpha YTD) ÷ Σ AUM, at the last snapshot month, excluding suspect returns | Weighted rate |
| Alpha Signal | Outperforming if alpha ≥ +{ALPHA_THRESHOLD:.2%}; Lagging if ≤ −{ALPHA_THRESHOLD:.2%}; otherwise In line; blank if alpha is undefined | Classification |
"""))

st.markdown("**Aggregation rules**")
st.markdown(md("""
| Measure type | Examples | Rule |
|---|---|---|
| Balance | Ending AUM, Ending Clients | Take the last snapshot month. Never add balances across months (adding 2024's twelve monthly balances would overstate AUM more than tenfold). |
| Flow | Total Fees, Net Flows | Add across every month in the selected period. |
| Rate | Fee rates, growth rates, weighted alpha | Recompute from summed numerators and denominators. Never average pre-computed rates. |
| Prior-year dependent | AUM YoY %, Market Change, Organic Growth Rate | Shown as N/A for 2020, because the data has no 2019 observations. |
"""))

st.markdown("**Fee Yield versus Effective Fee Rate**")
st.markdown(
    "Both annualize monthly fees in basis points, but they use different denominators. **Effective Fee Rate** "
    "divides by the fee basis, the AUM each fee was actually charged on, so it measures pricing. **Fee Yield** "
    "divides by the sum of monthly snapshot AUM, so it measures fee revenue relative to assets held. The two are "
    "close but not interchangeable; the Advisor Explorer uses Effective Fee Rate for pricing comparisons."
)
if not ctx["monthly_year"].empty:
    c1, c2 = st.columns(2)
    c1.metric("Effective Fee Rate (current filters)", f"{effective_fee_rate_bps(ctx['monthly_year']):.2f} bps",
              border=True)
    c2.metric("Fee Yield (current filters)", f"{fee_yield_bps(ctx['monthly_year']):.2f} bps", border=True)

# --- Design decisions ----------------------------------------------------------------------------
st.subheader("Documented design decisions")
st.caption("Choices made for this application. They are not official HW06 measure definitions.")
st.markdown(md(f"""
| Area | Decision | Reason |
|---|---|---|
| Advisor fee benchmark | Gap vs. Firm = advisor Effective Fee Rate (shared filters applied) − the entire firm's Effective Fee Rate for the selected year (tier and region filters ignored) | Gives every advisor the same firm-wide yardstick for the year |
| Fee Rate Flag | Above or Below firm rate when the gap exceeds ±{FLAG_BAND:.0%} of the firm-wide rate; otherwise Within band | A relative band means the same thing whatever the rate level |
| Client list | One row per client at the last snapshot month of the selection | Clients who left earlier are excluded, and AUM is never added across months |
| Client review flag | "Suspect return" for flagged observations; otherwise "Lagging benchmark" when active alpha YTD ≤ −{ALPHA_THRESHOLD:.0%} | Reuses the official Lagging threshold; suspect values never count as reliable results |
| Client AUM range filter | Fixed breakpoints from 0 to "No max" (lower bound inclusive, upper exclusive) | Client AUM is highly skewed (about 1K to 82M dollars) |
| Hide Suspect Return Values toggle | On by default; blanks return, benchmark and alpha values for suspect observations on the Client Explorer | Lets users inspect raw values without treating them as reliable |
| Insight titles | Chart titles are generated from the filtered results | Titles stay accurate as filters change and avoid misleading percentages when growth is zero or negative |
"""))

# --- Limitations ------------------------------------------------------------------------------------
st.subheader("Limitations")
st.markdown(md(f"""
- **Synthetic data.** Wildcat Capital and its clients, advisors and transactions are synthetic course data. Results
  illustrate the analysis method and should not be read as real market or firm performance.
- **Market Change is a residual.** It is whatever change in AUM is not explained by net flows, so it combines
  investment results with fees and other cash effects. It is not a pure measure of investment performance.
- **Suspect returns.** Observations flagged is_return_suspect = 1 may be unreliable. AUM-Weighted Alpha always
  excludes them, including on the Advisor Explorer and in the Client Explorer summary, whatever the toggle says.
  Turning off **Hide Suspect Return Values** on the Client Explorer shows the raw values, clearly marked as
  unreliable, in the table, the CSV download and the client cards; the portfolio return line still uses reliable
  observations only.
- **Fee rate gaps reflect client mix.** Retail accounts pay much higher rates than UHNW accounts, so an advisor's
  gap vs. the firm is a pricing comparison, not a performance rating.
- **Net Flows** combine deposits and withdrawals; the data does not separate new clients from existing ones.
- **First year.** 2020 has no prior year in the data, so prior-year growth measures are unavailable.
"""))

# --- Executive summary --------------------------------------------------------------------------------
st.subheader("2024 Executive Summary — AI-Assisted and Audited")
st.info(
    "Static, firm-wide 2024 analysis (all client tiers and regions). It does not change with the sidebar "
    "filters; the figures above reflect your current selection, this summary does not."
)
with st.container(border=True):
    st.markdown(md(EXECUTIVE_SUMMARY))
st.caption(
    "Drafted with AI assistance and edited by the author. Every figure was checked against the HW06 measure "
    "reconciliation and the HW07 KPI reconciliation; no AI service is called when the app runs."
)
with st.expander("Claim audit: sources for every figure in the summary"):
    # A row height above 4rem lets long text wrap onto several lines instead of being cut off.
    st.dataframe(
        AUDIT_TABLE,
        hide_index=True,
        height="content",
        row_height=84,
        column_config={
            "#": st.column_config.NumberColumn("#", width=40, format="%d", pinned=True),
            "Claim": st.column_config.TextColumn("Claim", width="medium", pinned=True),
            "Metric Function": st.column_config.TextColumn(
                "Metric Function", width="medium",
                help="Function in wildcat/metrics.py that calculates the figure (→ names the output used). "
                     "Derived rows are shares calculated from those outputs."),
            "Metric definition": st.column_config.TextColumn("Metric definition", width="large"),
            "Exact verified value": st.column_config.TextColumn("Exact verified value", width="medium"),
            "Source": st.column_config.TextColumn(
                "Source", width="large", help="Reconciliation row(s) that verified the value (match = TRUE)."),
        },
    )
    st.caption(
        "Metric functions are in wildcat/metrics.py. "
        "Source line numbers refer to hw06/reports/measure_reconciliation.csv (HW06) and "
        "hw07/reports/kpi_reconciliation.csv (HW07), counting the header as line 1. Every cited row reconciled "
        "Power BI to pandas (match = TRUE). Derived shares are calculated from the cited verified values. "
        "Displayed figures are rounded."
    )
