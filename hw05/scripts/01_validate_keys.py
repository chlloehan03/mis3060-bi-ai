"""
MIS3060 HW5 - Part A: Key validation for the Wildcat Capital Clean star schema.

What this script does
---------------------
1. Reads the eight instructor-provided CSVs from hw05/data/clean/ using paths
   built from this file's location (works from any working directory).
2. Prints row counts, column names, and inferred pandas dtypes.
3. Tests candidate primary keys (single and composite) for uniqueness and nulls.
4. Tests every plausible foreign key (fact->dim, dim->dim, and every date column)
   and reports non-null rows, nulls, unmatched non-null values, and whether the
   referenced column is unique.
5. Tests whether each date column matches dim_date[date] (parsed as dates) or
   dim_date[date_id] (integer surrogate).
6. Separates legitimately optional FKs (security_id on cash transactions) from
   real integrity problems, with null counts by transaction type.
7. Writes hw05/reports/key_validation.md with PASS / FAIL / REVIEW results and
   a proposed Part A table design.

It is read-only with respect to the data: no CSV is modified, and no rows are
dropped. Every check runs against all rows.

Run:  python hw05/scripts/01_validate_keys.py   (from anywhere)
Exit code: 0 if no FAIL results, 1 if at least one FAIL.
"""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

# --------------------------------------------------------------------------
# Paths (relative to this script, not to the terminal's working directory)
# --------------------------------------------------------------------------
SCRIPT_DIR = Path(__file__).resolve().parent          # hw05/scripts
HW_DIR = SCRIPT_DIR.parent                            # hw05
DATA_DIR = HW_DIR / "data" / "clean"
REPORT_DIR = HW_DIR / "reports"
REPORT_PATH = REPORT_DIR / "key_validation.md"

EXPECTED_ROWS = {
    "dim_advisor": 25,
    "dim_benchmark": 8,
    "dim_client": 2500,
    "dim_date": 1827,
    "dim_security": 500,
    "fact_fees": 122197,
    "fact_portfolio_snapshot": 129547,
    "fact_transactions": 298572,
}

# Candidate primary keys to test. The first entry per table is the proposed PK;
# the others are alternate / natural / composite candidates tested for info.
PK_CANDIDATES = {
    "dim_advisor": [["advisor_id"]],
    "dim_benchmark": [["benchmark_id"], ["ticker_proxy"], ["name"]],
    "dim_client": [["client_id"]],
    "dim_date": [["date_id"], ["date"]],
    "dim_security": [["security_id"], ["ticker"]],
    "fact_fees": [
        ["fee_id"],
        ["client_id", "fee_date", "fee_type"],
        ["client_id", "fee_date"],
    ],
    "fact_portfolio_snapshot": [
        ["snapshot_id"],
        ["client_id", "snapshot_date"],
        ["client_id", "year", "month"],
        ["client_id", "snapshot_date", "account_type"],
    ],
    "fact_transactions": [
        ["txn_id"],
        ["client_id", "txn_date", "txn_type", "security_id"],
    ],
}

# Proposed foreign keys: (child table, child column, parent table, parent column,
# kind).  kind = "required" | "optional_by_txn_type" | "review"
#   required             -> nulls are an integrity FAIL
#   optional_by_txn_type -> nulls are allowed only for non-security txn types
#   review               -> relationship cannot be confirmed from data alone;
#                           reported but flagged for manual review
FK_CANDIDATES = [
    # dimension -> dimension (snowflake links)
    ("dim_client", "advisor_id", "dim_advisor", "advisor_id", "required"),
    ("dim_security", "benchmark_id", "dim_benchmark", "benchmark_id", "required"),
    ("dim_client", "client_since", "dim_date", "date", "review"),
    # fact_fees
    ("fact_fees", "client_id", "dim_client", "client_id", "required"),
    ("fact_fees", "advisor_id", "dim_advisor", "advisor_id", "required"),
    ("fact_fees", "fee_date", "dim_date", "date", "required"),
    # fact_portfolio_snapshot
    ("fact_portfolio_snapshot", "client_id", "dim_client", "client_id", "required"),
    ("fact_portfolio_snapshot", "advisor_id", "dim_advisor", "advisor_id", "required"),
    ("fact_portfolio_snapshot", "benchmark_id", "dim_benchmark", "benchmark_id", "required"),
    ("fact_portfolio_snapshot", "snapshot_date", "dim_date", "date", "required"),
    # fact_transactions
    ("fact_transactions", "client_id", "dim_client", "client_id", "required"),
    ("fact_transactions", "advisor_id", "dim_advisor", "advisor_id", "required"),
    ("fact_transactions", "security_id", "dim_security", "security_id", "optional_by_txn_type"),
    ("fact_transactions", "txn_date", "dim_date", "date", "required"),
]

