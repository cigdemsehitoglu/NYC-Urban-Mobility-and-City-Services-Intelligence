# Intelligence Research

## Purpose

The Intelligence Research stage synthesizes validated EDA results across mobility, city services, and weather. It translates metrics into carefully qualified findings relevant to city operations and urban mobility.

It is not a separate raw-data ingestion stage and it is not a causal-impact evaluation.

## Planned notebook — 1

`notebooks/05_intelligence_research.ipynb`

## Research questions and evidence

| Research question | Evidence used | Required caution |
|---|---|---|
| When is Yellow Taxi demand highest? | Hourly and daily taxi aggregates | Yellow Taxi only; not all modes or all traffic |
| Which taxi zones / boroughs show the highest activity? | Daily pickup-zone summaries + Taxi Zone Lookup | Pickup locations only; zone-level counts reflect the taxi dataset's reporting coverage |
| How do 311 request volumes vary by borough? | Daily borough request counts | 311 requests are not a complete measure of every city service need or incident |
| Which 311 problem categories are most frequent? | Top-ten full-period category aggregate | Ranking does not support category-by-day trend analysis |
| Are taxi demand and weather associated? | Daily taxi totals + Central Park TMAX/TMIN/PRCP | Observational association; one weather station; no causal interpretation |
| Do taxi demand and 311 activity move together? | Daily taxi totals and daily borough 311 summaries | Different data-generating processes and populations; interpret cautiously |
| Which baseline model best estimates hourly taxi trip counts? | Chronological holdout metrics for Dummy, Linear Regression, Decision Tree | Small 91-day study window; historical weather features; no operational claim |

## Required research method

1. State the question before selecting the metric.
2. Identify source, aggregation grain, period, numerator, and denominator.
3. Confirm validation and advanced-quality flags for the fields used.
4. Show relevant descriptive statistics and uncertainty/coverage caveats.
5. Use Spearman correlation for monotonic daily associations when appropriate; report sample size and p-value, and avoid causal language.
6. Compare weekdays and weekends with a justified statistical test; check assumptions and consider a non-parametric test when appropriate.
7. Separate observed facts, statistical associations, model results, interpretations, and recommendations.
8. Record alternative explanations and data limitations.

## Decision Tree model comparison

The model target is hourly Yellow Taxi pickup count. Compare:

- Training-period mean baseline (`DummyRegressor`).
- `LinearRegression`.
- `DecisionTreeRegressor` with constrained depth and minimum leaf size.

Use the same chronological train/test split and comparable features. Report MAE and RMSE. Do not choose the best model from training error. Inspect overfitting and residuals. Do not call this a citywide mobility forecast.

## Final intelligence report

The final report should contain:

- Executive summary with no unsupported claims.
- Period and source coverage.
- Mobility findings.
- City-service findings.
- Weather association results.
- Model comparison and its limitations.
- Operationally relevant implications phrased as hypotheses or evidence-based observations.
- Data-quality issues that affect confidence.
- Recommended next research steps.

Every numerical finding must link to a generated table, query, notebook output, or saved figure. No findings are prewritten in this blueprint because analysis has not yet been run.
