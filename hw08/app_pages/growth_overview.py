"""Growth Overview page: where did AUM growth come from in the selected year?"""

import math

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from wildcat.metrics import growth_split, money

# Visual style: one accent (blue) plus neutrals; components keep the same colors on every chart.
ACCENT = "#1F5FAD"          # Market Change
NEUTRAL = "#5C6B7A"         # Net Flows
TOTAL = "#2E3A48"           # balances / totals
DECREASE = "#B4473E"        # waterfall decreases
GRID = "rgba(128,128,128,0.2)"
COMPONENT_COLORS = {"Net Flows": NEUTRAL, "Market Change": ACCENT}
CHART_HEIGHT = 380


def md(text):
    """Escape dollar signs so Streamlit markdown does not render them as LaTeX."""
    return text.replace("$", r"\$")


def is_missing(x):
    """True when x is None or NaN."""
    return x is None or (isinstance(x, float) and math.isnan(x))


def pct(x, signed=False):
    """Format a decimal proportion as a percentage with two decimals, or N/A."""
    if is_missing(x):
        return "N/A"
    return f"{x:+.2%}" if signed else f"{x:.2%}"


def signed_money(x):
    """Format dollars with an explicit + for positive values."""
    return ("+" if not is_missing(x) and x > 0 else "") + money(x)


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


def waterfall_title(split, year):
    """Insight title for the waterfall that never makes a misleading percentage claim."""
    growth, flows, market = split["aum_growth"], split["net_flows"], split["market_change"]
    if growth == 0:
        return f"AUM was unchanged in {year}"
    if growth > 0 and flows >= 0 and market >= 0:
        lead, value = ("Market change", market) if market >= flows else ("Net flows", flows)
        return f"{lead} drove {value / growth:.1%} of the {money(growth)} AUM increase in {year}"
    verb = "rose" if growth > 0 else "fell"
    parts = sorted([("net flows", flows), ("market change", market)], key=lambda p: p[1], reverse=growth > 0)
    (main, main_v), (other, other_v) = parts
    if (main_v > 0) == (other_v > 0):
        return f"AUM {verb} {money(abs(growth))} in {year}, led by {main} ({signed_money(main_v)})"
    return (f"AUM {verb} {money(abs(growth))} in {year} as {main} ({signed_money(main_v)}) "
            f"outweighed {other} ({signed_money(other_v)})")


def join_names(names):
    """Join names as 'A', 'A and B' or 'A, B and C'."""
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def driver(row):
    """Classify a group as 'markets' or 'new money' (the larger component) or 'declined'."""
    if row["total"] <= 0:
        return "declined"
    return "markets" if row["Market Change"] >= row["Net Flows"] else "new money"


def driver_share(row):
    """Share of growth from the driving component, or NaN if either component is negative."""
    if row["Net Flows"] < 0 or row["Market Change"] < 0 or row["total"] <= 0:
        return float("nan")
    return max(row["Net Flows"], row["Market Change"]) / row["total"]


