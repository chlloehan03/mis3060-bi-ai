"""
HW06 - DAX Measure Library: AUM & Performance (Wildcat Capital)
Reconciliation of Power BI measures against an independent pandas calculation.

STATUS: DRAFT. This script has not been run against the data or verified.

Inputs (repository-relative):
    hw04/data/clean/dim_date.csv
    hw04/data/clean/dim_client.csv
    hw04/data/clean/fact_portfolio_snapshot.csv
    hw04/data/clean/fact_fees.csv
    hw04/data/clean/fact_transactions.csv
    hw06/reports/powerbi_values.csv      (measure,slice,value - typed in by hand from Power BI)

Output:
    hw06/reports/measure_reconciliation.csv
        measure,slice,powerbi_value,pandas_value,abs_diff,match

Run from anywhere:
    python hw06/scripts/01_reconcile_measures.py

------------------------------------------------------------------------------
HOW THE POWER BI FILTER CONTEXT IS REPRODUCED
------------------------------------------------------------------------------
Model (hw04/data/clean/README_clean.md, "Relationships"):
    fact_portfolio_snapshot[snapshot_date] -> dim_date[date]
    fact_fees[fee_date]                    -> dim_date[date]
    fact_transactions[txn_date]            -> dim_date[date]
    every fact[client_id]                  -> dim_client[client_id]
All relationships are single-direction (dimension filters fact).

A "context" here is (set of dim_date dates, optional client_tier):
  * Year slice   = every dim_date row with dim_date[year] = Y. This filters all
                   three fact tables through their date relationship.
  * Tier slice   = dim_client[client_tier] = T. This filters all three fact
                   tables through client_id. It does NOT filter dim_date.
  * Grand total  = no filter (fact rows with dates outside dim_date would
                   still count here, exactly as in Power BI).

Time intelligence (SAMEPERIODLASTYEAR, DATEADD -1 MONTH) is reproduced by
shifting the context's dim_date dates and keeping only shifted dates that
exist in dim_date. dim_date is marked as a date table in the .pbix and the
year slices use dim_date[year] (both confirmed by the author), so Power BI
removes the dim_date[year] filter when a time-intelligence function runs.

DAX BLANK is represented as Python None. It is never turned into 0:
  * SUM over no rows / only blank values  -> BLANK
  * BLANK - x = -x;  x - BLANK = x;  BLANK - BLANK = BLANK
  * DIVIDE(n, d) -> BLANK when d is BLANK or 0, or when n is BLANK
"""

from __future__ import annotations

import hashlib
import math
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

import pandas as pd

# ---------------------------------------------------------------------------
# Paths (relative to the repository root, so the script works on any machine)
# ---------------------------------------------------------------------------
REPO_ROOT = Path(__file__).resolve().parents[2]          # .../mis3060-bi-ai
CLEAN_DIR = REPO_ROOT / "hw04" / "data" / "clean"
REPORTS_DIR = REPO_ROOT / "hw06" / "reports"
PBI_VALUES_PATH = REPORTS_DIR / "powerbi_values.csv"
OUTPUT_PATH = REPORTS_DIR / "measure_reconciliation.csv"

# ---------------------------------------------------------------------------
# Tolerances
# ---------------------------------------------------------------------------
CURRENCY_TOL = 0.01      # dollars
RATIO_TOL = 0.0001       # decimal ratios (0.0145 = 1.45%)
# Fee Yield (bps) is compared in BASIS-POINT UNITS (e.g. 43.15), not as a decimal.
# 0.0001 bps = 0.00000001 as a decimal. Applying the 0.0001 decimal ratio tolerance
# to this measure would instead allow a 1 bp gap (~2% of a ~43 bp yield), which is
# far too loose. Both sides use the same fees and AUM, so with full-precision
# Power BI values they should agree to floating-point noise.
BPS_TOL = 0.0001         # bps
COUNT_TOL = 0.0          # distinct counts must match exactly
FLOAT_EPS = 1e-9         # guards against float noise right at the tolerance edge

ALPHA_UPPER = 0.02       # Alpha Signal thresholds from measures.md
ALPHA_LOWER = -0.02

