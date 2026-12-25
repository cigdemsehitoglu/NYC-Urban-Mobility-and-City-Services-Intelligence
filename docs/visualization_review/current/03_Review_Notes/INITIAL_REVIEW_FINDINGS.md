# Initial Looker Studio and Tableau Review Findings

Review basis: seven Looker Studio screenshots, ten Looker Studio PDFs, two Tableau SVG dashboard exports, export manifests, input-quality JSON, and the accompanying CSV exports supplied on 2026-12-24.

This is a first-pass review. Findings below identify visible configuration or metric-definition questions; they do not silently alter source data or claim that the live dashboards have been edited.

## Looker Studio

### Page 1 — Executive Overview
- The annual KPI values reconcile to the annual zone and daily export totals: 41,155,924 trips, USD 1,145,390,949.48 total recorded trip amount, and 204,803,559.26 recorded trip miles.
- The monthly trend has date-axis tick labels that appear as irregular calendar dates rather than clean month labels. Consider displaying Jan–Dec as categorical month labels.

### Page 2 — Geographic & Zone Intelligence
- The all-zone screenshot shows 41,155,924 trips, 263 distinct pickup zones, USD 1,145,390,949.48 total amount, and 427.56 for the average of the per-zone daily averages.
- The `avg_trips_per_calendar_day` field sums to 112,447.88 across all zones; its arithmetic mean across 263 zones is 427.56. If the KPI is intended to represent total network-wide average daily trips, use `SUM`, not `AVG`, and label it clearly (for example, `AVERAGE DAILY TRIPS — NETWORK`).
- The separately reported values 1,418,509 trips, 3,875.71 average trips per calendar day, and USD 34,027,447.86 total amount match the `Midtown East` row (`pickup_location_id = 162`) in `tlc_zone_summary_enriched_2024.csv`. A card displaying `1` is therefore likely counting one selected zone, not displaying the pickup location ID. Rename that KPI to `SELECTED PICKUP ZONES` / `PICKUP ZONE COUNT`, or use a different display if the actual zone ID is required.
- Filter controls visibly show field-like placeholder text. Replace placeholders with an intentional all-selection label or clearer control wording, while retaining the existing fields.

### Page 3 — Temporal & Demand Intelligence
- The selected date range is the full 2024 calendar year and matches the annual TLC scope.
- Align KPI number sizes and shorten long currency/volume values consistently if needed, rather than allowing scorecards to render at visibly different sizes.

### Page 4 — Trip Economics & Distance Intelligence
- The annual date range is consistent with the TLC 2024 scope.
- The subtitle wraps the final `2024` onto a separate line; adjust text box width or font size.
- KPI values use visibly different number sizes. Standardize the primary metric font and use compact display units where needed.

### Page 5 — Hourly Performance & Efficiency Intelligence
- The `Trips by Pickup Hour` chart displays only hours 0–9 in the supplied screenshot, although the annual hourly export contains 8,784 date-hour rows and the expected hour domain is 0–23. Check the chart row limit / dimension / filter configuration.
- The chart titled `Average Trip Distance by Pickup Hour (Miles)` shows calendar-date labels on its horizontal axis, not pickup-hour labels. Review the chart dimension and replace it with `pickup_hour` if that is the intended analysis.
- KPI font sizing is inconsistent across cards.

### Page 6 — City Services & 311 Demand Intelligence
- The exported 311 fact table has 545 rows, 91 dates (2024-04-01 through 2024-06-30), six borough keys, and fields `date_key`, `borough_key`, `total_requests`, and `closed_requests` only.
- The screenshot's date control shows 2024-01-01 through 2024-12-31 even though the exported 311 source is Q2-only. Set the visible default date range to 2024-04-01 through 2024-06-30.
- The visible `pickup_hour` and `complaint_type` controls are not supported by the supplied `q2_fact_311_daily_borough.csv` field set. Use a borough control and Q2 date control for this source, or connect a separately evidenced complaint-level source before using complaint-type controls.
- The table titled `Top Complaint Category` displays dates and a row count of six, which corresponds to six borough-level records per date rather than a complaint-category breakdown. Replace it with a chart/table that reflects the actual source grain, such as daily 311 requests by borough, or use complaint-level data if the complaint-category analysis is required.
- The reported 857,940 requests and 9,427.91 average daily requests reconcile to the Q2 export (857,940 / 91 days).

### Page 7 — Weather & Mobility Intelligence
- The visible date range is correct for Q2 2024: 2024-04-01 through 2024-06-30.
- The precipitation export has 91 daily observations and a Q2 total of 236.1 mm; the mean daily precipitation is approximately 2.59 mm. The visible KPI title says `Average Daily Precipitation` while showing 236.1. Either change the metric aggregation to `AVG` (approximately 2.59 mm/day) or rename the current total to `TOTAL Q2 PRECIPITATION (MM)`.
- The screenshot displays 10,773,871 taxi trips, while the supplied Q2 TLC daily and zone-daily exports both sum to 10,777,308. Difference: 3,437 trips. Reconcile the live dashboard connection/filter with the exported Q2 facts before publishing the metric.
- The two time-series charts show parallel trends but do not by themselves quantify a weather–demand relationship. A scatter plot and an explicitly labelled association statistic may strengthen the page, provided the analysis remains non-causal.

## Tableau

### Dashboard 1 — Demand & Spatial Intelligence
- The dashboard contains a weekday-hour heatmap, monthly demand chart, pickup-zone distribution by borough, and a pickup-zone concentration treemap.
- EWR, N/A, and Unknown appear in the borough grouping. Retain these as explicit non-standard/source classifications and explain them in the dashboard note rather than implying they are ordinary NYC boroughs.
- The borough distribution chart is strongly dominated by Manhattan. Consider an alternate scale or a complementary borough-level summary so non-Manhattan distributions remain interpretable.

### Dashboard 2 — Trip Economics & Payment Intelligence
- The `Total Trip Amount per Mile` chart includes Pickup Location ID 1, which maps to Newark Airport (EWR) in the supplied enriched zone lookup. This is a special airport geography and its high amount-per-mile value should be annotated or separated from ordinary NYC pickup-zone comparisons. Keep the metric name as recorded amount per mile; do not relabel it as fare per mile, earnings, or profit.
- The monthly payment composition chart has a dense/ambiguous legend in the exported dashboard. Simplify the view so the reader can distinguish payment-type share from fare and tip amount measures.
- The fare/distance relationship scatter and monthly fare/tip amount chart are present in the SVG export.

## Packaging observations

- There are seven individual Looker Studio screenshots and seven individual page PDFs.
- The three additional PDFs are combined copies: pages 1–3, pages 1–4, and pages 1–7. They are not extra dashboard pages.
- The two Tableau deliverables are SVG vector exports. No `.twb` / `.twbx` Tableau workbook was included in this upload.
- The Looker Studio and Tableau export folders each contain the same 16 CSV files byte-for-byte; the copies remain separated by platform in this review archive.
