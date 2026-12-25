# Gold Data Products

## Annual TLC Gold

The accepted Silver population reconciles as:

- 41,155,924 trips in the calendar-year 2024 analytical scope.
- 56 accepted out-of-year rows retained separately as exceptions.

Four annual facts reconcile to the in-scope trip total:

- `fact_tlc_daily_2024`
- `fact_tlc_hourly_2024`
- `fact_tlc_zone_daily_2024`
- `fact_tlc_payment_daily_2024`

Independent post-build validation: **44/44 PASS**. Evidence directory: `reports/gold/annual_tlc_gold_postbuild_validation_20261223T172450Z/`.

## Q2 integrated Gold

| Table | Rows |
|---|---:|
| `dim_date` | 91 |
| `dim_zone` | 265 |
| `dim_borough` | 6 |
| `fact_tlc_daily` | 91 |
| `fact_tlc_zone_daily` | 21,196 |
| `fact_311_daily_borough` | 545 |
| `fact_weather_daily` | 91 |

Total physical row count across the seven tables: 22,285. 311 and NOAA are Q2-only.

## Questions answered

- Which Gold subject areas exist?
- What is the grain and population of each product?
- How do annual Gold facts reconcile?
- What is excluded from the annual population and why?

## Contract rule

Do not imply the Q2 `dim_zone` lookup makes 311 or NOAA annual. Preserve period and grain in downstream metrics and BI labels.
