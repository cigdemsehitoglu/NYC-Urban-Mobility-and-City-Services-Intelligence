# NYC Urban Mobility & City Services Intelligence

**An end-to-end data engineering, analytics, cloud warehousing, and business intelligence portfolio project built with NYC public data.**

The project integrates Yellow Taxi mobility, NYC 311 service requests, and NOAA weather observations. It demonstrates a complete analytical workflow—from source acquisition and data quality to cloud warehouses, statistical research, BI products, and an interactive Streamlit application.

> **Project evidence date:** 25 December 2026  
> **Integrated analytical scope:** Q2 2024 (1 April–30 June 2024; 91 days)  
> **Annual mobility scope:** 2024 Yellow Taxi data

---

## Project highlights

- **Annual data engineering:** incremental DuckDB/PyArrow ETL, accepted/rejected records, manifests, checksums, and recovery tests.
- **Independent validation:** Apache Spark annual processing, 12/12 monthly parity checks against DuckDB outputs, and Deequ validation across 384 constraints.
- **Analytical modeling:** dbt Core with 14 models across staging, intermediate, and mart layers.
- **Cloud warehouses:** Snowflake implementation and a comparative BigQuery Sandbox implementation.
- **Research:** R/Python EDA, statistical analysis, time-series evaluation, and a clearly labeled A/B simulation study.
- **Business intelligence:** published Looker Studio and Tableau Public dashboards, plus a portable local Metabase package.
- **Interactive portfolio:** a 17-page Streamlit application with engineering, analytics, business case studies, Q&A, visual evidence, presentations, and interview content.

## Explore the project

