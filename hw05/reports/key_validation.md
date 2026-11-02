# HW5 Part A - Key Validation Report

Generated 2026-11-01 17:37 by `scripts/01_validate_keys.py`. Source CSVs were read only; no rows were dropped or modified.

## Summary: **PASS**

PASS: 48 | FAIL: 0 | REVIEW: 3 | INFO: 1

- **PASS** - check met.
- **FAIL** - integrity problem in the data.
- **REVIEW** - cannot be settled from the data alone; needs a human/instructor decision.
- **INFO** - alternate key candidate that is not unique (expected finding).

### Items needing attention

| status | section | check | detail |
|---|---|---|---|
| REVIEW | Foreign keys | dim_client[client_since] -> dim_date[date] | non-null=2,500, null=0, unmatched rows=1,532 (1,006 distinct), parent unique=True, sample unmatched=['2015-01-01', '2015-01-03', '2015-01-05', '2015-01-08', '2015-01-09', '2015-01-10', '2015-01-11', '2015-01-14', '2015-01-15', '2015-01-16']; values fall outside dim_date; treat as an attribute or extend the calendar - instructor decision |
| REVIEW | Consistency | fact_transactions rows flagged is_post_departure_txn=1 | 2,410 rows |
| REVIEW | Consistency | two relationship paths to dim_benchmark | snapshot (direct) and dim_security (6 benchmarks) |

## 6. Proposed Part A table design

Fact date columns join to **dim_date[date]** (a calendar date), not to dim_date[date_id]; see section 3a for the evidence. `dim_client[client_since]` is listed as REVIEW if it falls outside the dim_date calendar - it is best kept as a client attribute unless the instructor asks for a role-playing date.

| table | table type | grain | primary key | rows | foreign keys (exact referenced column) |
|---|---|---|---|---|---|
| dim_advisor | Dimension | one row per advisor | advisor_id | 25 | - |
| dim_benchmark | Dimension | one row per benchmark | benchmark_id | 8 | - |
| dim_client | Dimension | one row per client | client_id | 2,500 | advisor_id -> dim_advisor[advisor_id]<br>client_since -> dim_date[date] (REVIEW) |
| dim_date | Dimension | one row per date | date_id | 1,827 | - |
| dim_security | Dimension | one row per security | security_id | 500 | benchmark_id -> dim_benchmark[benchmark_id] |
| fact_fees | Fact | one row per fee charged (fee_id) | fee_id | 122,197 | client_id -> dim_client[client_id]<br>advisor_id -> dim_advisor[advisor_id]<br>fee_date -> dim_date[date] |
| fact_portfolio_snapshot | Fact | one row per portfolio snapshot (snapshot_id) | snapshot_id | 129,547 | client_id -> dim_client[client_id]<br>advisor_id -> dim_advisor[advisor_id]<br>benchmark_id -> dim_benchmark[benchmark_id]<br>snapshot_date -> dim_date[date] |
| fact_transactions | Fact | one row per transaction (txn_id) | txn_id | 298,572 | client_id -> dim_client[client_id]<br>advisor_id -> dim_advisor[advisor_id]<br>security_id -> dim_security[security_id] (optional: null for cash txns)<br>txn_date -> dim_date[date] |

## 1. Table profile

| table | rows | expected | columns | result |
|---|---|---|---|---|
| dim_advisor | 25 | 25 | 7 | PASS |
| dim_benchmark | 8 | 8 | 4 | PASS |
| dim_client | 2,500 | 2,500 | 14 | PASS |
| dim_date | 1,827 | 1,827 | 12 | PASS |
| dim_security | 500 | 500 | 8 | PASS |
| fact_fees | 122,197 | 122,197 | 8 | PASS |
| fact_portfolio_snapshot | 129,547 | 129,547 | 14 | PASS |
| fact_transactions | 298,572 | 298,572 | 10 | PASS |

### dim_advisor (25 rows)

| column | inferred dtype | nulls | distinct | note |
|---|---|---|---|---|
| advisor_id | int64 | 0 | 25 |  |
| first_name | str | 0 | 24 |  |
| last_name | str | 0 | 24 |  |
| region | str | 0 | 5 |  |
| years_experience | int64 | 0 | 17 |  |
| aum_target_mm | int64 | 0 | 5 |  |
| certifications | str | 0 | 5 |  |

