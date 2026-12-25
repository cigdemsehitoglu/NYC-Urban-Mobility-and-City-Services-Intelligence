# Governance and Limitations

## Decisions

- Keep annual TLC Gold and Q2 integrated Gold separate.
- Retain DuckDB and Spark Silver implementations because parity/reconciliation adds evidence.
- Retain Deequ as the Spark-scale quality contract; avoid adding tools only to increase the stack list.
- GX/Soda/Pandera are not adopted as duplicate layers without a concrete unmet need.
- Do not add scikit-learn without a real predictive/decision question.
- Snowflake is the intended primary target; BigQuery provides comparative warehouse validation. Record each platform's actual test/build state independently.
- Power BI remains the final presentation phase.

## Limitations

- TLC and 311 are observational sources; request counts are not a census of all urban issues.
- NOAA station data is a location-specific proxy, not a citywide neighborhood weather grid.
- Q2-only 311/NOAA constrain cross-domain analysis to Q2.
- Residual autocorrelation and heteroskedasticity remain in the current advanced R model.
- No A/B test or randomized causal analysis has been performed.
- Payment codes remain raw pending verified lookup.

## Security

Never include `.p8`, `.dpapi`, passwords, tokens, private keys, or credential-bearing profile values in Confluence, Jira, screenshots, or Git. Store only non-secret configuration names and high-level authentication status.
