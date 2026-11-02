# HW5 Part C - Measure Classification

Generated 2026-11-01 17:37 by `scripts/02_classify_measures.py`. Source CSVs were read only; no rows were dropped and no data columns were created.

**Definitions.** *Additive*: can be summed across every dimension, including time. *Semi-additive*: can be summed across some dimensions (clients, advisors) but not across time (balances). *Non-additive*: cannot be summed across any dimension (rates, ratios, prices, percentages); they must be recalculated or weighted.

## Completeness check: **PASS**

| table | numeric columns detected | measures | non-measures | classified exactly once | missing | result |
|---|---|---|---|---|---|---|
| fact_fees | 6 | 3 | 3 | Yes | - | PASS |
| fact_portfolio_snapshot | 12 | 5 | 7 | Yes | - | PASS |
| fact_transactions | 8 | 3 | 5 | Yes | - | PASS |

## 1. Fact table measures (copy into star_design.md)

| table | column | classification | explanation |
|---|---|---|---|
| fact_fees | aum_basis | Semi-additive | AUM the fee was charged on (a balance): it can be summed across clients for one fee_date, but across months use the period-end or average value, never the sum. |
| fact_fees | bps_charged | Non-additive | A rate in basis points: summing or simply averaging it is wrong; recalculate the effective rate as SUM(amount) x 12 / SUM(aum_basis) x 10,000 for the filter context. |
| fact_fees | amount | Additive | Fee dollars are a flow, so they can be summed across clients, months and fee types; filter by fee_type when one kind of fee is wanted. |
| fact_portfolio_snapshot | aum | Semi-additive | Point-in-time balance: sum across clients/advisors for a single snapshot_date, but across time take the last (or average) month, because adding months counts the same money repeatedly. |
| fact_portfolio_snapshot | return_ytd | Non-additive | A cumulative year-to-date percentage: it cannot be summed across clients or months; use the value at period end per client, or an AUM-weighted average across clients. |
| fact_portfolio_snapshot | benchmark_return_ytd | Non-additive | A cumulative YTD percentage for the benchmark: never sum it; report it per benchmark at period end or AUM-weight it across clients. |
| fact_portfolio_snapshot | active_alpha_ytd | Non-additive | Equals return_ytd minus benchmark_return_ytd (verified), so it must be recalculated from the aggregated returns rather than summed or simply averaged. |
| fact_portfolio_snapshot | cash_pct | Non-additive | A share of AUM: summing it is meaningless; compute portfolio cash % as SUMX(aum x cash_pct) / SUM(aum) for one snapshot date. |
| fact_transactions | shares | Additive (only within one security and txn_type) | Share counts can be summed across clients and dates for a single security and transaction type (net shares = Buy - Sell), but adding shares of different securities or mixing Buy with Sell is meaningless. |
| fact_transactions | price | Non-additive | A per-share price: never sum it; use a volume-weighted average price SUM(amount) / SUM(shares) within a single security and txn_type. |
| fact_transactions | amount | Additive (only within a txn_type filter) | Amounts are stored as positive numbers for every type, so they can be summed within one txn_type, but a plain SUM across types mixes inflows, outflows and internal trades; net external cash flow = Deposits - Withdrawals. |

## 2. Fact table non-measures (IDs, date parts, flags)

Set **Summarize by = Don't summarize** for each of these in Power BI.

