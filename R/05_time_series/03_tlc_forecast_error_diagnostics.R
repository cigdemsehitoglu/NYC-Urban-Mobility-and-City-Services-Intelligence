# ============================================================
# NYC Urban Mobility & City Services Intelligence
# 05 - Time Series Analysis
# 03 - Out-of-Sample Forecast Error Diagnostics
# ============================================================

suppressPackageStartupMessages({
  library(ggplot2)
})

cat("\n============================================================\n")
cat("TLC OUT-OF-SAMPLE FORECAST ERROR DIAGNOSTICS\n")
cat("============================================================\n")

# ------------------------------------------------------------
# 1. Paths
# ------------------------------------------------------------

project_root <- getwd()

dynamic_runs_root <- file.path(
  project_root,
  "reports",
  "time_series",
  "tlc_weekday_arima_errors"
)

if (!dir.exists(dynamic_runs_root)) {
  stop("Dynamic regression output directory not found.")
}

candidate_dirs <- list.dirs(
  dynamic_runs_root,
  recursive = FALSE,
  full.names = TRUE
)

valid_dirs <- candidate_dirs[
  vapply(candidate_dirs, function(run_dir) {
    file.exists(file.path(run_dir, "all_model_predictions.csv")) &&
      file.exists(file.path(run_dir, "dynamic_regression_fold_metrics.csv"))
  }, logical(1))
]

if (length(valid_dirs) == 0) {
  stop("No valid eight-model prediction run found.")
}

source_dir <- valid_dirs[
  order(basename(valid_dirs), decreasing = TRUE)[1]
]

cat("SELECTED EIGHT-MODEL RUN:", source_dir, "\n")

prediction_path <- file.path(
  source_dir,
  "all_model_predictions.csv"
)

fold_metrics_path <- file.path(
  source_dir,
  "dynamic_regression_fold_metrics.csv"
)
run_id <- format(Sys.time(), "%Y%m%d_%H%M%S")

output_dir <- file.path(
  project_root,
  "reports",
  "time_series",
  "tlc_forecast_error_diagnostics",
  paste0("run_", run_id)
)

dir.create(
  output_dir,
  recursive = TRUE,
  showWarnings = FALSE
)

# ------------------------------------------------------------
# 2. Load validation predictions
# ------------------------------------------------------------

pred <- read.csv(
  prediction_path,
  stringsAsFactors = FALSE
)

# Load baseline metrics for six original models.
baseline_root <- file.path(
  project_root,
  "reports",
  "time_series",
  "tlc_model_comparison"
)

baseline_dirs <- list.dirs(
  baseline_root,
  recursive = FALSE,
  full.names = TRUE
)

baseline_dirs <- baseline_dirs[
  vapply(baseline_dirs, function(d) {
    file.exists(file.path(d, "rolling_origin_fold_metrics.csv"))
  }, logical(1))
]

if (length(baseline_dirs) == 0) {
  stop("No baseline fold metric run found.")
}

baseline_dir <- baseline_dirs[
  order(basename(baseline_dirs), decreasing = TRUE)[1]
]

baseline_metrics <- read.csv(
  file.path(baseline_dir, "rolling_origin_fold_metrics.csv"),
  stringsAsFactors = FALSE
)

# Load weekday trend refinement metrics.
trend_root <- file.path(
  project_root,
  "reports",
  "time_series",
  "tlc_weekday_trend_refinement"
)

trend_dirs <- list.dirs(
  trend_root,
  recursive = FALSE,
  full.names = TRUE
)

trend_dirs <- trend_dirs[
  vapply(trend_dirs, function(d) {
    file.exists(file.path(d, "weekday_trend_fold_metrics.csv"))
  }, logical(1))
]

if (length(trend_dirs) == 0) {
  stop("No weekday trend fold metric run found.")
}

trend_dir <- trend_dirs[
  order(basename(trend_dirs), decreasing = TRUE)[1]
]

trend_metrics <- read.csv(
  file.path(trend_dir, "weekday_trend_fold_metrics.csv"),
  stringsAsFactors = FALSE
)

