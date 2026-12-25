# Data lineage and source scope

| Layer | Source | Scope | Use in this dashboard | Notes |
|---|---|---|---|---|
| Annual fact | `data/gold/tlc_annual_2024_v1/fact_tlc_zone_daily_2024.parquet` | Calendar 2024 | Main TLC reports | Read-only; 84,922 rows |
| Annual daily | `fact_tlc_daily_2024.parquet` | 2024 | Daily trend | Exported raw and/or derived daily KPI |
| Annual hourly | `fact_tlc_hourly_2024.parquet` | 2024 | Hourly patterns | Exported if present; schema discovered at runtime |
| Annual payment | `fact_tlc_payment_daily_2024.parquet` | 2024 | Raw payment-code mix | Codes remain raw pending dictionary verification |
| Q2 fact | `data/gold/nyc_mobility_services_q2_2024/` | 2024-04-01 to 2024-06-30 | City service/weather context | Exported only if local files exist |
| A/B output | `analytics/experimentation/ab_testing/reports/ab_testing/` | Historical simulation run | Experimentation Lab | Simulation only, synthetic effect |
| Optional warehouse | BigQuery `nyc-mobility-intel-2026.dbt_marts` | Existing Q2 marts | Optional direct Q2 source | No export/build/write; query charges possible |

The exporter records input path, SHA-256, bytes, row count, optional source omissions and output hashes in `export_manifest.json`.
