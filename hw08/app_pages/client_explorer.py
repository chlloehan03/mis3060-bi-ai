"""Client Explorer page: find clients by size and risk profile, then review one client's portfolio."""

import math

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from wildcat.metrics import ALPHA_THRESHOLD, money

# Same palette as the other pages: one blue accent plus slate neutrals.
ACCENT = "#1F5FAD"          # client portfolio
NEUTRAL = "#5C6B7A"         # benchmark
DECREASE = "#B4473E"        # suspect-return markers
GRID = "rgba(128,128,128,0.2)"
CHART_HEIGHT = 360

# Page-specific widget keys (persist_state="session" keeps them across page switches).
RISK_KEY = "client_explorer_risk"
AUM_KEY = "client_explorer_aum_range"
SUSPECT_KEY = "client_explorer_hide_suspect"
CLIENT_KEY = "client_explorer_client_id"

# Risk profiles in a natural low-to-high order; any other value found in the data is appended.
RISK_ORDER = ["Conservative", "Moderately Conservative", "Balanced",
              "Moderately Aggressive", "Aggressive", "Unknown"]

# AUM range breakpoints (client AUM is highly skewed: about $1K to $82M), upper bound exclusive.
AUM_BREAKS = [0, 100e3, 250e3, 500e3, 1e6, 2.5e6, 5e6, 10e6, 25e6, 50e6, math.inf]

REVIEW_SUSPECT = "Suspect return"
REVIEW_LAGGING = "Lagging benchmark"


def md(text):
    """Escape dollar signs so Streamlit markdown does not render them as LaTeX."""
    return text.replace("$", r"\$")


def is_missing(x):
    """True when x is None or NaN."""
    return x is None or (isinstance(x, float) and math.isnan(x))


def pct(x, decimals=2):
    """Format a decimal proportion as a percentage, or N/A."""
    return "N/A" if is_missing(x) else f"{x:.{decimals}%}"


def break_label(value):
    """Label an AUM breakpoint for the range slider."""
    return "No max" if math.isinf(value) else ("$0" if value == 0 else money(value))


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
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0, title=None),
    )
    return fig


def weighted_alpha(rows):
    """AUM-weighted active alpha of the given snapshot rows (NaN when total AUM is zero)."""
    total = rows["aum"].sum()
    return float((rows["aum"] * rows["active_alpha_ytd"]).sum() / total) if total else float("nan")


def review_flag(row):
    """Why a client may need review: a suspect return, or alpha at or below the HW06 Lagging threshold."""
    if row["is_return_suspect"] == 1:
        return REVIEW_SUSPECT
    if not pd.isna(row["active_alpha_ytd"]) and row["active_alpha_ytd"] <= -ALPHA_THRESHOLD:
        return REVIEW_LAGGING
    return ""


def drop_invalid(key, valid):
    """Forget a persisted widget value the current shared filters made invalid, so its default applies."""
    if key in st.session_state and not valid(st.session_state[key]):
        del st.session_state[key]


# ---------------------------------------------------------------------------
# Page
# ---------------------------------------------------------------------------

ctx = st.session_state["wc"]
year = ctx["year"]
clients_year = ctx["clients_year"]      # client x month rows, filtered by Year, Tier and Region

st.title("Client Explorer")
st.caption(ctx["caption"])

if clients_year.empty:
    st.warning(md(ctx["empty_message"]))
    st.stop()

# Ending snapshot: one row per client at the last snapshot month in the filter context. Clients who left
# earlier have no row in that month, and AUM is never summed across months.
end_month = clients_year["month"].max()
ending = clients_year[clients_year["month"] == end_month].copy()

# --- Page filters ---------------------------------------------------------------------
# Options come from the complete client data, not the filtered snapshot, so they never change with the shared
# filters. (A shrinking option list used to leave a profile deselected after returning to broader filters.)
all_profiles = ctx["risk_profiles"]
risk_options = [r for r in RISK_ORDER if r in all_profiles] + [r for r in all_profiles if r not in RISK_ORDER]
drop_invalid(RISK_KEY, lambda v: set(v) <= set(risk_options))

