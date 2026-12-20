# Exploratory Data Analysis (EDA)

## Purpose

EDA describes what the compact, validated datasets contain, explores temporal and geographic patterns, and identifies questions for the intelligence research stage. EDA is descriptive; it does not prove causal relationships.

## Planned notebooks — 2

| Notebook | Topic | Main analyses |
|---|---|---|
| `notebooks/03_mobility_eda.ipynb` | Yellow Taxi demand | Hour-of-day profile, daily trend, weekday/weekend comparison, zone/borough distribution, top pickup zones, trip-distance/fare aggregates if retained |
| `notebooks/04_city_services_weather_eda.ipynb` | 311 and weather | Daily 311 requests by borough, closed counts and closure rate, top ten problem categories, temperature and precipitation distributions, daily mobility/weather overlays |

## Mobility EDA

- Hourly demand profile across the 91-day period.
- Daily taxi trip count and weekday/weekend summaries.
- Pickup-zone demand ranking and borough roll-up.
- Identify high-activity hours and zones.
- Inspect outlier days and possible data coverage gaps before interpreting peaks.

## City Services EDA

- Daily service-request volume by borough.
- Closed request counts and closure rate (with denominator shown).
- Whole-period top ten problem categories.
- Unknown/unspecified borough volume retained and reported.
- Do not describe the closure rate as an agency performance SLA unless the underlying service-level definition is available.

## Weather EDA

- Daily TMAX, TMIN, and PRCP distributions.
- Missing-observation coverage by datatype.
- Daily taxi volume aligned to Central Park weather observations.
- Use Central Park weather as a single-station proxy, not as borough-specific microclimate data.

## Statistical display rules

- Label units, date window, and aggregation grain on every chart.
- Display denominators for rates and percentages.
- Show missingness or coverage where it changes interpretation.
- Avoid dual axes unless the design is justified and clearly labeled.
- Do not infer causality from visual co-movement.
- Save finalized figures to `reports/figures/` and concise observations to `reports/final_findings.md`.

## EDA outputs

- Hour-of-day and day-of-week demand profiles.
- Daily taxi demand trend.
- Taxi pickup demand by zone/borough.
- Daily 311 request/closure charts by borough.
- Top-ten 311 problem category chart.
- Weather time series and distribution plots.
- Exploratory notes with source, grain, denominator, and limitations.