### dim_benchmark (8 rows)

| column | inferred dtype | nulls | distinct | note |
|---|---|---|---|---|
| benchmark_id | int64 | 0 | 8 |  |
| name | str | 0 | 8 |  |
| asset_class | str | 0 | 7 |  |
| ticker_proxy | str | 0 | 8 |  |

### dim_client (2,500 rows)

| column | inferred dtype | nulls | distinct | note |
|---|---|---|---|---|
| client_id | int64 | 0 | 2,500 |  |
| first_name | str | 0 | 505 |  |
| last_name | str | 0 | 755 |  |
| age | int64 | 0 | 53 |  |
| city | str | 0 | 2,291 |  |
| state | str | 0 | 20 |  |
| zip_code | int64 | 0 | 2,483 | 228 raw values have leading zeros; read as text in modeling |
| risk_profile | str | 0 | 6 |  |
| client_tier | str | 0 | 3 |  |
| primary_account_type | str | 0 | 5 |  |
| initial_aum | float64 | 0 | 2,500 |  |
| client_since | str | 0 | 1,651 |  |
| advisor_id | int64 | 0 | 25 |  |
| is_active | bool | 0 | 2 |  |

### dim_date (1,827 rows)

| column | inferred dtype | nulls | distinct | note |
|---|---|---|---|---|
| date_id | int64 | 0 | 1,827 |  |
| date | str | 0 | 1,827 |  |
| year | int64 | 0 | 5 |  |
| quarter | int64 | 0 | 4 |  |
| month | int64 | 0 | 12 |  |
| month_name | str | 0 | 12 |  |
| week_of_year | int64 | 0 | 53 |  |
| day_of_week | str | 0 | 7 |  |
| is_month_end | int64 | 0 | 2 |  |
| is_quarter_end | int64 | 0 | 2 |  |
| is_year_end | int64 | 0 | 2 |  |
| is_trading_day | int64 | 0 | 2 |  |

### dim_security (500 rows)

| column | inferred dtype | nulls | distinct | note |
|---|---|---|---|---|
| security_id | int64 | 0 | 500 |  |
| ticker | str | 0 | 500 |  |
| name | str | 0 | 497 |  |
| asset_class | str | 0 | 4 |  |
| sector | str | 219 | 11 |  |
| benchmark_id | int64 | 0 | 6 |  |
| is_etf | bool | 0 | 2 |  |
| expense_ratio_bps | float64 | 281 | 82 |  |

### fact_fees (122,197 rows)

| column | inferred dtype | nulls | distinct | note |
|---|---|---|---|---|
| fee_id | int64 | 0 | 122,197 |  |
| client_id | int64 | 0 | 2,500 |  |
| advisor_id | int64 | 0 | 25 |  |
| fee_date | str | 0 | 60 |  |
| fee_type | str | 0 | 4 |  |
| aum_basis | float64 | 0 | 121,755 |  |
| bps_charged | float64 | 0 | 5,217 |  |
| amount | float64 | 0 | 81,649 |  |

### fact_portfolio_snapshot (129,547 rows)

| column | inferred dtype | nulls | distinct | note |
|---|---|---|---|---|
| snapshot_id | int64 | 0 | 129,547 |  |
| client_id | int64 | 0 | 2,500 |  |
| advisor_id | int64 | 0 | 25 |  |
| benchmark_id | int64 | 0 | 3 |  |
| snapshot_date | str | 0 | 60 |  |
| year | int64 | 0 | 5 |  |
| month | int64 | 0 | 12 |  |
| aum | float64 | 0 | 129,062 |  |
| return_ytd | float64 | 0 | 112,165 |  |
| benchmark_return_ytd | float64 | 0 | 180 |  |
| active_alpha_ytd | float64 | 0 | 85,397 |  |
| cash_pct | float64 | 0 | 701 |  |
| account_type | str | 0 | 5 |  |
| is_return_suspect | int64 | 0 | 2 |  |

### fact_transactions (298,572 rows)

