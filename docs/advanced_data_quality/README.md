# Advanced Data Quality — NYC Urban Mobility & City Services Intelligence

**Documentation snapshot:** 2026-12-23  
**Workstream status:** Annual DuckDB/Spark/Deequ validation execution completed; documentation close-out in progress.

## 1. Purpose and scope

This document records the project's Advanced Data Quality architecture, implementation decisions, execution evidence, and known limitations. Tools are selected for distinct technical responsibilities, not to increase the technology count.

The current quality layers are:

- **DuckDB / SQL ETL controls:** deterministic row-level rules and accepted/rejected outputs in the incremental TLC pipeline.
- **Spark validation:** distributed processing and cross-engine reconciliation of the annual TLC Silver dataset.
- **Deequ:** Spark-native profiling and constraint validation over the 2024 TLC Yellow Taxi workload.
- **dbt tests:** warehouse-model and relationship checks for Snowflake and BigQuery models.

Pandera is not adopted because the active DuckDB ETL has no demonstrated natural Pandas DataFrame boundary. Great Expectations Core and Soda Core remain deferred because no separate requirement has been demonstrated. Do not describe these deferred tools as implemented.

## 2. Current project baseline

### 2.1 Existing warehouse quality tests

The dbt project has the following recorded inventory:

| Item | Recorded baseline |
|---|---:|
| dbt Core | 1.12.8 |
| dbt-duckdb | 1.12.0 |
| dbt-snowflake | 1.12.6 |
| dbt-bigquery | 1.12.5 |
| SQL models | 14 |
| Defined dbt data tests | 34 |
| `not_null` tests | 17 |
| `unique` tests | 5 |
| `accepted_values` tests | 2 |
| Singular SQL tests | 10 |
| Historical Snowflake full-build baseline | 14 models / 34 tests passed |
| Historical BigQuery full-build baseline | 14 models / 34 tests passed |

The 14-model / 34-test results are historical full-build evidence. After the later adapter-aware percentage-macro change, targeted mart compilation, dry-run, and Borough mart rebuilds were performed; the full 14-model / 34-test suite was not rerun after that targeted change.

The `dbt/target/manifest.json` inventory generated on 2026-12-22 records 34 test definitions. The corresponding `dbt/target/run_results.json`, generated at `2026-12-22T18:03:15.713032Z`, contains only three executed test results, all successful:

- `unique_mart_daily_mobility_weather`
- `unique_mart_borough_311_service`
- `unique_mart_zone_activity_quarterly`

Therefore, report **34 defined tests** and **3 successful tests in that specific run-results artifact**. Do not report 34/34 as having run in that artifact. Preserve the existing dbt suite; add tests only when a specific uncovered requirement is established.

### 2.2 Active TLC ETL and Silver baseline

The active DuckDB incremental pipeline is:

`scripts/etl/tlc_incremental_pipeline.py`

It uses DuckDB and SQL-based Parquet operations, including `read_parquet(...)`, accepted/rejected outputs, incremental manifests, and run-event handling. The active implementation has no demonstrated natural Pandas DataFrame boundary.

The full-year 2024 TLC Yellow Taxi source contains **41,169,720 rows** across 12 monthly files. The production Silver baseline is:

| Dataset | Rows |
|---|---:|
| Accepted | 41,155,980 |
| Rejected | 13,740 |
| Total | 41,169,720 |

The DuckDB and Spark Silver outputs reconciled to the same annual accepted/rejected totals. Row-level multiset parity and physical Parquet validation passed for all 12 months. These results do not authorize modification or regeneration of the existing production Silver outputs as part of documentation work.

### 2.3 Spark and Deequ runtime separation

The annual Deequ workload ran in an isolated Windows runtime so that the main project environment did not need to be replaced for this assessment.

| Component | Deequ execution runtime |
|---|---|
| Python | 3.12.16 |
| PySpark / Apache Spark | 4.1.4 |
| PyDeequ | 1.7.0 |
| Deequ artifact | `2.0.18-spark-4.1` |
| Java | Eclipse Temurin 17 |
| Execution mode | `local[2]` |
| Hadoop runtime | 3.4.2 |

The runtime root is `D:\NYC_Mobility_Deequ_Cluster`. The Deequ JAR was loaded from the verified local Ivy-cache path using Spark's `spark.jars` setting; the successful annual run did not depend on resolving `spark.jars.packages` at Spark startup. This isolated runtime must not be confused with the main project's `.venv`.

WSL was not installed or required. The existing Windows-based workflow remains the chosen execution environment.

### 2.4 Source-level anomaly note

