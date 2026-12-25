<!-- NYC_AB_CLOSEOUT_2026-12-23 -->

# Jira Evidence: A/B Simulation and Gold Zero-Fill Closeout

**Status:** Local evidence prepared; not imported to Jira.

## 2026-12-23 Closeout: Gold Zero-Fill and Null Error Control

- Gold zero-fill audit: **PASS (7/7 checks)**. The 263-zone × 366-day universe contains 96,258 expected pairs; 84,922 pairs are present in Gold and 11,336 are absent. Silver accepted source reconciliation found **zero trips** for every absent pair.
- Gold and Silver trip totals for the Gold zone universe: **41,155,924 each**; source/Gold count mismatches: **0**; duplicate Gold zone-day keys: **0**.
- Evidence: `documentation/validation/gold_zero_fill_audit_20261223T210112Z/gold_zero_fill_audit.json` and `zero_fill_reconciliation_checks.csv`.
- Historical A/B simulation: `20261223T205521Z`; 263 zones; 132 control / 131 treatment; synthetic scenario -5%; baseline-adjusted difference -25.4526 trips/zone/day; stratified permutation p=0.000300; estimated MDE 6% at 80% target power.
- Null calibration: 61/2,000 = 3.05%; Wilson 95% CI [2.38%, 3.90%], below nominal alpha 5.00%. Classification: **CONSERVATIVE_TYPE_I_ERROR_CONTROL**. This is conservative control under the tested calibration data-generating process, not exact nominal-alpha calibration or a universal guarantee.
- The run is a historical-data simulation with a synthetic treatment effect. No live NYC intervention or field A/B experiment was conducted.


**Suggested acceptance criteria**
- [x] Gold absent zone-day combinations reconciled to Silver accepted source counts (7/7 checks PASS).
- [x] Null calibration classified using the Monte Carlo confidence interval relative to nominal alpha.
- [x] Conservative Type I error control is distinguished from nominal-alpha compatibility.
- [x] Historical simulation, synthetic intervention and no-live-experiment boundary are explicit.
- [ ] Import this evidence into the designated Jira issue and link the run artifacts.