| column | inferred dtype | nulls | distinct | note |
|---|---|---|---|---|
| txn_id | int64 | 0 | 298,572 |  |
| client_id | int64 | 0 | 2,500 |  |
| advisor_id | int64 | 0 | 25 |  |
| security_id | float64 | 101,528 | 500 |  |
| txn_date | str | 0 | 1,826 |  |
| txn_type | str | 0 | 6 |  |
| shares | float64 | 101,528 | 193,224 |  |
| price | float64 | 101,528 | 48,104 |  |
| amount | float64 | 0 | 292,741 |  |
| is_post_departure_txn | int64 | 0 | 2 |  |

## 2. Primary key tests

Every candidate was tested; no ID column was assumed unique. `duplicate rows` counts every row that shares its key with another row. Alternate candidates that are not unique are marked INFO (a finding, not a failure).

| table | candidate | role | rows with null in key | duplicate rows | result |
|---|---|---|---|---|---|
| dim_advisor | advisor_id | Proposed PK | 0 | 0 | UNIQUE - PASS |
| dim_benchmark | benchmark_id | Proposed PK | 0 | 0 | UNIQUE - PASS |
| dim_benchmark | ticker_proxy | Alternate / composite candidate | 0 | 0 | UNIQUE - PASS |
| dim_benchmark | name | Alternate / composite candidate | 0 | 0 | UNIQUE - PASS |
| dim_client | client_id | Proposed PK | 0 | 0 | UNIQUE - PASS |
| dim_date | date_id | Proposed PK | 0 | 0 | UNIQUE - PASS |
| dim_date | date | Alternate / composite candidate | 0 | 0 | UNIQUE - PASS |
| dim_security | security_id | Proposed PK | 0 | 0 | UNIQUE - PASS |
| dim_security | ticker | Alternate / composite candidate | 0 | 0 | UNIQUE - PASS |
| fact_fees | fee_id | Proposed PK | 0 | 0 | UNIQUE - PASS |
| fact_fees | client_id, fee_date, fee_type | Alternate / composite candidate | 0 | 0 | UNIQUE - PASS |
| fact_fees | client_id, fee_date | Alternate / composite candidate | 0 | 0 | UNIQUE - PASS |
| fact_portfolio_snapshot | snapshot_id | Proposed PK | 0 | 0 | UNIQUE - PASS |
| fact_portfolio_snapshot | client_id, snapshot_date | Alternate / composite candidate | 0 | 0 | UNIQUE - PASS |
| fact_portfolio_snapshot | client_id, year, month | Alternate / composite candidate | 0 | 0 | UNIQUE - PASS |
| fact_portfolio_snapshot | client_id, snapshot_date, account_type | Alternate / composite candidate | 0 | 0 | UNIQUE - PASS |
| fact_transactions | txn_id | Proposed PK | 0 | 0 | UNIQUE - PASS |
| fact_transactions | client_id, txn_date, txn_type, security_id | Alternate / composite candidate | 101,528 | 1,238 | NOT UNIQUE - INFO |

## 3. Foreign key tests

All fact-to-dimension, dimension-to-dimension, and date references. Key values are compared after normalising numeric formatting (e.g. `45.0` vs `45`); dates are compared as parsed calendar dates, not as text.

