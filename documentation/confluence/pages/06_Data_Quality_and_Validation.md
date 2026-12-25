# Data Quality and Validation

## Validation layers

| Layer | Purpose | Verified result |
|---|---|---|
| DuckDB/Spark reconciliation | Independent Silver implementations | Same accepted/rejected populations |
| Spark monthly checks | Month partition parity and physical Parquet validation | 12/12 months passed |
| Annual Gold post-build validation | Gold schema/population/contract validation | 44/44 PASS |
| Deequ | Annual Spark data-quality constraints | 12/12 months PASS; 32 constraints/month; 384 applications; zero failures |
| dbt / BigQuery | Model/source/mart assertions in warehouse context | 35/35 PASS; stored failures 0 |

## Questions answered

- Which tests exist at each layer?
- What populations and grains do they validate?
- What has passed, failed, or not been run?
- What is the difference between parity, quality contracts, and warehouse model tests?

## Data-quality interpretation

- Rejected count is a pipeline outcome, not a statement that all rejects share one cause.
- Negative fare anomalies are retained for investigation rather than universally filtered.
- Payment code semantics remain pending a verified dictionary.
- Q2 city-service metrics should state the request cohort and time window; closure measures are not reduced to same-day closure only.
- Do not rerun completed validation suites without a defined gap or change.
