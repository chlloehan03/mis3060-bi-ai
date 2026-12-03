"""
HW07 - Part D: KPI reconciliation for the two-page Growth dashboard (Wildcat Capital)
Reconciles the Power BI values behind Page 1 and Page 2 against an independent
pandas calculation from the HW04 clean source CSVs, then runs the growth
extract check.

STATUS: Drafted in Claude Desktop; reviewed and corrected by Claude Code.

Inputs (repository-relative):
    hw04/data/clean/dim_date.csv
    hw04/data/clean/dim_client.csv
    hw04/data/clean/dim_advisor.csv
    hw04/data/clean/fact_portfolio_snapshot.csv
    hw04/data/clean/fact_fees.csv
    hw04/data/clean/fact_transactions.csv
    hw07/reports/powerbi_values.csv      (Measure,Slice,Value - read from Power BI)
    hw07/data/growth_extract.csv         (used ONLY for the extract check, never
                                          as an input to a pandas calculation;
                                          compared against both the pandas and the
                                          Power BI value of each tier/region row)
    hw06/scripts/01_reconcile_measures.py (imported, read-only: measure logic,
                                          DAX BLANK helpers, parsing, tolerances)

Output:
    hw07/reports/kpi_reconciliation.csv
        measure,slice,powerbi_value,pandas_value,abs_diff,match

Run from the repository root:
    python hw07/scripts/01_reconcile_kpis.py

------------------------------------------------------------------------------
REUSE OF HW06
------------------------------------------------------------------------------
The validated HW06 Model is imported unchanged (the file is only read; bytecode
writing is switched off so nothing is created under hw06/). Every measure HW06
already defines - Ending AUM, Ending AUM LY, AUM YoY %, Net Flows, Organic
Growth Rate, AUM-Weighted Alpha, Alpha Signal, Ending Clients, Avg AUM per
Client, Fee Yield (bps) - runs through the HW06 code. HW06 tolerances, BLANK
rules, value parsing and comparison are reused as-is.

This script adds only:
  * a REGION filter that follows the ACTIVE relationships in the HW07 Power BI
    model (hw07/dashboard), verified manually in Manage Relationships - the
    same path as hw07/scripts/00_make_extract.py:
        fact_portfolio_snapshot[advisor_id] -> dim_advisor[advisor_id]
        fact_transactions[advisor_id]       -> dim_advisor[advisor_id]
        fact_fees[advisor_id]               -> dim_advisor[advisor_id]
    The HW07 model has NO dim_client -> dim_advisor relationship, so a region
    slicer reaches each fact row only through that row's own advisor_id. (This
    differs from the HW05 model, where dim_client -> dim_advisor was active.)
    Advisor consistency diagnostic: the script reports how many fact rows carry
    an advisor_id different from dim_client[advisor_id] (the client's assigned
    advisor - a column only, not a relationship in HW07).
    The HW06 tier filter (client_id -> dim_client) is unchanged.
  * AUM Growth    = [Ending AUM] - [Ending AUM LY]          (DAX BLANK rules)
  * Market Change = [AUM Growth] - [Net Flows]              (DAX BLANK rules)
"""

from __future__ import annotations

import importlib.util
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import pandas as pd

# ---------------------------------------------------------------------------
# Paths (relative to the repository root, so the script works on any machine)
# ---------------------------------------------------------------------------
REPO_ROOT = Path(__file__).resolve().parents[2]          # .../mis3060-bi-ai
CLEAN_DIR = REPO_ROOT / "hw04" / "data" / "clean"
HW06_SCRIPT = REPO_ROOT / "hw06" / "scripts" / "01_reconcile_measures.py"
REPORTS_DIR = REPO_ROOT / "hw07" / "reports"
PBI_VALUES_PATH = REPORTS_DIR / "powerbi_values.csv"
EXTRACT_PATH = REPO_ROOT / "hw07" / "data" / "growth_extract.csv"
OUTPUT_PATH = REPORTS_DIR / "kpi_reconciliation.csv"