| table | column | classification | explanation |
|---|---|---|---|
| fact_fees | fee_id | Primary key (surrogate ID) | Row identifier; count it (COUNTROWS) but never sum or average it. |
| fact_fees | client_id | Foreign key -> dim_client[client_id] | Relationship key; summing client numbers has no meaning. |
| fact_fees | advisor_id | Foreign key -> dim_advisor[advisor_id] | Relationship key; summing advisor numbers has no meaning. |
| fact_portfolio_snapshot | snapshot_id | Primary key (surrogate ID) | Row identifier; count it, never sum it. |
| fact_portfolio_snapshot | client_id | Foreign key -> dim_client[client_id] | Relationship key; not a quantity. |
| fact_portfolio_snapshot | advisor_id | Foreign key -> dim_advisor[advisor_id] | Relationship key; not a quantity. |
| fact_portfolio_snapshot | benchmark_id | Foreign key -> dim_benchmark[benchmark_id] | Relationship key; not a quantity. |
| fact_portfolio_snapshot | year | Date part (redundant with snapshot_date) | Calendar label; slice by dim_date[year] instead and set Summarize by = None. |
| fact_portfolio_snapshot | month | Date part (redundant with snapshot_date) | Calendar label; slice by dim_date[month] instead and set Summarize by = None. |
| fact_portfolio_snapshot | is_return_suspect | Flag (0/1 data-quality indicator) | Used to filter or count suspect rows; summing it only counts flagged rows and is not a business measure. |
| fact_transactions | txn_id | Primary key (surrogate ID) | Row identifier; count it, never sum it. |
| fact_transactions | client_id | Foreign key -> dim_client[client_id] | Relationship key; not a quantity. |
| fact_transactions | advisor_id | Foreign key -> dim_advisor[advisor_id] | Relationship key; not a quantity. |
| fact_transactions | security_id | Foreign key -> dim_security[security_id] (optional) | Relationship key, blank for cash transactions; not a quantity. |
| fact_transactions | is_post_departure_txn | Flag (0/1 indicator) | Used to filter or count transactions; summing it only counts flagged rows and is not a business measure. |

## 3. Evidence behind the classifications

### 3a. fact_transactions: amount signs by txn_type, gross activity vs. net cash flow

| txn_type | rows | total | negative | zero | min | max | shares populated | price populated | economic direction |
|---|---|---|---|---|---|---|---|---|---|
| Advisory Fee | 35,742 | $263,709,737.13 | 0 | 0 | $51.19 | $142,855.43 | 0 | 0 | Outflow to firm (REVIEW) |
| Buy | 83,498 | $5,321,219,471.63 | 0 | 0 | $16.85 | $249,302.33 | 83,498 | 83,498 | Internal: cash -> security |
| Deposit | 35,956 | $1,818,808,258.58 | 0 | 0 | $505.66 | $99,990.86 | 0 | 0 | External inflow |
| Dividend | 53,826 | $3,449,274,418.66 | 0 | 0 | $13.33 | $248,324.34 | 53,826 | 53,826 | Income (paid out or reinvested? REVIEW) |
| Sell | 59,720 | $3,800,876,042.30 | 0 | 0 | $14.62 | $248,720.37 | 59,720 | 59,720 | Internal: security -> cash |
| Withdrawal | 29,830 | $1,491,369,231.96 | 0 | 0 | $506.77 | $99,996.46 | 0 | 0 | External outflow |

- **Plain SUM(amount) across all types = $16,145,257,160.26.** This is *gross activity* and has no financial meaning: it adds deposits to withdrawals and counts both sides of trades.
- **Net external cash flow = Deposits - Withdrawals = $1,818,808,258.58 - $1,491,369,231.96 = $327,439,026.62.**
- If Advisory Fee transactions are confirmed as client outflows: net flow after fees = $63,729,289.49 (REVIEW).
- Net trading = Sells - Buys = $-1,520,343,429.33; this is cash moving inside the portfolio, not money entering or leaving it.
- Because amounts carry no sign, any net measure in Power BI must apply the sign by txn_type (e.g. CALCULATE with txn_type filters), not a plain SUM.

- `amount = shares x price` holds on Buy/Sell/Dividend rows (Buy 100.0%, Dividend 100.0%, Sell 100.0% match). For Dividend rows that means `shares` and `price` are not a dividend-per-share figure, so their meaning is flagged for REVIEW.

- Example of a misleading sum: SUM(price) over all security rows = 50,271,549.50, which is not a price. The volume-weighted average price SUM(amount)/SUM(shares) = $255.34, and even that is only meaningful within one security.

### 3b. AUM: point-in-time balances vs. summed over time

