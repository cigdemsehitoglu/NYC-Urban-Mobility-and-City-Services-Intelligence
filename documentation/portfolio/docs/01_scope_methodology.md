# Scope, Questions, and Methodology

## Scope

The main annual analytical population is NYC Yellow Taxi trips with pickup dates in calendar year 2024. The project also uses 311 service-request and NOAA weather data for a shared Q2 2024 window (`2024-04-01` through `2024-06-30`). This separation is intentional: annual TLC facts are not silently joined to Q2-only city-service or weather facts.

## Core questions

1. How does taxi activity vary by day, hour, pickup zone, borough reference, and payment code?
2. How consistent are DuckDB and Spark implementations of the Silver layer?
3. Do accepted Silver records reconcile with the annual Gold population and retained exceptions?
4. What are the temporal and geographic concentration patterns in annual taxi activity?
5. How do Q2 taxi aggregates coexist with Q2 311 service-request and NOAA weather aggregates in the integrated model?
6. Are the transformations and mart outputs testable in dbt and portable across warehouse targets?
7. Which data-quality anomalies should be retained, rejected, or reviewed rather than automatically filtered?

## Methodological rules

- Preserve source provenance and distinguish raw, accepted, rejected, out-of-scope, and modeled populations.
- Use pickup date as the primary annual scope boundary for the TLC Gold population.
- Keep the 56 accepted out-of-year exceptions separate from the 2024 in-scope Gold facts.
- Use source-aligned grain and explicit join keys. For FAERS, when discussed in the separate pharmaceutical project, do not transfer that model's join rules into this NYC project.
- Treat 311 closure measures as creation-cohort measures where applicable; do not interpret same-day closure as the only valid resolution definition.
- Treat Q2 weather and 311 integrations as descriptive alignment, not causal proof.
- Keep raw payment code interpretation explicitly pending where a verified source dictionary has not been applied.
- Retain source-origin fare anomalies for investigation; do not automatically convert them into invalid rows without a documented rule.
- Report inferential statistics alongside effect sizes and diagnostics; do not overstate statistical significance as causality.

## Periods and grains

| Dataset | Period | Grain |
|---|---|---|
| Raw TLC | Jan–Dec 2024 | Trip-level monthly Parquet |
| Silver TLC | Jan–Dec 2024 | Accepted/rejected trip-level records, partitioned by month |
| Annual TLC Gold | Calendar year 2024 | Daily, hourly, zone-daily, payment-daily facts |
| Integrated Q2 Gold | 2024-04-01 to 2024-06-30 | Date, zone, borough and daily fact grains |
| 311 | Q2 2024 | Service request / daily borough aggregate inputs |
| NOAA | Q2 2024 | Daily weather observations |
| R Analytics | Calendar year 2024 | Daily/hourly/zone/payment aggregates |