# measure name (exactly as in measures.md) -> kind
MEASURE_KINDS = {
    "Ending AUM": "currency",
    "Ending Clients": "count",
    "Avg AUM per Client": "currency",
    "Ending AUM LY": "currency",
    "AUM YoY %": "ratio",
    "Ending AUM PM": "currency",
    "AUM MoM %": "ratio",
    "Avg Monthly AUM": "currency",
    "Total Fees": "currency",
    "Net Flows": "currency",
    "Fee Yield (bps)": "bps",
    "Organic Growth Rate": "ratio",
    "AUM-Weighted Alpha": "ratio",
    "Alpha Signal": "text",
    "Top 10 Client Share": "ratio",
    "AUM (naive SUM)": "currency",
}
TOLERANCE = {"currency": CURRENCY_TOL, "ratio": RATIO_TOL, "bps": BPS_TOL, "count": COUNT_TOL}

BLANK = None  # DAX BLANK()


# ---------------------------------------------------------------------------
# DAX-style arithmetic helpers (BLANK-aware, never coerce BLANK to 0)
# ---------------------------------------------------------------------------
def dax_sum(values: pd.Series) -> Optional[float]:
    """SUM(): BLANK if there are no non-blank values."""
    if values.notna().sum() == 0:
        return BLANK
    return float(values.sum())


def dax_sub(a: Optional[float], b: Optional[float]) -> Optional[float]:
    """a - b with DAX BLANK rules."""
    if a is BLANK and b is BLANK:
        return BLANK
    return (0.0 if a is BLANK else a) - (0.0 if b is BLANK else b)


def dax_divide(n: Optional[float], d: Optional[float]) -> Optional[float]:
    """DIVIDE(n, d) with no alternate result."""
    if n is BLANK or d is BLANK or d == 0:
        return BLANK
    return n / d


def dax_distinctcount(values: pd.Series) -> Optional[int]:
    """DISTINCTCOUNT(): counts BLANK as a value; BLANK on an empty table."""
    if len(values) == 0:
        return BLANK
    return int(values.nunique(dropna=False))


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------
def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def load_data() -> dict:
    files = {
        "dim_date": CLEAN_DIR / "dim_date.csv",
        "dim_client": CLEAN_DIR / "dim_client.csv",
        "snap": CLEAN_DIR / "fact_portfolio_snapshot.csv",
        "fees": CLEAN_DIR / "fact_fees.csv",
        "txns": CLEAN_DIR / "fact_transactions.csv",
    }
    for name, path in files.items():
        if not path.exists():
            sys.exit(f"ERROR: required input not found: {path}")
        print(f"  {path.relative_to(REPO_ROOT)}  sha256={sha256(path)}")

    dim_date = pd.read_csv(files["dim_date"], usecols=["date", "year", "month"],
                           parse_dates=["date"])
    dim_client = pd.read_csv(files["dim_client"], usecols=["client_id", "client_tier"],
                             dtype={"client_tier": "string"})
    snap = pd.read_csv(files["snap"],
                       usecols=["client_id", "snapshot_date", "aum",
                                "active_alpha_ytd", "is_return_suspect"],
                       parse_dates=["snapshot_date"])
    fees = pd.read_csv(files["fees"], usecols=["client_id", "fee_date", "amount"],
                       parse_dates=["fee_date"])
    txns = pd.read_csv(files["txns"], usecols=["client_id", "txn_date", "txn_type", "amount"],
                       parse_dates=["txn_date"], dtype={"txn_type": "string"})

    if not dim_date["date"].is_unique:
        sys.exit("ERROR: dim_date[date] is not unique - the date relationship would be invalid.")
    if not dim_client["client_id"].is_unique:
        sys.exit("ERROR: dim_client[client_id] is not unique.")

    # Attach client_tier the way the dim_client relationship does (left join;
    # an unmatched client_id gets a blank tier, as Power BI's blank member).
    for name, df in (("snap", snap), ("fees", fees), ("txns", txns)):
        merged = df.merge(dim_client, on="client_id", how="left", validate="many_to_one")
        unmatched = merged["client_tier"].isna().sum()
        if unmatched:
            print(f"  WARNING: {name}: {unmatched:,} rows have a client_id not in dim_client "
                  "(they count in the grand total but not in any tier slice)")
        if name == "snap":
            snap = merged
        elif name == "fees":
            fees = merged
        else:
            txns = merged

    all_dates = pd.DatetimeIndex(dim_date["date"]).sort_values()

    # Data-quality notices: reported, never "fixed".
    for name, df, col in (("snap", snap, "snapshot_date"), ("fees", fees, "fee_date"),
                          ("txns", txns, "txn_date")):
        n_null = df[col].isna().sum()
        n_out = (~df[col].isin(all_dates) & df[col].notna()).sum()
        if n_null or n_out:
            print(f"  WARNING: {name}: {n_null:,} blank dates, {n_out:,} dates not in dim_date "
                  "(included in grand total only)")
    for col in ("aum", "active_alpha_ytd", "is_return_suspect"):
        n = snap[col].isna().sum()
        if n:
            print(f"  WARNING: snapshot.{col} has {n:,} blank values (left blank, not zero)")

    return {"dim_date": dim_date, "dim_client": dim_client, "snap": snap,
            "fees": fees, "txns": txns, "all_dates": all_dates}