def breakdown_title(table, label, year):
    """Insight title for a tier or region chart: are markets or new client money driving growth?"""
    table = table.sort_values("total", ascending=False)
    drivers = table.apply(driver, axis=1)
    shares = table.apply(driver_share, axis=1)

    if len(table) == 1:
        row = table.iloc[0]
        if drivers.iloc[0] == "declined":
            if row["total"] == 0:
                return f"{row['group']} AUM was unchanged in {year}"
            return f"{row['group']} AUM fell {money(abs(row['total']))} in {year}"
        share = "" if pd.isna(shares.iloc[0]) else f" ({shares.iloc[0]:.1%})"
        return (f"{row['group']} AUM grew {money(row['total'])} in {year}, "
                f"driven mainly by {drivers.iloc[0]}{share}")

    if (drivers == "declined").all():
        worst = table.iloc[-1]
        return f"Every {label} lost AUM in {year}; {worst['group']} fell the most ({money(worst['total'])})"

    for kind, subject in [("markets", "Markets"), ("new money", "New client money")]:
        if (drivers == kind).all():
            if shares.notna().all():
                floor = math.floor(shares.min() * 20) * 5   # round down to a multiple of 5%
                qualifier = "over" if shares.min() > floor / 100 else "at least"
                return f"{subject} drove {qualifier} {floor}% of AUM growth in every {label} in {year}"
            return f"{subject} drove AUM growth in every {label} in {year}"

    clauses = []
    markets = table.loc[drivers == "markets", "group"].tolist()
    new_money = table.loc[drivers == "new money", "group"].tolist()
    declined = table.loc[drivers == "declined", "group"].tolist()
    if markets:
        clauses.append(f"markets drove {join_names(markets)} growth")
    if new_money:
        clauses.append(f"{join_names(new_money)} relied more on new money")
    if declined:
        clauses.append(f"{join_names(declined)} lost AUM")
    sentence = clauses[0] if len(clauses) == 1 else ", ".join(clauses[:-1]) + ", while " + clauses[-1]
    return f"In {year}, {sentence}"


def growth_by(segment, year, column):
    """Net flows and market change for each value of column, using that group's own prior year."""
    rows = []
    for group in sorted(segment[column].dropna().unique()):
        split = growth_split(segment[segment[column] == group], year)
        rows.append({"group": group, "Net Flows": split["net_flows"],
                     "Market Change": split["market_change"], "total": split["aum_growth"]})
    table = pd.DataFrame(rows, columns=["group", "Net Flows", "Market Change", "total"])
    return table.dropna(subset=["total"]).sort_values("total").reset_index(drop=True)


def padded_range(table, div):
    """X-axis range that keeps zero and leaves room for total labels beyond the longest bars."""
    positive = (table[["Net Flows", "Market Change"]].clip(lower=0).sum(axis=1)).max() / div
    negative = (table[["Net Flows", "Market Change"]].clip(upper=0).sum(axis=1)).min() / div
    high, low = max(0.0, positive), min(0.0, negative)
    span = (high - low) or 1.0
    # Labels sit right of positive totals and left of negative totals; pad only the sides that need it.
    if (table["total"] >= 0).any():
        high += 0.30 * span
    if (table["total"] < 0).any():
        low -= 0.30 * span
    return [low, high]


def breakdown_chart(table, axis_label, height):
    """Horizontal stacked bars of net flows and market change, with a total-growth marker per group."""
    div, suffix = axis_unit(list(table["Net Flows"]) + list(table["Market Change"]) + list(table["total"]))
    fig = go.Figure()
    for component in ["Market Change", "Net Flows"]:
        fig.add_bar(
            y=table["group"], x=table[component] / div, name=component, orientation="h",
            marker_color=COMPONENT_COLORS[component],
            customdata=[money(v) for v in table[component]],
            hovertemplate="%{y}<br>" + component + ": %{customdata}<extra></extra>",
        )
    fig.add_scatter(
        y=table["group"], x=table["total"] / div, name="Total AUM growth", mode="markers+text",
        marker=dict(symbol="diamond", size=9, color=TOTAL),
        text=[signed_money(v) for v in table["total"]],
        textposition=["middle right" if v >= 0 else "middle left" for v in table["total"]],
        hovertemplate="%{y}<br>Total AUM growth: %{text}<extra></extra>",
        cliponaxis=False,
    )
    fig.update_layout(barmode="relative", bargap=0.35)
    fig.update_xaxes(title="AUM Growth", tickprefix="$", ticksuffix=suffix, range=padded_range(table, div),
                     zeroline=True, zerolinecolor="gray", gridcolor=GRID)
    fig.update_yaxes(title=axis_label)
    return base_layout(fig, height=height)


