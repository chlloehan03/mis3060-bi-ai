"""
MIS3060 HW5 - Part C: Measure classification for the Wildcat Capital Clean star schema.

Reads the eight CSVs in hw05/data/clean/ (read-only) and writes
hw05/reports/measure_classification.md containing:

  1. An inventory of EVERY numeric or numeric-looking column in the three fact
     tables (IDs, date parts and 0/1 flags included) and the five dimensions.
  2. Measure vs. non-measure separation, and additive / semi-additive /
     non-additive classification with a one-sentence aggregation rule.
  3. Data evidence behind the classifications: sign checks by transaction type,
     gross activity vs. net cash flow, point-in-time AUM vs. summed AUM, rate
     identities (fee = AUM x bps), and illustrations of why naive sums mislead.
  4. Type checks for columns pandas reads as numbers that should be text
     (e.g. zip_code) and text columns holding number-like values.
  5. Copy-ready Markdown tables for star_design.md.
  6. A completeness check: every numeric fact column is classified exactly once.

No CSV is modified, no rows are dropped, and no data columns are created
(derived numbers appear only as figures in the report).

Run from the hw05 folder:  python scripts/02_classify_measures.py
Exit code: 0 if the completeness check passes, 1 otherwise.
"""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

# --------------------------------------------------------------------------
# Paths (relative to this script, so the terminal's cwd does not matter)
# --------------------------------------------------------------------------
SCRIPT_DIR = Path(__file__).resolve().parent
HW_DIR = SCRIPT_DIR.parent
DATA_DIR = HW_DIR / "data" / "clean"
REPORT_PATH = HW_DIR / "reports" / "measure_classification.md"

FACTS = ["fact_fees", "fact_portfolio_snapshot", "fact_transactions"]
DIMS = ["dim_advisor", "dim_benchmark", "dim_client", "dim_date", "dim_security"]

