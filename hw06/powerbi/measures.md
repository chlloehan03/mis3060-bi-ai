
# HW06 — DAX Measure Library

This document records the DAX formulas, additivity patterns, and business meanings of the Wildcat Capital Power BI measures.

## Total Fees

**DAX:**

    Total Fees = SUM(fact_fees[amount])

**Additivity pattern:** SUM

**Business meaning:** Calculates the total fees recorded by Wildcat Capital within the selected filter context.

## Net Flows

**DAX:**

    Net Flows =
    CALCULATE(
        SUM(fact_transactions[amount]),
        fact_transactions[txn_type] = "Deposit"
    )
    -
    CALCULATE(
        SUM(fact_transactions[amount]),
        fact_transactions[txn_type] = "Withdrawal"
    )

**Additivity pattern:** SUM of deposits minus SUM of withdrawals.

**Business meaning:** Calculates net client contributions by subtracting withdrawals from deposits.

## AUM (naive SUM)

**DAX:**

    AUM (naive SUM) =
    SUM(fact_portfolio_snapshot[aum])

**Additivity pattern:** SUM (intentionally incorrect for a balance measure).

**Business meaning:** Demonstrates why summing AUM across multiple snapshot dates can overstate assets under management.

## 1. Ending AUM

**DAX:**

    Ending AUM =
    VAR LastSnapshotDate =
        MAX(fact_portfolio_snapshot[snapshot_date])
    RETURN
        CALCULATE(
            SUM(fact_portfolio_snapshot[aum]),
            fact_portfolio_snapshot[snapshot_date] = LastSnapshotDate
        )

**Additivity pattern:** Last balance.

**Business meaning:** Measures total assets under management at the most recent snapshot date within the selected period.

## 2. Ending Clients

**DAX:**

    Ending Clients =
    VAR LastSnapshotDate =
        MAX(fact_portfolio_snapshot[snapshot_date])
    RETURN
        CALCULATE(
            DISTINCTCOUNT(fact_portfolio_snapshot[client_id]),
            fact_portfolio_snapshot[snapshot_date] = LastSnapshotDate
        )

**Additivity pattern:** Last balance (distinct count at the ending snapshot).

**Business meaning:** Counts the number of unique clients represented in the most recent portfolio snapshot.

## 3. Avg AUM per Client

**DAX:**

    Avg AUM per Client =
    DIVIDE(
        [Ending AUM],
        [Ending Clients]
    )

**Additivity pattern:** Recomputed ratio.

**Business meaning:** Calculates the average amount of assets managed per client at the end of the selected period.

## 4a. Ending AUM LY

**DAX:**

    Ending AUM LY =
    CALCULATE(
        [Ending AUM],
        SAMEPERIODLASTYEAR(dim_date[date])
    )

**Additivity pattern:** Last balance (prior-year period).

**Business meaning:** Returns ending assets under management for the corresponding period in the previous year.

## 4b. AUM YoY %

**DAX:**

    AUM YoY % =
    DIVIDE(
        [Ending AUM] - [Ending AUM LY],
        [Ending AUM LY]
    )

**Additivity pattern:** Recomputed ratio.

**Business meaning:** Measures the percentage change in ending assets under management compared with the previous year.

## 5a. Ending AUM PM

**DAX:**

    Ending AUM PM =
    CALCULATE(
        [Ending AUM],
        DATEADD(dim_date[date], -1, MONTH)
    )

**Additivity pattern:** Last balance (previous month).

**Business meaning:** Calculates ending assets under management for the previous month.

## 5b. AUM MoM %

**DAX:**

    AUM MoM % =
    DIVIDE(
        [Ending AUM] - [Ending AUM PM],
        [Ending AUM PM]
    )

**Additivity pattern:** Recomputed ratio.

**Business meaning:** Measures the percentage change in ending assets under management compared with the previous month.

## 6. Avg Monthly AUM

**DAX:**

    Avg Monthly AUM =
    DIVIDE(
        SUM(fact_portfolio_snapshot[aum]),
        DISTINCTCOUNT(fact_portfolio_snapshot[snapshot_date])
    )

**Additivity pattern:** Recomputed average.

**Business meaning:** Calculates average assets under management across the snapshot dates in the selected period.

## 7. Fee Yield (bps)

**DAX:**

    Fee Yield (bps) =
    DIVIDE(
        [Total Fees] * 12 * 10000,
        SUM(fact_portfolio_snapshot[aum])
    )

**Additivity pattern:** Recomputed ratio.

**Business meaning:** Measures annualized fee revenue relative to the sum of portfolio snapshot AUM, expressed in basis points.

## 8. Organic Growth Rate

**DAX:**

    Organic Growth Rate =
    DIVIDE(
        [Net Flows],
        [Ending AUM LY]
    )

**Additivity pattern:** Recomputed ratio.

**Business meaning:** Measures client-driven asset growth by comparing net deposits and withdrawals with the previous year's ending AUM.

## 9. AUM-Weighted Alpha

