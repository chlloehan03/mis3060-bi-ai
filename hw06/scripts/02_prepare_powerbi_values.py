"""
HW06 Part B - Prepare Power BI values for reconciliation.

Reads the four Power BI exports (wide: one row per slice, one column per
measure) and writes the long file expected by 01_reconcile_measures.py:

    hw06/reports/powerbi_values.csv        measure,slice,value

Also writes a list of required measure/slice combinations that are absent
from the exports:

    hw06/reports/powerbi_values_missing.csv  measure,slice,reason

Rules
  * Numbers are handled as TEXT / decimal.Decimal, never float, so the
    exported precision is kept digit for digit.
  * "$" and thousands separators are removed; nothing is rounded.
  * Percent text becomes a decimal by moving the decimal point two places
    (Decimal.scaleb(-2), exact): "19.582958%" -> "0.19582958".
  * Alpha Signal (text) is copied exactly as exported (no trimming or case change).
  * An empty cell is a Power BI BLANK: it is written as an empty value
    (missing, never 0). A measure that is not in an export at all is NOT
    written; it is listed in powerbi_values_missing.csv instead.
  * Original exports are read only, never modified.

Run:  python hw06/scripts/02_prepare_powerbi_values.py
"""

from __future__ import annotations

import csv
import importlib.util
import re
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
REPORTS_DIR = REPO_ROOT / "hw06" / "reports"
OUTPUT_PATH = REPORTS_DIR / "powerbi_values.csv"
MISSING_PATH = REPORTS_DIR / "powerbi_values_missing.csv"
RECONCILE_SCRIPT = REPO_ROOT / "hw06" / "scripts" / "01_reconcile_measures.py"

# Measure names exactly as used by 01_reconcile_measures.py (MEASURE_KINDS).
MEASURES = [
    "Ending AUM", "Ending Clients", "Avg AUM per Client", "Ending AUM LY",
    "AUM YoY %", "Ending AUM PM", "AUM MoM %", "Avg Monthly AUM", "Total Fees",
    "Net Flows", "Fee Yield (bps)", "Organic Growth Rate", "AUM-Weighted Alpha",
    "Alpha Signal", "Top 10 Client Share", "AUM (naive SUM)",
]
TEXT_MEASURES = {"Alpha Signal"}

# Columns in the exports that are not HW06 measures and must be ignored.
IGNORED_COLUMNS = {"Effective Fee Rate (bps)"}

YEARS = ["2020", "2021", "2022", "2023", "2024"]
TIERS = ["HNW", "Retail", "UHNW"]
TIER_YEAR = "2024"
MONTH_LABEL = "Month=2024-12"

# Required measure/slice combinations - same lists as 01_reconcile_measures.py.
REQUIRED_BY_SLICE_TYPE = {
    "total": list(MEASURES),
    "year": ["Ending AUM", "Ending AUM LY", "AUM YoY %", "Avg Monthly AUM",
             "Fee Yield (bps)", "Organic Growth Rate", "AUM-Weighted Alpha",
             "Alpha Signal", "Total Fees", "Net Flows", "AUM (naive SUM)"],
    "tier": ["Ending AUM", "Avg AUM per Client", "Ending AUM LY", "AUM YoY %",
             "Fee Yield (bps)", "Organic Growth Rate", "AUM-Weighted Alpha",
             "Alpha Signal", "Top 10 Client Share", "Ending Clients",
             "Total Fees", "Net Flows", "AUM (naive SUM)"],
    "month": ["Ending AUM", "Ending AUM PM", "AUM MoM %"],
}

