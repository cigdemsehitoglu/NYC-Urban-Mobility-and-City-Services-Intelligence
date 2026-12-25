# R Analytics — 2024 Annual TLC Yellow Taxi

**Project phase name:** R Analytics  
**Lifecycle:** Package prepared; execution is pending on the project workstation.  
**Primary analytical source:** `data/gold/tlc_annual_2024_v1`  
**Target runtime:** R 4.x (base packages only) + the project's existing Python `.venv` / DuckDB.

## Purpose

This phase turns the validated annual Yellow Taxi Gold facts into reproducible statistical analysis. The workflow is deliberately small: DuckDB extracts compact CSV snapshots from the six published Gold Parquet outputs; base R performs the statistics, time-series decomposition, and plotting. R does not load the 41-million-row Silver population into memory.

## One-command execution

From Windows PowerShell 5.1, project root:

```powershell
.\scripts\analytics\Run-R-Analytics.ps1
```

The runner:

1. Locates the existing `.venv\Scripts\python.exe` and `Rscript.exe`.
2. Confirms the annual Gold output files are present and a 44/44 independent Gold validation report exists.
3. Uses DuckDB from the existing virtual environment to create run-specific CSV inputs under `data\analytics\r_analytics_2024\<run_id>`.
4. Runs `R\analytics\run_analytics.R` with base R only.
5. Writes reports and plots to `reports\r_analytics\2024\<run_id>`.

Each run receives a new UTC run ID. Existing inputs and reports are not overwritten. The script does not modify Gold, Silver, Q2 Gold, dbt, or prior reports.

## Analytical work included

- Annual daily and monthly trip-volume profile.
- Weekly seasonal decomposition (STL, period = 7) and daily autocorrelation plot.
- Weekday-level and weekend-versus-weekday descriptive comparisons.
- Welch and Wilcoxon exploratory comparisons with Cohen's d.
- Daily-volume linear model with weekday/month indicators and lag-7 HAC standard errors.
- Weekday/weekend hourly profiles.
- Pickup-location ID concentration and top-20 ranking.
- Payment-type mix using the raw source codes, including NULL.

## Input tables created by DuckDB

`daily.csv`, `hourly.csv`, `monthly.csv`, `weekly.csv`, `weekday_hour_profile.csv`, `zone_annual.csv`, `zone_monthly.csv`, `payment_annual.csv`, `payment_monthly.csv`, and `input_manifest.json`.

The manifest records Gold Parquet file paths, row counts, schemas, sizes, SHA-256 hashes, fact trip totals, and the independent validation report used for preflight.

## Main outputs

`analysis_summary.md`, `run_summary.csv`, `weekday_summary.csv`, `weekend_weekday_test.csv`, `daily_volume_regression_hac.csv`, `weekly_stl_components.csv`, `daily_time_series.csv`, `top20_pickup_zones.csv`, `payment_type_mix.csv`, and seven PNG plots.

## Statistical interpretation

The unit of analysis for daily comparisons is a calendar day. Daily observations can be serially dependent and are affected by calendar structure. The simple Welch/Wilcoxon results are therefore exploratory, unadjusted comparisons; they are not causal evidence. The OLS model reports a Bartlett-weighted HAC covariance estimate with lag 7 to account for short-range serial correlation, but this does not remove confounding, omitted-variable bias, or establish causality.

Pickup-location and payment-type values remain source identifiers/codes. No zone names, borough labels, payment descriptions, or external mappings are guessed. A NULL category is preserved as a separate analytical group.

## Scope boundaries

- TLC annual population: 41,155,924 in-scope 2024 trips.
- The 56 accepted out-of-calendar-year records remain in the Gold exception file and are excluded from annual facts.
- The analysis does not join the annual TLC dataset to Q2-only 311 or NOAA data. Cross-domain analyses require a common time window and validated keys.
- These are Yellow Taxi trip aggregates, not unique passengers, all mobility modes, or the full NYC population.
- No randomized treatment assignment or intervention metadata is present. No historical A/B test, DiD estimate, or causal effect is produced.

## Experimental design

See `experimental_design.md`. The file gives a pre-analysis design template for future randomized or quasi-experimental studies. It is a methodology blueprint, not a claim that an experiment occurred in the 2024 data.

## Dependencies

- Python: existing project `.venv`, with DuckDB already installed (project baseline was DuckDB 2.0.1).
- R: a local R 4.x installation exposing `Rscript.exe`.
- R packages: none beyond base/recommended R packages (`stats`, `graphics`, `grDevices`, `utils`). No CRAN package installation is required.

If R is missing, the runner stops before extracting inputs and reports the prerequisite. Install R for Windows once, reopen PowerShell, then rerun the same command.

## Completion evidence

The R Analytics phase must not be marked complete until a workstation run reports both `R ANALYTICS INPUT PREPARATION: PASS` and `R ANALYTICS: PASS`, and the output directory contains `analysis_summary.md`, `run_summary.csv`, and all seven plots. The package files have been prepared and syntax-reviewed; the actual workstation execution is still pending.
