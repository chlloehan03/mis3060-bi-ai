
# HW07 Design Plan

## 1. Audience and Business Question

Audience: The managing director of Wildcat Capital, who needs a clear understanding of the firm's AUM growth and its primary drivers.

Business Question: Where did 2024 AUM growth come from, markets or new money, and which client segments and regions drove it?

10-Second Takeaway: The reader should immediately understand the magnitude of 2024 AUM growth, whether market change or net flows contributed more to growth, and which client tiers and regions were the largest contributors.

## 2. Dashboard Wireframes

### Page 1: Growth Drivers

![Page 1 Wireframe](design/page1_wireframe.png)

### Page 2: Segment Detail

![Page 2 Wireframe](design/page2_wireframe.png)

## 3. Visual Choices

### Page 1: Growth Drivers

- KPI Cards: Ending AUM, AUM YoY %, Net Flows, Market Change, and Organic Growth Rate. Cards communicate individual quantitative measures quickly and clearly.
- Overall Growth Split: A waterfall chart displays how Net
  Flows and Market Change contribute to total AUM growth.
  This visual is appropriate for contribution analysis
  because it demonstrates how two quantitative measures
  build toward a total.
- Growth by Client Tier: A stacked bar chart compares Net Flows and Market Change across categorical client tiers.
- Growth by Region: A stacked bar chart compares the same two measures across categorical geographic regions.
- Slicers: Year and Region allow users to explore growth within specific filter contexts.

### Page 2: Segment Detail

- KPI Cards: Ending AUM, Ending Clients, Avg AUM per Client, Fee Yield (bps), and AUM-Weighted Alpha with Alpha Signal.
- AUM Trend: A line chart displays changes in Ending AUM over time. A line chart is appropriate because time is ordered and the analysis focuses on trends.
- Top 10 Clients: A table ranks clients by Ending AUM. Conditional formatting emphasizes differences in client balances while preserving precise values.

## 4. Interaction Plan

- Page 1 includes a year slicer using dim_date[year], saved with 2024 selected.
- Page 1 includes a region slicer using dim_advisor[region].
- Both slicers filter all relevant growth visuals and KPI cards.
- The client tier and region charts will not cross-filter the firm-level KPI cards, preventing unintended changes to the headline numbers.
- Users can drill through from the client tier chart to the Segment Detail page using dim_client[client_tier].
- Keep all filters will be enabled so the selected year and region carry over.
- Page 2 includes a back button to return to Page 1.
- Standard tooltips will display the relevant measure values.


## 5. Claude Visual Prototypes

Claude Desktop generated three visual prototypes using the
2024 rows from growth_extract.csv. Each prototype was evaluated
based on data types, number of measures, analysis type, and
effectiveness in answering the business question.

### Option 1: Stacked Bar Chart

![Stacked Bar Chart](design/prototypes/option1_stacked_bar.png)

- Data types: One categorical variable (client tier) and two
  quantitative measures (Net Flows and Market Change).
- Number of measures: Two.
- Analysis type: Part-to-whole analysis and comparison.

The stacked bar chart communicates both total AUM growth and
the contribution of each growth driver across client tiers.
It allows the reader to identify which tiers contributed the
most to overall growth while also understanding the composition
of that growth.

However, because the second measure does not share a common
baseline across tiers, individual contributions can be more
difficult to compare. Smaller values, such as UHNW net flows,
may also be difficult to distinguish visually.

### Option 2: Clustered Bar Chart

![Clustered Bar Chart](design/prototypes/option2_clustered_bar.png)

- Data types: One categorical variable (client tier) and two
  quantitative measures (Net Flows and Market Change).
- Number of measures: Two.
- Analysis type: Comparison.

The clustered bar chart places Net Flows and Market Change
side by side, allowing the reader to compare both measures
using a common zero baseline. This makes differences between
the two growth drivers easier to identify.

However, this visual does not directly communicate total AUM
growth. The significant difference in magnitude between
Market Change and Net Flows also makes smaller values
difficult to distinguish.

### Option 3: Waterfall Chart

![Waterfall Chart](design/prototypes/option3_waterfall.png)

- Data types: Categorical growth components and quantitative
  dollar values.
- Number of measures: Two contributing measures and a total.
- Analysis type: Contribution and part-to-whole analysis.

