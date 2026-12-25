# NYC Mobility — TLC Pickup-Zone A/B Experiment Simulation

**Corrected module version:** 1.1.0  
**Experiment ID:** `NYC-TLC-ZONE-AB-SIM-001`  
**Status:** `SIMULATION_ONLY_NOT_A_LIVE_EXPERIMENT`

## 1. Purpose and project context

The NYC Mobility portfolio contains a full-year 2024 TLC Yellow Taxi pipeline, an annual Gold fact layer, quality contracts, warehouse validation and observational R analytics. This module adds an auditable experimentation-design exercise using the annual `fact_tlc_zone_daily_2024` Gold fact.

The question is not whether a real NYC intervention worked. The question is: **how would a stratified pickup-zone experiment be designed and evaluated under explicitly synthetic treatment scenarios, using the historical distribution of daily trips?**

The module demonstrates unit-of-randomization design, reproducible assignment, baseline adjustment, randomization inference, parametric cross-checks, Monte Carlo power diagnostics and provenance. It cannot establish a real-world causal policy effect.

## 2. What has and has not been performed

The package provides executable code and tests. When run locally, it reads the Gold Parquet input and generates a **simulation**, not a field experiment. No treatment was deployed, no zone was operationally exposed, and no treatment exposure was recorded in the historical source.

The configured 5% synthetic reduction is an illustrative scenario. It is not derived from the data, not a recommended operational target and must not be selected because it creates a favorable p-value.

## 3. Experiment design

| Element | Specification |
|---|---|
| Randomization unit | TLC pickup zone |
| Assignment | 1:1 within each stratum; overall counts may differ by one |
| Stratification | Four quantile strata of H1 mean daily pickup trips |
| Baseline | 2024-01-01 to 2024-06-30 (182 days) |
| Historical evaluation reference | 2024-07-01 to 2024-12-31 (184 days) |
| Primary endpoint | Zone-level change: H2 mean daily trips minus H1 mean daily trips |
| Synthetic scenario | Default 5% reduction applied to H2 values in assigned treatment zones only |
| Primary inference | Two-sided stratified randomization permutation test on the change-score endpoint |
| Parametric cross-check | Stratum-weighted Satterthwaite t interval/test on the same endpoint |
| Power | Re-randomization within strata with synthetic effects; same change-score endpoint |
| Alpha / target power | 0.05 / 0.80 |
| Power repetitions | 2,000 per tested effect (configurable) |
| Reproducibility | Fixed seed and SHA-256 of each source Parquet file |

### Why the baseline-adjusted endpoint is primary

The initial implementation compared only the historical evaluation-period mean. The first Gold run showed that this post-period-only contrast could retain a pre-period difference between the randomly assigned groups. The corrected primary endpoint is:

`zone_change = evaluation_mean_daily_trips - baseline_mean_daily_trips`

The primary effect is the stratum-weighted treatment-minus-control difference in this change score. The post-period-only Welch comparison is retained in `post_only_sensitivity.json` as a secondary diagnostic; it is not the primary estimate.

The stratified permutation test reassigns treatment within the original four strata, preserving each stratum's treatment count, and evaluates the same stratum-weighted change-score statistic. The reported parametric interval uses a Satterthwaite approximation to the variance of that stratified estimator.

## 4. Synthetic treatment construction

For each zone assigned to treatment:

`synthetic_H2 = historical_H2 × (1 - assumed_effect_pct / 100)`

For each control zone, the historical H2 value is unchanged. The primary outcome is then computed as `synthetic_H2 - historical_H1`. This injected scenario is known by construction. It is not observed treatment exposure.

## 5. Statistical validation and power

The observed synthetic scenario reports:

- the stratum-weighted treatment and control mean change;
- the difference in changes (treatment minus control);
- a two-sided stratified randomization permutation p-value and a directional reduction p-value;
- a stratum-weighted Satterthwaite t-test and 95% interval as a parametric cross-check;
- a separate post-period-only sensitivity comparison.

The power routine repeatedly redraws assignments within strata, injects each pre-specified synthetic effect into treatment outcomes, recalculates the baseline-adjusted endpoint and applies the stratified Satterthwaite t approximation. At zero effect, it reports the empirical null rejection rate and a Wilson 95% Monte Carlo interval. The interval is checked for inclusion of nominal alpha (0.05); this is a simulation calibration diagnostic, not proof of future field-test validity.

The raw power estimate and its Monte Carlo interval are retained. MDE is reported only when the lower bound of the 95% Monte Carlo interval reaches the configured target power; this is intentionally more conservative than selecting a noisy point estimate.