# Transaction types that must reference a security vs. cash-only types.
SECURITY_TXN_TYPES = {"Buy", "Sell", "Dividend"}
CASH_TXN_TYPES = {"Deposit", "Withdrawal", "Advisory Fee"}

# --------------------------------------------------------------------------
# Result collection
# --------------------------------------------------------------------------
RESULTS: list[dict] = []   # every PASS / FAIL / REVIEW / INFO line


def record(section: str, check: str, status: str, detail: str = "") -> None:
    RESULTS.append({"section": section, "check": check, "status": status, "detail": detail})
    print(f"  [{status:6}] {check}" + (f" -- {detail}" if detail else ""))


def md_table(df: pd.DataFrame) -> str:
    """Render a DataFrame as a GitHub markdown table without extra dependencies."""
    cols = [str(c) for c in df.columns]
    lines = ["| " + " | ".join(cols) + " |", "|" + "|".join(["---"] * len(cols)) + "|"]
    for _, row in df.iterrows():
        cells = [str(v).replace("|", "\\|").replace("\n", " ") for v in row.tolist()]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


# --------------------------------------------------------------------------
# Value normalisation for key comparison
# --------------------------------------------------------------------------
def normalize_key(s: pd.Series) -> pd.Series:
    """Return a string version of key values so 45, 45.0 and '45' compare equal.
    Nulls stay null. Nothing is dropped; the result has the same index."""
    out = s.copy()
    if pd.api.types.is_float_dtype(out):
        non_null = out.dropna()
        if (non_null == non_null.round()).all():
            out = out.astype("Int64")
    out = out.astype("string").str.strip()
    return out


def parse_dates(s: pd.Series) -> pd.Series:
    """Parse to normalized datetime; unparseable values become NaT (counted)."""
    return pd.to_datetime(s, errors="coerce", format="mixed").dt.normalize()


# --------------------------------------------------------------------------
# 1. Load
# --------------------------------------------------------------------------
def load_tables() -> tuple[dict[str, pd.DataFrame], dict[str, pd.DataFrame]]:
    tables, raw = {}, {}
    missing = [t for t in EXPECTED_ROWS if not (DATA_DIR / f"{t}.csv").exists()]
    if missing:
        print(f"ERROR: missing files in {DATA_DIR}: {missing}")
        sys.exit(2)
    for name in EXPECTED_ROWS:
        path = DATA_DIR / f"{name}.csv"
        # Only truly empty cells are treated as null. Text such as "None" or
        # "NA" is kept as a value so nothing is silently re-coded.
        tables[name] = pd.read_csv(path, keep_default_na=False, na_values=[""])
        raw[name] = pd.read_csv(path, dtype=str, keep_default_na=False, na_values=[""])
    return tables, raw


# --------------------------------------------------------------------------
# 2. Profile
# --------------------------------------------------------------------------
def profile(tables, raw) -> list[str]:
    print("\n=== 1. TABLE PROFILE ===")
    md = ["## 1. Table profile\n"]
    summary = []
    for name, df in tables.items():
        exp = EXPECTED_ROWS[name]
        status = "PASS" if len(df) == exp else "FAIL"
        record("Row counts", f"{name} row count = {len(df):,} (expected {exp:,})", status)
        summary.append({"table": name, "rows": f"{len(df):,}", "expected": f"{exp:,}",
                        "columns": df.shape[1], "result": status})

    md.append(md_table(pd.DataFrame(summary)) + "\n")

    for name, df in tables.items():
        print(f"\n--- {name}: {len(df):,} rows x {df.shape[1]} columns")
        rows = []
        for col in df.columns:
            nulls = int(df[col].isna().sum())
            note = ""
            # Flag numeric inference that would lose leading zeros (e.g. ZIP codes).
            if pd.api.types.is_numeric_dtype(df[col]):
                r = raw[name][col].dropna()
                lz = int(r.str.match(r"^0\d").sum())
                if lz:
                    note = f"{lz:,} raw values have leading zeros; read as text in modeling"
            print(f"    {col:<24} {str(df[col].dtype):<10} nulls={nulls:<7} {note}")
            rows.append({"column": col, "inferred dtype": str(df[col].dtype),
                         "nulls": f"{nulls:,}", "distinct": f"{df[col].nunique(dropna=True):,}",
                         "note": note})
        md.append(f"### {name} ({len(df):,} rows)\n")
        md.append(md_table(pd.DataFrame(rows)) + "\n")
    return md