The waterfall chart demonstrates how Net Flows and Market
Change contribute to total firm-level AUM growth. It directly
addresses the managing director's business question by showing
how the individual growth components build toward the total.

The waterfall chart can also accommodate negative contributions
when applicable. However, it does not provide detailed
comparisons across client tiers or regions. Implementing this
visual in Power BI also requires a separate category table and
a SWITCH measure.

### Final Visual Selection

I selected the waterfall chart for the overall AUM growth
split and stacked bar charts for the client tier and region
comparisons.

The waterfall chart provides the clearest answer to the
primary business question by immediately communicating the
relative contributions of Net Flows and Market Change to
total AUM growth.

The stacked bar charts complement the waterfall by showing
both the magnitude and composition of growth across client
tiers and advisor regions.

Although the clustered bar chart provides a common baseline
for comparing individual measures, it was not selected
because it does not directly communicate total growth.

This combination supports the managing director's 10-second
takeaway while providing additional detail for identifying
the segments and regions driving growth.

### Evaluation of Claude's Output

Claude correctly restricted the prototypes to 2024 data and
avoided aggregating point-in-time AUM balances across years.
The prototypes also used zero baselines and direct labels
to support readability and accessibility.

However, Claude identified two formatting errors in its
initial waterfall prototype:

1. Dollar signs in the subtitle triggered unintended
   mathematical formatting, making the subtitle difficult
   to read.
2. The $1.25 billion axis label was incorrectly rounded to
   $1.2 billion, reducing the precision of the scale.

Claude corrected both issues before saving the final
prototypes. These errors demonstrate the importance of
reviewing AI-generated visuals for both numerical accuracy
and readability before using them in a business dashboard.

### Data and Measure Limitations

Market Change is a residual measure rather than a pure
measure of investment performance. It includes investment
performance, fees, and other cash effects that are not
explained by Net Flows.

Claude also identified a potential timing limitation.
The December AUM snapshots are dated December 1, while
Net Flows include transactions throughout the calendar
year. This difference in timing may affect the accuracy
of Market Change as an estimate of investment-driven growth.

These limitations will be considered when interpreting
the dashboard and communicating the final findings.


## 6. Claude-Assisted Formatting Measure

### Purpose

I used Claude Desktop to develop a dynamic insight
title for the overall AUM growth waterfall chart.
The purpose of this measure is to communicate the
primary driver of AUM growth while responding to
the selected year and advisor region.

### Claude's Original Draft

Growth Waterfall Title =
-- ---------- Filter context ----------
VAR YearCount   = COUNTROWS ( VALUES ( dim_date[year] ) )
VAR SelYear     = SELECTEDVALUE ( dim_date[year] )
VAR RegionCount = COUNTROWS ( VALUES ( dim_advisor[region] ) )
VAR RegionTotal = COUNTROWS ( ALL ( dim_advisor[region] ) )
VAR RegionText =
    SWITCH (
        TRUE (),
        RegionCount = RegionTotal, "firm-wide",
        RegionCount = 1, "in " & SELECTEDVALUE ( dim_advisor[region] ),
        RegionCount <= 3,
            "in "
                & CONCATENATEX ( VALUES ( dim_advisor[region] ), dim_advisor[region], ", ", dim_advisor[region], ASC ),
        "across " & RegionCount & " regions"
    )

-- ---------- Measures ----------
VAR AumNow  = [Ending AUM]
VAR AumLY   = [Ending AUM LY]
VAR Growth  = [AUM Growth]
VAR NF      = COALESCE ( [Net Flows], 0 )        -- blank flows = no new money
VAR MC      = COALESCE ( [Market Change], 0 )

-- ---------- Which component is larger (by size, ignoring sign) ----------
VAR AbsNF         = ABS ( NF )
VAR AbsMC         = ABS ( MC )
VAR TieTolerance  = 0.005 * ( AbsNF + AbsMC )    -- within 0.5% of total movement = "about equal"
VAR IsTie         = ABS ( AbsNF - AbsMC ) <= TieTolerance
VAR MCLeads       = AbsMC > AbsNF
VAR Leader        = IF ( MCLeads, "Market Change", "Net Flows" )
VAR Other         = IF ( MCLeads, "Net Flows", "Market Change" )
VAR LeadVal       = IF ( MCLeads, MC, NF )
VAR OtherVal      = IF ( MCLeads, NF, MC )
VAR SameDirection = NF * MC >= 0                 -- both pushed AUM the same way
VAR Share         = DIVIDE ( LeadVal, Growth )
VAR GrowthWord    = SWITCH ( TRUE (), Growth > 0, "increase", Growth < 0, "decline", "change" )

