"""Advisor Explorer page: compare advisors on size and pricing, then drill into one advisor."""

import math

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from wildcat.metrics import (
    alpha_signal,
    avg_aum_per_client,
    avg_monthly_aum,
    effective_fee_rate_bps,
    ending_aum,
    ending_clients,
    fee_yield_bps,
    money,
    weighted_alpha,
)

# Same palette as Growth Overview: one blue accent plus slate neutrals.
ACCENT = "#1F5FAD"
NEUTRAL = "#5C6B7A"
LIGHT = "#B8C2CC"
GRID = "rgba(128,128,128,0.2)"
CHART_HEIGHT = 380

# Fee Rate Flag rule: flag an advisor whose (filtered) Effective Fee Rate differs from the
# firm-wide rate for the selected year by more than this share of the firm-wide rate.
ABOVE, BELOW, WITHIN = "Above firm rate", "Below firm rate", "Within band"
FLAG_BAND = 0.10

ADVISOR_KEY = "advisor_explorer_advisor_id"        # selectbox widget key
ADVISOR_MEMORY_KEY = "advisor_explorer_last_id"    # survives page changes (widget state does not)


def md(text):
    """Escape dollar signs so Streamlit markdown does not render them as LaTeX."""
    return text.replace("$", r"\$")


def is_missing(x):
    """True when x is None or NaN."""
    return x is None or (isinstance(x, float) and math.isnan(x))


def pct(x, decimals=2):
    """Format a decimal proportion as a percentage, or N/A."""
    return "N/A" if is_missing(x) else f"{x:.{decimals}%}"


def bps(x, signed=False):
    """Format basis points with two decimals, or N/A."""
    if is_missing(x):
        return "N/A"
    return f"{x:+.2f} bps" if signed else f"{x:.2f} bps"


def axis_unit(values):
    """Pick a divisor and suffix (B, M or K) so axis ticks read like money()."""
    biggest = max((abs(v) for v in values if not is_missing(v)), default=0)
    if biggest >= 1e9:
        return 1e9, "B"
    if biggest >= 1e6:
        return 1e6, "M"
    return 1e3, "K"


def base_layout(fig, height=CHART_HEIGHT):
    """Apply the shared chart layout."""
    fig.update_layout(
        height=height,
        margin=dict(l=10, r=10, t=10, b=10),
        hoverlabel=dict(align="left"),
        showlegend=False,
    )
    return fig


def fee_flag(gap, firm_rate):
    """Above / Below firm rate when |gap| exceeds FLAG_BAND of the firm-wide rate, else Within band."""
    if is_missing(gap) or is_missing(firm_rate):
        return "N/A"
    if abs(gap) <= FLAG_BAND * firm_rate:
        return WITHIN
    return ABOVE if gap > 0 else BELOW


def build_scorecard(monthly_year, benchmark):
    """One row per advisor in the filtered year: size, pricing, gap vs. the firm-wide rate and flag."""
    rows = []
    for advisor_id, df in monthly_year.groupby("advisor_id"):
        rate = effective_fee_rate_bps(df)
        gap = rate - benchmark if not (is_missing(rate) or is_missing(benchmark)) else float("nan")
        rows.append({
            "advisor_id": advisor_id,
            "Advisor": df["advisor"].iloc[0],
            "Region": df["region"].iloc[0],
            "Ending AUM": ending_aum(df),
            "Ending Clients": ending_clients(df),
            "Effective Fee Rate (bps)": rate,
            "Fee Rate Gap (bps)": gap,
            "Fee Rate Flag": fee_flag(gap, benchmark),
        })
    card = pd.DataFrame(rows)
    return card.sort_values(["Ending AUM", "Advisor"], ascending=[False, True]).reset_index(drop=True)


def advisor_labels(card):
    """Map advisor_id to a display label, adding the id only if two advisors share a name."""
    duplicated = card["Advisor"].duplicated(keep=False)
    return {
        row.advisor_id: f"{row.Advisor} (#{row.advisor_id})" if dup else row.Advisor
        for row, dup in zip(card.itertuples(), duplicated)
    }


def gap_title(card, benchmark, year):
    """Insight title for the fee-rate gap chart."""
    above = card.loc[card["Fee Rate Flag"] == ABOVE, "Advisor"].tolist()
    below = card.loc[card["Fee Rate Flag"] == BELOW, "Advisor"].tolist()
    n = len(card)
    firm = f"the firm-wide {year} rate of {benchmark:.2f} bps"
    if not above and not below:
        return f"All {n} advisors price within ±{FLAG_BAND:.0%} of {firm}"
    flagged = len(above) + len(below)
    if above and below:
        direction = f"away from ({len(above)} above, {len(below)} below)"
    else:
        direction = "above" if above else "below"
    noun = "advisor prices" if flagged == 1 else "advisors price"
    return f"{flagged} of {n} {noun} more than {FLAG_BAND:.0%} {direction} {firm}"