with st.container(border=True):
    st.markdown("**Client filters** (apply to this page only)")
    f1, f2, f3 = st.columns([2, 2, 1], vertical_alignment="bottom")
    risks = f1.multiselect("Risk profile", risk_options, default=risk_options, key=RISK_KEY,
                           persist_state="session", placeholder="Choose risk profiles")
    aum_low, aum_high = f2.select_slider(
        "Ending AUM range", options=AUM_BREAKS, value=(AUM_BREAKS[0], AUM_BREAKS[-1]), format_func=break_label, key=AUM_KEY, persist_state="session",
        help="Lower bound inclusive, upper bound exclusive.",
    )
    hide_suspect = f3.toggle(
        "Hide Suspect Return Values", value=True, key=SUSPECT_KEY, persist_state="session",
        help="Blanks return, benchmark and alpha values for observations flagged is_return_suspect = 1. "
             "Clients stay listed and their AUM balances remain, because AUM is still valid.",
    )
    st.caption("Hiding suspect return values removes unreliable performance observations from view only: no client "
               "is removed and every AUM balance is kept. Turn it off to inspect raw suspect values, which stay "
               "flagged as unreliable. The AUM-Weighted Alpha KPI always excludes them.")

if not risks:
    st.warning("Select at least one risk profile to list clients.")
    st.stop()

listed = ending[
    ending["risk_profile"].isin(risks)
    & (ending["aum"] >= aum_low)
    & (ending["aum"] < aum_high)
].copy()

if listed.empty:
    st.warning(md(f"No clients match the selected risk profiles and the {break_label(aum_low)} to "
                  f"{break_label(aum_high)} AUM range. Widen the client filters to continue."))
    st.stop()

# Review flags use the raw observation, before any suspect values are hidden.
listed["Review Flag"] = listed.apply(review_flag, axis=1)
# Official AUM-Weighted Alpha follows HW06: suspect returns are always excluded, whatever the toggle says.
reliable = listed[listed["is_return_suspect"] == 0]
if hide_suspect:
    suspect = listed["is_return_suspect"] == 1
    listed.loc[suspect, ["return_ytd", "benchmark_return_ytd", "active_alpha_ytd"]] = float("nan")
listed = listed.sort_values(["aum", "client_id"], ascending=[False, True]).reset_index(drop=True)

# --- Summary cards ------------------------------------------------------------------------
total_aum = listed["aum"].sum()
context_aum = ending["aum"].sum()
with st.container(horizontal=True, gap="small"):
    card = dict(border=True, height="stretch", width="stretch")
    st.metric("Clients listed", f"{len(listed):,}", help=f"Of {len(ending):,} clients at the {end_month:%b %Y} snapshot "
              "in the shared filters.", **card)
    st.metric("Ending AUM", money(total_aum),
              help=f"Sum of client AUM at the {end_month:%b %Y} snapshot only.", **card)
    st.metric("Avg AUM per Client", money(total_aum / len(listed)), **card)
    st.metric("AUM-Weighted Alpha", pct(weighted_alpha(reliable)),
              help="Σ(AUM × active alpha YTD) ÷ Σ AUM for listed clients at the ending snapshot. Always excludes "
                   "suspect returns (HW06 rule), regardless of the Hide Suspect Return Values setting.", **card)
    st.metric("Flagged for review", f"{(listed['Review Flag'] != '').sum():,}",
              help=f"Suspect return, or active alpha YTD ≤ −{ALPHA_THRESHOLD:.0%} (HW06 Lagging threshold).",
              **card)

# --- Client table and download ------------------------------------------------------------
table = listed.rename(columns={
    "client_id": "Client ID", "client_name": "Client", "client_tier": "Tier", "risk_profile": "Risk Profile",
    "advisor": "Advisor", "region": "Region", "benchmark": "Benchmark", "account_type": "Account Type",
    "aum": "Ending AUM", "cash_pct": "Cash %", "return_ytd": "Return YTD",
    "benchmark_return_ytd": "Benchmark Return YTD", "active_alpha_ytd": "Active Alpha YTD",
    "is_return_suspect": "Suspect Return",
})
table["Suspect Return"] = table["Suspect Return"].astype(bool)
columns = ["Client ID", "Client", "Tier", "Risk Profile", "Advisor", "Region", "Benchmark", "Account Type",
           "Ending AUM", "Cash %", "Return YTD", "Benchmark Return YTD", "Active Alpha YTD",
           "Suspect Return", "Review Flag"]
table = table[columns]