# --------------------------------------------------------------------------
# Classification rules.
# role:  "Measure" or "Non-measure"
# cls:   Additive / Semi-additive / Non-additive for measures;
#        for non-measures the kind (Primary key, Foreign key, Date part, Flag ...)
# review: text if the rule depends on undocumented business meaning.
# --------------------------------------------------------------------------
FACT_RULES = {
    "fact_fees": {
        "fee_id": ("Non-measure", "Primary key (surrogate ID)",
                   "Row identifier; count it (COUNTROWS) but never sum or average it.", ""),
        "client_id": ("Non-measure", "Foreign key -> dim_client[client_id]",
                      "Relationship key; summing client numbers has no meaning.", ""),
        "advisor_id": ("Non-measure", "Foreign key -> dim_advisor[advisor_id]",
                       "Relationship key; summing advisor numbers has no meaning.", ""),
        "aum_basis": ("Measure", "Semi-additive",
                      "AUM the fee was charged on (a balance): it can be summed across clients "
                      "for one fee_date, but across months use the period-end or average value, "
                      "never the sum.", ""),
        "bps_charged": ("Measure", "Non-additive",
                        "A rate in basis points: summing or simply averaging it is wrong; "
                        "recalculate the effective rate as SUM(amount) x 12 / SUM(aum_basis) "
                        "x 10,000 for the filter context.", ""),
        "amount": ("Measure", "Additive",
                   "Fee dollars are a flow, so they can be summed across clients, months and "
                   "fee types; filter by fee_type when one kind of fee is wanted.",
                   "Confirm whether these fees are the same charges as fact_transactions rows "
                   "with txn_type = 'Advisory Fee' (see section 3d) before adding the two tables "
                   "together."),
    },
    "fact_portfolio_snapshot": {
        "snapshot_id": ("Non-measure", "Primary key (surrogate ID)",
                        "Row identifier; count it, never sum it.", ""),
        "client_id": ("Non-measure", "Foreign key -> dim_client[client_id]",
                      "Relationship key; not a quantity.", ""),
        "advisor_id": ("Non-measure", "Foreign key -> dim_advisor[advisor_id]",
                       "Relationship key; not a quantity.", ""),
        "benchmark_id": ("Non-measure", "Foreign key -> dim_benchmark[benchmark_id]",
                         "Relationship key; not a quantity.", ""),
        "year": ("Non-measure", "Date part (redundant with snapshot_date)",
                 "Calendar label; slice by dim_date[year] instead and set Summarize by = None.", ""),
        "month": ("Non-measure", "Date part (redundant with snapshot_date)",
                  "Calendar label; slice by dim_date[month] instead and set Summarize by = None.", ""),
        "aum": ("Measure", "Semi-additive",
                "Point-in-time balance: sum across clients/advisors for a single snapshot_date, "
                "but across time take the last (or average) month, because adding months counts "
                "the same money repeatedly.", ""),
        "return_ytd": ("Measure", "Non-additive",
                       "A cumulative year-to-date percentage: it cannot be summed across clients "
                       "or months; use the value at period end per client, or an AUM-weighted "
                       "average across clients.",
                       "Contains extreme values (see section 3c); confirm whether rows with "
                       "is_return_suspect = 1 should be excluded from return measures."),
        "benchmark_return_ytd": ("Measure", "Non-additive",
                                 "A cumulative YTD percentage for the benchmark: never sum it; "
                                 "report it per benchmark at period end or AUM-weight it across "
                                 "clients.", ""),
        "active_alpha_ytd": ("Measure", "Non-additive",
                             "Equals return_ytd minus benchmark_return_ytd (verified), so it must "
                             "be recalculated from the aggregated returns rather than summed or "
                             "simply averaged.", ""),
        "cash_pct": ("Measure", "Non-additive",
                     "A share of AUM: summing it is meaningless; compute portfolio cash % as "
                     "SUMX(aum x cash_pct) / SUM(aum) for one snapshot date.", ""),
        "is_return_suspect": ("Non-measure", "Flag (0/1 data-quality indicator)",
                              "Used to filter or count suspect rows; summing it only counts "
                              "flagged rows and is not a business measure.",
                              "Business definition of 'suspect' is undocumented."),
    },
    "fact_transactions": {
        "txn_id": ("Non-measure", "Primary key (surrogate ID)",
                   "Row identifier; count it, never sum it.", ""),
        "client_id": ("Non-measure", "Foreign key -> dim_client[client_id]",
                      "Relationship key; not a quantity.", ""),
        "advisor_id": ("Non-measure", "Foreign key -> dim_advisor[advisor_id]",
                       "Relationship key; not a quantity.", ""),
        "security_id": ("Non-measure", "Foreign key -> dim_security[security_id] (optional)",
                        "Relationship key, blank for cash transactions; not a quantity.", ""),
        "shares": ("Measure", "Additive (only within one security and txn_type)",
                   "Share counts can be summed across clients and dates for a single security and "
                   "transaction type (net shares = Buy - Sell), but adding shares of different "
                   "securities or mixing Buy with Sell is meaningless.",
                   "Meaning of shares on Dividend rows is undocumented (shares held vs. shares "
                   "reinvested); do not include Dividend shares in position counts until confirmed."),
        "price": ("Measure", "Non-additive",
                  "A per-share price: never sum it; use a volume-weighted average price "
                  "SUM(amount) / SUM(shares) within a single security and txn_type.", ""),
        "amount": ("Measure", "Additive (only within a txn_type filter)",
                   "Amounts are stored as positive numbers for every type, so they can be summed "
                   "within one txn_type, but a plain SUM across types mixes inflows, outflows and "
                   "internal trades; net external cash flow = Deposits - Withdrawals.",
                   "Whether Advisory Fee rows are external outflows and whether Dividends are "
                   "paid out or reinvested is undocumented; confirm before adding them to net flow."),
        "is_post_departure_txn": ("Non-measure", "Flag (0/1 indicator)",
                                  "Used to filter or count transactions; summing it only counts "
                                  "flagged rows and is not a business measure.",
                                  "Business meaning of 'post-departure' is undocumented; "
                                  "advisor_id on these rows always matches dim_client."),
    },
}

