# Streamlit Application — Project Evidence and Implementation Status

**Status snapshot:** 24 December 2026  
**Rule:** Status labels must be refreshed from the current local repository before each release. The detailed architecture README available during planning contains an evidence date of 22 December 2026 and does not include all later work.

## 1. Application itself

| Component | Status | Evidence / note |
|---|---|---|
| Streamlit installed in project `.venv` | Not installed at inspection | `pip show streamlit` returned package not found |
| Streamlit app source (`app/` or `apps/`) | Not found at inspection | PowerShell inventory returned no app files |
| Streamlit documentation | Not found at inspection | No Streamlit-named docs were found |
| Application implementation | Planned | This documentation pack is a design baseline, not an app implementation |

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
| Deequ annual quality contracts | Subsequently completed according to 23 Dec project work | Read current monthly JSON/CSV reports and runner scripts to publish exact counts and run IDs |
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
| Snowflake dbt | Implemented / validated | Fourteen models and 34 tests in recorded complete build |
| Snowflake advanced labs | Implemented to documented scope | CDC, Dynamic Tables, Time Travel/recovery, governance, monitoring evidence; some scheduled objects were suspended after tests |
| BigQuery Sandbox | Implemented to limited comparison scope | Seven Landing tables, 14 dbt models; historical 34-test deployment evidence; later 23 Dec test-only run 35/35 PASS, with no dbt run/build or warehouse writes in that latest run |
| Snowflake–BigQuery parity | Partial | Three mart row counts matched; complete column/type/null/key/row-value parity remains outstanding |

## 5. Orchestration, containers, CI, and repository

| Workstream | Status to represent | Evidence note |
|---|---|---|
| Airflow DAG definitions | Prepared / statically validated | Two DAGs and local preflight documented; Airflow scheduler/TaskInstance execution not evidenced |
| Dockerfiles | Prepared / statically validated | Actual Docker image builds and runs remain pending in the detailed README |
| Kubernetes/kind | Manifests and contracts validated locally | Live kind cluster/API-server and Job execution remain pending |
| GitHub Actions | Workflow prepared; local contracts validated | GitHub-hosted workflow execution not evidenced in the detailed README |
| Cloud object storage | Not implemented as a provider backend | Local contract/adapter tests do not establish cloud storage integration |
| Git | Local repository initialized | Commit and remote publication were pending in the detailed README; refresh `git status` and remotes before publishing |

## 6. Business intelligence and reporting

| Workstream | Status to represent | Evidence note |
|---|---|---|
| Looker Studio | Completed report set per 23–24 Dec project work | Seven pages were completed; verify report URLs/screenshots/backup and current KPI definitions before listing exact metrics |
| Tableau Public | Completed report set per 23–24 Dec project work | Two dashboards and eight worksheets were completed; confirm `.twbx` backup and publication URLs if linking |
| Power BI | Planned final phase | Do not label complete until semantic model, DAX, visuals, refresh, and validation have been executed |
| Streamlit | Planned | This pack defines its documentation and design baseline only |

## 7. Open investigations that must appear in the app

### 7.1 Annual accepted versus zone-day aggregate difference

- Annual Silver accepted records: 41,155,980.
- Previously reported zone-day trip total: 41,155,924.
- Difference: 56.
- Current status: `UNDER_INVESTIGATION`.
- Do not assign a cause until the exact source run, filters, date scope, null/special-zone coverage, and grouping keys are reconciled.

### 7.2 Negative average fare source anomaly

The detailed Snowflake evidence describes 17 negative `AVG_FARE` values already present in the Bronze zone-level source aggregate. The values were preserved for source review and should not be attributed to a downstream transformation unless a new comparison proves otherwise.

### 7.3 Zone-level amount-per-mile outliers

The supplied annual zone-day aggregation reports Zone 1/EWR at $117.22 per mile, compared with low-volume Zone 5 (7 trips) and Zone 204 (18 trips). Show this as an investigation, explain the numerator/denominator, and avoid profitability language. Validate unique zone/date grain before using group row counts as active days.

## 8. Required local evidence refresh before app release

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