# Load dynamic regression metrics from the selected eight-model run.
dynamic_metrics <- read.csv(
  fold_metrics_path,
  stringsAsFactors = FALSE
)

fold_metrics <- rbind(
  baseline_metrics,
  trend_metrics,
  dynamic_metrics
)

cat("BASELINE METRIC RUN:", baseline_dir, "\n")
cat("TREND METRIC RUN:", trend_dir, "\n")
cat("DYNAMIC METRIC RUN:", source_dir, "\n")
cat("COMBINED FOLD METRIC ROWS:", nrow(fold_metrics), "\n")
required_prediction_columns <- c(
  "fold",
  "model",
  "date",
  "actual",
  "predicted",
  "error",
  "abs_error"
)

required_metric_columns <- c(
  "fold",
  "model",
  "MAE",
  "RMSE",
  "sMAPE_pct",
  "MASE"
)

if (!all(required_prediction_columns %in% names(pred))) {
  stop("Required prediction columns are missing.")
}

if (!all(required_metric_columns %in% names(fold_metrics))) {
  stop("Required fold metric columns are missing.")
}

pred$date <- as.Date(pred$date)

pred$fold <- as.integer(pred$fold)
fold_metrics$fold <- as.integer(fold_metrics$fold)

metric_models <- c(
  "Weekday_Mean",
  "Weekday_Trend_Regression",
  "ETS",
  "ARIMA_Weekly_Seasonal",
  "ARIMA_Nonseasonal",
  "Seasonal_Naive",
  "Naive",
  "Weekday_ARIMA_Errors"
)

fold_metrics$MAE <- as.numeric(fold_metrics$MAE)
fold_metrics$RMSE <- as.numeric(fold_metrics$RMSE)
fold_metrics$sMAPE_pct <- as.numeric(fold_metrics$sMAPE_pct)
fold_metrics$MASE <- as.numeric(fold_metrics$MASE)

if (
  nrow(fold_metrics) != 48 ||
  length(unique(fold_metrics$model)) != 8 ||
  !setequal(unique(fold_metrics$model), metric_models)
) {
  stop("Combined fold metrics must contain exactly 48 rows for eight models.")
}

if (anyNA(fold_metrics[c("fold", "MAE", "RMSE", "sMAPE_pct", "MASE")])) {
  stop("Missing or invalid values in combined fold metrics.")
}

if (anyDuplicated(fold_metrics[c("model", "fold")])) {
  stop("Duplicate model-fold metric records found.")
}

if (any(table(fold_metrics$model) != 6)) {
  stop("Each model must contain exactly six fold metric records.")
}

if (!setequal(unique(fold_metrics$fold), 1:6)) {
  stop("Fold metric records must cover folds 1 through 6.")
}

cat("FOLD METRIC VALIDATION: PASS\n")
cat("FOLD METRIC MODELS:", length(unique(fold_metrics$model)), "\n")
cat("FOLD METRIC RECORDS:", nrow(fold_metrics), "\n")

numeric_columns <- c(
  "actual",
  "predicted",
  "error",
  "abs_error",
  "squared_error"
)

for (column_name in numeric_columns) {
  if (column_name %in% names(pred)) {
    pred[[column_name]] <- as.numeric(pred[[column_name]])
  }
}

if (anyNA(pred$date) ||
    anyNA(pred$actual) ||
    anyNA(pred$predicted) ||
    anyNA(pred$error)) {
  stop("Missing values found in validation predictions.")
}

if (anyDuplicated(pred[c("model", "date")])) {
  stop("Duplicate model-date prediction records found.")
}

# ------------------------------------------------------------
# 3. Validate common out-of-sample dates
# ------------------------------------------------------------

models <- sort(unique(pred$model))

reference_dates <- sort(unique(
  pred$date[pred$model == models[1]]
))

expected_days <- 42
expected_folds <- 6

if (length(models) != 8) {
  stop("Expected eight candidate models.")
}

if (length(reference_dates) != expected_days) {
  stop("Expected 42 validation dates per model.")
}