| child table | FK column | references | type | non-null rows | null rows | unmatched non-null rows | unmatched distinct | referenced col unique | result | notes |
|---|---|---|---|---|---|---|---|---|---|---|
| dim_client | advisor_id | dim_advisor[advisor_id] | required | 2,500 | 0 | 0 | 0 | Yes | PASS |  |
| dim_security | benchmark_id | dim_benchmark[benchmark_id] | required | 500 | 0 | 0 | 0 | Yes | PASS |  |
| dim_client | client_since | dim_date[date] | review | 2,500 | 0 | 1,532 | 1,006 | Yes | REVIEW | values fall outside dim_date; treat as an attribute or extend the calendar - instructor decision sample: ['2015-01-01', '2015-01-03', '2015-01-05', '2015-01-08', '2015-01-09', '2015-01-10', '2015-01-11', '2015-01-14', '2015-01-15', '2015-01-16'] |
| fact_fees | client_id | dim_client[client_id] | required | 122,197 | 0 | 0 | 0 | Yes | PASS |  |
| fact_fees | advisor_id | dim_advisor[advisor_id] | required | 122,197 | 0 | 0 | 0 | Yes | PASS |  |
| fact_fees | fee_date | dim_date[date] | required | 122,197 | 0 | 0 | 0 | Yes | PASS |  |
| fact_portfolio_snapshot | client_id | dim_client[client_id] | required | 129,547 | 0 | 0 | 0 | Yes | PASS |  |
| fact_portfolio_snapshot | advisor_id | dim_advisor[advisor_id] | required | 129,547 | 0 | 0 | 0 | Yes | PASS |  |
| fact_portfolio_snapshot | benchmark_id | dim_benchmark[benchmark_id] | required | 129,547 | 0 | 0 | 0 | Yes | PASS |  |
| fact_portfolio_snapshot | snapshot_date | dim_date[date] | required | 129,547 | 0 | 0 | 0 | Yes | PASS |  |
| fact_transactions | client_id | dim_client[client_id] | required | 298,572 | 0 | 0 | 0 | Yes | PASS |  |
| fact_transactions | advisor_id | dim_advisor[advisor_id] | required | 298,572 | 0 | 0 | 0 | Yes | PASS |  |
| fact_transactions | security_id | dim_security[security_id] | optional_by_txn_type | 197,044 | 101,528 | 0 | 0 | Yes | PASS | nulls evaluated separately by txn_type (section 4) |
| fact_transactions | txn_date | dim_date[date] | required | 298,572 | 0 | 0 | 0 | Yes | PASS |  |

### 3a. Date columns vs. dim_date[date] and dim_date[date_id]

dim_date covers 2020-01-01 to 2024-12-31 (1,827 distinct dates, 1,827 rows).

| column | non-null | unparseable | match dim_date[date] | match dim_date[date_id] | range | conclusion |
|---|---|---|---|---|---|---|
| dim_client[client_since] | 2,500 | 0 | 968 | 0 | 2015-01-01 to 2022-12-30 | PARTIAL / no clean match - review |
| fact_fees[fee_date] | 122,197 | 0 | 122,197 | 0 | 2020-01-01 to 2024-12-01 | joins on dim_date[date] |
| fact_portfolio_snapshot[snapshot_date] | 129,547 | 0 | 129,547 | 0 | 2020-01-01 to 2024-12-01 | joins on dim_date[date] |
| fact_transactions[txn_date] | 298,572 | 0 | 298,572 | 0 | 2020-01-01 to 2024-12-30 | joins on dim_date[date] |

## 4. Optional FK: security_id by transaction type

Nulls in `security_id` are legitimate when the transaction is cash-only (Deposit, Withdrawal, Advisory Fee). A null on a Buy/Sell/Dividend is an integrity FAIL. A cash type that *does* carry a security, or any unrecognised type, is flagged REVIEW. In Power BI, null security rows simply will not relate to dim_security (they appear under a blank member) - no rows need to be removed.

| txn_type | rows | security_id null | shares null | price null | expectation | result |
|---|---|---|---|---|---|---|
| Advisory Fee | 35,742 | 35,742 | 35,742 | 35,742 | security_id not applicable (cash) | PASS |
| Buy | 83,498 | 0 | 0 | 0 | security_id required | PASS |
| Deposit | 35,956 | 35,956 | 35,956 | 35,956 | security_id not applicable (cash) | PASS |
| Dividend | 53,826 | 0 | 0 | 0 | security_id required | PASS |
| Sell | 59,720 | 0 | 0 | 0 | security_id required | PASS |
| Withdrawal | 29,830 | 29,830 | 29,830 | 29,830 | security_id not applicable (cash) | PASS |

## 5. Cross-table consistency (manual review)

These do not break referential integrity, but they affect how the model should be interpreted. They are reported, not 'fixed'.