def gap_chart(card, benchmark, labels):
    """Horizontal bars of each advisor's fee-rate gap (bps) with the ±band shaded."""
    data = card.dropna(subset=["Fee Rate Gap (bps)"]).sort_values("Fee Rate Gap (bps)")
    gaps = data["Fee Rate Gap (bps)"]
    band = FLAG_BAND * benchmark
    colors = [LIGHT if flag == WITHIN else ACCENT for flag in data["Fee Rate Flag"]]
    fig = go.Figure(go.Bar(
        y=[labels[a] for a in data["advisor_id"]], x=gaps, orientation="h", marker_color=colors,
        text=[f"{g:+.2f}" for g in gaps], textposition="outside", cliponaxis=False,
        customdata=list(zip(data["Effective Fee Rate (bps)"], data["Fee Rate Flag"])),
        hovertemplate=("%{y}<br>Effective Fee Rate: %{customdata[0]:.2f} bps"
                       "<br>Gap vs. firm: %{x:+.2f} bps<br>%{customdata[1]}<extra></extra>"),
    ))
    fig.add_vrect(x0=-band, x1=band, fillcolor="gray", opacity=0.12, line_width=0)
    for edge in (-band, band):
        fig.add_vline(x=edge, line=dict(color="gray", width=1, dash="dot"))
    # Pad both sides so outside text labels are not clipped; the range always contains zero.
    low, high = min(0.0, gaps.min(), -band), max(0.0, gaps.max(), band)
    pad = 0.18 * ((high - low) or 1.0)
    fig.update_xaxes(title="Gap vs. Firm (bps)", range=[low - pad, high + pad],
                     zeroline=True, zerolinecolor="gray", gridcolor=GRID)
    fig.update_yaxes(title=None)
    return base_layout(fig, height=max(300, 60 + 24 * len(data)))


def card_row(cards):
    """Draw metric cards in one horizontal row with equal heights."""
    with st.container(horizontal=True, gap="small"):
        for label, value, kwargs in cards:
            st.metric(label, value, border=True, height="stretch", width="stretch", **kwargs)


# ---------------------------------------------------------------------------
# Page
# ---------------------------------------------------------------------------

ctx = st.session_state["wc"]
year = ctx["year"]
monthly_year = ctx["monthly_year"]

st.title("Advisor Explorer")
st.caption(ctx["caption"])

if monthly_year.empty:
    st.warning(md(ctx["empty_message"]))
    st.stop()

# Benchmark: the entire firm's Effective Fee Rate for the selected year, ignoring the Tier and Region
# filters, from summed fees and fee basis (never an average of advisor rates).
benchmark = effective_fee_rate_bps(ctx["monthly_firm_year"])
filtered = ctx["tier"] != "All" or ctx["region"] != "All"
filtered_rate = effective_fee_rate_bps(monthly_year)
card = build_scorecard(monthly_year, benchmark)
labels = advisor_labels(card)

# --- Scorecard and fee-rate gap chart -------------------------------------------
st.subheader("Advisor scorecard")
st.caption(md(
    f"Firm-wide Effective Fee Rate, {year} (all tiers and regions): **{bps(benchmark)}** = total fees × 12 × "
    f"10,000 ÷ total fee basis. Each advisor's rate uses the shared filters; Gap vs. Firm = advisor rate − "
    f"firm-wide rate. Fee Rate Flag marks gaps larger than ±{FLAG_BAND:.0%} of the firm-wide rate "
    f"(±{bps(FLAG_BAND * benchmark)})."
))
if filtered:
    selection = " ".join(part for part in [
        f"{ctx['tier']}-tier" if ctx["tier"] != "All" else "",
        "business" + (f" in the {ctx['region']} region" if ctx["region"] != "All" else ""),
    ] if part)
    st.info(md(
        f"The benchmark stays at the whole-firm rate while advisor rates reflect only "
        f"{selection}, which has an Effective Fee Rate of {bps(filtered_rate)}. "
        f"Much of each gap here comes from that client mix rather than individual pricing."
    ))

