"""Data layer for the HW08 Wildcat Capital Streamlit application.

Adapted from the ICE13 wildcat_data.py module. Loads the six Wildcat CSV
files and builds:

* a monthly table (month x client_tier x advisor_id) for KPI calculations
* a client snapshot table (client x month) for client-level exploration

This module does not depend on Streamlit; caching is added in the app
entry point.
"""

from pathlib import Path

import pandas as pd

# hw08/data/wildcat, resolved from this file's location (hw08/wildcat/data.py).
DATA_DIR = Path(__file__).resolve().parent.parent / "data" / "wildcat"

# The six files used by the app, and which columns in each are dates.
TABLE_DATE_COLUMNS = {
    "dim_advisor": [],
    "dim_client": ["client_since"],
    "dim_benchmark": [],
    "fact_portfolio_snapshot": ["snapshot_date"],
    "fact_fees": ["fee_date"],
    "fact_transactions": ["txn_date"],
}

KEYS = ["month", "client_tier", "advisor_id"]

# Only these transaction types count toward net flows.
FLOW_TYPES = ["Deposit", "Withdrawal"]


def load_tables():
    """Read the six Wildcat CSV files into a dict keyed by file name without '.csv'."""
    tables = {}
    for name, date_cols in TABLE_DATE_COLUMNS.items():
        tables[name] = pd.read_csv(DATA_DIR / f"{name}.csv", parse_dates=date_cols)

    # Full advisor name, e.g. "Danielle Johnson".
    advisors = tables["dim_advisor"]
    advisors["advisor"] = advisors["first_name"] + " " + advisors["last_name"]

    return tables


def build_monthly(tables):
    """Return one row per month x client_tier x advisor_id with AUM, fee, flow and alpha sums.

    Columns: month, year, client_tier, advisor_id, advisor, region,
    ending_aum, clients, fees, fee_basis, net_flows, alpha_num, alpha_den.

    Business rules:
    * AUM is a balance: summed across clients within one month, never across months.
    * advisor_id comes from each fact table (the HW07 relationship), and region
      is looked up from dim_advisor using that fact advisor_id.
    * Net flows are deposits minus withdrawals only.
    * alpha_num / alpha_den support AUM-weighted alpha and exclude suspect returns.
    """
    client_tier = tables["dim_client"][["client_id", "client_tier"]]

    # a. Snapshots -> ending AUM, number of clients and alpha weights per group.
    snap = tables["fact_portfolio_snapshot"].merge(client_tier, on="client_id", how="left")
    snap["month"] = snap["snapshot_date"]
    reliable = snap["is_return_suspect"] == 0
    snap["alpha_num"] = (snap["aum"] * snap["active_alpha_ytd"]).where(reliable, 0.0)
    snap["alpha_den"] = snap["aum"].where(reliable, 0.0)
    snap_monthly = snap.groupby(KEYS, as_index=False).agg(
        ending_aum=("aum", "sum"),
        clients=("client_id", "nunique"),
        alpha_num=("alpha_num", "sum"),
        alpha_den=("alpha_den", "sum"),
    )

    # b. Fees -> total fees and the AUM they were charged on.
    fees = tables["fact_fees"].merge(client_tier, on="client_id", how="left")
    fees["month"] = fees["fee_date"]
    fee_monthly = fees.groupby(KEYS, as_index=False).agg(
        fees=("amount", "sum"),
        fee_basis=("aum_basis", "sum"),
    )

    # c. Transactions -> net flows (deposits minus withdrawals).
    txn = tables["fact_transactions"]
    txn = txn[txn["txn_type"].isin(FLOW_TYPES)].copy()
    txn = txn.merge(client_tier, on="client_id", how="left")
    # First day of the month, same date type as snapshot_date and fee_date.
    txn["month"] = txn["txn_date"].dt.to_period("M").dt.to_timestamp()
    txn["signed_amount"] = txn["amount"].where(txn["txn_type"] == "Deposit", -txn["amount"])
    flow_monthly = txn.groupby(KEYS, as_index=False).agg(
        net_flows=("signed_amount", "sum"),
    )

    # d. Combine a, b and c; keep every row that appears in any of them.
    monthly = (
        snap_monthly
        .merge(fee_monthly, on=KEYS, how="outer")
        .merge(flow_monthly, on=KEYS, how="outer")
    )
    number_cols = [
        "ending_aum", "clients", "fees", "fee_basis", "net_flows", "alpha_num", "alpha_den",
    ]
    monthly[number_cols] = monthly[number_cols].fillna(0)
    monthly["clients"] = monthly["clients"].astype(int)

    advisors = tables["dim_advisor"][["advisor_id", "advisor", "region"]]
    monthly = monthly.merge(advisors, on="advisor_id", how="left")
    monthly["year"] = monthly["month"].dt.year

    columns = [
        "month", "year", "client_tier", "advisor_id", "advisor", "region",
        "ending_aum", "clients", "fees", "fee_basis", "net_flows",
        "alpha_num", "alpha_den",
    ]
    return monthly[columns].sort_values(KEYS).reset_index(drop=True)


def client_snapshots(tables):
    """Return one row per client x month with client, advisor, benchmark and return detail.

    advisor_id is the snapshot (fact) advisor_id, and region comes from
    dim_advisor via that id, matching the HW07 relationship.
    """
    snap = tables["fact_portfolio_snapshot"][[
        "client_id", "advisor_id", "benchmark_id", "snapshot_date", "aum",
        "return_ytd", "benchmark_return_ytd", "active_alpha_ytd", "cash_pct",
        "account_type", "is_return_suspect",
    ]].rename(columns={"snapshot_date": "month"})

    clients = tables["dim_client"][["client_id", "first_name", "last_name", "client_tier", "risk_profile"]].copy()
    clients["client_name"] = clients["first_name"] + " " + clients["last_name"]
    clients = clients[["client_id", "client_name", "client_tier", "risk_profile"]]

    advisors = tables["dim_advisor"][["advisor_id", "advisor", "region"]]
    benchmarks = tables["dim_benchmark"][["benchmark_id", "name"]].rename(columns={"name": "benchmark"})

    df = (
        snap
        .merge(clients, on="client_id", how="left")
        .merge(advisors, on="advisor_id", how="left")
        .merge(benchmarks, on="benchmark_id", how="left")
    )
    df["year"] = df["month"].dt.year

    columns = [
        "month", "year", "client_id", "client_name", "client_tier", "risk_profile",
        "advisor_id", "advisor", "region", "benchmark_id", "benchmark", "account_type",
        "aum", "cash_pct", "return_ytd", "benchmark_return_ytd", "active_alpha_ytd",
        "is_return_suspect",
    ]
    return df[columns].sort_values(["client_id", "month"]).reset_index(drop=True)