- Snapshots are monthly (day of month = [1]), 60 snapshot dates, one row per client per date.
- **Firm AUM on the latest snapshot (2024-12-01) = $12,729,572,078.86.** Summing across clients for a single date is valid.
- **SUM(aum) over all 129,547 rows = $566,681,084,542.48**, about 45x the real balance, because each client's money is counted once per month. Use LASTNONBLANKVALUE / the period-end date, or AVERAGE of monthly totals, across time.

- `fact_fees[aum_basis]` equals the snapshot `aum` for the same client and month in 100.0% of matched rows, so it is the same balance and is semi-additive. Each client has at most one fee row per month, so aum_basis can be summed across clients for one month but duplicates the snapshot AUM; report AUM from the snapshot table.

### 3c. Rates, returns, percentages and basis points

- Fees follow `amount = aum_basis x bps_charged / 10,000 / 12` in 100.0% of rows (monthly charge on an annual rate).
- SUM(bps_charged) = 9,285,797 bps, which is meaningless. Simple AVERAGE = 75.99 bps treats a $1,000 account like a $50M one. The AUM-weighted effective rate SUM(amount) x 12 / SUM(aum_basis) x 10,000 = **45.61 bps** is the correct recalculated metric.

- `return_ytd`, `benchmark_return_ytd` and `active_alpha_ytd` are cumulative year-to-date decimals (0.05 = 5%). Summing months double-counts compounding and summing clients adds percentages of different bases. On the latest snapshot, the simple average return_ytd = 33.49% and the AUM-weighted return = 20.00%.
- `active_alpha_ytd` equals return - benchmark in 100.0% of rows, so it should be recalculated from the aggregated returns, not summed.
- Return range -99.37% to 9,466.82%; 977 rows exceed +/-100%, of which 977 are flagged suspect (3,875 suspect rows in total). REVIEW whether suspect rows are excluded from return measures.
- `cash_pct` ranges 1.00% to 8.00% of AUM; portfolio cash % = SUMX(aum x cash_pct) / SUM(aum) for one date. Summing it is meaningless.
- `dim_security[expense_ratio_bps]` is also a rate. A weighted portfolio expense ratio needs holding values, which these tables do not provide, so it should be averaged only descriptively across securities.

### 3d. fact_fees vs. fact_transactions 'Advisory Fee' rows

- fact_fees: 122,197 rows totalling $204,675,583.12; date range 2020-01-01 to 2024-12-01.
- fact_transactions Advisory Fee: 35,742 rows totalling $263,709,737.13; date range 2020-01-01 to 2024-12-30.
- The totals and row counts differ, so the data alone does not show whether these are the same charges, different charges, or a billing vs. payment view. **REVIEW**: do not add the two fee totals together until the instructor confirms.

## 4. Dimension numeric attributes that should not be summed (copy into star_design.md)