# Export file -> how its rows map to slice labels.
#   slice_col = None  -> the file has exactly one data row for one fixed slice
EXPORTS = [
    {"file": "powerbi_total_final.csv", "type": "total", "slice_col": None,
     "label": lambda _: "Total"},
    {"file": "powerbi_year_final.csv", "type": "year", "slice_col": "year",
     "valid": set(YEARS), "label": lambda v: f"Year={v}"},
    # The tier export is the 2024-filtered tier table (filter set in Power BI;
    # the year is not a column in the export, so it cannot be checked here).
    {"file": "powerbi_tier_final.csv", "type": "tier", "slice_col": "client_tier",
     "valid": set(TIERS), "label": lambda v: f"Year={TIER_YEAR}|Tier={v}"},
    {"file": "powerbi_dec2024_final.csv", "type": "month", "slice_col": None,
     "label": lambda _: MONTH_LABEL},
]


class ExportError(Exception):
    pass


def cross_check_with_reconcile_script() -> None:
    """Confirm measure names and required lists match 01_reconcile_measures.py.

    Loads 01 as a module (its main() is guarded, so nothing is computed).
    """
    if not RECONCILE_SCRIPT.exists():
        print(f"WARNING: {RECONCILE_SCRIPT.name} not found; skipped name cross-check.")
        return
    spec = importlib.util.spec_from_file_location("reconcile01", RECONCILE_SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    # Register before executing: @dataclass (with postponed annotations) looks the
    # module up in sys.modules while the class is being created.
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    problems = []
    if list(mod.MEASURE_KINDS) != MEASURES:
        problems.append("measure names differ from MEASURE_KINDS")
    for key, attr in (("total", "GRAND_MEASURES"), ("year", "YEAR_MEASURES"),
                      ("tier", "TIER_MEASURES"), ("month", "MONTH_MEASURES")):
        if list(getattr(mod, attr)) != REQUIRED_BY_SLICE_TYPE[key]:
            problems.append(f"{attr} differs from this script's '{key}' list")
    if problems:
        raise ExportError("Out of sync with 01_reconcile_measures.py: " + "; ".join(problems))
    print("Measure names and required slices match 01_reconcile_measures.py.")


def clean_number(raw: str, measure: str, where: str) -> str:
    """Return the value as exact decimal text, or '' for a Power BI BLANK."""
    text = raw.strip()
    if text == "":
        return ""
    t = text.replace("$", "").replace(",", "").replace(" ", "")
    negative = t.startswith("(") and t.endswith(")")
    if negative:
        t = t[1:-1]
    is_pct = t.endswith("%")
    if is_pct:
        t = t[:-1]
    try:
        d = Decimal(t)
    except InvalidOperation:
        raise ExportError(f"{where}: '{measure}' value '{raw}' is not a number")
    if negative:
        d = -d
    if is_pct:
        d = d.scaleb(-2)                        # exact: moves the decimal point
        return format(d, "f")
    # Not a percent: keep the cleaned digits exactly as exported.
    return ("-" + t) if negative else t


def read_export(spec: dict) -> list[tuple[str, str, str]]:
    path = REPORTS_DIR / spec["file"]
    if not path.exists():
        raise ExportError(f"missing export: {path.relative_to(REPO_ROOT)}")
    # utf-8-sig strips the BOM Power BI writes; newline='' handles CRLF.
    with open(path, newline="", encoding="utf-8-sig") as fh:
        rows = list(csv.reader(fh))
    rows = [r for r in rows if any(c.strip() for c in r)]
    if not rows:
        raise ExportError(f"{spec['file']}: file is empty")
    header = [h.strip() for h in rows[0]]
    data = rows[1:]

    slice_col = spec["slice_col"]
    if slice_col is not None and slice_col not in header:
        raise ExportError(f"{spec['file']}: slice column '{slice_col}' not found in {header}")
    if slice_col is None and len(data) != 1:
        raise ExportError(f"{spec['file']}: expected exactly 1 data row, found {len(data)}")
    if len(set(header)) != len(header):
        raise ExportError(f"{spec['file']}: duplicate column names in header {header}")

    unknown = [h for h in header
               if h != slice_col and h not in MEASURES and h not in IGNORED_COLUMNS]
    if unknown:
        raise ExportError(f"{spec['file']}: unrecognised columns {unknown} "
                          "(rename to the 01 measure name or add to IGNORED_COLUMNS)")
    ignored = [h for h in header if h in IGNORED_COLUMNS]
    if ignored:
        print(f"  {spec['file']}: ignoring column(s) {ignored}")

    out: list[tuple[str, str, str]] = []
    seen_slices: set[str] = set()
    for i, row in enumerate(data, start=2):
        if len(row) != len(header):
            raise ExportError(f"{spec['file']} line {i}: {len(row)} cells, header has {len(header)}")
        rec = dict(zip(header, row))
        if slice_col is None:
            label = spec["label"](None)
        else:
            key = rec[slice_col].strip()
            if key not in spec["valid"]:
                raise ExportError(f"{spec['file']} line {i}: unexpected {slice_col} '{key}' "
                                  f"(expected one of {sorted(spec['valid'])})")
            label = spec["label"](key)
        if label in seen_slices:
            raise ExportError(f"{spec['file']}: slice '{label}' appears more than once")
        seen_slices.add(label)

        for col in header:
            if col == slice_col or col in IGNORED_COLUMNS:
                continue
            where = f"{spec['file']} line {i}"
            if col in TEXT_MEASURES:
                raw = rec[col]
                value = "" if raw.strip() == "" else raw   # exact text, BLANK stays empty
            else:
                value = clean_number(rec[col], col, where)
            out.append((col, label, value))
    print(f"  {spec['file']}: {len(data)} row(s), {len(out)} measure values")
    return out


def required_combinations() -> list[tuple[str, str]]:
    req = [(m, "Total") for m in REQUIRED_BY_SLICE_TYPE["total"]]
    req += [(m, f"Year={y}") for y in YEARS for m in REQUIRED_BY_SLICE_TYPE["year"]]
    req += [(m, f"Year={TIER_YEAR}|Tier={t}") for t in TIERS for m in REQUIRED_BY_SLICE_TYPE["tier"]]
    req += [(m, MONTH_LABEL) for m in REQUIRED_BY_SLICE_TYPE["month"]]
    return req


def main() -> int:
    print("HW06 - prepare powerbi_values.csv")
    try:
        cross_check_with_reconcile_script()
        values: list[tuple[str, str, str]] = []
        for spec in EXPORTS:
            values += read_export(spec)
    except ExportError as exc:
        print(f"ERROR: {exc}\nNothing was written.")
        return 2

    # Order rows the way 01 lists them; drop nothing, add nothing.
    required = required_combinations()
    have = {(m, s): v for m, s, v in values}
    order = {k: i for i, k in enumerate(required)}
    rows = sorted(have.items(), key=lambda kv: order.get(kv[0], len(order)))

    with open(OUTPUT_PATH, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["measure", "slice", "value"])
        for (m, s), v in rows:
            w.writerow([m, s, v])

    blanks = [(m, s) for (m, s), v in rows if v == ""]
    extra = [k for k in have if k not in order]
    missing = [k for k in required if k not in have]

    with open(MISSING_PATH, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["measure", "slice", "reason"])
        for m, s in missing:
            w.writerow([m, s, "measure not present in the Power BI export for this slice"])

    print(f"\nWrote {len(rows)} rows -> {OUTPUT_PATH.relative_to(REPO_ROOT)}")
    print(f"Required combinations: {len(required)} | present: {len(required) - len(missing)} "
          f"| absent: {len(missing)}")
    if blanks:
        print(f"\nPower BI BLANK values (kept as empty, not zero): {len(blanks)}")
        for m, s in blanks:
            print(f"  {s:<24} {m}")
    if extra:
        print(f"\nValues exported but not required by 01 (kept; 01 will flag NO_PANDAS_CALC): {len(extra)}")
        for m, s in extra:
            print(f"  {s:<24} {m}")
    if missing:
        print(f"\nABSENT from the exports (not fabricated; 01 will show MISSING_POWERBI). "
              f"Listed in {MISSING_PATH.relative_to(REPO_ROOT)}:")
        for m, s in missing:
            print(f"  {s:<24} {m}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
