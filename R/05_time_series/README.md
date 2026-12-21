# Time Series Analysis – NYC Urban Mobility & City Services Intelligence

## 1. Overview

This stage analyzes daily NYC Yellow Taxi demand using statistical time-series analysis, stationarity testing, forecasting benchmarks, and out-of-sample model evaluation.

The main objectives are to:

- Examine temporal patterns and weekly demand behavior.
- Identify trend and seasonal components.
- Evaluate stationarity and autocorrelation.
- Compare statistical and machine-learning-oriented forecasting approaches.
- Assess forecast accuracy through chronological rolling-origin validation.
- Investigate forecast bias, error stability, and residual autocorrelation.

This stage is an experimental analytical study. It does not represent a production forecasting system.

**No causal claims are made, and no production forecasting model has been approved.**

---

## 2. Data Scope

The analysis uses the Gold layer of the NYC Urban Mobility & City Services Intelligence project.

| Attribute | Value |
|---|---|
| Source layer | Gold |
| Main fact table | `fact_tlc_daily.parquet` |
| Date dimension | `dim_date.parquet` |
| Analysis period | 2024-04-01 to 2024-06-30 |
| Daily observations | 91 |
| Total TLC trips | 10,777,308 |
| Mean daily trips | 118,431.96 |
| Median daily trips | 120,618 |
| Standard deviation | 14,628.86 |
| Minimum daily trips | 72,579 |
| Maximum daily trips | 143,801 |
| Coefficient of variation | 12.35% |

### Source structure

```text
data/
└── gold/
    └── nyc_mobility_services_q2_2024/
        ├── fact_tlc_daily.parquet
        └── dim_date.parquet
```

The daily fact table is joined to the date dimension using `date_key`.

### Data validation

The time-series preparation process validates:

- Exactly 91 daily observations.
- Unique date keys.
- Complete date coverage from April 1 through June 30, 2024.
- No missing daily trip counts.
- Finite and non-negative daily demand values.
- Correct chronological ordering.

Gold source files are treated as read-only inputs. No source data are modified.

---

## 3. Analytical Workflow and Scripts

The Time Series Analysis stage consists of five R scripts.

| Script | Analytical purpose |
|---|---|
| `01_tlc_time_series_diagnostics.R` | Descriptive analysis, rolling averages, STL decomposition, ACF/PACF, ADF and KPSS tests |
| `02_tlc_forecasting_model_comparison.R` | Initial forecasting benchmarks and rolling-origin validation |
| `03_tlc_forecast_error_diagnostics.R` | Forecast bias, weekday-specific errors, fold stability, and error autocorrelation |
| `04_tlc_weekday_trend_refinement.R` | Weekday regression with a linear time trend |
| `05_tlc_weekday_arima_errors.R` | Dynamic regression combining weekday effects with ARIMA errors |

The scripts are designed to run from the project root.

---

## 4. Time-Series Diagnostics

### 4.1 Descriptive analysis

Daily TLC demand was examined using descriptive statistics, daily time-series plots, centered seven-day rolling averages, and weekday-level demand profiles.

The analysis identified meaningful variation in daily demand and differences between weekdays and weekends.

### 4.2 STL decomposition

STL decomposition was performed using a weekly frequency of seven days and a periodic weekly seasonal component.

| Component | Strength |
|---|---:|
| Weekly seasonal strength | 0.7329 |
| Trend strength | 0.5535 |

These values indicate meaningful weekly and trend components within the observed quarter.

Component strength values are descriptive diagnostics. They are not percentages of variance explained or measures of forecasting accuracy.

Only 13 weekly cycles are available, so the seasonal structure should be interpreted cautiously.

### 4.3 Autocorrelation analysis

Selected ACF results for the original daily demand series:

| Lag | ACF |
|---:|---:|
| 1 | 0.523 |
| 2 | 0.120 |
| 3 | -0.224 |
| 7 | 0.468 |
| 14 | 0.347 |

The results indicate short-term temporal dependence and a recurring weekly pattern.

First differencing does not eliminate all weekly dependence. The first-differenced series retains notable autocorrelation at weekly lags.

Therefore, differencing was not automatically imposed on every forecasting model.

### 4.4 Stationarity testing

ADF and KPSS tests were performed on the level series and the first-differenced series.