| table | column | classification | explanation |
|---|---|---|---|
| dim_advisor | advisor_id | Do not sum - Primary key | Identifier; never sum or average. |
| dim_advisor | years_experience | Do not sum - Descriptive attribute | Use for grouping/banding or AVERAGE across advisors; summing experience is meaningless and fact joins would repeat it per row. |
| dim_advisor | aum_target_mm | Do not sum - Target (in $ millions) | A goal stated in millions, so it is 1,000,000x smaller than the AUM measures; compare per advisor to period-end AUM and never sum it over time or through a fact join. |
| dim_benchmark | benchmark_id | Do not sum - Primary key | Identifier; never sum or average. |
| dim_client | client_id | Do not sum - Primary key | Identifier; never sum or average. |
| dim_client | age | Do not sum - Descriptive attribute | Use for age bands or AVERAGE/MEDIAN across clients; summing ages is meaningless. |
| dim_client | zip_code | Do not sum - Text code (read as numeric) | A postal code, not a number: store as text so leading zeros are kept, and never sum or average it. |
| dim_client | initial_aum | Do not sum - Static attribute (balance at onboarding) | A one-time starting balance: do not sum it through fact tables (it would repeat on every row) or over time; use it only per client or summed once across distinct clients. |
| dim_client | advisor_id | Do not sum - Foreign key -> dim_advisor[advisor_id] | Relationship key; never sum. |
| dim_client | is_active | Do not sum - Flag (True/False) | Used to filter or count clients; never sum as a measure. |
| dim_date | date_id | Do not sum - Primary key (surrogate) | Identifier; never sum. Facts join on dim_date[date]. |
| dim_date | year | Do not sum - Date part | Calendar label for grouping; set Summarize by = None. |
| dim_date | quarter | Do not sum - Date part | Calendar label for grouping; set Summarize by = None. |
| dim_date | month | Do not sum - Date part | Calendar label for grouping and sorting month_name; never sum. |
| dim_date | week_of_year | Do not sum - Date part | Calendar label for grouping; never sum. |
| dim_date | is_month_end | Do not sum - Flag (0/1) | Filter for period-end balances; never sum as a measure. |
| dim_date | is_quarter_end | Do not sum - Flag (0/1) | Filter for period-end balances; never sum as a measure. |
| dim_date | is_year_end | Do not sum - Flag (0/1) | Filter for period-end balances; never sum as a measure. |
| dim_date | is_trading_day | Do not sum - Flag (0/1) | Filter; counting trading days is fine, summing as a measure is not. |
| dim_security | security_id | Do not sum - Primary key | Identifier; never sum or average. |
| dim_security | benchmark_id | Do not sum - Foreign key -> dim_benchmark[benchmark_id] | Relationship key; never sum. |
| dim_security | is_etf | Do not sum - Flag (True/False) | Used to filter or count securities; never sum. |
| dim_security | expense_ratio_bps | Do not sum - Rate (basis points) | A per-fund cost rate: never sum it; a portfolio expense ratio must be weighted by holding value, which is not available in these tables. |

- `expense_ratio_bps` nulls by is_etf: {False: 281, True: 0}. Blank may mean 'not applicable' for individual stocks; REVIEW before treating blank as zero.

## 5. Column types and sample values

Every column pandas reads as numeric or boolean, plus any text column holding number-like values.

### Fact tables