A prior source-quality investigation identified 17 negative `avg_fare` values in the Bronze TLC zone-daily source snapshot. These were present in the source, not created by the downstream transformation. Treat this as a source-level anomaly observation, not as proof that the same count exists in a later refreshed snapshot. Do not impose a blanket non-negative rule on all fare fields without checking source semantics and documenting the rule.

## 3. Tool selection and decisions

| Tool | Intended layer | Current decision | Rationale |
|---|---|---|---|
| dbt tests | Snowflake / BigQuery models | Retain | Existing 34-test inventory is the warehouse SQL baseline; avoid duplicate checks without a demonstrated gap. |
| DuckDB / SQL | TLC ETL | Retain | Natural execution boundary for Parquet transformations, deterministic row rules, and accepted/rejected outputs. |
| Apache Spark | Annual TLC processing and validation | Implemented | Existing Spark Silver run and annual reconciliation provide a demonstrated Spark workload. |
| Deequ | Spark quality constraints | Implemented and annual run validated | Full-year 2024 workload completed with 12/12 monthly reports passing. |
| Pandera | Python/Pandas DataFrames | Not adopted in current scope | No natural Pandas DataFrame boundary was established in the active ETL. |
| Great Expectations Core | Expectation suites | Deferred | No independent expectation-suite requirement has been established. |
| Soda Core | YAML contracts / monitoring | Deferred | No separate monitoring or YAML-contract requirement has been established. |
| scikit-learn | Predictive / statistical modelling | Out of scope for this workstream | No justified modelling problem is part of the current data-quality contract. |

### 3.1 Pandera decision

Pandera is appropriate when a real Pandas DataFrame is naturally created or transformed and needs explicit schema or business-rule validation. The active TLC ETL uses DuckDB SQL and Parquet operations; converting a large Parquet dataset to Pandas solely to introduce Pandera would add avoidable memory pressure and a new processing boundary without demonstrated value.

The Spark DataFrames used by Deequ are Spark DataFrames, not Pandas DataFrames. No Pandas conversion is introduced for this workstream. Reconsider Pandera only if a genuine Python/Pandas boundary appears and its input, output, row volume, and memory cost can be measured.

### 3.2 Deequ responsibilities and completed scope

The implemented Deequ contract covers Spark-native quality checks over monthly accepted and rejected Silver inputs. Its checks include completeness, required-value and allowed-value constraints, business-range rules, and consistency of the ETL's accepted/rejected outputs.

The monthly contract applies **32 constraints per month**: 26 to the accepted dataset and 6 to the rejected dataset. Across 12 months this produced **384 constraint applications**.

## 4. Full-year Deequ execution evidence

The successful annual batch is:

`20261223_192400_834_localjar_full_year`

| Evidence | Project path |
|---|---|
| Annual runner | `scripts/spark/quality/deequ/run_full_year_quality_contracts.py` |
| Monthly contract implementation | `scripts/spark/quality/deequ/run_monthly_quality_contract.py` |
| Annual JSON summary | `reports/spark/deequ/deequ_full_year_2024_20261223_192400_834_localjar_full_year.json` |
| Annual CSV summary | `reports/spark/deequ/deequ_full_year_2024_20261223_192400_834_localjar_full_year.csv` |
| Standard output log | `reports/spark/deequ/execution_logs/deequ_full_year_stdout_20261223_192400_834_localjar_full_year.log` |
| Standard error log | `reports/spark/deequ/execution_logs/deequ_full_year_stderr_20261223_192400_834_localjar_full_year.log` |

### 4.1 Monthly source row counts

| Month | Input rows |
|---|---:|
| 2024-01 | 2,964,624 |
| 2024-02 | 3,007,526 |
| 2024-03 | 3,582,628 |
| 2024-04 | 3,514,289 |
| 2024-05 | 3,723,833 |
| 2024-06 | 3,539,193 |
| 2024-07 | 3,076,903 |
| 2024-08 | 2,979,183 |
| 2024-09 | 3,633,030 |
| 2024-10 | 3,833,771 |
| 2024-11 | 3,646,369 |
| 2024-12 | 3,668,371 |
| **Annual total** | **41,169,720** |

### 4.2 Verified annual outcome

| Assertion | Observed result |
|---|---:|
| Monthly reports completed | 12 / 12 |
| Monthly report status | PASS for all 12 months |
| Constraints per month | 32 |
| Total constraint applications | 384 |
| Failed constraints | 0 |
| Accepted rows | 41,155,980 |
| Rejected rows | 13,740 |
| Reconciled annual rows | 41,169,720 |
| Annual reconciliation | `true` |
| Deequ dependency mode | `local_jar` |
| Production data modified | `false` |