# ---------------------------------------------------------------------------
# Filter context
# ---------------------------------------------------------------------------
@dataclass
class Context:
    label: str
    dates: Optional[pd.DatetimeIndex] = None   # None = no dim_date filter
    tier: Optional[str] = None                 # None = no dim_client filter


class Model:
    def __init__(self, data: dict):
        self.d = data
        self.all_dates: pd.DatetimeIndex = data["all_dates"]
        self._cache: dict = {}

    # ---- filtering -------------------------------------------------------
    def _rows(self, table: str, date_col: str, ctx: Context) -> pd.DataFrame:
        key = (table, ctx.label)
        if key in self._cache:
            return self._cache[key]
        df = self.d[table]
        mask = pd.Series(True, index=df.index)
        if ctx.dates is not None:
            mask &= df[date_col].isin(ctx.dates)
        if ctx.tier is not None:
            mask &= df["client_tier"].eq(ctx.tier).fillna(False)
        out = df[mask]
        self._cache[key] = out
        return out

    def snaps(self, ctx): return self._rows("snap", "snapshot_date", ctx)
    def fees(self, ctx): return self._rows("fees", "fee_date", ctx)
    def txns(self, ctx): return self._rows("txns", "txn_date", ctx)

    # ---- time intelligence ----------------------------------------------
    def _shift(self, ctx: Context, offset: pd.DateOffset, tag: str) -> Context:
        """Shift the context's dim_date dates and keep those present in dim_date.

        Matches SAMEPERIODLASTYEAR / DATEADD(..., -1, MONTH) for the contexts
        used here (whole years, a whole month, or the whole calendar). pandas
        clips to month end (e.g. 2024-03-31 - 1 month = 2024-02-29), which is
        also what DAX does when shifting backwards. Tier filter is kept.
        """
        base = ctx.dates if ctx.dates is not None else self.all_dates
        shifted = (base - offset).unique()
        shifted = pd.DatetimeIndex(shifted).intersection(self.all_dates).sort_values()
        return Context(label=f"{ctx.label}::{tag}", dates=shifted, tier=ctx.tier)

    def ly(self, ctx): return self._shift(ctx, pd.DateOffset(years=1), "SPLY")
    def pm(self, ctx): return self._shift(ctx, pd.DateOffset(months=1), "PM")

    # =====================================================================
    # MEASURES (each mirrors the DAX in hw06/powerbi/measures.md)
    # =====================================================================

    # 1. Ending AUM
    #    LastSnapshotDate = MAX(snapshot_date) of the snapshot rows in context;
    #    SUM(aum) of the rows in context on that date. Clients with no row on
    #    that date are NOT included (by design of the DAX).
    def ending_aum(self, ctx):
        s = self.snaps(ctx)
        last = s["snapshot_date"].max()
        if pd.isna(last):
            return BLANK
        return dax_sum(s.loc[s["snapshot_date"] == last, "aum"])

    # 2. Ending Clients - DISTINCTCOUNT(client_id) on the same last date.
    def ending_clients(self, ctx):
        s = self.snaps(ctx)
        last = s["snapshot_date"].max()
        if pd.isna(last):
            return BLANK
        return dax_distinctcount(s.loc[s["snapshot_date"] == last, "client_id"])

    # 3. Avg AUM per Client = DIVIDE([Ending AUM], [Ending Clients])
    def avg_aum_per_client(self, ctx):
        return dax_divide(self.ending_aum(ctx), self.ending_clients(ctx))

    # 4a. Ending AUM LY = [Ending AUM] over SAMEPERIODLASTYEAR(dim_date[date])
    def ending_aum_ly(self, ctx):
        return self.ending_aum(self.ly(ctx))

    # 4b. AUM YoY % = DIVIDE([Ending AUM] - [Ending AUM LY], [Ending AUM LY])
    def aum_yoy(self, ctx):
        ly = self.ending_aum_ly(ctx)
        return dax_divide(dax_sub(self.ending_aum(ctx), ly), ly)

    # 5a. Ending AUM PM = [Ending AUM] over DATEADD(dim_date[date], -1, MONTH)
    def ending_aum_pm(self, ctx):
        return self.ending_aum(self.pm(ctx))

    # 5b. AUM MoM % = DIVIDE([Ending AUM] - [Ending AUM PM], [Ending AUM PM])
    def aum_mom(self, ctx):
        pm = self.ending_aum_pm(ctx)
        return dax_divide(dax_sub(self.ending_aum(ctx), pm), pm)

    # 6. Avg Monthly AUM = DIVIDE(SUM(aum), DISTINCTCOUNT(snapshot_date))
    def avg_monthly_aum(self, ctx):
        s = self.snaps(ctx)
        return dax_divide(dax_sum(s["aum"]), dax_distinctcount(s["snapshot_date"]))

    # Total Fees = SUM(fact_fees[amount])
    def total_fees(self, ctx):
        return dax_sum(self.fees(ctx)["amount"])

    # Net Flows = SUM(amount | Deposit) - SUM(amount | Withdrawal)
    # Buy / Sell / Dividend / Advisory Fee are ignored, as in the DAX.
    def net_flows(self, ctx):
        t = self.txns(ctx)
        dep = dax_sum(t.loc[t["txn_type"].eq("Deposit").fillna(False), "amount"])
        wd = dax_sum(t.loc[t["txn_type"].eq("Withdrawal").fillna(False), "amount"])
        return dax_sub(dep, wd)

    # AUM (naive SUM) = SUM(aum) across every snapshot date in context.
    # Intentionally wrong for a balance: a year context adds ~12 monthly
    # balances together. Reproduced as-is (no correction).
    def aum_naive_sum(self, ctx):
        return dax_sum(self.snaps(ctx)["aum"])

    # 7. Fee Yield (bps) = DIVIDE([Total Fees] * 12 * 10000, SUM(aum))
    def fee_yield_bps(self, ctx):
        fees = self.total_fees(ctx)
        num = BLANK if fees is BLANK else fees * 12 * 10000
        return dax_divide(num, self.aum_naive_sum(ctx))

    # 8. Organic Growth Rate = DIVIDE([Net Flows], [Ending AUM LY])
    def organic_growth_rate(self, ctx):
        return dax_divide(self.net_flows(ctx), self.ending_aum_ly(ctx))

    # 9. AUM-Weighted Alpha
    #    LastSnapshotDate = latest dim_date date in context with >= 1 snapshot
    #    row (suspect rows count here - LASTNONBLANK uses COUNTROWS of all rows).
    #    ValidRows = rows on that date with is_return_suspect = 0.
    #    Result = DIVIDE(SUMX(aum * alpha), SUMX(aum)).
    #    If every row on the last date is suspect, the result is BLANK; it does
    #    NOT fall back to an earlier date.
    #    DAX note: BLANK = 0 is TRUE, so a blank is_return_suspect counts as 0.
    def aum_weighted_alpha(self, ctx):
        s = self.snaps(ctx)
        in_cal = s["snapshot_date"].isin(self.all_dates)
        last = s.loc[in_cal, "snapshot_date"].max()
        if pd.isna(last):
            return BLANK
        suspect = s["is_return_suspect"].fillna(0)
        valid = s[(s["snapshot_date"] == last) & (suspect == 0)]
        product = valid["aum"] * valid["active_alpha_ytd"]   # blank * x = blank, skipped by SUMX
        return dax_divide(dax_sum(product), dax_sum(valid["aum"]))

    # 10. Alpha Signal - text classification of [AUM-Weighted Alpha]
    def alpha_signal(self, ctx):
        a = self.aum_weighted_alpha(ctx)
        if a is BLANK:
            return BLANK
        if a >= ALPHA_UPPER:
            return "Outperforming"
        if a <= ALPHA_LOWER:
            return "Lagging"
        return "In line"

    # 11. Top 10 Client Share
    #    Clients = VALUES(dim_client[client_id]) in context (tier filters it; the
    #    date filter does not, because dim_date does not filter dim_client).
    #    ClientAUM = [Ending AUM] per client = that client's OWN latest snapshot
    #    in context (may be earlier than the context's last date).
    #    TOPN(10, ..., DESC) keeps every tie at the 10th value.
    #    Result = DIVIDE(SUM of top ClientAUM, [Ending AUM] of the whole context).
    #    Blank ClientAUM (client has no snapshot in context) never adds to the sum.
    def client_ending_aum(self, ctx) -> pd.Series:
        s = self.snaps(ctx)
        if s.empty:
            return pd.Series(dtype="float64")
        client_last = s.groupby("client_id")["snapshot_date"].transform("max")
        at_last = s[s["snapshot_date"] == client_last]
        return at_last.groupby("client_id")["aum"].sum(min_count=1)

    def top10_client_share(self, ctx):
        clients = self.d["dim_client"]
        if ctx.tier is not None:
            clients = clients[clients["client_tier"].eq(ctx.tier).fillna(False)]
        per_client = self.client_ending_aum(ctx)
        per_client = per_client[per_client.index.isin(clients["client_id"])].dropna()
        if per_client.empty:
            return BLANK
        ranked = per_client.sort_values(ascending=False)
        if len(ranked) > 10:
            cutoff = ranked.iloc[9]
            ranked = ranked[ranked >= cutoff]          # TOPN keeps ties
        return dax_divide(float(ranked.sum()), self.ending_aum(ctx))