for (model_name in models) {

  model_data <- pred[
    pred$model == model_name,
    ,
    drop = FALSE
  ]

  if (nrow(model_data) != expected_days) {
    stop("Unexpected validation record count: ", model_name)
  }

  if (!all(sort(model_data$date) == reference_dates)) {
    stop("Validation date mismatch: ", model_name)
  }
}

if (length(unique(pred$fold)) != expected_folds) {
  stop("Expected six validation folds.")
}

if (nrow(pred) != length(models) * expected_days) {
  stop("Unexpected total prediction count.")
}

cat("\nVALIDATION DATA: PASS\n")
cat("MODELS:", length(models), "\n")
cat("VALIDATION DAYS PER MODEL:", expected_days, "\n")
cat("TOTAL PREDICTION RECORDS:", nrow(pred), "\n")
cat("FOLDS:", expected_folds, "\n")

# ------------------------------------------------------------
# 4. Weekday classification
# ------------------------------------------------------------

weekday_number <- as.POSIXlt(pred$date)$wday

weekday_number <- ((weekday_number + 6) %% 7) + 1

weekday_labels <- c(
  "Monday",
  "Tuesday",
  "Wednesday",
  "Thursday",
  "Friday",
  "Saturday",
  "Sunday"
)

pred$weekday <- factor(
  weekday_labels[weekday_number],
  levels = weekday_labels
)

# Positive error = underforecast
# Negative error = overforecast
pred$forecast_direction <- ifelse(
  pred$error > 0,
  "Underforecast",
  ifelse(
    pred$error < 0,
    "Overforecast",
    "Exact"
  )
)

# ------------------------------------------------------------
# 5. Fold winner calculation
# ------------------------------------------------------------

fold_winners <- do.call(
  rbind,
  lapply(
    split(fold_metrics, fold_metrics$fold),
    function(d) {

      best_mae <- min(d$MAE)

      winners <- d[
        abs(d$MAE - best_mae) < 1e-8,
        c("fold", "model", "MAE"),
        drop = FALSE
      ]

      winners
    }
  )
)

write.csv(
  fold_winners,
  file.path(output_dir, "fold_level_winners.csv"),
  row.names = FALSE
)

# ------------------------------------------------------------
# 6. Pooled error metrics and stability
# ------------------------------------------------------------

summary_rows <- lapply(
  models,
  function(model_name) {

    d <- pred[
      pred$model == model_name,
      ,
      drop = FALSE
    ]

    fm <- fold_metrics[
      fold_metrics$model == model_name,
      ,
      drop = FALSE
    ]

    err <- d$error
    actual <- d$actual
    forecast <- d$predicted

    denominator <- abs(actual) + abs(forecast)

    smape_values <- ifelse(
      denominator == 0,
      0,
      200 * abs(err) / denominator
    )

    data.frame(
      model = model_name,
      validation_days = nrow(d),
      mean_error_bias = mean(err),
      MAE = mean(abs(err)),
      RMSE = sqrt(mean(err^2)),
      sMAPE_pct = mean(smape_values),
      median_absolute_error = median(abs(err)),
      sd_absolute_error = sd(abs(err)),
      maximum_absolute_error = max(abs(err)),
      underforecast_days = sum(err > 0),
      overforecast_days = sum(err < 0),
      exact_forecast_days = sum(err == 0),
      mean_fold_MAE = mean(fm$MAE),
      sd_fold_MAE = sd(fm$MAE),
      minimum_fold_MAE = min(fm$MAE),
      maximum_fold_MAE = max(fm$MAE),
      mean_fold_MASE = mean(fm$MASE),
      fold_wins = sum(fold_winners$model == model_name),
      stringsAsFactors = FALSE
    )
  }
)

error_summary <- do.call(
  rbind,
  summary_rows
)

error_summary <- error_summary[
  order(error_summary$MAE),
]

error_summary$rank_by_MAE <- seq_len(
  nrow(error_summary)
)

write.csv(
  error_summary,
  file.path(output_dir, "oos_error_summary.csv"),
  row.names = FALSE
)

