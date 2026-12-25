# R Analytics — 2024 Annual TLC Yellow Taxi

Run ID: `20261223T175147064Z`
Generated: `2026-12-23 20:51:49 +03`

## Population and scope

- Dataset: validated 2024 annual Yellow Taxi Gold facts.
- In-scope trips: **41,155,924**.
- Daily observations: **366**; hourly date-hour cells: **8,784**.
- The 56 out-of-calendar-year accepted Silver rows remain in the separate exception Parquet and are not part of these analyses.

## Descriptive findings

- Highest monthly trip total: **October** (3,832,761 trips).
- Weekday with the highest mean daily volume: **Thursday** (123578 trips/day).
- Mean daily volume: **112448**; median: **112290**.
- Weekend mean daily volume: **110580**; weekday mean: **113189**.
- Highest average weekday pickup hour: **18:00**.
- Highest average weekend pickup hour: **18:00**.
- Highest-volume known pickup location ID: **132** (1,989,261 trips).
- Trips with NULL pickup location ID: **0**.
- Most frequent payment source code: **1** (30,448,661 trips).

## Statistical analysis

- Weekend vs weekday unadjusted mean difference: **-2609 trips/day** (Cohen's d = -0.138).
- Welch t-test p-value: `0.2325`; Wilcoxon p-value: `0.1633`. These are exploratory unadjusted tests and should not be treated as causal evidence.
- A daily-volume linear model adjusts for weekday and month indicators and reports lag-7 HAC standard errors. See `daily_volume_regression_hac.csv`.
- STL and ACF outputs are descriptive diagnostics of weekly structure and serial dependence.

## Interpretation limits

- Trip records are not unique passengers, residents, or complete city mobility.
- Payment types are preserved as source codes; this report does not assign semantic labels.
- Pickup location IDs are analyzed as IDs; borough/zone names are not inferred or fabricated.
- The annual TLC dataset is not directly joined to Q2-only 311/NOAA snapshots.
- No randomized treatment assignment or intervention metadata exists in these historical aggregates. No A/B test, DiD, or causal effect is estimated.
- Daily observations may be serially dependent. HAC errors mitigate some dependence in the regression but do not solve omitted-variable or causal-identification problems.