MEASURE_FUNCS: dict[str, Callable[[Model, Context], object]] = {
    "Ending AUM": Model.ending_aum,
    "Ending Clients": Model.ending_clients,
    "Avg AUM per Client": Model.avg_aum_per_client,
    "Ending AUM LY": Model.ending_aum_ly,
    "AUM YoY %": Model.aum_yoy,
    "Ending AUM PM": Model.ending_aum_pm,
    "AUM MoM %": Model.aum_mom,
    "Avg Monthly AUM": Model.avg_monthly_aum,
    "Total Fees": Model.total_fees,
    "Net Flows": Model.net_flows,
    "Fee Yield (bps)": Model.fee_yield_bps,
    "Organic Growth Rate": Model.organic_growth_rate,
    "AUM-Weighted Alpha": Model.aum_weighted_alpha,
    "Alpha Signal": Model.alpha_signal,
    "Top 10 Client Share": Model.top10_client_share,
    "AUM (naive SUM)": Model.aum_naive_sum,
}


# ---------------------------------------------------------------------------
# Comparison slices (what to reconcile, and where)
# ---------------------------------------------------------------------------
YEARS = [2020, 2021, 2022, 2023, 2024]
TIER_YEAR = 2024
MONTH_SLICE = (2024, 12)

# Slice 1 - grand total: every measure
GRAND_MEASURES = list(MEASURE_KINDS)