# ------------------------------------------------------------
# 7. Error metrics by weekday
# ------------------------------------------------------------

weekday_rows <- list()

for (model_name in models) {

  for (day_name in weekday_labels) {

    d <- pred[
      pred$model == model_name &
        as.character(pred$weekday) == day_name,
      ,
      drop = FALSE
    ]

    if (nrow(d) == 0) {
      next
    }

    weekday_rows[[length(weekday_rows) + 1]] <-
      data.frame(
        model = model_name,
        weekday = day_name,
        observations = nrow(d),
        mean_error_bias = mean(d$error),
        MAE = mean(abs(d$error)),
        RMSE = sqrt(mean(d$error^2))
      )
  }
}

weekday_errors <- do.call(
  rbind,
  weekday_rows
)

weekday_errors$weekday <- factor(
  weekday_errors$weekday,
  levels = weekday_labels
)

weekday_errors <- weekday_errors[
  order(
    weekday_errors$model,
    weekday_errors$weekday
  ),
]

write.csv(
  weekday_errors,
  file.path(output_dir, "oos_error_by_weekday.csv"),
  row.names = FALSE
)

# ------------------------------------------------------------
# 8. Forecast error autocorrelation
# ------------------------------------------------------------

acf_rows <- list()

for (model_name in models) {

  d <- pred[
    pred$model == model_name,
    ,
    drop = FALSE
  ]

  d <- d[order(d$date), ]

  error_acf <- stats::acf(
    d$error,
    lag.max = 14,
    plot = FALSE
  )

  acf_values <- as.numeric(error_acf$acf)[-1]

  acf_rows[[length(acf_rows) + 1]] <-
    data.frame(
      model = model_name,
      lag = seq_along(acf_values),
      acf = acf_values,
      stringsAsFactors = FALSE
    )
}

error_acf <- do.call(
  rbind,
  acf_rows
)

write.csv(
  error_acf,
  file.path(output_dir, "oos_error_acf.csv"),
  row.names = FALSE
)

# ------------------------------------------------------------
# 9. Prediction direction summary
# ------------------------------------------------------------

direction_summary <- aggregate(
  error ~ model + forecast_direction,
  data = pred,
  FUN = length
)

names(direction_summary)[3] <- "observations"

write.csv(
  direction_summary,
  file.path(output_dir, "forecast_direction_summary.csv"),
  row.names = FALSE
)

# ------------------------------------------------------------
# 10. Save enriched prediction records
# ------------------------------------------------------------

write.csv(
  pred,
  file.path(output_dir, "oos_predictions_with_weekday.csv"),
  row.names = FALSE
)

# ------------------------------------------------------------
# 11. Visual diagnostics
# ------------------------------------------------------------

p_error <- ggplot(
  pred,
  aes(x = date, y = error)
) +
  geom_hline(
    yintercept = 0,
    linetype = "dashed"
  ) +
  geom_line(
    linewidth = 0.65
  ) +
  facet_wrap(
    ~ model,
    ncol = 2
  ) +
  labs(
    title = "Out-of-Sample Forecast Errors",
    subtitle = "Positive values indicate underforecasting",
    x = "Date",
    y = "Actual minus predicted trips"
  ) +
  theme_minimal()

ggsave(
  file.path(output_dir, "01_oos_forecast_errors.png"),
  p_error,
  width = 12,
  height = 10,
  dpi = 150
)

p_weekday <- ggplot(
  weekday_errors,
  aes(
    x = weekday,
    y = MAE,
    group = model,
    color = model
  )
) +
  geom_line(linewidth = 0.7) +
  geom_point(size = 2) +
  labs(
    title = "Forecast MAE by Weekday",
    x = "Weekday",
    y = "Mean Absolute Error",
    color = "Model"
  ) +
  theme_minimal() +
  theme(
    axis.text.x = element_text(
      angle = 35,
      hjust = 1
    )
  )

ggsave(
  file.path(output_dir, "02_oos_mae_by_weekday.png"),
  p_weekday,
  width = 12,
  height = 7,
  dpi = 150
)