**DAX:**

    AUM-Weighted Alpha =
    VAR LastSnapshotDate =
        MAXX(
            LASTNONBLANK(
                dim_date[date],
                CALCULATE(COUNTROWS(fact_portfolio_snapshot))
            ),
            dim_date[date]
        )
    VAR ValidRows =
        CALCULATETABLE(
            fact_portfolio_snapshot,
            dim_date[date] = LastSnapshotDate,
            fact_portfolio_snapshot[is_return_suspect] = 0
        )
    RETURN
        DIVIDE(
            SUMX(
                ValidRows,
                fact_portfolio_snapshot[aum] *
                fact_portfolio_snapshot[active_alpha_ytd]
            ),
            SUMX(
                ValidRows,
                fact_portfolio_snapshot[aum]
            )
        )

**Additivity pattern:** Recompute-and-weight.

**Business meaning:** Calculates portfolio performance relative to its benchmark, weighted by client AUM and excluding suspect returns at the latest snapshot.

## 10. Alpha Signal

**DAX:**

    Alpha Signal =
    VAR AlphaValue = [AUM-Weighted Alpha]
    RETURN
        SWITCH(
            TRUE(),
            ISBLANK(AlphaValue), BLANK(),
            AlphaValue >= 0.02, "Outperforming",
            AlphaValue <= -0.02, "Lagging",
            "In line"
        )

**Additivity pattern:** Recomputed classification.

**Business meaning:** Classifies AUM-weighted portfolio performance as outperforming, lagging, or in line based on a two-percentage-point alpha threshold.

## 11. Top 10 Client Share

**DAX:**

    Top 10 Client Share =
    VAR Clients =
        ADDCOLUMNS(
            VALUES(dim_client[client_id]),
            "ClientAUM", [Ending AUM]
        )
    VAR TopClients =
        TOPN(
            10,
            Clients,
            [ClientAUM],
            DESC
        )
    RETURN
        DIVIDE(
            SUMX(TopClients, [ClientAUM]),
            [Ending AUM]
        )

**Additivity pattern:** Recomputed ratio.

**Business meaning:** Calculates the percentage of ending AUM held by the ten largest clients within the selected filter context.
## Part C: Design Questions

### Question A: Ending AUM vs. Sum of Client Ending AUM

The grand total Ending AUM was $12.73 billion, while summing each client's individual Ending AUM resulted in $13.15 billion, a difference of approximately $419.73 million. This difference is consistent with clients having different latest available snapshot dates. The Ending AUM measure calculates total assets at the most recent reporting date, while the SUMX calculation can combine balances from different dates. For accurate financial reporting, Wildcat Capital should use a consistent reporting date rather than combining potentially outdated client balances, which could overstate current AUM.
### Question B: Fee Yield vs. ICE9 Effective Fee Rate

In 2024, HW6 Fee Yield was 43.15 basis points, compared with the ICE9 Effective Fee Rate of 45.53 basis points, a difference of 2.38 basis points. Both calculations use the same $48.71 million in fees, but ICE9 uses the fee table's AUM basis ($128.39 billion), while HW6 uses total portfolio snapshot AUM ($135.46 billion). Using pandas, we found that 1,684 portfolio snapshots, representing $7.07 billion in AUM across 1,082 clients, had no matching fee record for the same client and month. This explains why the HW6 denominator is larger and its Fee Yield is lower. The findings reveal a data coverage limitation: portfolio snapshots do not always correspond to fee charges, so the two measures should not be treated as interchangeable.
### Question C: AUM-Weighted Alpha and Suspect Returns

AUM-Weighted Alpha uses only the latest portfolio snapshot because alpha is a year-to-date performance measure, and including multiple monthly snapshots would repeatedly count cumulative performance. Weighting alpha by AUM also ensures that larger portfolios have a proportionally greater influence on the firm's overall performance. Using pandas, we found that the December 1, 2024 snapshot contained 2,325 observations, of which 148 were flagged as suspect. Excluding these observations produced an AUM-weighted alpha of 1.45%, compared with a simple mean of 0.88% using the same valid observations. Including suspect returns increased weighted alpha to 1.67%. This 0.22-percentage-point difference demonstrates why excluding potentially unreliable returns is important for accurate performance reporting.
### Question D: Organic Growth Rate by Client Tier

In 2024, Retail clients had the highest Organic Growth Rate at 9.87%, followed by HNW clients at 1.18% and UHNW clients at 0.10%. However, all three tiers experienced similar year-over-year AUM growth, with Retail at 19.13%, HNW at 19.64%, and UHNW at 19.59%. This comparison shows that Retail's AUM growth was more strongly supported by net client contributions, while UHNW's growth occurred despite relatively limited net inflows. Organic Growth Rate helps Wildcat Capital understand how much new money clients are contributing relative to prior-year assets, but it does not measure investment performance or explain all changes in AUM. Therefore, the firm should evaluate organic growth alongside total AUM growth and portfolio performance to better understand the drivers of asset growth across client tiers.