with st.container(horizontal=True, gap="medium"):
    with st.container(border=True, height="stretch", width="stretch"):
        st.markdown(f"##### {md(f'{len(card)} advisors, sorted by Ending AUM')}")
        st.caption("Click a column header to re-sort.")
        st.dataframe(
            card,
            hide_index=True,
            width="stretch",
            height=min(36 * (len(card) + 1) + 3, 640),
            column_order=["Advisor", "Region", "Ending AUM", "Ending Clients",
                          "Effective Fee Rate (bps)", "Fee Rate Gap (bps)", "Fee Rate Flag"],
            column_config={
                "Advisor": st.column_config.TextColumn("Advisor"),
                "Region": st.column_config.TextColumn("Region"),
                "Ending AUM": st.column_config.NumberColumn(
                    "Ending AUM", format="$%,.0f", help="AUM at the last snapshot month of the selected year."),
                "Ending Clients": st.column_config.NumberColumn(
                    "Ending Clients", format="%d", help="Clients at the last snapshot month."),
                "Effective Fee Rate (bps)": st.column_config.NumberColumn(
                    "Effective Fee Rate (bps)", format="%.2f",
                    help="Total fees × 12 × 10,000 ÷ total fee basis for the selected year."),
                "Fee Rate Gap (bps)": st.column_config.NumberColumn(
                    "Gap vs. Firm (bps)", format="%+.2f",
                    help=f"Advisor rate − firm-wide {year} rate ({bps(benchmark)})."),
                "Fee Rate Flag": st.column_config.TextColumn(
                    "Fee Rate Flag", help=f"Above/Below when |gap| > {FLAG_BAND:.0%} of the firm-wide rate."),
            },
        )
    with st.container(border=True, height="stretch", width="stretch"):
        if card["Fee Rate Gap (bps)"].isna().all():
            st.markdown("##### Gap vs. firm-wide fee rate")
            st.info(f"The firm-wide {year} Effective Fee Rate is undefined (no fee basis), so gaps cannot be computed.")
        else:
            st.markdown(f"##### {md(gap_title(card, benchmark, year))}")
            st.caption(f"Gap vs. the firm-wide {year} Effective Fee Rate (bps). Shaded area: within ±{FLAG_BAND:.0%}.")
            st.plotly_chart(gap_chart(card, benchmark, labels), width="stretch")

st.caption(
    "The benchmark is the entire firm's rate for the selected year. A fee rate gap is a pricing comparison, "
    "not an advisor performance rating: rates depend heavily on client mix (Retail accounts pay higher rates "
    "than UHNW accounts), so a flagged advisor warrants a pricing review rather than a conclusion about quality."
)

# --- Advisor selection ------------------------------------------------------------
st.divider()
options = card["advisor_id"].tolist()
# If the shared filters removed the previous advisor, fall back to the remembered one or the largest book.
if st.session_state.get(ADVISOR_KEY) not in options:
    remembered = st.session_state.get(ADVISOR_MEMORY_KEY)
    st.session_state[ADVISOR_KEY] = remembered if remembered in options else options[0]
advisor_id = st.selectbox(
    "Select an advisor", options, key=ADVISOR_KEY,
    format_func=lambda a: f"{labels[a]} — {card.set_index('advisor_id').at[a, 'Region']}",
    help="Options reflect the shared Year, Client Tier and Region filters.",
)
st.session_state[ADVISOR_MEMORY_KEY] = advisor_id

advisor_df = monthly_year[monthly_year["advisor_id"] == advisor_id]
row = card.set_index("advisor_id").loc[advisor_id]
name = labels[advisor_id]

st.subheader(f"{name} · {row['Region']}")
st.caption(md(f"Selected advisor (ID {advisor_id}) · {ctx['caption']}"))

# --- Selected advisor KPI cards -------------------------------------------------------
st.markdown("**Book size**")
card_row([
    ("Ending AUM", money(row["Ending AUM"]), {"help": "AUM at the last snapshot month of the selected year."}),
    ("Ending Clients", f"{row['Ending Clients']:,}", {"help": "Clients at the last snapshot month."}),
    ("Avg AUM per Client", money(avg_aum_per_client(advisor_df)), {"help": "Ending AUM ÷ Ending Clients."}),
    ("Avg Monthly AUM", money(avg_monthly_aum(advisor_df)),
     {"help": "Sum of monthly AUM ÷ number of snapshot months."}),
])

signal = alpha_signal(advisor_df)
st.markdown("**Pricing and performance**")
card_row([
    ("Effective Fee Rate", bps(row["Effective Fee Rate (bps)"]),
     {"help": "Fees × 12 × 10,000 ÷ fee basis (the AUM fees were charged on)."}),
    ("Gap vs. Firm", bps(row["Fee Rate Gap (bps)"], signed=True),
     {"help": f"Advisor rate (shared filters) − firm-wide {year} rate ({bps(benchmark)}). "
              "A pricing comparison influenced by client mix, not a performance rating.",
      "delta": row["Fee Rate Flag"], "delta_color": "off", "delta_arrow": "off"}),
    ("Fee Yield", bps(fee_yield_bps(advisor_df)),
     {"help": "Fees × 12 × 10,000 ÷ sum of monthly snapshot AUM. Differs from Effective Fee Rate."}),
    ("AUM-Weighted Alpha", pct(weighted_alpha(advisor_df)),
     {"help": "Σ(AUM × active alpha YTD) ÷ Σ AUM at the last snapshot month, excluding suspect returns."}),
    ("Alpha Signal", signal or "N/A",
     {"help": "Outperforming ≥ +2.00%, Lagging ≤ −2.00%, otherwise In line."}),
])

