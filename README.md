# NYC Urban Mobility & City Services Intelligence

**A multi-source data engineering, cloud data warehousing, statistical analytics, and urban intelligence project.**

## 1. Project Overview

NYC Urban Mobility & City Services Intelligence integrates public transportation, municipal service-request, and weather datasets to develop a reproducible analytical environment for urban mobility and city-service research.

The project combines data engineering, data quality, SQL-based analytical modeling, statistical research, and business intelligence.

Its primary objective is to transform heterogeneous public datasets into reliable analytical products and investigate temporal, geographic, and cross-source patterns using evidence-based methods.

### Research Domains

- NYC Yellow Taxi mobility and demand patterns.
- NYC 311 service-request activity and borough-level comparisons.
- Weather observations and environmental variation.
- Integrated mobility, municipal service, and weather analysis.

## 2. Study Scope and Data Sources

The integrated analytical study covers Q2 2024.

| Parameter | Definition |
|---|---|
| Integrated study period | April 1 – June 30, 2024 |
| Calendar days | 91 |
| Mobility source | NYC Yellow Taxi |
| Municipal service source | NYC 311 |
| Weather source | NOAA NCEI |
| Weather station | GHCND:USW00094728 |
| Geographic reference | NYC Taxi Zone Lookup |

**Important scope distinction:** The TLC data-engineering pipeline retains annual 2024 coverage, while the integrated TLC–311–NOAA analytical outputs use the common Q2 2024 period.

The two processing scopes are maintained separately.

## 3. Data Engineering Architecture

The project follows a layered data architecture:

```text
Public Data Sources
        |
        v
Python Data Ingestion
        |
        v
      BRONZE
        |
        v
      SILVER
        |
        v
       GOLD
        |
        v
    DuckDB + dbt
        |
        v
Staging / Intermediate / Marts
        |
        v
Exploratory Data Analysis
        |
        v
Statistical Research
        |
        v
Advanced Analytics
        |
        v
      Power BI
```

### Data Layers

| Layer | Responsibility | Implementation |
|---|---|---|
| Bronze | Source-oriented data preservation | Implemented |
| Silver | Standardization, transformation, and validation | Implemented |
| Gold | Integrated analytical datasets | Implemented |
| dbt | SQL transformations, tests, documentation, and lineage | Implemented and validated |

The active TLC incremental Silver pipeline uses DuckDB and PyArrow. PySpark is not currently part of the validated execution workflow.

## 4. Current Implementation

### Incremental TLC Pipeline

The annual 2024 TLC pipeline currently processes 12 monthly Parquet source files.

Latest recorded processing evidence:

| Metric | Result |
|---|---:|
| Input records | 41,169,720 |
| Accepted records | 41,155,980 |
| Rejected records | 13,740 |
| Monthly source files | 12 |

The pipeline includes:

- SHA-256 source checksums.
- Incremental processing and idempotent reruns.
- Accepted and rejected record separation.
- Schema fingerprinting.
- Manifest-based processing history.
- JSONL execution logging.
- Failure recovery and staging cleanup.

### dbt Analytical Modeling

The current dbt project uses dbt Core and dbt-duckdb.

| Component | Count |
|---|---:|
| Gold sources | 7 |
| Staging models | 7 |
| Intermediate models | 4 |
| Analytical marts | 3 |
| Data tests | 34 |

Current analytical marts:

- `mart_daily_mobility_weather`
- `mart_borough_311_service`
- `mart_zone_activity_quarterly`

Latest recorded validation includes 34 successful data tests and 48 successful dbt build nodes.

### Pipeline Monitoring

A separate monitoring workflow validates execution history, manifests, and Parquet outputs.

Latest recorded monitoring evidence:

- 2 pipeline runs summarized.
- 12 monthly manifest entries.
- 24 Parquet files validated.
- 48 manifest validation flags passed.
- 0 failed Parquet validations.

## 5. Technology Stack

| Area | Technology | Status |
|---|---|---|
| Data processing | Python, Pandas | Implemented |
| Parquet processing | PyArrow | Implemented |
| Local analytical warehouse | DuckDB | Implemented |
| Storage | Parquet | Implemented |
| Transformation | dbt Core, dbt-duckdb, SQL | Implemented |
| Data validation | Python, SQL, dbt tests | Implemented |
| Workflow orchestration | Apache Airflow | DAG design and static validation |
| CI automation | GitHub Actions | Workflow prepared; remote execution pending |
| Cloud warehouse | Snowflake | Planned |
| Comparative warehouse | BigQuery | Planned |
| Advanced data quality | Great Expectations, Soda | Planned |
| Statistical analysis | R | Planned |
| Predictive modeling | Scikit-learn | Planned |
| Business intelligence | Power BI, DAX | Planned |

## 6. Exploratory Data Analysis

EDA will be conducted after the core data-engineering and validation work.

Planned investigations include:

- Descriptive statistics and distributions.
- Missing-value and outlier analysis.
- Temporal demand patterns.
- Weekday and weekend comparisons.
- Geographic and borough-level patterns.
- Mobility and weather relationships.
- Municipal service-request distributions.
- Cross-source exploratory relationships.

R will be used for statistical exploration, visual analysis, and reproducible analytical reporting.

## 7. Statistical Research and Hypothesis Testing

The statistical research phase will use R and, where appropriate, Python.

Potential methods include:

- Welch's t-test.
- Mann–Whitney U test.
- ANOVA and Kruskal–Wallis test.
- Chi-square and Fisher's exact tests.
- Pearson and Spearman correlation.
- Confidence intervals and effect-size estimation.
- Regression and time-series analysis.

