"""
HW06 Part D - Edge-case tests for Measure 9: AUM-Weighted Alpha.

Two tests, both run on the real clean data:

  TEST 1 - Suspect-return exclusion (December 2024; firm and each client tier)
      Alpha excluding suspect rows (the measure as written) vs. alpha including
      them, plus the number of suspect rows on the latest snapshot date.
      Demonstrates that the is_return_suspect = 0 filter is active and how much
      it moves the result.

  TEST 2 - All-suspect latest snapshot (one real client, year 2024)
      A client whose latest 2024 snapshot is flagged suspect. The DAX picks the
      latest date BEFORE removing suspect rows, so the measure should return
      BLANK and must NOT fall back to the client's earlier valid snapshot.
      A client whose latest 2024 snapshot is valid is used as a control.

How the measure is evaluated
  The alpha under test is Model.aum_weighted_alpha from
  hw06/scripts/01_reconcile_measures.py - the same code that reconciled 113/113
  rows against Power BI. That file is loaded read-only (nothing in it is
  changed). The "including suspect rows" figure is a test-only variant defined
  in THIS file; it is not a Power BI measure and does not change any measure.

Data safety
  The clean CSVs in hw04/data/clean/ are only read. Every filter (tier,
  month, single client) is applied to in-memory copies.

Output
  hw06/reports/alpha_edge_tests.csv
      test_id,test_name,slice,check,expected,actual,result,demonstrates
  result is PASS / FAIL / INFO / CANNOT_PERFORM / NOT_AVAILABLE.
  The console also prints DAX queries for repeating both tests in Power BI's
  DAX query view (query-scoped; they do not edit the saved measures).

Exit code: 0 if no FAIL rows, 1 if any FAIL, 2 if the tests could not start.

Run:  python hw06/scripts/03_test_alpha_edge_cases.py
"""

from __future__ import annotations

import csv
import importlib.util
import sys
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
RECONCILE_SCRIPT = REPO_ROOT / "hw06" / "scripts" / "01_reconcile_measures.py"
PBI_VALUES_PATH = REPO_ROOT / "hw06" / "reports" / "powerbi_values.csv"
OUTPUT_PATH = REPO_ROOT / "hw06" / "reports" / "alpha_edge_tests.csv"

TEST_YEAR = 2024
TEST_MONTH = 12
TIERS = ["HNW", "Retail", "UHNW"]
EXACT_TOL = 1e-9          # same-data, same-formula recomputations

# Documented values from hw06/powerbi/measures.md, Part C Question C
# (Dec 1, 2024 snapshot). Percentages there are rounded to 2 decimals of a
# percent, so they are checked to +/- half of that rounding step.
QC_TOTAL_ROWS = 2325
QC_SUSPECT_ROWS = 148
QC_ALPHA_EXCLUDED = 0.0145
QC_ALPHA_INCLUDED = 0.0167
QC_ROUNDING_TOL = 0.00005

