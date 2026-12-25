# Metabase database model

The exporter creates a SQLite snapshot from versioned local Gold files. Table names are stable; the physical DB file is versioned by export run.

| Table | Grain | Main columns / use |
|---|---|---|
| `tlc_zone_day_2024` | calendar_date × pickup_location_id | Detailed annual TLC zone-day fact (84,922 rows) |
| `tlc_daily_kpi_2024` | date | daily trips, active pickup zones, amount sum, distance sum |
| `tlc_monthly_kpi_2024` | month | monthly trips and aggregate sums |
| `tlc_zone_summary_2024` | pickup zone/year | annual trip count, active days, average calendar-day trips, trip share |
| `tlc_zone_monthly_2024` | pickup zone/month | zone seasonality |
| `tlc_zone_summary_enriched_2024` | pickup zone/year | Optional zone name/borough join if Q2 `dim_zone` field mapping is discoverable |
| `tlc_daily_fact_2024` | source daily fact grain | Raw annual daily fact, if present |
| `tlc_hourly_fact_2024` | source hourly fact grain | Raw annual hourly fact, if present |
| `tlc_payment_daily_fact_2024` | source payment/day grain | Raw annual payment daily fact, if present |
| `q2_fact_311_daily_borough` | source Q2 daily/borough grain | Q2 2024 city-service fact, if present |
| `q2_fact_weather_daily` | date | Q2 NOAA weather fact, if present |
| `q2_fact_tlc_daily` | date | Q2 TLC daily fact, if present |
| `q2_fact_tlc_zone_daily` | date × zone | Q2 TLC zone-day fact, if present |
| `ab_power_curve` | synthetic effect scenario | Latest A/B power diagnostics, if present; simulation only |
| `ab_experiment_assignments` | pickup zone | Latest synthetic assignments, if present; simulation only |

Optional tables are created only when matching local files exist. The export manifest records each omission rather than pretending the table was loaded.

## Permission approach

Keep the SQLite snapshot local. In Metabase, do not grant broad admin permissions to casual users. Use data view/query permissions appropriate to the audience. Review SQL and AI-generated queries before saving shared content.
