# Experiment methodology — corrected v1.1

## Research question

How should a repeatable pickup-zone randomized design be specified and evaluated under synthetic treatment effects, using the empirical 2024 TLC zone-day distribution?

## Unit, allocation and strata

- Unit: TLC pickup zone.
- Assignment: 1:1 within four strata; treatment counts are held fixed within each stratum during randomization inference and power simulation.
- Strata: quantiles of zone-level H1 mean daily pickup trips.
- Seed: stored in configuration and run manifest.
- No repeated randomization to obtain a favorable observed balance statistic.

## Historical windows and endpoint

- Baseline: 2024-01-01 through 2024-06-30.
- Historical evaluation reference: 2024-07-01 through 2024-12-31.
- Daily rates are used because the two windows have different day counts (182 vs 184).
- Primary unit-level endpoint: `change_i = synthetic_or_historical_H2_mean_daily_trips_i - H1_mean_daily_trips_i`.
- Primary effect: stratum-weighted treatment-minus-control difference in the endpoint.

The initial implementation used post-period-only means as the primary comparison. That was not sufficiently adjusted for pre-period group differences. Version 1.1 changes the primary endpoint to evaluation-minus-baseline change. The post-period-only Welch comparison is retained as a secondary sensitivity statistic only.

## Synthetic potential outcomes

For assigned treatment units:

`synthetic_H2_i = historical_H2_i * (1 - effect_pct / 100)`

For controls, `synthetic_H2_i = historical_H2_i`. The change endpoint is calculated after this injection. The effect is synthetic by construction and is not an observed or estimated NYC intervention effect.

## Primary randomization inference

1. Compute change score for each zone.
2. Calculate a common-stratum-weighted difference between treatment and control means.
3. Reassign treatment labels within each original stratum, preserving the number assigned to treatment in each stratum.
4. Recalculate the same weighted statistic for each permutation.
5. Use the plus-one Monte Carlo p-value correction.

This conditional randomization test evaluates the sharp null of no treatment effect under the declared assignment mechanism. A negative estimate represents a reduction in the treatment group relative to control.

## Parametric interval and power approximation

The supporting interval/test uses a stratum-weighted difference in changes with variance:

`Var(est) = sum_h w_h^2 * (s^2_T,h / n_T,h + s^2_C,h / n_C,h)`

where `w_h = n_h / N`. Degrees of freedom use a Satterthwaite approximation across treatment/control variance components. This is reported as a parametric cross-check, not as the primary randomization p-value.

Power simulation re-randomizes the same number of treatment units within each stratum, injects the specified synthetic effect into treatment H2 outcomes, recomputes the change endpoint and applies the same stratum-weighted Satterthwaite test. The 0% scenario estimates the empirical null rejection rate. A Wilson 95% Monte Carlo interval is compared with nominal alpha. Power repetitions are set to 2,000 by default; the raw estimates and Monte Carlo intervals are retained. MDE is qualified only if the lower Wilson bound reaches the target power.

## Balance and diagnostics

Report group sizes, H1 means and standardized mean difference. SMD is descriptive; it does not prove equivalence. Do not rerandomize repeatedly based on the realized balance result.

## Data-quality and zero-fill safeguards

Expected source schema: `calendar_date`, `pickup_location_id`, `trip_count`, one row per date-zone key. Fail closed on nulls, non-finite/negative counts, invalid dates, duplicates, missing global dates or too few zones.

The Gold fact is sparse. Absent zone/date pairs are zero-filled only because the configuration explicitly records that assumption. The first run observed 84,922 zone-day rows across 263 zones, 366 dates and 88.2233% zone-day coverage (11,336 absent pairs). This needs to be consistent with the Gold model contract; absence must mean zero trips rather than incomplete ingestion.

## Validity threats and claim boundary

- There is no real treatment deployment or exposure log.
- H1/H2 historical split does not eliminate seasonality or time-varying confounding.
- Pickup-zone spillovers and driver reallocation are plausible.
- Trip volume is not a direct measure of waiting time, service quality, congestion, safety or passenger welfare.
- Results describe a reproducible historical-data simulation only.

Permitted claim: a baseline-adjusted, stratified A/B experiment simulation was implemented and validated. A live A/B test or a measured causal NYC policy effect must not be claimed.

<!-- NYC_AB_CLOSEOUT_2026-12-23 -->

## 2026-12-23 Closeout: Gold Zero-Fill and Null Error Control

- Gold zero-fill audit: **PASS (7/7 checks)**. The 263-zone × 366-day universe contains 96,258 expected pairs; 84,922 pairs are present in Gold and 11,336 are absent. Silver accepted source reconciliation found **zero trips** for every absent pair.
- Gold and Silver trip totals for the Gold zone universe: **41,155,924 each**; source/Gold count mismatches: **0**; duplicate Gold zone-day keys: **0**.
- Evidence: `documentation/validation/gold_zero_fill_audit_20261223T210112Z/gold_zero_fill_audit.json` and `zero_fill_reconciliation_checks.csv`.
- Historical A/B simulation: `20261223T205521Z`; 263 zones; 132 control / 131 treatment; synthetic scenario -5%; baseline-adjusted difference -25.4526 trips/zone/day; stratified permutation p=0.000300; estimated MDE 6% at 80% target power.
- Null calibration: 61/2,000 = 3.05%; Wilson 95% CI [2.38%, 3.90%], below nominal alpha 5.00%. Classification: **CONSERVATIVE_TYPE_I_ERROR_CONTROL**. This is conservative control under the tested calibration data-generating process, not exact nominal-alpha calibration or a universal guarantee.
- The run is a historical-data simulation with a synthetic treatment effect. No live NYC intervention or field A/B experiment was conducted.
