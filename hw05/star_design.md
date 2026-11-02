# HW5: Wildcat Capital Star Schema Design

## Part A — Primary and Foreign Keys

| Table | Type | Primary Key | Foreign Keys |
| :--- | :--- | :--- | :--- |
| dim_advisor | Dimension | `advisor_id` | — |
| dim_benchmark | Dimension | `benchmark_id` | — |
| dim_client | Dimension | `client_id` | `advisor_id` → dim_advisor[advisor_id] |
| dim_date | Dimension | `date_id` | — |
| dim_security | Dimension | `security_id` | `benchmark_id` → dim_benchmark[benchmark_id] |
| fact_fees | Fact | `fee_id` | `client_id` → dim_client[client_id]<br>`advisor_id` → dim_advisor[advisor_id]<br>`fee_date` → dim_date[date] |
| fact_portfolio_snapshot | Fact | `snapshot_id` | `client_id` → dim_client[client_id]<br>`advisor_id` → dim_advisor[advisor_id]<br>`benchmark_id` → dim_benchmark[benchmark_id]<br>`snapshot_date` → dim_date[date] |
| fact_transactions | Fact | `txn_id` | `client_id` → dim_client[client_id]<br>`advisor_id` → dim_advisor[advisor_id]<br>`security_id` → dim_security[security_id] (optional)<br>`txn_date` → dim_date[date] |

### Key Validation Notes

All eight tables matched their expected row counts, and each primary key was confirmed to be unique with no missing values. All required foreign keys matched existing records in their referenced dimension tables, confirming referential integrity across the dataset.

In `fact_transactions`, 101,528 rows have a missing `security_id`. These missing values are legitimate because deposits, withdrawals, and advisory fee transactions do not involve a specific security. Therefore, these missing values are not considered data quality errors.

Additionally, `dim_client[client_since]` was not included as a foreign key because 1,532 client start dates fall outside the 2020–2024 range covered by `dim_date`. Instead, `client_since` will remain a descriptive attribute in the client dimension.

## Part B — Fact Table Grain

**fact_fees:** One row represents an individual fee charge recorded for a specific Wildcat Capital client on a particular fee date.

**fact_portfolio_snapshot:** One row represents a monthly portfolio snapshot for a specific Wildcat Capital client, capturing the account's financial position and performance at that reporting date.

**fact_transactions:** One row represents an individual financial transaction for a Wildcat Capital client, such as a security trade, dividend, deposit, withdrawal, or advisory fee debit.

### Grain Validation

The grain of each fact table was validated using `scripts/01_validate_keys.py`. All three primary keys (`fee_id`, `snapshot_id`, and `txn_id`) were unique and non-null. Additional checks confirmed that the combinations of `client_id` and `fee_date` in `fact_fees`, and `client_id` and `snapshot_date` in `fact_portfolio_snapshot`, were also unique. These results support the defined grain of each fact table.

## Part C — Measure Classification

### 1. Fact table measures 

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

### 2. Fact table non-measures (IDs, date parts, flags)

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

## 4. Dimension Numeric Attributes That Should Not Be Summed 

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

### Aggregation Considerations

Additive measures, such as fee amounts, can be summed across clients and time periods. Transaction amounts can also be summed, but only when the transaction type is considered because all amounts are stored as positive values. Semi-additive measures, such as AUM, can be summed across clients at a specific point in time but should not be summed across multiple reporting dates because doing so would double-count balances. Non-additive measures, including returns, percentages, fee rates, and security prices, should not be summed because their totals would be misleading. Instead, these measures may require weighted averages or other appropriate calculations.

### Measure Classification Validation

The measure classification was validated using `scripts/02_classify_measures.py`. The script accounted for all 26 numeric columns across the three fact tables, identifying 11 measures and 15 non-measures. The completeness check passed, confirming that every numeric fact column was classified exactly once.

## Part E — Modeling Decisions

### 1. Missing Security IDs in Transactions

The 101,528 missing `security_id` values in `fact_transactions` are legitimate because deposits, withdrawals, and advisory fee transactions do not involve a specific security. These transactions represent cash movements rather than security trades. All Buy, Sell, and Dividend transactions have valid security IDs, so the missing values do not indicate referential integrity problems.

