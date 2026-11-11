
from pathlib import Path
import pandas as pd

# Locate the cleaned Wildcat Capital files
root = Path(__file__).resolve().parents[2]
data = root / "hw04" / "data" / "clean"

fees = pd.read_csv(data / "fact_fees.csv")
snapshots = pd.read_csv(data / "fact_portfolio_snapshot.csv")

# Identify the date columns
print("Fee columns:", fees.columns.tolist())
print("Snapshot columns:", snapshots.columns.tolist())

# Identify the AUM values used by each calculation
print("\nTotal fee AUM basis:", fees["aum_basis"].sum())
print("Total snapshot AUM:", snapshots["aum"].sum())

# Inspect the data limitations
print("\nFee rows:", len(fees))
print("Snapshot rows:", len(snapshots))
print("Fee clients:", fees["client_id"].nunique())
print("Snapshot clients:", snapshots["client_id"].nunique())

# Compare 2024 fees and portfolio snapshots
fees["fee_date"] = pd.to_datetime(fees["fee_date"])
snapshots["snapshot_date"] = pd.to_datetime(snapshots["snapshot_date"])

fees_2024 = fees[fees["fee_date"].dt.year == 2024]
snapshots_2024 = snapshots[snapshots["snapshot_date"].dt.year == 2024]

fee_total = fees_2024["amount"].sum()
fee_aum = fees_2024["aum_basis"].sum()
snapshot_aum = snapshots_2024["aum"].sum()

ice9_rate = fee_total * 12 * 10000 / fee_aum
hw6_rate = fee_total * 12 * 10000 / snapshot_aum

print("\n--- 2024 COMPARISON ---")
print(f"Total fees: ${fee_total:,.2f}")
print(f"Fee AUM basis: ${fee_aum:,.2f}")
print(f"Snapshot AUM: ${snapshot_aum:,.2f}")
print(f"ICE9 Effective Fee Rate: {ice9_rate:.2f} bps")
print(f"HW6 Fee Yield: {hw6_rate:.2f} bps")
print(f"Difference: {ice9_rate - hw6_rate:.2f} bps")
print(f"Fee rows: {len(fees_2024):,}")
print(f"Snapshot rows: {len(snapshots_2024):,}")

# Match 2024 snapshots to fee records by client and month

fees_2024 = fees_2024.copy()
snapshots_2024 = snapshots_2024.copy()

fees_2024["month"] = fees_2024["fee_date"].dt.to_period("M")
snapshots_2024["month"] = snapshots_2024["snapshot_date"].dt.to_period("M")

# Unique client-month combinations with fee records
fee_months = fees_2024[
    ["client_id", "month"]
].drop_duplicates()

# Check which snapshots have matching fee records
comparison = snapshots_2024.merge(
    fee_months,
    on=["client_id", "month"],
    how="left",
    indicator=True
)

unmatched = comparison[
    comparison["_merge"] == "left_only"
]

matched = comparison[
    comparison["_merge"] == "both"
]

print("\n--- CLIENT-MONTH COVERAGE CHECK ---")
print(f"Matched snapshot rows: {len(matched):,}")
print(f"Unmatched snapshot rows: {len(unmatched):,}")
print(f"Unmatched snapshot AUM: ${unmatched['aum'].sum():,.2f}")
print(f"Matched snapshot AUM: ${matched['aum'].sum():,.2f}")
print(f"Unmatched clients: {unmatched['client_id'].nunique():,}")

# PART C QUESTION C: AUM-WEIGHTED ALPHA

# Use the latest portfolio snapshot date
latest_date = snapshots["snapshot_date"].max()

latest = snapshots[
    snapshots["snapshot_date"] == latest_date
].copy()

# Exclude suspect returns
valid = latest[
    latest["is_return_suspect"] == 0
].copy()

# Existing measure: AUM-weighted alpha, excluding suspects
weighted_alpha = (
    (valid["aum"] * valid["active_alpha_ytd"]).sum()
    / valid["aum"].sum()
)

# Alternative 1: simple mean on the same valid rows
simple_alpha = valid["active_alpha_ytd"].mean()

# Alternative 2: weighted alpha including suspect returns
weighted_with_suspects = (
    (latest["aum"] * latest["active_alpha_ytd"]).sum()
    / latest["aum"].sum()
)

print("\n--- PART C QUESTION C: ALPHA COMPARISON ---")
print(f"Latest snapshot date: {latest_date.date()}")
print(f"Total snapshot rows: {len(latest):,}")
print(f"Valid snapshot rows: {len(valid):,}")
print(f"Suspect snapshot rows: {len(latest) - len(valid):,}")
print(f"AUM-Weighted Alpha (valid only): {weighted_alpha:.2%}")
print(f"Simple Mean Alpha (valid only): {simple_alpha:.2%}")
print(f"Weighted Alpha (including suspects): {weighted_with_suspects:.2%}")
