"""Wildcat Capital Streamlit application: entry point.

Run from the hw08 folder:  streamlit run streamlit_app.py

This file owns everything the pages share:
* page configuration and navigation
* cached data loading (one build of the tables per server process)
* the shared sidebar filters (Year, Client Tier, Region)
* the filtered data and filter caption, published to st.session_state["wc"]

Pages read st.session_state["wc"]; they never load CSVs or build filters.
"""

import streamlit as st

from wildcat.data import build_monthly, client_snapshots, load_tables

ALL = "All"
DEFAULT_YEAR = 2024

# Stable widget keys: keep selections when the user changes page.
YEAR_KEY = "filter_year"
TIER_KEY = "filter_tier"
REGION_KEY = "filter_region"

# Session-state key under which the shared page context is published.
CONTEXT_KEY = "wc"

st.set_page_config(
    page_title="Wildcat Capital | Growth Analytics",
    page_icon=":material/account_balance:",
    layout="wide",
)


@st.cache_data(show_spinner="Loading Wildcat Capital data...")
def load_data():
    """Load the CSVs once and return the monthly table and client snapshot table."""
    tables = load_tables()
    return build_monthly(tables), client_snapshots(tables)


def filter_segment(df, tier, region):
    """Keep rows matching the selected client tier and region ('All' keeps every value)."""
    mask = df["client_tier"].notna()
    if tier != ALL:
        mask &= df["client_tier"] == tier
    if region != ALL:
        mask &= df["region"] == region
    return df[mask]


def render_filters(monthly):
    """Draw the shared sidebar filters, with options taken from the data, and return the selections."""
    years = sorted(monthly["year"].unique().tolist())
    tiers = [ALL] + sorted(monthly["client_tier"].dropna().unique().tolist())
    regions = [ALL] + sorted(monthly["region"].dropna().unique().tolist())

    # Defaults are set once per session; afterwards the widget keys hold the user's choice.
    st.session_state.setdefault(YEAR_KEY, DEFAULT_YEAR if DEFAULT_YEAR in years else years[-1])
    st.session_state.setdefault(TIER_KEY, ALL)
    st.session_state.setdefault(REGION_KEY, ALL)

    with st.sidebar:
        st.header("Filters")
        year = st.selectbox("Year", years, key=YEAR_KEY)
        tier = st.selectbox("Client Tier", tiers, key=TIER_KEY)
        region = st.selectbox("Region", regions, key=REGION_KEY)
        st.caption("Filters apply to every page.")
    return year, tier, region


monthly, clients = load_data()
year, tier, region = render_filters(monthly)

monthly_segment = filter_segment(monthly, tier, region)
clients_segment = filter_segment(clients, tier, region)

st.session_state[CONTEXT_KEY] = {
    "year": year,
    "tier": tier,
    "region": region,
    "caption": f"Year: {year}  ·  Client Tier: {tier}  ·  Region: {region}",
    # Tier/region filtered, all years: pass to metrics.growth_split(df, year).
    "monthly_segment": monthly_segment,
    # Tier/region filtered and restricted to the selected year.
    "monthly_year": monthly_segment[monthly_segment["year"] == year],
    # Whole firm for the selected year, ignoring tier/region (firm-wide benchmarks such as fee rate).
    "monthly_firm_year": monthly[monthly["year"] == year],
    "clients_segment": clients_segment,
    # Every risk profile in the complete client data, so page filters keep a stable option list.
    "risk_profiles": sorted(clients["risk_profile"].dropna().unique().tolist()),
    "clients_year": clients_segment[clients_segment["year"] == year],
    "empty_message": (
        f"No data is available for Year {year}, Client Tier {tier}, Region {region}. "
        "Change the sidebar filters to continue."
    ),
}

pages = [
    st.Page("app_pages/growth_overview.py", title="Growth Overview",
            icon=":material/trending_up:", default=True),
    st.Page("app_pages/advisor_explorer.py", title="Advisor Explorer", icon=":material/group:"),
    st.Page("app_pages/client_explorer.py", title="Client Explorer", icon=":material/person_search:"),
    st.Page("app_pages/about.py", title="About", icon=":material/info:"),
]
st.navigation(pages).run()