The summary records that the Spark session stopped successfully. The standard-error log nevertheless contains Windows temporary-file/JAR cleanup stack traces during shutdown. This is recorded as a runtime cleanup limitation, not as a failed quality constraint or failed monthly report. No claim is made here that a separate process-tree cleanup assertion passed.

### 4.3 Deequ dependency provenance

The successful run used:

`D:\NYC_Mobility_Deequ_Cluster\ivy-cache\jars\com.amazon.deequ_deequ-2.0.18-spark-4.1.jar`

SHA-256:

`933457255aa30fbaca4baa4b2695067464d894293ef569a78e50039c0893735e`

The annual runner's recorded SHA-256 after the local-JAR change is:

`a07b2fd62ad0f526e8c3660f40d2cbb5b6ff3a36e3238829027ef21900df47ae`

The contract implementation's recorded SHA-256 after the rejected-reason allowlist update is:

`e1354cb84000db2b446a569ea31f23429caadf9193132b1fb401a9fe667db98e`

The runner's `run_month()` implementation was checked for AST parity against the preserved prior runner, and syntax / backup-integrity checks passed before the annual run.

## 5. Rejected-record contract semantics

The ETL can emit the following eight rejection categories. The Deequ rejected-data allowed-value check was updated to include all eight, rather than only categories observed in the first validation sample:

1. `MISSING_PICKUP_DATETIME`
2. `MISSING_DROPOFF_DATETIME`
3. `INVALID_TIME_ORDER`
4. `DURATION_OVER_24_HOURS`
5. `MISSING_TRIP_DISTANCE`
6. `NEGATIVE_TRIP_DISTANCE`
7. `INVALID_PICKUP_LOCATION`
8. `INVALID_DROPOFF_LOCATION`

The 2024 Silver rejection inventory contains:

| Rejection reason | Rows |
|---|---:|
| `INVALID_TIME_ORDER` | 13,510 |
| `DURATION_OVER_24_HOURS` | 230 |
| Other six configured categories | 0 |
| **Total** | **13,740** |

A category being present in the allowed-value contract means the ETL recognizes it as a valid rejection reason; it does not mean that the category occurred in the 2024 data. Do not remove zero-count categories from the contract merely because they were not observed in this run.

## 6. Interpretation and limitations

- A Deequ PASS means the configured constraints passed for the supplied data and implementation. It does not prove that every conceivable anomaly is absent.
- The annual Deequ run is a local Windows `local[2]` execution, not a multi-node cluster benchmark or a production monitoring service.
- The cleanup messages in the standard-error log should remain visible in operational notes until a separate runtime cleanup investigation is justified.
- The dbt inventory has 34 definitions, but the cited 2026-12-22 `run_results.json` contains only three successful executions. Historical full-build evidence and later targeted rebuilds must be described separately.
- Source anomalies should be retained and documented unless a rule is semantically justified. In particular, do not infer fare validity solely from sign.
- Associations among taxi activity, 311 requests, and weather are not evidence of causality. Any analytical claim requires a separate research design and appropriate limitations.

## 7. Evidence handling and safe operation

- Treat the existing DuckDB and Spark production Silver directories as read-only during documentation close-out.
- Keep annual Deequ JSON/CSV summaries and execution logs under `reports/spark/deequ/` as the run evidence.
- Preserve the original contract and runner backups under `backups/spark_validation/`.
- Do not rerun the completed annual Deequ batch merely to regenerate documentation.
- Do not install Pandera, GX Core, Soda Core, or scikit-learn without a concrete requirement and an explicit scope decision.

## 8. Workstream status

| Work item | Status | Evidence / note |
|---|---|---|
| Existing dbt test inventory | Recorded | 34 definitions in the manifest; only 3 executions in the cited run-results artifact. |
| DuckDB annual Silver ETL | Completed | 41,155,980 accepted + 13,740 rejected. |
| Spark annual Silver reconciliation | Completed | 12/12 monthly parity and physical Parquet checks passed. |
| Deequ smoke test | Completed | Local-JAR smoke test passed. |
| Deequ annual quality contract | Completed | 12/12 monthly reports PASS; 384 applications; 0 failed constraints. |
| Pandera integration | Not adopted | No natural Pandas DataFrame boundary. |
| Great Expectations / Soda | Deferred | No independent requirement. |
| Documentation close-out | In progress | This README and the validation README are being aligned with execution evidence. |

The next project work should follow the broader roadmap rather than adding another validation framework by default: complete documentation close-out, proceed to the Gold data model and analytical work, then continue the planned warehouse comparison and Power BI layer when their prerequisites are ready.