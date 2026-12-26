# Streamlit Application — Project Evidence and Implementation Status

**Status snapshot:** 26 December 2026
**Rule:** Distinguish implemented code, completed validation, external publication, and live runtime execution. Never infer operational status from a file or configuration alone.

## 1. Application delivery

| Component | Status | Evidence / note |
|---|---|---|
| Public Streamlit application | Cloud-configured; current deployed revision/runtime verification pending | Cloud logs dated 26 December 2026 confirm the `main` branch, root `streamlit_app.py` entrypoint, and root `requirements.txt` dependency source. The log excerpt does not establish final application health or parity with the current local working tree. |
| Main application entry point | Implemented | `streamlit_app.py` is the root Streamlit application entry point. |
| Application pages | Implemented / locally validated | 7 primary navigation pages and 12 secondary/portfolio pages (19 registered page declarations); 19/19 page modules rendered without AppTest exceptions. |
| Compatibility wrapper | Present | `streamlit_app/app.py` delegates to the root entry point; it is not a second application implementation. |
| Dependency manifests | Cloud installation path verified | Cloud logs confirm repository-root `requirements.txt`. The custom `requirements-streamlit.txt` is not selected automatically; `streamlit_app/requirements.txt` applies to the nested wrapper entrypoint. Root manifest pins Streamlit 1.69.0 and DuckDB 2.0.1. |

## 2. Data and engineering foundation

| Workstream | Status to represent | Evidence note |
|---|---|---|
| Annual 2024 TLC Bronze inventory | Implemented / validated | 12 monthly files and source manifest are documented |
| Annual TLC Silver incremental ETL | Implemented / validated | DuckDB and PyArrow active; 41,169,720 input; 41,155,980 accepted; 13,740 rejected in recorded snapshot |
| ETL failure/recovery | Implemented / validated | Six recovery scenarios passed in recorded test evidence |
| ETL runtime overrides | Implemented / validated | Runtime override integration passed in recorded test evidence |
| Parquet integrity | Implemented / validated | 24/24 outputs passed in recorded monitoring snapshot |
| Pipeline monitoring | Implemented / validated | Manifest/run-log-based report generation documented |
| Local object-store contract | Implemented / tested | 12/12 contract tests; local adapter only, no cloud backend |
| Q2 2024 Gold layer | Implemented locally | Seven datasets, 22,285 rows in recorded inventory |
| DuckDB/dbt local transformation | Implemented / validated | 14 models and recorded test/build evidence; show exact run artifact |
| Deequ annual quality contracts | Implemented and validated | Annual validation covered 12/12 months and 384 constraints, with zero failed constraints in the recorded completed run. |
| Great Expectations | Not evidenced as implemented | Keep planned unless current repository contains executed suites and validation results |
| Soda | Not evidenced as implemented | Keep planned unless current repository contains executed scans and results |
| Pandera | Not evidenced as implemented | Keep planned unless current repository contains executable schema contracts and test results |

## 3. Statistical and analytical work

| Workstream | Status to represent | Evidence note |
|---|---|---|
| R/Python EDA | Implemented | Exact outputs must be sourced from versioned scripts/reports |
| R statistical analysis | Implemented as a project phase | Do not claim all candidate tests were run; enumerate executed reports only |
| R time-series analysis | Implemented / evaluated | Display exact model metrics from saved reports, not from architecture prose |
| scikit-learn predictive modeling | Planned | No completed predictive task is evidenced in the current detailed README |
| Randomized A/B test | Conditional / not evidenced | Historical public data does not contain randomized assignment by itself |
| Quasi-experimental analysis | Conditional | Requires a real intervention, comparison group, and diagnostics |
| EPA AQI/pollutant integration | Planned / not evidenced | Do not show EPA-based findings until data provenance and validation exist |

## 4. Cloud data platforms

