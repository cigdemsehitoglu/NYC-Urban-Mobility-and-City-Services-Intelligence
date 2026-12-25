# Dashboard blueprint — Data Studio

## Style direction

Use a clean enterprise reporting look inspired by modern commerce/operations dashboards: white or very light canvas, deep navy headings, restrained teal/blue accents, consistent typography, generous spacing, no 3D charts, no decorative gauges. Use orange only for warnings or notable exceptions. Put an “as-of / source / scope” note in every page footer.

## Page 1 — Executive Overview

**Business question:** What is the scale and broad rhythm of recorded 2024 Yellow Taxi pickup activity?

- KPI cards: 41,155,924 annual trips; 112,448 average daily trips (previous R analysis; recalculate from current export); 263 pickup zones; 366 calendar days.
- Monthly trip trend (column or line): `year_month` × `trip_count`.
- Daily trend (line): `calendar_date` × `trip_count`, with optional 7-day moving average only if implemented transparently.
- Top 10 pickup zones (horizontal bar): `pickup_location_id` × `trip_count`.
- Annotation: “Yellow Taxi TLC records only; not all NYC passenger mobility.”

**Decision support:** establish volume and where deeper analysis should focus. Not a service-level performance scorecard.

## Page 2 — Demand Rhythm

- Daily time series with date-range filter.
- Monthly seasonality.
- Hourly bar using `tlc_hourly_fact_2024.csv` if the output exists and its discovered schema supports an hour field.
- Day-of-week only if derived from the daily date field; label timezone/date convention.
- Previously completed R finding: Thursday average 123,578; 18:00 highest hour. Recalculate before presenting as current chart annotation.

**Decision support:** describe recurring high-volume windows. Do not prescribe staffing without vehicle supply, wait times or driver availability.

## Page 3 — Zone Concentration

- Horizontal top-N bar and 80/20 cumulative share (if calculated with a documented denominator).
- Zone × month heatmap for selected top zones.
- Zone table with annual trips, active days and average trips per calendar day.
- Use zone name / borough only if an auditable dimension lookup is present in the export manifest.
- Do not treat numeric zone IDs as geographic coordinates. For a true shape map, join the official TLC taxi-zone shapefile using `LocationID` and retain source attribution.

**Decision support:** identify concentration and mix changes. This is not population-adjusted demand or access equity.

## Page 4 — Recorded Amount & Payment Profile

- Monthly `total_amount_sum` next to trip count.
- Payment code distribution using raw codes, not friendly names until a verified dictionary map is added.
- Tooltips should explain that source nulls/definitions are inherited from Gold.
- Do not label total amount as profit, net revenue, or driver income.

## Page 5 — City Services & Weather (Q2 2024)

Only show if Q2 local fact CSVs exist. Daily/borough 311 measures and NOAA daily measures get separate charts with shared date filters only when date fields match. Put a Q2 2024 badge in title and a note: “Descriptive co-movement only; no causal attribution.” Respect the 311 creation-cohort definition; do not call it same-day closure.

## Page 6 — Experimentation Lab

- Scenario label: `SIMULATION ONLY — NOT A LIVE FIELD EXPERIMENT`.
- Display randomization unit (pickup zone), groups (132 / 131), synthetic scenario (-5%), baseline-adjusted difference, permutation p-value, MDE and power curve from the latest validated run.
- Display conservative Type I error classification and link to final closeout JSON.
- Add an explicit note: no real intervention/exposure was recorded.

## Filter design

Global filters: date range (only for daily data sources), zone ID, borough (only if verified lookup exists). Avoid mixing annual TLC and Q2 city-service data on one unqualified date axis.