| Test | Statistic | Reported p-value |
|---|---:|---:|
| ADF – Levels | -3.7134 | 0.02769 |
| KPSS – Levels | 0.09157 | 0.10000 |
| ADF – First Difference | -9.2902 | 0.01000 |
| KPSS – First Difference | 0.06538 | 0.10000 |

Interpretation:

- ADF rejects the unit-root null hypothesis for the level series at the 5% significance level.
- KPSS does not reject its level-stationarity null hypothesis.
- The two tests provide compatible evidence for level stationarity.
- The reported KPSS p-value of 0.10000 is a reporting boundary, not necessarily the exact p-value.
- The reported ADF p-value of 0.01000 for the first difference is also a reporting boundary.

These results do not establish that the series is free from structural changes or all forms of temporal dependence.

### Diagnostic outputs

```text
reports/
└── time_series/
    └── tlc_diagnostics/
        └── run_20261221_130132/
```

Important outputs include:

- `descriptive_summary.csv`
- `daily_series_and_rolling_mean.csv`
- `weekday_demand_profile.csv`
- `stl_weekly_components.csv`
- `stl_component_strength.csv`
- `stationarity_tests.csv`
- `acf_pacf_values.csv`
- Daily demand and rolling-average visualizations
- STL decomposition plot
- ACF/PACF diagnostic plots
- `methodology_and_limitations.txt`

---

## 5. Forecast Validation Methodology

Forecasting models were evaluated using expanding-window rolling-origin validation.

| Parameter | Configuration |
|---|---:|
| Initial training window | 49 days |
| Forecast horizon | 7 days |
| Step size | 7 days |
| Validation folds | 6 |
| Out-of-sample observations | 42 per model |

The training window expands after each fold.

All candidate models are evaluated on the same chronological validation dates. Random train-test splitting is not used.

### Evaluation metrics

**Mean Absolute Error (MAE)**

Measures the average absolute difference between actual and predicted demand.

**Root Mean Squared Error (RMSE)**

Penalizes larger forecasting errors more heavily.

**Symmetric Mean Absolute Percentage Error (sMAPE)**

Measures relative forecast error using a symmetric denominator.

**Mean Absolute Scaled Error (MASE)**

Compares forecast error against a weekly seasonal-naive scaling benchmark.

**Forecast bias**

Calculated as:

```text
Forecast error = Actual demand - Predicted demand
```

Positive bias indicates underforecasting.

Negative bias indicates overforecasting.

---

## 6. Initial Forecast Model Comparison

The first comparison evaluated six models:

1. Seasonal Naive
2. Weekday Mean
3. Naive
4. Exponential Smoothing (ETS)
5. Seasonal ARIMA
6. Non-seasonal ARIMA

### Initial comparison results

| Model | Pooled MAE | Pooled RMSE | sMAPE |
|---|---:|---:|---:|
| Weekday Mean | 9,494.91 | 12,311.92 | 8.41% |
| ETS | 10,706.59 | 14,346.20 | 9.49% |
| Seasonal ARIMA | 11,191.60 | 14,722.13 | 9.70% |
| Non-seasonal ARIMA | 11,393.12 | 13,774.17 | 10.05% |
| Seasonal Naive | 13,246.05 | 17,584.86 | 11.83% |
| Naive | 16,607.74 | 20,040.03 | 15.16% |

Weekday Mean achieved the lowest pooled MAE in the initial comparison.

### Outputs

```text
reports/
└── time_series/
    └── tlc_model_comparison/
        └── run_20261221_130431/
```

Important files:

- `model_comparison_summary.csv`
- `rolling_origin_predictions.csv`
- `rolling_origin_fold_metrics.csv`
- `model_fit_failures.csv`
- `01_rolling_origin_forecasts.png`
- `02_model_mae_comparison.png`
- `methodology_and_limitations.txt`
- `session_info.txt`

---

## 7. Forecast Error Diagnostics

The out-of-sample predictions were analyzed to investigate forecast bias, weekday-specific performance, fold stability, and residual autocorrelation.

### 7.1 Weekday Mean versus ETS

| Metric | Weekday Mean | ETS |
|---|---:|---:|
| Pooled MAE | 9,494.91 | 10,706.59 |
| Pooled RMSE | 12,311.92 | 14,346.20 |
| sMAPE | 8.41% | 9.49% |
| Mean forecast bias | -4,047.16 | +496.99 |
| Mean fold MASE | 0.922 | 1.047 |

