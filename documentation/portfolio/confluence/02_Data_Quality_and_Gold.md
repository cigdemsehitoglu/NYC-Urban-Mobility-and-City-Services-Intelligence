# Data Quality and Gold Models

## Silver populations

| Population | Rows |
|---|---:|
| Raw TLC input | 41,169,720 |
| DuckDB accepted | 41,155,980 |
| DuckDB rejected | 13,740 |
| Spark accepted | 41,155,980 |
| Spark rejected | 13,740 |

Spark completed monthly validation for 12/12 partitions, with row-multiset parity and physical Parquet validation passing.

## Annual Gold

The accepted Silver count reconciles as 41,155,924 in-scope 2024 trips plus 56 out-of-year exceptions. The four annual facts `fact_tlc_daily_2024`, `fact_tlc_hourly_2024`, `fact_tlc_zone_daily_2024`, and `fact_tlc_payment_daily_2024` each reconcile to 41,155,924 trips. Independent post-build validation: 44/44 PASS.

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

311 and NOAA are Q2-only. Do not generalize these integrated outputs to the whole year.

## Deequ

Annual full-year Spark quality validation: 12/12 monthly reports PASS, 32 constraints/month, 384 constraint applications, 0 failures.

## Anomaly policy

Negative fare anomalies are retained for investigation and not automatically treated as invalid. The current project includes different anomaly snapshots/counts; do not merge them into a single rate without aligning the population and definition. Payment codes remain raw where a validated dictionary has not been applied.