# --------------------------------------------------------------------------
# 3. Primary keys
# --------------------------------------------------------------------------
def check_pks(tables) -> tuple[list[str], dict[str, list[str]]]:
    print("\n=== 2. PRIMARY KEY CANDIDATES ===")
    rows, chosen = [], {}
    for name, candidates in PK_CANDIDATES.items():
        df = tables[name]
        for i, cols in enumerate(candidates):
            missing = [c for c in cols if c not in df.columns]
            label = f"{name} ({', '.join(cols)})"
            role = "Proposed PK" if i == 0 else "Alternate / composite candidate"
            if missing:
                record("Primary keys", label, "REVIEW", f"column(s) not found: {missing}")
                rows.append({"table": name, "candidate": ", ".join(cols), "role": role,
                             "rows with null in key": "-", "duplicate rows": "-",
                             "result": "REVIEW"})
                continue
            null_rows = int(df[cols].isna().any(axis=1).sum())
            dup_rows = int(df.duplicated(subset=cols, keep=False).sum())
            unique = null_rows == 0 and dup_rows == 0
            if i == 0:
                status = "PASS" if unique else "FAIL"
                if unique:
                    chosen[name] = cols
            else:
                # Alternates are informational: not unique is a finding, not a failure.
                status = "PASS" if unique else "INFO"
            detail = f"nulls={null_rows:,}, rows involved in duplicates={dup_rows:,}"
            record("Primary keys", f"{role}: {label}", status, detail)
            rows.append({"table": name, "candidate": ", ".join(cols), "role": role,
                         "rows with null in key": f"{null_rows:,}",
                         "duplicate rows": f"{dup_rows:,}",
                         "result": "UNIQUE - " + status if unique else "NOT UNIQUE - " + status})
    md = ["## 2. Primary key tests\n",
          "Every candidate was tested; no ID column was assumed unique. "
          "`duplicate rows` counts every row that shares its key with another row. "
          "Alternate candidates that are not unique are marked INFO (a finding, not a failure).\n",
          md_table(pd.DataFrame(rows)) + "\n"]
    return md, chosen


# --------------------------------------------------------------------------
# 4/5/6. Foreign keys and date matching
# --------------------------------------------------------------------------
def date_match_test(child: pd.Series, dim_date: pd.DataFrame) -> dict:
    """Compare a child date column against dim_date[date] (parsed) and dim_date[date_id]."""
    non_null = child.dropna()
    parsed_child = parse_dates(non_null)
    unparseable = int(parsed_child.isna().sum())
    dim_dates = set(parse_dates(dim_date["date"]).dropna())
    match_date = int(parsed_child.isin(dim_dates).sum())

    # Does the raw value look like an integer surrogate key matching date_id?
    as_num = pd.to_numeric(non_null, errors="coerce")
    dim_ids = set(pd.to_numeric(dim_date["date_id"], errors="coerce").dropna().astype(int))
    match_id = int(as_num.dropna().astype(int).isin(dim_ids).sum()) if as_num.notna().any() else 0

    unmatched = parsed_child[~parsed_child.isin(dim_dates)]
    return {
        "non_null": len(non_null),
        "unparseable": unparseable,
        "match_date": match_date,
        "match_date_id": match_id,
        "child_min": parsed_child.min(),
        "child_max": parsed_child.max(),
        "unmatched_distinct": int(unmatched.nunique()),
        "unmatched_rows": int(len(unmatched)),
        "unmatched_sample": sorted({str(d.date()) if pd.notna(d) else "unparseable"
                                    for d in unmatched})[:10],
    }


