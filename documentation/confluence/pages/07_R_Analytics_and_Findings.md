# R Analytics and Findings

## Base R descriptive analysis

- Annual Gold population: 41,155,924 trips.
- Daily aggregate rows: 366; hourly rows: 8,784.
- October total: 3,832,761 trips.
- Mean daily trips: 112,448; median: 112,290.
- Thursday had the highest weekday mean: 123,578.
- Weekend mean: 110,580; weekday mean: 113,189.
- Unadjusted Welch p = 0.2325; Wilcoxon p = 0.1633; Cohen's d = -0.138.
- Highest average hour: 18:00.

## Advanced R diagnostics

- OLS R² = 0.5519; adjusted R² = 0.5286.
- Four days had absolute standardized residuals above 3.
- Ljung–Box p-values below 2e-16 at lags 7, 14, 21, 28, and 42 indicate residual autocorrelation.
- Auxiliary heteroskedasticity p = 0.01619.
- Month-adjusted weekend coefficient = -2,980 trips/day; HAC lag-7 p = 0.02233.
- Known pickup-zone concentration: 263 groups; HHI 252; Gini 0.851; top 10 share 37.67%; top 20 share 62.35%.

## Questions answered

- What are the descriptive temporal patterns?
- How do weekday/weekend means compare?
- What diagnostic issues remain in the OLS model?
- How concentrated is activity across known pickup zones?

## Interpretation limits

All results are observational. No A/B test, randomized intervention, or causal estimate was produced. HAC standard errors do not cure model misspecification. The weekend coefficient must not be presented as a proven intervention effect. Raw payment code 0 is not semantically interpreted without a verified code dictionary.
