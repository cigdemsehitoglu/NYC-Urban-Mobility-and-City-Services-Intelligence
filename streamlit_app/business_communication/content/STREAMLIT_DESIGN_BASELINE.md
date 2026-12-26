# Streamlit Application — NYC Urban Mobility & City Services Intelligence

**Document status:** Application design and documentation baseline  
**Last reviewed:** 24 December 2026  
**Historical application status (24 December 2026):** Planned - no Streamlit application code or installed Streamlit package was found in the inspected project environment at that time.

**Superseding implementation note (26 December 2026):** The application has since been implemented locally. Its current structure contains 7 primary navigation pages and 12 secondary/portfolio pages (19 registered page routes). The 19 page-module renders and 25 selected AppTest regression checks passed locally. The current Community Cloud revision and final runtime health have not been independently verified.

## 1. Purpose

The Streamlit application is the interactive explanation and investigation layer for the complete **NYC Urban Mobility & City Services Intelligence** project. It must explain both the analytical findings and the engineering work that produced the data.

It is not intended to reproduce the existing Looker Studio pages or Tableau dashboards. Those products focus on visual reporting. Streamlit should provide the deeper project narrative, exploratory controls, data-quality investigations, reproducible calculations, method explanations, implementation evidence, and a searchable research-question catalogue.

A user should be able to understand:

- What the project set out to solve and what it actually delivered.
- Which public sources were used, when, and for what analytical purpose.
- How the annual 2024 TLC pipeline processed more than 41 million input records.
- How Bronze, Silver, and Q2 Gold products differ.
- Which quality controls passed, which records were rejected, and which anomalies remain under investigation.
- Where taxi activity is concentrated and how it changes by date, hour, weekday, borough, and pickup zone.
- What the 311 dataset says about reported municipal service demand and closure cohorts.
- What can and cannot be inferred from NOAA weather comparisons.
- Which statistical methods were actually executed and where their exact results are stored.
- What was validated in DuckDB, dbt, Snowflake, and BigQuery.
- Which orchestration, container, CI, project-management, and BI deliverables are complete, partial, or planned.

## 2. Evidence and status rules

The application must distinguish **implemented**, **executed**, **validated**, **configured**, **planned**, and **under investigation**. These terms are not interchangeable.

1. A README, design, requirements entry, SQL file, manifest, DAG, or Dockerfile is not proof of successful runtime execution.
2. A local static validator is not proof of a remote GitHub Actions run or live Kubernetes execution.
3. A dbt test run is not necessarily a dbt build. Display the exact command and execution date.
4. A row-count match is not proof of column-level or row-value parity.
5. A historical result is a dated execution snapshot, not a permanent source-data property.
6. Every key metric must have a defined source, grain, filter, formula, and validation reference.
7. Missing evidence must be shown as **Not evidenced**, not silently interpreted as a pass.
8. Observational association must never be presented as causal impact.

The detailed technical README currently available in the project records evidence through 22 December 2026. Later work recorded in the project conversation includes Deequ annual quality validation and completed Looker Studio and Tableau reporting. The application must use the current local reports, scripts, manifests, and project files to verify those later items before publishing their final evidence details.

## 3. Two data scopes that must remain separate

### 3.1 Annual TLC 2024 engineering scope

The annual workflow uses 12 monthly 2024 Yellow Taxi Parquet files.

| Processing measure | Recorded snapshot |
|---|---:|
| Input records | 41,169,720 |
| Accepted records | 41,155,980 |
| Rejected records | 13,740 |
| Input files | 12 monthly files |
| Silver Parquet outputs | 24 (accepted and rejected per month) |
| Parquet integrity | 24/24 passed in the recorded monitoring snapshot |

The accepted and rejected totals reconcile to the recorded input total. These counts describe the annual ETL run; they are not Q2 Gold row counts and should not be described as unique passengers or trips without a precise source definition.

### 3.2 Integrated Q2 2024 analytical scope

The common analytical period is **1 April–30 June 2024 inclusive (91 calendar days)**. It combines TLC, NYC 311, and NOAA observations.