def check_fks(tables) -> tuple[list[str], list[dict]]:
    print("\n=== 3. FOREIGN KEYS ===")
    rows, date_rows, fk_results = [], [], []
    dim_date = tables["dim_date"]
    dd_parsed = parse_dates(dim_date["date"])
    print(f"  dim_date range: {dd_parsed.min().date()} to {dd_parsed.max().date()}, "
          f"{dd_parsed.nunique():,} distinct dates")

    for child_t, child_c, parent_t, parent_c, kind in FK_CANDIDATES:
        cdf, pdf = tables[child_t], tables[parent_t]
        label = f"{child_t}[{child_c}] -> {parent_t}[{parent_c}]"
        if child_c not in cdf.columns or parent_c not in pdf.columns:
            record("Foreign keys", label, "REVIEW", "column not found")
            continue

        child = cdf[child_c]
        null_ct = int(child.isna().sum())
        non_null_ct = int(child.notna().sum())
        parent_unique = bool(pdf[parent_c].notna().all() and pdf[parent_c].is_unique)

        is_date = parent_t == "dim_date" and parent_c == "date"
        if is_date:
            dm = date_match_test(child, dim_date)
            unmatched_rows = dm["unmatched_rows"]
            unmatched_distinct = dm["unmatched_distinct"]
            sample = dm["unmatched_sample"]
            date_rows.append({
                "column": f"{child_t}[{child_c}]",
                "non-null": f"{dm['non_null']:,}",
                "unparseable": f"{dm['unparseable']:,}",
                "match dim_date[date]": f"{dm['match_date']:,}",
                "match dim_date[date_id]": f"{dm['match_date_id']:,}",
                "range": f"{dm['child_min'].date()} to {dm['child_max'].date()}",
                "conclusion": ("joins on dim_date[date]"
                               if dm["match_date"] == dm["non_null"] else
                               "joins on dim_date[date_id]"
                               if dm["match_date_id"] == dm["non_null"] and dm["non_null"] else
                               "PARTIAL / no clean match - review"),
            })
        else:
            c_norm = normalize_key(child)
            p_vals = set(normalize_key(pdf[parent_c]).dropna())
            mask = c_norm.notna() & ~c_norm.isin(p_vals)
            unmatched_rows = int(mask.sum())
            unmatched_distinct = int(c_norm[mask].nunique())
            sample = sorted(c_norm[mask].unique().tolist())[:10]

        # Decide status
        notes = []
        if not parent_unique:
            status = "FAIL"
            notes.append("referenced column is NOT unique")
        elif kind == "review":
            status = "PASS" if unmatched_rows == 0 and null_ct == 0 else "REVIEW"
            if unmatched_rows:
                notes.append("values fall outside dim_date; treat as an attribute or "
                             "extend the calendar - instructor decision")
        elif unmatched_rows > 0:
            status = "FAIL"
            notes.append("orphan values found")
        elif null_ct > 0 and kind == "required":
            status = "FAIL"
            notes.append("nulls in a required FK")
        elif null_ct > 0 and kind == "optional_by_txn_type":
            status = "PASS"
            notes.append("nulls evaluated separately by txn_type (section 4)")
        else:
            status = "PASS"

        detail = (f"non-null={non_null_ct:,}, null={null_ct:,}, unmatched rows={unmatched_rows:,} "
                  f"({unmatched_distinct:,} distinct), parent unique={parent_unique}")
        if sample:
            detail += f", sample unmatched={sample}"
        record("Foreign keys", label, status, detail + ("; " + "; ".join(notes) if notes else ""))

        r = {"child table": child_t, "FK column": child_c,
             "references": f"{parent_t}[{parent_c}]", "type": kind,
             "non-null rows": f"{non_null_ct:,}", "null rows": f"{null_ct:,}",
             "unmatched non-null rows": f"{unmatched_rows:,}",
             "unmatched distinct": f"{unmatched_distinct:,}",
             "referenced col unique": "Yes" if parent_unique else "No",
             "result": status,
             "notes": "; ".join(notes) + (f" sample: {sample}" if sample else "")}
        rows.append(r)
        fk_results.append(r)

    md = ["## 3. Foreign key tests\n",
          "All fact-to-dimension, dimension-to-dimension, and date references. "
          "Key values are compared after normalising numeric formatting (e.g. `45.0` vs `45`); "
          "dates are compared as parsed calendar dates, not as text.\n",
          md_table(pd.DataFrame(rows)) + "\n",
          "### 3a. Date columns vs. dim_date[date] and dim_date[date_id]\n",
          f"dim_date covers {dd_parsed.min().date()} to {dd_parsed.max().date()} "
          f"({dd_parsed.nunique():,} distinct dates, {len(dim_date):,} rows).\n",
          md_table(pd.DataFrame(date_rows)) + "\n"]
    return md, fk_results