p_acf <- ggplot(
  error_acf,
  aes(
    x = lag,
    y = acf,
    group = model,
    color = model
  )
) +
  geom_hline(
    yintercept = 0,
    linetype = "dashed"
  ) +
  geom_line(linewidth = 0.7) +
  geom_point(size = 1.5) +
  facet_wrap(
    ~ model,
    ncol = 2
  ) +
  scale_x_continuous(
    breaks = seq(1, 14, 1)
  ) +
  labs(
    title = "ACF of Out-of-Sample Forecast Errors",
    x = "Lag (days)",
    y = "Autocorrelation"
  ) +
  theme_minimal() +
  theme(
    legend.position = "none"
  )

ggsave(
  file.path(output_dir, "03_oos_error_acf.png"),
  p_acf,
  width = 12,
  height = 10,
  dpi = 150
)

# ------------------------------------------------------------
# 12. Methodology and limitations
# ------------------------------------------------------------

methodology <- c(
  "NYC URBAN MOBILITY & CITY SERVICES INTELLIGENCE",
  "OUT-OF-SAMPLE FORECAST ERROR DIAGNOSTICS",
  "",
  "SOURCE",
  "Rolling-origin predictions from the model comparison stage.",
  "Source Gold data were not modified.",
  "",
  "VALIDATION",
  "Eight models evaluated on the same 42 dates.",
  "Six consecutive seven-day validation folds.",
  "",
  "ERROR DEFINITION",
  "Forecast error = actual demand minus predicted demand.",
  "Positive bias indicates underforecasting.",
  "Negative bias indicates overforecasting.",
  "",
  "DIAGNOSTICS",
  "Pooled MAE and RMSE.",
  "sMAPE and median absolute error.",
  "Fold-level MAE dispersion and fold wins.",
  "Error performance by weekday.",
  "ACF of chronological out-of-sample errors (lags 1-14).",
  "Approximate ACF reference boundary: plus/minus 0.302 for 42 observations.",
  "The reference boundary is descriptive, not a formal significance test.",
  "",
  "INTERPRETATION",
  "Forecast errors are evaluated descriptively.",
  "ACF is diagnostic and not a formal model selection test.",
  "Fold wins are descriptive, not independent statistical evidence.",
  "",
  "LIMITATIONS",
  "Only 42 out-of-sample dates are available.",
  "Only six weekly validation folds are available.",
  "All folds belong to the same Q2 2024 period.",
  "Error autocorrelation estimates are uncertain in this small sample.",
  "Positive autocorrelation at early lags remains across the evaluated models.",
  "Lower pooled forecast error does not imply uncorrelated forecast errors.",
  "No formal claim of statistically significant model superiority.",
  "No causal inference.",
  "",
  "NEXT STEP",
  "Use error diagnostics to assess model stability.",
  "Do not select a final forecasting model from MAE alone."
)

writeLines(
  methodology,
  file.path(output_dir, "methodology_and_limitations.txt"),
  useBytes = TRUE
)

writeLines(
  capture.output(sessionInfo()),
  file.path(output_dir, "session_info.txt"),
  useBytes = TRUE
)

# ------------------------------------------------------------
# 13. Final status
# ------------------------------------------------------------

cat("\n============================================================\n")
cat("OOS ERROR DIAGNOSTICS COMPLETED\n")
cat("============================================================\n")

cat("\nERROR SUMMARY\n")
print(error_summary)

cat("\nFOLD WINNERS\n")
print(fold_winners)

cat("\nMODEL ERRORS BY DIRECTION\n")
print(direction_summary)

cat("\nOUTPUT FILES:", length(list.files(output_dir)), "\n")
cat("OUTPUT DIRECTORY:", output_dir, "\n")
cat("SOURCE DATA MODIFIED: NO\n")
cat("FORMAL SUPERIORITY CLAIM: NO\n")
cat("CAUSAL CLAIMS: NONE\n")

cat("\nOOS ERROR DIAGNOSTICS STATUS: COMPLETED\n")