DIM_RULES = {
    "dim_advisor": {
        "advisor_id": ("Primary key", "Identifier; never sum or average.", ""),
        "years_experience": ("Descriptive attribute",
                             "Use for grouping/banding or AVERAGE across advisors; summing "
                             "experience is meaningless and fact joins would repeat it per row.", ""),
        "aum_target_mm": ("Target (in $ millions)",
                          "A goal stated in millions, so it is 1,000,000x smaller than the AUM "
                          "measures; compare per advisor to period-end AUM and never sum it over "
                          "time or through a fact join.",
                          "Whether targets may be summed across advisors into a firm target is "
                          "undocumented."),
    },
    "dim_benchmark": {
        "benchmark_id": ("Primary key", "Identifier; never sum or average.", ""),
    },
    "dim_client": {
        "client_id": ("Primary key", "Identifier; never sum or average.", ""),
        "age": ("Descriptive attribute",
                "Use for age bands or AVERAGE/MEDIAN across clients; summing ages is meaningless.",
                "Age is a static value with no as-of date in the data."),
        "zip_code": ("Text code (read as numeric)",
                     "A postal code, not a number: store as text so leading zeros are kept, "
                     "and never sum or average it.", ""),
        "initial_aum": ("Static attribute (balance at onboarding)",
                        "A one-time starting balance: do not sum it through fact tables (it would "
                        "repeat on every row) or over time; use it only per client or summed once "
                        "across distinct clients.",
                        "Not in the fact tables; confirm whether it should be used as a measure at all."),
        "advisor_id": ("Foreign key -> dim_advisor[advisor_id]",
                       "Relationship key; never sum.", ""),
        "is_active": ("Flag (True/False)", "Used to filter or count clients; never sum as a measure.", ""),
    },
    "dim_date": {
        "date_id": ("Primary key (surrogate)", "Identifier; never sum. Facts join on dim_date[date].", ""),
        "year": ("Date part", "Calendar label for grouping; set Summarize by = None.", ""),
        "quarter": ("Date part", "Calendar label for grouping; set Summarize by = None.", ""),
        "month": ("Date part", "Calendar label for grouping and sorting month_name; never sum.", ""),
        "week_of_year": ("Date part", "Calendar label for grouping; never sum.", ""),
        "is_month_end": ("Flag (0/1)", "Filter for period-end balances; never sum as a measure.", ""),
        "is_quarter_end": ("Flag (0/1)", "Filter for period-end balances; never sum as a measure.", ""),
        "is_year_end": ("Flag (0/1)", "Filter for period-end balances; never sum as a measure.", ""),
        "is_trading_day": ("Flag (0/1)", "Filter; counting trading days is fine, summing as a measure is not.", ""),
    },
    "dim_security": {
        "security_id": ("Primary key", "Identifier; never sum or average.", ""),
        "benchmark_id": ("Foreign key -> dim_benchmark[benchmark_id]", "Relationship key; never sum.", ""),
        "expense_ratio_bps": ("Rate (basis points)",
                              "A per-fund cost rate: never sum it; a portfolio expense ratio must be "
                              "weighted by holding value, which is not available in these tables.",
                              "Null for some securities (see section 4); confirm whether blank means "
                              "zero or unknown."),
        "is_etf": ("Flag (True/False)", "Used to filter or count securities; never sum.", ""),
    },
}


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------
def md_table(df: pd.DataFrame) -> str:
    cols = [str(c) for c in df.columns]
    out = ["| " + " | ".join(cols) + " |", "|" + "|".join(["---"] * len(cols)) + "|"]
    for row in df.itertuples(index=False):
        out.append("| " + " | ".join(str(v).replace("|", "\\|").replace("\n", " ") for v in row) + " |")
    return "\n".join(out)


def money(x: float) -> str:
    return f"${x:,.2f}"


def load():
    typed, raw = {}, {}
    for name in FACTS + DIMS:
        path = DATA_DIR / f"{name}.csv"
        if not path.exists():
            print(f"ERROR: {path} not found")
            sys.exit(2)
        # Only empty cells are null, so text like "None" is not re-coded.
        typed[name] = pd.read_csv(path, keep_default_na=False, na_values=[""])
        raw[name] = pd.read_csv(path, dtype=str, keep_default_na=False, na_values=[""])
    return typed, raw


