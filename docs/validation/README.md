# Validation — NYC Urban Mobility & City Services Intelligence

**Documentation snapshot:** 2026-12-23  
**Purpose:** Source-specific validation rules, reusable validation design, and pointers to executed quality evidence.

## 1. Purpose and validation boundaries

Validation answers: **Does this dataset meet the contract defined for its source, processing layer, and analytical grain?**

Keep validation logic at the boundary where it can be enforced and interpreted correctly:

- **Bronze / source extraction:** source identity, extraction window, schema, manifest completeness, and source-level anomalies.
- **Silver / standardized data:** types, timestamp consistency, domain rules, accepted/rejected disposition, and row-count reconciliation.
- **Gold / analytical data:** declared grain, uniqueness, metric validity, denominators, and date/hour coverage.
- **Cross-source integrations:** join coverage, cardinality, preservation of source totals, and explicit handling of unknown keys.
- **Warehouse models:** dbt tests for SQL model and relationship contracts.
- **Spark quality workload:** Deequ for Spark-native profiling and constraints on the annual TLC dataset.

Do not treat a validation report as proof of causality, business correctness beyond its declared rules, or absence of all possible data defects.

## 2. Source periods and date-window policy

Do not apply one global date window to every source. The project expanded the TLC Yellow Taxi trip dataset to the full 2024 calendar year, while supporting source snapshots may retain their original shorter extraction period.

| Source / dataset | Recorded project period | Validation policy |
|---|---|---|
| TLC Yellow Taxi monthly trip files | 2024-01-01 to 2024-12-31 | Expect all 12 monthly files and validate month-specific boundaries and row counts. |
| 311 service-request source snapshot | 2024-04-01 to 2024-06-30 | Validate against the extraction manifest for that snapshot; do not silently widen its period to the TLC calendar year. |
| NOAA weather source snapshot | 2024-04-01 to 2024-06-30 | Validate against the extraction manifest and report missing observation coverage. |
| Reference / lookup tables | Source-dependent | Apply the documented reference-table version and do not reject solely because a static lookup has no trip-date field. |

The extraction manifest is the authoritative record for the actual query window and source snapshot. If a source is refreshed or expanded, update its manifest and the relevant validation contract together.

## 3. Validation module and test design

The following paths describe the planned reusable module layout from the original validation design. Their presence and execution status must be verified in the repository before they are described as implemented; this table alone is not evidence that the files exist or have passed.

### 3.1 Validation modules — design targets

| File | Layer / scope | Main checks |
|---|---|---|
| `src/validation/validate_bronze.py` | Extracted source outputs | Required columns, data types, source-specific date boundaries, non-empty responses, API manifest presence, duplicate group keys |
| `src/validation/validate_silver.py` | Standardized tables | Type contracts, null rules, timestamp consistency, allowed categories, valid ranges, uniqueness |
| `src/validation/validate_gold.py` | Analytical tables | Grain/key uniqueness, metric constraints, date/hour completeness where applicable, valid denominators |
| `src/validation/validate_integrations.py` | Cross-source joins | Taxi-zone lookup match rate, borough mapping, date-key coverage, NOAA join coverage, row-count preservation |

### 3.2 Automated test modules — design targets

| File | Test focus |
|---|---|
| `tests/test_schema_contracts.py` | Required columns, types, nullability, schema compatibility |
| `tests/test_quality_rules.py` | Domain and metric rules |
| `tests/test_integrity_and_joins.py` | Unique keys, foreign-key/reference matches, join cardinality |
| `tests/test_model_features.py` | Feature columns, chronological ordering, target integrity, leakage guards |

Use `pytest` for automated unit and contract tests where appropriate. Prefer small synthetic fixtures or compact generated aggregate datasets; do not make every test read the downloaded raw archives. Large annual processing checks belong in the ETL/Spark/Deequ execution layer, not in every unit-test invocation.

## 4. Core deterministic rules

### 4.1 Shared rules