### 2. Active and Inactive Advisor Relationships

The relationship between `dim_advisor[advisor_id]` and `dim_client[advisor_id]` was kept active, along with the client-to-fact relationships. This allows advisor filters to reach the fact tables through the client dimension. The three direct relationships between `dim_advisor` and the fact tables were kept inactive to avoid multiple active filtering paths and ambiguous relationships. This design supports consistent reporting by client and advisor.

### 3. Date Relationships

All three fact tables were connected to `dim_date[date]` rather than `dim_date[date_id]`. The fact tables contain actual dates in `fee_date`, `snapshot_date`, and `txn_date`, while `date_id` is a numeric identifier. Connecting the corresponding date columns ensures that Power BI can correctly filter transactions, fees, and portfolio snapshots by calendar dates.

### 4. Star Schema vs. Snowflake Schema

The model primarily follows a star schema because the three fact tables connect to shared dimension tables. However, it also includes dimension-to-dimension relationships, such as `dim_advisor` to `dim_client` and `dim_benchmark` to `dim_security`. These relationships introduce snowflake characteristics because some dimensions are normalized into related tables rather than being fully independent. Therefore, the model is best described as a hybrid star/snowflake schema.

### 5. Conformed Dimensions

The conformed dimensions include `dim_client`, `dim_date`, and `dim_advisor`, which can be used to analyze multiple fact tables consistently. `dim_client` and `dim_date` have active relationships to all three fact tables, allowing fees, portfolio snapshots, and transactions to be compared using the same clients and calendar periods. `dim_advisor` also applies across the fact tables, but its direct fact relationships are inactive; advisor filtering instead flows through `dim_client`. This avoids competing filtering paths while maintaining consistent advisor reporting.

## Part F — Business Questions and Model Limitations

### 1. Fact Fees — Monthly Fee Revenue

**Business Question:** How much revenue is each advisor generating from client fees each month?

**Can the model answer this directly?** Yes. By using `fact_fees[amount]`, the model can calculate total fee revenue and break it down by advisor and month. Since fee amounts are additive, they can be summed across different clients and time periods. The existing relationships between advisors, clients, and fees make it possible to answer this question in a single visual without additional calculations.

### 2. Fact Portfolio Snapshot — Assets Under Management

**Business Question:** How does the total value of assets managed by each advisor change from month to month?

**Can the model answer this directly?** Yes, as long as the data is filtered to one snapshot date per month. The model can use `fact_portfolio_snapshot[aum]` to calculate total AUM for each advisor and compare those values over time. However, because AUM is semi-additive, adding balances across multiple months would double-count the same assets. Therefore, the visual would need to use the appropriate monthly snapshot dates to accurately show changes in AUM.

### 3. Fact Transactions — Net Cash Flow

**Business Question:** Are clients depositing more money into their accounts than they are withdrawing each month?

**Can the model answer this directly?** Partly. The model can compare the two amounts in a single visual: put `dim_date[year]` and `dim_date[month]` on the axis, `fact_transactions[txn_type]` in the legend filtered to Deposit and Withdrawal, and `fact_transactions[amount]` as the value. This shows whether deposits exceed withdrawals in each month. However, it cannot show a single net cash flow figure. All transaction amounts are stored as positive values, and the direction of each transaction is stored only in `txn_type`, so a plain sum of `amount` adds withdrawals to deposits instead of subtracting them. Over the full period, deposits total $1,818,808,258.58 and withdrawals total $1,491,369,231.96, a net inflow of $327,439,026.62, but the model can produce that net figure only with a calculation.

**Limitation and Proposed Improvement:** The limitation is that net cash flow is not available as a ready-to-use value. The dataset should stay unchanged, without adding a signed amount column, because the assignment uses only the provided tables and columns. Instead, in a later assignment a DAX measure can calculate net cash flow as the sum of Deposit amounts minus the sum of Withdrawal amounts, using `txn_type` filters. Whether Advisory Fee transactions should also count as outflows would need to be confirmed first.