Weekday Mean provides lower overall forecast errors.

ETS has a smaller aggregate bias, although this does not imply uniformly better forecasts across individual weekdays.

### 7.2 Weekday-specific error patterns

Weekday Mean tends to:

- Underforecast Mondays and Tuesdays.
- Overforecast demand from Wednesday through Sunday.
- Exhibit a particularly large overforecasting tendency on Saturdays.

ETS also shows weekday-specific variation, including underforecasting on Mondays and Tuesdays and overforecasting on Saturdays.

These patterns indicate that aggregate error metrics can conceal systematic weekday-specific errors.

The approximate reference boundary is ±0.302 for 42 observations.
This boundary is descriptive and is not a formal significance test.

Positive autocorrelation at early lags remains across all eight models.
This indicates that some temporal structure persists in the
out-of-sample forecast errors.

Although Weekday ARIMA Errors achieved the lowest pooled MAE and
sMAPE, its forecast errors remain autocorrelated. Lower pooled
forecast error does not imply uncorrelated forecast errors.

These results are descriptive diagnostics based on only 42
observations and should not be interpreted as formal evidence of
model superiority.

### Outputs

```text
reports/
└── time_series/
    └── tlc_forecast_error_diagnostics/
        └── run_20261221_144355/
```

Validation summary:

- 336 out-of-sample predictions across eight models and 42 validation dates.
- 48 fold-level model metrics across eight models and six rolling-origin folds.
- 11 output files generated in this run.

Key files:
- `oos_error_summary.csv`
- `oos_error_by_weekday.csv`
- `oos_error_acf.csv`
- `fold_level_winners.csv`
- `forecast_direction_summary.csv`
- `oos_predictions_with_weekday.csv`
- Forecast error plots
- Weekday MAE comparison plot
- Forecast error ACF plot

---

## 8. Model Refinement

### 8.1 Weekday Regression with Linear Trend

A weekday regression model with a linear time trend was introduced to assess whether an additional trend component improved the weekday benchmark.

| Metric | Weekday Mean | Weekday + Trend |
|---|---:|---:|
| Pooled MAE | 9,494.91 | 9,888.69 |
| Pooled RMSE | 12,311.92 | 13,051.59 |
| sMAPE | 8.41% | 8.77% |
| Mean bias | -4,047.16 | -2,694.42 |
| Mean fold MASE | 0.922 | 0.958 |

The additional trend term reduced aggregate forecast bias but increased MAE and RMSE.

It therefore did not improve overall forecast accuracy in this validation experiment.

### 8.2 Weekday Regression with ARIMA Errors

A dynamic regression model was introduced to combine:

- Weekday categorical effects.
- An autoregressive integrated moving-average error structure.

Conceptually:

```text
Daily TLC demand =
    Weekday effects
    + ARIMA error process
```

The ARIMA error order was selected independently within each training fold.

Selected ARIMA orders:

| Fold | Selected error order |
|---:|---|
| 1 | ARIMA(0,1,1) |
| 2 | ARIMA(1,0,0) |
| 3 | ARIMA(1,0,0) |
| 4 | ARIMA(1,0,0) |
| 5 | ARIMA(1,0,0) |
| 6 | ARIMA(2,0,0) |

The selected orders were not completely stable across the six folds.

### 8.3 Final Eight-Model Comparison

The final comparison included eight candidate models, all evaluated on the same 42 out-of-sample dates.

| Model | Pooled MAE | Pooled RMSE | sMAPE |
|---|---:|---:|---:|
| **Weekday + ARIMA Errors** | **8,995.20** | 12,607.33 | **7.86%** |
| Weekday Mean | 9,494.91 | **12,311.92** | 8.41% |
| Weekday + Trend | 9,888.69 | 13,051.59 | 8.77% |
| ETS | 10,706.59 | 14,346.20 | 9.49% |
| Seasonal ARIMA | 11,191.60 | 14,722.13 | 9.70% |
| Non-seasonal ARIMA | 11,393.12 | 13,774.17 | 10.05% |
| Seasonal Naive | 13,246.05 | 17,584.86 | 11.83% |
| Naive | 16,607.74 | 20,040.03 | 15.16% |

The Weekday Regression with ARIMA Errors model achieved:

