# Data Validation

## Purpose

Data Validation applies deterministic, rule-based checks to confirm that source extracts and transformed datasets satisfy their declared schemas, keys, ranges, time windows, and cross-table relationships.

Validation answers: **“Does this dataset meet the agreed contract?”** It is distinct from Advanced Data Quality, which investigates broader patterns, anomalies, and changes.

## Planned validation modules — 4

| File | Layer / scope | Main checks |
|---|---|---|
| `src/validation/validate_bronze.py` | Extracted source outputs | Required columns, data types, date boundaries, non-empty responses, API manifest presence, duplicate group keys |
| `src/validation/validate_silver.py` | Standardized tables | Type contracts, null rules, timestamp consistency, allowed categories, valid ranges, uniqueness |
| `src/validation/validate_gold.py` | Analytical tables | Grain/key uniqueness, metric constraints, date/hour completeness where applicable, valid denominators |
| `src/validation/validate_integrations.py` | Cross-source joins | Taxi-zone lookup match rate, borough mapping, date-key coverage, NOAA join coverage, row-count preservation |

## Planned automated test modules — 4

| File | Test focus |
|---|---|
| `tests/test_schema_contracts.py` | Required columns, types, nullability, schema compatibility |
| `tests/test_quality_rules.py` | Domain and metric rules |
| `tests/test_integrity_and_joins.py` | Unique keys, foreign-key/reference matches, join cardinality |
| `tests/test_model_features.py` | Feature columns, chronological ordering, target integrity, leakage guards |

Use `pytest` for automated tests. The test suite should operate on small synthetic fixtures and/or the compact generated aggregate datasets, not on downloaded raw archives.

## Core deterministic rules

### Shared rules

- All dates must fall within 2024-04-01 to 2024-06-30 unless a documented reference table is exempt.
- Group keys must be unique at the declared table grain.
- Counts must be non-negative integers.
- Required columns must exist and have the expected types.
- Null values must be treated according to an explicit per-column policy.
- Extraction manifests must include source ID, URL, query window, extraction time, row count, and file size.

### TLC rules

- `pickup_hour` must be an integer from 0 through 23.
- `trip_count` must be a non-negative integer.
- `pulocationid` must be a valid identifier field; unresolved IDs must be counted and reported.
- Average trip distance, if included, must not be negative. Outliers are flagged, not automatically deleted.
- Fare fields can include unusual or negative values; do not reject all negative fares without first checking source semantics and documenting the rule.
- A missing date-hour group is not automatically a zero. Fill a count with zero only after confirming extraction completeness for the entire relevant source period and the intended group grain.

### 311 rules

- `request_count` must be a non-negative integer.
- `closed_request_count` must be between zero and `request_count` for the same date and borough.
- `closure_rate = closed_request_count / request_count` must be between 0 and 1 when the denominator is positive; otherwise it is null.
- Keep unknown or unspecified borough values visible in a separate group rather than silently dropping them.
- `complaint_type` values can change over time; do not assume a permanently closed vocabulary.

### NOAA rules

- Datatype must be one of `TMAX`, `TMIN`, or `PRCP` for this project.
- `PRCP` must not be negative.
- When both values exist for the same day, `TMAX` should not be lower than `TMIN`.
- Missing weather observations remain null and are counted in a coverage report.
- Units and conversion method must be documented. Prefer NOAA API metric-unit conversion rather than undocumented manual scaling.

### Integration rules

- Taxi zone reference joins must report matched and unmatched `pulocationid` counts.
- Every borough roll-up must reconcile to the source zone-level taxi total, allowing only explicitly explained unknown/unmapped zones.
- Daily taxi totals joined to NOAA must preserve the taxi date grain; weather coverage must be reported separately.
- 311 borough totals must reconcile to the corresponding source aggregate total, including an unknown borough bucket when present.
- Joining weather to hourly taxi data repeats one daily weather observation across that day's hours; document this intentional one-to-many relationship.

## Validation result format

Each validation run should produce:

- `check_id`
- `dataset_name`
- `severity` (`ERROR`, `WARNING`, `INFO`)
- `status` (`PASS`, `FAIL`, `WARN`)
- `observed_value`
- `expected_rule`
- `affected_row_count` or `affected_group_count`
- `run_timestamp`
- `details` / remediation note

Recommended outputs: `reports/validation/validation_summary.csv` and a concise Markdown summary. Fail the pipeline on critical schema, date-window, key uniqueness, or impossible metric failures. Warnings should not be silently converted to passes.

## Notebook

`notebooks/01_source_validation.ipynb` is the review interface. It loads the validation outputs and displays summaries; core validation logic stays in reusable Python modules.

## Completion criteria

All four validation modules and all four test modules must exist; tests must run; each failure must be resolved or documented as an accepted exception; and the evidence must be saved. No actual pass rate or number of passing checks should be reported until execution.