def monthly_components(segment):
    """Monthly beginning AUM, net flows, market change and ending AUM across all years in segment."""
    ending = segment[segment["clients"] > 0].groupby("month")["ending_aum"].sum()
    flows = segment.groupby("month")["net_flows"].sum()
    table = pd.concat({"Ending AUM": ending, "Net Flows": flows}, axis=1).sort_index()
    table["Net Flows"] = table["Net Flows"].fillna(0.0)
    # Beginning AUM is the previous calendar month's ending balance, only if that month exists.
    months = table.index.to_series()
    previous_is_adjacent = months.shift(1) == months - pd.DateOffset(months=1)
    table["Beginning AUM"] = table["Ending AUM"].shift(1).where(previous_is_adjacent)
    table["Market Change"] = table["Ending AUM"] - table["Beginning AUM"] - table["Net Flows"]
    table = table.reset_index().rename(columns={"index": "Month", "month": "Month"})
    return table[["Month", "Beginning AUM", "Net Flows", "Market Change", "Ending AUM"]]


# ---------------------------------------------------------------------------
# Page
# ---------------------------------------------------------------------------

ctx = st.session_state["wc"]
year = ctx["year"]
segment = ctx["monthly_segment"]      # tier/region filtered, all years (keeps the prior year)

st.title("Growth Overview")
st.caption(ctx["caption"])

if ctx["monthly_year"].empty:
    st.warning(md(ctx["empty_message"]))
    st.stop()

split = growth_split(segment, year)
has_prior = not is_missing(split["ending_aum_ly"])

# --- KPI cards -------------------------------------------------------------
# A horizontal container lays the cards out in one row; height="stretch" makes them match the tallest card.
with st.container(horizontal=True, gap="small"):
    card = dict(border=True, height="stretch", width="stretch")
    st.metric(
        "Ending AUM", money(split["ending_aum"]),
        delta=None if is_missing(split["aum_yoy"]) else f"{pct(split['aum_yoy'], signed=True)} YoY",
        help="Total AUM at the last snapshot month of the selected year. Delta: change vs. prior-year Ending AUM.",
        **card,
    )
    st.metric("Net Flows", money(split["net_flows"]),
              help="Deposits minus withdrawals during the selected year.", **card)
    st.metric("Market Change", money(split["market_change"]),
              help="Ending AUM − prior-year Ending AUM − Net Flows (a residual, not a pure investment return).",
              **card)
    st.metric("Organic Growth Rate", pct(split["organic_growth_rate"]),
              help="Net Flows ÷ prior-year Ending AUM.", **card)

if not has_prior:
    st.info(
        f"No data exists for {year - 1}, so AUM YoY %, Market Change, Organic Growth Rate and the "
        f"growth breakdowns are not available for {year}. Ending AUM, Net Flows and the monthly trend are shown."
    )

# --- Waterfall and monthly trend ---------------------------------------------
left, right = st.columns(2)

with left, st.container(border=True):
    if has_prior:
        st.markdown(f"##### {md(waterfall_title(split, year))}")
        st.caption(f"Bridge from {year - 1} Ending AUM to {year} Ending AUM")
        steps = [
            (f"Ending AUM {year - 1}", "absolute", split["ending_aum_ly"]),
            ("Net Flows", "relative", split["net_flows"]),
            ("Market Change", "relative", split["market_change"]),
            # Plotly computes a 'total' bar from the running sum; its y is ignored, so 0 avoids double counting.
            (f"Ending AUM {year}", "total", 0.0),
        ]
        bar_values = [split["ending_aum_ly"], split["net_flows"], split["market_change"], split["ending_aum"]]
        div, suffix = axis_unit(bar_values)
        labels = [money(split["ending_aum_ly"]), signed_money(split["net_flows"]),
                  signed_money(split["market_change"]), money(split["ending_aum"])]
        fig = go.Figure(go.Waterfall(
            x=[s[0] for s in steps], measure=[s[1] for s in steps], y=[s[2] / div for s in steps],
            text=labels, textposition="outside", customdata=labels,
            hovertemplate="%{x}: %{customdata}<extra></extra>",
            increasing=dict(marker=dict(color=ACCENT)),
            decreasing=dict(marker=dict(color=DECREASE)),
            totals=dict(marker=dict(color=TOTAL)),
            connector=dict(line=dict(color="gray", width=1, dash="dot")),
        ))
        fig.update_yaxes(title="AUM", tickprefix="$", ticksuffix=suffix,
                         rangemode="tozero", gridcolor=GRID)
        fig.update_layout(showlegend=False)
        st.plotly_chart(base_layout(fig), width="stretch")
    else:
        st.markdown("##### AUM growth bridge")
        st.info(f"The growth bridge needs {year - 1} Ending AUM, which is not in the dataset.")