# --- Monthly trend and top clients -------------------------------------------------------
trend = (advisor_df[advisor_df["clients"] > 0]
         .groupby("month", as_index=False)["ending_aum"].sum().sort_values("month"))

clients_year = ctx["clients_year"]
adv_clients = clients_year[clients_year["advisor_id"] == advisor_id]
top = pd.DataFrame()
if not adv_clients.empty:
    end_month = adv_clients["month"].max()
    # Ending-month balances only: one row per client, never a sum across months.
    top = (adv_clients[adv_clients["month"] == end_month]
           .sort_values(["aum", "client_id"], ascending=[False, True]).head(10).reset_index(drop=True))

with st.container(horizontal=True, gap="medium"):
    with st.container(border=True, height="stretch", width="stretch"):
        if trend.empty:
            st.markdown("##### Monthly Ending AUM")
            st.info("No portfolio snapshots for this advisor in the selected filters.")
        else:
            first, last = trend.iloc[0], trend.iloc[-1]
            change = last["ending_aum"] - first["ending_aum"]
            if len(trend) == 1:
                title = f"{name}'s AUM was {money(last['ending_aum'])} in {last['month']:%b %Y}"
            elif change == 0:
                title = f"{name}'s AUM was flat from {first['month']:%b} to {last['month']:%b %Y}"
            else:
                verb = "rose" if change > 0 else "fell"
                title = (f"{name}'s AUM {verb} {money(abs(change))} from {first['month']:%b} to "
                         f"{last['month']:%b %Y}, ending at {money(last['ending_aum'])}")
            st.markdown(f"##### {md(title)}")
            st.caption("Monthly Ending AUM (balance at each month's snapshot)")
            div, suffix = axis_unit(trend["ending_aum"])
            fig = go.Figure(go.Scatter(
                x=trend["month"], y=trend["ending_aum"] / div, mode="lines+markers",
                line=dict(color=ACCENT, width=3), marker=dict(size=7),
                customdata=[money(v) for v in trend["ending_aum"]],
                hovertemplate="%{x|%b %Y}<br>Ending AUM: %{customdata}<extra></extra>",
            ))
            fig.update_xaxes(dtick="M1", tickformat="%b", gridcolor=GRID)
            fig.update_yaxes(title="Ending AUM", tickprefix="$", ticksuffix=suffix, gridcolor=GRID)
            st.plotly_chart(base_layout(fig), width="stretch")

    with st.container(border=True, height="stretch", width="stretch"):
        if top.empty:
            st.markdown("##### Top clients by Ending AUM")
            st.info("No client snapshots for this advisor in the selected filters.")
        else:
            book = adv_clients.loc[adv_clients["month"] == end_month, "aum"].sum()
            share = top["aum"].sum() / book if book else float("nan")
            n = len(top)
            heading = f"Top {n} clients" if n < len(adv_clients[adv_clients["month"] == end_month]) else f"All {n} clients"
            title = (f"{heading} hold {pct(share, 1)} of {name}'s {money(book)} book"
                     if not is_missing(share) else f"{heading} by Ending AUM")
            st.markdown(f"##### {md(title)}")
            st.caption(f"Client AUM at the {end_month:%b %Y} snapshot")
            names = top["client_name"].tolist()
            dup = pd.Series(names).duplicated(keep=False)
            ylabels = [f"{nm} (#{cid})" if d else nm for nm, cid, d in zip(names, top["client_id"], dup)]
            div, suffix = axis_unit(top["aum"])
            fig = go.Figure(go.Bar(
                y=ylabels[::-1], x=(top["aum"] / div)[::-1], orientation="h", marker_color=ACCENT,
                text=[money(v) for v in top["aum"]][::-1], textposition="outside", cliponaxis=False,
                customdata=list(zip(top["client_id"], top["client_tier"], top["risk_profile"],
                                    [money(v) for v in top["aum"]]))[::-1],
                hovertemplate=("%{y} (ID %{customdata[0]})<br>%{customdata[1]} · %{customdata[2]}"
                               "<br>Ending AUM: %{customdata[3]}<extra></extra>"),
            ))
            fig.update_xaxes(title="Ending AUM", tickprefix="$", ticksuffix=suffix,
                             range=[0, (top["aum"].max() / div) * 1.25], gridcolor=GRID)
            fig.update_yaxes(title=None)
            st.plotly_chart(base_layout(fig), width="stretch")
