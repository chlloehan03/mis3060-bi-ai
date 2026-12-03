"""
HW07 - Part A.5: Growth extract for prototyping (Wildcat Capital)
Builds data/growth_extract.csv from the HW04 clean source CSVs with pandas.
It does NOT read anything exported from Power BI.

STATUS: Drafted in Claude Desktop; reviewed and corrected by Claude Code.

Inputs (repository-relative, the same clean files the HW06 script reads,
plus dim_advisor for region, joined on each fact row's advisor_id):
    hw04/data/clean/dim_date.csv
    hw04/data/clean/dim_client.csv
    hw04/data/clean/dim_advisor.csv
    hw04/data/clean/fact_portfolio_snapshot.csv
    hw04/data/clean/fact_transactions.csv

Output:
    hw07/data/growth_extract.csv
        year, client_tier, region, ending_aum, ending_aum_ly, net_flows, market_change

Run from anywhere:
    python hw07/scripts/00_make_extract.py

------------------------------------------------------------------------------
GRAIN AND DEFINITIONS
------------------------------------------------------------------------------
Grain: one row per year x client_tier x region (5 x 3 x 5 = 75 rows). The full
grid is built from the dimensions, so a combination with no data is still a row
(with blank values), never silently dropped.

Relationships follow the ACTIVE relationships in the HW07 Power BI model
(hw07/dashboard), verified manually in Manage Relationships:
    region: fact_portfolio_snapshot[advisor_id] -> dim_advisor[advisor_id]
            fact_transactions[advisor_id]       -> dim_advisor[advisor_id]
            (fact_fees[advisor_id] -> dim_advisor is also active; fees are not
            used in this extract)
    tier:   fact[client_id] -> dim_client[client_id], as in HW06
The HW07 model has NO relationship between dim_client and dim_advisor, so a
region slicer reaches each fact row only through that row's own advisor_id.
(This differs from the HW05 model, where dim_client -> dim_advisor was active
and the fact -> dim_advisor links were inactive.)

Advisor consistency diagnostic: the script reports how many fact rows carry an
advisor_id different from dim_client[advisor_id] (the client's assigned
advisor, a column only - not a relationship in HW07). A WARN would mean region
totals by fact advisor differ from totals by the client's assigned advisor.

ending_aum     BALANCE. SUM(aum) of the snapshot rows dated December of the
               year. Snapshots are monthly and dated the 1st (README_clean.md),
               so the December snapshot is YYYY-12-01 - the same date Power BI's
               [Ending AUM] picks as the last snapshot date of a year.
ending_aum_ly  BALANCE. The same segment's ending_aum for year - 1. Blank for the
               first year in the data (there is no earlier December snapshot).
net_flows      FLOW. SUM(amount | Deposit) - SUM(amount | Withdrawal) for
               transactions dated in the calendar year - the HW06 Net Flows
               definition. Buy / Sell / Dividend / Advisory Fee are ignored.
market_change  FLOW-LIKE DIFFERENCE. ending_aum - ending_aum_ly - net_flows.
               Blank whenever ending_aum_ly is blank (first year).

BLANK handling follows HW06: blanks stay blank (written as an empty cell) and
are never turned into 0. As in DAX subtraction, a blank net_flows counts as 0
inside market_change, but net_flows itself stays blank.
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# Paths (relative to the repository root, so the script works on any machine)
# ---------------------------------------------------------------------------
REPO_ROOT = Path(__file__).resolve().parents[2]          # .../mis3060-bi-ai
CLEAN_DIR = REPO_ROOT / "hw04" / "data" / "clean"
OUT_DIR = REPO_ROOT / "hw07" / "data"
OUTPUT_PATH = OUT_DIR / "growth_extract.csv"
FAILED_PATH = OUT_DIR / "growth_extract.FAILED.csv"   # written only when a check fails

EXPECTED_ROWS = 75
DECEMBER = 12
FLOW_TYPES = ("Deposit", "Withdrawal")
KEY = ["year", "client_tier", "region"]
CURRENCY_TOL = 0.01          # dollars, same as HW06

failures: list[str] = []


def check(ok: bool, message: str) -> None:
    """Record a validation result. Every failure is listed; nothing is fixed."""
    print(f"  [{'PASS' if ok else 'FAIL'}] {message}")
    if not ok:
        failures.append(message)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def sum_or_blank(values: pd.Series) -> float:
    """SUM() with DAX semantics: blank (NaN) when there is nothing to add."""
    return values.sum(min_count=1)


# ---------------------------------------------------------------------------
# Load
# ---------------------------------------------------------------------------
def load() -> dict:
    files = {
        "dim_date": CLEAN_DIR / "dim_date.csv",
        "dim_client": CLEAN_DIR / "dim_client.csv",
        "dim_advisor": CLEAN_DIR / "dim_advisor.csv",
        "snap": CLEAN_DIR / "fact_portfolio_snapshot.csv",
        "txns": CLEAN_DIR / "fact_transactions.csv",
    }
    for path in files.values():
        if not path.exists():
            sys.exit(f"ERROR: required input not found: {path}")
        print(f"  {path.relative_to(REPO_ROOT)}  sha256={sha256(path)}")

    dim_date = pd.read_csv(files["dim_date"], usecols=["date", "year", "month"],
                           parse_dates=["date"])
    dim_client = pd.read_csv(files["dim_client"],
                             usecols=["client_id", "client_tier", "advisor_id"],
                             dtype={"client_tier": "string"})
    dim_advisor = pd.read_csv(files["dim_advisor"], usecols=["advisor_id", "region"],
                              dtype={"region": "string"})
    snap = pd.read_csv(files["snap"],
                       usecols=["snapshot_id", "client_id", "advisor_id",
                                "snapshot_date", "aum"],
                       parse_dates=["snapshot_date"])
    txns = pd.read_csv(files["txns"],
                       usecols=["txn_id", "client_id", "advisor_id", "txn_date",
                                "txn_type", "amount"],
                       parse_dates=["txn_date"], dtype={"txn_type": "string"})
    return {"dim_date": dim_date, "dim_client": dim_client,
            "dim_advisor": dim_advisor, "snap": snap, "txns": txns}


# ---------------------------------------------------------------------------
# Source validation (keys, relationships, blanks) - before any aggregation
# ---------------------------------------------------------------------------
def validate_sources(d: dict) -> None:
    print("\nSource checks:")
    dim_date, dim_client, dim_advisor = d["dim_date"], d["dim_client"], d["dim_advisor"]
    snap, txns = d["snap"], d["txns"]

    # Dimension keys must be unique, or a merge would multiply fact rows.
    check(dim_date["date"].is_unique, "dim_date[date] is unique")
    check(dim_client["client_id"].is_unique, "dim_client[client_id] is unique")
    check(dim_advisor["advisor_id"].is_unique, "dim_advisor[advisor_id] is unique")

    # Fact grain: one snapshot per client per date; one row per transaction id.
    check(snap["snapshot_id"].is_unique, "fact_portfolio_snapshot[snapshot_id] is unique")
    n_dup = snap.duplicated(["client_id", "snapshot_date"]).sum()
    check(n_dup == 0, f"one snapshot per client per date ({n_dup:,} duplicates)")
    check(txns["txn_id"].is_unique, "fact_transactions[txn_id] is unique")

    # Relationship integrity (unmatched keys would fall out of the 75-row grid).
    for name, df in (("snapshot", snap), ("transactions", txns)):
        bad_adv = (~df["advisor_id"].isin(dim_advisor["advisor_id"])).sum()
        check(bad_adv == 0, f"{name}: every advisor_id found in dim_advisor ({bad_adv:,} unmatched)")
        bad_cli = (~df["client_id"].isin(dim_client["client_id"])).sum()
        check(bad_cli == 0, f"{name}: every client_id found in dim_client ({bad_cli:,} unmatched)")

    # Blank attributes on the dimensions used for the grid.
    n = dim_client["client_tier"].isna().sum()
    check(n == 0, f"dim_client[client_tier] has no blanks ({n:,})")
    n = dim_advisor["region"].isna().sum()
    check(n == 0, f"dim_advisor[region] has no blanks ({n:,})")

    # Blank measures / dates.
    n = snap["aum"].isna().sum()
    check(n == 0, f"snapshot aum has no blanks ({n:,}; would be skipped by SUM, not zero-filled)")
    n = snap["snapshot_date"].isna().sum()
    check(n == 0, f"snapshot_date has no blanks ({n:,})")
    flows = txns[txns["txn_type"].isin(FLOW_TYPES)]
    n = flows["amount"].isna().sum()
    check(n == 0, f"Deposit/Withdrawal amount has no blanks ({n:,})")
    n = flows["txn_date"].isna().sum()
    check(n == 0, f"Deposit/Withdrawal txn_date has no blanks ({n:,})")
    n = (flows["amount"] < 0).sum()
    check(n == 0, f"Deposit/Withdrawal amounts are all positive ({n:,} negative; "
                  "sign comes from txn_type)")

    # Dates must fall inside dim_date, or a Power BI year slice would not see them.
    for name, df, col in (("snapshot", snap, "snapshot_date"), ("flows", flows, "txn_date")):
        n = (~df[col].isin(dim_date["date"]) & df[col].notna()).sum()
        check(n == 0, f"{name}: every {col} exists in dim_date ({n:,} outside)")

    # Region comes from each fact row's own advisor_id (the active fact ->
    # dim_advisor relationship in HW07; its integrity is checked above). The
    # client's assigned advisor, dim_client[advisor_id], is not a relationship in
    # the HW07 model, so its quality is reported (not failed) and it is compared
    # with the fact advisor so any difference is visible.
    n_blank = dim_client["advisor_id"].isna().sum()
    n_unmatched = (dim_client["advisor_id"].notna()
                   & ~dim_client["advisor_id"].isin(dim_advisor["advisor_id"])).sum()
    tag = "INFO" if n_blank == 0 and n_unmatched == 0 else "WARN"
    print(f"  [{tag}] dim_client[advisor_id]: {n_blank:,} blank, {n_unmatched:,} not in "
          "dim_advisor (diagnostic only - not used for region)")
    for name, df in (("snapshot", snap), ("flows", flows)):
        m = df.merge(dim_client[["client_id", "advisor_id"]], on="client_id",
                     how="left", suffixes=("", "_client"), validate="many_to_one")
        diff = (m["advisor_id"] != m["advisor_id_client"]).sum()
        tag = "INFO" if diff == 0 else "WARN"
        print(f"  [{tag}] {name}: {diff:,} rows where fact advisor_id (active relationship, "
              "used for region) differs from dim_client[advisor_id] (client's assigned advisor)")


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------
def attach_tier_region(df: pd.DataFrame, d: dict) -> pd.DataFrame:
    """Left-join tier via client_id -> dim_client and region via the fact row's
    own advisor_id -> dim_advisor (the active HW07 relationships).

    validate='many_to_one' makes pandas raise if a dimension key is duplicated,
    and the row-count check proves no fact row was duplicated or dropped.
    """
    before = len(df)
    out = (df.merge(d["dim_client"][["client_id", "client_tier"]], on="client_id",
                    how="left", validate="many_to_one")
             .merge(d["dim_advisor"][["advisor_id", "region"]], on="advisor_id",
                    how="left", validate="many_to_one"))
    if len(out) != before:
        sys.exit(f"ERROR: join changed the row count ({before:,} -> {len(out):,}).")
    return out


def build(d: dict) -> tuple[pd.DataFrame, dict]:
    dim_date = d["dim_date"]
    years = sorted(int(y) for y in dim_date["year"].unique())
    tiers = sorted(d["dim_client"]["client_tier"].dropna().unique())
    regions = sorted(d["dim_advisor"]["region"].dropna().unique())

    grid = pd.MultiIndex.from_product([years, tiers, regions], names=KEY).to_frame(index=False)
    print(f"\nGrid: {len(years)} years x {len(tiers)} tiers x {len(regions)} regions "
          f"= {len(grid)} rows")
    print(f"  years={years}\n  tiers={tiers}\n  regions={regions}")

    # --- Balances: December snapshot of each year --------------------------
    snap = attach_tier_region(d["snap"], d)
    dec = snap[snap["snapshot_date"].dt.month == DECEMBER].copy()
    dec["year"] = dec["snapshot_date"].dt.year
    dec_dates = sorted(dec["snapshot_date"].dt.date.unique())
    print(f"  December snapshot dates found: {[str(x) for x in dec_dates]}")
    # Exactly one December snapshot date per year, or "the December balance" is ambiguous.
    per_year = dec.groupby("year")["snapshot_date"].nunique()
    check(bool((per_year == 1).all()) and set(per_year.index) == set(years),
          "exactly one December snapshot date in every year")

    ending = (dec.groupby(KEY)["aum"].agg(sum_or_blank)
                 .rename("ending_aum").reset_index())

    # --- Flows: Deposit - Withdrawal over the calendar year ----------------
    txns = d["txns"]
    flows = attach_tier_region(txns[txns["txn_type"].isin(FLOW_TYPES)], d)
    flows["year"] = flows["txn_date"].dt.year
    dep = (flows[flows["txn_type"] == "Deposit"].groupby(KEY)["amount"]
           .agg(sum_or_blank).rename("dep"))
    wd = (flows[flows["txn_type"] == "Withdrawal"].groupby(KEY)["amount"]
          .agg(sum_or_blank).rename("wd"))

    # --- Assemble on the full grid (left joins on a unique key: no fan-out) --
    out = (grid.merge(ending, on=KEY, how="left", validate="one_to_one")
               .merge(dep.reset_index(), on=KEY, how="left", validate="one_to_one")
               .merge(wd.reset_index(), on=KEY, how="left", validate="one_to_one"))

    # DAX subtraction: BLANK - BLANK = BLANK; otherwise a blank side counts as 0.
    both_blank = out["dep"].isna() & out["wd"].isna()
    out["net_flows"] = (out["dep"].fillna(0.0) - out["wd"].fillna(0.0)).where(~both_blank)

    # Prior-year balance for the same segment: look up (year - 1, tier, region).
    prior = ending.assign(year=ending["year"] + 1).rename(columns={"ending_aum": "ending_aum_ly"})
    out = out.merge(prior, on=KEY, how="left", validate="one_to_one")
    first_year = years[0]
    # The first year has no earlier December snapshot in the data -> blank.
    out.loc[out["year"] == first_year, "ending_aum_ly"] = np.nan

    # Edge case that differs from DAX: if a segment had a balance last year but
    # none this year, pandas gives NaN here while DAX gives -LY - NF (BLANK - x
    # = -x). It cannot pass silently: validate_output fails on any blank
    # ending_aum, so the case would be reported, not written as a valid row.
    out["market_change"] = (out["ending_aum"] - out["ending_aum_ly"]
                            - out["net_flows"].fillna(0.0))
    out.loc[out["ending_aum_ly"].isna(), "market_change"] = np.nan

    out = (out[KEY + ["ending_aum", "ending_aum_ly", "net_flows", "market_change"]]
           .sort_values(KEY).reset_index(drop=True))

    context = {"years": years, "tiers": tiers, "regions": regions,
               "first_year": first_year, "dec": dec, "flows": flows}
    return out, context


# ---------------------------------------------------------------------------
# Output validation
# ---------------------------------------------------------------------------
def close(a: float, b: float) -> bool:
    return abs(a - b) <= CURRENCY_TOL + 1e-9


def validate_output(out: pd.DataFrame, ctx: dict) -> None:
    print("\nOutput checks:")
    first = ctx["first_year"]
    is_first = out["year"] == first

    # Row count and keys
    check(len(out) == EXPECTED_ROWS, f"row count = {EXPECTED_ROWS} (got {len(out)})")
    n_dup = out.duplicated(KEY).sum()
    check(n_dup == 0, f"no duplicate (year, client_tier, region) keys ({n_dup})")
    n_null_key = out[KEY].isna().any(axis=1).sum()
    check(n_null_key == 0, f"no blank key values ({n_null_key})")

    # Missing values: report exactly where blanks are
    n = out["ending_aum"].isna().sum()
    check(n == 0, f"ending_aum present on every row ({n} blank)")
    check(bool(out.loc[is_first, "ending_aum_ly"].isna().all()),
          f"ending_aum_ly blank on every {first} row")
    n = out.loc[~is_first, "ending_aum_ly"].isna().sum()
    check(n == 0, f"ending_aum_ly present on every later row ({n} blank)")
    check(bool(out.loc[is_first, "market_change"].isna().all()),
          f"market_change blank on every {first} row")
    n = out.loc[~is_first, "market_change"].isna().sum()
    check(n == 0, f"market_change present on every later row ({n} blank)")
    n = out["net_flows"].isna().sum()
    check(n == 0, f"net_flows present on every row ({n} blank)")
    if n:
        print(out[out["net_flows"].isna()].to_string(index=False))

    # Calculation accuracy 1: market_change identity, row by row
    recomputed = (out["ending_aum"] - out["ending_aum_ly"] - out["net_flows"].fillna(0.0))
    diff = (out["market_change"] - recomputed).abs()[~is_first]
    check(bool((diff <= CURRENCY_TOL).all()),
          f"market_change = ending_aum - ending_aum_ly - net_flows (max diff {diff.max():.6f})")

    # Calculation accuracy 2: ending_aum_ly equals the previous year's ending_aum
    prev = out.set_index(KEY)["ending_aum"]
    lookup = out.loc[~is_first].apply(
        lambda r: prev.get((r["year"] - 1, r["client_tier"], r["region"]), np.nan), axis=1)
    d_ly = (out.loc[~is_first, "ending_aum_ly"] - lookup).abs()
    check(bool((d_ly <= CURRENCY_TOL).all()),
          "ending_aum_ly equals the same segment's ending_aum one year earlier")

    # Calculation accuracy 3: no double counting - segment totals add back to the
    # firm totals computed straight from the source rows (balances per year only;
    # balances are never added across years).
    dec, flows = ctx["dec"], ctx["flows"]
    print("\n  Year  firm Dec AUM (source)   extract sum       firm net flows (source)  extract sum")
    for y in ctx["years"]:
        src_aum = dec.loc[dec["year"] == y, "aum"].sum()
        ext_aum = out.loc[out["year"] == y, "ending_aum"].sum()
        f = flows[flows["year"] == y]
        src_nf = (f.loc[f["txn_type"] == "Deposit", "amount"].sum()
                  - f.loc[f["txn_type"] == "Withdrawal", "amount"].sum())
        ext_nf = out.loc[out["year"] == y, "net_flows"].sum()
        print(f"  {y}  {src_aum:>22,.2f} {ext_aum:>17,.2f}   {src_nf:>22,.2f} {ext_nf:>15,.2f}")
        check(close(src_aum, ext_aum), f"{y}: segment ending_aum adds back to firm December AUM")
        check(close(src_nf, ext_nf), f"{y}: segment net_flows add back to firm net flows")

    n_src_rows = len(dec)
    check(n_src_rows == dec["snapshot_id"].nunique(),
          "each December snapshot row counted once (no join fan-out)")
    check(len(flows) == flows["txn_id"].nunique(),
          "each Deposit/Withdrawal row counted once (no join fan-out)")


# ---------------------------------------------------------------------------
def main() -> int:
    print("HW07 growth extract")
    print(f"pandas {pd.__version__} | python {sys.version.split()[0]}")
    print(f"Repository root: {REPO_ROOT}")
    print("Inputs:")
    data = load()
    validate_sources(data)
    out, ctx = build(data)
    validate_output(out, ctx)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    # Blanks are written as empty cells; full precision, no rounding (as in HW06).
    # LF line endings so the file is identical on Windows and macOS (no git noise).
    if failures:
        # Never overwrite the last good extract with a failed one.
        out.to_csv(FAILED_PATH, index=False, lineterminator="\n")
        print(f"\n{len(failures)} check(s) FAILED - {OUTPUT_PATH.relative_to(REPO_ROOT)} "
              f"was NOT updated. Output for inspection: {FAILED_PATH.relative_to(REPO_ROOT)}")
        for f in failures:
            print(f"  - {f}")
        return 1

    out.to_csv(OUTPUT_PATH, index=False, lineterminator="\n")
    FAILED_PATH.unlink(missing_ok=True)      # clear a stale failed run
    print(f"\nWrote {len(out)} rows -> {OUTPUT_PATH.relative_to(REPO_ROOT)}")
    print("\nAll checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
