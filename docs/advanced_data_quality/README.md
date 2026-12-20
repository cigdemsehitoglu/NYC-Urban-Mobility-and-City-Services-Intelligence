# Advanced Data Quality

## Purpose

Advanced Data Quality goes beyond pass/fail schema checks. It profiles the compact aggregate datasets, measures coverage, investigates unusual changes, and produces a transparent quality scorecard.

Validation asks whether a declared rule is satisfied. Advanced Data Quality asks whether the data is sufficiently complete, consistent, representative, stable, and fit for the intended analysis.

## Planned implementation

### Reusable Python modules — 2

| File | Responsibility |
|---|---|
| `src/quality/aggregate_profile.py` | Completeness, uniqueness, distribution summaries, date coverage, group cardinality, and reference-match profiles |
| `src/quality/anomaly_detection.py` | Flag unusual daily/hourly count changes using robust thresholds and rolling comparisons |

### Notebook — 1

`notebooks/02_advanced_data_quality.ipynb` combines profiles, exception tables, and visual diagnostics. The reusable logic remains in `src/quality/` so it can be rerun outside the notebook.

## Quality dimensions

| Dimension | What is measured | Example |
|---|---|---|
| Completeness | Missing required observations/fields | Number and percentage of days with NOAA TMAX, TMIN, PRCP |
| Uniqueness | Duplicate business keys | Duplicate date-hour or date-zone groups |
| Validity | Values conform to expected ranges/types | Negative counts, invalid hours, negative precipitation |
| Consistency | Metrics and totals agree across tables | Borough roll-up versus zone-level taxi total |
| Referential integrity | Keys resolve to reference tables | `pulocationid` matched to Taxi Zone Lookup |
| Timeliness | Data is available for the intended window | Missing leading/trailing dates or extraction staleness |
| Temporal coverage | Expected time buckets are present | Missing day-hour buckets after extraction completeness is established |
| Distribution stability | Values differ materially from recent history | Abrupt change in hourly or daily trip counts |
| Anomaly review | Unusual aggregate values/groups | Robust z-score or median absolute deviation flags |

## Required analyses

1. **Coverage matrix:** expected versus observed dates, hours, zones, and borough buckets.
2. **Null profile:** null count and percentage by field, with separate treatment for expected nullable fields.
3. **Duplicate profile:** duplicate group keys before and after transformation.
4. **Reference-match report:** matched/unmatched taxi zones and borough labels.
5. **Cross-table reconciliation:** compare Gold totals with their Silver inputs.
6. **Temporal anomaly scan:** use rolling median / median absolute deviation or a documented robust threshold for daily/hourly counts.
7. **Distribution checks:** compare weekday/weekend profiles and early/late study-window distributions; investigate large differences rather than automatically deleting them.
8. **Quality scorecard:** provide dimension-level indicators and explain any weighting. Do not create a single opaque score that hides critical failures.

## Critical methodological limitation

This project deliberately receives **aggregated source outputs**, not every original trip or 311 request. Therefore, many row-level quality checks cannot be performed locally. For example, the project cannot independently inspect every original trip's pickup/dropoff chronology or every request's full field consistency after the source has returned only grouped counts.

Quality checks must be described accurately as **aggregate-level checks** unless a source-side query explicitly returns an additional diagnostic aggregate. Do not claim full raw-record data profiling.

## Anomaly policy

- An anomaly flag is an investigation prompt, not proof that a value is wrong.
- Preserve the original aggregate values.
- Do not delete peaks simply because they exceed an IQR or robust threshold.
- Compare anomalies with source coverage, holidays/events only when documented, missingness, and adjacent time buckets.
- Keep thresholds and parameters in configuration or in a documented analysis cell.

## Deliverables

- Coverage matrix.
- Null and duplicate profiles.
- Zone/borough referential-integrity report.
- Reconciliation report.
- Time-series anomaly table with method and threshold.
- Dimension-level quality scorecard.
- A short limitations statement explaining what aggregated data prevents us from validating.

No anomaly counts, percentages, or quality scores should be placed in the README until measured from a completed run.
