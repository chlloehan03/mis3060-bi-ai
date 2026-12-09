"""Part D tests for the Wildcat Capital metrics layer (wildcat/metrics.py).

The tests call the data and metrics modules directly (no Streamlit). Expected values were verified
independently in earlier assignments and are stored here, so the tests never read HW06/HW07 files.

Sources (line numbers count the CSV header as line 1):
    HW06-R  hw06/reports/measure_reconciliation.csv - Power BI DAX vs. independent pandas, all rows match = TRUE
    HW06-Y  hw06/reports/powerbi_year_final.csv     - Power BI year-table export
    HW06-A  hw06/reports/alpha_edge_tests.csv       - suspect-return exclusion edge tests (test T1)
    HW07-R  hw07/reports/kpi_reconciliation.csv     - HW07 report vs. independent pandas, all rows match = TRUE

Tolerances: dollar amounts to the cent (abs 0.01), rates and proportions rel 1e-9, basis points abs 1e-6.
"""

import math

import pandas as pd
import pytest

from wildcat.data import build_monthly, load_tables
from wildcat.metrics import (
    alpha_signal,
    avg_aum_per_client,
    avg_monthly_aum,
    effective_fee_rate_bps,
    ending_aum,
    ending_clients,
    fee_yield_bps,
    growth_split,
    money,
    net_flows,
    total_fees,
    weighted_alpha,
)

CENT = 0.01
RATE_REL = 1e-9
BPS_ABS = 1e-6

# --- Verified expected values ------------------------------------------------------------------
# 2024, all tiers and regions
ENDING_AUM_2024 = 12_729_572_078.86          # HW06-R line 62 (Ending AUM, Year=2024); HW07-R line 2
ENDING_AUM_LY_2024 = 10_644_971_737.00       # HW06-R line 63 (Ending AUM LY, Year=2024); HW07-R line 3
AUM_YOY_2024 = 0.19582957976434134           # HW06-R line 64 (AUM YoY %, Year=2024); HW07-R line 4
AUM_GROWTH_2024 = 2_084_600_341.86           # HW07-R line 5 (AUM Growth, Year=2024)
NET_FLOWS_2024 = 77_513_055.26               # HW06-R line 71 (Net Flows, Year=2024); HW07-R line 6
MARKET_CHANGE_2024 = 2_007_087_286.60        # HW07-R line 7 (Market Change, Year=2024)
ORGANIC_2024 = 0.007281659094554338          # HW06-R line 67 (Organic Growth Rate, Year=2024); HW07-R line 8
TOTAL_FEES_2024 = 48_714_005.93              # HW06-R line 70 (Total Fees, Year=2024)
# Power BI export column "Effective Fee Rate (bps)", year 2024. This column was exported by Power BI but was not
# one of the 113 reconciled HW06 measure rows; it matches the ICE13 formula fees x 12 x 10,000 / fee basis.
EFFECTIVE_FEE_RATE_2024 = 45.53231990736434  # HW06-Y line 6
NAIVE_AUM_SUM_2024 = 135_459_843_783.73      # HW06-R line 72 (AUM (naive SUM), Year=2024)
AVG_MONTHLY_AUM_2024 = 11_288_320_315.31     # HW06-R line 65 (Avg Monthly AUM, Year=2024)
ENDING_CLIENTS_TOTAL = 2325                  # HW06-R line 3 (Ending Clients, Total = Dec 2024)

# 2024 suspect-return exclusion (December 2024 snapshot)
ALPHA_2024_EXCL_SUSPECT = 0.01447994680056427   # HW06-A line 5; HW06-R line 68; HW07-R line 9
ALPHA_2024_INCL_SUSPECT = 0.01667843242874973   # HW06-A line 6 (test-only variant, must NOT be returned)
ALPHA_RETAIL_EXCL_SUSPECT = 0.024041008923824755  # HW06-A line 23; HW06-R line 92; HW07-R line 16
ALPHA_RETAIL_INCL_SUSPECT = 0.07622404106069809   # HW06-A line 24 (test-only variant, must NOT be returned)

