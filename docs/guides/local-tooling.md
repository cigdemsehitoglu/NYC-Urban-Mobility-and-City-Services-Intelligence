# PostgreSQL, RStudio Desktop & Google Cloud CLI

This guide explains why these tools appear in the NYC Urban Mobility & City Services Intelligence project, how they were used, and which components they do **not** replace.

<p align="center"><img src="../images/local-tooling-workflow.svg" alt="Roles of PostgreSQL, RStudio Desktop with R, and Google Cloud CLI in the project" width="100%" /></p>

## 1. PostgreSQL — relational database

PostgreSQL was used as an additional relational database environment in the project. It is a persistent, open-source object-relational database that supports SQL, data-integrity constraints, transactions, indexes, and concurrent access. See the [official PostgreSQL overview](https://www.postgresql.org/about/) and [documentation](https://www.postgresql.org/docs/current/).

### Why PostgreSQL was useful

- It provides a conventional relational database model with databases, schemas, tables, and SQL queries.
- It supports relational integrity concepts such as primary keys, foreign keys, uniqueness, and `NOT NULL` constraints.
- It supports transactional database operations and persistent server-managed data.
- It complements DuckDB rather than replacing it: PostgreSQL serves relational SQL workloads, while DuckDB is the local analytical engine used by the active Parquet-oriented ETL workflow.

### How it fits into this project

PostgreSQL was used as a separate local relational SQL environment on the Windows development machine. The project used it for relational database operations and SQL-based inspection through a database connection/client. It is kept distinct from the active annual TLC incremental ETL path, which is implemented with DuckDB and PyArrow, and from the cloud warehouse layers in Snowflake and BigQuery.

The current validated project inventory does not include a PostgreSQL server version, exact database name, schema/table inventory, or row-count report. This guide therefore does not invent those values or claim that PostgreSQL processed the annual 41,169,720 TLC input records.

## 2. RStudio Desktop — R development environment

The project uses **R 4.6.2** for exploratory, statistical, hypothesis-testing, and time-series analysis. **RStudio Desktop** is the local IDE used to work with the R scripts; R itself remains the language runtime and execution engine. The [Posit RStudio download page](https://posit.co/download/rstudio-desktop/) and [RStudio User Guide](https://docs.posit.co/ide/user/) describe the desktop IDE.

### Why RStudio was used

- Integrated script editor and R console.
- Plot viewing, object inspection, history, debugging, and package management.
- A consistent desktop workflow for organizing and rerunning R scripts.
- Clear separation between R-based statistical research and the Python data-engineering code.

### How it was used in the project

| Repository path | Role |
|---|---|
| `R/01_data_access/` | R-side data access and preparation |
| `R/02_eda/` | Exploratory and descriptive analysis |
| `R/03_statistical_analysis/` | Statistical analysis |
| `R/04_hypothesis_testing/` | Hypothesis-testing work |
| `R/05_time_series/` | Time-series analysis and evaluation |
| `reports/eda/` | EDA outputs |
| `reports/statistical_analysis/` | Statistical analysis outputs |
| `reports/hypothesis_testing/` | Hypothesis-testing outputs |
| `reports/time_series/` | Time-series outputs |

A recorded rolling-origin evaluation identified `Weekday_ARIMA_Errors` with MAE **8,995.199** in the evaluated configuration. This is a run-specific time-series result, not a production forecasting guarantee.

**Important distinction:** installing R does not install RStudio automatically. R is the runtime; RStudio is the IDE that connects to the installed R version.

## 3. Google Cloud CLI (`gcloud`) — local Windows access to Google Cloud

The Google Cloud CLI was installed on the Windows development machine. It provides local command-line access and authentication configuration for Google Cloud; it is not the BigQuery data warehouse itself. See the [official installation guide](https://cloud.google.com/sdk/docs/install).

### Why it was used

- To configure the local machine's Google Cloud project context.
- To provide local Application Default Credentials (ADC) for Python and other Google Cloud-aware tooling.
- To support scriptable BigQuery access checks without placing service-account keys or access tokens in the repository.
- To make local development and validation possible from Windows PowerShell.

### Project configuration

| Setting | Value |
|---|---|
| Project ID | `nyc-mobility-intel-2026` |
| Project number | `218008447958` |
| BigQuery location | `europe-west6` |
| dbt datasets | `dbt_staging`, `dbt_intermediate`, `dbt_marts` |

### Local configuration and ADC

The local setup path uses the project context and ADC login:

```powershell
gcloud init
gcloud config set project nyc-mobility-intel-2026
gcloud auth application-default login
```

ADC is a credential-discovery mechanism used by local client libraries. On Windows, the local ADC file is normally stored under `%APPDATA%\gcloud\application_default_credentials.json`. ADC credentials are distinct from the credentials used by the `gcloud` CLI itself. See Google's [ADC documentation](https://cloud.google.com/docs/authentication/application-default-credentials).

### Read-only BigQuery validation

The project includes a helper named `check_bigquery_adc_datasets.py`. It obtains an ADC access token through `gcloud auth application-default print-access-token`, keeps the token out of console output, and uses the token for HTTP **GET** requests to the BigQuery dataset metadata API. The helper checks the local ADC setup and discovers the project's `dbt_*` datasets.

This validation is read-only: it does not execute `dbt run` or `dbt build` and does not create, alter, or load BigQuery objects. The recorded BigQuery test-only result remains **35/35 tests passed**, with zero stored failures.

### Security boundaries

- Never commit the ADC JSON file, access tokens, service-account keys, or local authentication configuration.
- Do not paste token values into terminal screenshots, README files, issue comments, or project reports.
- Keep the local CLI installation separate from Google Cloud's managed BigQuery service.
- Use the minimum project permissions needed for the task.

## 4. How the tools fit together

| Tool | Responsibility | Not a replacement for |
|---|---|---|
| PostgreSQL | Persistent relational SQL database work | DuckDB Parquet ETL or Snowflake/BigQuery cloud warehousing |
| DuckDB | Embedded analytics and the active annual Parquet ETL baseline | PostgreSQL's client/server relational database model |
| RStudio Desktop + R | Local R script development and statistical analysis | Python ETL, dbt, or cloud warehouse execution |
| Google Cloud CLI | Local Google Cloud project context and ADC authentication | BigQuery itself or a hosted data warehouse |
| Snowflake | Primary implemented cloud warehouse | Local Windows database tooling |
| BigQuery | Comparative cloud warehouse project | The local gcloud CLI |

---

[Back to the project README](../../README.md) · [Back to the Tutorial Hub](README.md)
