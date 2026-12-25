# Experimental Design and Causal-Inference Protocol

## Current 2024 data status

The annual TLC Gold dataset is observational. It does not contain a randomized treatment assignment, intervention indicator, intervention date, or eligible control cohort. Therefore, this project does **not** claim to have performed an A/B test and does not estimate a causal treatment effect from the current Gold facts.

## Future randomized design template

A future operational pilot (for example, a defined pickup-zone intervention) could use a cluster-randomized design:

1. **Intervention:** specify one operational change and its implementation version before assigning units.
2. **Randomization unit:** use a suitably separated zone-time cluster (such as zone-week) where operational spillovers can be controlled or measured. Randomization at trip-level is generally inappropriate when one intervention changes a whole location/time environment.
3. **Allocation:** randomize eligible clusters to treatment/control within pre-defined strata such as baseline activity and weekday/weekend composition.
4. **Primary outcome:** pre-register a single measurable outcome (for example, trips per eligible zone-hour) and its denominator.
5. **Secondary outcomes:** define these in advance; avoid selecting outcomes after seeing results.
6. **Power:** estimate sample size using pre-period variance, cluster count, intra-cluster correlation, expected effect, alpha, and target power.
7. **Analysis:** intention-to-treat as the primary estimand; cluster-robust inference at the randomization unit; document missingness and non-compliance.
8. **Interference:** assess whether treatment can displace activity to nearby zones or adjacent hours. If interference is likely, define buffer zones or a network-aware assignment strategy.
9. **Governance:** pre-register the protocol, assignment seed, exclusions, stopping rule, metric definitions, and analysis code before outcomes are examined.

This is a design template only. It requires a real intervention, eligible units, random assignment, and operational data not present in the historical files.

## Quasi-experimental alternatives

### Difference-in-differences (DiD)

Only consider when there is a documented intervention date, treated and comparison units, sufficient pre/post periods, stable outcome measurement, and a defensible parallel-trends argument. Required diagnostics include event-study/pre-trend plots, composition checks, anticipation assessment, spillover analysis, and sensitivity to comparison-group choice. A two-period treated-versus-untreated difference alone is not enough.

### Interrupted time series (ITS)

Only consider when there is a clearly documented intervention date, enough evenly spaced observations before and after, stable measurement and population definitions, and no major concurrent intervention that could explain the change. Model level and slope changes, seasonality, autocorrelation, and sensitivity to the intervention window.

## Current project decision

For the 2024 TLC-only analysis, use descriptive statistics, time-series diagnostics, and explicitly non-causal adjusted associations. Do not run DiD/ITS without intervention and comparison metadata. Do not present historical weekday/weekend differences as an A/B test.
