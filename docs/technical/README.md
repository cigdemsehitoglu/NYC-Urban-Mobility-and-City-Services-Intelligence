# Technical Architecture and Tooling

## 1. Runtime design

The MVP is intended to run on a single Codespaces/Linux or local development machine. PySpark is used as a local ETL engine. No cluster manager, orchestrator, container platform, or production deployment is required.

## 2. Technology responsibilities

| Technology | Used for | Not used for |
|---|---|---|
| Python | API ingestion, orchestration, validation, profiling, model preparation | Downloading entire source archives |
| Socrata SODA/SoQL | Source-side date filters, grouping, counts, small aggregate responses | Local raw-record storage |
| NOAA CDO API | Daily observations for one station and three data types | Multi-station weather modeling |
| Parquet | Compact Bronze/Silver/Gold analytical files | Long-term raw archive storage |
| PySpark | Local schema normalization, joins, transformations, quality gates | Pretending a distributed Spark cluster exists |
| pytest | Automated validation contracts | Replacing data investigation |
| Jupyter | Validation review, advanced quality, EDA, research, model comparison | Core ETL orchestration |
| BigQuery Sandbox | Optional small Gold-table warehouse and SQL views | Bulk raw ingestion or DML-based pipelines |
| R | Descriptive statistics, comparisons, Spearman correlations, charts | A second ETL stack |
| scikit-learn | Mean baseline, Linear Regression, Decision Tree Regressor | Production deployment or extensive tuning |

## 3. Jupyter inventory — 6 notebooks

1. `01_source_validation.ipynb`
2. `02_advanced_data_quality.ipynb`
3. `03_mobility_eda.ipynb`
4. `04_city_services_weather_eda.ipynb`
5. `05_intelligence_research.ipynb`
6. `06_demand_model_comparison.ipynb`

All six notebooks are analysis/review assets. ETL itself is seven Python scripts (four extractors and three transformation/orchestration scripts).

## 4. Validation inventory

Four executable validation modules:

1. `validate_bronze.py`
2. `validate_silver.py`
3. `validate_gold.py`
4. `validate_integrations.py`

Four pytest modules:

1. `test_schema_contracts.py`
2. `test_quality_rules.py`
3. `test_integrity_and_joins.py`
4. `test_model_features.py`

Advanced Data Quality has two reusable Python modules: `aggregate_profile.py` and `anomaly_detection.py`.

## 5. BigQuery

Load only the compact Gold tables. Recommended objects are documented in `README_DETAILED.md` and `docs/ARCHITECTURE.md`. BigQuery Sandbox quotas and feature restrictions are time-sensitive and must be checked against current official documentation before use. The current documented Sandbox includes 10 GiB lifetime storage, 1 TiB/month query processing, 60-day default table expiration, and no DML support.

## 6. R analysis

One script: `R/01_mobility_weather_statistics.R`.

Planned methods:

- Weekday/weekend taxi volume comparison.
- Spearman correlation between daily taxi volume and precipitation.
- Spearman correlation between daily taxi volume and temperature metrics.
- Statistical assumption and sample-size review.
- Two or three publication-quality plots.

Keep the analysis to the metrics supported by the data and document missing-weather coverage.

## 7. Machine learning: Decision Tree included

Notebook: `06_demand_model_comparison.ipynb`.

Models:

- `DummyRegressor(strategy="mean")`
- `LinearRegression`
- `DecisionTreeRegressor`

Recommended initial Decision Tree constraints: `max_depth=5` or `6`, `min_samples_leaf` around 20, and a fixed `random_state`. These are starting settings, not pre-validated optimal parameters. Do not perform a large tuning search.

Feature candidates:

- Hour of day.
- Day of week and weekend flag.
- Daily TMAX, TMIN, and PRCP.

Use a chronological split; do not shuffle. Add cyclical encodings or one-hot encoding for hour/day categories if justified. Compare models on the same holdout rows and the same target definition.

Evaluation:

- MAE — primary interpretability metric.
- RMSE — penalizes large errors.
- R² — optional context metric, not the sole selection criterion.

A forecast using observed weather is retrospective. Future predictions require weather forecasts available at the time of prediction.

## 8. Security and storage

- `.env` is ignored by Git.
- `.env.example` contains names only, never real secrets.
- `data/bronze`, `data/silver`, and `data/gold` are ignored by Git.
- Parquet is preferred for analytical data.
- No raw source archive, large intermediate data, cache, or notebook checkpoint should be committed.
- Every extraction run records file sizes and response counts.


## 9. Project management

Jira: one Epic and six tasks — Data Source Integration; Source-side Aggregation; PySpark ETL & Data Quality; BigQuery Warehouse; Statistical & Machine Learning Analysis; Documentation & Final Review.

Confluence: three pages — Project Overview & Architecture; Data Dictionary & Data Quality; Analytics Results & Technical Decisions.

The MVP does not require Docker, Kubernetes, Airflow, Snowflake, AWS, or a Power BI dashboard.