| check | rows differing | result | interpretation |
|---|---|---|---|
| fact_fees[advisor_id] vs dim_client[advisor_id] | 0 | PASS | consistent |
| fact_portfolio_snapshot[advisor_id] vs dim_client[advisor_id] | 0 | PASS | consistent |
| fact_transactions[advisor_id] vs dim_client[advisor_id] | 0 | PASS | consistent |
| fact_transactions[is_post_departure_txn] = 1 | 2,410 | REVIEW | business flag from source; confirm meaning with instructor |
| fact_portfolio_snapshot year/month vs snapshot_date | 0 | PASS | redundant columns; use dim_date for year/month in reports |
| fact_portfolio_snapshot[benchmark_id] and dim_security[benchmark_id] both reference dim_benchmark | - | REVIEW | two paths to dim_benchmark; in Power BI keep one active relationship and make the other inactive (or role-play) |

## 7. Full check log

| section | check | status | detail |
|---|---|---|---|
| Row counts | dim_advisor row count = 25 (expected 25) | PASS |  |
| Row counts | dim_benchmark row count = 8 (expected 8) | PASS |  |
| Row counts | dim_client row count = 2,500 (expected 2,500) | PASS |  |
| Row counts | dim_date row count = 1,827 (expected 1,827) | PASS |  |
| Row counts | dim_security row count = 500 (expected 500) | PASS |  |
| Row counts | fact_fees row count = 122,197 (expected 122,197) | PASS |  |
| Row counts | fact_portfolio_snapshot row count = 129,547 (expected 129,547) | PASS |  |
| Row counts | fact_transactions row count = 298,572 (expected 298,572) | PASS |  |
| Primary keys | Proposed PK: dim_advisor (advisor_id) | PASS | nulls=0, rows involved in duplicates=0 |
| Primary keys | Proposed PK: dim_benchmark (benchmark_id) | PASS | nulls=0, rows involved in duplicates=0 |
| Primary keys | Alternate / composite candidate: dim_benchmark (ticker_proxy) | PASS | nulls=0, rows involved in duplicates=0 |
| Primary keys | Alternate / composite candidate: dim_benchmark (name) | PASS | nulls=0, rows involved in duplicates=0 |
| Primary keys | Proposed PK: dim_client (client_id) | PASS | nulls=0, rows involved in duplicates=0 |
| Primary keys | Proposed PK: dim_date (date_id) | PASS | nulls=0, rows involved in duplicates=0 |
| Primary keys | Alternate / composite candidate: dim_date (date) | PASS | nulls=0, rows involved in duplicates=0 |
| Primary keys | Proposed PK: dim_security (security_id) | PASS | nulls=0, rows involved in duplicates=0 |
| Primary keys | Alternate / composite candidate: dim_security (ticker) | PASS | nulls=0, rows involved in duplicates=0 |
| Primary keys | Proposed PK: fact_fees (fee_id) | PASS | nulls=0, rows involved in duplicates=0 |
| Primary keys | Alternate / composite candidate: fact_fees (client_id, fee_date, fee_type) | PASS | nulls=0, rows involved in duplicates=0 |
| Primary keys | Alternate / composite candidate: fact_fees (client_id, fee_date) | PASS | nulls=0, rows involved in duplicates=0 |
| Primary keys | Proposed PK: fact_portfolio_snapshot (snapshot_id) | PASS | nulls=0, rows involved in duplicates=0 |
| Primary keys | Alternate / composite candidate: fact_portfolio_snapshot (client_id, snapshot_date) | PASS | nulls=0, rows involved in duplicates=0 |
| Primary keys | Alternate / composite candidate: fact_portfolio_snapshot (client_id, year, month) | PASS | nulls=0, rows involved in duplicates=0 |
| Primary keys | Alternate / composite candidate: fact_portfolio_snapshot (client_id, snapshot_date, account_type) | PASS | nulls=0, rows involved in duplicates=0 |
| Primary keys | Proposed PK: fact_transactions (txn_id) | PASS | nulls=0, rows involved in duplicates=0 |
| Primary keys | Alternate / composite candidate: fact_transactions (client_id, txn_date, txn_type, security_id) | INFO | nulls=101,528, rows involved in duplicates=1,238 |
| Foreign keys | dim_client[advisor_id] -> dim_advisor[advisor_id] | PASS | non-null=2,500, null=0, unmatched rows=0 (0 distinct), parent unique=True |
| Foreign keys | dim_security[benchmark_id] -> dim_benchmark[benchmark_id] | PASS | non-null=500, null=0, unmatched rows=0 (0 distinct), parent unique=True |
| Foreign keys | dim_client[client_since] -> dim_date[date] | REVIEW | non-null=2,500, null=0, unmatched rows=1,532 (1,006 distinct), parent unique=True, sample unmatched=['2015-01-01', '2015-01-03', '2015-01-05', '2015-01-08', '2015-01-09', '2015-01-10', '2015-01-11', '2015-01-14', '2015-01-15', '2015-01-16']; values fall outside dim_date; treat as an attribute or extend the calendar - instructor decision |
| Foreign keys | fact_fees[client_id] -> dim_client[client_id] | PASS | non-null=122,197, null=0, unmatched rows=0 (0 distinct), parent unique=True |
| Foreign keys | fact_fees[advisor_id] -> dim_advisor[advisor_id] | PASS | non-null=122,197, null=0, unmatched rows=0 (0 distinct), parent unique=True |
| Foreign keys | fact_fees[fee_date] -> dim_date[date] | PASS | non-null=122,197, null=0, unmatched rows=0 (0 distinct), parent unique=True |
| Foreign keys | fact_portfolio_snapshot[client_id] -> dim_client[client_id] | PASS | non-null=129,547, null=0, unmatched rows=0 (0 distinct), parent unique=True |
| Foreign keys | fact_portfolio_snapshot[advisor_id] -> dim_advisor[advisor_id] | PASS | non-null=129,547, null=0, unmatched rows=0 (0 distinct), parent unique=True |
| Foreign keys | fact_portfolio_snapshot[benchmark_id] -> dim_benchmark[benchmark_id] | PASS | non-null=129,547, null=0, unmatched rows=0 (0 distinct), parent unique=True |
| Foreign keys | fact_portfolio_snapshot[snapshot_date] -> dim_date[date] | PASS | non-null=129,547, null=0, unmatched rows=0 (0 distinct), parent unique=True |
| Foreign keys | fact_transactions[client_id] -> dim_client[client_id] | PASS | non-null=298,572, null=0, unmatched rows=0 (0 distinct), parent unique=True |
| Foreign keys | fact_transactions[advisor_id] -> dim_advisor[advisor_id] | PASS | non-null=298,572, null=0, unmatched rows=0 (0 distinct), parent unique=True |
| Foreign keys | fact_transactions[security_id] -> dim_security[security_id] | PASS | non-null=197,044, null=101,528, unmatched rows=0 (0 distinct), parent unique=True; nulls evaluated separately by txn_type (section 4) |
| Foreign keys | fact_transactions[txn_date] -> dim_date[date] | PASS | non-null=298,572, null=0, unmatched rows=0 (0 distinct), parent unique=True |
| Optional FK | txn_type=Advisory Fee: 35,742 rows, security_id null=35,742 | PASS | security_id not applicable (cash) |
| Optional FK | txn_type=Buy: 83,498 rows, security_id null=0 | PASS | security_id required |
| Optional FK | txn_type=Deposit: 35,956 rows, security_id null=35,956 | PASS | security_id not applicable (cash) |
| Optional FK | txn_type=Dividend: 53,826 rows, security_id null=0 | PASS | security_id required |
| Optional FK | txn_type=Sell: 59,720 rows, security_id null=0 | PASS | security_id required |
| Optional FK | txn_type=Withdrawal: 29,830 rows, security_id null=29,830 | PASS | security_id not applicable (cash) |
| Consistency | fact_fees: advisor_id differs from dim_client.advisor_id | PASS | 0 rows |
| Consistency | fact_portfolio_snapshot: advisor_id differs from dim_client.advisor_id | PASS | 0 rows |
| Consistency | fact_transactions: advisor_id differs from dim_client.advisor_id | PASS | 0 rows |
| Consistency | fact_transactions rows flagged is_post_departure_txn=1 | REVIEW | 2,410 rows |
| Consistency | snapshot year/month agree with snapshot_date | PASS | 0 rows differ |
| Consistency | two relationship paths to dim_benchmark | REVIEW | snapshot (direct) and dim_security (6 benchmarks) |