def inventory(name: str, df: pd.DataFrame, raw: pd.DataFrame) -> pd.DataFrame:
    """Every column that pandas types as numeric/bool OR whose raw text is all number-like."""
    rows = []
    for col in df.columns:
        r = raw[col].dropna()
        num_like = pd.to_numeric(r, errors="coerce").notna()
        share_num = num_like.mean() if len(r) else 0.0
        is_num_dtype = pd.api.types.is_numeric_dtype(df[col]) or pd.api.types.is_bool_dtype(df[col])
        if not is_num_dtype and share_num == 0:
            continue
        s = df[col]
        sample = ", ".join(map(str, r.drop_duplicates().head(4).tolist()))
        note = ""
        lead_zero = int(r.str.match(r"^0\d").sum()) if is_num_dtype else 0
        if lead_zero:
            note = f"{lead_zero:,} values have leading zeros lost by numeric parsing -> treat as text"
        elif not is_num_dtype and 0 < share_num < 1:
            note = f"text column; {share_num:.1%} of values look numeric (e.g. '529') -> keep as text"
        is_flag = is_num_dtype and set(pd.unique(s.dropna())) <= {0, 1, True, False}
        rows.append({
            "table": name, "column": col, "pandas dtype": str(s.dtype),
            "numeric_dtype": is_num_dtype,
            "nulls": int(s.isna().sum()),
            "min": s.min() if is_num_dtype and not pd.api.types.is_bool_dtype(s) else "",
            "max": s.max() if is_num_dtype and not pd.api.types.is_bool_dtype(s) else "",
            "distinct": int(s.nunique()), "sample values": sample,
            "binary 0/1": "Yes" if is_flag else "", "type note": note,
        })
    return pd.DataFrame(rows)


def fmt_num(v):
    if v == "" or pd.isna(v):
        return ""
    if isinstance(v, float) and not v.is_integer():
        return f"{v:,.4f}"
    return f"{v:,.0f}" if isinstance(v, (int, float)) else str(v)