- Validate dates against the relevant source manifest and declared dataset period; do not use a single project-wide date window.
- Group keys must be unique at the declared table grain where uniqueness is part of the contract.
- Counts must be non-negative integers.
- Required columns must exist and have the expected types.
- Null values must follow an explicit per-column policy; do not convert unknown values into zero without justification.
- Extraction manifests should include source ID, URL, query window, extraction time, row count, and file size. Record hashes where the ingestion process provides them.
- Report rejected, unresolved, or unmatched records explicitly. Do not silently drop rows to make a check pass.

### 4.2 TLC rules

Apply rules according to the table grain. A raw trip record, a zone-hour aggregate, and a zone-day aggregate do not share the same column contract.

**Trip-level / Silver rules**

- Pickup and drop-off timestamps must be present for accepted records and must satisfy the declared chronological and duration rules.
- `trip_distance` must be present and non-negative for accepted records under the current ETL contract.
- Pickup and drop-off location identifiers must be validated and unresolved identifiers reported.
- Fare fields may contain unusual or negative values. Do not reject all negative fares without checking source semantics and documenting the rule.
- Accepted and rejected row counts must reconcile to the complete input for each month.

The active ETL can classify rejected rows using these reason codes:

- `MISSING_PICKUP_DATETIME`
- `MISSING_DROPOFF_DATETIME`
- `INVALID_TIME_ORDER`
- `DURATION_OVER_24_HOURS`
- `MISSING_TRIP_DISTANCE`
- `NEGATIVE_TRIP_DISTANCE`
- `INVALID_PICKUP_LOCATION`
- `INVALID_DROPOFF_LOCATION`

For the 2024 annual Silver output, 13,510 records were classified as `INVALID_TIME_ORDER` and 230 as `DURATION_OVER_24_HOURS`; the other six configured categories had zero rows. These are observed counts for the validated 2024 output, not permanent expectations for future source snapshots.

**Aggregate TLC rules**

- `pickup_hour` must be an integer from 0 through 23 where the column exists.
- `trip_count` must be a non-negative integer.
- Average trip distance, if included, must not be negative. Outliers are flagged, not automatically deleted.
- A missing date-hour group is not automatically a zero. Fill a count with zero only after confirming extraction completeness for the entire relevant source period and the intended group grain.

### 4.3 311 rules

- `request_count` must be a non-negative integer.
- `closed_request_count` must be between zero and `request_count` for the same date and borough.
- `closure_rate = closed_request_count / request_count` must be between 0 and 1 when the denominator is positive; otherwise it is null.
- Keep unknown or unspecified borough values visible in a separate group rather than silently dropping them.
- `complaint_type` values can change over time; do not assume a permanently closed vocabulary.
- Reconcile grouped totals to the corresponding source snapshot and its manifest.

### 4.4 NOAA rules

- `datatype` must be one of `TMAX`, `TMIN`, or `PRCP` for this project.
- `PRCP` must not be negative.
- When both values exist for the same day, `TMAX` should not be lower than `TMIN`.
- Missing weather observations remain null and are counted in a coverage report.
- Units and conversion method must be documented. Prefer the NOAA API's declared metric-unit conversion rather than undocumented manual scaling.

### 4.5 Integration rules

- Taxi-zone reference joins must report matched and unmatched `pulocationid` counts; apply an equivalent rule to drop-off zones where relevant.
- Every borough roll-up must reconcile to the source zone-level taxi total, allowing only explicitly explained unknown/unmapped zones.
- Daily taxi totals joined to NOAA must preserve the taxi date grain; weather coverage must be reported separately.
- 311 borough totals must reconcile to the corresponding source aggregate total, including an unknown borough bucket when present.
- Joining weather to hourly taxi data repeats one daily weather observation across that day's hours. Document this intentional one-to-many relationship and avoid treating the repeated weather rows as independent observations.

## 5. Executed quality evidence and current status

This section distinguishes executed evidence from design targets.