-- ---------- Number text: $x.xxB or $x.xM ----------
VAR AbsG       = ABS ( Growth )
VAR GrowthText =
    IF ( AbsG >= 1e9, FORMAT ( AbsG / 1e9, "$#,##0.00" ) & "B", FORMAT ( AbsG / 1e6, "$#,##0.0" ) & "M" )
VAR LeadText =
    IF ( LeadVal < 0, "-", "+" )
        & IF ( ABS ( LeadVal ) >= 1e9,
               FORMAT ( ABS ( LeadVal ) / 1e9, "$#,##0.00" ) & "B",
               FORMAT ( ABS ( LeadVal ) / 1e6, "$#,##0.0" ) & "M" )
VAR OtherText =
    IF ( OtherVal < 0, "-", "+" )
        & IF ( ABS ( OtherVal ) >= 1e9,
               FORMAT ( ABS ( OtherVal ) / 1e9, "$#,##0.00" ) & "B",
               FORMAT ( ABS ( OtherVal ) / 1e6, "$#,##0.0" ) & "M" )

RETURN
    SWITCH (
        TRUE (),
        YearCount <> 1,
            "Select one year to see where AUM growth came from",
        ISBLANK ( AumNow ),
            "No AUM data for " & SelYear & " " & RegionText,
        ISBLANK ( AumLY ),
            SelYear & ": no prior-year balance " & RegionText & ", so growth cannot be split",
        AbsNF + AbsMC = 0,
            "AUM was unchanged in " & SelYear & " " & RegionText,
        IsTie && SameDirection,
            "Net Flows and Market Change contributed about equally to " & SelYear & "'s "
                & GrowthText & " AUM " & GrowthWord & " " & RegionText,
        IsTie,
            "Net Flows and Market Change roughly offset each other in " & SelYear & " "
                & RegionText & " (net AUM " & GrowthWord & " " & GrowthText & ")",
        SameDirection,
            Leader & " drove " & FORMAT ( Share, "0%" ) & " of " & SelYear & "'s "
                & GrowthText & " AUM " & GrowthWord & " " & RegionText,
        -- the two pushed in opposite directions
        SelYear & " AUM " & IF ( Growth >= 0, "rose ", "fell " ) & GrowthText & " " & RegionText
            & ": " & Leader & " (" & LeadText & ") outweighed " & Other & " (" & OtherText & ")"
    )

### Final DAX

Growth Waterfall Title =
VAR YearCount =
    COUNTROWS ( VALUES ( dim_date[year] ) )
VAR SelYear =
    SELECTEDVALUE ( dim_date[year] )
VAR RegionCount =
    COUNTROWS ( VALUES ( dim_advisor[region] ) )
VAR RegionTotal =
    COUNTROWS ( ALL ( dim_advisor[region] ) )

VAR RegionText =
    SWITCH (
        TRUE (),
        RegionCount = RegionTotal, "firm-wide",
        RegionCount = 1,
            "in " & SELECTEDVALUE ( dim_advisor[region] ),
        RegionCount <= 3,
            "in "
                & CONCATENATEX (
                    VALUES ( dim_advisor[region] ),
                    dim_advisor[region],
                    ", ",
                    dim_advisor[region],
                    ASC
                ),
        "across " & RegionCount & " regions"
    )

VAR AumNow = [Ending AUM]
VAR AumLY = [Ending AUM LY]
VAR Growth = [AUM Growth]
VAR NF = COALESCE ( [Net Flows], 0 )
VAR MC = [Market Change]

VAR AbsNF = ABS ( NF )
VAR AbsMC = ABS ( MC )
VAR TieTolerance = 0.005 * ( AbsNF + AbsMC )
VAR IsTie =
    ABS ( AbsNF - AbsMC ) <= TieTolerance

