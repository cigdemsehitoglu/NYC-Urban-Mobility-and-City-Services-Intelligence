# Jira issue draft — Corrected A/B simulation and statistical validation

**Suggested Epic:** Experiment Design & Statistical Evaluation  
**Labels:** `experimentation`, `ab-testing`, `simulation`, `statistics`, `tlc-gold`, `baseline-adjustment`

## Story

As a mobility analytics engineer, I want a reproducible stratified pickup-zone A/B simulation with a baseline-adjusted primary endpoint, so that assignment, randomization inference, power calibration and evidence provenance can be evaluated without overstating a live causal experiment.

## Implementation status

- Package installed and original automated tests passed in the project environment (initial release).
- First real Gold-data simulation executed; its post-period-only primary comparison and power estimator were reviewed and superseded by v1.1 correction.
- v1.1 corrected source code is prepared in this patch. Its project-specific validation remains pending until the patch installer and corrected simulation run successfully in the project `.venv`.
- No live treatment or external A/B platform was used.

## Scope

- Read the local `fact_tlc_zone_daily_2024.parquet` source and preserve its SHA-256.
- Use H1/H2 daily means and zone-level change scores.
- Keep 1:1 assignment within four baseline-demand strata.
- Use stratum-weighted randomization inference on the change score.
- Report a Satterthwaite parametric cross-check and interval.
- Re-randomize within strata for power simulation and calibrate the null rejection rate at alpha 0.05.
- Use 2,000 Monte Carlo replicates per effect by default; report Wilson Monte Carlo intervals.
- Qualify MDE only when the lower Monte Carlo confidence bound reaches 80% power.
- Preserve all earlier outputs and back up files before patching.

## Acceptance criteria

1. All outputs label the work as simulation-only, not a live field experiment.
2. Gold data remains read-only; no warehouse or external service is accessed.
3. The primary endpoint is H2 minus H1 mean daily trips per zone.
4. The primary permutation statistic is the stratum-weighted treatment-control difference in change scores.
5. Permutations preserve treatment counts inside each original stratum.
6. The power loop re-randomizes within strata and applies effects only to newly assigned treatment units.
7. The 0% effect row reports null rejection rate and a Wilson 95% Monte Carlo interval; nominal alpha inclusion is recorded.
8. Power uses the same baseline-adjusted endpoint and reports raw Monte Carlo standard errors/intervals.
9. MDE requires the lower 95% Monte Carlo bound to reach target power.
10. The correction installer backs up the existing code/config/docs and preserves the verified Gold column mapping.
11. All package unit tests pass in the project `.venv`, including the DuckDB Parquet fixture test.
12. A corrected real-Gold run emits an input hash, quality report, assignment CSV, primary estimate, sensitivity estimate, permutation result, power curve, manifest and Markdown summary.

## Evidence required to close

- Correction backup path and installer log.
- `MANIFEST_SHA256.csv` validation.
- Python unit-test output.
- New run `run_manifest.json` and `input_quality.json`.
- `experiment_assignments.csv`, `baseline_balance_by_stratum.csv`, `group_summary.csv`.
- `primary_effect_estimate.json`, `post_only_sensitivity.json`, `permutation_test.json`.
- `power_curve.csv` and `summary.md`.

## Claim boundary

Completion means a statistically reviewed historical-data simulation. It does not mean an actual NYC intervention or live randomized field A/B test occurred.

<!-- NYC_AB_CLOSEOUT_2026-12-23 -->

## 2026-12-23 Closeout: Gold Zero-Fill and Null Error Control

- Gold zero-fill audit: **PASS (7/7 checks)**. The 263-zone × 366-day universe contains 96,258 expected pairs; 84,922 pairs are present in Gold and 11,336 are absent. Silver accepted source reconciliation found **zero trips** for every absent pair.
- Gold and Silver trip totals for the Gold zone universe: **41,155,924 each**; source/Gold count mismatches: **0**; duplicate Gold zone-day keys: **0**.
- Evidence: `documentation/validation/gold_zero_fill_audit_20261223T210112Z/gold_zero_fill_audit.json` and `zero_fill_reconciliation_checks.csv`.
- Historical A/B simulation: `20261223T205521Z`; 263 zones; 132 control / 131 treatment; synthetic scenario -5%; baseline-adjusted difference -25.4526 trips/zone/day; stratified permutation p=0.000300; estimated MDE 6% at 80% target power.
- Null calibration: 61/2,000 = 3.05%; Wilson 95% CI [2.38%, 3.90%], below nominal alpha 5.00%. Classification: **CONSERVATIVE_TYPE_I_ERROR_CONTROL**. This is conservative control under the tested calibration data-generating process, not exact nominal-alpha calibration or a universal guarantee.
- The run is a historical-data simulation with a synthetic treatment effect. No live NYC intervention or field A/B experiment was conducted.
