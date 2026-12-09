"""KPI functions for the HW08 Wildcat Capital Streamlit application.

Every function takes an already-filtered monthly table produced by
wildcat.data.build_monthly() (month x client_tier x advisor_id) and returns
one value. Definitions follow the verified HW06 DAX measure library and the
ICE13 KPI functions.

Measure patterns:
* Balances (AUM, clients) use the last snapshot month only, never a sum across months.
* Flows (fees, net flows) are summed across the selected period.
* Rates are recomputed from summed numerators and denominators and returned
  as decimal proportions (or basis points where named *_bps); undefined
  rates return NaN.

This module does not depend on Streamlit.
"""

import math

import pandas as pd

NAN = float("nan")

# HW06 Alpha Signal thresholds (inclusive): >= +0.02 Outperforming, <= -0.02 Lagging.
ALPHA_THRESHOLD = 0.02


def _safe_div(num, den):
    """Return num / den, or NaN when the denominator is zero or missing."""
    if den is None or pd.isna(den) or den == 0 or pd.isna(num):
        return NAN
    return float(num / den)


def _snapshot_rows(df):
    """Return the rows of df that come from at least one portfolio snapshot."""
    return df[df["clients"] > 0]


def _last_snapshot_rows(df):
    """Return the rows of df in the last month that has portfolio snapshots."""
    snaps = _snapshot_rows(df)
    if snaps.empty:
        return snaps
    return snaps[snaps["month"] == snaps["month"].max()]


def ending_aum(df):
    """Total AUM in the last snapshot month of df (0 if df has no snapshots)."""
    return float(_last_snapshot_rows(df)["ending_aum"].sum())


def ending_clients(df):
    """Number of clients in the last snapshot month of df (0 if df has no snapshots)."""
    return int(_last_snapshot_rows(df)["clients"].sum())


def total_fees(df):
    """Total fee dollars across the selected period."""
    return float(df["fees"].sum())


def net_flows(df):
    """Deposits minus withdrawals across the selected period."""
    return float(df["net_flows"].sum())


def effective_fee_rate_bps(df):
    """Annualized fees per fee-basis dollar in bps: fees x 12 x 10,000 / fee_basis (ICE13)."""
    return _safe_div(df["fees"].sum() * 12 * 10_000, df["fee_basis"].sum())


def fee_yield_bps(df):
    """Annualized fees per snapshot-AUM dollar in bps: fees x 12 x 10,000 / sum of monthly AUM (HW06)."""
    return _safe_div(df["fees"].sum() * 12 * 10_000, df["ending_aum"].sum())


def avg_monthly_aum(df):
    """Sum of monthly AUM divided by the number of distinct snapshot months."""
    snaps = _snapshot_rows(df)
    return _safe_div(snaps["ending_aum"].sum(), snaps["month"].nunique())


def avg_aum_per_client(df):
    """Ending AUM divided by ending clients."""
    return _safe_div(ending_aum(df), ending_clients(df))


def weighted_alpha(df):
    """AUM-weighted active alpha in the last snapshot month, excluding suspect returns."""
    last = _last_snapshot_rows(df)
    return _safe_div(last["alpha_num"].sum(), last["alpha_den"].sum())


def alpha_signal(df):
    """Classify weighted alpha as Outperforming, Lagging or In line (None if alpha is undefined)."""
    alpha = weighted_alpha(df)
    if pd.isna(alpha):
        return None
    if alpha >= ALPHA_THRESHOLD:
        return "Outperforming"
    if alpha <= -ALPHA_THRESHOLD:
        return "Lagging"
    return "In line"


def growth_split(df, year):
    """Split AUM growth for `year` into net flows and market change, using `year - 1` from df as the base.

    df must already be filtered by tier/region but NOT by year, so it still
    holds the prior year. Returns a dict with keys: ending_aum, ending_aum_ly,
    aum_growth, aum_yoy, net_flows, market_change, organic_growth_rate.
    Prior-year-dependent values are NaN when df has no prior-year snapshots.
    """
    current = df[df["year"] == year]
    prior = df[df["year"] == year - 1]

    end_aum = ending_aum(current)
    flows = net_flows(current)
    has_prior = not _snapshot_rows(prior).empty
    end_aum_ly = ending_aum(prior) if has_prior else NAN
    growth = end_aum - end_aum_ly if has_prior else NAN

    return {
        "ending_aum": end_aum,
        "ending_aum_ly": end_aum_ly,
        "aum_growth": growth,
        "aum_yoy": _safe_div(growth, end_aum_ly),
        "net_flows": flows,
        "market_change": growth - flows if has_prior else NAN,
        "organic_growth_rate": _safe_div(flows, end_aum_ly),
    }


def money(x):
    """Format dollars as $12.73B, $48.7M, $512K or $950, with '-' before '$' and N/A for missing."""
    if x is None or pd.isna(x):
        return "N/A"
    x = float(x)
    if math.isinf(x):
        return "N/A"
    sign = "-" if x < 0 else ""
    x = abs(x)
    # Thresholds sit just below each unit so rounding never shows e.g. "$1000.0M".
    if x >= 999.95e6:
        text = f"${x / 1e9:.2f}B"
    elif x >= 999.5e3:
        text = f"${x / 1e6:.1f}M"
    elif x >= 999.5:
        text = f"${x / 1e3:.0f}K"
    else:
        text = f"${x:,.0f}"
    if text == "$0":
        sign = ""
    return sign + text