| Workstream | Status to represent | Evidence note |
|---|---|---|
| Snowflake Gold ingestion | Implemented / validated | Seven tables; 22,285 rows; SHA-256 round-trip 7/7; reconciliation 7/7 and zero row-count delta |
| Snowflake dbt | Implemented / validated | Fourteen models; the latest recorded validation passed 48/48 tests. |
| Snowflake advanced labs | Implemented to documented scope | CDC, Dynamic Tables, Time Travel/recovery, governance, monitoring evidence; some scheduled objects were suspended after tests |
| BigQuery Sandbox | Implemented to limited comparison scope | Seven Landing tables and 14 dbt models; the latest recorded test-only validation passed 35/35 tests, with no dbt run/build or warehouse writes in that validation. |
| Snowflake–BigQuery parity | Partial | Three mart row counts matched; complete column/type/null/key/row-value parity remains outstanding |

## 5. Orchestration, containers, CI, and repository

| Workstream | Status to represent | Evidence note |
|---|---|---|
| Airflow DAG definitions | Prepared / statically validated | Two DAGs and local preflight documented; Airflow scheduler/TaskInstance execution not evidenced |
| Dockerfiles | Prepared / statically validated | Actual Docker image builds and runs remain pending in the detailed README |
| Kubernetes/kind | Manifests and contracts validated locally | Live kind cluster/API-server and Job execution remain pending |
| GitHub Actions | Workflow prepared; local contracts validated | GitHub-hosted workflow execution not evidenced in the detailed README |
| Cloud object storage | Not implemented as a provider backend | Local contract/adapter tests do not establish cloud storage integration |
| Git publication | Historical synchronization record | A previous verification record states that both main branches referenced commit 4dcb7b3d085fca8064f124ebe1933ccafa8e2ef1 on 26 December 2026. This records the historical check only; it does not establish that the current uncommitted working tree is synchronized. Local uncommitted changes are present. |

## 6. Business intelligence and reporting

| Workstream | Status to represent | Evidence note |
|---|---|---|
| Looker Studio | Report and export package prepared | Seven report pages and a 16-file export package are recorded. Verify live report URLs, access, and KPI definitions before claiming public publication. |
| Tableau Public | Workbook and export package prepared | Two dashboards, eight worksheets, and a 16-file export package are recorded. Verify public URLs before claiming external publication. |
| Metabase | Local export package validated | Seventeen files were exported and the SQLite integrity check passed in the 24 December snapshot. This does not imply public deployment. |
| Power BI | Not in the current roadmap | Power BI is not an active final-phase deliverable in the current visualization direction. |
| Streamlit | Implemented; local regression validated; Cloud revision pending | 19/19 registered page modules rendered locally; the selected AppTest regression suite passed 25/25 checks. Cloud entrypoint and dependency source are confirmed, but the deployed revision and final runtime remain unverified. |

## 7. Data quality findings and open investigations

### 7.1 Annual accepted records and out-of-year exceptions

- Annual Silver accepted records: 41,155,980.
- Annual Gold in-year analysis population: 41,155,924.
- Out-of-year accepted exceptions: 56.
- Current status: `RECONCILED_SCOPE_EXCEPTION`.
- The 56 accepted records are retained as a separate out-of-year exception population and excluded from the 2024 in-year Gold analytical population. This is a scope exception, not an unexplained missing-row discrepancy.

### 7.2 Negative average fare source anomaly

The detailed Snowflake evidence describes 17 negative `AVG_FARE` values already present in the Bronze zone-level source aggregate. The values were preserved for source review and should not be attributed to a downstream transformation unless a new comparison proves otherwise.

### 7.3 Zone-level amount-per-mile outliers

The supplied annual zone-day aggregation reports Zone 1/EWR at $117.22 per mile, compared with low-volume Zone 5 (7 trips) and Zone 204 (18 trips). Show this as an investigation, explain the numerator/denominator, and avoid profitability language. Validate unique zone/date grain before using group row counts as active days.

## 8. Required evidence refresh before the next application release

Refresh the following from the actual project directory:

- All README and domain documentation files.
- ETL manifest, run log, and latest monitoring report.
- Annual Deequ monthly reports and summary.
- Gold Parquet schemas and row counts.
- dbt `run_results.json`, `manifest.json`, and test outputs by target.
- Snowflake evidence register and BigQuery evidence register.
- R scripts, reports, and session/package metadata.
- Airflow, Docker, Kubernetes, and GitHub Actions validators.
- Looker Studio report URLs or screenshots and Tableau workbook export/backup.
- Current Git status, latest commit, and remote configuration.

Never infer an operational status solely from the presence of a file. Match source code/configuration to a specific execution artifact.