| table | column | pandas dtype | nulls | min | max | distinct | sample values | binary 0/1 | type note |
|---|---|---|---|---|---|---|---|---|---|
| fact_fees | fee_id | int64 | 0 | 1 | 122,197 | 122197 | 1, 2, 3, 4 |  |  |
| fact_fees | client_id | int64 | 0 | 1 | 2,500 | 2500 | 1, 2, 3, 4 |  |  |
| fact_fees | advisor_id | int64 | 0 | 1 | 25 | 25 | 22, 25, 7, 20 |  |  |
| fact_fees | aum_basis | float64 | 0 | 1,000 | 82,386,642.9100 | 121755 | 3130375.03, 3152790.69, 3240188.8, 3372037.67 |  |  |
| fact_fees | bps_charged | float64 | 0 | 25.5600 | 100.3800 | 5217 | 65.54, 64.68, 67.79, 64.29 |  |  |
| fact_fees | amount | float64 | 0 | 0.6500 | 29,412.4700 | 81649 | 1709.71, 1699.35, 1830.44, 1806.57 |  |  |
| fact_portfolio_snapshot | snapshot_id | int64 | 0 | 1 | 129547 | 129547 | 1, 2, 3, 4 |  |  |
| fact_portfolio_snapshot | client_id | int64 | 0 | 1 | 2500 | 2500 | 1, 2, 3, 4 |  |  |
| fact_portfolio_snapshot | advisor_id | int64 | 0 | 1 | 25 | 25 | 22, 25, 7, 20 |  |  |
| fact_portfolio_snapshot | benchmark_id | int64 | 0 | 1 | 8 | 3 | 1, 8, 3 |  |  |
| fact_portfolio_snapshot | year | int64 | 0 | 2020 | 2024 | 5 | 2020, 2021, 2022, 2023 |  |  |
| fact_portfolio_snapshot | month | int64 | 0 | 1 | 12 | 12 | 1, 2, 3, 4 |  |  |
| fact_portfolio_snapshot | aum | float64 | 0 | 1,000 | 82,386,642.9100 | 129062 | 3130375.03, 3152790.69, 3240188.8, 3372037.67 |  |  |
| fact_portfolio_snapshot | return_ytd | float64 | 0 | -0.9937 | 94.6682 | 112165 | 0.019504, 0.026804, 0.055268, 0.098208 |  |  |
| fact_portfolio_snapshot | benchmark_return_ytd | float64 | 0 | -0.2398 | 0.2738 | 180 | 0.023115, 0.034801, 0.060634, 0.102223 |  |  |
| fact_portfolio_snapshot | active_alpha_ytd | float64 | 0 | -1.2225 | 94.5695 | 85397 | -0.003612, -0.007997, -0.005366, -0.004014 |  |  |
| fact_portfolio_snapshot | cash_pct | float64 | 0 | 0.0100 | 0.0800 | 701 | 0.0205, 0.0231, 0.0476, 0.0143 |  |  |
| fact_portfolio_snapshot | account_type | str | 0 |  |  | 5 | 529, Taxable, IRA, Trust |  | text column; 20.8% of values look numeric (e.g. '529') -> keep as text |
| fact_portfolio_snapshot | is_return_suspect | int64 | 0 | 0 | 1 | 2 | 0, 1 | Yes |  |
| fact_transactions | txn_id | int64 | 0 | 1 | 298,572 | 298572 | 1, 2, 3, 4 |  |  |
| fact_transactions | client_id | int64 | 0 | 1 | 2,500 | 2500 | 1, 2, 3, 4 |  |  |
| fact_transactions | advisor_id | int64 | 0 | 1 | 25 | 25 | 22, 25, 7, 20 |  |  |
| fact_transactions | security_id | float64 | 101528 | 1 | 500 | 500 | 45, 174, 478, 406 |  |  |
| fact_transactions | shares | float64 | 101528 | 1.0008 | 499.9981 | 193224 | 455.1138, 37.0101, 315.4236, 466.9589 |  |  |
| fact_transactions | price | float64 | 101528 | 10 | 500 | 48104 | 147.9, 212.62, 243.52, 305.91 |  |  |
| fact_transactions | amount | float64 | 0 | 13.3300 | 249,302.3300 | 292741 | 67311.33, 81363.28, 19881.98, 7130.27 |  |  |
| fact_transactions | is_post_departure_txn | int64 | 0 | 0 | 1 | 2 | 0, 1 | Yes |  |

### Dimension tables

| table | column | pandas dtype | nulls | min | max | distinct | sample values | binary 0/1 | type note |
|---|---|---|---|---|---|---|---|---|---|
| dim_advisor | advisor_id | int64 | 0 | 1 | 25 | 25 | 1, 2, 3, 4 |  |  |
| dim_advisor | years_experience | int64 | 0 | 4 | 28 | 17 | 4, 8, 22, 6 |  |  |
| dim_advisor | aum_target_mm | int64 | 0 | 50 | 200 | 5 | 100, 50, 150, 75 |  |  |
| dim_benchmark | benchmark_id | int64 | 0 | 1 | 8 | 8 | 1, 2, 3, 4 |  |  |
| dim_client | client_id | int64 | 0 | 1 | 2500 | 2500 | 1, 2, 3, 4 |  |  |
| dim_client | age | int64 | 0 | 28 | 80 | 53 | 61, 37, 38, 55 |  |  |
| dim_client | zip_code | int64 | 0 | 533 | 99822 | 2483 | 75726, 03897, 28625, 10207 |  | 228 values have leading zeros lost by numeric parsing -> treat as text |
| dim_client | primary_account_type | str | 0 |  |  | 5 | 529, Taxable, IRA, Trust |  | text column; 20.8% of values look numeric (e.g. '529') -> keep as text |
| dim_client | initial_aum | float64 | 0 | 50,016.0700 | 49,901,583.5700 | 2500 | 3070489.71, 492239.64, 2520678.81, 1067836.99 |  |  |
| dim_client | advisor_id | int64 | 0 | 1 | 25 | 25 | 22, 25, 7, 20 |  |  |
| dim_client | is_active | bool | 0 |  |  | 2 | True, False | Yes |  |
| dim_date | date_id | int64 | 0 | 1 | 1,827 | 1827 | 1, 2, 3, 4 |  |  |
| dim_date | year | int64 | 0 | 2,020 | 2,024 | 5 | 2020, 2021, 2022, 2023 |  |  |
| dim_date | quarter | int64 | 0 | 1 | 4 | 4 | 1, 2, 3, 4 |  |  |
| dim_date | month | int64 | 0 | 1 | 12 | 12 | 1, 2, 3, 4 |  |  |
| dim_date | week_of_year | int64 | 0 | 1 | 53 | 53 | 1, 2, 3, 4 |  |  |
| dim_date | is_month_end | int64 | 0 | 0 | 1 | 2 | 0, 1 | Yes |  |
| dim_date | is_quarter_end | int64 | 0 | 0 | 1 | 2 | 0, 1 | Yes |  |
| dim_date | is_year_end | int64 | 0 | 0 | 1 | 2 | 0, 1 | Yes |  |
| dim_date | is_trading_day | int64 | 0 | 0 | 1 | 2 | 1, 0 | Yes |  |
| dim_security | security_id | int64 | 0 | 1 | 500 | 500 | 1, 2, 3, 4 |  |  |
| dim_security | benchmark_id | int64 | 0 | 1 | 7 | 6 | 1, 5, 4, 3 |  |  |
| dim_security | is_etf | bool | 0 |  |  | 2 | False, True | Yes |  |
| dim_security | expense_ratio_bps | float64 | 281 | 3 | 95 | 82 | 70.0, 54.0, 5.0, 32.0 |  |  |