VAR MCLeads = AbsMC > AbsNF
VAR Leader =
    IF ( MCLeads, "Market Change", "Net Flows" )
VAR Other =
    IF ( MCLeads, "Net Flows", "Market Change" )
VAR LeadVal = IF ( MCLeads, MC, NF )
VAR OtherVal = IF ( MCLeads, NF, MC )
VAR SameDirection = NF * MC >= 0
VAR Share = DIVIDE ( LeadVal, Growth )

VAR GrowthWord =
    SWITCH (
        TRUE (),
        Growth > 0, "increase",
        Growth < 0, "decline",
        "change"
    )

VAR AbsG = ABS ( Growth )
VAR GrowthText =
    IF (
        AbsG >= 1e9,
        FORMAT ( AbsG / 1e9, "$#,##0.00" ) & "B",
        FORMAT ( AbsG / 1e6, "$#,##0.0" ) & "M"
    )

VAR LeadText =
    IF ( LeadVal < 0, "-", "+" )
        & IF (
            ABS ( LeadVal ) >= 1e9,
            FORMAT ( ABS ( LeadVal ) / 1e9, "$#,##0.00" ) & "B",
            FORMAT ( ABS ( LeadVal ) / 1e6, "$#,##0.0" ) & "M"
        )

VAR OtherText =
    IF ( OtherVal < 0, "-", "+" )
        & IF (
            ABS ( OtherVal ) >= 1e9,
            FORMAT ( ABS ( OtherVal ) / 1e9, "$#,##0.00" ) & "B",
            FORMAT ( ABS ( OtherVal ) / 1e6, "$#,##0.0" ) & "M"
        )

RETURN
    SWITCH (
        TRUE (),
        YearCount <> 1,
            "Select one year to see where AUM growth came from",
        ISBLANK ( AumNow ),
            "No AUM data for " & SelYear & " " & RegionText,
        ISBLANK ( AumLY ),
            SelYear & ": no prior-year balance "
                & RegionText & ", so growth cannot be split",
        ISBLANK ( MC ) || ISBLANK ( Growth ),
            "Growth components unavailable for "
                & SelYear & " " & RegionText,
        AbsNF + AbsMC = 0,
            "AUM was unchanged in "
                & SelYear & " " & RegionText,
        IsTie && SameDirection,
            "Net Flows and Market Change contributed about equally to "
                & SelYear & " AUM " & GrowthWord & " " & RegionText,
        IsTie,
            "Net Flows and Market Change roughly offset each other in "
                & SelYear & " " & RegionText
                & " (net AUM " & GrowthWord & " " & GrowthText & ")",
        SameDirection,
            Leader & " drove " & FORMAT ( Share, "0.0%" )
                & " of " & SelYear & " AUM " & GrowthWord
                & " " & RegionText,
        SelYear & " AUM "
            & IF ( Growth >= 0, "rose ", "fell " )
            & GrowthText & " " & RegionText
            & ": " & Leader & " (" & LeadText
            & ") outweighed " & Other & " (" & OtherText & ")"
    )

### Changes Made and Rationale

After reviewing Claude's original draft, I retained
its main logic for filter context, negative growth,
equal contributions, and missing prior-year balances.

However, I made three adjustments:

1. Percentage precision: I changed the percentage
   format from "0%" to "0.0%" to communicate the
   contribution of each growth component more
   accurately.

2. Blank-value handling: I removed the COALESCE
   function from Market Change and added an explicit
   blank-value condition. Missing Market Change
   values should not automatically be interpreted
   as zero.

3. Title length: I shortened the primary insight
   title by removing the total dollar amount.
   This information is already displayed in the
   waterfall chart. The shorter title improves
   readability and supports the managing director's
   ability to understand the main takeaway quickly.

### Implementation

The measure is applied to the waterfall chart
title using conditional formatting (fx) and the
Field value option.

### Verification

I tested the final DAX measure in Power BI by selecting different years and regions using the dashboard slicers. The dynamic title accurately adjusted to reflect the selected filter context, identifying the primary driver of AUM growth and updating the corresponding percentage when applicable. The title remained consistent with the values displayed in the waterfall chart across the different selections tested. This confirmed that the measure responds appropriately to user interactions and communicates relevant insights without relying on hardcoded values.