| Gold dataset | Recorded rows | Grain / role |
|---|---:|---|
| `dim_borough` | 6 | Borough/geographic reference |
| `dim_date` | 91 | Calendar date |
| `dim_zone` | 265 | TLC taxi-zone reference |
| `fact_311_daily_borough` | 545 | Request date × borough |
| `fact_tlc_daily` | 91 | Date-level taxi activity |
| `fact_tlc_zone_daily` | 21,196 | Date × pickup-zone activity |
| `fact_weather_daily` | 91 | Date-level NOAA observations |
| **Total Gold rows** | **22,285** | Sum of the seven Gold files; not trip count |

The app must label the date scope and grain whenever it displays a result. It must never mix the annual Silver record totals with the 22,285 Gold table rows.

## 4. Recommended application navigation

Use one multi-page application with a persistent navigation menu. The pages below are analytical modules, not separate duplicated dashboards.

### 4.1 Project Overview

**Purpose:** Tell the project story and establish its verified scope.

Include:
- Project goal and architecture overview.
- Annual TLC versus Q2 integrated scope.
- Source inventory and high-level data flow.
- Main implementation milestones.
- Completion-status summary.
- A visible distinction between facts, interpretations, and planned work.

Recommended visuals: project data-flow diagram, milestone/status timeline, compact source coverage panel, and a small set of accurately defined KPI cards.

### 4.2 Ask the Project

**Purpose:** Make project knowledge discoverable.

Provide:
- Searchable questions grouped by project domain.
- Suggested questions and key terms.
- Direct answers backed by parameterized SQL, documented metrics, or evidence-register entries.
- Links to the exact repository documentation and report paths.
- A clear “not yet evidenced” answer when the requested result is not available.

The first release should be a controlled question-and-answer catalogue, not an unrestricted generative chatbot. Arbitrary natural-language answering would require an explicitly designed retrieval/LLM layer, permission controls, prompt-injection handling, query validation, and evidence citations. Do not imply that such a layer exists until it is implemented and tested.

### 4.3 Data Sources & Dictionary

**Purpose:** Explain the origin, scope, structure, and meaning of the data.

For each source show:
- Publisher and official dataset name.
- Source URL, dataset identifier, and retrieval date when recorded.
- File format, coverage, and data period.
- Table grain, primary/business keys, and important fields.
- License/attribution note and known limitations.
- Raw, Silver, Gold, and mart locations where applicable.
- A searchable field dictionary with data type, definition, unit, allowed values, and null semantics.

Sources currently in the core study are TLC Yellow Taxi, NYC Open Data 311 Service Requests, and NOAA NCEI. EPA Air Quality System/AQI is a future integration unless source files, provenance, and validation evidence are found in the current repository.

### 4.4 Data Engineering — 41M Pipeline

**Purpose:** Explain how the annual TLC dataset became reliable analytical outputs.

Show the processing stages:
1. Bronze inventory and source manifest.
2. Source/schema profiling and provenance checks.
3. Incremental Silver transformation using DuckDB and PyArrow/Parquet.
4. Accepted/rejected record separation and reject-reason documentation.
5. Idempotency and checksum-based unchanged-source detection.
6. Failure/retry/recovery behavior.
7. Pipeline monitoring and generated run summaries.
8. Q2 Gold construction as a distinct downstream analytical scope.

Display input, accepted, rejected, percentages, monthly counts, file-integrity outcomes, run history, recovery-scenario results, and processing configuration only when the supporting report exists.

Do not describe PySpark as the active annual ETL engine. The project README records a local Windows/JDK Spark smoke test, while DuckDB and PyArrow power the active Silver pipeline.

### 4.5 Data Quality & Observability

**Purpose:** Make quality measurable, explain anomalies, and show their disposition.

Organize controls into:
- Schema and type validity.
- Completeness and missingness.
- Uniqueness and duplicate business keys.
- Referential integrity.
- Temporal continuity and date coverage.
- Geographic validity and special-zone preservation.
- Numeric/business-rule checks.
- Accepted/rejected reconciliation.
- Source-to-target and cross-platform reconciliation.
- File integrity and checksum validation.
- Pipeline execution and observability.

