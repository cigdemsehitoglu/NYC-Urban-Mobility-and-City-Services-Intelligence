# Project Tutorials & Guided Walkthroughs

**A guided route through NYC Urban Mobility & City Services Intelligence — from public source data to validated analytical products and stakeholder-facing delivery.**

This page is the project's tutorial index. Each entry points to an existing project document, script, data folder, report area, dashboard, or cloud workspace. Some steps are code- and data-oriented rather than notebook lessons; no non-existent notebooks or completed deployments are implied.

## Tutorial navigation

[![Start Here](https://img.shields.io/badge/START-Project_Overview-355C7D?style=for-the-badge)](#start-here)
[![Data Sources](https://img.shields.io/badge/01-Data_Sources-355C7D?style=for-the-badge)](#01-data-sources-and-study-scopes)
[![Engineering](https://img.shields.io/badge/02-Data_Engineering-2874A6?style=for-the-badge)](#02-annual-tlc-data-engineering)
[![Gold and dbt](https://img.shields.io/badge/03-Gold_&_dbt-FF694B?style=for-the-badge)](#04-gold-data-products-and-dbt)
[![Quality](https://img.shields.io/badge/04-Data_Quality-39865B?style=for-the-badge)](#05-data-quality-and-validation)
[![Research](https://img.shields.io/badge/05-Research-39865B?style=for-the-badge)](#07-eda-statistics-and-time-series)
[![Cloud](https://img.shields.io/badge/06-Cloud_Platforms-39865B?style=for-the-badge)](#06-cloud-warehouse-walkthroughs)
[![BI](https://img.shields.io/badge/07-BI_&_Streamlit-E97627?style=for-the-badge)](#08-bi-products-and-streamlit)
[![Local tools](https://img.shields.io/badge/08-PostgreSQL_&_RStudio_&_gcloud-355C7D?style=for-the-badge)](#11-postgresql-rstudio-and-google-cloud-cli)

## Start here

### 00. Project orientation and quickstart

**What you will learn:** the project's purpose, the two separate data scopes, the repository layout, and how to explore the deployed Streamlit application and run it locally.

- [Project overview](../../README.md#1-what-this-project-does)
- [Quickstart instructions](../../README.md#quickstart)
- [Repository navigation](../../README.md#17-repository-navigation)
- [Streamlit setup and page guide](../streamlit/README.md)
- [Streamlit application source](../../streamlit_app.py)

[![Open project overview](https://img.shields.io/badge/OPEN-Project_Overview-355C7D?style=for-the-badge)](../../README.md#1-what-this-project-does)
[![Run Streamlit locally](https://img.shields.io/badge/OPEN-Streamlit_Guide-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)](../streamlit/README.md)


## Five-stage project pipeline

The diagram below summarizes the project's actual data engineering and analytics flow. It does not represent an ML model-training pipeline.

<p align="center"><img src="../../assets/images/nyc-five-stage-data-engineering-pipeline.png" alt="Five-stage NYC project data engineering and analytics pipeline" width="100%" /></p>

1. **Source acquisition and profiling** — [Public datasets](../../README.md#6-datasets) and [source references](../../README.md#5-public-data-sources).
2. **Bronze–Silver engineering** — [Incremental ETL](../../scripts/etl/tlc_incremental_pipeline.py) and [annual Spark validation](../../data/silver/tlc/yellow_trips_2024_spark_incremental_v1/).
3. **Gold products and dbt** — [Q2 Gold tables](../../data/gold/nyc_mobility_services_q2_2024/) and [dbt project](../../dbt/).
4. **Quality and cloud validation** — [Validation evidence](../../reports/) and [cloud warehouse walkthroughs](#06-cloud-warehouse-walkthroughs).
5. **Analytics, BI, and delivery** — [R analysis](../../R/), [BI products](../../README.md#15-bi-products-and-dashboard-gallery), and [Streamlit application](../../streamlit_app.py).


## 01. Data sources and study scopes

**What you will learn:** how the project combines TLC Yellow Taxi, NYC 311, NOAA daily weather, and Taxi Zone Lookup; why annual TLC engineering is kept separate from the Q2 2024 integrated study; and how the 91-day window is defined.

- [Public data sources and publisher references](../../README.md#5-public-data-sources)
- [Annual TLC versus integrated Q2 scope](../../README.md#7-two-analytical-scopes)
- [NYC TLC Trip Record Data](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page)
- [NYC Open Data — 311 Service Requests](https://data.cityofnewyork.us/Social-Services/311-Service-Requests-from-2010-to-Present/erm2-nwe9)
- [NOAA GHCN-Daily](https://www.ncei.noaa.gov/products/land-based-station/global-historical-climatology-network-daily)

[![Explore data sources](https://img.shields.io/badge/OPEN-Data_Sources-355C7D?style=for-the-badge)](../../README.md#5-public-data-sources)
[![Review analytical scopes](https://img.shields.io/badge/OPEN-Study_Scopes-355C7D?style=for-the-badge)](../../README.md#7-two-analytical-scopes)

## 02. Annual TLC data engineering

**What you will learn:** the annual incremental processing flow, source checksums, schema fingerprints, accepted/rejected record handling, versioned outputs, idempotent reruns, manifest management, and recovery tests.

- [Data engineering implementation overview](../../README.md#9-data-engineering-implementation)
- [Incremental TLC ETL implementation](../../scripts/etl/tlc_incremental_pipeline.py)
- [Annual TLC Silver output directory](../../data/silver/tlc/yellow_trips_2024_spark_incremental_v1/)
- [Reusable ETL scripts](../../scripts/etl/)
- [Project reports and run evidence](../../reports/)

[![Read ETL walkthrough](https://img.shields.io/badge/OPEN-Incremental_ETL-2874A6?style=for-the-badge)](../../README.md#9-data-engineering-implementation)
[![Browse ETL code](https://img.shields.io/badge/BROWSE-ETL_Scripts-2874A6?style=for-the-badge)](../../scripts/etl/)

## 03. Spark processing and independent validation

**What you will learn:** how Spark was used as an independent annual-scale processing and validation path, how monthly parity was checked against DuckDB outputs, and why Deequ was applied to the annual workload.

- [Spark and Deequ evidence](../../README.md#9-data-engineering-implementation)
- [Spark annual Silver outputs](../../data/silver/tlc/yellow_trips_2024_spark_incremental_v1/)
- [Validation and analytical reports](../../reports/)
- [Apache Spark documentation](https://spark.apache.org/docs/latest/)
- [Deequ repository](https://github.com/awslabs/deequ)

[![Open Spark validation summary](https://img.shields.io/badge/OPEN-Spark_&_Deequ-2874A6?style=for-the-badge)](../../README.md#9-data-engineering-implementation)

## 04. Gold data products and dbt

**What you will learn:** the grain of each Q2 Gold dimension and fact table, the separation between the integrated Q2 product and annual TLC Gold, and how dbt organizes sources, staging, intermediate models, and marts.

- [Gold data catalog and table links](../../README.md#10-gold-data-products-and-table-catalog)
- [Q2 Gold Parquet directory](../../data/gold/nyc_mobility_services_q2_2024/)
- [Annual TLC Gold directory](../../data/gold/tlc_annual_2024_v1/)
- [dbt project files](../../dbt/)
- [dbt official documentation](https://docs.getdbt.com/)

[![Open Gold table catalog](https://img.shields.io/badge/OPEN-Gold_Data_Catalog-2874A6?style=for-the-badge)](../../README.md#10-gold-data-products-and-table-catalog)
[![Browse dbt project](https://img.shields.io/badge/BROWSE-dbt_Models-FF694B?style=for-the-badge&logo=dbt&logoColor=white)](../../dbt/)

## 05. Data quality and validation

**What you will learn:** the roles of Python and SQL checks, SHA-256 manifests, Pandera, Deequ, dbt tests, cloud reconciliation, and explicit source-review exceptions.

- [Data quality methodology and evidence](../../README.md#13-data-quality-and-validation-engineering)
- [Validation reports](../../reports/)
- [Pandera documentation](https://pandera.readthedocs.io/)
- [Deequ repository](https://github.com/awslabs/deequ)

[![Open data quality evidence](https://img.shields.io/badge/OPEN-Data_Quality-39865B?style=for-the-badge)](../../README.md#13-data-quality-and-validation-engineering)

## 06. Cloud warehouse walkthroughs

**What you will learn:** the Snowflake project layout and dbt deployment evidence, and the more limited BigQuery comparison and test-only validation scope.

- [Cloud warehouse implementation notes](../../README.md#12-cloud-data-warehouses)
- [Google Cloud BigQuery project](https://console.cloud.google.com/bigquery?project=nyc-mobility-intel-2026)
- [Snowflake documentation](https://docs.snowflake.com/)
- [BigQuery documentation](https://cloud.google.com/bigquery/docs)

[![Read Snowflake Documentation](https://img.shields.io/badge/READ-Snowflake_Documentation-29B5E8?style=for-the-badge&logo=snowflake&logoColor=white)](https://docs.snowflake.com/)
[![Open BigQuery project](https://img.shields.io/badge/OPEN-BigQuery_Project-4285F4?style=for-the-badge&logo=googlebigquery&logoColor=white)](https://console.cloud.google.com/bigquery?project=nyc-mobility-intel-2026)

## 07. EDA, statistics, and time series

**What you will learn:** how exploratory analysis informs statistical questions, how time-series evaluation is performed chronologically, and why observational relationships are not presented as causal effects.

- [EDA, statistical analysis, and time-series results](../../README.md#14-eda-statistical-analysis-and-time-series-evaluation)
- [R project scripts](../../R/)
- [Reports and evaluation evidence](../../reports/)
- [Notebook collection](../../notebooks/)

[![Browse R analysis](https://img.shields.io/badge/BROWSE-R_Analysis-276DC3?style=for-the-badge&logo=r&logoColor=white)](../../R/)
[![Browse notebooks](https://img.shields.io/badge/BROWSE-Notebooks-F37626?style=for-the-badge&logo=jupyter&logoColor=white)](../../notebooks/)

## 08. BI products and Streamlit

**What you will learn:** how reviewed analytical products are exposed through published Looker Studio and Tableau Public dashboards, a portable local Metabase package, and the deployed 17-page Streamlit application.

- [BI product overview and dashboard gallery](../../README.md#15-bi-products-and-dashboard-gallery)
- [Looker Studio published report](https://datastudio.google.com/s/udTVowoxys8)
- [Looker Studio report editor](https://datastudio.google.com/u/0/reporting/3255c7c0-afd3-4a6b-ab13-9794d34772d7/page/p_w690kosiae/edit)
- [Tableau Public dashboard](https://public.tableau.com/app/profile/.i.dem.ehi.to.lu/viz/NYC_Urban_Mobility_2024_twbx/02-TripEconomicsPaymentIntelligence)
- [Metabase project documentation](../../analytics/visualization/metabase/README.md)
- [Streamlit project guide](../streamlit/README.md)
- [Streamlit application source](../../streamlit_app.py)
- [Streamlit documentation](https://docs.streamlit.io/)

[![Open Live Streamlit App](https://img.shields.io/badge/OPEN-Live_Streamlit_App-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)](https://nyc-urban-mobility-and-city-services-intelligence.streamlit.app/)
[![Open Looker Studio](https://img.shields.io/badge/OPEN-Looker_Studio-4285F4?style=for-the-badge&logo=looker&logoColor=white)](https://datastudio.google.com/s/udTVowoxys8)
[![Open Tableau Public](https://img.shields.io/badge/OPEN-Tableau_Public-E97627?style=for-the-badge&logo=tableau&logoColor=white)](https://public.tableau.com/app/profile/.i.dem.ehi.to.lu/viz/NYC_Urban_Mobility_2024_twbx/02-TripEconomicsPaymentIntelligence)
[![Open Metabase guide](https://img.shields.io/badge/OPEN-Metabase_Guide-509EE3?style=for-the-badge&logo=metabase&logoColor=white)](../../analytics/visualization/metabase/README.md)
[![Open Streamlit guide](https://img.shields.io/badge/OPEN-Streamlit_Guide-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)](../streamlit/README.md)

**Deployment status:** Looker Studio and Tableau Public are published. Metabase is a portable local package. The 17-page Streamlit application is deployed on Streamlit Community Cloud: [open the live app](https://nyc-urban-mobility-and-city-services-intelligence.streamlit.app/). Its canonical entrypoint is [`streamlit_app.py`](../../streamlit_app.py).

## 09. Orchestration, CI, containers, and Kubernetes

**What you will learn:** how Airflow DAG definitions, GitHub Actions workflow contracts, Docker assets, and Kubernetes manifests fit into the delivery architecture — and how static validation differs from live runtime deployment.

- [Orchestration and delivery boundaries](../../README.md#16-orchestration-ci-containers-and-kubernetes)
- [Airflow project files](../../orchestration/airflow/)
- [GitHub Actions workflows](../../.github/workflows/)
- [Docker files](../../docker/)
- [Kubernetes manifests](../../kubernetes/)

[![Browse Airflow assets](https://img.shields.io/badge/BROWSE-Airflow-017CEE?style=for-the-badge&logo=apacheairflow&logoColor=white)](../../orchestration/airflow/)
[![Browse CI workflows](https://img.shields.io/badge/BROWSE-GitHub_Actions-2088FF?style=for-the-badge&logo=githubactions&logoColor=white)](../../.github/workflows/)
[![Browse Kubernetes](https://img.shields.io/badge/BROWSE-Kubernetes-326CE5?style=for-the-badge&logo=kubernetes&logoColor=white)](../../kubernetes/)

## 10. Additional project resources

| Resource | What it contains |
|---|---|
| [Notebooks](../../notebooks/) | Interactive exploration and validation notebooks |
| [Scripts](../../scripts/) | Reproducible ingestion, ETL, validation, and cloud scripts |
| [Python source](../../src/) | Reusable project modules |
| [Reports](../../reports/) | Versioned analytical, monitoring, and validation evidence |
| [Project documentation](../) | Architecture, methods, data, validation, and application guides |

## 11. PostgreSQL, RStudio, and Google Cloud CLI

<p align="center"><img src="../images/local-tooling-workflow.svg" alt="PostgreSQL, RStudio Desktop, and Google Cloud CLI roles in the NYC project" width="100%" /></p>

**What you will learn:** why PostgreSQL was added as a separate relational SQL environment, how RStudio Desktop was used with R 4.6.2, and how the Windows Google Cloud CLI and ADC support local access to the BigQuery project.

- [Local database, RStudio, and Google Cloud CLI walkthrough](local-tooling.md)
- [PostgreSQL project role and boundaries](local-tooling.md#1-postgresql--relational-database)
- [RStudio Desktop and R analysis workflow](local-tooling.md#2-rstudio-desktop--r-development-environment)
- [Google Cloud CLI and BigQuery ADC workflow](local-tooling.md#3-google-cloud-cli-gcloud--local-windows-access-to-google-cloud)
- [Project BigQuery workspace](https://console.cloud.google.com/bigquery?project=nyc-mobility-intel-2026)

[![Open local tooling guide](https://img.shields.io/badge/OPEN-Local_Tooling_Guide-355C7D?style=for-the-badge)](local-tooling.md)
[![PostgreSQL documentation](https://img.shields.io/badge/PostgreSQL-Docs-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)](https://www.postgresql.org/docs/current/)
[![RStudio Desktop](https://img.shields.io/badge/RStudio-Desktop-75AADB?style=for-the-badge&logo=rstudio&logoColor=white)](https://posit.co/download/rstudio-desktop/)
[![Google Cloud CLI](https://img.shields.io/badge/Google_Cloud_CLI-Install-4285F4?style=for-the-badge&logo=googlecloud&logoColor=white)](https://cloud.google.com/sdk/docs/install)

## Official platform documentation

These links open vendor documentation, not the user's project workspaces.

[![Python](https://img.shields.io/badge/Python-Docs-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://docs.python.org/3/)
[![DuckDB](https://img.shields.io/badge/DuckDB-Docs-FFF000?style=for-the-badge&logo=duckdb&logoColor=111827)](https://duckdb.org/docs/)
[![Spark](https://img.shields.io/badge/Apache_Spark-Docs-E25A1C?style=for-the-badge&logo=apachespark&logoColor=white)](https://spark.apache.org/docs/latest/)
[![dbt](https://img.shields.io/badge/dbt-Docs-FF694B?style=for-the-badge&logo=dbt&logoColor=white)](https://docs.getdbt.com/)
[![Snowflake](https://img.shields.io/badge/Snowflake-Docs-29B5E8?style=for-the-badge&logo=snowflake&logoColor=white)](https://docs.snowflake.com/)
[![BigQuery](https://img.shields.io/badge/BigQuery-Docs-4285F4?style=for-the-badge&logo=googlebigquery&logoColor=white)](https://cloud.google.com/bigquery/docs)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Docs-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)](https://www.postgresql.org/docs/current/)
[![RStudio](https://img.shields.io/badge/RStudio-Docs-75AADB?style=for-the-badge&logo=rstudio&logoColor=white)](https://docs.posit.co/ide/user/)
[![Google Cloud CLI](https://img.shields.io/badge/gcloud-Docs-4285F4?style=for-the-badge&logo=googlecloud&logoColor=white)](https://cloud.google.com/sdk/docs/install)
[![Streamlit](https://img.shields.io/badge/Streamlit-Docs-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)](https://docs.streamlit.io/)

---

[![Back to project README](https://img.shields.io/badge/BACK-Project_README-173B65?style=for-the-badge)](../../README.md)