- The lowest pooled MAE.
- The lowest sMAPE.
- A mean fold MASE of approximately 0.881.
- The lowest MAE in two of the six validation folds.

Its pooled MAE was approximately 5.26% lower than the Weekday Mean benchmark.

However, Weekday Mean achieved a slightly lower pooled RMSE. The dynamic regression also retained short-lag forecast error autocorrelation.

Consequently, the dynamic regression is treated as the leading experimental candidate rather than a production-approved forecasting model.

### Outputs

```text
reports/
└── time_series/
    └── tlc_weekday_arima_errors/
        └── run_20261221_143347/
```

Important files:

- `dynamic_regression_model_comparison.csv`
- `dynamic_regression_predictions.csv`
- `dynamic_regression_fold_metrics.csv`
- `dynamic_regression_arima_orders.csv`
- `comparison_error_acf.csv`
- `model_fit_failures.csv`
- `01_dynamic_regression_model_comparison.png`
- `methodology_and_limitations.txt`
- `session_info.txt`

---

## 9. Overall Model Assessment

The current experimental model roles are:

| Role | Model | Assessment |
|---|---|---|
| Leading experimental candidate | Weekday Regression with ARIMA Errors | Lowest pooled MAE and sMAPE |
| Simple benchmark | Weekday Mean | Lower pooled RMSE and simpler structure |
| Alternative benchmark | ETS | Smaller aggregate forecast bias |

No final production model has been selected.

No formal statistical superiority claim has been established between the candidate models.

The current ranking should be interpreted as an empirical comparison within the Q2 2024 validation period.

---

## 10. Limitations

### Data limitations

- Only 91 daily observations are available.
- The analysis covers one quarter.
- Only 13 weekly cycles are observed.
- Annual seasonality cannot be reliably evaluated.
- The validation period contains only 42 observations per model.

### Modeling limitations

- The initial training window contains only 49 observations.
- Only six rolling-origin folds are available.
- ARIMA error orders vary across folds.
- Short-lag autocorrelation remains in out-of-sample errors.
- ACF estimates are uncertain with only 42 observations.
- Model rankings may change with a different evaluation period.
- No independent multi-quarter or multi-year test period is available.

### Interpretation limitations

- Results describe Q2 2024 only.
- They should not be generalized to other quarters or years without additional validation.
- Forecast accuracy does not establish causal relationships.
- No missing observations were artificially imputed for forecasting.
- Source Gold data were not modified.
- No production readiness or operational forecasting performance is claimed.

---

## 11. Reproducibility

Run the scripts from the project root using R 4.6.2.

```powershell
$rscript = "C:\Program Files\R\R-4.6.2\bin\Rscript.exe"

& $rscript -e "source('R/05_time_series/01_tlc_time_series_diagnostics.R')"

& $rscript -e "source('R/05_time_series/02_tlc_forecasting_model_comparison.R')"

& $rscript -e "source('R/05_time_series/03_tlc_forecast_error_diagnostics.R')"

& $rscript -e "source('R/05_time_series/04_tlc_weekday_trend_refinement.R')"

& $rscript -e "source('R/05_time_series/05_tlc_weekday_arima_errors.R')"
```

### Required R packages

- `arrow`
- `dplyr`
- `ggplot2`
- `forecast`
- `tseries`
- `urca`

### Output organization

All generated reports, CSV files, plots, and methodology records are stored under:

```text
reports/
└── time_series/
```

Each execution creates a separate timestamped output directory. Previous outputs are retained.

The scripts read Gold data without modifying source files.

---

## 12. Stage Completion

| Deliverable | Status |
|---|---|
| Gold data loading and validation | Completed |
| Descriptive time-series analysis | Completed |
| Weekly STL decomposition | Completed |
| ACF/PACF diagnostics | Completed |
| ADF/KPSS stationarity testing | Completed |
| Initial forecasting benchmark comparison | Completed |
| Expanding-window rolling-origin validation | Completed |
| Forecast error diagnostics | Completed |
| Weekday trend refinement | Completed |
| Dynamic regression with ARIMA errors | Completed |
| Model comparison documentation | Completed |
| Production forecasting model approval | Not selected |

**Overall status: COMPLETED – EXPERIMENTAL TIME-SERIES ANALYSIS AND FORECAST MODEL EVALUATION.**