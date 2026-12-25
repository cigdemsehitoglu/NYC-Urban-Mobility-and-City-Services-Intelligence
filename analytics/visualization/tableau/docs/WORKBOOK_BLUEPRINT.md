# Tableau workbook and story blueprint

## Visual system

Use a high-contrast, restrained editorial style: dark navy title bands, white canvas, one teal highlight, muted gray gridlines, orange only for warnings. Use consistent units and date formats. Avoid pies for long category lists, 3D, dual axes unless essential, and unexplained red/green semantics.

## Dashboard 1 — Executive Overview

- KPI: annual trips (41,155,924), average daily trips (112,448 from completed R analysis; recompute), number of non-null pickup zones (263), days (366).
- Monthly line/column from `tlc_monthly_kpi_2024.csv`.
- Daily trend from `tlc_daily_kpi_2024.csv`.
- Top 10 zones from `tlc_zone_summary_2024.csv`.
- Caption: “This dashboard describes recorded NYC Yellow Taxi trips in calendar year 2024; it does not represent all transport modes.”

## Dashboard 2 — Demand Rhythm

- Daily time series and month filter.
- Hourly distribution from `tlc_hourly_fact_2024.csv` only after field inspection.
- Weekday pattern calculated from `calendar_date`; show weekday names and sort Monday–Sunday.
- Previously completed R finding: Thursday 123,578 average daily trips and 18:00 highest average hour. Recalculate from exported data before pinning these numbers in the published caption.

## Dashboard 3 — Zone Concentration

- Bar: top 15 pickup location IDs by trip_count.
- Heatmap: `pickup_location_id` × `year_month` using `tlc_zone_monthly_2024.csv`.
- Table: trip_count, active_days, avg_trips_per_calendar_day, annual_trip_share.
- If `tlc_zone_summary_enriched_2024.csv` exists, show `zone_name` and `borough` as labels. Join official shapefile on `LocationID` for a polygon map; no ID-to-coordinate shortcuts.

## Dashboard 4 — City Services Context (Q2 2024)

Only if Q2 facts exist. Use separate 311 and weather views; avoid a dual-axis story that implies causality. Label April 1–June 30 2024. 311 uses the project’s creation-cohort semantics.

## Dashboard 5 — Experimentation Lab

- Show synthetic treatment scenario, baseline-adjusted T-C difference, stratified permutation p-value, MDE and power.
- Use a banner: `SIMULATION ONLY — NOT A LIVE FIELD EXPERIMENT`.
- Keep the Gold source zero-fill audit and conservative Type I error calibration as methods evidence, not as treatment impact.

## Story points

1. Scale and seasonality.
2. Daily/hourly rhythm.
3. Zone concentration.
4. Q2 service/weather context.
5. Experiment design limits and what would be required for a real intervention.