Every issue needs a status: `PASS`, `FAIL`, `SOURCE_REVIEW`, `UNDER_INVESTIGATION`, `NOT_RUN`, or `NOT_APPLICABLE`. Display the rule, observed value, expected value, affected records, source layer, owner/action, and evidence path.

The following issues must be visible as investigation items rather than hidden:
- A 56-record difference has been observed between the annual Silver accepted total (41,155,980) and a zone-day aggregate total previously reported as 41,155,924. Its cause is not yet established. Investigate grain, filters, null/special zones, deduplication, and reconciliation scope before classifying it.
- Seventeen negative `AVG_FARE` rows were documented in the zone-level Bronze source and preserved for source review; do not claim the transformations created them.
- Zone-level `AmountPerMile` outliers require denominator, geography, rate-code, and sample-size review.
- Validate that one row per `(calendar_date, pickup_location_id)` exists before interpreting a row count as active days.

The later Deequ annual quality-contract work should be added from its current local reports and scripts. Do not reuse the older README's “planned” label if the current annual Deequ reports verify the subsequent completed runs. Great Expectations, Soda, and Pandera should remain unimplemented unless the current repository contains actual executed suites and evidence.

### 4.6 Urban Mobility Intelligence

**Purpose:** Explore spatial, temporal, and economic taxi patterns.

Subsections:
- Demand overview and daily trends.
- Hour-of-day and weekday/weekend demand.
- Pickup-zone and borough activity.
- Zone-level active days and concentration.
- Trip distance, fare, tips, tolls, surcharges, and total amount.
- Payment mix and rate-code patterns.
- Outliers, sample-size warnings, and data-quality filters.

Use year/quarter selectors only when the selected source covers the requested period. The 2024 annual zone-day file and Q2 Gold zone-day file must not be silently interchanged.

### 4.7 311 & City Services

**Purpose:** Explain reported service demand, category mix, borough differences, and closure behavior.

Include:
- Daily request volume.
- Borough distribution and time trends.
- Complaint category ranking.
- Closed/unclosed counts.
- Creation-cohort closure rate with its definition.
- Category/borough drill-downs where the data supports them.

Always distinguish request creation date from closure date. A cohort closure rate is not a same-day closure rate and must not be described as one.

### 4.8 Weather & Environment

**Purpose:** Show what environmental comparisons can be supported by the available data.

Current core source: NOAA station `GHCND:USW00094728`, with daily weather observations over the Q2 analysis period. Display station identity and the one-station limitation prominently.

Potential analyses include daily temperature/precipitation, taxi-volume comparisons, and 311-volume comparisons. Use scatterplots, time-series overlays, and correlation summaries with clear date alignment and sample sizes. Do not infer causation from correlation.

EPA AQI and pollutant data (for example PM2.5, ozone, and NO2) must not appear as actual project findings until the files are acquired, provenance is documented, and measurement/site aggregation is validated.

### 4.9 Statistical Research

**Purpose:** Explain the actual analytical method and its evidence, not merely display a p-value.

Each research result must include:
- Research question and hypothesis.
- Unit of observation and analysis window.
- Outcome and explanatory variables.
- Inclusion/exclusion and missing-data rules.
- Method and reason for selection.
- Assumption/diagnostic checks.
- Sample size and degrees of freedom when applicable.
- Test statistic, p-value, effect size, and confidence interval where available.
- Multiple-testing treatment.
- Interpretation, practical relevance, and limitations.
- Exact script/report path and execution date.

Welch tests, rank tests, ANOVA/Kruskal-Wallis, chi-square/Fisher, Pearson/Spearman, regression, decomposition, ARIMA/ETS, and other methods are method families described in the documentation. Do not state that every method was executed. Read the versioned R scripts and reports to determine the actual executed subset and results.