The power calculation is an approximation to the primary randomization inference, not a nested 10,000-permutation test for every Monte Carlo replicate. This distinction is documented in every report.

## 6. Source data contract and safeguards

Verified Gold schema:

- `calendar_date`
- `pickup_location_id`
- `trip_count`

The expected grain is one row per `calendar_date × pickup_location_id`. The runner fails closed on null/unparseable values, non-finite or negative counts, dates outside 2024, duplicate zone/date keys, missing global calendar dates or fewer than 20 pickup zones.

The historical Gold table is sparse by zone/date. The current configuration explicitly treats absent zone/date combinations as zero trips. The first run found 84,922 observed zone-day rows across 263 zones and 366 global calendar dates, with 88.2233% observed zone-day coverage and 11,336 absent combinations zero-filled. **This is an assumption to be checked against the Gold fact contract**: if absence could mean incomplete ingestion rather than zero trips, the analysis must stop until that semantic is established.

The source Parquet is opened for local analytical reading only. The runner does not connect to BigQuery or Snowflake and does not write to Gold/Silver or warehouse tables.

## 7. Interpretation limits

- No live field experiment or operational treatment occurred.
- Treatment outcomes are synthetic counterfactuals generated by code.
- The H1/H2 historical split does not eliminate seasonality, macro changes or other time-varying confounding.
- Spillover between neighboring zones and driver reallocation are plausible; no-interference is not established.
- Daily pickup-trip volume alone does not measure waiting time, accessibility, congestion, safety, passenger welfare or service quality.
- Zone-level randomization over this historical dataset is a design simulation, not an implemented randomized trial.

**Permitted portfolio wording:** “Implemented and validated a reproducible stratified pickup-zone A/B experiment simulation using historical TLC zone-day data, baseline-adjusted change outcomes, randomization inference and Monte Carlo power diagnostics.”

**Not permitted:** “Ran a live NYC taxi A/B test”, “proved a real intervention reduced demand”, or “estimated a causal policy effect from observed treatment data”.

## 8. Installation and correction

The v1.1 correction installer backs up the existing source, test, config and documentation files under `backups\ab_testing_statistical_correction_<timestamp>` before replacing the statistical implementation. It preserves the verified Gold column mapping and other local configuration. It sets the power replication count to 2,000 and regenerates the package manifest.

Run from Windows PowerShell 5.1:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned -Force

& ".\Install-ABTestingStatisticalCorrection.ps1" `
  -ProjectRoot "E:\Projects\NYC Urban Mobility & City Services Intelligence"
```

The installer runs the package SHA-256 verification and Python unit tests. It then executes the corrected simulation against the exact local Gold Parquet path. It makes no external-service or warehouse connection.

## 9. Outputs

Each run writes to a new UTC-named folder under:

`analytics\experimentation\ab_testing\reports\ab_testing\<UTC_RUN_ID>`

Key evidence:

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

The run is complete only after the installed package test suite passes and a real Gold-data run creates the files above. That remains a simulation, not a live A/B experiment.

<!-- NYC_AB_CLOSEOUT_2026-12-23 -->

## 2026-12-23 Closeout: Gold Zero-Fill and Null Error Control

- Gold zero-fill audit: **PASS (7/7 checks)**. The 263-zone × 366-day universe contains 96,258 expected pairs; 84,922 pairs are present in Gold and 11,336 are absent. Silver accepted source reconciliation found **zero trips** for every absent pair.
- Gold and Silver trip totals for the Gold zone universe: **41,155,924 each**; source/Gold count mismatches: **0**; duplicate Gold zone-day keys: **0**.
- Evidence: `documentation/validation/gold_zero_fill_audit_20261223T210112Z/gold_zero_fill_audit.json` and `zero_fill_reconciliation_checks.csv`.
- Historical A/B simulation: `20261223T205521Z`; 263 zones; 132 control / 131 treatment; synthetic scenario -5%; baseline-adjusted difference -25.4526 trips/zone/day; stratified permutation p=0.000300; estimated MDE 6% at 80% target power.
- Null calibration: 61/2,000 = 3.05%; Wilson 95% CI [2.38%, 3.90%], below nominal alpha 5.00%. Classification: **CONSERVATIVE_TYPE_I_ERROR_CONTROL**. This is conservative control under the tested calibration data-generating process, not exact nominal-alpha calibration or a universal guarantee.
- The run is a historical-data simulation with a synthetic treatment effect. No live NYC intervention or field A/B experiment was conducted.