# --------------------------------------------------------------------------
# 7. Optional FK: security_id by transaction type
# --------------------------------------------------------------------------
def check_txn_optional(tables) -> list[str]:
    print("\n=== 4. OPTIONAL FK: fact_transactions[security_id] BY txn_type ===")
    t = tables["fact_transactions"]
    cols = [c for c in ["security_id", "shares", "price"] if c in t.columns]
    rows = []
    for txn_type, g in t.groupby("txn_type", dropna=False):
        n = len(g)
        sec_null = int(g["security_id"].isna().sum())
        if txn_type in SECURITY_TXN_TYPES:
            expected = "security_id required"
            status = "PASS" if sec_null == 0 else "FAIL"
        elif txn_type in CASH_TXN_TYPES:
            expected = "security_id not applicable (cash)"
            status = "PASS" if sec_null == n else "REVIEW"
        else:
            expected = "unknown type"
            status = "REVIEW"
        record("Optional FK", f"txn_type={txn_type}: {n:,} rows, security_id null={sec_null:,}",
               status, expected)
        row = {"txn_type": txn_type, "rows": f"{n:,}"}
        for c in cols:
            row[f"{c} null"] = f"{int(g[c].isna().sum()):,}"
        row.update({"expectation": expected, "result": status})
        rows.append(row)
    return ["## 4. Optional FK: security_id by transaction type\n",
            "Nulls in `security_id` are legitimate when the transaction is cash-only "
            "(Deposit, Withdrawal, Advisory Fee). A null on a Buy/Sell/Dividend is an "
            "integrity FAIL. A cash type that *does* carry a security, or any unrecognised "
            "type, is flagged REVIEW. In Power BI, null security rows simply will not relate "
            "to dim_security (they appear under a blank member) - no rows need to be removed.\n",
            md_table(pd.DataFrame(rows)) + "\n"]


# --------------------------------------------------------------------------
# Extra consistency checks that cannot be settled by the data alone
# --------------------------------------------------------------------------
def check_consistency(tables) -> list[str]:
    print("\n=== 5. CROSS-TABLE CONSISTENCY (manual review items) ===")
    md = ["## 5. Cross-table consistency (manual review)\n",
          "These do not break referential integrity, but they affect how the model "
          "should be interpreted. They are reported, not 'fixed'.\n"]
    client_adv = tables["dim_client"].set_index("client_id")["advisor_id"]
    rows = []
    for ft in ["fact_fees", "fact_portfolio_snapshot", "fact_transactions"]:
        f = tables[ft]
        current = f["client_id"].map(client_adv)
        diff = int((current.notna() & (current != f["advisor_id"])).sum())
        status = "PASS" if diff == 0 else "REVIEW"
        record("Consistency", f"{ft}: advisor_id differs from dim_client.advisor_id",
               status, f"{diff:,} rows")
        rows.append({"check": f"{ft}[advisor_id] vs dim_client[advisor_id]",
                     "rows differing": f"{diff:,}", "result": status,
                     "interpretation": "fact stores advisor at time of event; keep the fact's "
                                       "advisor_id as its own FK to dim_advisor"
                                       if diff else "consistent"})
    if "is_post_departure_txn" in tables["fact_transactions"].columns:
        n = int((tables["fact_transactions"]["is_post_departure_txn"] == 1).sum())
        record("Consistency", "fact_transactions rows flagged is_post_departure_txn=1",
               "REVIEW" if n else "PASS", f"{n:,} rows")
        rows.append({"check": "fact_transactions[is_post_departure_txn] = 1",
                     "rows differing": f"{n:,}", "result": "REVIEW" if n else "PASS",
                     "interpretation": "business flag from source; confirm meaning with instructor"})
    s = tables["fact_portfolio_snapshot"]
    if {"year", "month", "snapshot_date"} <= set(s.columns):
        d = parse_dates(s["snapshot_date"])
        bad = int(((d.dt.year != s["year"]) | (d.dt.month != s["month"])).sum())
        status = "PASS" if bad == 0 else "FAIL"
        record("Consistency", "snapshot year/month agree with snapshot_date", status, f"{bad:,} rows differ")
        rows.append({"check": "fact_portfolio_snapshot year/month vs snapshot_date",
                     "rows differing": f"{bad:,}", "result": status,
                     "interpretation": "redundant columns; use dim_date for year/month in reports"})
    sec = tables["dim_security"]
    # Snapshot benchmark vs security benchmark is a separate role: flag it.
    rows.append({"check": "fact_portfolio_snapshot[benchmark_id] and dim_security[benchmark_id] "
                          "both reference dim_benchmark",
                 "rows differing": "-", "result": "REVIEW",
                 "interpretation": "two paths to dim_benchmark; in Power BI keep one active "
                                   "relationship and make the other inactive (or role-play)"})
    record("Consistency", "two relationship paths to dim_benchmark", "REVIEW",
           f"snapshot (direct) and dim_security ({sec['benchmark_id'].nunique()} benchmarks)")
    md.append(md_table(pd.DataFrame(rows)) + "\n")
    return md