# Slice 2 - by year: measures 1, 4, 6-10, plus components
YEAR_MEASURES = ["Ending AUM", "Ending AUM LY", "AUM YoY %", "Avg Monthly AUM",
                 "Fee Yield (bps)", "Organic Growth Rate", "AUM-Weighted Alpha",
                 "Alpha Signal",
                 # components
                 "Total Fees", "Net Flows", "AUM (naive SUM)"]

# Slice 3 - by client tier, 2024: measures 1, 3, 4, 7-11, plus components
TIER_MEASURES = ["Ending AUM", "Avg AUM per Client", "Ending AUM LY", "AUM YoY %",
                 "Fee Yield (bps)", "Organic Growth Rate", "AUM-Weighted Alpha",
                 "Alpha Signal", "Top 10 Client Share",
                 # components
                 "Ending Clients", "Total Fees", "Net Flows", "AUM (naive SUM)"]

# Slice 4 - December 2024: measure 5 with its components
MONTH_MEASURES = ["Ending AUM", "Ending AUM PM", "AUM MoM %"]


def build_contexts(model: Model) -> list[tuple[Context, list[str]]]:
    dd = model.d["dim_date"]
    plan: list[tuple[Context, list[str]]] = [(Context("Total"), GRAND_MEASURES)]

    for y in YEARS:
        dates = pd.DatetimeIndex(dd.loc[dd["year"] == y, "date"])
        plan.append((Context(f"Year={y}", dates=dates), YEAR_MEASURES))

    tiers = sorted(model.d["dim_client"]["client_tier"].dropna().unique())
    dates_ty = pd.DatetimeIndex(dd.loc[dd["year"] == TIER_YEAR, "date"])
    for t in tiers:
        plan.append((Context(f"Year={TIER_YEAR}|Tier={t}", dates=dates_ty, tier=t),
                     TIER_MEASURES))

    y, m = MONTH_SLICE
    dates_m = pd.DatetimeIndex(dd.loc[(dd["year"] == y) & (dd["month"] == m), "date"])
    plan.append((Context(f"Month={y}-{m:02d}", dates=dates_m), MONTH_MEASURES))
    return plan