# 2024 Retail tier
RETAIL_ENDING_AUM = 533_452_497.89           # HW06-R line 86; HW07-R line 12
RETAIL_ENDING_AUM_LY = 447_795_648.67        # HW06-R line 88
RETAIL_AUM_YOY = 0.19128557741552377         # HW06-R line 89
RETAIL_ENDING_CLIENTS = 1394                 # HW06-R line 95; HW07-R line 13
RETAIL_AVG_AUM_PER_CLIENT = 382_677.54511477763  # HW06-R line 87; HW07-R line 14
RETAIL_FEE_YIELD = 82.81053646543552         # HW06-R line 90; HW07-R line 15
RETAIL_ORGANIC = 0.09867011379237657         # HW06-R line 91
RETAIL_TOTAL_FEES = 3_914_853.20             # HW06-R line 96
RETAIL_NET_FLOWS = 44_184_047.61             # HW06-R line 97; HW07-R line 10
RETAIL_MARKET_CHANGE = 41_472_801.61         # HW07-R line 11

# 2020, first year in the data (no 2019 observations)
ENDING_AUM_2020 = 8_130_190_789.37           # HW06-R line 18 (Ending AUM, Year=2020)
NET_FLOWS_2020 = 46_436_725.00               # HW06-R line 27 (Net Flows, Year=2020)
# HW06-R lines 19, 20 and 23: Ending AUM LY, AUM YoY % and Organic Growth Rate are blank for 2020.


# --- Shared fixture ---------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def monthly():
    """Load the six CSVs once and build the month x client_tier x advisor_id table for all tests."""
    return build_monthly(load_tables())


@pytest.fixture(scope="module")
def year_2024(monthly):
    """2024 rows, all tiers and regions."""
    return monthly[monthly["year"] == 2024]


@pytest.fixture(scope="module")
def retail(monthly):
    """Retail rows for every year (growth_split needs the prior year)."""
    return monthly[monthly["client_tier"] == "Retail"]


# --- 2024 firm-wide ----------------------------------------------------------------------------------
def test_ending_aum_2024(year_2024):
    assert ending_aum(year_2024) == pytest.approx(ENDING_AUM_2024, abs=CENT)
    assert ending_clients(year_2024) == ENDING_CLIENTS_TOTAL


def test_total_fees_2024(year_2024):
    assert total_fees(year_2024) == pytest.approx(TOTAL_FEES_2024, abs=CENT)


def test_net_flows_2024(year_2024):
    assert net_flows(year_2024) == pytest.approx(NET_FLOWS_2024, abs=CENT)


def test_effective_fee_rate_2024(year_2024):
    assert effective_fee_rate_bps(year_2024) == pytest.approx(EFFECTIVE_FEE_RATE_2024, abs=BPS_ABS)


def test_growth_split_2024(monthly):
    split = growth_split(monthly, 2024)
    assert split["ending_aum"] == pytest.approx(ENDING_AUM_2024, abs=CENT)
    assert split["ending_aum_ly"] == pytest.approx(ENDING_AUM_LY_2024, abs=CENT)
    assert split["aum_growth"] == pytest.approx(AUM_GROWTH_2024, abs=CENT)
    assert split["aum_yoy"] == pytest.approx(AUM_YOY_2024, rel=RATE_REL)
    assert split["net_flows"] == pytest.approx(NET_FLOWS_2024, abs=CENT)
    assert split["market_change"] == pytest.approx(MARKET_CHANGE_2024, abs=CENT)
    assert split["organic_growth_rate"] == pytest.approx(ORGANIC_2024, rel=RATE_REL)


# --- 2024 Retail ---------------------------------------------------------------------------------------
def test_retail_segment_2024(retail):
    retail_2024 = retail[retail["year"] == 2024]
    assert ending_aum(retail_2024) == pytest.approx(RETAIL_ENDING_AUM, abs=CENT)
    assert ending_clients(retail_2024) == RETAIL_ENDING_CLIENTS
    assert avg_aum_per_client(retail_2024) == pytest.approx(RETAIL_AVG_AUM_PER_CLIENT, abs=CENT)
    assert total_fees(retail_2024) == pytest.approx(RETAIL_TOTAL_FEES, abs=CENT)
    assert fee_yield_bps(retail_2024) == pytest.approx(RETAIL_FEE_YIELD, abs=BPS_ABS)
    assert weighted_alpha(retail_2024) == pytest.approx(ALPHA_RETAIL_EXCL_SUSPECT, rel=RATE_REL)
    assert alpha_signal(retail_2024) == "Outperforming"