with st.container(border=True):
    share = total_aum / context_aum if context_aum else float("nan")
    heading = (f"{len(listed):,} of {len(ending):,} clients match, holding {money(total_aum)} "
               f"({pct(share, 1)} of AUM in the shared filters)")
    st.markdown(f"##### {md(heading)}")
    st.caption(f"One row per client at the {end_month:%b %Y} snapshot, sorted by Ending AUM. "
               "Click a column header to re-sort."
               + (" Return fields are blank for suspect observations." if hide_suspect else
                  " Suspect rows show raw return values; they are unreliable (see Suspect Return and Review Flag)."))
    pct_col = lambda label, help_text: st.column_config.NumberColumn(label, format="percent", help=help_text)
    st.dataframe(
        table,
        hide_index=True,
        width="stretch",
        height=420,
        column_config={
            "Client ID": st.column_config.NumberColumn("Client ID", format="%d"),
            "Ending AUM": st.column_config.NumberColumn("Ending AUM", format="$%,.0f"),
            "Cash %": pct_col("Cash %", "Share of the portfolio held in cash."),
            "Return YTD": pct_col("Return YTD", "Portfolio return, year to date."),
            "Benchmark Return YTD": pct_col("Benchmark Return YTD", "Assigned benchmark's return, year to date."),
            "Active Alpha YTD": pct_col("Active Alpha YTD", "Return YTD − Benchmark Return YTD."),
            "Suspect Return": st.column_config.CheckboxColumn(
                "Suspect Return", help="is_return_suspect = 1: the return observation may be unreliable."),
            "Review Flag": st.column_config.TextColumn(
                "Review Flag", help=f"Suspect return, or active alpha YTD ≤ −{ALPHA_THRESHOLD:.0%}."),
        },
    )
    safe = lambda text: "".join(ch if ch.isalnum() else "_" for ch in text)
    st.download_button(
        "Download client table (CSV)",
        data=table.to_csv(index=False).encode("utf-8"),
        file_name=f"wildcat_clients_{year}_{safe(ctx['tier'])}_{safe(ctx['region'])}.csv",
        mime="text/csv",
        on_click="ignore",
        icon=":material/download:",
        help="Downloads the rows above with full numeric precision.",
    )

# --- Client selection ------------------------------------------------------------------------
st.divider()
options = listed["client_id"].tolist()
names = listed.set_index("client_id")
drop_invalid(CLIENT_KEY, lambda v: v in options)   # falls back to the largest client
client_id = st.selectbox(
    "Select a client", options, key=CLIENT_KEY, persist_state="session",
    format_func=lambda c: f"{names.at[c, 'client_name']} (#{c}) — {money(names.at[c, 'aum'])}",
    help="Options are the clients listed above, largest first.",
)

client = names.loc[client_id]
history = clients_year[clients_year["client_id"] == client_id].sort_values("month")
end_obs = history.iloc[-1]
end_suspect = end_obs["is_return_suspect"] == 1
hide_end = hide_suspect and end_suspect
# When suspect values are shown, label them as unreliable on the cards.
unreliable = {"delta": "Unreliable (suspect)", "delta_color": "off", "delta_arrow": "off"} if end_suspect and not hide_end else {}

st.subheader(f"{client['client_name']} (#{client_id})")
st.caption(md(f"{client['client_tier']} · {client['risk_profile']} · Advisor {client['advisor']} "
              f"({client['region']}) · Benchmark {client['benchmark']} · {client['account_type']} account"))
if end_suspect:
    st.warning(f"The {end_month:%b %Y} return observation for this client is flagged as suspect"
               + (" and is hidden." if hide_suspect else "; the raw values below are unreliable."))

with st.container(horizontal=True, gap="small"):
    card = dict(border=True, height="stretch", width="stretch")
    st.metric("Ending AUM", money(end_obs["aum"]), help=f"AUM at the {end_month:%b %Y} snapshot.", **card)
    st.metric("Return YTD", "N/A" if hide_end else pct(end_obs["return_ytd"]), **unreliable, **card)
    st.metric("Benchmark Return YTD", "N/A" if hide_end else pct(end_obs["benchmark_return_ytd"]),
              **unreliable, **card)
    st.metric("Active Alpha YTD", "N/A" if hide_end else pct(end_obs["active_alpha_ytd"]),
              help="Return YTD − Benchmark Return YTD.", **unreliable, **card)
    st.metric("Cash %", pct(end_obs["cash_pct"]), **card)

# --- Return vs benchmark and AUM trend --------------------------------------------------------------
suspect_months = history[history["is_return_suspect"] == 1]
valid = history[history["is_return_suspect"] == 0]
name = client["client_name"]

