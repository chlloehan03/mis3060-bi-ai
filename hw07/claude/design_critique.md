# Part E: Dashboard Design Critique

## Audience and Business Question

The intended audience is the managing director of Wildcat
Capital.

The dashboard answers the following business question:
Where did 2024 growth come from — markets or new money —
and which client segments and regions drove it?

I provided Claude Desktop with screenshots of both dashboard
pages and asked it to evaluate the design against the Week 11
visualization checklist.

## Claude's Top Three Recommendations

1. Verify the Page 2 filter context to ensure that all
   measures reflect the selected year and client tier.

2. Improve the client tier and region charts so that the
   sources of growth are easier to interpret and all
   categories are visible.

3. Improve consistency in colors, numerical formatting,
   and visual presentation across both pages.

## Evaluation of Claude's Recommendations

| Recommendation | Decision | Justification |
|---|---|---|
| Correct the Page 2 filter context | Adapt | I tested the existing drill-through functionality and confirmed that the correct year and client tier were carried over. No changes to the measures or drill-through settings were necessary. |
| Improve the tier and region charts | Adapt | I corrected the UHNW title and resized the region chart to display all five regions without scrolling. |
| Use a 100% stacked bar chart | Reject | Dollar-based stacked bars communicate both the magnitude and composition of growth, which are important to the managing director. |
| Standardize colors and numerical formatting | Adapt | I retained the blue and orange distinction in the stacked bars and removed the waterfall legend. I also improved the display units on Page 2. |
| Combine AUM YoY % with Ending AUM | Adapt | I retained the separate comparison card but positioned it directly beneath Ending AUM to establish a visual connection. |
| Improve alignment and spacing | Accept | I reorganized the Page 1 layout to reduce overlap and establish a clearer visual hierarchy. |
| Remove unnecessary automatic subtitles | Adapt | I removed the redundant subtitle from the client tier chart while retaining other existing subtitles. |
| Improve Page 2 KPI formatting | Adapt | I displayed Retail Ending AUM in millions, retained the basis-point label for Fee Yield, and ensured the complete Alpha Signal was visible. |
| Add insight titles to Page 2 | Reject | I retained descriptive titles that remain accurate across different client tiers and years. |
| Increase caveat visibility | Accept | I retained the Market Change caveat in a dedicated area beneath the Page 1 charts. |

## Incorrect Claude Claim

Claude suggested the following insight title:

"Markets drove 96–97% of growth in every region;
Northeast grew most."

I independently checked this claim using the reconciled
Net Flows and Market Change values.

Market Change share was calculated as:

Market Change / (Market Change + Net Flows)

| Region | Market Change Share |
|---|---:|
| Northeast | 95.62% |
| Mid-Atlantic | 96.43% |
| Southeast | 96.62% |
| West | 97.35% |
| Midwest | 97.02% |

The Northeast falls below 96%, while West and Midwest
exceed 97%. Therefore, the proposed percentage range
is not accurate as an exact range.

I retained a neutral regional chart title rather than
introducing an unsupported numerical claim.

This demonstrates why AI-generated insights must be
verified against the underlying data before being
presented to management.

## Drill-Through Verification

Claude identified that the original Page 2 screenshot
displayed a Fee Yield of 83.12 bps rather than the
verified 2024 Retail value of 82.81 bps.

I tested the dashboard by selecting 2024 and All regions
on Page 1 and drilling through the Retail client tier.

The resulting Page 2 displayed:

- Segment Subtitle: Retail | 2024
- Ending AUM: $533.45M
- Ending Clients: 1,394
- Avg AUM per Client: $382.68K
- Fee Yield: 82.81 bps
- AUM-Weighted Alpha: 2.40%
- Alpha Signal: Outperforming

These results agree with the reconciliation report.
The existing drill-through functionality worked
correctly, so no changes to the DAX measures were needed.

## Implemented Design Improvements

I implemented the following changes on Page 1:

- Corrected the UHNW chart title.
- Resized the region chart to display all five regions.
- Removed the unnecessary client tier chart subtitle.
- Reorganized the dashboard to reduce visual overlap.
- Positioned the waterfall above the segment and region
  comparisons.
- Removed the waterfall legend to reduce visual clutter.
- Capitalized the Year and Region slicer labels.
- Retained the Market Change interpretation caveat.

These changes improve readability and allow the managing
director to identify the primary growth drivers more
quickly.

### Before

![Dashboard before design improvements](before.png)

### After

![Dashboard after design improvements](after.png)

Both screenshots use the 2024 firm-wide filter context.

## Final Design Evaluation

The updated dashboard establishes a clearer visual
hierarchy by presenting the headline KPIs first,
followed by the overall growth decomposition and the
client tier and regional comparisons.

The dynamic waterfall title communicates the primary
finding that Market Change accounted for 96.3% of
2024 AUM growth.

The Segment Detail page provides additional context
through its dynamic subtitle, segment-level KPIs,
monthly AUM trend, and conditionally formatted
top-10 client table.

The critique process demonstrated the importance of
evaluating AI recommendations rather than automatically
accepting them. I retained recommendations that improved
clarity while rejecting or adapting those that could
reduce analytical accuracy or usefulness.