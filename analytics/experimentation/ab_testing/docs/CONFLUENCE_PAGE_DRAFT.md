# A/B Experiment Design and Statistical Validation — Corrected v1.1

## Purpose

Document a reproducible, stratified pickup-zone A/B simulation using the 2024 TLC annual Gold fact table. The work demonstrates experiment design and statistical analysis. It does not report a live NYC intervention.

## Why the analysis was corrected

The first Gold-data run compared only the historical H2 outcome means. Its output showed a difference in the H1 baseline means between the realized groups, so a post-period-only contrast was not appropriate as the primary estimate. The original power loop also used a post-period Welch test, while the primary analysis used a separate stratified permutation test; the zero-effect power estimate was far below the nominal alpha in that implementation.

Version 1.1 uses a zone-level change endpoint:

`change_i = H2 mean daily trips_i - H1 mean daily trips_i`

The primary statistic is the common-stratum-weighted treatment-control difference in change scores. The primary p-value comes from a stratified randomization permutation test that preserves treatment counts within each of the four original demand strata.

## Design

- Randomization unit: pickup zone.
- Allocation: 1:1 within four H1 baseline-demand strata.
- Baseline: 2024 H1 (182 days).
- Historical evaluation reference: 2024 H2 (184 days).
- Endpoint: change in zone mean daily trips, H2 minus H1.
- Synthetic effect: configurable; 5% default is illustrative only.
- Primary inference: stratified permutation test on the change endpoint.
- Parametric cross-check: stratum-weighted Satterthwaite t interval/test.
- Power: re-randomized assignments within strata, 2,000 replicates per effect by default.
- Null calibration: 0% synthetic effect rejection rate with Wilson 95% Monte Carlo interval.
- MDE: only qualified when the lower 95% Monte Carlo interval reaches 80% target power.

## Source and data quality

Verified source columns are `calendar_date`, `pickup_location_id`, and `trip_count`; the fact grain is one row per zone/date. The first source read had 84,922 rows, 263 zones and 366 global calendar dates. Zone-day coverage was 88.2233%; 11,336 absent zone/date combinations were zero-filled under an explicit assumption. This assumption must be checked against the Gold model contract before interpretation.

## Evidence status

The first historical simulation ran successfully but is superseded as the primary statistical result by the v1.1 method correction. The corrected implementation is prepared with expanded tests. The correction installer and corrected run must pass in the project environment before new results are published here. Do not carry forward the first run's post-only p-value or power curve as final evidence.

## Limitations

No treatment was deployed and no treatment exposure was recorded. Synthetic effects are injected by code. H1/H2 history does not eliminate seasonality or time-varying confounding. Zone spillovers are plausible. Daily pickup trip counts do not measure waiting time, congestion, passenger welfare, safety or service quality. The result must be described as a historical-data A/B simulation, not a live field experiment or causal policy estimate.

## Publication checklist

- [ ] Correction installer log and backup path
- [ ] Unit tests pass in project `.venv` (including DuckDB Parquet-reader test)
- [ ] New run manifest and source Parquet SHA-256
- [ ] Input-quality report and Gold zero-fill contract confirmation
- [ ] Reproducible assignment and per-stratum baseline balance
- [ ] Baseline-adjusted primary estimate and randomization p-value
- [ ] Post-only sensitivity result clearly marked secondary
- [ ] Null alpha calibration interval
- [ ] Power curve, Monte Carlo intervals and conservative MDE decision
- [ ] Final Markdown report and claim-boundary review

<!-- NYC_AB_CLOSEOUT_2026-12-23 -->

## 2026-12-23 Closeout: Gold Zero-Fill and Null Error Control

- Gold zero-fill audit: **PASS (7/7 checks)**. The 263-zone × 366-day universe contains 96,258 expected pairs; 84,922 pairs are present in Gold and 11,336 are absent. Silver accepted source reconciliation found **zero trips** for every absent pair.
- Gold and Silver trip totals for the Gold zone universe: **41,155,924 each**; source/Gold count mismatches: **0**; duplicate Gold zone-day keys: **0**.
- Evidence: `documentation/validation/gold_zero_fill_audit_20261223T210112Z/gold_zero_fill_audit.json` and `zero_fill_reconciliation_checks.csv`.
- Historical A/B simulation: `20261223T205521Z`; 263 zones; 132 control / 131 treatment; synthetic scenario -5%; baseline-adjusted difference -25.4526 trips/zone/day; stratified permutation p=0.000300; estimated MDE 6% at 80% target power.
- Null calibration: 61/2,000 = 3.05%; Wilson 95% CI [2.38%, 3.90%], below nominal alpha 5.00%. Classification: **CONSERVATIVE_TYPE_I_ERROR_CONTROL**. This is conservative control under the tested calibration data-generating process, not exact nominal-alpha calibration or a universal guarantee.
- The run is a historical-data simulation with a synthetic treatment effect. No live NYC intervention or field A/B experiment was conducted.
