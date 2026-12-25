# Advanced R Analytics Add-on

## Purpose

Extend the completed R Analytics v1 using its existing compact 2024 input snapshot. The add-on does not rescan the 41M-row source and does not alter Gold, Silver, Q2 Gold, dbt, or prior reports.

## Research and diagnostic work

1. **HAC sensitivity:** Re-estimate the existing weekday/month/trend model with Bartlett HAC lags 7, 14, 21, and 28.
2. **Adjusted day-type association:** Estimate weekend vs weekday after month adjustment. Weekday indicators are not included simultaneously because day type is deterministically composed from weekday.
3. **Residual diagnostics:** Residual ACF, Ljung–Box statistics at lags 7/14/21/28/42, an auxiliary-regression heteroskedasticity diagnostic, and days with absolute standardized residuals above 3.
4. **Pickup-location concentration:** HHI, Gini, top-N shares, monthly concentration, and month-to-month ranking stability over known pickup IDs.
5. **Reference mapping:** Optionally map IDs to names using the existing Q2 Gold `dim_zone`. Unmatched IDs stay unmatched; the Q2 dimension is only a reference lookup and no annual 311/NOAA join is performed.
6. **Payment-code diagnostics:** Monthly raw-code shares, Shannon entropy, and an explicit review flag for code 0. No labels are guessed.
7. **Source anomaly profile:** Monthly negative-fare counts remain visible; anomalous rows are not deleted.
8. **Prospective experiment planning:** Illustrative two-arm sample-size scenarios for standardized effects 0.10–0.50. These are not estimates of historical treatment effects.

## Inputs and outputs

- Reads the newest prior snapshot under `data/analytics/r_analytics_2024/<run_id>`.
- Writes optional zone reference mapping under `data/analytics/r_analytics_advanced_2024/<run_id>`.
- Writes outputs under `reports/r_analytics/advanced/2024/<run_id>`.
- Uses base R only; no CRAN package installation.

## Guardrails

- The validated 2024 population remains 41,155,924 trips; 56 out-of-year records remain separate exceptions.
- All outputs are observational/associational. No randomized A/B test, DiD, or causal effect is estimated.
- HAC standard errors do not solve omitted-variable bias, model misspecification, or establish causality.
- Zone IDs are not neighborhoods or population counts. The Q2 `dim_zone` is used only as a reference lookup.
- Payment types remain raw codes pending authoritative source-dictionary verification.