The 91-day Q2 series is a short observation window for long-term seasonal claims. Randomized A/B testing is not supported by historical observational records unless a real assignment design is separately established. Quasi-experimental analysis requires a real intervention and credible comparison assumptions.

### 4.10 Cloud & Engineering Delivery

**Purpose:** Explain implemented cloud work and distinguish it from prepared deployment assets.

Snowflake topics:
- Gold ingestion and SHA-256 round-trip validation.
- Landing, dbt staging/intermediate/marts.
- Source/target reconciliation and tests.
- Streams/Tasks/CDC laboratory.
- Dynamic Tables and refresh evidence.
- Time Travel, zero-copy clone, and recovery.
- Roles, governance tags, masking, row access, and Secure View.
- Query Profile, warehouse load, and cost/resource monitoring.

BigQuery topics:
- Sandbox location and seven Landing sources.
- Fourteen dbt models and test evidence.
- Dry-run and materialization distinction.
- Mart row-count parity.
- Outstanding column/type/null/key/row-value parity.
- Latest test-only runs must not be represented as a fresh build if no build was executed.

Delivery status topics:
- Airflow DAG definitions and static preflight versus runtime deployment.
- Dockerfiles and static validation versus actual image builds.
- Kubernetes manifests/Kustomize/security contracts versus live kind/API execution.
- GitHub Actions local CI contract checks versus remote workflow execution.
- Local storage adapter tests versus production cloud object storage.
- Git initialization versus committed/published repository.
- Looker Studio and Tableau reports, with links/screenshots/backup evidence when available.
- Power BI as a planned final phase until its semantic model and reports are built and validated.

## 5. Standard answer layout

Every question page or answer panel should follow this sequence:

1. **Direct answer** — one or two sentences that answer the question.
2. **Evidence** — KPI(s), chart, table, or test result.
3. **How it was produced** — source table, processing step, SQL or formula, grain, and filter.
4. **Interpretation** — what the evidence supports.
5. **Caveat** — what the evidence does not support.
6. **Traceability** — README, script, report, run ID, and source URL where known.

Do not show a graph without explaining its metric, sample, unit, or time filter.

## 6. Visual and interaction standards

- Use a restrained, consistent visual system and clear typographic hierarchy.
- Use KPI cards for a few high-value metrics, not as decoration.
- Prefer line charts for time series, ranked bars for categories, heatmaps for hour/day patterns, choropleths for geographic rates/volumes, histograms/boxplots for distributions, and scatterplots for relationships.
- Make units visible in titles or axis labels (for example, `Trips`, `USD`, `Miles`, `Requests`, `%`, `USD per mile`).
- Include sample size (`n`), active filters, date window, and data grain beside the visualization.
- Use tooltips to expose exact values and definitions.
- Annotate known anomalies and low-sample zones.
- Avoid 3D charts, overloaded legends, misleading dual axes, and unlabeled percentages.
- Provide a table or downloadable filtered extract when it improves traceability.
- Keep source records immutable; do not write to raw, Silver, or Gold folders from the application.

## 7. Performance and technical architecture

The annual TLC data contains more than 41 million records. The app must not load all annual raw or Silver records into Pandas at once.

Preferred first-release design:
- Streamlit multipage app.
- DuckDB SQL over Parquet for large-table filtering and aggregation.
- Pandas only for bounded query results and chart-ready aggregates.
- Plotly for interactive analytical charts.
- GeoPandas/Plotly maps only where the zone geometry and coordinate reference system have been validated.
- `st.cache_data` for deterministic read-only query outputs with explicit cache keys and refresh controls.
- Parameterized queries and validated filter inputs.
- A read-only connection mode for local analytical databases wherever feasible.
- A configuration module for paths; no hard-coded personal paths scattered across pages.
- No credential values in source code or logs.

Potential structure:

