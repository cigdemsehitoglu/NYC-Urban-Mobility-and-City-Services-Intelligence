# Governance, Risks, and Decisions

## Accepted design decisions

- Separate annual TLC Gold from Q2 integrated Gold.
- Retain DuckDB and Spark Silver implementations because parity and independent validation provide value.
- Retain Deequ for Spark-scale monthly contracts.
- Do not add GX, Soda, or Pandera as redundant layers without a concrete validation gap.
- Do not add scikit-learn without a defined predictive/decision use case.
- Treat Snowflake as intended primary and BigQuery as comparative target, while reporting actual evidence independently.
- Keep Power BI as the final presentation phase.
- Retain and investigate negative fare anomalies rather than universally filtering them.
- Define 311 closure measures with explicit cohort/window semantics.

## Key risks and limitations

| Risk / limitation | Consequence | Control |
|---|---|---|
| 311 and NOAA are Q2-only | Cross-domain analysis is not full-year | Label period on every output |
| NOAA station is location-specific | Not a complete citywide weather grid | Describe as a station proxy |
| Residual autocorrelation and heteroskedasticity | OLS inference has limitations | Disclose diagnostics; do not overstate inference |
| Raw payment codes | Labels may be misinterpreted | Keep raw codes until dictionary validated |
| Snowflake profile includes COMPUTE_WH | Remote queries may incur cost | Cost gate before debug/test queries |
| Credentials are local-only | Exposure risk in docs/Git | Never publish secret values or files |
| Power BI not built | No final executive-facing report yet | Treat as pending gate |

## Questions answered

- Which technology decisions were accepted, deferred, or rejected?
- What limits the interpretation of findings?
- What cloud-cost and security risks remain?
- What must not be claimed in portfolio materials?