Text columns with number-like values (keep as text): `fact_portfolio_snapshot[account_type]`, `dim_client[primary_account_type]`.

## 6. Items flagged for manual review

These classifications depend on business meaning that the data does not document.

| table | column | review flag |
|---|---|---|
| fact_fees | amount | Confirm whether these fees are the same charges as fact_transactions rows with txn_type = 'Advisory Fee' (see section 3d) before adding the two tables together. |
| fact_portfolio_snapshot | return_ytd | Contains extreme values (see section 3c); confirm whether rows with is_return_suspect = 1 should be excluded from return measures. |
| fact_portfolio_snapshot | is_return_suspect | Business definition of 'suspect' is undocumented. |
| fact_transactions | shares | Meaning of shares on Dividend rows is undocumented (shares held vs. shares reinvested); do not include Dividend shares in position counts until confirmed. |
| fact_transactions | amount | Whether Advisory Fee rows are external outflows and whether Dividends are paid out or reinvested is undocumented; confirm before adding them to net flow. |
| fact_transactions | is_post_departure_txn | Business meaning of 'post-departure' is undocumented; advisor_id on these rows always matches dim_client. |
| dim_advisor | aum_target_mm | Whether targets may be summed across advisors into a firm target is undocumented. |
| dim_client | age | Age is a static value with no as-of date in the data. |
| dim_client | initial_aum | Not in the fact tables; confirm whether it should be used as a measure at all. |
| dim_security | expense_ratio_bps | Null for some securities (see section 4); confirm whether blank means zero or unknown. |

## 7. Check log

| check | result | detail |
|---|---|---|
| All transaction amounts stored as positive (direction is in txn_type) | PASS | 0 negative amounts |
| amount = shares x price on Buy/Sell/Dividend rows | PASS | Buy: 0.00% mismatched, Dividend: 0.00% mismatched, Sell: 0.00% mismatched |
| fact_portfolio_snapshot has one row per client per snapshot_date | PASS | max rows per client-date = 1 |
| fact_fees[aum_basis] equals snapshot aum for the same client and month | PASS | 100.00% of 122,197 matched rows equal |
| fee amount = aum_basis x bps_charged / 10,000 / 12 | PASS | 100.00% of rows within tolerance |
| active_alpha_ytd = return_ytd - benchmark_return_ytd | PASS | 100.00% of rows |
| return_ytd outliers beyond +/-100% are all flagged is_return_suspect | PASS | 977 outlier rows, 977 flagged |
| fact_fees and Advisory Fee transactions reconcile | REVIEW | $204,675,583.12 vs $263,709,737.13; relationship undocumented |
