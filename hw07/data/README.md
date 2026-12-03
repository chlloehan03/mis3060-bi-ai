
# Growth Extract Data Dictionary

## Source and Grain

The growth extract is generated using pandas from the same
source CSV files used in HW06.

Each row represents one unique combination of calendar year,
client tier, and advisor region.

The expected dataset contains 75 rows.

## Column Definitions

| Column | Classification | Description |
|---|---|---|
| year | Dimension | Calendar year |
| client_tier | Dimension | Client segment |
| region | Dimension | Advisor region (`dim_advisor[region]`), assigned through each fact row's own `advisor_id`, matching the active fact → `dim_advisor` relationships in the HW07 Power BI model |
| ending_aum | Balance | AUM at the December snapshot of the selected year |
| ending_aum_ly | Balance | AUM at the December snapshot of the previous year |
| net_flows | Flow | Net new money summed over the calendar year |
| market_change | Derived flow | Ending AUM minus Ending AUM LY minus Net Flows |

## Aggregation Rules

Ending AUM and Ending AUM LY are point-in-time balances.
They can be aggregated across mutually exclusive client tiers
and regions within the same year, but must not be summed
across years.

Net Flows is a flow measure representing activity during
the calendar year.

Market Change represents the portion of AUM change not
explained by net flows.

Market Change includes investment performance, fees,
and other cash effects. It is not a pure measure of
investment returns.

For the first year, Ending AUM LY and Market Change
are blank because a prior-year snapshot is unavailable.