# --------------------------------------------------------------------------
# Evidence checks (computed, read-only)
# --------------------------------------------------------------------------
def evidence(t: dict) -> tuple[list[str], list[dict]]:
    md, checks = [], []

    def chk(name, status, detail):
        checks.append({"check": name, "result": status, "detail": detail})
        print(f"  [{status:6}] {name} -- {detail}")

    txn, fees, snap = t["fact_transactions"], t["fact_fees"], t["fact_portfolio_snapshot"]

    # 3a. Transaction signs and gross vs net
    md.append("### 3a. fact_transactions: amount signs by txn_type, gross activity vs. net cash flow\n")
    g = txn.groupby("txn_type", dropna=False)
    sign = g["amount"].agg(rows="size", total="sum",
                           negative=lambda s: int((s < 0).sum()), zero=lambda s: int((s == 0).sum()),
                           min="min", max="max").reset_index()
    sign["shares populated"] = g["shares"].apply(lambda s: int(s.notna().sum())).values
    sign["price populated"] = g["price"].apply(lambda s: int(s.notna().sum())).values
    direction = {"Deposit": "External inflow", "Withdrawal": "External outflow",
                 "Advisory Fee": "Outflow to firm (REVIEW)", "Buy": "Internal: cash -> security",
                 "Sell": "Internal: security -> cash", "Dividend": "Income (paid out or reinvested? REVIEW)"}
    sign["economic direction"] = sign["txn_type"].map(direction).fillna("Unknown - REVIEW")
    neg_total = int(sign["negative"].sum())
    chk("All transaction amounts stored as positive (direction is in txn_type)",
        "PASS" if neg_total == 0 else "REVIEW", f"{neg_total:,} negative amounts")
    show = sign.copy()
    for c in ["total", "min", "max"]:
        show[c] = show[c].map(money)
    for c in ["rows", "negative", "zero", "shares populated", "price populated"]:
        show[c] = show[c].map(lambda v: f"{v:,}")
    md.append(md_table(show) + "\n")

    tot = sign.set_index("txn_type")["total"]
    gross = txn["amount"].sum()
    dep, wd = tot.get("Deposit", 0.0), tot.get("Withdrawal", 0.0)
    fee_t = tot.get("Advisory Fee", 0.0)
    md.append(
        f"- **Plain SUM(amount) across all types = {money(gross)}.** This is *gross activity* "
        "and has no financial meaning: it adds deposits to withdrawals and counts both sides of trades.\n"
        f"- **Net external cash flow = Deposits - Withdrawals = {money(dep)} - {money(wd)} = "
        f"{money(dep - wd)}.**\n"
        f"- If Advisory Fee transactions are confirmed as client outflows: net flow after fees = "
        f"{money(dep - wd - fee_t)} (REVIEW).\n"
        f"- Net trading = Sells - Buys = {money(tot.get('Sell', 0) - tot.get('Buy', 0))}; "
        "this is cash moving inside the portfolio, not money entering or leaving it.\n"
        "- Because amounts carry no sign, any net measure in Power BI must apply the sign by "
        "txn_type (e.g. CALCULATE with txn_type filters), not a plain SUM.\n")

    sec = txn.dropna(subset=["shares", "price"])
    mism = sec.assign(d=(sec["shares"] * sec["price"] - sec["amount"]).abs() > 0.01) \
              .groupby("txn_type")["d"].mean()
    chk("amount = shares x price on Buy/Sell/Dividend rows",
        "PASS" if (mism == 0).all() else "REVIEW",
        ", ".join(f"{k}: {v:.2%} mismatched" for k, v in mism.items()))
    md.append(f"- `amount = shares x price` holds on Buy/Sell/Dividend rows "
              f"({', '.join(f'{k} {1 - v:.1%}' for k, v in mism.items())} match). For Dividend rows "
              "that means `shares` and `price` are not a dividend-per-share figure, so their meaning "
              "is flagged for REVIEW.\n")
    bad_price_sum = sec["price"].sum()
    vwap = sec["amount"].sum() / sec["shares"].sum()
    md.append(f"- Example of a misleading sum: SUM(price) over all security rows = {bad_price_sum:,.2f}, "
              f"which is not a price. The volume-weighted average price SUM(amount)/SUM(shares) = "
              f"{money(vwap)}, and even that is only meaningful within one security.\n")

    # 3b. AUM point-in-time vs summed
    md.append("### 3b. AUM: point-in-time balances vs. summed over time\n")
    per = snap.groupby(["client_id", "snapshot_date"]).size().max()
    chk("fact_portfolio_snapshot has one row per client per snapshot_date",
        "PASS" if per == 1 else "REVIEW", f"max rows per client-date = {per}")
    days = pd.to_datetime(snap["snapshot_date"]).dt.day.unique()
    by_date = snap.groupby("snapshot_date")["aum"].sum()
    last_date = by_date.index.max()
    naive = snap["aum"].sum()
    md.append(f"- Snapshots are monthly (day of month = {sorted(days.tolist())}), "
              f"{snap['snapshot_date'].nunique()} snapshot dates, one row per client per date.\n"
              f"- **Firm AUM on the latest snapshot ({last_date}) = {money(by_date.loc[last_date])}.** "
              "Summing across clients for a single date is valid.\n"
              f"- **SUM(aum) over all {len(snap):,} rows = {money(naive)}**, about "
              f"{naive / by_date.loc[last_date]:,.0f}x the real balance, because each client's money is "
              "counted once per month. Use LASTNONBLANKVALUE / the period-end date, or AVERAGE of "
              "monthly totals, across time.\n")
    m = snap.merge(fees[["client_id", "fee_date", "aum_basis"]].drop_duplicates(),
                   left_on=["client_id", "snapshot_date"], right_on=["client_id", "fee_date"])
    same = (m["aum"] - m["aum_basis"]).abs().lt(0.01).mean() if len(m) else float("nan")
    chk("fact_fees[aum_basis] equals snapshot aum for the same client and month",
        "PASS" if same == 1 else "REVIEW", f"{same:.2%} of {len(m):,} matched rows equal")
    multi = fees.groupby(["client_id", "fee_date"]).size()
    md.append(f"- `fact_fees[aum_basis]` equals the snapshot `aum` for the same client and month in "
              f"{same:.1%} of matched rows, so it is the same balance and is semi-additive. "
              + (f"Each client has at most one fee row per month, so aum_basis can be summed across "
                 "clients for one month but duplicates the snapshot AUM; report AUM from the "
                 "snapshot table.\n" if multi.max() == 1 else
                 f"Clients have up to {multi.max()} fee rows per month, so summing aum_basis even "
                 "within one month repeats a client's balance; report AUM from the snapshot table.\n"))

    # 3c. Rates, returns, percentages, bps
    md.append("### 3c. Rates, returns, percentages and basis points\n")
    ratio = fees["amount"] / (fees["aum_basis"] * fees["bps_charged"] / 10000)
    within = ((ratio - 1 / 12).abs() < 0.001).mean()
    chk("fee amount = aum_basis x bps_charged / 10,000 / 12",
        "PASS" if within > 0.99 else "REVIEW", f"{within:.2%} of rows within tolerance")
    eff = fees["amount"].sum() * 12 / fees["aum_basis"].sum() * 10000
    md.append(f"- Fees follow `amount = aum_basis x bps_charged / 10,000 / 12` in {within:.1%} of rows "
              "(monthly charge on an annual rate).\n"
              f"- SUM(bps_charged) = {fees['bps_charged'].sum():,.0f} bps, which is meaningless. "
              f"Simple AVERAGE = {fees['bps_charged'].mean():.2f} bps treats a $1,000 account like a "
              f"$50M one. The AUM-weighted effective rate SUM(amount) x 12 / SUM(aum_basis) x 10,000 = "
              f"**{eff:.2f} bps** is the correct recalculated metric.\n")
    alpha_ok = ((snap["return_ytd"] - snap["benchmark_return_ytd"] - snap["active_alpha_ytd"]).abs() < 1e-5).mean()
    chk("active_alpha_ytd = return_ytd - benchmark_return_ytd", "PASS" if alpha_ok == 1 else "REVIEW",
        f"{alpha_ok:.2%} of rows")
    latest = snap[snap["snapshot_date"] == last_date]
    simple_r = latest["return_ytd"].mean()
    w_r = (latest["return_ytd"] * latest["aum"]).sum() / latest["aum"].sum()
    outl = snap[snap["return_ytd"].abs() > 1]
    susp = snap["is_return_suspect"] == 1
    md.append(f"- `return_ytd`, `benchmark_return_ytd` and `active_alpha_ytd` are cumulative year-to-date "
              "decimals (0.05 = 5%). Summing months double-counts compounding and summing clients "
              "adds percentages of different bases. On the latest snapshot, the simple average "
              f"return_ytd = {simple_r:.2%} and the AUM-weighted return = {w_r:.2%}.\n"
              f"- `active_alpha_ytd` equals return - benchmark in {alpha_ok:.1%} of rows, so it should be "
              "recalculated from the aggregated returns, not summed.\n"
              f"- Return range {snap['return_ytd'].min():.2%} to {snap['return_ytd'].max():,.2%}; "
              f"{len(outl):,} rows exceed +/-100%, of which {int((outl['is_return_suspect'] == 1).sum()):,} "
              f"are flagged suspect ({int(susp.sum()):,} suspect rows in total). REVIEW whether suspect "
              "rows are excluded from return measures.\n"
              f"- `cash_pct` ranges {snap['cash_pct'].min():.2%} to {snap['cash_pct'].max():.2%} of AUM; "
              "portfolio cash % = SUMX(aum x cash_pct) / SUM(aum) for one date. Summing it is meaningless.\n"
              "- `dim_security[expense_ratio_bps]` is also a rate. A weighted portfolio expense ratio needs "
              "holding values, which these tables do not provide, so it should be averaged only "
              "descriptively across securities.\n")
    chk("return_ytd outliers beyond +/-100% are all flagged is_return_suspect",
        "PASS" if (outl["is_return_suspect"] == 1).all() else "REVIEW",
        f"{len(outl):,} outlier rows, {int((outl['is_return_suspect'] == 1).sum()):,} flagged")

    # 3d. fact_fees vs Advisory Fee transactions
    md.append("### 3d. fact_fees vs. fact_transactions 'Advisory Fee' rows\n")
    tf = txn[txn["txn_type"] == "Advisory Fee"]
    md.append(f"- fact_fees: {len(fees):,} rows totalling {money(fees['amount'].sum())}; "
              f"date range {fees['fee_date'].min()} to {fees['fee_date'].max()}.\n"
              f"- fact_transactions Advisory Fee: {len(tf):,} rows totalling {money(tf['amount'].sum())}; "
              f"date range {tf['txn_date'].min()} to {tf['txn_date'].max()}.\n"
              "- The totals and row counts differ, so the data alone does not show whether these are the "
              "same charges, different charges, or a billing vs. payment view. **REVIEW**: do not add the "
              "two fee totals together until the instructor confirms.\n")
    chk("fact_fees and Advisory Fee transactions reconcile", "REVIEW",
        f"{money(fees['amount'].sum())} vs {money(tf['amount'].sum())}; relationship undocumented")
    return md, checks


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------
def main() -> int:
    print(f"Reading CSVs from {DATA_DIR}")
    typed, raw = load()

    inv = {n: inventory(n, typed[n], raw[n]) for n in FACTS + DIMS}

    # ---- Fact classification + completeness
    print("\n=== FACT COLUMN CLASSIFICATION ===")
    fact_rows, issues = [], []
    for n in FACTS:
        detected = list(inv[n].loc[inv[n]["numeric_dtype"], "column"])
        rules = FACT_RULES[n]
        for col in detected:
            if col not in rules:
                issues.append(f"{n}[{col}] is numeric but has no classification")
                fact_rows.append({"table": n, "column": col, "role": "UNCLASSIFIED",
                                  "classification": "REVIEW", "explanation": "No rule defined.",
                                  "review flag": "Unclassified numeric column"})
                continue
            role, cls, why, review = rules[col]
            fact_rows.append({"table": n, "column": col, "role": role, "classification": cls,
                              "explanation": why, "review flag": review or "-"})
            print(f"  {n}.{col:<22} {role:<12} {cls}")
        for col in rules:
            if col not in detected:
                issues.append(f"{n}[{col}] has a rule but is not a numeric column in the CSV")
    facts_df = pd.DataFrame(fact_rows)

    # Completeness: every numeric fact column exactly once
    comp = []
    for n in FACTS:
        detected = list(inv[n].loc[inv[n]["numeric_dtype"], "column"])
        sub = facts_df[facts_df["table"] == n]
        counts = sub["column"].value_counts()
        n_meas = int((sub["role"] == "Measure").sum())
        n_non = int((sub["role"] == "Non-measure").sum())
        dup = [c for c, k in counts.items() if k > 1]
        missing = [c for c in detected if c not in counts.index]
        ok = (n_meas + n_non == len(detected)) and not dup and not missing
        comp.append({"table": n, "numeric columns detected": len(detected), "measures": n_meas,
                     "non-measures": n_non, "classified exactly once": "Yes" if not dup else f"No: {dup}",
                     "missing": ", ".join(missing) or "-", "result": "PASS" if ok else "FAIL"})
    comp_df = pd.DataFrame(comp)
    complete = (comp_df["result"] == "PASS").all() and not issues

    # ---- Dimension numeric attributes
    dim_rows = []
    for n in DIMS:
        for col in inv[n].loc[inv[n]["numeric_dtype"], "column"]:
            rule = DIM_RULES[n].get(col)
            if rule is None:
                issues.append(f"{n}[{col}] is numeric but has no classification")
                dim_rows.append({"table": n, "column": col, "classification": "REVIEW",
                                 "explanation": "No rule defined.", "review flag": "Unclassified"})
                continue
            kind, why, review = rule
            dim_rows.append({"table": n, "column": col, "classification": f"Do not sum - {kind}",
                             "explanation": why, "review flag": review or "-"})
    dims_df = pd.DataFrame(dim_rows)

    # ---- Evidence
    print("\n=== EVIDENCE CHECKS ===")
    ev_md, checks = evidence(typed)

    sec = typed["dim_security"]
    er_null = sec.groupby("is_etf")["expense_ratio_bps"].apply(lambda s: int(s.isna().sum())).to_dict()

    # ---- Build report
    def inv_table(names):
        df = pd.concat([inv[n] for n in names], ignore_index=True)
        df = df.drop(columns=["numeric_dtype"])
        df["min"] = df["min"].map(fmt_num)
        df["max"] = df["max"].map(fmt_num)
        return md_table(df)

    meas = facts_df[facts_df["role"] == "Measure"]
    nonm = facts_df[facts_df["role"] != "Measure"]
    reviews = pd.concat([
        facts_df.loc[facts_df["review flag"] != "-", ["table", "column", "review flag"]],
        dims_df.loc[dims_df["review flag"] != "-", ["table", "column", "review flag"]],
    ], ignore_index=True)

    md = [
        "# HW5 Part C - Measure Classification\n",
        f"Generated {datetime.now():%Y-%m-%d %H:%M} by `scripts/02_classify_measures.py`. "
        "Source CSVs were read only; no rows were dropped and no data columns were created.\n",
        "**Definitions.** *Additive*: can be summed across every dimension, including time. "
        "*Semi-additive*: can be summed across some dimensions (clients, advisors) but not across time "
        "(balances). *Non-additive*: cannot be summed across any dimension (rates, ratios, prices, "
        "percentages); they must be recalculated or weighted.\n",
        f"## Completeness check: **{'PASS' if complete else 'FAIL'}**\n",
        md_table(comp_df) + "\n",
    ]
    if issues:
        md.append("Issues:\n" + "\n".join(f"- {i}" for i in issues) + "\n")

    md += [
        "## 1. Fact table measures (copy into star_design.md)\n",
        md_table(meas[["table", "column", "classification", "explanation"]]) + "\n",
        "## 2. Fact table non-measures (IDs, date parts, flags)\n",
        "Set **Summarize by = Don't summarize** for each of these in Power BI.\n",
        md_table(nonm[["table", "column", "classification", "explanation"]]) + "\n",
        "## 3. Evidence behind the classifications\n",
    ] + ev_md + [
        "## 4. Dimension numeric attributes that should not be summed (copy into star_design.md)\n",
        md_table(dims_df[["table", "column", "classification", "explanation"]]) + "\n",
        f"- `expense_ratio_bps` nulls by is_etf: {er_null}. Blank may mean 'not applicable' for "
        "individual stocks; REVIEW before treating blank as zero.\n",
        "## 5. Column types and sample values\n",
        "Every column pandas reads as numeric or boolean, plus any text column holding number-like values.\n",
        "### Fact tables\n", inv_table(FACTS) + "\n",
        "### Dimension tables\n", inv_table(DIMS) + "\n",
    ]
    # Text columns that look numeric (e.g. account_type '529')
    texty = pd.concat([inv[n][~inv[n]["numeric_dtype"]] for n in FACTS + DIMS], ignore_index=True)
    if len(texty):
        md.append("Text columns with number-like values (keep as text): " +
                  ", ".join(f"`{r.table}[{r.column}]`" for r in texty.itertuples()) + ".\n")
    md += [
        "## 6. Items flagged for manual review\n",
        "These classifications depend on business meaning that the data does not document.\n",
        md_table(reviews) + "\n",
        "## 7. Check log\n",
        md_table(pd.DataFrame(checks)) + "\n",
    ]

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text("\n".join(md), encoding="utf-8")

    print("\n=== COMPLETENESS ===")
    for r in comp:
        print(f"  [{r['result']}] {r['table']}: {r['numeric columns detected']} numeric = "
              f"{r['measures']} measures + {r['non-measures']} non-measures")
    for i in issues:
        print(f"  ISSUE: {i}")
    print(f"\nReport written to {REPORT_PATH}")
    return 0 if complete else 1


if __name__ == "__main__":
    sys.exit(main())
