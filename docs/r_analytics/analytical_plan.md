# Analytical Plan

## Research questions

| ID | Question | Gold input | Method | Interpretation |
|---|---|---|---|---|
| RA-01 | How does Yellow Taxi trip volume vary through 2024? | Daily / monthly facts | Daily profile, trailing 7-day mean, monthly aggregation | Descriptive temporal pattern |
| RA-02 | Is there a recurring weekly pattern? | Daily / hourly facts | Weekday summaries, weekly STL, ACF | Seasonality and serial-dependence diagnostics |
| RA-03 | How does hourly activity differ between weekdays and weekends? | Hourly fact | Mean trips per calendar day by hour and day type | Descriptive comparison; not causal |
| RA-04 | How concentrated is observed pickup activity across location IDs? | Zone-daily fact | Annual grouped totals, top-20 ranking, active-day/month counts | Location-ID concentration; no borough inference |
| RA-05 | What is the observed payment-type mix? | Payment-daily fact | Annual/monthly trip-count shares | Raw source-code distribution; no guessed labels |
| RA-06 | How do weekday and month indicators relate to daily volume after accounting for short-range serial correlation? | Daily fact | OLS with weekday/month fixed effects and lag-7 HAC standard errors | Adjusted association, not causal effect |

## Population and grain

- Main population: 41,155,924 accepted trips with pickup dates in calendar year 2024.
- Daily analytical grain: 366 calendar dates.
- Hourly analytical grain: 8,784 date-hour combinations.
- Zone/payment analytical grains: source Gold groups; NULL dimension groups remain included.
- Out-of-year accepted records: 56, retained in the exception Parquet and excluded from all 2024 analyses.

## Analysis sequence

1. Reconfirm independent Gold evidence and fact totals.
2. Extract compact daily/hourly/zone/payment CSVs using DuckDB.
3. Validate row counts, date coverage, and trip-count reconciliation in R.
4. Produce descriptive tables and charts.
5. Perform exploratory weekend/weekday distribution comparisons and report effect size.
6. Fit the adjusted daily-volume association model with lag-7 HAC covariance.
7. Produce a run summary, markdown report, and traceable input manifest.
8. Review the assumptions and limitations before making any business claim.

## Statistical guardrails

- Display means, medians, standard deviations, sample sizes, and effect sizes alongside p-values.
- Treat Welch and Wilcoxon outputs as exploratory because daily counts are temporally dependent and unadjusted.
- HAC standard errors are a limited correction for short-range serial correlation; they do not establish exogeneity or causality.
- STL components are descriptive and depend on the chosen weekly period.
- Do not apply tests to every zone/payment subgroup without a pre-specified question and multiplicity strategy.
- Do not infer passenger counts, person-level behavior, borough-level trends, or payment descriptions from IDs/codes alone.
