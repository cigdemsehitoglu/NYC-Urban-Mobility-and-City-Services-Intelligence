# R Analytics and Advanced R Analytics

## Base R analytics

The annual R Analytics workflow ran with Base R and used timestamped local input snapshots.

- Input snapshot: `data\analytics\r_analytics_2024\20261223T175147064Z`
- Report directory: `reports\r_analytics\2024\20261223T175147064Z`
- Annual Gold population: 41,155,924 trips
- Daily rows: 366
- Hourly rows: 8,784
- Aggregate CSV inputs: 9
- Plots: 7

### Main descriptive results

| Metric | Result |
|---|---:|
| Highest monthly trip total | October: 3,832,761 |
| Mean daily trips | 112,448 |
| Median daily trips | 112,290 |
| Highest average weekday | Thursday: 123,578 |
| Weekend mean | 110,580 |
| Weekday mean | 113,189 |
| Unadjusted Welch p-value | 0.2325 |
| Wilcoxon p-value | 0.1633 |
| Cohen's d | -0.138 |
| Highest average hour | 18:00 |
| Highest known pickup-zone ID | 132: 1,989,261 trips |
| Raw payment code 1 share | 73.98% |

The weekend/weekday difference was not statistically significant in the unadjusted Welch and Wilcoxon comparisons. Payment codes are raw categories unless a verified dictionary is attached.

## Advanced R analytics

- Input snapshot: `data\analytics\r_analytics_advanced_2024\20261223T180224389Z`
- Reports: `reports\r_analytics\advanced\2024\20261223T180224389Z`
- Outputs: 16 CSV files, 1 Markdown summary, 6 plots
- Q2 `dim_zone` matched 263/263 known pickup-zone IDs; used as an ID lookup, not as a full-year 311/weather integration.

### Model and diagnostics

| Diagnostic | Result | Interpretation |
|---|---:|---|
| OLS R² | 0.5519 | In-sample fit; not a causal measure |
| Adjusted R² | 0.5286 | Adjusted in-sample fit |
| Absolute standardized residual > 3 | 4 days | Potential unusual daily observations |
| Ljung–Box tests at lags 7/14/21/28/42 | p < 2e-16 | Strong residual autocorrelation remains |
| Auxiliary heteroskedasticity test | p = 0.01619 | Evidence consistent with non-constant residual variance |
| Month-adjusted weekend coefficient | -2,980 trips/day | Observational conditional association |
| HAC lag-7 p-value | 0.02233 | Inference adjusted for a specified autocorrelation structure; not a cure for misspecification |

### Geographic concentration

| Metric | Result |
|---|---:|
| Known pickup-zone groups | 263 |
| HHI | 252 |
| Gini | 0.851 |
| Top 10 pickup zones share | 37.67% |
| Top 20 pickup zones share | 62.35% |

### Interpretation limits

- The model is observational; no randomized intervention or A/B test was performed.
- Residual autocorrelation and heteroskedasticity signal model limitations.
- HAC standard errors do not repair omitted-variable bias, wrong functional form, or measurement error.
- Raw payment code 0 represented 9.94% and remains pending a verified code dictionary.
- 730,965 negative-fare rows were retained for analysis/review; do not automatically describe them as invalid.
- Power scenarios, where shown, are prospective scenarios and not measured intervention effects.