# ---------------------------------------------------------------------------
# Diagnostics printed to the console (do not change any value)
# ---------------------------------------------------------------------------
def print_diagnostics(model: Model, ctx: Context) -> None:
    s = model.snaps(ctx)
    if s.empty:
        print(f"  [{ctx.label}] no snapshot rows in context -> snapshot measures are BLANK")
        return
    last = s["snapshot_date"].max()
    # Missing month-start snapshot dates inside the context
    if ctx.dates is not None:
        expected = ctx.dates[ctx.dates.day == 1]
    else:
        expected = model.all_dates[model.all_dates.day == 1]
    present = pd.DatetimeIndex(s["snapshot_date"].dropna().unique())
    missing = expected.difference(present)
    # Clients whose own latest snapshot in context is before the context's last date
    client_last = s.groupby("client_id")["snapshot_date"].max()
    stale = client_last[client_last < last]
    stale_aum = model.client_ending_aum(ctx).reindex(stale.index).sum()
    print(f"  [{ctx.label}] last snapshot {last.date()}; "
          f"missing month-start snapshot dates: {len(missing)}"
          + (f" ({', '.join(str(x.date()) for x in missing[:6])}{'...' if len(missing) > 6 else ''})"
             if len(missing) else "")
          + f"; clients without a snapshot on the last date: {len(stale):,} "
            f"(their own latest AUM ${stale_aum:,.2f} is excluded from Ending AUM)")


# ---------------------------------------------------------------------------
# Power BI values file
# ---------------------------------------------------------------------------
BLANK_TOKENS = {"", "(blank)", "blank", "null", "nan", "none", "n/a", "na"}


def norm_measure(name: str) -> str:
    return re.sub(r"\s+", " ", str(name)).strip().casefold()


def norm_slice(label: str) -> str:
    key = re.sub(r"\s+", "", str(label)).casefold()
    return "total" if key in {"total", "grandtotal", "all"} else key


def parse_pbi_value(raw: str, kind: str):
    """Return (value, error). Blank stays None. Percent text becomes a decimal."""
    text = str(raw).strip()
    if text.casefold() in BLANK_TOKENS:
        return BLANK, None
    if kind == "text":
        # Exact comparison: return the cell untouched (no trimming, no case change),
        # so "In Line" or "In line " is reported as a mismatch against "In line".
        return str(raw), None
    t = text.replace("$", "").replace(",", "").replace(" ", "")
    t = re.sub(r"(?i)bps$", "", t)
    neg = t.startswith("(") and t.endswith(")")
    if neg:
        t = t[1:-1]
    pct = t.endswith("%")
    if pct:
        t = t[:-1]
    try:
        v = float(t)
    except ValueError:
        return BLANK, f"could not parse '{text}'"
    if pct:
        v /= 100.0
    return (-v if neg else v), None


def load_pbi_values() -> Optional[pd.DataFrame]:
    if not PBI_VALUES_PATH.exists():
        print(f"\nWARNING: {PBI_VALUES_PATH.relative_to(REPO_ROOT)} not found. "
              "Every row will be marked MISSING_POWERBI. No Power BI values are invented.")
        return None
    pbi = pd.read_csv(PBI_VALUES_PATH, dtype=str, keep_default_na=False)
    pbi.columns = [c.strip().lower() for c in pbi.columns]
    missing_cols = {"measure", "slice", "value"} - set(pbi.columns)
    if missing_cols:
        sys.exit(f"ERROR: powerbi_values.csv is missing columns: {sorted(missing_cols)}")
    pbi["m_key"] = pbi["measure"].map(norm_measure)
    pbi["s_key"] = pbi["slice"].map(norm_slice)
    return pbi


# ---------------------------------------------------------------------------
# Comparison
# ---------------------------------------------------------------------------
def _is_blank(value) -> bool:
    """True for a genuine missing value: None, float NaN, pd.NA or NaT.

    Needed because None returned by a measure becomes NaN once it is stored
    in a pandas DataFrame. Zero is NOT blank.
    """
    if value is None:
        return True
    try:
        return bool(pd.isna(value))
    except (TypeError, ValueError):     # non-scalar - never expected here
        return False