| Deliverable | Status | Link |
|---|---|---|
| Looker Studio dashboard | Published | [Open report](https://datastudio.google.com/s/udTVowoxys8) |
| Tableau Public dashboard | Published | [Open workbook](https://public.tableau.com/views/NYC_Urban_Mobility_2024_twbx/02-TripEconomicsPaymentIntelligence?:language=en-US&:sid=&:redirect=auth&:display_count=n&:origin=viz_share_link) |
| Metabase | Local package; not a hosted service | `data/exports/visualization/metabase/` |
| Streamlit application | Built and locally validated; Community Cloud deployment-ready | `streamlit_app/app.py` |
| Detailed technical documentation | Available in the companion document | [`README_DETAILED.md`](README_DETAILED.md) |

The Streamlit Community Cloud URL will be added here after the app is deployed successfully and its public URL has been verified.

---

## Data scope

The project keeps two data scopes separate:

**Annual TLC 2024 engineering**

Twelve monthly Yellow Taxi source files are processed through the annual Bronze/Silver workflow and annual Gold outputs.

**Integrated Q2 2024 city intelligence**

TLC Yellow Taxi, NYC 311, NOAA station `GHCND:USW00094728`, and Taxi Zone Lookup are aligned to the 91-day Q2 period.

Annual TLC record counts are not Q2 integrated Gold counts.

## Architecture

```text
Public Sources
  TLC | NYC 311 | NOAA | Taxi Zone Lookup
                 |
                 v
          Source Acquisition
                 |
                 v
       Bronze -> Silver -> Gold
                 |
       +---------+----------+
       |                    |
       v                    v
 DuckDB / PyArrow       Spark / Deequ
 Incremental ETL        Independent validation
       |                    |
       +---------+----------+
                 |
                 v
              dbt Core
      Sources / Staging / Intermediate / Marts
                 |
       +---------+----------+
       |                    |
       v                    v
 Cloud Warehouses      R / Python Research
 Snowflake / BigQuery  EDA / Statistics / Time Series
       |
       v
 BI Products and Streamlit
 Looker Studio / Tableau / Metabase / Streamlit
```

## Key implementation evidence

| Area | Recorded evidence |
|---|---|
| Annual TLC ETL | 41,169,720 input; 41,155,980 accepted; 13,740 rejected |
| Spark regression | 70/70 checks passed |
| Spark vs DuckDB parity | 12/12 monthly partitions passed |
| Deequ | 384 constraints across 12 monthly partitions; 0 failures |
| Annual Gold | 366 days and 8,784 hourly cells |
| Q2 Gold | 7 datasets and 22,285 combined table rows |
| dbt | 7 sources and 14 models |
| BigQuery latest test-only validation | 35/35 tests passed; 0 stored failures |
| Snowflake Landing reconciliation | 7/7 tables; 22,285 expected and loaded rows |
| BI export integrity | 3 manifests; 49/49 output hashes and sizes matched |
| Metabase SQLite | Integrity check `ok`; 16 tables |
| Streamlit | 17/17 page renders; 17/17 local routes returned HTTP 200 |

These are run-specific results, not guarantees about future source updates or runtime environments. The latest BigQuery test-only validation did not run `dbt run` or `dbt build`.

## Streamlit application

The application contains 17 pages:

1. Overview
2. Questions
3. Data Sources
4. Annual Mobility
5. City Services
6. Environment
7. Statistical Research
8. Data Engineering
9. Data Quality
10. Cloud Delivery
11. Executive Portfolio Brief
12. Business Casebook
13. Questions & Answers
14. Visual Evidence Library
15. Dashboards & BI Products
16. Presentations & Documentation
17. Interview Studio

The business-facing section includes 10 case studies, a 155-question evidence catalogue, 38 visual assets, and six presentation files (three PowerPoint files and three PDF versions). The Interview Studio contains 15 role-focused questions and answers.

### Run locally

Python 3.12 is recommended. From the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r streamlit_app/requirements.txt
streamlit run streamlit_app/app.py
```

The Cloud entrypoint is `streamlit_app/app.py`; app dependencies are pinned in `streamlit_app/requirements.txt`.

### Streamlit Community Cloud configuration

| Setting | Value |
|---|---|
| Repository | `cigdemsehitoglu/NYC-Urban-Mobility-and-City-Services-Intelligence` |
| Branch | `main` |
| App file path | `streamlit_app/app.py` |
| Python | 3.12 |
| Requirements file | `streamlit_app/requirements.txt` |

The public application link should be added only after a successful Community Cloud deployment.

---

## Technology stack

| Domain | Technologies |
|---|---|
| Data engineering | Python, DuckDB, PyArrow, Parquet, Apache Spark |
| Data quality | Pandera, Deequ, dbt tests, SQL, SHA-256 reconciliation |
| Transformation | dbt Core, SQL |
| Cloud warehousing | Snowflake, BigQuery Sandbox |
| Analytics | R, Python, statistical methods, time-series evaluation |
| BI and presentation | Looker Studio, Tableau Public, Metabase, Streamlit, Plotly |
| Orchestration and CI design | Airflow DAGs, GitHub Actions, Docker, Kubernetes, Kustomize |

## Important implementation boundaries

The project is complete within its documented engineering, analytical, and BI scope. The following distinctions remain explicit:

- Streamlit is locally validated and prepared for Community Cloud; a public Cloud URL is pending successful deployment.
- Looker Studio and Tableau Public are published. Metabase is a portable local package, not a hosted service.
- Airflow DAGs are defined and statically validated; an operational scheduler is not claimed.
- Dockerfiles and Kubernetes manifests passed local validation; image builds and live cluster execution are not claimed.
- GitHub Actions workflow contracts passed local checks; a successful remote workflow run is not claimed.
- The object-storage contract has a local test adapter; no production cloud object-storage backend is claimed.
- The A/B workstream is a simulation/design-validation study, not a real-world randomized intervention.
- Observational associations are not described as causal effects.
- Snowflake/BigQuery mart row-count parity is not full row-value parity.

## Repository guide

| Path | Contents |
|---|---|
| `analytics/` | Visualization preparation and experiment work |
| `data/gold/` | Reviewed annual and Q2 analytical datasets |
| `data/exports/visualization/` | BI export packages and portable manifests |
| `dbt/` | Models, tests, macros, and documentation |
| `docs/` | Architecture, methodology, data, validation, and application documentation |
| `documentation/` | Jira and Confluence documentation/import packs |
| [Kubernetes guide](kubernetes/README.md) and `docker/` | Container and Kubernetes implementation materials |
| `R/` and `reports/` | Statistical analysis and versioned evidence |
| `scripts/` and `src/` | Reproducible pipelines and reusable code |
| `streamlit_app/` | Streamlit application entrypoint, pages, and assets |

For the full architecture, implementation inventory, validation detail, cloud work, BI package description, and limitations, see **[`README_DETAILED.md`](README_DETAILED.md)**.

## Data and security notes

Only reviewed, allowlisted analytical outputs belong in the public repository. Credentials, private keys, local dbt profiles, Streamlit secrets, virtual environments, local databases, temporary backups, and unreviewed raw data must remain excluded.

The analytical outputs retain source and geographic limitations. In particular, special geographic labels such as `EWR`, outside-NYC, `N/A`, and `Unknown` are not silently reassigned to NYC boroughs; weather represents one NOAA station; and 311 request creation and closure are treated as separate events.

---

**Built as an evidence-based Data Engineering portfolio project, with end-to-end analytical and business-facing deliverables.**

## Kubernetes architecture

Kubernetes defines the declarative execution and resource-governance contract for containerized ETL workloads. See [Why Kubernetes is used](kubernetes/WHY_KUBERNETES.md).

<!-- ENGINEERING_RESEARCH_WORKSTREAMS_START -->

## Engineering and Research Workstreams

The project is organized into distinct engineering, analytical, statistical, and business-intelligence workstreams. Each stage has a defined responsibility and supporting source code, documentation, or validation evidence.

### 1. Data Acquisition and ETL

Public NYC mobility, municipal-service, weather, and geographic reference data are acquired and processed through a layered data workflow.

The engineering scope includes Bronze source preservation, Silver standardization and validation, and Gold analytical data products. Annual 2024 Yellow Taxi processing is maintained separately from the integrated Q2 2024 mobility, 311, and weather study.

The annual Spark Silver pipeline records 41,155,980 accepted rows and 13,740 rejected rows. Monthly Spark-to-DuckDB Parquet parity was validated for 12/12 months, and the annual Deequ quality run recorded 384 constraints with zero failures.

**Technical resources:** [ETL technical guide](docs/etl/README.md); [ETL source code](scripts/etl/); [Spark pipeline source](scripts/spark/).

### 2. Exploratory Data Analysis (EDA)

EDA is used to understand distributions, missingness, temporal variation, geographic patterns, and relationships across Yellow Taxi trips, NYC 311 service requests, weather observations, and taxi zones.

It provides the analytical foundation for subsequent statistical testing and time-series work. Exploratory findings are distinguished from inferential conclusions and causal claims.

**Technical resources:** [EDA technical guide](docs/eda/README.md); [R project guide](R/README.md).

### 3. Statistical Analysis and Hypothesis Testing

The statistical workstream evaluates distributions, weekday and weekend differences, uncertainty, group comparisons, and regression-based relationships.

The analysis includes distribution diagnostics, bootstrap-based uncertainty estimation, hypothesis tests, and regression diagnostics using heteroskedasticity and autocorrelation-consistent methods where appropriate.

A/B simulation and statistical validation are documented separately. Simulation results are not presented as evidence of a real-world intervention or causal impact.

**Evidence and methodology:** [Core R analytics outputs](reports/r_analytics/2024/20261223T175147064Z/); [Advanced R analytics outputs](reports/r_analytics/advanced/2024/20261223T180224389Z/); [A/B statistical validation closeout](documentation/confluence/pages/AB_Testing_Statistical_Validation_Closeout.md).

### 4. Time-Series Analysis and Forecasting

Time-series analysis examines daily and weekly mobility patterns, trend and seasonal structure, autocorrelation, and forecasting performance.

The work includes STL decomposition, ACF and PACF diagnostics, dynamic regression comparisons, and rolling-origin evaluation. Model assessment uses out-of-sample errors rather than treating in-sample fit as proof of predictive performance.

The recorded rolling-origin comparison identifies the Weekday_ARIMA_Errors specification with an MAE of approximately 8,995.199 trips.

**Analysis outputs:** [Core R analytics outputs](reports/r_analytics/2024/20261223T175147064Z/); [Advanced R analytics outputs](reports/r_analytics/advanced/2024/20261223T180224389Z/).

### 5. Advanced R Analytics

R analytics are organized into core and advanced analytical workstreams, with a recorded inventory of 39 analysis outputs: 16 core and 23 advanced.

The outputs include temporal profiles, distribution plots, STL decomposition, autocorrelation diagnostics, regression residual analysis, zone concentration and monthly HHI, payment composition, and diagnostic summaries.

**Technical resources:** [R project guide](R/README.md); [Core R analytics outputs](reports/r_analytics/2024/20261223T175147064Z/); [Advanced R analytics outputs](reports/r_analytics/advanced/2024/20261223T180224389Z/).

### 6. Object Storage Abstraction and Contract Testing

A provider-neutral object-storage interface is implemented with a local contract-test adapter. The abstraction covers metadata lookup, reads and writes, conditional writes, upload and download, listing, generation and checksum metadata, create-only operations, generation-matched writes, immutable content blobs, atomic metadata pointers, path-key validation, local locking, and interrupted-publication recovery.

The recorded local object-storage contract suite passed 12/12 tests.

This is a local contract implementation. It is not represented as a production AWS S3, Google Cloud Storage, or other cloud-bucket deployment.

**Source and tests:** [Storage contracts](scripts/storage/contracts.py); [Local object-store implementation](scripts/storage/local_object_store.py); [Object-storage contract tests](scripts/storage/test_local_object_store.py).

### 7. Cloud Data Warehousing — BigQuery and Snowflake

The project maintains separate BigQuery and Snowflake warehouse workstreams. Both use dbt-based SQL modeling and warehouse-specific validation evidence.

**BigQuery:** The ingestion manifest records seven loaded tables and 22,285 rows, with expected and loaded row counts matching. The recorded dbt execution includes three successful mart models and three associated successful tests. A separate archived test-only validation passed 35/35 tests. The project manifest defines 14 models and seven sources; this does not imply that all 14 models were executed in the same run.

**Snowflake:** The project includes a separate warehouse environment, Landing ingestion, dbt transformations, and warehouse validation materials. Snowflake evidence is maintained independently from BigQuery evidence.

Warehouse test-only runs, successful model executions, ingestion records, and dry-run checks are reported as distinct evidence types.

**Technical resources:** [BigQuery ingestion manifest](reports/cloud_warehouse/bigquery/bigquery_ingestion_manifest.csv); [BigQuery validation summary](reports/warehouse_validation/bigquery/20261223T183736Z/bigquery_validation_summary.json); [Snowflake technical guide](docs/cloud_warehouse/snowflake/README.md).

### 8. Workflow Orchestration — Airflow

The repository contains two Airflow DAG definitions:

- [City intelligence dbt DAG](orchestration/airflow/dags/nyc_city_intelligence_dbt.py)
- [TLC incremental pipeline DAG](orchestration/airflow/dags/nyc_tlc_incremental_pipeline.py)

They represent the dbt city-intelligence workflow and the incremental TLC pipeline workflow. Static DAG validation and orchestration contract checks are maintained alongside the DAG source.

The presence and validation of DAG definitions are not presented as proof of a live Airflow scheduler execution.

### 9. Containerization and Kubernetes

Docker provides container packaging, while Kubernetes defines declarative workload execution, configuration, isolation, and resource governance. The repository includes batch Jobs, a reusable Kustomize base and kind-CI overlay, namespace configuration, ResourceQuota, LimitRange, ServiceAccount, ConfigMap, admission test manifests, and validation tooling.

Recorded local validation evidence includes:

| Validation area | Result |
|---|---:|
| Kubernetes manifests | 32/32 |
| Docker configuration | 19/19 |
| Cross-file integration | 13/13 |
| ETL Dockerfile | 21/21 |
| ETL Kubernetes contract | 56/56 |
| Resource governance contract | 56/56 |
| Pod Security contract | 17/17 |
| Image supply-chain contract | 24/24 |
| Kubernetes CI contract | 62/62 |
| Kustomize render | PASS |
| ETL recovery | 6/6 |

These are local static, structural, contract, and rendering checks. They do not establish a successful production deployment, live kind-cluster Job execution, live API admission test, Docker image publication, actual Trivy image scan, or successful remote GitHub-hosted workflow run.

**Technical resources:** [Kubernetes guide](kubernetes/README.md); [Why Kubernetes is used](kubernetes/WHY_KUBERNETES.md); [Kubernetes validation suite](kubernetes/validation/).

### 10. Business Intelligence and Streamlit

The business-intelligence workstream turns validated analytical products into business-facing visualizations, reports, and interactive project exploration.

The repository includes a Streamlit application and visual deliverables for Looker Studio, Tableau, and Metabase. These outputs support executive summaries, mobility and city-service analysis, data-quality communication, research exploration, and interview-oriented project presentation.

The presence of application source and visualization exports is distinguished from an externally published or production-hosted application.

**Technical resources:** [Streamlit documentation](docs/streamlit/README.md); [Looker Studio pack](analytics/visualization/lookerstudio/); [Tableau pack](analytics/visualization/tableau/); [Metabase pack](analytics/visualization/metabase/).

---

For the complete technical architecture, detailed implementation notes, and supporting project evidence, see [README_DETAILED.md](README_DETAILED.md).

<!-- ENGINEERING_RESEARCH_WORKSTREAMS_END -->
