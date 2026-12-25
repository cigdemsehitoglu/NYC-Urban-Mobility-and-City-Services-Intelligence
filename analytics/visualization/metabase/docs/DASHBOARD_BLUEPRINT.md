# Metabase dashboard blueprint

## Collection: NYC Mobility

### 1. Executive Overview

- KPI cards: annual trip count 41,155,924; average daily trips 112,448 (recalculate); 263 non-null zones; 366 days.
- Monthly trips line/column; daily trips line; top 10 zones bar.
- Text card: TLC Yellow Taxi records only, 2024; not all modes.

### 2. Demand Rhythm

- Daily trend with date filter.
- Monthly seasonality.
- Hourly chart from `tlc_hourly_fact_2024` after checking hour field.
- Optional weekday chart derived from daily date. Do not assert causal reason.

### 3. Zone Concentration

- Top 10/20 pickup zones.
- Zone-month heatmap/pivot.
- Annual zone summary table including active days and annual trip share.
- Map only if official taxi-zone geometry is joined by LocationID. Do not map zone ID as a coordinate.

### 4. City Services Context — Q2 2024

- Q2 311 daily/borough facts and Q2 weather daily facts.
- Separate charts with Q2 label; no causal interpretation.
- Preserve 311 creation-cohort definition.

### 5. Experimentation Lab

- Show the -5% synthetic scenario, baseline-adjusted difference, stratified permutation p-value, MDE and power curve.
- Badge/text: SIMULATION ONLY — NOT A LIVE FIELD EXPERIMENT.
- Keep Gold zero-fill reconciliation and conservative Type I error control as method evidence.

### 6. Data Quality & Provenance

- Gold counts and SHA source reference.
- 7/7 zero-fill audit checks.
- A/B 16/16 test evidence and final closeout path.
- Distinguish automated test status from live field experimentation.
