# HW5: Wildcat Capital Star Schema Design

This assignment designs a star schema for the eight Wildcat Capital Clean tables, validates the keys and grain with Python, classifies every numeric column, and builds the model in Power BI. The eight provided CSVs are used as they are: no new tables, columns, surrogate keys, or flattened data.

## Folder Structure

```
hw05/
├── README.md                        # This file
├── star_design.md                   # Parts A, B, C, E and F write-up
├── powerbi_guide.md                 # Instructor guide for Part D
├── data/
│   └── clean/                       # The eight provided HW05 CSVs (unchanged)
│       ├── dim_advisor.csv
│       ├── dim_benchmark.csv
│       ├── dim_client.csv
│       ├── dim_date.csv
│       ├── dim_security.csv
│       ├── fact_fees.csv
│       ├── fact_portfolio_snapshot.csv
│       └── fact_transactions.csv
├── scripts/
│   ├── 01_validate_keys.py          # Part A/B: row counts, primary keys, foreign keys, grain
│   └── 02_classify_measures.py      # Part C: measure classification and completeness check
├── reports/
│   ├── key_validation.md            # Output of 01_validate_keys.py
│   └── measure_classification.md    # Output of 02_classify_measures.py
└── powerbi/
    ├── hw05.pbix                    # Part D: Power BI model
    └── model_view.png               # Part D: Model view screenshot
```

The CSVs are excluded from Git by the repository's `.gitignore`. To run the scripts, place the eight provided files in `hw05/data/clean/` using the file names above (rename `fact_transactions (1).csv` to `fact_transactions.csv` if your download added a suffix).

## How to Run

The scripts need Python 3 with pandas, installed in the repository's virtual environment. From the `hw05` folder in PowerShell:

```powershell
..\.venv\Scripts\Activate.ps1
python scripts/01_validate_keys.py
python scripts/02_classify_measures.py
```

Both scripts locate the data and report folders relative to their own location, so they also work from the repository root. They only read the CSVs and overwrite the two files in `reports/`.

| Script | Output | Exit code |
|---|---|---|
| `01_validate_keys.py` | `reports/key_validation.md` | 0 if no FAIL results, 1 otherwise |
| `02_classify_measures.py` | `reports/measure_classification.md` | 0 if every numeric fact column is classified exactly once, 1 otherwise |

### Current Results

- **Key validation:** 48 PASS, 0 FAIL, 3 REVIEW, 1 INFO. All eight row counts match, every primary key is unique and non-null, and every foreign key matches its dimension. The REVIEW items are `client_since` dates outside `dim_date`, 2,410 `is_post_departure_txn` rows, and the two paths to `dim_benchmark`.
- **Measure classification:** completeness check PASS. 26 numeric fact columns are classified as 11 measures and 15 non-measures.

## Claude Code Review

Claude Code reviewed `star_design.md`, both scripts, both reports, the Power BI screenshot, and this README against the assignment requirements.

**Confirmed:**

- The eight CSVs in `data/clean/` are byte-for-byte identical to the provided HW05 files, and neither script modifies, drops, or adds data.
- Re-running both scripts reproduces both reports exactly (apart from the timestamp).
- The figures in `star_design.md` match the data: 101,528 blank `security_id` values (all Deposit, Withdrawal, or Advisory Fee), 1,532 `client_since` dates outside `dim_date`, and 26 numeric fact columns (11 measures, 15 non-measures).
- `client_id` + `fee_date` and `client_id` + `snapshot_date` are unique, all fact dates join on `dim_date[date]`, and every fact `advisor_id` matches `dim_client[advisor_id]`, which supports filtering advisors through `dim_client`.

**Issues flagged and corrections made:**

- `README.md` was empty. Added the folder structure, run instructions, results, and this review section.
- Part F Q3 proposed adding a signed cash-flow column, which the assignment does not allow, and said the model could not tell inflows from outflows even though `txn_type` does. Rewrote the answer: deposits and withdrawals can be compared in one visual today, and a single net figure needs a DAX measure in a later assignment.

**Power BI fixes:**

- [x] Set **Summarize by = Don't summarize** on the ID, flag, and date-part columns listed in Part C (for example `fee_id`, `txn_id`, `advisor_id`, `is_return_suspect`, `is_post_departure_txn`, and `dim_date` year, quarter, and month), plus `age`, `initial_aum`, and `expense_ratio_bps`, so the model matches `star_design.md`. Only the measures `fact_fees[amount]`, `fact_fees[aum_basis]`, `fact_portfolio_snapshot[aum]`, and `fact_transactions[amount]` still use Sum.
- [x] Rearranged Model view so the three fact tables sit in the center with the five dimensions around them, showed the `dim_date[date]` column, and replaced `powerbi/model_view.png`.

**Final model check:** The screenshot shows all eight tables and 13 relationships, matching Part A and Part E:

- `dim_client` and `dim_date` each have an active relationship to all three fact tables, with every fact date joined to `dim_date[date]`.
- `dim_advisor` has an active relationship to `dim_client` and three inactive (dashed) relationships to the fact tables, so advisor filters reach the facts through `dim_client`.
- `dim_benchmark` relates to `dim_security` and `fact_portfolio_snapshot`, and `dim_security` relates to `fact_transactions` (blank for cash transactions).
