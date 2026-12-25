# Statistical correction record — v1.1

**Date:** 2026-12-23  
**Scope:** A/B simulation estimator, randomization inference, power calibration and documentation  
**Source data:** `data/gold/tlc_annual_2024_v1/fact_tlc_zone_daily_2024.parquet` (read-only)

## Why v1.0 was superseded

The first real Gold-data simulation completed technically, but its primary comparison used only H2 evaluation-period means. The reported group means showed a pre-period H1 mean difference, so the post-only contrast was not the best primary estimate for this design. The first power routine also used an unstratified Welch test while the primary inferential result used a stratified permutation test. Its 400 simulations per effect produced a 0% scenario rejection rate of 1.0%, materially below the nominal alpha of 5%; that power curve was not accepted as final evidence.

## v1.1 methodological changes

1. Primary endpoint changed to each zone's H2 mean daily trip count minus its H1 mean daily trip count.
2. Primary point estimate changed to the common-stratum-weighted treatment-minus-control difference in change scores.
3. Stratified randomization permutation test now uses this same change-score statistic and preserves treatment counts inside each original stratum.
4. Parametric interval/cross-check changed to a stratum-weighted Satterthwaite t approximation on the same endpoint.
5. Power simulations now re-randomize treatment inside strata, inject the synthetic effect into newly assigned treatment zones, calculate the same change endpoint, and use the stratum-weighted Satterthwaite approximation.
6. Default power repetitions increased from 400 to 2,000 per effect.
7. The 0% effect scenario reports an empirical null rejection rate and Wilson 95% Monte Carlo interval; the nominal alpha must lie inside that interval for a PASS calibration flag.
8. MDE is qualified only if the lower Wilson 95% Monte Carlo bound meets the configured target power.
9. The old post-period-only Welch result is retained as a clearly secondary sensitivity result.

## Validation performed in the patch-authoring environment

- Python syntax compilation: PASS.
- Statistical and design unit tests: 11 PASS.
- DuckDB Parquet-reader test: skipped in this patch-authoring container because DuckDB is not installed here. The user's project environment previously reported DuckDB 2.0.1; the patch installer re-runs the full suite there and expects this test to execute.
- Synthetic null-calibration test: PASS; empirical rejection rate 5.5% across 2,000 simulated assignments, Wilson 95% Monte Carlo interval [4.58%, 6.59%], containing nominal alpha 5%. This is an implementation test on synthetic fixtures, not the NYC Gold-data result.
- Power-loop benchmark on a synthetic 263-zone fixture: approximately 18.5 seconds for 21 effects × 2,000 assignments in the authoring environment. Actual runtime depends on the project PC.

## Pending project-specific validation

The v1.1 correction must still be installed and executed against the user's local Gold Parquet source. The resulting `run_manifest.json` must show `statistical_validation_state: PASS` for null calibration, and the output should be checked for the actual change-score estimate, permutation p-value, power curve, MDE and source SHA-256.

## Claim boundary

This remains a historical-data simulation with an injected synthetic treatment effect. No real NYC intervention, treatment exposure or live randomized field test was conducted. Statistical validation of the simulation code is not evidence of a real operational effect.

<!-- NYC_AB_CLOSEOUT_2026-12-23 -->

## 2026-12-23 Closeout: Gold Zero-Fill and Null Error Control

- Gold zero-fill audit: **PASS (7/7 checks)**. The 263-zone × 366-day universe contains 96,258 expected pairs; 84,922 pairs are present in Gold and 11,336 are absent. Silver accepted source reconciliation found **zero trips** for every absent pair.
- Gold and Silver trip totals for the Gold zone universe: **41,155,924 each**; source/Gold count mismatches: **0**; duplicate Gold zone-day keys: **0**.
- Evidence: `documentation/validation/gold_zero_fill_audit_20261223T210112Z/gold_zero_fill_audit.json` and `zero_fill_reconciliation_checks.csv`.
- Historical A/B simulation: `20261223T205521Z`; 263 zones; 132 control / 131 treatment; synthetic scenario -5%; baseline-adjusted difference -25.4526 trips/zone/day; stratified permutation p=0.000300; estimated MDE 6% at 80% target power.
- Null calibration: 61/2,000 = 3.05%; Wilson 95% CI [2.38%, 3.90%], below nominal alpha 5.00%. Classification: **CONSERVATIVE_TYPE_I_ERROR_CONTROL**. This is conservative control under the tested calibration data-generating process, not exact nominal-alpha calibration or a universal guarantee.
- The run is a historical-data simulation with a synthetic treatment effect. No live NYC intervention or field A/B experiment was conducted.
