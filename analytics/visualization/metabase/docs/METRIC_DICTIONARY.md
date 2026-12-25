# Metric catalogue and interpretation rules

| Metric | Definition | Grain | Safe interpretation | Do not claim |
|---|---|---|---|---|
| Annual trips | `SUM(trip_count)` from `fact_tlc_zone_daily_2024` | 2024 | Accepted TLC trip-record volume represented by Gold | All NYC mobility trips or all modes |
| Daily trips | Sum of `trip_count` across pickup zones per `calendar_date` | Day | Observed daily Yellow Taxi pickup volume | Demand from every transport provider |
| Monthly trips | Sum of daily trip counts grouped by calendar month | Month | Seasonality and volume pattern in 2024 | Cause of month-to-month movement |
| Active pickup zones | `COUNT(DISTINCT pickup_location_id)` for a date | Day | Number of zones with a recorded row that day | Full citywide accessibility |
| Zone trips | `SUM(trip_count)` by pickup zone | Zone/year | Relative concentration of recorded pickup volume | Zone population-adjusted demand |
| Average trips per calendar day | Annual zone trips / 366 | Zone/year | Normalized annual intensity | Average only on days with service; use `active_days` for that |
| Active days | `COUNT(DISTINCT calendar_date)` per zone | Zone/year | Days with a fact row in Gold | Service availability |
| Total amount sum | Sum of Gold `total_amount_sum` | Defined aggregate grain | Recorded total amounts, subject to source nulls and TLC definitions | Net revenue, profit, driver earnings, or cash collected |
| Trip distance sum | Sum of Gold `trip_distance_sum` | Defined aggregate grain | Recorded trip-distance total | Average distance unless denominator treatment is defined |
| Raw payment code | Original payment code in Gold payment fact | Payment code | Distribution of source codes | Payment method names until the official data dictionary is mapped |
| 311 request metric | Existing Q2 Gold 311 fact measures | Daily/borough, Q2 only | City-service request volume as defined by Gold | Annual 311 volume or same-day closure rate unless specifically defined |
| Weather measures | Existing Q2 NOAA Gold measures | Day, Q2 only | Weather conditions observed in Q2 | Causal explanation for taxi or 311 changes |
| A/B synthetic scenario | Simulated treatment effect added by code | Zone/experiment scenario | Design, randomization, power and inference exercise | Live experiment, actual treatment exposure, or observed causal impact |

## Verified project facts already established

- Annual TLC Gold population: **41,155,924** in-scope 2024 trips.
- Annual zone-day fact: **84,922** rows; 263 non-null pickup-zone IDs; 366 dates.
- Gold grain: `calendar_date + pickup_location_id`; null pickup-location group is retained where present.
- Gold was independently post-build validated 44/44 PASS.
- Gold zero-fill reconciliation: 24 accepted Silver Parquet files; 96,258 expected zone-day pairs; 84,922 pairs present; 11,336 absent pairs; **zero** absent pairs had source trips; Silver and Gold totals both 41,155,924; audit 7/7 PASS.
- Q2 integrated city-service and weather marts are **Q2 2024 only** (do not label them annual).
- Existing Q2 Gold facts expected in `data/gold/nyc_mobility_services_q2_2024`: `fact_tlc_daily.parquet`, `fact_tlc_zone_daily.parquet`, `fact_311_daily_borough.parquet`, `fact_weather_daily.parquet`.
- Existing BigQuery marts in project `nyc-mobility-intel-2026`, dataset `dbt_marts`: `mart_daily_mobility_weather` (91 rows), `mart_borough_311_service` (545 rows), `mart_zone_activity_quarterly` (261 rows). BigQuery use is optional and may incur query charges.

## Known analytical findings from the completed R work

- October 2024 had 3,832,761 trips (highest monthly total in the completed R analysis).
- Average daily trips: 112,448; median daily trips: 112,290.
- Thursday had the highest average daily volume in the completed R analysis (123,578).
- 18:00 was the highest average hour in the completed hourly analysis.
- Known pickup location ID 132 had 1,989,261 trips in the completed zone analysis.
- Weekday/weekend difference was not statistically significant in the earlier unadjusted comparison (Welch p=.2325; Wilcoxon p=.1633). Do not describe it as a proven effect.

Treat these as previously generated analytical findings. Recalculate from the current export before presenting in a newly refreshed dashboard. Do not attach a causal explanation.