| Area | Current evidence | Status / reporting rule |
|---|---|---|
| DuckDB TLC Silver | 41,155,980 accepted + 13,740 rejected = 41,169,720 annual input rows | Completed for 12 months. |
| Spark TLC Silver | Annual reconciliation and row-level multiset / physical Parquet parity against DuckDB | 12/12 monthly validations passed. |
| Deequ annual contract | 12 monthly reports; 32 constraints per month; 384 applications; 0 failed constraints | 12/12 monthly reports PASS. |
| dbt inventory | 34 test definitions in `dbt/target/manifest.json` | Report as 34 defined tests, not necessarily 34 executed in the latest run. |
| dbt run-results artifact | Three test results, all successful, in the recorded 2026-12-22 artifact | Report exactly 3 successful executions for that artifact. |
| Reusable Python validation modules and four test modules listed above | Their paths are retained as design targets in this document | Do not claim existence or a pass rate without checking their current files and execution evidence. |

### 5.1 Deequ report locations

The successful annual Deequ batch ID is `20261223_192400_834_localjar_full_year`.

- JSON summary: `reports/spark/deequ/deequ_full_year_2024_20261223_192400_834_localjar_full_year.json`
- CSV summary: `reports/spark/deequ/deequ_full_year_2024_20261223_192400_834_localjar_full_year.csv`
- Standard output: `reports/spark/deequ/execution_logs/deequ_full_year_stdout_20261223_192400_834_localjar_full_year.log`
- Standard error: `reports/spark/deequ/execution_logs/deequ_full_year_stderr_20261223_192400_834_localjar_full_year.log`

The annual result records 41,169,720 total input rows, 41,155,980 accepted rows, 13,740 rejected rows, 12/12 monthly PASS reports, 384 constraint applications, zero failed constraints, and `production_data_modified=false`.

The Spark session stopped successfully. The standard-error log also contains Windows temporary-file/JAR cleanup stack traces during shutdown. Record these as cleanup diagnostics; they did not change the reported monthly quality status. No separate process-tree cleanup pass is claimed.

### 5.2 dbt evidence interpretation

The 34-test count comes from the dbt manifest inventory. The recorded `run_results.json` artifact contains only three executions, all successful:

- `unique_mart_daily_mobility_weather`
- `unique_mart_borough_311_service`
- `unique_mart_zone_activity_quarterly`

The project also has previously executed 14-model / 34-test full-build baselines on Snowflake and BigQuery. After the later adapter-aware percentage-macro change, targeted compilation, dry-run, and Borough mart rebuilds were completed; the full 14-model / 34-test suite was not rerun after that targeted change. Keep these evidence periods distinct.

## 6. Validation result format and pipeline behavior

For each validation execution, record the following fields where supported by the framework:

- `check_id`
- `dataset_name`
- `severity` (`ERROR`, `WARNING`, `INFO`)
- `status` (`PASS`, `FAIL`, `WARN`)
- `observed_value`
- `expected_rule`
- `affected_row_count` or `affected_group_count`
- `run_timestamp`
- `details` / remediation note

A consolidated CSV and concise Markdown report under `reports/validation/` may be used for framework-independent summaries when such a reporting layer is implemented. Do not claim that `reports/validation/validation_summary.csv` exists unless it has been generated and checked. Critical schema, date-window, key-uniqueness, and impossible-metric failures should fail the relevant pipeline. Warnings must remain distinguishable from passes.

## 7. Notebook / review interface

`notebooks/01_source_validation.ipynb` was identified in the original design as a review interface for validation outputs. Treat it as a planned interface unless its current presence is confirmed. Core validation logic belongs in reusable modules or the relevant ETL / Spark / dbt layer, not only in a notebook.

## 8. Completion criteria

A validation component is complete only when all of the following are available for its declared scope:

1. The implementation exists at a documented path and has an identified owner / execution boundary.
2. The contract and exception policy are explicit and source-specific.
3. The relevant tests or validation run have executed against the intended input scope.
4. Results, counts, timestamps, and provenance are saved under the project reports structure.
5. Failures are corrected or documented as accepted exceptions with rationale.
6. The README reports the exact evidence available and does not infer an overall pass rate from partial runs.

The annual DuckDB / Spark / Deequ TLC validation described above meets its recorded execution criteria. The design-target Python module paths and the dbt full-suite rerun after the later macro change remain separate items and must not be represented as completed by the Deequ result.