```text
app/
  Home.py
  pages/
    01_Ask_the_Project.py
    02_Data_Sources_and_Dictionary.py
    03_Data_Engineering.py
    04_Data_Quality.py
    05_Urban_Mobility.py
    06_City_Services_and_Weather.py
    07_Statistical_Research.py
    08_Cloud_and_Delivery.py
  components/
    answer_panel.py
    evidence_panel.py
    filters.py
    charts.py
    status_badges.py
  data_access/
    duckdb_client.py
    source_registry.py
    report_registry.py
  config/
    settings.py
  catalog/
    questions.yml
    metrics.yml
    evidence.yml
  tests/
    test_metrics.py
    test_question_registry.py
    test_data_access.py
```

This is a proposed structure, not a claim that these files already exist.

## 8. Evidence registry and source-of-truth precedence

Use this precedence when the app assembles project status and findings:

1. Current machine-readable run reports, test results, manifests, and validated data outputs.
2. Current implementation code and configuration, matched to the run evidence.
3. Current domain-specific README/runbook.
4. `README_DETAILED.md` and root `README.md`.
5. Conversation notes as a pointer to later work that still needs local artifact verification.

A source registry should record `source_id`, `source_name`, `publisher`, `url`, `retrieved_at`, `license_note`, `coverage_start`, `coverage_end`, `file_path`, `checksum`, `schema_version`, and `status` where known.

An evidence registry should record `evidence_id`, `domain`, `claim`, `status`, `execution_date`, `command_or_script`, `input_version`, `output_path`, `result_summary`, and `limitations`.

The app should show an “evidence last refreshed” timestamp. If a report is absent or stale, display that state explicitly.

## 9. Testing and acceptance criteria

The first release is acceptable only when:

- The app starts in the documented local environment.
- Every visible page has a concise purpose and working navigation.
- Each published KPI matches an independent SQL validation query.
- Annual TLC and Q2 Gold scopes cannot be accidentally mixed.
- Zone-day `ActiveDays` is based on a verified unique zone/date grain or an explicit distinct-date count.
- The 56-record annual reconciliation difference is visible as unresolved until its cause is proven.
- Zone 1/EWR and low-sample zones are not presented as ordinary borough rankings or as profitability conclusions.
- Every statistical result points to an actual executed report and includes method/assumption/limitation details.
- Not-implemented components are visibly distinguished from validated ones.
- No app interaction writes to raw/Silver/Gold source files or executes warehouse DDL.
- Tests cover formulas, date filtering, grouping grain, null handling, and question-to-evidence mappings.
- Large Parquet queries are pushed down to DuckDB and return bounded result sets.

## 10. Implementation phases

1. **Evidence inventory:** reconcile current readmes, scripts, report JSON/CSV files, manifests, and dashboard artifacts.
2. **Data access foundation:** create path configuration, DuckDB read-only access, source/evidence registries, and metric tests.
3. **Project narrative:** implement Overview, Ask the Project, Data Sources, and Engineering pages.
4. **Analytical modules:** implement Data Quality, Mobility, 311/Weather, and Statistical Research.
5. **Cloud and delivery pages:** populate Snowflake, BigQuery, Airflow, Docker, Kubernetes, CI, storage, Git, and BI status from evidence.
6. **Visual polish and validation:** cross-check every KPI, test filters, document setup, and update root README files.

Do not install dependencies, overwrite local documents, or alter existing project datasets as part of the documentation-only phase.

## 11. Related project documentation

The app should link to the existing repository documents, including:

- `README.md`
- `README_DETAILED.md`
- `docs/ARCHITECTURE.md`
- `docs/etl/README.md`
- `docs/validation/README.md`
- `docs/advanced_data_quality/README.md`
- `docs/eda/README.md`
- `docs/intelligence_research/README.md`
- `docs/gold_model/README.md`
- `docs/technical/README.md`
- `docs/cloud_warehouse/README.md`
- `docs/cloud_warehouse/snowflake/README.md`
- `docs/cloud_warehouse/bigquery/README.md` (verify presence before linking)
- `docs/spark/README.md`
- `docs/spark/performance/README.md`
- `docs/r_analytics/README.md`
- `dbt/README.md` (verify presence before linking)
- `kubernetes/README.md` (verify presence before linking)

The app must not assume every recommended path exists. Build its navigation from the actual repository inventory and report missing documents as missing.