Tests will be selected according to variable types, distributions, independence assumptions, sample sizes, and temporal structure.

R code will also be validated using automated tests, including `testthat`, where appropriate.

Software tests and statistical hypothesis tests will be treated as separate validation activities.

## 8. A/B Testing and Experimental Design

A/B testing is an important planned component of the advanced analytics phase, but it must be applied where a genuine experimental design is possible.

The historical TLC, 311, and NOAA datasets are observational. They do not independently provide randomized treatment and control assignments. Therefore, comparing two boroughs, months, zones, or complaint categories does not automatically constitute an A/B test.

### Recommended A/B Testing Applications

**1. Power BI dashboard usability experiment**

This is the most practical first A/B testing application within the project.

Two dashboard designs will be compared:

- Group A: baseline dashboard design.
- Group B: redesigned dashboard with improved visual hierarchy and KPI presentation.

Participants will be randomly assigned to one version and asked to complete equivalent analytical tasks.

Potential outcome measures:

- Task completion rate.
- Task completion time.
- Interpretation accuracy.
- User error rate.

R will be used to compare outcomes using appropriate statistical tests, confidence intervals, and effect sizes.

**2. NYC 311 reporting or service-routing intervention**

A future controlled pilot could compare:

- Group A: existing reporting guidance.
- Group B: improved complaint-category guidance or reporting workflow.

Potential outcomes include first-time correct categorization, routing accuracy, reassignment frequency, and reporting errors.

This requires an authorized experiment, valid random assignment, and anonymized treatment-exposure and outcome data. Existing public 311 records alone are insufficient.

### Research Design Alternatives

Where randomization is unavailable, a real and documented intervention may support a quasi-experimental design.

Depending on the available data and assumptions, potential methods include:

- Difference-in-Differences.
- Interrupted Time Series.
- Matched comparison groups.

No causal conclusions will be drawn from simple observational correlations.

## 9. Advanced Analytics and Predictive Modeling

Predictive modeling will be introduced only when a clear analytical target and sufficient data are available.

Potential applications include:

- Daily mobility demand estimation.
- Time-dependent activity analysis.
- Interpretable baseline models.
- Decision Tree modeling.

Model development will include chronological validation where appropriate, baseline comparisons, performance evaluation, and interpretation of limitations.

## 10. Cloud Data Warehousing

Snowflake is the primary planned cloud warehouse.

BigQuery will be used for a limited comparative implementation.

The comparison may cover:

- Data loading.
- SQL transformations.
- Analytical queries.
- Storage and compute behavior.
- Query performance and cost considerations.

Neither platform will be described as deployed until its integration has been implemented and validated.

## 11. Final Business Intelligence

Power BI is the final reporting stage.

Planned dashboard areas:

- **Mobility Intelligence:** taxi activity, trip patterns, fares, and geographic distribution.
- **City Services Intelligence:** 311 demand, borough comparisons, and closure indicators.
- **Weather Intelligence:** temperature and precipitation patterns.
- **Integrated Urban Intelligence:** cross-source analytical findings.

The final semantic model will include documented relationships, table grains, DAX measures, and KPI definitions.

## 12. Engineering, Quality, and Reproducibility

The project emphasizes:

- Source preservation and provenance.
- Reproducible transformations.
- Explicit data-quality rules.
- Incremental and idempotent processing.
- Automated code validation.
- Workflow monitoring.
- SQL documentation and lineage.
- Version control and CI automation.
- Transparent research assumptions and limitations.

Existing source data and validated outputs must not be overwritten without appropriate safeguards and review.

## 13. Project Status and Roadmap

| Phase | Scope | Status |
|---|---|---|
| Data ingestion | Public source acquisition | Implemented |
| Bronze | Source inventory and profiling | Implemented |
| Silver | DuckDB and PyArrow ETL | Implemented |
| Gold | Integrated analytical datasets | Implemented |
| dbt Core | Models, tests, documentation, lineage | Implemented and validated |
| Pipeline monitoring | Execution history and output validation | Implemented |
| Airflow | DAG design and static validation | Implemented; runtime pending |
| GitHub Actions | CI workflow and local validation | Prepared; remote execution pending |
| Advanced data quality | Great Expectations and Soda | Planned |
| R / EDA | Exploratory and descriptive analysis | Planned |
| R / Statistics | Hypothesis testing and time-series research | Planned |
| Experimental research | A/B testing and justified quasi-experiments | Planned |
| Snowflake | Primary cloud warehouse | Planned |
| BigQuery | Comparative warehouse implementation | Planned |
| Predictive analytics | Scikit-learn and interpretable modeling | Planned |
| Power BI | Semantic model, DAX, dashboards | Planned |

## 14. Documentation

Further technical details are available in:

- `README_DETAILED.md` — Detailed technical architecture and methodology.
- `docs/ARCHITECTURE.md` — System architecture.
- `docs/DATA_SOURCES.md` — Source provenance.
- `docs/DATA_DICTIONARY.md` — Data definitions.
- `docs/LIMITATIONS.md` — Data limitations.
- `docs/etl/README.md` — ETL methodology.
- `docs/etl/pipeline_observability.md` — Pipeline monitoring.
- `docs/eda/README.md` — EDA methodology.
- `docs/intelligence_research/README.md` — Research methodology.
- `dbt/README.md` — dbt implementation.

---

**Project principle:** Build reliable data foundations, validate every transformation, apply appropriate statistical methods, and make analytical and causal claims only when supported by evidence.