ROWS: list[dict] = []


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def load_reconcile_module():
    """Load 01_reconcile_measures.py as a module without running its main()."""
    if not RECONCILE_SCRIPT.exists():
        print(f"ERROR: {RECONCILE_SCRIPT.relative_to(REPO_ROOT)} not found.")
        sys.exit(2)
    spec = importlib.util.spec_from_file_location("reconcile01", RECONCILE_SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod          # required by @dataclass in 01
    spec.loader.exec_module(mod)
    return mod


def is_blank(v) -> bool:
    if v is None:
        return True
    try:
        return bool(pd.isna(v))
    except (TypeError, ValueError):
        return False


def fmt(v) -> str:
    if is_blank(v):
        return ""
    if isinstance(v, pd.Timestamp):
        return str(v.date())
    return repr(float(v)) if isinstance(v, float) else str(v)


def record(test_id, test_name, slice_label, check, expected, actual, result, demonstrates):
    ROWS.append({"test_id": test_id, "test_name": test_name, "slice": slice_label,
                 "check": check, "expected": fmt(expected) if not isinstance(expected, str) else expected,
                 "actual": fmt(actual), "result": result, "demonstrates": demonstrates})


def close(a, b, tol) -> bool:
    return (not is_blank(a)) and (not is_blank(b)) and abs(float(a) - float(b)) <= tol


def classify(alpha, mod):
    """Alpha Signal rule from measures.md, using 01's thresholds."""
    if is_blank(alpha):
        return None
    if alpha >= mod.ALPHA_UPPER:
        return "Outperforming"
    if alpha <= mod.ALPHA_LOWER:
        return "Lagging"
    return "In line"


def alpha_including_suspects(model, ctx):
    """TEST-ONLY variant: same as AUM-Weighted Alpha but WITHOUT the
    is_return_suspect = 0 filter. Same last-date rule (LASTNONBLANK over
    dim_date with COUNTROWS of the snapshot table)."""
    s = model.snaps(ctx)
    last = s.loc[s["snapshot_date"].isin(model.all_dates), "snapshot_date"].max()
    if pd.isna(last):
        return None, None, 0, 0
    rows = s[s["snapshot_date"] == last]
    num = (rows["aum"] * rows["active_alpha_ytd"])
    num = None if num.notna().sum() == 0 else float(num.sum())
    den = None if rows["aum"].notna().sum() == 0 else float(rows["aum"].sum())
    alpha = None if (num is None or den is None or den == 0) else num / den
    n_suspect = int(rows["is_return_suspect"].eq(1).sum())
    return alpha, last, len(rows), n_suspect


def load_pbi_alpha() -> dict:
    """Reconciled Power BI alpha values (Year=2024 slices) if available."""
    out = {}
    if not PBI_VALUES_PATH.exists():
        return out
    with open(PBI_VALUES_PATH, newline="", encoding="utf-8-sig") as fh:
        for r in csv.DictReader(fh):
            if r["measure"] == "AUM-Weighted Alpha" and r["value"].strip() != "":
                out[r["slice"]] = float(r["value"])
    return out


# ---------------------------------------------------------------------------
# TEST 1
# ---------------------------------------------------------------------------
def test1(mod, data):
    T = "T1"
    NAME = "Suspect-return exclusion (Dec 2024)"
    model = mod.Model(data)
    dd = data["dim_date"]
    dec_dates = pd.DatetimeIndex(dd.loc[(dd["year"] == TEST_YEAR) & (dd["month"] == TEST_MONTH), "date"])
    pbi = load_pbi_alpha()
    totals = {}

    for tier in [None] + TIERS:
        label = f"Month={TEST_YEAR}-{TEST_MONTH:02d}" + ("" if tier is None else f"|Tier={tier}")
        ctx = mod.Context(label, dates=dec_dates, tier=tier)

        excl = model.aum_weighted_alpha(ctx)                       # measure under test
        incl, last, n_rows, n_susp = alpha_including_suspects(model, ctx)
        totals[tier] = (n_rows, n_susp)

        record(T, NAME, label, "latest snapshot date in context", "", last, "INFO",
               "Date chosen by LASTNONBLANK; suspect rows count when choosing it.")
        record(T, NAME, label, "rows on latest date", "", n_rows, "INFO", "")
        record(T, NAME, label, "suspect rows on latest date (is_return_suspect = 1)", "",
               n_susp, "INFO", "")
        record(T, NAME, label, "alpha EXCLUDING suspect rows (measure as written)", "", excl,
               "INFO", "")
        record(T, NAME, label, "alpha INCLUDING suspect rows (test-only variant)", "", incl,
               "INFO", "")
        diff = None if (is_blank(excl) or is_blank(incl)) else incl - excl
        record(T, NAME, label, "difference (including - excluding)", "", diff, "INFO", "")

        # Check A - independent direct recompute of the excluded figure
        s = model.snaps(ctx)
        valid = s[(s["snapshot_date"] == last) & s["is_return_suspect"].fillna(0).eq(0)]
        direct = float((valid["aum"] * valid["active_alpha_ytd"]).sum() / valid["aum"].sum()) \
            if len(valid) and valid["aum"].sum() != 0 else None
        record(T, NAME, label, "check A: measure equals direct pandas recompute", direct, excl,
               "PASS" if close(direct, excl, EXACT_TOL) else "FAIL",
               "The measure code computes SUM(aum*alpha)/SUM(aum) over valid rows on the last date.")

        # Check B - the filter changes the result exactly when suspect rows exist
        if n_susp > 0:
            ok = (diff is not None) and abs(diff) > 0
            record(T, NAME, label, "check B: suspect rows present -> including them changes alpha",
                   "including != excluding", diff, "PASS" if ok else "FAIL",
                   "The is_return_suspect = 0 filter is active and affects the result.")
        else:
            ok = (diff is not None) and abs(diff) <= EXACT_TOL
            record(T, NAME, label, "check B: no suspect rows -> including them changes nothing",
                   "including == excluding", diff, "PASS" if ok else "FAIL",
                   "With nothing to exclude the filter must be neutral.")

        # Check C - Dec 2024 context resolves to the same date as the Year=2024
        # slice, so it must equal the reconciled Power BI value for that slice.
        pbi_label = f"Year={TEST_YEAR}" + ("" if tier is None else f"|Tier={tier}")
        if pbi_label not in pbi:
            record(T, NAME, label, f"check C: equals reconciled Power BI value ({pbi_label})",
                   "", excl, "NOT_AVAILABLE", "powerbi_values.csv value not found.")
        else:
            year_ctx = mod.Context(pbi_label + "::yearcheck",
                                   dates=pd.DatetimeIndex(dd.loc[dd["year"] == TEST_YEAR, "date"]),
                                   tier=tier)
            _, year_last, _, _ = alpha_including_suspects(model, year_ctx)
            same_date = year_last == last
            ok = same_date and close(pbi[pbi_label], excl, mod.RATIO_TOL)
            record(T, NAME, label, f"check C: equals reconciled Power BI value ({pbi_label})",
                   pbi[pbi_label], excl, "PASS" if ok else "FAIL",
                   "Links this test to the Power BI reconciliation"
                   + ("" if same_date else f" - WARNING: Year slice last date {year_last} differs"))

    # Check D - tiers add up to the firm on the latest date
    firm_rows, firm_susp = totals[None]
    tier_rows = sum(totals[t][0] for t in TIERS)
    tier_susp = sum(totals[t][1] for t in TIERS)
    record(T, NAME, "tiers vs firm", "check D: tier row counts sum to firm", firm_rows, tier_rows,
           "PASS" if tier_rows == firm_rows else "FAIL",
           "Tier filter partitions the latest snapshot with no rows lost or double-counted.")
    record(T, NAME, "tiers vs firm", "check D: tier suspect counts sum to firm", firm_susp,
           tier_susp, "PASS" if tier_susp == firm_susp else "FAIL", "")

    # Check E - documented Question C figures (firm level)
    firm_label = f"Month={TEST_YEAR}-{TEST_MONTH:02d}"
    firm_ctx = mod.Context(firm_label, dates=dec_dates)
    excl = model.aum_weighted_alpha(firm_ctx)
    incl, _, _, _ = alpha_including_suspects(model, firm_ctx)
    qc = "Matches the figure documented in measures.md Question C."
    record(T, NAME, firm_label, "check E: rows on latest date = Question C", QC_TOTAL_ROWS,
           firm_rows, "PASS" if firm_rows == QC_TOTAL_ROWS else "FAIL", qc)
    record(T, NAME, firm_label, "check E: suspect rows = Question C", QC_SUSPECT_ROWS,
           firm_susp, "PASS" if firm_susp == QC_SUSPECT_ROWS else "FAIL", qc)
    record(T, NAME, firm_label, "check E: alpha excluding = Question C (1.45%, rounded)",
           QC_ALPHA_EXCLUDED, excl,
           "PASS" if close(QC_ALPHA_EXCLUDED, excl, QC_ROUNDING_TOL) else "FAIL", qc)
    record(T, NAME, firm_label, "check E: alpha including = Question C (1.67%, rounded)",
           QC_ALPHA_INCLUDED, incl,
           "PASS" if close(QC_ALPHA_INCLUDED, incl, QC_ROUNDING_TOL) else "FAIL", qc)


# ---------------------------------------------------------------------------
# TEST 2
# ---------------------------------------------------------------------------
def client_model(mod, data, client_id):
    """Model whose snapshot table holds one client only (in-memory copy).
    Equivalent to the Power BI filter dim_client[client_id] = client_id."""
    sub = dict(data)
    sub["snap"] = data["snap"][data["snap"]["client_id"] == client_id].copy()
    return mod.Model(sub)


def test2(mod, data):
    T = "T2"
    NAME = "All-suspect latest snapshot (single client, 2024)"
    dd = data["dim_date"]
    year_dates = pd.DatetimeIndex(dd.loc[dd["year"] == TEST_YEAR, "date"])
    snap = data["snap"]
    s24 = snap[snap["snapshot_date"].isin(year_dates)]

    if s24.empty:
        record(T, NAME, "", "find test client", "", "", "CANNOT_PERFORM",
               f"No snapshot rows in {TEST_YEAR}.")
        return None, None

    client_last = s24.groupby("client_id")["snapshot_date"].transform("max")
    latest = s24[s24["snapshot_date"] == client_last]
    suspect_latest = latest[latest["is_return_suspect"].eq(1)]
    valid_rows = s24[s24["is_return_suspect"].fillna(0).eq(0)
                     & s24["aum"].notna() & s24["active_alpha_ytd"].notna()]

    # Selection rule (deterministic):
    #   lowest client_id whose latest 2024 snapshot is suspect AND who has an
    #   earlier valid 2024 snapshot (so a fallback would return a number and the
    #   test can tell BLANK apart from a fallback). If no such client exists,
    #   use the lowest client_id with a suspect latest snapshot and say so.
    earlier_valid = valid_rows.merge(suspect_latest[["client_id", "snapshot_date"]]
                                     .rename(columns={"snapshot_date": "latest_date"}),
                                     on="client_id")
    earlier_valid = earlier_valid[earlier_valid["snapshot_date"] < earlier_valid["latest_date"]]
    strong = sorted(earlier_valid["client_id"].unique())

    record(T, NAME, "selection", "clients whose latest 2024 snapshot is suspect", "",
           suspect_latest["client_id"].nunique(), "INFO", "")
    record(T, NAME, "selection", "... of which also have an earlier valid 2024 snapshot", "",
           len(strong), "INFO", "")

    if strong:
        test_client, rule_note = int(strong[0]), \
            "lowest client_id with suspect latest 2024 snapshot and an earlier valid one"
    elif len(suspect_latest):
        test_client, rule_note = int(suspect_latest["client_id"].min()), \
            ("lowest client_id with suspect latest 2024 snapshot; NO earlier valid "
             "snapshot exists, so a fallback could not be observed")
    else:
        record(T, NAME, "selection", "find test client", "", "", "CANNOT_PERFORM",
               f"No client has a suspect latest snapshot in {TEST_YEAR}; test not possible.")
        test_client, rule_note = None, ""

    # Control: lowest client_id whose latest 2024 snapshot is valid.
    control_rows = latest[latest["is_return_suspect"].fillna(0).eq(0)
                          & latest["aum"].notna() & latest["active_alpha_ytd"].notna()
                          & latest["aum"].ne(0)]
    control_client = int(control_rows["client_id"].min()) if len(control_rows) else None

    # ---- suspect client --------------------------------------------------
    if test_client is not None:
        label = f"Year={TEST_YEAR}|client_id={test_client}"
        m = client_model(mod, data, test_client)
        ctx = mod.Context(label, dates=year_dates)
        row = latest[latest["client_id"] == test_client].iloc[0]
        record(T, NAME, label, "selected client (rule)", "", test_client, "INFO", rule_note)
        record(T, NAME, label, "client's latest 2024 snapshot date", "", row["snapshot_date"],
               "INFO", "")
        record(T, NAME, label, "is_return_suspect on that row", 1, int(row["is_return_suspect"]),
               "INFO", "")
        record(T, NAME, label, "active_alpha_ytd on that (excluded) row", "",
               float(row["active_alpha_ytd"]), "INFO", "Shows why it is flagged (|alpha| > 0.5).")

        fb = earlier_valid[earlier_valid["client_id"] == test_client]
        fb_val = None
        if len(fb):
            fb_row = fb.sort_values("snapshot_date").iloc[-1]
            fb_val = float(fb_row["active_alpha_ytd"])
            record(T, NAME, label, "value a FALLBACK would return (latest earlier valid row)",
                   "", fb_val, "INFO", f"From snapshot {fb_row['snapshot_date'].date()}.")

        alpha = m.aum_weighted_alpha(ctx)
        signal = m.alpha_signal(ctx)
        incl, _, _, _ = alpha_including_suspects(m, ctx)

        record(T, NAME, label, "check F: AUM-Weighted Alpha is BLANK", "BLANK", alpha,
               "PASS" if is_blank(alpha) else "FAIL",
               "Latest date is chosen before suspect rows are removed; nothing valid remains.")
        if fb_val is not None:
            no_fb = is_blank(alpha) or not close(alpha, fb_val, EXACT_TOL)
            record(T, NAME, label, "check G: result is NOT the earlier-snapshot fallback value",
                   f"not {fb_val!r}", alpha, "PASS" if no_fb else "FAIL",
                   "The measure does not silently report stale alpha.")
        record(T, NAME, label, "check H: Alpha Signal is BLANK", "BLANK", signal,
               "PASS" if is_blank(signal) else "FAIL",
               "ISBLANK branch of the SWITCH returns BLANK, not a classification.")
        record(T, NAME, label, "check I: same client INCLUDING suspect rows is not blank",
               "non-blank", incl, "PASS" if not is_blank(incl) else "FAIL",
               "BLANK is caused by the suspect filter, not by missing data.")

    # ---- control client --------------------------------------------------
    if control_client is None:
        record(T, NAME, "control", "find control client", "", "", "CANNOT_PERFORM",
               f"No client has a valid latest snapshot in {TEST_YEAR}.")
    else:
        label = f"Year={TEST_YEAR}|client_id={control_client}"
        m = client_model(mod, data, control_client)
        ctx = mod.Context(label, dates=year_dates)
        row = latest[latest["client_id"] == control_client].iloc[0]
        exp_alpha = float(row["active_alpha_ytd"])
        alpha = m.aum_weighted_alpha(ctx)
        signal = m.alpha_signal(ctx)
        record(T, NAME, label, "control client (lowest client_id with valid latest 2024 snapshot)",
               "", control_client, "INFO", "")
        record(T, NAME, label, "control: latest 2024 snapshot date", "", row["snapshot_date"],
               "INFO", "")
        record(T, NAME, label, "check J: control alpha = its latest row's active_alpha_ytd",
               exp_alpha, alpha, "PASS" if close(exp_alpha, alpha, EXACT_TOL) else "FAIL",
               "With one valid row, the AUM weight cancels and alpha is that row's value.")
        exp_sig = classify(exp_alpha, mod)
        record(T, NAME, label, "check K: control Alpha Signal matches the threshold rule",
               exp_sig, signal, "PASS" if signal == exp_sig else "FAIL",
               "Classification works on a non-blank single-client result.")

    return test_client, control_client


# ---------------------------------------------------------------------------
# Power BI DAX queries (printed for manual confirmation; nothing is saved)
# ---------------------------------------------------------------------------
LAST_DATE_DAX = """MAXX(
            LASTNONBLANK(dim_date[date], CALCULATE(COUNTROWS(fact_portfolio_snapshot))),
            dim_date[date])"""


def print_dax(test_client, control_client):
    print("\n" + "=" * 78)
    print("OPTIONAL: repeat in Power BI Desktop > DAX query view (query-scoped only;")
    print("these do not create or edit saved measures).")
    print("=" * 78)
    print(f"""
-- TEST 1: Dec 2024, firm and tiers
DEFINE
    MEASURE fact_portfolio_snapshot[T1 Alpha Incl Suspect] =
        VAR LastSnapshotDate = {LAST_DATE_DAX}
        VAR AllRows = CALCULATETABLE(fact_portfolio_snapshot, dim_date[date] = LastSnapshotDate)
        RETURN DIVIDE(
            SUMX(AllRows, fact_portfolio_snapshot[aum] * fact_portfolio_snapshot[active_alpha_ytd]),
            SUMX(AllRows, fact_portfolio_snapshot[aum]))
    MEASURE fact_portfolio_snapshot[T1 Suspect Rows] =
        VAR LastSnapshotDate = {LAST_DATE_DAX}
        RETURN CALCULATE(COUNTROWS(fact_portfolio_snapshot),
            dim_date[date] = LastSnapshotDate,
            fact_portfolio_snapshot[is_return_suspect] = 1)
EVALUATE
SUMMARIZECOLUMNS(
    ROLLUPADDISSUBTOTAL(dim_client[client_tier], "Is Firm Total"),
    TREATAS({{({TEST_YEAR}, {TEST_MONTH})}}, dim_date[year], dim_date[month]),
    "Alpha Excl Suspect", [AUM-Weighted Alpha],
    "Alpha Incl Suspect", [T1 Alpha Incl Suspect],
    "Suspect Rows", [T1 Suspect Rows])
""")
    if test_client is not None and control_client is not None:
        print(f"""-- TEST 2: single clients, year {TEST_YEAR}
EVALUATE
ROW(
    "Suspect client", {test_client},
    "Suspect alpha is blank", ISBLANK(CALCULATE([AUM-Weighted Alpha],
        dim_client[client_id] = {test_client}, dim_date[year] = {TEST_YEAR})),
    "Suspect signal is blank", ISBLANK(CALCULATE([Alpha Signal],
        dim_client[client_id] = {test_client}, dim_date[year] = {TEST_YEAR})),
    "Control client", {control_client},
    "Control alpha", CALCULATE([AUM-Weighted Alpha],
        dim_client[client_id] = {control_client}, dim_date[year] = {TEST_YEAR}),
    "Control signal", CALCULATE([Alpha Signal],
        dim_client[client_id] = {control_client}, dim_date[year] = {TEST_YEAR}))
""")
    else:
        print("-- TEST 2 query not printed: a test or control client could not be found.")


# ---------------------------------------------------------------------------
def main() -> int:
    print("HW06 Part D - AUM-Weighted Alpha edge-case tests")
    print(f"pandas {pd.__version__} | python {sys.version.split()[0]}")
    mod = load_reconcile_module()
    print("Inputs (read only):")
    data = mod.load_data()

    test1(mod, data)
    test_client, control_client = test2(mod, data)

    cols = ["test_id", "test_name", "slice", "check", "expected", "actual", "result", "demonstrates"]
    with open(OUTPUT_PATH, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        w.writerows(ROWS)
    print(f"\nWrote {len(ROWS)} rows -> {OUTPUT_PATH.relative_to(REPO_ROOT)}")

    counts = pd.Series([r["result"] for r in ROWS]).value_counts()
    print("\nResult summary:")
    for k, v in counts.items():
        print(f"  {k:<16}{v:>4}")
    print("\nChecks:")
    for r in ROWS:
        if r["result"] != "INFO":
            print(f"  [{r['result']}] {r['test_id']} {r['slice']}: {r['check']}"
                  f"  (expected {r['expected'] or '-'}, actual {r['actual'] or 'BLANK'})")

    print_dax(test_client, control_client)
    return 1 if (counts.get("FAIL", 0) > 0) else 0


if __name__ == "__main__":
    sys.exit(main())
