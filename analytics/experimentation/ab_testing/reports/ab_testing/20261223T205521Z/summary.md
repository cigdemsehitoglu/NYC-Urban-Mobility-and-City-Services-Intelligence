# NYC TLC Pickup-Zone A/B Experiment Simulation Report

- Run ID: `20261223T205521Z`
- Experiment ID: `NYC-TLC-ZONE-AB-SIM-001`
- Status: **SIMULATION ONLY — NOT A LIVE FIELD EXPERIMENT**

## Executive interpretation

This run applies an illustrative **5.0% synthetic reduction** to the evaluation-period outcome for randomly assigned treatment zones. The reduction is injected by code; it was not observed in NYC operations. No real intervention or treatment exposure exists in this dataset.

The primary endpoint is a zone-level change score (evaluation-period mean daily trips minus baseline-period mean daily trips). This baseline adjustment prevents the post-period-only comparison from being interpreted without accounting for pre-period differences.

## Design

- Randomization unit: pickup zone (263 zones).
- Allocation: 131 treatment / 132 control.
- Stratification: 4 baseline-demand strata; seed `20261223`.
- Baseline: 2024-01-01 to 2024-06-30.
- Evaluation: 2024-07-01 to 2024-12-31.
- Primary metric: `mean_daily_pickup_trips_per_zone`; analysis outcome is evaluation minus baseline daily trips per zone.
- Primary inference: stratified randomization permutation test on the stratum-weighted difference in change scores.
- Parametric cross-check and power approximation: stratum-weighted Satterthwaite t-test on the same change-score endpoint.

## Primary synthetic scenario

- Treatment mean change: -18.0836 trips/zone/day.
- Control mean change: 7.3690 trips/zone/day.
- Difference in changes (treatment minus control): -25.4526 trips/zone/day.
- Parametric two-sided p-value: 0.001485.
- Parametric 95% CI: [-40.5519, -10.3533].
- Stratified permutation two-sided p-value: 0.000300 (10000 permutations).
- Directional reduction p-value (secondary): 0.000300.
- Post-period-only unadjusted sensitivity difference: 12.3537 trips/zone/day; Welch p=0.920085. This is secondary and is not the primary baseline-adjusted estimate.

## Randomization and data-quality diagnostics

- Baseline standardized mean difference: 0.0374.
- Absolute baseline SMD below 0.10: True (diagnostic threshold, not a guarantee of equivalence).
- Source rows: 84922; unique pickup zones: 263.
- Global calendar dates present: 366/366.
- Zone/date observation coverage: 88.2233%.
- Absent zone/date pairs zero-filled: 11336.
- Zero-fill is an explicit assumption: absent zone/date rows are interpreted as zero trips. Validate this against the Gold model contract before interpreting results.

## Power and minimum detectable effect diagnostics

- Target power: 80%.
- First tested effect whose 95% Monte Carlo lower bound reaches target power: 6.0%.
- Null rejection rate at 0% synthetic effect: 0.0305 (95% Monte Carlo interval [0.0238, 0.0390]); nominal alpha inside interval: False.
- Power simulation re-randomizes treatment within the observed strata and applies the synthetic effect only to re-randomized treatment zones.
- Power uses the same baseline-adjusted change endpoint and stratum-weighted Satterthwaite t approximation; the observed primary p-value uses the stratified randomization permutation test.
- `estimated_power` is the raw Monte Carlo estimate. MDE qualification uses the lower bound of the 95% Monte Carlo Wilson interval, not a smoothed point estimate.
- Monte Carlo intervals quantify simulation error, not uncertainty about a future live intervention.

## Limitations and permitted claims

1. No intervention was deployed and no actual treatment exposure was recorded.
2. Treatment outcomes are synthetic counterfactuals created by multiplying treated-zone evaluation outcomes by the configured reduction factor.
3. Zone-level interference is plausible: taxi demand and driver supply can move across adjacent zones. The no-interference assumption is not established.
4. Daily pickup-trip volume alone does not measure waiting time, congestion, safety, passenger welfare or service quality.
5. The first/second-half split is a historical design exercise; baseline adjustment does not remove seasonality, macro changes, or other time-varying confounding in observed NYC history.
6. Missing zone/date combinations are zero-filled by explicit assumption; incomplete source capture could bias results.
7. The randomization is simulated over historical zones; it is not an actual assignment or deployment.

**Permitted portfolio wording:** ‘Built and validated a reproducible, stratified pickup-zone A/B experiment simulation using historical TLC zone-day data, baseline-adjusted change outcomes, randomization inference, and Monte Carlo power diagnostics.’

**Not permitted:** ‘Ran a live NYC taxi A/B test’, ‘proved a real intervention reduced demand’, or ‘estimated a causal policy effect from observed treatment data’. 

## Files produced

- `experiment_assignments.csv`
- `group_summary.csv`
- `baseline_balance_by_stratum.csv`
- `scenario_effects.csv`
- `power_curve.csv`
- `primary_effect_estimate.json`
- `post_only_sensitivity.json`
- `permutation_test.json`
- `input_quality.json`
- `run_manifest.json`
- `summary.md`

## Null Type I Error Control Assessment — Closeout Addendum

- Previous automated state: `REVIEW_REQUIRED_NULL_CALIBRATION`.
- Null rejection rate: **61/2000 = 3.05%**.
- Wilson 95% Monte Carlo interval: **[2.38%, 3.90%]**.
- Nominal alpha: **5.00%**. The entire interval is below alpha; classification: **CONSERVATIVE_TYPE_I_ERROR_CONTROL**.
- Interpretation: conservative Type I error control under this tested historical-data calibration design. This is not exact nominal-alpha calibration and is not a universal guarantee.
- The historical A/B run remains a synthetic simulation; no live intervention or field experiment was conducted.
- Gold zero-fill assumption is independently source-reconciled: 11,336 absent zone-day pairs had zero Silver trips; Gold/Silver totals both equal 41,155,924.
- Detailed machine-readable assessment: `null_calibration_assessment.json`.