# ---------------------------------------------------------------------------
# Import the HW06 script read-only
# ---------------------------------------------------------------------------
def import_hw06():
    if not HW06_SCRIPT.exists():
        sys.exit(f"ERROR: HW06 script not found: {HW06_SCRIPT}")
    sys.dont_write_bytecode = True                      # do not create files under hw06/
    spec = importlib.util.spec_from_file_location("hw06_reconcile", HW06_SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module                     # required by @dataclass in HW06
    spec.loader.exec_module(module)                     # defines only; main() is guarded
    return module


hw06 = import_hw06()
BLANK = hw06.BLANK

# Same tolerances as HW06 (CURRENCY 0.01, RATIO 0.0001, BPS 0.0001, COUNT 0).
MEASURE_KINDS = dict(hw06.MEASURE_KINDS)
MEASURE_KINDS.update({"AUM Growth": "currency", "Market Change": "currency"})
TOLERANCE = hw06.TOLERANCE

# ---------------------------------------------------------------------------
# What to reconcile (30 rows)
# ---------------------------------------------------------------------------
YEAR = 2024
TIERS = ["Retail", "HNW", "UHNW"]
REGIONS = ["Mid-Atlantic", "Midwest", "Northeast", "Southeast", "West"]
DETAIL_TIER = "Retail"

FIRM_MEASURES = ["Ending AUM", "Ending AUM LY", "AUM YoY %", "AUM Growth",
                 "Net Flows", "Market Change", "Organic Growth Rate", "AUM-Weighted Alpha"]
SPLIT_MEASURES = ["Net Flows", "Market Change"]
DETAIL_MEASURES = ["Ending AUM", "Ending Clients", "Avg AUM per Client",
                   "Fee Yield (bps)", "AUM-Weighted Alpha", "Alpha Signal"]
EXPECTED_ROWS = 30


# ---------------------------------------------------------------------------
# Data loading: the HW06 tables plus advisor_id -> region
# ---------------------------------------------------------------------------
def load_data() -> dict:
    files = {
        "dim_date": CLEAN_DIR / "dim_date.csv",
        "dim_client": CLEAN_DIR / "dim_client.csv",
        "dim_advisor": CLEAN_DIR / "dim_advisor.csv",
        "snap": CLEAN_DIR / "fact_portfolio_snapshot.csv",
        "fees": CLEAN_DIR / "fact_fees.csv",
        "txns": CLEAN_DIR / "fact_transactions.csv",
    }
    for path in files.values():
        if not path.exists():
            sys.exit(f"ERROR: required input not found: {path}")
        print(f"  {path.relative_to(REPO_ROOT)}  sha256={hw06.sha256(path)}")

    dim_date = pd.read_csv(files["dim_date"], usecols=["date", "year", "month"],
                           parse_dates=["date"])
    dim_client = pd.read_csv(files["dim_client"],
                             usecols=["client_id", "client_tier", "advisor_id"],
                             dtype={"client_tier": "string"})
    dim_advisor = pd.read_csv(files["dim_advisor"], usecols=["advisor_id", "region"],
                              dtype={"region": "string"})
    # Same columns as HW06, plus the fact advisor_id for the active
    # fact -> dim_advisor (region) relationship.
    snap = pd.read_csv(files["snap"],
                       usecols=["client_id", "advisor_id", "snapshot_date", "aum",
                                "active_alpha_ytd", "is_return_suspect"],
                       parse_dates=["snapshot_date"])
    fees = pd.read_csv(files["fees"], usecols=["client_id", "advisor_id", "fee_date", "amount"],
                       parse_dates=["fee_date"])
    txns = pd.read_csv(files["txns"],
                       usecols=["client_id", "advisor_id", "txn_date", "txn_type", "amount"],
                       parse_dates=["txn_date"], dtype={"txn_type": "string"})

    for name, df, key in (("dim_date", dim_date, "date"), ("dim_client", dim_client, "client_id"),
                          ("dim_advisor", dim_advisor, "advisor_id")):
        if not df[key].is_unique:
            sys.exit(f"ERROR: {name}[{key}] is not unique - joins would duplicate fact rows.")

    # Client's assigned advisor (diagnostic only; not a relationship in HW07).
    client_adv = dim_client[["client_id", "advisor_id"]].rename(
        columns={"advisor_id": "client_advisor_id"})

    # Attach tier (client_id -> dim_client) and region (the fact row's own
    # advisor_id -> dim_advisor, the active HW07 relationship) as left joins: an
    # unmatched key gets a blank attribute, like Power BI's blank member, and
    # the row count must not change.
    out = {}
    for name, df in (("snap", snap), ("fees", fees), ("txns", txns)):
        before = len(df)
        merged = (df.merge(dim_client[["client_id", "client_tier"]], on="client_id",
                           how="left", validate="many_to_one")
                    .merge(dim_advisor, on="advisor_id", how="left", validate="many_to_one")
                    .merge(client_adv, on="client_id", how="left", validate="many_to_one"))
        diff = (merged["advisor_id"] != merged["client_advisor_id"]).sum()
        tag = "INFO" if diff == 0 else "WARN"
        print(f"  [{tag}] {name}: {diff:,} rows where fact advisor_id (active relationship, "
              "used for region) differs from dim_client[advisor_id] (client's assigned advisor)")
        merged = merged.drop(columns="client_advisor_id")
        if len(merged) != before:
            sys.exit(f"ERROR: {name}: join changed the row count ({before:,} -> {len(merged):,}).")
        for col in ("client_tier", "region"):
            n = merged[col].isna().sum()
            if n:
                print(f"  WARNING: {name}: {n:,} rows have no {col} "
                      "(they count in the firm total but in no tier/region slice)")
        out[name] = merged

    all_dates = pd.DatetimeIndex(dim_date["date"]).sort_values()
    for name, col in (("snap", "snapshot_date"), ("fees", "fee_date"), ("txns", "txn_date")):
        df = out[name]
        n_null = df[col].isna().sum()
        n_out = (~df[col].isin(all_dates) & df[col].notna()).sum()
        if n_null or n_out:
            print(f"  WARNING: {name}: {n_null:,} blank dates, {n_out:,} dates not in dim_date")
    for col in ("aum", "active_alpha_ytd", "is_return_suspect"):
        n = out["snap"][col].isna().sum()
        if n:
            print(f"  WARNING: snapshot.{col} has {n:,} blank values (left blank, not zero)")

    return {"dim_date": dim_date, "dim_client": dim_client, "dim_advisor": dim_advisor,
            "snap": out["snap"], "fees": out["fees"], "txns": out["txns"],
            "all_dates": all_dates}


# ---------------------------------------------------------------------------
# HW06 model extended with a region filter and the two new measures
# ---------------------------------------------------------------------------
@dataclass
class KpiContext(hw06.Context):
    region: Optional[str] = None                # None = no dim_advisor filter


class KpiModel(hw06.Model):
    def _rows(self, table: str, date_col: str, ctx: KpiContext) -> pd.DataFrame:
        key = (table, ctx.label)
        if key in self._cache:
            return self._cache[key]
        df = self.d[table]
        mask = pd.Series(True, index=df.index)
        if ctx.dates is not None:
            mask &= df[date_col].isin(ctx.dates)
        if ctx.tier is not None:
            mask &= df["client_tier"].eq(ctx.tier).fillna(False)
        if getattr(ctx, "region", None) is not None:
            mask &= df["region"].eq(ctx.region).fillna(False)
        out = df[mask]
        self._cache[key] = out
        return out

    def _shift(self, ctx: KpiContext, offset: pd.DateOffset, tag: str) -> KpiContext:
        """HW06 date shift, but the region filter is carried into LY / PM as well."""
        base = ctx.dates if ctx.dates is not None else self.all_dates
        shifted = pd.DatetimeIndex((base - offset).unique()).intersection(self.all_dates).sort_values()
        return KpiContext(label=f"{ctx.label}::{tag}", dates=shifted, tier=ctx.tier,
                          region=getattr(ctx, "region", None))

    # AUM Growth = [Ending AUM] - [Ending AUM LY]
    def aum_growth(self, ctx):
        return hw06.dax_sub(self.ending_aum(ctx), self.ending_aum_ly(ctx))

    # Market Change = [AUM Growth] - [Net Flows]
    def market_change(self, ctx):
        return hw06.dax_sub(self.aum_growth(ctx), self.net_flows(ctx))


MEASURE_FUNCS = dict(hw06.MEASURE_FUNCS)
MEASURE_FUNCS.update({"AUM Growth": KpiModel.aum_growth,
                      "Market Change": KpiModel.market_change})


def build_plan(model: KpiModel) -> list[tuple[KpiContext, list[str]]]:
    dd = model.d["dim_date"]
    dates = pd.DatetimeIndex(dd.loc[dd["year"] == YEAR, "date"])
    if dates.empty:
        sys.exit(f"ERROR: dim_date has no dates for {YEAR}.")
    known_tiers = set(model.d["dim_client"]["client_tier"].dropna())
    known_regions = set(model.d["dim_advisor"]["region"].dropna())
    for t in TIERS:
        if t not in known_tiers:
            sys.exit(f"ERROR: tier '{t}' not found in dim_client[client_tier].")
    for r in REGIONS:
        if r not in known_regions:
            sys.exit(f"ERROR: region '{r}' not found in dim_advisor[region].")

    plan = [(KpiContext(f"Year={YEAR}", dates=dates), FIRM_MEASURES)]
    for t in TIERS:
        # The Page 2 detail tier also carries the Page 2 card measures.
        measures = SPLIT_MEASURES + (DETAIL_MEASURES if t == DETAIL_TIER else [])
        plan.append((KpiContext(f"Year={YEAR}|Tier={t}", dates=dates, tier=t), measures))
    for r in REGIONS:
        plan.append((KpiContext(f"Year={YEAR}|Region={r}", dates=dates, region=r), SPLIT_MEASURES))
    return plan


# ---------------------------------------------------------------------------
# Power BI values (tolerates the BOM, CRLF and capitalised headers Excel adds)
# ---------------------------------------------------------------------------
def load_pbi_values() -> Optional[pd.DataFrame]:
    if not PBI_VALUES_PATH.exists():
        print(f"\nWARNING: {PBI_VALUES_PATH.relative_to(REPO_ROOT)} not found. "
              "Every row will be marked MISSING_POWERBI. No Power BI values are invented.")
        return None
    pbi = pd.read_csv(PBI_VALUES_PATH, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    pbi.columns = [c.strip().lower() for c in pbi.columns]
    missing_cols = {"measure", "slice", "value"} - set(pbi.columns)
    if missing_cols:
        sys.exit(f"ERROR: powerbi_values.csv is missing columns: {sorted(missing_cols)}")
    pbi["m_key"] = pbi["measure"].map(hw06.norm_measure)
    pbi["s_key"] = pbi["slice"].map(hw06.norm_slice)
    return pbi


def significant_digits(raw: str) -> int:
    digits = re.sub(r"[^0-9]", "", str(raw).split("e")[0].split("E")[0]).lstrip("0")
    return len(digits)


def precision_note(raw: str, pd_val) -> Optional[str]:
    """Explain (never excuse) a currency mismatch caused by a truncated Power BI value."""
    try:
        v = float(str(raw).replace(",", "").replace("$", ""))
        p = float(pd_val)
    except (TypeError, ValueError):
        return None
    n = significant_digits(raw)
    if n == 0 or p == 0:
        return None
    rounded = float(f"{p:.{n}g}")
    if abs(rounded - v) <= abs(v) * 1e-12:
        return (f"Power BI value has only {n} significant digits; the pandas value rounded to "
                f"{n} digits equals it exactly - re-export at full precision")
    return None


# ---------------------------------------------------------------------------
# Extract check (growth_extract.csv is read here and nowhere else)
# ---------------------------------------------------------------------------
def extract_check(result: pd.DataFrame) -> tuple[int, int]:
    print(f"\nExtract check: {EXTRACT_PATH.relative_to(REPO_ROOT)} ({YEAR} rows) "
          "vs. the pandas and Power BI values in the reconciliation")
    if not EXTRACT_PATH.exists():
        print("  FAIL: growth_extract.csv not found - extract check not run.")
        return 0, 1
    ext = pd.read_csv(EXTRACT_PATH)
    need = {"year", "client_tier", "region", "net_flows", "market_change"}
    if need - set(ext.columns):
        print(f"  FAIL: growth_extract.csv is missing columns {sorted(need - set(ext.columns))}")
        return 0, 1
    ext = ext[ext["year"] == YEAR]
    passed = failed = 0

    # Grain check (counts as a failure): exactly one row per tier x region,
    # and exactly the expected 15 combinations - no missing, extra or duplicate rows.
    expected_keys = {(t, r) for t in TIERS for r in REGIONS}
    found_keys = list(zip(ext["client_tier"], ext["region"]))
    n_dup = len(found_keys) - len(set(found_keys))
    missing = sorted(expected_keys - set(found_keys))
    extra = sorted(set(found_keys) - expected_keys)
    grain_ok = (len(ext) == len(expected_keys) and n_dup == 0 and not missing and not extra)
    print(f"  [{'PASS' if grain_ok else 'FAIL'}] {len(ext)} extract rows for {YEAR} "
          f"(expected {len(expected_keys)}; duplicates {n_dup}, missing {len(missing)}, "
          f"unexpected {len(extra)})")
    for label, keys in (("missing", missing), ("unexpected", extra)):
        for k in keys:
            print(f"         {label}: client_tier={k[0]}, region={k[1]}")
    if not grain_ok:
        failed += 1

    # Value comparisons: each tier / region sum of the extract must match BOTH the
    # pandas value and the Power BI value of the same kpi_reconciliation row.
    tol = TOLERANCE["currency"]
    lookup = result.drop_duplicates(["measure", "slice"]).set_index(["measure", "slice"])

    def diff_to(ext_val, other) -> Optional[float]:
        if pd.isna(ext_val) or hw06._is_blank(other):
            return None                                    # blank never passes
        return abs(float(ext_val) - float(other))

    def fmt_diff(d: Optional[float]) -> str:
        return "blank" if d is None else f"{d:.6f}"

    print(f"  {'slice':<32}{'measure':<15}{'extract sum':>20}{'pandas value':>20}"
          f"{'diff':>10}{'Power BI value':>20}{'diff':>10}  result")
    for dim, members, tag in (("client_tier", TIERS, "Tier"), ("region", REGIONS, "Region")):
        sums = ext.groupby(dim)[["net_flows", "market_change"]].sum(min_count=1)
        for m in members:
            label = f"Year={YEAR}|{tag}={m}"
            for col, measure in (("net_flows", "Net Flows"), ("market_change", "Market Change")):
                ext_val = sums[col].get(m, float("nan"))
                pd_val = lookup["pandas_value"].get((measure, label), None)
                pbi_val = lookup["powerbi_value"].get((measure, label), None)
                d_pd, d_pbi = diff_to(ext_val, pd_val), diff_to(ext_val, pbi_val)
                ok = all(d is not None and d <= tol + hw06.FLOAT_EPS for d in (d_pd, d_pbi))
                passed += ok
                failed += not ok
                ev = "" if pd.isna(ext_val) else f"{ext_val:,.2f}"
                pv = "" if hw06._is_blank(pd_val) else f"{float(pd_val):,.2f}"
                bv = "" if hw06._is_blank(pbi_val) else f"{float(pbi_val):,.2f}"
                print(f"  {label:<32}{measure:<15}{ev:>20}{pv:>20}{fmt_diff(d_pd):>10}"
                      f"{bv:>20}{fmt_diff(d_pbi):>10}  {'PASS' if ok else 'FAIL'}")
    n_cmp = 2 * (len(TIERS) + len(REGIONS))
    print(f"  Extract check: row grain {'PASS' if grain_ok else 'FAIL'}; "
          f"{passed} of {n_cmp} comparisons passed against both pandas and Power BI "
          f"(tolerance ${tol:.2f})")
    return passed, failed


# ---------------------------------------------------------------------------
def main() -> int:
    print("HW07 KPI reconciliation")
    print(f"pandas {pd.__version__} | python {sys.version.split()[0]}")
    print(f"Repository root: {REPO_ROOT}")
    print(f"Reusing HW06 logic from {HW06_SCRIPT.relative_to(REPO_ROOT)} "
          f"(sha256={hw06.sha256(HW06_SCRIPT)}, read-only)")
    print("Inputs:")
    model = KpiModel(load_data())
    plan = build_plan(model)

    print("\nContext diagnostics (HW06):")
    for ctx, _ in plan:
        hw06.print_diagnostics(model, ctx)

    # --- pandas values ---------------------------------------------------
    rows = []
    for ctx, measures in plan:
        label = ctx.label
        for m in measures:
            rows.append({"measure": m, "slice": label,
                         "pandas_value": MEASURE_FUNCS[m](model, ctx),
                         "m_key": hw06.norm_measure(m), "s_key": hw06.norm_slice(label)})
    pdv = pd.DataFrame(rows)
    if len(pdv) != EXPECTED_ROWS or pdv.duplicated(["m_key", "s_key"]).any():
        sys.exit(f"ERROR: planned {len(pdv)} pandas rows (expected {EXPECTED_ROWS}, no duplicates).")

    # --- join to Power BI (same rules as HW06) ---------------------------
    pbi = load_pbi_values()
    out_rows, notes = [], []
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
            val, err = hw06.parse_pbi_value(h["value"], kind)
            if err:
                out_rows.append([r["measure"], r["slice"], h["value"], r["pandas_value"],
                                 BLANK, "PARSE_ERROR"])
                continue
            diff, match = hw06.compare(kind, val, r["pandas_value"])
            if match == "FALSE" and kind == "currency":
                note = precision_note(h["value"], r["pandas_value"])
                if note:
                    notes.append(f"{r['measure']} | {r['slice']}: {note}")
            if len(hits) > 1:
                match = f"DUPLICATE_POWERBI_{match}"
            out_rows.append([r["measure"], r["slice"], val, r["pandas_value"], diff, match])

    if pbi is not None:
        for idx, h in pbi.iterrows():
            if idx not in used_pbi_idx:
                out_rows.append([h["measure"], h["slice"], h["value"], BLANK, BLANK,
                                 "NO_PANDAS_CALC"])

    result = pd.DataFrame(out_rows, columns=["measure", "slice", "powerbi_value",
                                             "pandas_value", "abs_diff", "match"])
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    result.to_csv(OUTPUT_PATH, index=False)     # full precision; BLANK = empty cell
    print(f"\nWrote {len(result):,} rows -> {OUTPUT_PATH.relative_to(REPO_ROOT)}")

    # --- console summary -------------------------------------------------
    counts = result["match"].value_counts()
    n_true = int(counts.get("TRUE", 0))
    n_false = int(counts.get("FALSE", 0))
    n_missing = int(counts.get("MISSING_POWERBI", 0))
    n_parse = int(counts.get("PARSE_ERROR", 0))
    n_extra = int(counts.get("NO_PANDAS_CALC", 0))
    n_dup = int(result["match"].str.startswith("DUPLICATE").sum())
    print("\nReconciliation summary:")
    print(f"  Expected reconciliation rows       {EXPECTED_ROWS:>4}")
    print(f"  Matched within tolerance (TRUE)    {n_true:>4}")
    print(f"  Mismatched (FALSE)                 {n_false:>4}")
    print(f"  Missing in Power BI file           {n_missing:>4}")
    print(f"  Could not parse Power BI value     {n_parse:>4}")
    print(f"  Duplicate Power BI rows            {n_dup:>4}")
    print(f"  Power BI rows with no pandas calc  {n_extra:>4}")
    print("  Tolerances: currency $0.01 | ratio 0.0001 | bps 0.0001 | count exact | text exact")

    problems = result[result["match"] != "TRUE"]
    if not problems.empty:
        print("\nRows that did not match (all listed, none adjusted):")
        with pd.option_context("display.max_rows", None, "display.width", 220,
                               "display.max_colwidth", 40, "display.float_format", "{:.6f}".format):
            print(problems.to_string(index=False))
    if notes:
        print("\nPrecision notes (explanations only - these rows stay FALSE):")
        for n in notes:
            print(f"  - {n}")

    ext_pass, ext_fail = extract_check(result)

    ok = problems.empty and ext_fail == 0
    print("\nRESULT: " + ("all KPI rows within tolerance and extract check passed."
                          if ok else "see the mismatches / failures listed above."))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