def test_retail_growth_split_2024(retail):
    split = growth_split(retail, 2024)
    assert split["ending_aum_ly"] == pytest.approx(RETAIL_ENDING_AUM_LY, abs=CENT)
    assert split["aum_yoy"] == pytest.approx(RETAIL_AUM_YOY, rel=RATE_REL)
    assert split["net_flows"] == pytest.approx(RETAIL_NET_FLOWS, abs=CENT)
    assert split["market_change"] == pytest.approx(RETAIL_MARKET_CHANGE, abs=CENT)
    assert split["organic_growth_rate"] == pytest.approx(RETAIL_ORGANIC, rel=RATE_REL)


# --- Trap: AUM is a balance ------------------------------------------------------------------------------
def test_ending_aum_is_not_sum_of_monthly_aum(year_2024):
    naive_sum = year_2024["ending_aum"].sum()
    # The trap is real: adding twelve monthly balances gives the HW06 "AUM (naive SUM)" value...
    assert naive_sum == pytest.approx(NAIVE_AUM_SUM_2024, abs=CENT)
    # ...but Ending AUM must be the December balance, more than ten times smaller.
    assert ending_aum(year_2024) == pytest.approx(ENDING_AUM_2024, abs=CENT)
    assert ending_aum(year_2024) < naive_sum / 10
    # The correct way to average balances divides the same sum by the number of snapshot months.
    assert avg_monthly_aum(year_2024) == pytest.approx(AVG_MONTHLY_AUM_2024, abs=CENT)


# --- First year ------------------------------------------------------------------------------------------
def test_first_year_2020_prior_year_metrics_are_nan(monthly):
    split = growth_split(monthly, 2020)
    for key in ["ending_aum_ly", "aum_growth", "aum_yoy", "market_change", "organic_growth_rate"]:
        assert math.isnan(split[key]), f"{key} should be NaN for 2020 (no 2019 data), got {split[key]}"
    # Values that do not depend on the prior year stay available.
    assert split["ending_aum"] == pytest.approx(ENDING_AUM_2020, abs=CENT)
    assert split["net_flows"] == pytest.approx(NET_FLOWS_2020, abs=CENT)


# --- Suspect returns -----------------------------------------------------------------------------------------
def test_weighted_alpha_excludes_suspect_returns(year_2024, retail):
    firm = weighted_alpha(year_2024)
    assert firm == pytest.approx(ALPHA_2024_EXCL_SUSPECT, rel=RATE_REL)
    assert firm != pytest.approx(ALPHA_2024_INCL_SUSPECT, rel=1e-6)
    assert alpha_signal(year_2024) == "In line"

    # All 148 suspect rows on the December 2024 snapshot are Retail, where exclusion matters most.
    retail_alpha = weighted_alpha(retail[retail["year"] == 2024])
    assert retail_alpha == pytest.approx(ALPHA_RETAIL_EXCL_SUSPECT, rel=RATE_REL)
    assert retail_alpha != pytest.approx(ALPHA_RETAIL_INCL_SUSPECT, rel=1e-6)


# --- Formatting ------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("value, expected", [
    (-77_513_055.26, "-$77.5M"),
    (-12_729_572_078.86, "-$12.73B"),
    (-512_345, "-$512K"),
    (-950.4, "-$950"),
    (12_729_572_078.86, "$12.73B"),
])
def test_money_formats_negative_values_with_sign_before_dollar(value, expected):
    assert money(value) == expected


@pytest.mark.parametrize("value", [float("nan"), None, pd.NA])
def test_money_formats_missing_values_as_na(value):
    assert money(value) == "N/A"