# --------------------------------------------------------------------------
# Proposed Part A design table
# --------------------------------------------------------------------------
def proposed_design(tables, chosen_pk, fk_results) -> list[str]:
    rows = []
    for name in EXPECTED_ROWS:
        ttype = "Fact" if name.startswith("fact_") else "Dimension"
        pk = ", ".join(chosen_pk.get(name, [])) or "NONE VERIFIED - review"
        fks = [r for r in fk_results if r["child table"] == name]
        fk_txt = "<br>".join(
            f"{r['FK column']} -> {r['references']}"
            + (" (optional: null for cash txns)" if r["type"] == "optional_by_txn_type" else "")
            + (" (REVIEW)" if r["result"] == "REVIEW" else "")
            + (" (FAIL)" if r["result"] == "FAIL" else "")
            for r in fks) or "-"
        grain = {
            "fact_fees": "one row per fee charged (fee_id)",
            "fact_portfolio_snapshot": "one row per portfolio snapshot (snapshot_id)",
            "fact_transactions": "one row per transaction (txn_id)",
        }.get(name, "one row per " + name.replace("dim_", ""))
        rows.append({"table": name, "table type": ttype, "grain": grain,
                     "primary key": pk, "rows": f"{len(tables[name]):,}",
                     "foreign keys (exact referenced column)": fk_txt})
    return ["## 6. Proposed Part A table design\n",
            "Fact date columns join to **dim_date[date]** (a calendar date), not to "
            "dim_date[date_id]; see section 3a for the evidence. `dim_client[client_since]` "
            "is listed as REVIEW if it falls outside the dim_date calendar - it is best kept as a "
            "client attribute unless the instructor asks for a role-playing date.\n",
            md_table(pd.DataFrame(rows)) + "\n"]


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------
def main() -> int:
    print(f"Data folder:   {DATA_DIR}")
    print(f"Report output: {REPORT_PATH}")
    tables, raw = load_tables()

    md = ["# HW5 Part A - Key Validation Report\n",
          f"Generated {datetime.now():%Y-%m-%d %H:%M} by `scripts/01_validate_keys.py`. "
          "Source CSVs were read only; no rows were dropped or modified.\n"]
    body = []
    body += profile(tables, raw)
    pk_md, chosen = check_pks(tables)
    body += pk_md
    fk_md, fk_results = check_fks(tables)
    body += fk_md
    body += check_txn_optional(tables)
    body += check_consistency(tables)
    design = proposed_design(tables, chosen, fk_results)

    res = pd.DataFrame(RESULTS)
    counts = res["status"].value_counts().to_dict()
    overall = "FAIL" if counts.get("FAIL", 0) else "PASS"
    summary = [f"## Summary: **{overall}**\n",
               f"PASS: {counts.get('PASS', 0)} | FAIL: {counts.get('FAIL', 0)} | "
               f"REVIEW: {counts.get('REVIEW', 0)} | INFO: {counts.get('INFO', 0)}\n",
               "- **PASS** - check met.\n- **FAIL** - integrity problem in the data.\n"
               "- **REVIEW** - cannot be settled from the data alone; needs a human/instructor decision.\n"
               "- **INFO** - alternate key candidate that is not unique (expected finding).\n"]
    flagged = res[res["status"].isin(["FAIL", "REVIEW"])]
    if len(flagged):
        summary.append("### Items needing attention\n")
        summary.append(md_table(flagged[["status", "section", "check", "detail"]]) + "\n")

    md += summary + design + body
    md += ["## 7. Full check log\n", md_table(res[["section", "check", "status", "detail"]]) + "\n"]

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text("\n".join(md), encoding="utf-8")

    print("\n=== SUMMARY ===")
    print(f"  Overall: {overall}  |  " + ", ".join(f"{k}={v}" for k, v in sorted(counts.items())))
    print(f"  Report written to {REPORT_PATH}")
    return 1 if overall == "FAIL" else 0


if __name__ == "__main__":
    sys.exit(main())
