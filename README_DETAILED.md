# NYC Urban Mobility & City Services Intelligence

<!-- NYC_PROJECT_ACTION_BUTTONS_START -->
<p align="center">
  <a href="https://nyc-urban-mobility-and-city-services-intelligence.streamlit.app/" target="_blank" rel="noopener noreferrer">
    <img src="https://img.shields.io/badge/OPEN-LIVE_STREAMLIT_APP-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white" alt="Open Live Streamlit App" />
  </a>
  &nbsp;
  <a href="https://nyc-urban-mobility-and-city-services-intelligence.streamlit.app/business-interview-studio" target="_blank" rel="noopener noreferrer">
    <img src="https://img.shields.io/badge/OPEN-BUSINESS_INTERVIEW_STUDIO-173B65?style=for-the-badge&logo=streamlit&logoColor=white" alt="Open Business Interview Studio" />
  </a>
</p>
<!-- NYC_PROJECT_ACTION_BUTTONS_END -->

## Detailed Technical Architecture, Engineering Methodology, Implementation Evidence & Delivery Guide

*A completed end-to-end urban data engineering, analytical research, cloud warehousing, business intelligence, and interactive portfolio project.*

> **Document status:** Portfolio release edition  
> **Evidence cut-off:** 25 December 2026  
> **Primary repository:** [NYC Urban Mobility & City Services Intelligence](https://github.com/cigdemsehitoglu/NYC-Urban-Mobility-and-City-Services-Intelligence)  
> **Primary application framework:** Streamlit  
> **Analytical period:** Q2 2024 (1 April–30 June 2024)  
> **Annual mobility processing period:** January–December 2024

---

## Document and implementation status convention

This document describes the project as a completed portfolio deliverable within its explicitly defined scope. It distinguishes completed engineering and analytical work from external runtime deployments that have not been executed.

- **Implemented and validated** means working code, data, or platform objects exist and the described validation evidence was recorded.
- **Published** means a public dashboard or project artifact has an externally accessible destination.
- **Locally validated** means execution or testing took place in the local project environment. It does not imply a remote cloud run.
- **Deployment-ready** means configuration, dependencies, entrypoint, and local validation are prepared for deployment. It does not mean a public deployment URL already exists.
- **Prepared / statically validated** means definitions and contracts passed local validation but were not run in the target orchestrator or service.
- **Conditional / intentionally out of scope** means a technology or analytical method was not forced into the project because the evidence, workload, or research design did not justify it.

The repository is the source of truth for implementation files and versioned evidence. Counts, performance measurements, data checks, and cloud usage values are snapshots from named processing or validation runs.

---

# 1. Executive Summary

NYC Urban Mobility & City Services Intelligence is an end-to-end data engineering and urban analytics project built around public New York City mobility, municipal service, and environmental datasets. It demonstrates how multiple sources can be acquired, profiled, transformed, validated, modeled, analyzed, delivered to cloud analytical platforms, and exposed through business intelligence products and an interactive application.

The project combines two related but separate analytical scopes:

1. **Annual Yellow Taxi engineering:** twelve monthly TLC Yellow Taxi source files covering the 2024 calendar year, processed through source inventory, Bronze/Silver engineering, incremental execution, independent Spark validation, and annual Gold analytics.
2. **Integrated Q2 city intelligence:** TLC Yellow Taxi, NYC 311 service requests, NOAA weather observations, and taxi-zone reference data aligned to the inclusive 91-day period from 1 April through 30 June 2024.

These scopes are not interchangeable. Annual TLC input and Silver counts must not be presented as Q2 integrated Gold counts.

## 1.1 Completed project capabilities

The delivered project includes:

- Public-source acquisition and provenance management.
- Bronze, Silver, and Gold data organization.
- DuckDB and PyArrow incremental ETL with accepted/rejected outputs.
- Independent Apache Spark processing and annual-scale parity validation.
- Deequ data-quality constraints over the annual Spark outputs.
- Q2 integrated analytical Gold datasets for taxi activity, 311 service activity, weather, and geographic dimensions.
- dbt Core transformations across DuckDB, Snowflake, and BigQuery configurations.
- Data-quality checks, reconciliation, manifests, checksums, regression tests, and monitoring reports.
- R and Python exploratory data analysis, statistical research, and time-series analysis.
- An explicitly labeled A/B simulation and design-validation workstream rather than an unsupported claim of a real-world randomized field experiment.
- Snowflake cloud warehouse implementation with ingestion, dbt models, CDC, Dynamic Tables, Time Travel, cost controls, and governance demonstrations.
- BigQuery Sandbox implementation and test validation.
- Published Looker Studio and Tableau Public dashboards.
- A local Metabase analytical package with an integrity-checked SQLite database and portable export manifests.
- A 19-page Streamlit application (7 primary navigation pages and 12 secondary/portfolio pages).
- Business-facing question and answer content, case studies, visual evidence, and presentation assets.
- Jira and Confluence documentation/import packs.
- Airflow DAG definitions, Dockerfiles, Kubernetes manifests, Kustomize configuration, security policies, and local CI contract validation.
- Publication-safety rules that exclude credentials, local profiles, private keys, archives, generated runtime artifacts, and superseded legacy reporting files from the public release.

## 1.2 Portfolio products

| Product | Delivery state | Destination |
|---|---|---|
| GitHub source repository | Public repository exists; current curated release changes still require reviewed publication | [GitHub repository](https://github.com/cigdemsehitoglu/NYC-Urban-Mobility-and-City-Services-Intelligence) |
| Streamlit application | Built and locally validated; Community Cloud entrypoint and app-specific dependencies prepared | `streamlit_app.py` |
| Looker Studio dashboard | Published | [Open Looker Studio report](https://datastudio.google.com/s/udTVowoxys8) |
| Tableau Public dashboard | Published | [Open Tableau Public workbook](https://public.tableau.com/views/NYC_Urban_Mobility_2024_twbx/02-TripEconomicsPaymentIntelligence?:language=en-US&:sid=&:redirect=auth&:display_count=n&:origin=viz_share_link) |
| Metabase analytical package | Exported, portable, SQLite integrity checked; not a hosted public service | `data/exports/visualization/metabase/` |
| Technical documentation | Versioned Markdown, validation reports, data dictionaries, architecture and runbooks | `docs/`, `documentation/`, and project root |
| Presentation package | Three PowerPoint files and three PDF versions | Streamlit presentation assets and documentation folders |

all 19 registered page modules have passed local render tests

## 1.3 Engineering philosophy

The project prioritizes reproducible outcomes over tool count. Each technology has a defined responsibility. Spark is used where independent large-scale processing and validation add value; DuckDB/PyArrow remain the primary local incremental ETL foundation. dbt owns relational transformation and model testing. R and Python support research and interpretation. Cloud warehouses demonstrate deployment and governance capabilities. BI products consume reviewed outputs rather than changing source data.

Observational records are not treated as randomized evidence. Weather and 311 associations are not represented as causal effects. `EWR`, outside-NYC, `N/A`, and `Unknown` geographic classifications are not silently folded into NYC borough measures.

---

# 2. Project Objectives and Delivered Outcomes

## 2.1 Data engineering

**Delivered outcome:** a traceable data workflow for source preparation, incremental processing, accepted/rejected segregation, reusable Parquet outputs, run manifests, and failure recovery.

Core engineering principles include:

- Preserve source provenance and source-level metadata.
- Separate annual TLC engineering from integrated Q2 analytical products.
- Use deterministic and version-aware output paths.
- Track source checksums and schema fingerprints.
- Make unchanged-source processing idempotent.
- Record failures and permit controlled reprocessing.
- Avoid silently overwriting prior versioned outputs.
- Validate outputs before promotion or downstream use.

## 2.2 Data-quality engineering

**Delivered outcome:** layered validation across Python, SQL, Parquet, dbt, Spark, and Deequ, with evidence stored alongside project outputs.

Controls cover:

- Schema and type validity.
- Completeness and null handling.
- Uniqueness and duplicate detection.
- Referential integrity.
- Geographic and temporal classification.
- Record balance and accepted/rejected reconciliation.
- Parquet integrity.
- SHA-256 integrity for published BI outputs.
- Cross-engine parity.
- Controlled failure and recovery behavior.

Pandera is used at appropriate Python DataFrame boundaries. Deequ is used for Spark-scale constraints. dbt tests remain responsible for model-level SQL assertions. Additional quality frameworks are not included merely to duplicate existing controls.

## 2.3 Analytical modeling

**Delivered outcome:** a documented dbt project with seven sources, seven staging models, four intermediate models, three marts, and 14 total models.

The same analytical model design is represented across local DuckDB, Snowflake, and BigQuery configurations, with platform-specific source mapping and schema routing.

## 2.4 Statistical and urban research

**Delivered outcome:** EDA, descriptive analysis, group comparisons, statistical tests, time-series research, and documented interpretation rules using R and Python.

The analysis addresses taxi demand, service-request activity, borough/zone differences, distance and fare distributions, weather observations, and temporal patterns.

## 2.5 Cloud data warehousing

**Delivered outcome:** Snowflake is the primary cloud warehouse implementation. BigQuery Sandbox provides a comparative warehouse implementation for the same Q2 analytical subject area.

The comparison emphasizes actual model, test, ingestion, and resource evidence. Matching mart row counts are not presented as complete value parity.

## 2.6 Predictive and experimental research

**Delivered outcome:** time-series model comparisons and an A/B simulation/design-validation package are available. The project does not claim a production prediction API or a real randomized city intervention.

The project uses a rolling-origin evaluation approach for time series and keeps simulated experimental evidence separate from observational data conclusions.

## 2.7 Business intelligence and communication

**Delivered outcome:** Looker Studio and Tableau Public dashboards, a Metabase local package, and an interactive Streamlit application. The application includes the engineering narrative and business-facing materials rather than only charts.

## 2.8 Project delivery and technical knowledge

**Delivered outcome:** Jira and Confluence documentation/import packs are included in the repository. The files provide structured project and knowledge-management material. An external Atlassian workspace should only be described as operational after its own import and access have been verified.

---

# 3. Business and Research Questions

## 3.1 Urban mobility

1. How does Yellow Taxi activity vary by date and hour?
2. Which pickup zones contribute the largest recorded activity?
3. How does demand differ between weekdays and weekends?
4. How do taxi activity patterns differ across borough and geographic classifications?
5. How do average trip distance and fare measures vary?
6. Which temporal patterns are stable enough to be useful for a leakage-safe forecasting task?
7. How do annual and quarterly mobility views differ in analytical purpose?

## 3.2 Municipal services

1. How does NYC 311 request volume vary by date and borough?
2. Which boroughs account for the highest recorded request volumes?
3. How do closed and open/unclosed request cohorts compare?
4. Which request categories dominate the selected source extract?
5. How does the distribution of service requests evolve during the Q2 study period?
6. How should creation date and closure date be represented as different events?
7. Which parts of the source data require special recovery, exclusion, or qualification notes?

## 3.3 Weather and cross-source analysis

1. How do temperature and precipitation vary during Q2 2024?
2. Do daily taxi activity and the selected weather-station observations show associations?
3. Do 311 request patterns vary alongside the observed weather series?
4. Are there recurring daily or weekly patterns across mobility and service activity?
5. How sensitive are results to a single-station weather source and a 91-day study window?

## 3.4 Statistical research

1. Which observed group differences are supported by statistical evidence?
2. What are the effect magnitudes and uncertainty intervals?
3. Do conclusions remain stable under alternative distributional assumptions?
4. What temporal trend, weekday pattern, or autocorrelation is present in the daily series?
5. Are there sufficient observations and defensible assumptions for a forecasting comparison?

## 3.5 Experimental and predictive research

1. Does the A/B simulation behave as expected under its configured null and alternative scenarios?
2. What does the simulation establish about test behavior, power, and false-positive risk?
3. Can daily activity be forecast from information available at the forecast origin?
4. Does an ARIMA-family model outperform simple baselines in the documented rolling-origin comparison?
5. Are the validation windows chronological and free from obvious future-information leakage?

## 3.6 Interpretation rule

The project separates:

- Descriptive statistics.
- Observed associations.
- Inferential statistical results.
- Predictive evaluation.
- Randomized experimental effects.
- Quasi-experimental estimates.

Correlation does not establish causality. Historical TLC, 311, and NOAA records do not contain randomized treatment assignment merely because multiple groups or dates can be compared.

---

# 4. Study Scope and Public Data Sources

## 4.1 Integrated Q2 2024 period

| Parameter | Definition |
|---|---|
| Start date | 2024-04-01 |
| End date | 2024-06-30 |
| End-date convention | Inclusive |
| Calendar days | 91 |
| Mobility source | NYC TLC Yellow Taxi |
| Municipal source | NYC Open Data 311 Service Requests |
| Weather source | NOAA NCEI |
| Weather station | `GHCND:USW00094728` |
| Geographic reference | TLC Taxi Zone Lookup |

All integrated Q2 products are scoped to the common date interval. Annual TLC processing is a separate twelve-month engineering workstream.

## 4.2 NYC Yellow Taxi

**Publisher:** New York City Taxi and Limousine Commission.

The source includes pickup and drop-off timestamps, pickup and drop-off location identifiers, trip distance, fare/payment-related measures, passenger attributes, and trip-level fields.

The annual 2024 source inventory contains twelve monthly Parquet source files. Annual raw/accepted/rejected record counts belong to the annual pipeline and must not be substituted for Q2 Gold table counts.

## 4.3 NYC 311 Service Requests

**Publisher:** NYC Open Data.

The 311 source supports analysis of request creation, borough, complaint/problem classifications, request volume, and service status/closure fields.

The project preserves the difference between a request's creation event and its later closure event. A cohort closure rate is defined against the created-request cohort and is not a same-day closure rate.

A source-recovery review also identified three injected PowerShell command lines in an original Bronze daily borough artifact. The original source artifact was preserved as historical evidence. A recovered analytical artifact was produced separately, with 545 rows and reconciliation against the Q2 Gold data. The recovery does not silently rewrite the original source file.

## 4.4 NOAA weather observations

**Publisher:** NOAA National Centers for Environmental Information.

**Station:** `GHCND:USW00094728`.

Weather measures include daily maximum temperature, minimum temperature, and precipitation. A single station is environmental context for the study, not a uniform measurement of every NYC neighborhood or microclimate.

## 4.5 Taxi zone reference

The TLC Taxi Zone Lookup provides the zone identifiers and geographic labels used in pickup-zone analysis.

Special and unresolved categories such as `EWR`, outside-NYC labels, `N/A`, and `Unknown` are preserved as distinct categories. They are not silently assigned to a standard NYC borough.

## 4.6 Source provenance

Source and transformation metadata include, where available:

- Publisher and source dataset identity.
- Source URL and retrieval/extraction context.
- File path, file size, and format.
- Source checksum and schema fingerprint.
- Processing timestamp and run identifier.
- Accepted/rejected record counts.
- Output manifest and checksum references.
- Licensing, attribution, and known source limitations.

Row counts are run-specific observations, not permanent publisher guarantees.

---

# 5. End-to-End Architecture

## 5.1 Logical architecture

```text
                         PUBLIC DATA SOURCES
              +----------------+----------------+----------------+
              |                |                |                |
              v                v                v                v
          NYC TLC           NYC 311            NOAA         Taxi Zone Lookup
              |                |                |                |
              +----------------+----------------+----------------+
                                       |
                                       v
                              SOURCE ACQUISITION
                              Provenance / checksums
                                       |
                                       v
                                     BRONZE
                            Source-oriented raw assets
                                       |
                                       v
                                     SILVER
                    Standardized / accepted / rejected / validated
                                       |
                      +----------------+----------------+
                      |                                 |
                      v                                 v
               DuckDB / PyArrow                    Spark / Deequ
             Incremental ETL baseline           Independent annual-scale
                      |                           validation and profiling
                      +----------------+----------------+
                                       |
                                       v
                                     GOLD
                         Annual TLC + Q2 City Intelligence
                                       |
                                       v
                                   dbt CORE
                       Sources / Staging / Intermediate / Marts
                                       |
                     +-----------------+------------------+
                     |                 |                  |
                     v                 v                  v
                 Snowflake          BigQuery          R / Python
                 Cloud DW         Comparative DW      EDA / Statistics
                     |                 |                  |
                     +-----------------+------------------+
                                       |
                                       v
                               BI DATA PRODUCTS
                   Looker Studio / Tableau / Metabase exports
                                       |
                                       v
                              STREAMLIT APPLICATION
                  Engineering / Data Quality / Research / Business
                                       |
                                       v
                        PRESENTATIONS / Q&A / CASE STUDIES
```

## 5.2 Bronze layer

The Bronze layer preserves source-oriented data and source acquisition context.

Responsibilities:

- Preserve raw or source-aligned files.
- Retain publisher field names and data types where appropriate.
- Record ingestion metadata and source checksums.
- Keep source anomalies traceable.
- Separate source evidence from downstream repair or analytical derivations.

## 5.3 Silver layer

The Silver layer contains standardized outputs and explicit record disposition.

Responsibilities:

- Normalize column names and data types.
- Standardize timestamps and date handling.
- Apply documented validity rules.
- Track accepted and rejected records separately.
- Preserve unresolved geographic classifications.
- Detect duplicate and missing records.
- Emit deterministic Parquet outputs and manifests.
- Support incremental processing and retry behavior.

DuckDB/PyArrow provide the primary local incremental ETL implementation. Spark is used for independent annual-scale processing, regression validation, and comparison.

## 5.4 Gold layer

The Gold layer contains reusable analytical data products.

It includes:

- Annual TLC daily, hourly, payment, and zone facts.
- Integrated Q2 date, zone, and borough dimensions.
- Daily TLC activity.
- Zone-level TLC daily activity.
- Borough-level 311 daily service activity.
- Daily weather observations.

Gold is an analytical contract for dbt, research, cloud warehouse ingestion, and BI exports. It is not a location for credentials or local database artifacts.

## 5.5 Semantic and consumption layer

dbt exposes common transformations and marts. Snowflake and BigQuery represent cloud warehouse targets. R/Python scripts consume the analytical tables for EDA and research. BI products consume reviewed outputs. Streamlit combines narrative, metrics, charts, business explanations, and project evidence.

---

# 6. Repository Organization and Main Components

The repository structure evolves as deliverables are added. The following map describes the principal project areas; the actual checked-in tree remains authoritative.

| Path | Responsibility |
|---|---|
| `.github/workflows/` | CI workflow definitions |
| `.streamlit/` | Streamlit presentation configuration |
| `analytics/` | Visualization packs, experiment design, export preparation, and analytical utilities |
| `config/` | Non-secret project configuration templates; local dbt profiles are excluded |
| `data/bronze/` | Source-oriented and historical input artifacts |
| `data/silver/` | Standardized annual TLC outputs and accepted/rejected records |
| `data/gold/` | Annual and Q2 validated analytical products |
| `data/exports/visualization/` | Portable Looker Studio, Tableau, and Metabase output packages |
| `dbt/` | dbt models, macros, tests, documentation, and warehouse configuration |
| `docker/` | Container definitions and build configuration |
| `docs/` | Architecture, data, methodology, validation, Streamlit, BI, and operational documentation |
| `documentation/` | Jira and Confluence documentation/import packs |
| [Kubernetes guide](kubernetes/README.md) (`kubernetes/`) | Kubernetes manifests, Kustomize Base/overlays, tests, and operational documentation |
| `notebooks/` | Interactive analysis and validation notebooks |
| `orchestration/airflow/` | Airflow DAG definitions and local preflight validators |
| `R/` | R EDA, statistical, and time-series scripts |
| `reports/` | Versioned analysis, cloud validation, monitoring, and research evidence |
| `scripts/` | Reproducible ingestion, ETL, validation, warehouse, and operational scripts |
| `sql/` | SQL analysis, warehouse operations, and validation |
| `src/` | Reusable Python modules |
| `streamlit_app.py` | Root Streamlit application implementation |
| `streamlit_app/` | Streamlit page modules, business communication package, assets, Cloud entrypoint, and app dependencies |
| `tests/` | Automated test and validation resources |

## 6.1 Runtime and generated data boundaries

The public source release excludes local-only assets such as:

- `.venv/` and Python caches.
- Snowflake private keys and local secret directories.
- dbt local `profiles.yml` and user-specific configuration.
- `.streamlit/secrets.toml`.
- DuckDB runtime database files and generated targets/logs.
- Temporary archives, local backups, and generated installer ZIP files.
- Raw/large source layers unless a specific file has been reviewed and explicitly allowlisted.
- Superseded legacy reporting artifacts outside the final visualization stack.

The project retains selected, reviewed Gold Parquet files and selected analytical evidence required by the Streamlit application and BI packages.

---

# 7. Annual TLC Bronze and Silver Engineering

## 7.1 Annual source inventory

The annual Yellow Taxi workflow uses twelve monthly Parquet source files for calendar year 2024.

The source inventory and output checks cover:

- Twelve monthly source partitions.
- Twelve accepted monthly Parquet outputs.
- Twelve rejected monthly Parquet outputs.
- Twenty-four accepted/rejected Parquet outputs.
- Schema and manifest consistency.
- SHA-256 and output integrity checks.

## 7.2 Primary incremental ETL

**Primary implementation:** DuckDB + PyArrow + Parquet.

The pipeline provides:

- Monthly source discovery.
- Input SHA-256 checksums.
- Schema fingerprints.
- Run-specific staging paths.
- Accepted/rejected output separation.
- Output validation before promotion.
- Atomic manifest replacement.
- Version-aware output paths.
- Idempotent skip behavior for unchanged inputs.
- File-level and run-level event logging.
- Failure recording and retry on a later run.
- Staging cleanup after successful and failed processing.
- Controlled handling of changed source files.
- Environment-driven project paths and DuckDB resource settings.

The main implementation remains a local incremental batch pipeline, not a continuously running cloud service.

## 7.3 Annual processing totals

| Measure | Recorded records |
|---|---:|
| Input | 41,169,720 |
| Accepted | 41,155,980 |
| Rejected | 13,740 |
| Accepted + rejected | 41,169,720 |

The record balance is exact for the recorded run. Counts are tied to the corresponding run evidence.

## 7.4 Runtime configuration

The ETL supports environment-driven runtime values including:

| Setting | Purpose |
|---|---|
| `PROJECT_ROOT` | Project root |
| `RAW_DATA_DIR` | Annual TLC source directory |
| `OUTPUT_DIR` | Silver output directory |
| `DUCKDB_TEMP_DIR` | Temporary DuckDB workspace |
| `DUCKDB_MEMORY_LIMIT` | DuckDB memory limit |
| `DUCKDB_THREADS` | DuckDB thread count |

The project-relative manifest contract requires source/output paths to remain inside the project root where configured as repository paths. Temporary scratch space may be outside the project root.

## 7.5 Failure and recovery scenarios

The incremental pipeline regression suite covers:

1. Initial load.
2. Idempotent rerun with unchanged source checksums.
3. Reprocessing after a source change.
4. Controlled schema failure.
5. Retry after failure.
6. Post-recovery idempotency.

All six recorded scenarios passed. The synthetic schema failure returned the expected non-zero result, preserved the previous successful partition, and left no orphan staging directory in the test. Test inputs were isolated from the real Bronze/Silver directories.

## 7.6 Runtime override integration

The runtime override integration test executed the ETL against an isolated synthetic project root. It verified:

- Environment-driven input and output directories.
- Manifest and run-log creation.
- Accepted/rejected Parquet generation.
- DuckDB temporary storage outside the synthetic project root.
- A `256MB` memory setting.
- Two configured DuckDB threads.
- Idempotent skip behavior on the second unchanged-source run.
- Isolation from real Bronze and Silver source folders.

## 7.7 Monitoring snapshot

The recorded annual monitoring snapshot summarized two runs and twelve monthly manifest entries.

| Monitoring measure | Recorded result |
|---|---:|
| Parquet files checked | 24 |
| Parquet files passed | 24 |
| Parquet file failures | 0 |
| Manifest validation flags passed | 48 |
| Manifest validation failures | 0 |
| Input records | 41,169,720 |
| Accepted records | 41,155,980 |
| Rejected records | 13,740 |

`SKIPPED_UNCHANGED` is an idempotent skip outcome, not a failed month. The monitoring snapshot is historical run evidence, not live continuous monitoring.

---

# 8. Spark Processing, Cross-Engine Parity, and Deequ

## 8.1 Role of Spark

Apache Spark was used for annual-scale processing and independent validation. It is not described as the primary local incremental ETL engine: DuckDB and PyArrow remain the primary baseline for that pipeline.

Recorded environment:

- Apache Spark 4.1.4.
- Local execution profile `local[2]`.
- Annual TLC Yellow Taxi 2024 source scope.
- Parquet accepted/rejected outputs.
- Independent comparison with the DuckDB-based Parquet results.

## 8.2 Spark annual processing totals

The recorded Spark annual processing result reconciles to the same annual source balance:

| Measure | Records |
|---|---:|
| Input | 41,169,720 |
| Accepted | 41,155,980 |
| Rejected | 13,740 |
| Accepted + rejected | 41,169,720 |

The Spark processing result includes 24 accepted and 24 rejected monthly Parquet output files.

## 8.3 Regression and parity evidence

| Validation | Result |
|---|---:|
| Spark regression checks | 70/70 PASS |
| Spark vs DuckDB monthly Parquet parity | 12/12 months PASS |
| Annual month coverage | 12/12 |
| Accepted/rejected record balance | Reconciled |

These checks provide independent evidence that the selected annual outputs agree across the two processing paths for the tested dimensions and monthly partitions. They do not establish that every imaginable source anomaly is absent.

## 8.4 Deequ annual quality validation

Deequ was used where distributed data-quality profiling was justified by the Spark-scale annual data.

| Measure | Result |
|---|---:|
| Monthly partitions validated | 12/12 |
| Constraints evaluated | 384 |
| Failed constraints | 0 |

The Deequ result is a recorded annual full-year validation run. It complements, rather than replaces, source-level checks, dbt model tests, and Python DataFrame validations.

## 8.5 Cache benchmark decision

A cache benchmark compared the tested cached and baseline execution modes. The recorded cached median was approximately 53.59 seconds versus approximately 28.81 seconds for the baseline.

**Decision: `DO_NOT_ADOPT`.**

Parity remained valid, but the cache path did not improve the measured workload. It was therefore not retained as a default optimization. This is a documented performance decision, not a missing implementation.

---

# 9. Annual Gold and Integrated Q2 Gold Products

## 9.1 Annual TLC Gold

The annual Gold product is stored under:

`data/gold/tlc_annual_2024_v1/`

The annual output contains:

- Daily TLC fact.
- Hourly TLC fact.
- Payment-level daily fact.
- Zone-level daily fact.
- Date dimension and validation/build metadata.
- A documented exception output.

The annual 2024 date coverage is 366 days, with 8,784 hourly cells.

The annual Gold accepted base is 41,155,924 records after 56 accepted-but-out-of-year records were retained as documented exceptions rather than included in the in-year annual Gold facts.

Four annual fact tables reconcile under the recorded validation. The annual Gold counts and exception disposition are distinct from the Q2 integrated Gold aggregate counts.

## 9.2 Q2 2024 integrated Gold

**Path:** `data/gold/nyc_mobility_services_q2_2024/`

The integrated Q2 Gold product contains seven Parquet datasets:

1. `dim_borough`
2. `dim_date`
3. `dim_zone`
4. `fact_311_daily_borough`
5. `fact_tlc_daily`
6. `fact_tlc_zone_daily`
7. `fact_weather_daily`

## 9.3 Q2 Gold row inventory

| Dataset | Rows | Grain / purpose |
|---|---:|---|
| `dim_borough` | 6 | Borough and geographic classification |
| `dim_date` | 91 | Calendar date |
| `dim_zone` | 265 | Taxi zone reference |
| `fact_311_daily_borough` | 545 | Date and borough |
| `fact_tlc_daily` | 91 | Date |
| `fact_tlc_zone_daily` | 21,196 | Date and pickup zone |
| `fact_weather_daily` | 91 | Date and NOAA station observation |
| **Total** | **22,285** | Combined table-row inventory |

The seven datasets contain 48 columns in the recorded Q2 snapshot. The combined row inventory is a table-row sum; it is not a count of unique underlying source events.

## 9.4 Grain and geography controls

- Date-level facts retain one row per documented date grain.
- Borough-level 311 facts retain the date/borough grain.
- Zone-level taxi facts retain the date/pickup-zone grain.
- `EWR`, outside-NYC, `N/A`, and `Unknown` remain distinct geographic classes.
- One-station weather measurements remain station-specific observations.
- 311 creation and closure cohorts remain distinct.
- No causal interpretation is inferred from joined daily series.

## 9.5 Selected Gold publication

The public project release includes the reviewed Gold Parquet files needed by the analytics and visualization products. Unrelated historical and superseded artifacts are not automatically published merely because they exist locally.

---

# 10. dbt Core Transformation Architecture

## 10.1 Local configuration

| Component | Version / role |
|---|---|
| dbt Core | 1.12.8 |
| dbt-duckdb | 1.12.0 |
| DuckDB | 2.0.1 |
| Source format | Parquet |
| Local schema | `main` |
| Staging materialization | View |
| Intermediate materialization | View |
| Mart materialization | Table |

The local warehouse path is `dbt/warehouse/nyc_mobility_dbt.duckdb`. Local databases, `target/`, logs, and runtime artifacts are not public source deliverables.

## 10.2 Source, staging, intermediate, and mart layers

| Layer | Count | Purpose |
|---|---:|---|
| Sources | 7 | Reviewed Q2 Gold data sources |
| Staging | 7 | Source-aligned models |
| Intermediate | 4 | Reusable enrichment models |
| Marts | 3 | Business-facing analytical tables |
| **Total models** | **14** | Complete documented model graph |

The four intermediate models include:

- `int_tlc_daily_enriched`
- `int_tlc_zone_daily_enriched`
- `int_311_daily_borough_enriched`
- `int_weather_daily_enriched`

## 10.3 Analytical marts

| Mart | Grain | Recorded rows |
|---|---|---:|
| `mart_daily_mobility_weather` | Date | 91 |
| `mart_borough_311_service` | Date and borough | 545 |
| `mart_zone_activity_quarterly` | Pickup zone | 261 |

### `mart_daily_mobility_weather`

Combines daily taxi activity and NOAA measurements. Documented measures include trip totals, average distance, average fare, precipitation, maximum temperature, and minimum temperature.

### `mart_borough_311_service`

Combines borough-level service activity with calendar and geographic attributes. Measures include total requests, closed requests, open/unclosed requests, and the created-request cohort closure rate. The closure rate is not a same-day service-level measure.

### `mart_zone_activity_quarterly`

Aggregates recorded taxi activity by pickup zone. Measures include trip totals, active days, first activity date, and last activity date. Only zones with recorded activity appear in the recorded mart.

## 10.4 Local dbt validation

The local dbt project has seven sources and 14 models. A recorded earlier local dbt test run passed 34/34 tests. The marts were validated at 91, 545, and 261 rows.

## 10.5 Snowflake dbt validation

The historical Snowflake full dbt build recorded:

- 14 successful models.
- 34 passing data tests.
- 48/48 total build results.
- Zero warnings, errors, or skipped results in that run.

The successful build evidence is historical and should not be interpreted as a guarantee that a later authentication profile is currently ready without rechecking the connection.

## 10.6 BigQuery dbt validation

The BigQuery project contains 14 models and seven registered sources. The latest documented BigQuery test-only validation passed 35/35 tests, with zero stored test failures.

The latest validation was intentionally test-only: it did not execute `dbt run` or `dbt build`, and it did not issue model-building warehouse writes. Historical model deployment evidence is documented separately. This distinction preserves the difference between deployed warehouse state and a read/validation-only test session.

## 10.7 dbt portability and safety

The project uses platform-specific schema routing for DuckDB, Snowflake, and BigQuery. Local Windows profile paths and credentials are not published. Linux/cloud runtime portability must be validated within the target runtime rather than assumed from a successful local Windows test.

---

# 11. Data Quality Engineering and Validation Evidence

## 11.1 Validation layers

The project uses multiple complementary validation levels:

| Layer | Main validation responsibilities |
|---|---|
| Source inventory | Required files, expected partitions, file metadata |
| Python / Pandera | DataFrame structure, types, boundary checks |
| DuckDB / SQL | Data constraints, reconciliation, business logic |
| Parquet / SHA-256 | File readability and integrity |
| dbt | Source, model, relationship, and business tests |
| Spark / Deequ | Annual-scale processing regression and distributed constraints |
| Snowflake | Landing reconciliation, key integrity, business rules, governance tests |
| BigQuery | Landing counts, model tests, dry-runs, mart validation |
| Visualization manifests | Export file names, byte sizes, SHA-256, lineage paths |
| SQLite | Metabase database integrity |

## 11.2 Snowflake ingestion reconciliation

The Snowflake Q2 ingestion run recorded:

- Seven Landing tables.
- 22,285 expected rows.
- 22,285 loaded rows.
- Zero total row-count delta.
- Seven of seven tables reconciled.
- Seven of seven uploaded Parquet files passed SHA-256 round-trip verification.

Key integrity controls passed 23/23.

Business-rule controls recorded 11 PASS and one `SOURCE_REVIEW`. The 17 negative `AVG_FARE` values in the zone-level source aggregate were present in the Bronze input. They were retained as a source anomaly rather than attributed to a transformation defect or silently rewritten.

## 11.3 BigQuery latest validation

The latest BigQuery dbt test-only validation passed 35/35 tests. `store_failures=true` produced zero stored failure rows. The validation did not run `dbt run` or `dbt build`, so it did not modify warehouse models.

The BigQuery validation scope includes the 14-model project and seven sources.

## 11.4 Deequ and Spark quality

The annual Deequ run validated 384 constraints across twelve monthly partitions with zero failed constraints. Spark regression passed 70/70. Cross-engine monthly Parquet parity passed 12/12.

## 11.5 Visualization export integrity

The three BI packages use portable repository-relative manifest paths.

| Platform | Manifest outputs |
|---|---:|
| Looker Studio | 16 |
| Tableau | 16 |
| Metabase | 17 |
| **Total** | **49** |

The final publication preflight confirmed:

- Three manifests parsed successfully.
- No absolute filesystem paths remained in the manifests.
- All 49 output files matched their recorded SHA-256 hashes and byte sizes.
- Twelve unique lineage source files existed and were visible to Git under the publication ignore rules.
- The Metabase SQLite database passed `PRAGMA integrity_check` with `ok` and contained 16 tables.
- All eleven selected Gold Parquet sources existed and were visible.
- Private keys, local dbt profiles, Streamlit secrets, ZIP archives, and superseded legacy reporting artifacts were ignored.

The 49/49 result validates the reviewed export artifacts at the time of the preflight. It is not a permanent guarantee for later file modifications.

## 11.6 311 source recovery

The original Bronze artifact was preserved after the discovery of three injected command lines. A separate recovered 545-row artifact was reconciled to Q2 Gold. The source history and recovery output remain distinguishable.

## 11.7 A/B simulation input-quality closeout

The A/B workstream contains a simulated input-quality/null-rejection calibration. The recorded closeout observed 61 rejected null cases among 2,000 simulated records (3.05%), with a Wilson interval of approximately 2.38%–3.90%.

This is a simulation and data-quality calibration result. It is not evidence of an actual randomized municipal intervention and must not be presented as a real-world treatment effect.

---

# 12. Pipeline Monitoring and Operational Evidence

## 12.1 Monitoring outputs

The annual monitoring script reads input manifests and run logs as read-only sources and writes versioned reports under `reports/monitoring/`.

The recorded output set includes:

- `run_summary.csv`
- `file_processing_summary.csv`
- `event_summary.csv`
- `pipeline_metrics.json`
- `pipeline_monitoring_report.md`

## 12.2 Historical monitoring snapshot

The monitored run summarized two pipeline runs, twelve monthly manifest entries, 24 Parquet outputs, and 48 manifest validation flags. All recorded file and manifest checks passed.

This artifact is a historical run snapshot. It is not presented as a continuously running production observability service.

## 12.3 Operational interpretation

The project distinguishes successful processing, idempotent skip, rejected input, controlled test failure, and a genuine production failure. A test that deliberately injects a schema error is not reported as an ordinary pipeline incident.

---

# 13. R and Python Exploratory Data Analysis

EDA is a completed analytical phase. R is used for descriptive/statistical/time-series work, while Python supports data preparation, validation, and application rendering.

## 13.1 Mobility EDA

The mobility analysis includes:

- Daily and hourly demand patterns.
- Weekday/weekend differences.
- Pickup-zone and borough activity.
- Trip-distance distributions.
- Fare and payment-related distributions.
- Outlier and distribution inspection.
- Annual versus Q2 study-scope interpretation.

## 13.2 City-services EDA

The 311 analysis includes:

- Daily request counts.
- Borough-level comparisons.
- Complaint-category distributions.
- Closed versus unclosed request counts.
- Created-request cohorts.
- Creation-versus-closure date interpretation.
- Source-recovery and data-quality notes.

Category findings are qualified by the specific source extract and its known limitations.

## 13.3 Weather EDA

The weather analysis includes daily maximum/minimum temperature and precipitation patterns from `GHCND:USW00094728`.

One station cannot represent every neighborhood's weather. The project uses weather as station-specific context and does not claim that observed daily correlations establish causal weather effects.

## 13.4 Cross-source analysis

The project aligns daily taxi, 311, and NOAA series over the shared Q2 interval. It examines temporal co-movement and descriptive association while preserving the limited 91-day time window and differences in data-generating processes.

## 13.5 Reproducibility

Versioned scripts and reports record dataset references, date ranges, analysis choices, and output files. The documented outputs—not a generic list of possible statistical techniques—define what was actually executed.

---

# 14. Statistical Analysis and Research Integrity

## 14.1 Method selection

The statistical method is selected according to the research question, outcome type, sampling unit, dependence structure, distribution, and assumptions.

Possible method families used where justified include:

- Welch two-sample comparisons.
- Mann–Whitney U / Wilcoxon rank-sum comparisons.
- ANOVA or Kruskal–Wallis group comparisons.
- Chi-square or Fisher's exact tests for categorical measures.
- Spearman and Pearson association.
- Regression models with suitable diagnostics.
- Time-series decomposition and regression.

This list is a method taxonomy, not a claim that every method was executed on every table. Run-specific reports define the actual tests and result values.

## 14.2 Statistical reporting

A defensible research report should include:

- Research question and estimand.
- Null and alternative hypotheses where applicable.
- Analysis population and unit of observation.
- Inclusion, exclusion, and missing-data rules.
- Test/model and selection rationale.
- Assumption checks and diagnostics.
- Sample size and degrees of freedom.
- Test statistic and p-value where applicable.
- Effect size or estimated contrast.
- Confidence interval.
- Multiple-testing treatment where applicable.
- Practical interpretation and limitations.

A p-value alone is not a measure of effect size or business importance.

## 14.3 Statistical code versus statistical evidence

Passing a Python or R test suite establishes code behavior for the tested conditions. It does not establish a scientific finding. Conversely, a statistically significant result does not prove that the implementation is correct.

---

# 15. Time-Series Analysis and Forecast Evaluation

## 15.1 Implemented research

The R time-series work compares baseline and model-based approaches on daily mobility-related series. It includes chronological evaluation, rolling-origin methods, error comparison, and model diagnostics.

## 15.2 Validation principles

- Preserve chronological order.
- Do not randomly shuffle time-series observations for future-period evaluation.
- Fit transformations using only the training window.
- Use forecast-origin-appropriate features.
- Compare model errors against simple baselines.
- Inspect residuals and instability.
- Avoid long-run annual seasonality claims from a 91-day Q2 window.

## 15.3 Recorded rolling-origin result

The best documented rolling-origin result in the current comparison is associated with `Weekday_ARIMA_Errors`, with MAE approximately **8,995.199**.

This is a metric for the recorded series and evaluation design. It is not a universal forecast-accuracy guarantee, and it does not establish a production demand-forecasting service.

---

# 16. A/B Simulation and Quasi-Experimental Methodology

## 16.1 What the project completed

The project includes an A/B simulation/design-validation workstream with assignment outputs, group summaries, power-curve data, permutation-related artifacts, input-quality calibration, and a closeout report.

The simulation supports methodological checks and communication of experimental concepts. It is not a real randomized intervention in NYC mobility or municipal service operations.

## 16.2 Why historical data are not a randomized experiment

The TLC, 311, and NOAA historical records do not contain a randomized treatment/control assignment mechanism by default. A comparison between boroughs, dates, or weather states does not create randomization.

## 16.3 True A/B test requirements

A real experiment would require:

- Defined treatment and control.
- A credible assignment mechanism.
- A clearly identified experimental unit.
- A pre-specified outcome and observation window.
- Adequate sample size and power.
- Contamination/interference controls.
- A pre-specified analysis plan.
- Ethical and operational authorization.

## 16.4 Quasi-experimental requirements

A documented policy or operational intervention may support a quasi-experimental design only when there is a credible comparison and assumptions can be assessed. Potential methods include Difference-in-Differences, Interrupted Time Series, and matched/weighted comparison designs.

A quasi-experiment is not a randomized A/B test. If the required assumptions are not credible, the project reports descriptive or associational results instead.

---

# 17. Snowflake: Primary Cloud Data Warehouse

Snowflake is the primary cloud warehouse implementation for the Q2 2024 analytical data. The project includes real Landing tables, dbt models, ingestion reconciliation, advanced feature labs, resource controls, and governance demonstrations.

## 17.1 Environment and resource configuration

The recorded environment uses:

| Component | Configuration |
|---|---|
| Database | `NYC_MOBILITY` |
| Region | AWS EU Central 2 |
| Warehouse | `NYC_TRANSFORM_WH` |
| Size | X-Small |
| Cluster count | Single cluster |
| Auto-resume | Enabled |
| Auto-suspend | 300 seconds |
| Resource monitor | `NYC_TRIAL_WH_MONITOR` |
| Resource monitor quota | 5 credits |

The design emphasizes cost-conscious use of a small single-cluster warehouse, automatic suspension, and a resource monitor.

## 17.2 Schema architecture

| Schema | Responsibility |
|---|---|
| `LANDING` | Q2 Gold-derived source tables and ingestion objects |
| `DBT_STAGING` | dbt staging views |
| `DBT_INTERMEDIATE` | dbt intermediate views |
| `DBT_MARTS` | dbt marts |
| `AUDIT` | Ingestion reconciliation and data-quality records |
| `CDC_LAB` | Streams, Tasks, source/target clones, and audit evidence |
| `DYNAMIC_LAB` | Dynamic Tables and refresh tests |
| `RECOVERY_LAB` | Time Travel and recovery demonstrations |
| `GOVERNANCE_LAB` | Tags, policies, secure views, and isolated test objects |
| `PERFORMANCE_LAB` | Performance-lab schema |

## 17.3 Roles and authentication

The warehouse uses separate roles for ingestion, dbt execution, advanced lab operations, and analyst access.

Private key material, passphrases, local profiles, and authentication data are kept outside source control. Public documentation must not include user identity details, private keys, session metadata, tokens, or credentials.

The analyst governance test uses least-privilege access through a secure view and explicitly accounts for secondary-role behavior.

## 17.4 Gold Parquet ingestion

Seven Q2 Gold Parquet files were uploaded to the internal stage and used to create seven Landing tables.

| Landing table | Rows |
|---|---:|
| `DIM_BOROUGH` | 6 |
| `DIM_DATE` | 91 |
| `DIM_ZONE` | 265 |
| `FACT_311_DAILY_BOROUGH` | 545 |
| `FACT_TLC_DAILY` | 91 |
| `FACT_TLC_ZONE_DAILY` | 21,196 |
| `FACT_WEATHER_DAILY` | 91 |
| **Total** | **22,285** |

All seven source files passed SHA-256 round-trip validation. Landing reconciliation recorded 22,285 expected and 22,285 loaded rows, with zero delta.

## 17.5 Key integrity and business rules

- Key-integrity controls: 23/23 PASS.
- Business-rule controls: 11 PASS and one `SOURCE_REVIEW`.
- Hard failures: 0.

The source-review exception corresponds to 17 negative `AVG_FARE` values already present in the Bronze source aggregate. The records were preserved for investigation and were not introduced by Snowflake transformations.

## 17.6 dbt deployment

The Snowflake dbt target uses:

- `DBT_STAGING` views.
- `DBT_INTERMEDIATE` views.
- `DBT_MARTS` tables.
- `LANDING` as the source schema.

Historical full-build evidence records 14 models and 34 tests, 48/48 total successful results.

## 17.7 Streams, Tasks, and CDC

An isolated CDC lab used source and target clones of `LANDING.FACT_TLC_ZONE_DAILY`.

The controlled transaction tested one UPDATE, one INSERT, and one DELETE. Task History recorded successful execution of the task graph. The audit recorded four stream change records, including update before/after images and insert/delete events.

The final reset checks passed 11/11:

- Source and target restored to 21,196 rows.
- Two-way source/target difference: 0.
- Test insert absent after reset.
- Four audit events preserved.
- Recreated streams empty.

The root task was suspended after the lab. The child task states and current stream names were recorded separately. Before any future resume, the root task definition must be checked against the current stream names; the previous successful run is not evidence of a new post-reset execution.

## 17.8 Dynamic Tables

`DYNAMIC_LAB.DT_ZONE_ACTIVITY_Q2` was created from the 261-row zone mart with a ten-minute target lag and incremental refresh mode.

Bidirectional comparison returned zero differences.

A separate isolated refresh test propagated a controlled one-row change. Recorded refresh evidence includes:

- One successful incremental creation refresh.
- Two successful manual incremental refreshes.
- One successful scheduled no-data refresh.

The primary and test Dynamic Tables were subsequently suspended to avoid ongoing automatic refresh consumption while retaining the objects and evidence.

## 17.9 Time Travel, cloning, and recovery

The isolated recovery lab demonstrated:

- Zero-copy clone creation.
- A controlled update to a test object.
- Time Travel recovery to the pre-update state.
- `UNDROP TABLE` recovery of a separately dropped test clone.

Each recovery comparison contained 261 rows and returned zero bidirectional differences against the retained baseline. The original dbt mart and original Gold data were not modified.

## 17.10 Performance monitoring

The project inspected Query History, Query Profile, and warehouse load history for small validation queries.

Recorded Query Profile snapshots included:

| Query | Profile total time | Bytes scanned | Cache | Partitions |
|---|---:|---:|---:|---:|
| Recovery validation SELECT | 49 ms | 0.04 MB | 100% | 5/5 |
| Controlled UPDATE | 96 ms | 0.01 MB | 100% | 1/1 |

Query History reported separate elapsed, compilation, and execution fields. These metrics are not interchangeable with the Query Profile summary.

The inspected warehouse-load snapshot showed very low running load and no queued or blocked load during the returned intervals. It is not a large-scale concurrent workload benchmark.

## 17.11 Cost and resource controls

A six-hour metering sample on 21 December 2026 recorded:

| Metric | Sample |
|---|---:|
| Compute credits | 1.300277780 |
| Cloud services credits | 0.013338335 |
| Total credits | 1.313616115 |

The query-attributed compute field returned zero in the inspected metering rows, and the inspected seven-day query-attribution query returned no rows. This was recorded as unattributed usage, not as proof that query compute cost was zero or that all compute was idle.

The resource monitor snapshot recorded a five-credit quota, 1.65 used credits, and 3.35 remaining credits, with notifications at 60% and 80% and a suspend threshold at 90%. The metering and resource-monitor snapshots have different measurement windows and are not added together.

The warehouse was manually suspended after the lab. Auto-resume remains enabled for later reviewed work.

## 17.12 Governance and secure access

The isolated governance lab includes:

- Classification tag `GOVERNANCE_LAB.DATA_CLASSIFICATION`.
- Table-level `INTERNAL` classification.
- Column-level overrides for selected measures and borough information.
- Row access policy `RAP_NYC_BOROUGH_ACCESS`.
- Masking policy `MP_NYC_TOTAL_TRIPS_MASK`.
- Secure view `SECURE_VW_NYC_ZONE_ACTIVITY`.

The analyst role was restricted to the Manhattan-filtered secure view and masked trip totals. The advanced role retained access to all 261 test rows and unmasked totals. Policy references were confirmed active.

The direct underlying-table access test was performed with secondary roles disabled to validate least-privilege behavior. The role assignments themselves were not removed.

The test table was an isolated transient clone; production dbt models were not modified.

## 17.13 Features deliberately not enabled

The project deliberately did not enable Snowpipe, Search Optimization Service, Automatic Clustering, Query Acceleration, or a multi-cluster warehouse. The current fixed-file ingestion pattern and small aggregate workloads did not justify the added operational or credit cost.

## 17.14 Current operational note

Historical Snowflake implementation and execution evidence remains valid. A later local dbt browser-SSO troubleshooting attempt encountered an invalid/empty SAML identity-provider configuration. A local key-pair profile was prepared for controlled troubleshooting. That authentication issue does not erase the historical implementation evidence, but new DDL, warehouse execution, or resource-consuming operations require explicit review and a successful connection check first.

---

# 18. BigQuery: Comparative Cloud Warehouse

BigQuery is implemented as a limited comparative warehouse using BigQuery Sandbox in `europe-west6`. Snowflake remains the primary cloud warehouse.

## 18.1 Environment

| Component | Configuration |
|---|---|
| Platform | Google Cloud BigQuery |
| Environment | BigQuery Sandbox |
| Dataset location | `europe-west6` |
| Authentication | Google Cloud CLI / Application Default Credentials |
| dbt Core | 1.12.8 |
| dbt-bigquery | 1.12.5 |
| Billing expansion | Not part of the Sandbox workstream |

No service-account private key or authentication artifact is published.

## 18.2 Dataset architecture

| Dataset | Responsibility |
|---|---|
| `landing_nyc_mobility` | Q2 Gold source tables |
| `dbt_staging` | Staging views |
| `dbt_intermediate` | Intermediate views |
| `dbt_marts` | Analytical mart tables |

## 18.3 Landing ingestion

Seven Q2 Gold datasets were loaded:

| Table | Rows |
|---|---:|
| `dim_borough` | 6 |
| `dim_date` | 91 |
| `dim_zone` | 265 |
| `fact_311_daily_borough` | 545 |
| `fact_tlc_daily` | 91 |
| `fact_tlc_zone_daily` | 21,196 |
| `fact_weather_daily` | 91 |
| **Total** | **22,285** |

The ingestion manifest records source paths, row counts, sizes, and checksums. Independent table reconciliation matched the expected count for all seven tables.

## 18.4 dbt models and routing

BigQuery contains the same 14-model logical project structure:

- Seven staging models.
- Four intermediate models.
- Three marts.

Staging and intermediate models use views; marts use tables. Source routing uses `landing_nyc_mobility`, while Snowflake uses `LANDING` and local DuckDB uses `main`.

## 18.5 Mart validation and cross-platform comparison

The three recorded mart row counts are:

| Mart | Rows |
|---|---:|
| `mart_borough_311_service` | 545 |
| `mart_daily_mobility_weather` | 91 |
| `mart_zone_activity_quarterly` | 261 |

The mart row counts match their recorded Snowflake counterparts. This establishes row-count parity only—not full column, type, null, key, or row-value parity.

## 18.6 Latest dbt test evidence

The latest BigQuery test-only validation passed **35/35 tests**. `store_failures=true` resulted in zero stored failure rows.

The latest validation deliberately did not run `dbt run` or `dbt build`; therefore it performed no model-building warehouse writes. Earlier deployment evidence for the 14 models is documented separately.

## 18.7 Operational and cost controls

The Sandbox workstream uses bounded query configuration and small aggregate tables. The recorded workload is not representative of a large production warehouse benchmark.

A future parity comparison must include schema and column order, data types, null counts, key uniqueness, row values, numeric tolerances, timestamp precision, and equivalent query workloads before full cross-platform data equivalence can be claimed.

---

# 19. Business Intelligence and Visualization Products

## 19.1 Final visualization strategy

The final BI deliverables are:

1. Looker Studio.
2. Tableau Public.
3. Metabase local analytical package.
4. Streamlit interactive application.

These products have different publishing models and are described accordingly.

## 19.2 Looker Studio

**Status:** Published.

[Open the Looker Studio report](https://datastudio.google.com/s/udTVowoxys8)

The export package includes 16 manifest-tracked outputs, reviewed source dependencies, and supporting data extracts. The report is a published BI product; its data exports and manifest are retained for reproducibility.

## 19.3 Tableau Public

**Status:** Published.

[Open the Tableau Public workbook](https://public.tableau.com/views/NYC_Urban_Mobility_2024_twbx/02-TripEconomicsPaymentIntelligence?:language=en-US&:sid=&:redirect=auth&:display_count=n&:origin=viz_share_link)

The reviewed Tableau export package includes 16 manifest-tracked outputs. The publication is intended for portfolio demonstration; local source exports remain versioned separately.

## 19.4 Metabase

**Status:** Local package completed and integrity checked; no hosted public Metabase service is claimed.

The Metabase output package includes 17 manifest-tracked files and a SQLite database. SQLite integrity validation returned `ok` and the database contains 16 tables.

The export is designed as a portable local analytical package rather than a live hosted dashboard service.

## 19.5 Portable BI manifests and lineage

Three platform-specific data preparation scripts are maintained for Looker Studio, Tableau, and Metabase. The scripts are byte-identical at the recorded preflight and use repository-relative manifest paths.

The final preflight confirmed:

- Three valid manifests.
- Forty-nine output files.
- Zero absolute filesystem paths in the manifests.
- Zero SHA-256 mismatches.
- Zero output-size mismatches.
- Twelve unique source files referenced.
- All referenced source files present and publication-visible.
- Metabase SQLite integrity `ok`.

The source files consist of three A/B simulation CSV inputs and nine Gold Parquet data files, with the zone lookup included among the referenced Gold datasets, for twelve unique lineage paths in total.

## 19.6 Dashboard interpretation

Each dashboard should display the selected date scope, grain, and relevant exclusions. Mobility and 311 are not complete representations of every NYC transport or service activity. Weather is station-specific. Special geographic labels stay separate. 311 closure rates use the created-request cohort definition.

---

# 20. Streamlit Interactive Application

## 20.1 Application purpose

The Streamlit application is the central interactive portfolio and project-exploration experience. It brings together data-source explanations, engineering evidence, data-quality results, analytical findings, BI links, business case studies, and interview materials.

It is not a substitute for the underlying reproducible scripts, warehouse models, or published dashboard products. It provides a navigable explanation of those deliverables.

## 20.2 Application architecture and deployment files

The Community Cloud entrypoint is:

`streamlit_app.py`

The entrypoint loads the main application implementation from the repository root while preserving the existing page modules.

The application-specific dependency file is:

`requirements.txt`

The pinned application dependencies are:

```text
streamlit==1.69.0
plotly==6.9.0
pandas==3.1.2
duckdb==2.0.1
```

The application uses Python 3.12. The app-specific dependency file keeps the Streamlit runtime separate from the broader local engineering and research environment.

The root `.streamlit/config.toml` contains presentation/runtime configuration without hard-coding a loopback-only server address.

## 20.3 Seventeen application pages

| # | Page | Purpose |
|---:|---|---|
| 1 | Overview | Portfolio introduction and project navigation |
| 2 | Questions | Research and business questions |
| 3 | Data Sources | Source scope, provenance, and limitations |
| 4 | Annual Mobility | Annual TLC engineering and mobility evidence |
| 5 | City Services | NYC 311 activity and interpretation |
| 6 | Environment | NOAA weather indicators and context |
| 7 | Statistical Research | EDA, statistical methods, time series, and simulation |
| 8 | Data Engineering | Bronze/Silver/Gold, ETL, dbt, and architecture |
| 9 | Data Quality | Validation, reconciliation, and quality evidence |
| 10 | Cloud Delivery | Snowflake and BigQuery implementation evidence |
| 11 | Executive Portfolio Brief | Executive-level project summary |
| 12 | Business Casebook | Ten documented business/engineering case studies |
| 13 | Questions & Answers | Evidence-grounded project question catalogue |
| 14 | Visual Evidence Library | Curated project visuals and evidence |
| 15 | Dashboards & BI Products | Looker Studio, Tableau, and Metabase deliverables |
| 16 | Presentations & Documentation | Presentation and technical documentation assets |
| 17 | Interview Studio | Role-focused interview questions and answers |

## 20.4 Business communication section

The seven business-facing pages make technical work accessible to non-engineering reviewers:

1. Executive Portfolio Brief.
2. Business Casebook.
3. Questions & Answers.
4. Visual Evidence Library.
5. Dashboards & BI Products.
6. Presentations & Documentation.
7. Interview Studio.

## 20.5 Question catalogue

The application includes a 155-question project catalogue with explicit evidence status:

| Status | Questions |
|---|---:|
| Supported | 77 |
| Partially supported | 43 |
| Not yet evidenced | 27 |
| Investigation required | 8 |
| **Total** | **155** |

The status labels are intentional. The catalogue does not pretend that every possible question has a fully supported answer.

## 20.6 Case studies, visuals, and interview content

| Asset | Recorded count |
|---|---:|
| Business case studies | 10 |
| Interview questions | 15 |
| Visual evidence assets | 38 |
| Presentation files | 6 |
| PowerPoint presentations | 3 |
| PDF presentation versions | 3 |

The interview studio contains five questions each for Data Engineer, Data Analyst, and Business Analyst roles.

## 20.7 Local validation evidence

The Streamlit application was tested locally.

| Check | Result |
|---|---:|
| Python application modules parsed | 30/30 |
| Individual page module render tests | 19/19 PASS |
| Streamlit health endpoint | HTTP 200 returned an HTML app shell; a valid health response body was not verified |
| Streamlit page declarations | 19/19 present; AppTest render results do not establish HTTP route health |
| Cloud entrypoint AppTest | Rendered without exception |
| Dependency consistency (`pip check`) | No broken requirements |
| Deprecated `use_container_width` parameter | Removed from reviewed application modules |

The application uses `width="stretch"` for the updated Streamlit components. Bare-mode AppTest may emit a missing `ScriptRunContext` warning; this is a test-harness context warning and is not equivalent to an application route failure.

## 20.8 Local application execution

From the repository root on Windows, the application can be started with the project Python environment. A new environment can be created with Python 3.12 and the app-specific dependency file:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r streamlit_app\requirements.txt
python -m streamlit run streamlit_app\app.py
```

The Streamlit Community Cloud entrypoint is the repository-root file `streamlit_app.py`. Cloud logs dated 26 December 2026 confirm that dependencies were installed from the repository-root `requirements.txt`. The custom `requirements-streamlit.txt` is not selected automatically by this deployment. The nested `streamlit_app/requirements.txt` applies to the separate wrapper entrypoint `streamlit_app/app.py`.

## 20.9 Community Cloud publication procedure

The following deployment observations come from Streamlit Community Cloud logs captured on 26 December 2026. They confirm repository configuration and dependency installation, but do not independently establish successful final application startup or parity with the current local working tree:

| Setting | Value |
|---|---|
| Repository | `cigdemsehitoglu/NYC-Urban-Mobility-and-City-Services-Intelligence` |
| Branch | `main` |
| App file path | `streamlit_app.py` |
| Python version | 3.14.11 (observed in Cloud logs on 26 December 2026) |
| Dependency file | Repository-root `requirements.txt` (confirmed in Cloud logs) |

The configured endpoint is [NYC Urban Mobility & City Services Intelligence](https://nyc-urban-mobility-and-city-services-intelligence.streamlit.app/). Cloud logs confirm the `main` branch, repository-root `streamlit_app.py` entrypoint, and root `requirements.txt` dependency source. The available log excerpt does not independently establish successful final application startup, deployed revision parity with the current local working tree, or runtime health of every route. The [Business Interview Studio](https://nyc-urban-mobility-and-city-services-intelligence.streamlit.app/business-interview-studio) remains a configured portfolio route whose current deployed revision is not independently verified.

The application status is **Cloud-configured; current deployed revision and runtime health not independently verified**. Repository cloning and dependency installation are not, by themselves, proof of successful application startup. This does not imply that local-only infrastructure or cloud warehouse experiments are deployed as services.

## 20.9 Application data and privacy boundary

The app must not require private warehouse credentials or local profile files to render its portfolio pages. Public assets are limited to reviewed aggregates, visualizations, documentation, and evidence outputs. Secrets remain in ignored local configuration and are not part of the app package.

---

# 21. Business Casebook, Presentations, and Interview Preparation

## 21.1 Executive Portfolio Brief

The executive brief summarizes:

- The urban mobility and service problem.
- Data sources and study scopes.
- Engineering architecture.
- Major data-quality controls.
- Cloud warehouse work.
- Analytics and BI products.
- Evidence-backed achievements and limitations.

## 21.2 Business Casebook

Ten case studies explain technical decisions in a business context. Each case connects the original problem, data/engineering approach, evidence, result, and limitations.

The casebook does not turn a technical validation metric into an unsupported financial or causal claim.

## 21.3 Questions & Answers

The 155-question catalogue is used as a traceability layer between a reviewer question and available evidence. It distinguishes supported, partial, not-yet-evidenced, and investigation-required answers.

## 21.4 Visual evidence library

The visual library includes 38 reviewed assets. It provides visual explanation and evidence for the dashboards, ETL, data quality, analytics, cloud work, and final deliverables.

## 21.5 Presentation package

The portfolio includes three presentation narratives, each supplied as PowerPoint and PDF:

1. End-to-end technical case study.
2. Business and interview Q&A.
3. Visual project showcase.

The presentations are separate deliverables and serve different audiences. The visual showcase emphasizes project evidence; the detailed case study explains the engineering lifecycle; the Q&A presentation supports interview discussion.

## 21.6 Interview Studio

The interview studio contains 15 role-focused questions and evidence-grounded answers:

- Five Data Engineer questions.
- Five Data Analyst questions.
- Five Business Analyst questions.

Answers should refer to project implementation and measured evidence, not inflated titles or unexecuted infrastructure.

---

# 22. R Analytics and Research Output Inventory

The repository contains versioned R analysis packages for the 2024 study:

| Analysis group | Recorded run | File count |
|---|---|---:|
| Core R analytics | `reports/r_analytics/2024/20261223T175147064Z/` | 16 |
| Advanced R analytics | `reports/r_analytics/advanced/2024/20261223T180224389Z/` | 23 |
| **Total** | | **39** |

These outputs complement the R scripts and analysis documentation. Report-specific values remain tied to their individual runs.

The rolling-origin weekday ARIMA result, the A/B simulation closeout, and the EDA outputs must be interpreted within their own study design and time window.

---

# 23. Jira and Confluence Delivery Packs

Jira and Confluence are included as project-delivery and knowledge-management deliverables.

## 23.1 Jira pack

The Jira documentation pack organizes project work into:

- Epics for project phases.
- Stories for engineering and analytics outcomes.
- Tasks and subtasks.
- Defects with reproducible evidence.
- Acceptance criteria connected to validation.
- Backlog and sprint-oriented planning material.
- Definition-of-Done expectations.

## 23.2 Confluence pack

The Confluence pack organizes:

- Architecture and data flow.
- Data dictionary and metric definitions.
- ETL and dbt operating notes.
- Snowflake and BigQuery implementation notes.
- Architecture decisions.
- Data-quality methodology.
- Research interpretation and limitations.
- Runbooks and recovery procedures.

## 23.3 Source-of-truth principle

The repository remains the version-controlled source of truth for code, reviewed technical documentation, and project evidence. The repository includes the Jira and Confluence packs; an external Atlassian workspace should only be called live after its import, configuration, and access have been verified.

---

# 24. Airflow Orchestration Design

Two Airflow DAG definitions are included:

- Annual TLC incremental Silver workflow.
- Q2 2024 city intelligence/dbt workflow.

The annual DAG is designed around Bronze inventory validation, incremental Silver processing, monitoring report generation, and monitoring validation.

The Q2 DAG is designed around Gold source validation, dbt source portability validation, and dbt execution.

Static checks covered Python compilation, DAG definitions, task sets and dependencies, schedules/retries, command/path contracts, and local preflight checks.

**Execution boundary:** Airflow scheduler deployment and real TaskInstance execution are not claimed. The DAG definitions are locally validated implementation artifacts, not an operational scheduler service.

---

# 25. GitHub Actions, Docker, Kubernetes, and CI Validation

## 25.1 CI architecture

The repository includes a GitHub Actions workflow definition for an ephemeral kind cluster on a GitHub-hosted Ubuntu runner.

The workflow is designed to validate ETL, container, Kubernetes, policy, and storage contracts and then execute synthetic integration workloads.

## 25.2 Docker definitions

Two Dockerfiles are included:

| Dockerfile | Intended workload |
|---|---|
| `docker/kubernetes/Dockerfile` | Incremental ETL recovery/integration test image |
| `docker/kubernetes/etl.Dockerfile` | ETL runtime image |

The designs use Python 3.12, pinned dependencies, non-root execution, and a restricted build context that excludes local data, `.venv`, Git metadata, secrets, and unrelated generated artifacts.

Static validation passed. Actual image build and container runtime execution are not claimed.

## 25.3 Kubernetes architecture

The Kubernetes materials include:

- Dedicated `nyc-mobility` namespace.
- Kustomize Base and `kind-ci` overlay.
- Fixture ETL configuration.
- Synthetic ETL Job.
- Separate integration-test Job.
- Dedicated ServiceAccount.
- ResourceQuota and LimitRange.
- Restricted Pod Security settings.
- Non-root execution.
- Read-only root filesystem.
- Dropped Linux capabilities.
- Bounded ephemeral and DuckDB scratch volumes.

The synthetic fixture uses the actual incremental ETL implementation against test data; it does not package the full annual real TLC dataset.

## 25.4 Security and governance controls

The prepared manifests include:

- Non-root UID/GID 10001.
- `RuntimeDefault` seccomp.
- No privilege escalation.
- Read-only root filesystem.
- Dropped Linux capabilities.
- Service-account token automount disabled.
- Resource governance limits.
- Negative admission fixtures.

## 25.5 Recorded local CI and infrastructure validation

| Validator / test | Result |
|---|---:|
| Kubernetes manifest validation | 32/32 PASS |
| Docker configuration validation | 19/19 PASS |
| Cross-file integration contract | 13/13 PASS |
| ETL Dockerfile validation | 21/21 PASS |
| ETL Kubernetes contract | 56/56 PASS |
| Resource governance contract | 56/56 PASS |
| Pod Security Admission contract | 17/17 PASS |
| Image supply-chain contract | 24/24 PASS |
| Cross-file Kubernetes CI contract | 62/62 PASS |
| Kustomize render validation | PASS |
| ETL recovery scenarios | 6/6 PASS |
| ETL runtime override integration | PASS |
| Local object-store contract | 12/12 PASS |

These checks establish local syntax, configuration, manifest, security-contract, Kustomize, and isolated test validation.

## 25.6 Remote execution boundary

The local results do not establish that:

- Docker images have been built and pushed.
- Trivy scanned a real built image.
- A kind cluster was created.
- Kubernetes API admission tests ran against a live API server.
- Kubernetes ETL Jobs completed.
- GitHub-hosted Actions completed a remote workflow.

The project does not label these as completed runtime deployments without a successful remote run and its retained evidence.

---

# 26. Local Object-Storage Contract

The repository contains a provider-neutral object-storage contract and a hardened filesystem-based test adapter.

## 26.1 Contract responsibilities

The contract defines operations for:

- Object metadata lookup.
- Reading object bytes.
- Conditional writes.
- Upload and download.
- Object listing.
- Object generation and checksum metadata.
- Create-only writes.
- Generation-matched writes.

## 26.2 Local implementation

The test adapter uses immutable content blobs and an atomically replaced metadata pointer. It includes path-key validation and local locking controls.

## 26.3 Test results

Twelve contract tests passed, covering read/write checksum preservation, create-only operations, generation matching, stale-generation rejection, upload/download integrity, prefix listing, path traversal rejection, corruption detection, interrupted metadata publication recovery, concurrency, and conflicting preconditions.

## 26.4 Scope boundary

The adapter is a completed local test implementation. It is not a production cloud object-storage service and is not connected to the active TLC ETL pipeline. No cloud bucket or provider adapter is claimed.

A future object-store provider implementation must use provider-native generation/ETag conditions, immutable/versioned objects, checksum validation, a commit/manifest publication protocol, retry controls, and concurrency-safe semantics. Local filesystem `os.replace` behavior must not be assumed to apply to cloud object storage.

---

# 27. Publication Safety and Portable Artifact Design

## 27.1 Credential protection

The publication rules exclude:

- `.env` files other than the reviewed empty `.env.example` template.
- `.secrets/` and `secrets/`.
- Private keys and certificate bundles.
- Local dbt profiles and user configuration.
- `.streamlit/secrets.toml`.
- Virtual environments and caches.
- Local DuckDB files and generated dbt runtime folders.
- ZIP archives and temporary backup directories.
- Unreviewed raw/processed data.

Credentials are never embedded in this documentation or the Streamlit application.

## 27.2 Portable manifests

The three BI manifests store paths relative to the project root. Their path convention explains how external source paths are represented. This removes local Windows project-root paths from published manifests and makes the reviewed export packages portable across repository clones.

## 27.3 Reviewed artifact allowlist

The public release intentionally includes selected Q2 Gold files, selected annual Gold files, reviewed BI exports, the referenced A/B simulation input files, R analytics reports, Streamlit assets, and selected cloud/validation reports.

This is a reviewed publication selection—not permission to publish every local `data/`, `reports/`, `backups/`, `secrets/`, or archive file.

## 27.4 Superseded assets

Superseded legacy reporting assets outside the final visualization stack are excluded by publication ignore rules and retained locally rather than deleted.

---

# 28. Final Implementation Status

The project is complete as a defined engineering, analytical, BI, and portfolio deliverable. The following table describes the actual state of each workstream and avoids treating prepared infrastructure as a running service.

| Workstream | Final status |
|---|---|
| Public-source acquisition and provenance | Implemented |
| Bronze source organization | Implemented and validated |
| DuckDB/PyArrow incremental Silver ETL | Implemented and validated |
| Annual TLC accepted/rejected reconciliation | Implemented and validated |
| ETL failure recovery and idempotency | Six scenarios passed |
| Spark annual-scale validation | Implemented; 70/70 regression checks passed |
| Spark vs DuckDB monthly parity | 12/12 months passed |
| Deequ annual validation | 384 constraints across 12/12 months; zero failures |
| Annual TLC Gold | Implemented; four fact products reconciled |
| Q2 integrated Gold | Seven datasets; 22,285 combined table rows |
| Local dbt Core | 14 models and seven sources |
| Snowflake warehouse | Implemented; ingestion, dbt, CDC, Dynamic Tables, recovery, performance and governance evidence |
| BigQuery Sandbox | Implemented; seven Landing tables and 14 dbt models |
| Latest BigQuery dbt test validation | 35/35 PASS; zero stored failures; test-only/no model build writes |
| R/Python EDA | Implemented |
| Statistical research | Implemented to documented report scope |
| Time-series analysis | Implemented; rolling-origin comparison documented |
| A/B simulation | Implemented as simulation/design validation; not a real-world randomized trial |
| Looker Studio | Published |
| Tableau Public | Published |
| Metabase | Portable local package completed; SQLite integrity passed |
| Streamlit application | 19 registered pages: 7 primary and 12 secondary/portfolio; local module renders passed; current Cloud revision pending verification |
| Streamlit local page-module renders | 19/19 PASS |
| Streamlit page declarations | 19/19 present; HTTP route health is not established by AppTest |
| Streamlit Community Cloud | Root entrypoint and root requirements confirmed by Cloud logs; current deployed revision and final runtime verification pending |
| Business casebook and Q&A | Ten case studies and 155-question catalogue |
| Visual evidence library | 38 reviewed assets |
| Presentations | Three PPTX and three PDF files |
| Interview Studio | 15 role-focused questions and answers |
| Jira / Confluence | Repository documentation/import packs prepared |
| Airflow | DAG definitions and static preflight validated; no scheduler runtime claim |
| Docker | Dockerfiles and static validators complete; no image runtime claim |
| Kubernetes | Manifests, Kustomize, governance, and local CI contracts validated; no live cluster execution claim |
| GitHub Actions | Workflow and local cross-file contracts validated; remote workflow run not claimed |
| Local object-store contract | 12/12 tests passed; no cloud storage backend |
| Visualization portable manifests | 3/3 valid; 49/49 output integrity checks passed |

---

# 29. Data, Research, and Operational Limitations

The project uses public datasets and inherits their limitations.

## 29.1 Data limitations

- Publisher schemas and historical data may change.
- Missing values may reflect source collection practices.
- Taxi trips do not represent all forms of urban mobility.
- 311 requests represent reported service needs, not every underlying service issue.
- Request creation and closure are different events.
- Special and unresolved geographic labels must remain separate.
- The single NOAA station does not represent every NYC microclimate.
- Aggregation can conceal individual variation.
- The Q2 study period is 91 days and is short for some long-term seasonal claims.

## 29.2 Statistical limitations

- Observational associations do not establish causal effects.
- A/B simulation output is not a real field experiment.
- Quasi-experimental estimates depend on assumptions and comparison design.
- Multiple hypothesis tests can increase false-positive risk.
- Time-series performance is specific to its forecast origin, evaluation windows, and selected series.
- Model error does not guarantee future performance.

## 29.3 Cloud and engineering limitations

- Snowflake Query Profile and metering measurements belong to small, specific workloads and time windows.
- Missing query attribution is not proof of zero compute cost.
- BigQuery/Snowflake mart row-count parity is not full row-value parity.
- Static Kubernetes validation does not prove live API-server execution.
- Local CI contract tests do not prove a successful GitHub-hosted workflow.
- The local object-store adapter does not establish cloud-provider object-store semantics.
- An application that passes local Streamlit tests is not automatically a publicly deployed Cloud application.

## 29.4 Publication limitations

Only reviewed and allowlisted artifacts belong in the public GitHub release. Local profiles, credentials, source archives, temporary backups, unreviewed raw data, runtime databases, and secret-bearing configuration remain excluded.

---

# 30. Documentation and Evidence Navigation

The following documents provide deeper technical detail. A linked file should be included in a public release only after its path is verified in the selected publication set.

## 30.1 Core project documentation

1. `README.md` — Public project overview and navigation.
2. `README_DETAILED.md` — Detailed architecture, engineering methodology, implementation evidence, and delivery status.
3. `docs/PROJECT_STRUCTURE.md` — Repository organization.
4. `docs/ARCHITECTURE.md` — System architecture.
5. `docs/DATA_SOURCES.md` — Source provenance.
6. `docs/DATA_DICTIONARY.md` — Data definitions.
7. `docs/LIMITATIONS.md` — Analytical and data limitations.

## 30.2 Engineering and data quality

8. `docs/etl/README.md` — ETL methodology.
9. `docs/etl/pipeline_observability.md` — Incremental pipeline and monitoring evidence.
10. `docs/validation/README.md` — Validation approach.
11. `docs/advanced_data_quality/README.md` — Advanced quality methodology.
12. `dbt/README.md` — dbt transformations, tests, and execution.
13. [kubernetes/README.md](kubernetes/README.md) — Kubernetes implementation and CI design.
14. `kubernetes/docs/` — Security, governance, storage, and operational evidence.

## 30.3 Analytics and research

15. `docs/eda/README.md` — EDA methodology and outputs.
16. `docs/intelligence_research/README.md` — Research methodology and interpretation.
17. `R/` — Reproducible R analysis scripts.
18. `reports/r_analytics/` — Versioned R analytical outputs.
19. `analytics/experimentation/ab_testing/` — A/B simulation and design-validation package.

## 30.4 Cloud warehousing

20. `docs/cloud_warehouse/snowflake/README.md` — Snowflake implementation and evidence.
21. `docs/cloud_warehouse/bigquery/README.md` — BigQuery Sandbox implementation and validation.
22. `reports/warehouse_validation/bigquery/` — BigQuery validation outputs.
23. `reports/cloud_warehouse/` — Cloud ingestion and model evidence.

## 30.5 BI, Streamlit, and business communication

24. `docs/streamlit/README.md` — Streamlit application architecture and usage.
25. `docs/streamlit/QUESTION_CATALOG.md` — Question catalogue.
26. `docs/streamlit/METRIC_CATALOG.md` — Metric definitions and interpretation rules.
27. `docs/streamlit/IMPLEMENTATION_STATUS.md` — Streamlit implementation evidence.
28. `analytics/visualization/lookerstudio/` — Looker Studio export preparation.
29. `analytics/visualization/tableau/` — Tableau export preparation.
30. `analytics/visualization/metabase/` — Metabase export preparation.
31. `data/exports/visualization/` — Portable BI export packages and manifests.
32. `docs/visualization_review/` — Dashboard review documentation and selected evidence.
33. `streamlit_app/` — Streamlit page modules and business communication assets.
34. `documentation/jira/` — Jira documentation/import pack.
35. `documentation/confluence/` — Confluence documentation/import pack.

---

# 31. Final Engineering and Research Principle

> Reliable analytical outcomes begin with traceable sources, controlled transformations, explicit data quality, validated models, reproducible research, governed cloud access, and honest communication of limitations.

This project is designed to demonstrate a complete practical workflow—not a list of tools. Each component has a defined role. Each validation result is tied to a scope. Each cloud or BI product is described according to its actual deployment state. Each analytical conclusion is constrained by the data and research design that support it.

The core engineering and analytical deliverables are implemented and validated: annual TLC processing, cross-engine validation, Q2 Gold analytics, dbt models, quality controls, cloud warehouse work, R research, BI products, and the 19-page Streamlit application (7 primary and 12 secondary/portfolio pages).

The final public release step is controlled separately from local completion. Streamlit Community Cloud logs confirm the repository-root `streamlit_app.py` entrypoint and root `requirements.txt` dependency source, but the latest local revision and final application runtime are not independently verified as deployed. GitHub-hosted CI, Docker image execution, live Airflow scheduling, and live Kubernetes execution are not represented as operational services without corresponding runtime evidence.

The result is a completed, evidence-based portfolio project with a reproducible engineering foundation, documented analytical products, business-facing communication, and a clear distinction between what has been implemented, what has been published, and what has only been statically validated.

## Kubernetes Architecture and Rationale

Kubernetes provides workload orchestration, declarative configuration, resource governance, and a repeatable execution contract for containerized ETL integration workloads. See [Why Kubernetes is used](kubernetes/WHY_KUBERNETES.md) for the architecture, design rationale, and validation boundaries.