def compare(kind: str, pbi_val, pd_val):
    """Return (abs_diff, match). BLANK vs value is a mismatch, never zero-filled."""
    pbi_blank, pd_blank = _is_blank(pbi_val), _is_blank(pd_val)
    if pbi_blank and pd_blank:
        return BLANK, "TRUE"
    if pbi_blank or pd_blank:
        return BLANK, "FALSE"
    if kind == "text":
        # Exact, case-sensitive string equality - no trimming or normalisation.
        return BLANK, "TRUE" if str(pbi_val) == str(pd_val) else "FALSE"
    diff = abs(float(pbi_val) - float(pd_val))
    if math.isnan(diff):
        return BLANK, "FALSE"
    tol = TOLERANCE[kind]
    return diff, "TRUE" if diff <= tol + FLOAT_EPS else "FALSE"


def main() -> int:
    print("HW06 measure reconciliation (DRAFT)")
    print(f"pandas {pd.__version__} | python {sys.version.split()[0]}")
    print(f"Repository root: {REPO_ROOT}")
    print("Inputs:")
    model = Model(load_data())
    plan = build_contexts(model)

    print("\nContext diagnostics:")
    for ctx, _ in plan:
        print_diagnostics(model, ctx)

    # --- pandas values --------------------------------------------------
    pandas_rows = []
    for ctx, measures in plan:
        for m in measures:
            pandas_rows.append({"measure": m, "slice": ctx.label,
                                "pandas_value": MEASURE_FUNCS[m](model, ctx),
                                "m_key": norm_measure(m), "s_key": norm_slice(ctx.label)})
    pdv = pd.DataFrame(pandas_rows)

    # --- join to Power BI ------------------------------------------------
    pbi = load_pbi_values()
    out_rows = []
    used_pbi_idx: set = set()
    for _, r in pdv.iterrows():
        kind = MEASURE_KINDS[r["measure"]]
        if pbi is None:
            out_rows.append([r["measure"], r["slice"], BLANK, r["pandas_value"], BLANK,
                             "MISSING_POWERBI"])
            continue
        hits = pbi[(pbi["m_key"] == r["m_key"]) & (pbi["s_key"] == r["s_key"])]
        if hits.empty:
            out_rows.append([r["measure"], r["slice"], BLANK, r["pandas_value"], BLANK,
                             "MISSING_POWERBI"])
            continue
        for idx, h in hits.iterrows():          # every duplicate is reported
            used_pbi_idx.add(idx)
            val, err = parse_pbi_value(h["value"], kind)
            if err:
                out_rows.append([r["measure"], r["slice"], h["value"], r["pandas_value"],
                                 BLANK, "PARSE_ERROR"])
                continue
            diff, match = compare(kind, val, r["pandas_value"])
            if len(hits) > 1:
                match = f"DUPLICATE_POWERBI_{match}"
            out_rows.append([r["measure"], r["slice"], val, r["pandas_value"], diff, match])

    # Power BI rows with no pandas counterpart (typo in measure/slice, or extra rows)
    if pbi is not None:
        for idx, h in pbi.iterrows():
            if idx not in used_pbi_idx:
                out_rows.append([h["measure"], h["slice"], h["value"], BLANK, BLANK,
                                 "NO_PANDAS_CALC"])

    result = pd.DataFrame(out_rows, columns=["measure", "slice", "powerbi_value",
                                             "pandas_value", "abs_diff", "match"])
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    # BLANK is written as an empty cell. No float_format: values are written at
    # full Python repr precision so cents on ~$10B balances are not rounded away.
    result.to_csv(OUTPUT_PATH, index=False)
    print(f"\nWrote {len(result):,} rows -> {OUTPUT_PATH.relative_to(REPO_ROOT)}")

    # --- report every non-match -----------------------------------------
    summary = result["match"].value_counts()
    print("\nMatch summary:")
    for k, v in summary.items():
        print(f"  {k:<28}{v:>5}")
    problems = result[result["match"] != "TRUE"]
    if not problems.empty:
        print("\nRows that did not match (all listed, none adjusted):")
        with pd.option_context("display.max_rows", None, "display.width", 200,
                               "display.max_colwidth", 40):
            print(problems.to_string(index=False))
        return 1
    print("\nAll rows within tolerance.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
