# R Analytics

## 1. Purpose

The R analytics workstream provides statistical analysis, temporal exploration, regression diagnostics, and analytical reporting for the NYC mobility project.

It complements the Python, Spark, DuckDB, and dbt engineering layers by providing an independent statistical analysis environment and reproducible analytical outputs.

## 2. Study Scope

The recorded R analytics outputs cover annual 2024 Yellow Taxi activity.

The integrated NYC mobility, city-services, and weather study uses the separately defined Q2 2024 period. Annual mobility outputs and Q2 integrated analysis should not be treated as identical study scopes.

## 3. Execution Workflow

The repository provides the following execution entry points:

| Purpose | File |
|---|---|
| Core R analytics | `scripts/analytics/Run-R-Analytics.ps1` |
| Advanced R analytics | `scripts/analytics/Run-R-Advanced-Analytics.ps1` |
| Core input preparation | `scripts/analytics/prepare_r_analytics_inputs.py` |
| Advanced input preparation | `scripts/analytics/prepare_r_advanced_inputs.py` |

The PowerShell entry points coordinate input preparation and R analysis execution.

The recorded project environment identifies R 4.6.2. The executable's availability through the current Windows PATH should be validated separately; a missing PATH command does not establish that R is not installed.

## 4. Core R Analytics

The core analysis inventory contains 16 output files.

Output directory:

`reports/r_analytics/2024/20261223T175147064Z/`

The outputs cover:

- Daily and monthly trip volume.
- Weekday and hourly demand profiles.
- Pickup-zone rankings.
- Payment-type composition.
- Weekly STL decomposition.
- Daily autocorrelation.
- Daily time-series data.
- HAC-adjusted daily-volume regression.
- Weekday and weekend comparisons.
- Summary statistics and analysis run metadata.

Core report artifacts:

- [Core R analytics outputs](../reports/r_analytics/2024/20261223T175147064Z/)
- [Visual library — annual R analytics](../streamlit_app/assets/visual_library/r_analytics/annual/)

## 5. Advanced R Analytics

The advanced analysis inventory contains 23 output files.

Output directory:

`reports/r_analytics/advanced/2024/20261223T180224389Z/`

The advanced workstream covers:

- Regression residual autocorrelation.
- Residuals-versus-fitted diagnostics.
- Zone concentration curves.
- Monthly zone concentration and HHI.
- Payment-type monthly share.
- Negative-fare diagnostics.
- HAC lag sensitivity.
- Heteroskedasticity diagnostics.
- Ljung–Box residual tests.
- Adjusted day-type regression.
- Prospective experiment power scenarios.
- Zone ranking stability and reference-mapping coverage.

Advanced report artifacts:

- [Advanced R analytics outputs](../reports/r_analytics/advanced/2024/20261223T180224389Z/)
- [Visual library — advanced R analytics](../streamlit_app/assets/visual_library/r_analytics/advanced/)

## 6. Statistical Interpretation

The R workstream distinguishes descriptive patterns, statistical inference, diagnostic evidence, and forecasting evaluation.

Regression diagnostics and autocorrelation checks are used to assess model assumptions. HAC-adjusted inference is used where appropriate.

Weekend-versus-weekday comparisons are statistical analyses of observed data; they do not establish a causal effect.

Prospective power scenarios are planning analyses and should not be presented as completed real-world experiments.

## 7. Relationship to Other Project Components

| Component | Responsibility |
|---|---|
| Python | Input preparation and engineering workflows. |
| R | Statistical analysis and analytical reporting. |
| Spark | Annual-scale distributed data processing. |
| Parquet | Columnar analytical storage. |
| DuckDB | Local analytical querying and processing. |
| dbt | SQL transformation and warehouse testing. |
| Streamlit | Business-facing presentation of analytical outputs. |

## 8. Reproducibility and Evidence

The output folders preserve analysis summaries, CSV results, visualization artifacts, and run summaries.

The recorded inventory consists of 16 core and 23 advanced output files, for 39 R analytics artifacts in total.

These outputs are evidence of the recorded analytical runs. Their existence does not imply that every analysis has been independently reproduced on every machine.

---

For the overall project architecture, see the [main README](../README.md) and [detailed technical architecture](../README_DETAILED.md).