with st.container(horizontal=True, gap="medium"):
    with st.container(border=True, height="stretch", width="stretch"):
        # The insight title only ever uses reliable observations.
        basis = valid
        if basis.empty:
            st.markdown(f"##### No reliable return observations for {md(name)} in {year}")
        else:
            last = basis.iloc[-1]
            gap_pp = last["active_alpha_ytd"] * 100
            position = ("ahead of" if gap_pp > 0 else "behind" if gap_pp < 0 else "in line with")
            amount = "" if gap_pp == 0 else f" by {abs(gap_pp):.2f} pp"
            latest = "" if last["month"] == end_month else " (latest reliable month)"
            title = (f"{name} is {position} the {client['benchmark']}{amount} "
                     f"YTD through {last['month']:%b %Y}{latest}")
            st.markdown(f"##### {md(title)}")
        st.caption("Monthly year-to-date return vs. assigned benchmark (YTD resets each January)")

        # The portfolio line is always reliable observations only; suspect values never join it.
        portfolio = history["return_ytd"].where(history["is_return_suspect"] == 0)
        fig = go.Figure()
        fig.add_scatter(x=history["month"], y=history["benchmark_return_ytd"], name=client["benchmark"],
                        mode="lines", line=dict(color=NEUTRAL, width=2, dash="dash"),
                        hovertemplate="%{x|%b %Y}<br>Benchmark: %{y:.2%}<extra></extra>")
        fig.add_scatter(x=history["month"], y=portfolio, name="Portfolio", mode="lines+markers",
                        line=dict(color=ACCENT, width=3), marker=dict(size=7), connectgaps=False,
                        hovertemplate="%{x|%b %Y}<br>Portfolio: %{y:.2%}<extra></extra>")
        if not hide_suspect and not suspect_months.empty:
            fig.add_scatter(x=suspect_months["month"], y=suspect_months["return_ytd"],
                            name="Suspect return (unreliable)",
                            mode="markers", marker=dict(symbol="x", size=11, color=DECREASE),
                            hovertemplate="%{x|%b %Y}<br>Suspect return (unreliable): %{y:.2%}<extra></extra>")
        fig.update_xaxes(dtick="M1", tickformat="%b", gridcolor=GRID)
        fig.update_yaxes(title="Return YTD", tickformat=".0%", zeroline=True, zerolinecolor="gray", gridcolor=GRID)
        st.plotly_chart(base_layout(fig), width="stretch")
        if not suspect_months.empty:
            st.caption(f"{len(suspect_months)} of {len(history)} monthly return observations are flagged as suspect"
                       + (" and are hidden." if hide_suspect else
                          "; they are shown as ✕ markers and are not part of the portfolio line."))

    with st.container(border=True, height="stretch", width="stretch"):
        first, last = history.iloc[0], history.iloc[-1]
        change = last["aum"] - first["aum"]
        if len(history) == 1:
            title = f"{name}'s AUM was {money(last['aum'])} in {last['month']:%b %Y}"
        elif change == 0:
            title = f"{name}'s AUM was flat from {first['month']:%b} to {last['month']:%b %Y}"
        else:
            verb = "rose" if change > 0 else "fell"
            title = (f"{name}'s AUM {verb} {money(abs(change))} from {first['month']:%b} to "
                     f"{last['month']:%b %Y}, ending at {money(last['aum'])}")
        st.markdown(f"##### {md(title)}")
        st.caption("Monthly AUM (balance at each month's snapshot)")
        div, suffix = axis_unit(history["aum"])
        fig = go.Figure(go.Scatter(
            x=history["month"], y=history["aum"] / div, mode="lines+markers",
            line=dict(color=ACCENT, width=3), marker=dict(size=7), showlegend=False,
            customdata=[money(v) for v in history["aum"]],
            hovertemplate="%{x|%b %Y}<br>AUM: %{customdata}<extra></extra>",
        ))
        fig.update_xaxes(dtick="M1", tickformat="%b", gridcolor=GRID)
        fig.update_yaxes(title="AUM", tickprefix="$", ticksuffix=suffix, gridcolor=GRID)
        st.plotly_chart(base_layout(fig), width="stretch")

st.caption(
    "Suspect returns (is_return_suspect = 1) are observations marked as potentially unreliable. Hiding them "
    "affects return, benchmark and alpha values only; client AUM is always shown, and the AUM-Weighted Alpha "
    "KPI and Lagging review flag never use suspect observations."
)
