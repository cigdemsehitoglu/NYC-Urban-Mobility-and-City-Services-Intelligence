# Advanced R Analytics — 2024 Annual TLC

Generated: 2026-12-23 21:02:25 +03

## Validated scope

- Annual Yellow Taxi Gold population: 41,155,924 trips.
- Existing independent Gold validation: 44/44 PASS (the source R Analytics snapshot was produced from that validated output).
- 56 out-of-year accepted Silver rows remain excluded in the exception Parquet.

## Model diagnostics

- OLS R-squared: 0.5519; adjusted R-squared: 0.5286.
- Absolute standardized residuals > 3: 4 day(s).
- Ljung–Box p-values by lag: 7d=<2e-16; 14d=<2e-16; 21d=<2e-16; 28d=<2e-16; 42d=<2e-16.
- Breusch–Pagan-style auxiliary test p-value: 0.01619.
- HAC coefficient estimates are compared across lags 7, 14, 21, and 28 in `hac_lag_sensitivity.csv`.
- Residual diagnostics identify specification issues; they do not establish causality.

## Month-adjusted weekend association

- Weekend coefficient: -2980 trips/day (HAC lag 7 p=0.02233).
- Observational association only; no treatment assignment or causal interpretation.

## Pickup-location concentration

- Known pickup ID groups: 263; HHI: 252 (0–10,000 scale); Gini: 0.851.
- Top 10 known pickup IDs share: 37.67%; top 20 share: 62.35%.
- Q2 reference-zone mapping matched 263 of 263 known pickup IDs. Unmatched IDs remain explicit; labels are not guessed.
- Zone IDs are location categories, not people, neighborhoods inferred from IDs, or population-normalized demand.

## Payment-code and quality diagnostics

- Raw payment code 0 share: 9.94%; investigate against the authoritative source dictionary.
- Negative-fare source anomaly rows: 730965; retained, not filtered.
- Payment-type codes remain raw source codes; no semantic label is inferred.

## Prospective experiment design

- Power scenarios assume independent randomized units, equal variance, two-sided two-sample tests, alpha 0.05, and 80% power.
- Scenarios are planning aids only. They omit clustering, exposure imbalance, attrition, and serial correlation; real design must use the randomized unit and outcome variance appropriate to the intervention.
- The historical 2024 aggregates contain no randomized treatment assignment; no A/B test or causal effect is estimated.

## Outputs

- HAC lag sensitivity, residual ACF/Ljung–Box, heteroskedasticity diagnostic, and large-residual-day tables.
- Annual/monthly pickup concentration, monthly rank stability, and reference-name mapping coverage.
- Payment-code monthly shares, negative-fare counts, and prospective sample-size scenarios.
- Figures `08` through `13` provide diagnostic and concentration views.

## Limitations

- Analysis uses daily/aggregate facts, not trip-level passengers or complete city mobility.
- The Q2 `dim_zone` is used only as a reference lookup; Q2-only 311/NOAA facts are not joined to annual TLC.
- HAC lag choice, residual diagnostics, and multiple model checks are sensitivity tools, not a substitute for a pre-registered model or causal design.