trend = (ctx["monthly_year"][ctx["monthly_year"]["clients"] > 0]
         .groupby("month", as_index=False)["ending_aum"].sum().sort_values("month"))

with right, st.container(border=True):
    first, last = trend.iloc[0], trend.iloc[-1]
    change = last["ending_aum"] - first["ending_aum"]
    if len(trend) == 1:
        title = f"Ending AUM was {money(last['ending_aum'])} in {last['month']:%b %Y}"
    elif change == 0:
        title = f"Ending AUM was flat from {first['month']:%b} to {last['month']:%b %Y}"
    else:
        verb = "rose" if change > 0 else "fell"
        title = (f"Ending AUM {verb} {money(abs(change))} from {first['month']:%b} to {last['month']:%b %Y}, "
                 f"ending at {money(last['ending_aum'])}")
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

# --- Growth by client tier and region ------------------------------------------
breakdowns = [
    ("client_tier", "tier", "Client tier"),
    ("region", "region", "Region"),
]
tables = {col: growth_by(segment, year, col) if has_prior else pd.DataFrame() for col, _, _ in breakdowns}
# Same plot height for both charts, sized for the one with more bars.
breakdown_height = max(260, 90 + 55 * max(len(t) for t in tables.values()))

# Two equal-height cards in one row: height="stretch" matches the taller card.
with st.container(horizontal=True, gap="medium"):
    for column, label, axis_label in breakdowns:
        with st.container(border=True, height="stretch", width="stretch"):
            table = tables[column]
            if table.empty:
                st.markdown(f"##### Growth by {axis_label.lower()}")
                st.info(f"Growth components by {axis_label.lower()} need {year - 1} data, which is not available.")
                continue
            st.markdown(f"##### {md(breakdown_title(table, label, year))}")
            st.caption(f"Net Flows and Market Change by {axis_label.lower()}, sorted by total AUM growth")
            st.plotly_chart(breakdown_chart(table, axis_label, breakdown_height), width="stretch")

# --- Monthly growth components table ------------------------------------------------
components = monthly_components(segment)
components = components[components["Month"].dt.year == year].reset_index(drop=True)

with st.container(border=True):
    st.markdown("##### Monthly growth components")
    st.caption("Beginning AUM is the prior month's Ending AUM (December of the prior year for January). "
               "Market Change = Ending AUM − Beginning AUM − Net Flows.")
    # Display rounds to whole dollars; the underlying values keep full precision.
    money_col = lambda label, help_text: st.column_config.NumberColumn(label, format="$%,.0f", help=help_text)
    st.dataframe(
        components,
        hide_index=True,
        width="stretch",
        height="content",
        column_config={
            "Month": st.column_config.DateColumn("Month", format="MMM YYYY"),
            "Beginning AUM": money_col("Beginning AUM", "Prior month's Ending AUM; blank when that month is not in the data."),
            "Net Flows": money_col("Net Flows", "Deposits minus withdrawals during the month."),
            "Market Change": money_col("Market Change", "Ending − Beginning − Net Flows; blank without a beginning balance."),
            "Ending AUM": money_col("Ending AUM", "Total AUM at the month's snapshot."),
        },
    )

st.caption(
    "Market Change is the part of the AUM change not explained by net new money. It includes investment "
    "performance, fees and other cash effects, and should not be read as a pure investment return."
)
