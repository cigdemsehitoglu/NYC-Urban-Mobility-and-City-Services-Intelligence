# ============================================================
# NYC Urban Mobility & City Services Intelligence
# 05 - Time Series Analysis
# 02 - TLC Forecasting Model Comparison
#
# Validation:
#   Expanding-window rolling-origin validation
#   Initial training window: 49 days
#   Forecast horizon: 7 days
#   Step size: 7 days
#   Expected folds: 6
#
# Models:
#   Seasonal Naive
#   Weekday Mean
#   Naive
#   ETS
#   Seasonal ARIMA
#   Non-seasonal ARIMA
#
# No source data modification.
# No causal claims.
# ============================================================

suppressPackageStartupMessages({
  library(arrow)
  library(forecast)
  library(ggplot2)
})

cat("\n============================================================\n")
cat("TLC FORECASTING MODEL COMPARISON\n")
cat("============================================================\n")

# ------------------------------------------------------------
# 1. Paths and dependencies
# ------------------------------------------------------------

project_root <- getwd()

gold_dir <- file.path(
  project_root,
  "data",
  "gold",
  "nyc_mobility_services_q2_2024"
)

fact_path <- file.path(gold_dir, "fact_tlc_daily.parquet")
date_path <- file.path(gold_dir, "dim_date.parquet")

if (!file.exists(fact_path) || !file.exists(date_path)) {
  stop("Required Gold Parquet files not found.")
}

run_id <- format(Sys.time(), "%Y%m%d_%H%M%S")

output_dir <- file.path(
  project_root,
  "reports",
  "time_series",
  "tlc_model_comparison",
  paste0("run_", run_id)
)

dir.create(
  output_dir,
  recursive = TRUE,
  showWarnings = FALSE
)

# ------------------------------------------------------------
# 2. Load and join Gold data
# ------------------------------------------------------------

fact <- as.data.frame(
  arrow::read_parquet(fact_path)
)

date_dim <- as.data.frame(
  arrow::read_parquet(date_path)
)

required_fact_columns <- c("date_key", "total_trips")
required_date_columns <- c("date_key", "calendar_date")

if (!all(required_fact_columns %in% names(fact))) {
  stop("Required fact columns are missing.")
}

if (!all(required_date_columns %in% names(date_dim))) {
  stop("Required date dimension columns are missing.")
}

fact_daily <- data.frame(
  join_key = as.character(fact[["date_key"]]),
  total_trips = as.numeric(fact[["total_trips"]])
)

calendar <- data.frame(
  join_key = as.character(date_dim[["date_key"]]),
  date = as.Date(date_dim[["calendar_date"]])
)

if (anyDuplicated(fact_daily$join_key)) {
  stop("Duplicate date keys found in daily fact.")
}

if (anyDuplicated(calendar$join_key)) {
  stop("Duplicate date keys found in date dimension.")
}

daily <- merge(
  fact_daily,
  calendar,
  by = "join_key",
  all = FALSE
)

daily <- daily[
  order(daily$date),
  c("date", "total_trips")
]

# ------------------------------------------------------------
# 3. Validate time series
# ------------------------------------------------------------

expected_dates <- seq.Date(
  as.Date("2024-04-01"),
  as.Date("2024-06-30"),
  by = "day"
)

if (
  nrow(daily) != 91 ||
  anyNA(daily$date) ||
  anyNA(daily$total_trips) ||
  !all(daily$date == expected_dates)
) {
  stop("Daily time series validation failed.")
}

if (any(!is.finite(daily$total_trips)) ||
    any(daily$total_trips < 0)) {
  stop("Invalid trip count values detected.")
}

cat("\nDATA VALIDATION: PASS\n")
cat("OBSERVATIONS:", nrow(daily), "\n")
cat("TOTAL TRIPS:", sum(daily$total_trips), "\n")

# ------------------------------------------------------------
# 4. Rolling-origin configuration
# ------------------------------------------------------------

initial_window <- 49
horizon <- 7
step_size <- 7

origins <- seq(
  from = initial_window,
  to = nrow(daily) - horizon,
  by = step_size
)

if (length(origins) != 6) {
  stop(
    "Unexpected rolling-origin fold count: ",
    length(origins)
  )
}

cat("\nVALIDATION DESIGN\n")
cat("INITIAL WINDOW:", initial_window, "days\n")
cat("HORIZON:", horizon, "days\n")
cat("STEP SIZE:", step_size, "days\n")
cat("FOLDS:", length(origins), "\n")

# ------------------------------------------------------------
# 5. Model forecast function
# ------------------------------------------------------------

predict_model <- function(
  model_name,
  train_y,
  train_dates,
  future_dates,
  h
) {

  train_ts <- stats::ts(
    train_y,
    frequency = 7
  )

  if (model_name == "Seasonal_Naive") {

    fit <- forecast::snaive(
      train_ts,
      h = h
    )

    return(as.numeric(fit$mean))
  }

  if (model_name == "Weekday_Mean") {

    train_weekday <- as.POSIXlt(train_dates)$wday
    future_weekday <- as.POSIXlt(future_dates)$wday

    weekday_means <- tapply(
      train_y,
      train_weekday,
      mean
    )

    prediction <- as.numeric(
      weekday_means[as.character(future_weekday)]
    )

    prediction[is.na(prediction)] <- mean(train_y)

    return(prediction)
  }

  if (model_name == "Naive") {

    fit <- forecast::naive(
      train_ts,
      h = h
    )

    return(as.numeric(fit$mean))
  }

  if (model_name == "ETS") {

    fit <- forecast::ets(train_ts)

    prediction <- forecast::forecast(
      fit,
      h = h
    )

    return(as.numeric(prediction$mean))
  }

  if (model_name == "ARIMA_Weekly_Seasonal") {

    fit <- forecast::auto.arima(
      train_ts,
      seasonal = TRUE,
      stepwise = TRUE,
      approximation = FALSE,
      max.p = 2,
      max.q = 2,
      max.P = 1,
      max.Q = 1,
      max.order = 5,
      max.d = 1,
      max.D = 1,
      allowmean = TRUE,
      allowdrift = TRUE,
      trace = FALSE
    )

    prediction <- forecast::forecast(
      fit,
      h = h
    )

    return(as.numeric(prediction$mean))
  }

  if (model_name == "ARIMA_Nonseasonal") {

    fit <- forecast::auto.arima(
      train_ts,
      seasonal = FALSE,
      stepwise = TRUE,
      approximation = FALSE,
      max.p = 3,
      max.q = 3,
      max.order = 5,
      max.d = 1,
      allowmean = TRUE,
      allowdrift = TRUE,
      trace = FALSE
    )

    prediction <- forecast::forecast(
      fit,
      h = h
    )

    return(as.numeric(prediction$mean))
  }

  stop("Unknown model: ", model_name)
}

# ------------------------------------------------------------
# 6. Candidate models
# ------------------------------------------------------------

candidate_models <- c(
  "Seasonal_Naive",
  "Weekday_Mean",
  "Naive",
  "ETS",
  "ARIMA_Weekly_Seasonal",
  "ARIMA_Nonseasonal"
)

prediction_rows <- list()
metric_rows <- list()
failure_rows <- list()

# ------------------------------------------------------------
# 7. Expanding-window validation
# ------------------------------------------------------------

for (fold_id in seq_along(origins)) {

  origin <- origins[fold_id]

  train_index <- seq_len(origin)

  test_index <- seq.int(
    origin + 1,
    origin + horizon
  )

  train_y <- daily$total_trips[train_index]
  train_dates <- daily$date[train_index]

  actual <- daily$total_trips[test_index]
  test_dates <- daily$date[test_index]

  mase_scale <- mean(
    abs(
      train_y[8:length(train_y)] -
        train_y[1:(length(train_y) - 7)]
    )
  )

  cat(
    "\nFOLD:", fold_id,
    "| TRAIN:", length(train_y),
    "| TEST:", length(actual),
    "| ORIGIN:", as.character(max(train_dates)),
    "\n"
  )

  for (model_name in candidate_models) {

    fit_result <- tryCatch(
      {

        prediction <- predict_model(
          model_name = model_name,
          train_y = train_y,
          train_dates = train_dates,
          future_dates = test_dates,
          h = horizon
        )

        if (
          length(prediction) != horizon ||
          any(!is.finite(prediction))
        ) {
          stop("Invalid forecast vector.")
        }

        list(
          prediction = prediction,
          error = NA_character_
        )
      },
      error = function(e) {
        list(
          prediction = NULL,
          error = conditionMessage(e)
        )
      }
    )

    if (is.null(fit_result$prediction)) {

      failure_rows[[length(failure_rows) + 1]] <- data.frame(
        fold = fold_id,
        model = model_name,
        error = fit_result$error,
        stringsAsFactors = FALSE
      )

      cat("  FAILED:", model_name, "\n")
      next
    }

    prediction <- fit_result$prediction

    errors <- actual - prediction

    smape_denominator <- abs(actual) + abs(prediction)

    smape_values <- ifelse(
      smape_denominator == 0,
      0,
      200 * abs(errors) / smape_denominator
    )

    fold_mae <- mean(abs(errors))
    fold_rmse <- sqrt(mean(errors^2))
    fold_smape <- mean(smape_values)
    fold_mase <- fold_mae / mase_scale

    prediction_rows[[length(prediction_rows) + 1]] <-
      data.frame(
        fold = fold_id,
        model = model_name,
        origin_date = max(train_dates),
        date = test_dates,
        actual = actual,
        predicted = prediction,
        error = errors,
        abs_error = abs(errors),
        squared_error = errors^2,
        negative_prediction = prediction < 0
      )

    metric_rows[[length(metric_rows) + 1]] <-
      data.frame(
        fold = fold_id,
        model = model_name,
        training_observations = length(train_y),
        MAE = fold_mae,
        RMSE = fold_rmse,
        sMAPE_pct = fold_smape,
        MASE = fold_mase
      )

    cat(
      "  COMPLETED:", model_name,
      "| MAE:", round(fold_mae, 2),
      "| RMSE:", round(fold_rmse, 2),
      "\n"
    )
  }
}

# ------------------------------------------------------------
# 8. Consolidate validation results
# ------------------------------------------------------------

if (length(prediction_rows) == 0 ||
    length(metric_rows) == 0) {
  stop("No model completed validation.")
}

predictions <- do.call(
  rbind,
  prediction_rows
)

fold_metrics <- do.call(
  rbind,
  metric_rows
)

write.csv(
  predictions,
  file.path(output_dir, "rolling_origin_predictions.csv"),
  row.names = FALSE
)

write.csv(
  fold_metrics,
  file.path(output_dir, "rolling_origin_fold_metrics.csv"),
  row.names = FALSE
)

# ------------------------------------------------------------
# 9. Model comparison summary
# ------------------------------------------------------------

mean_metrics <- aggregate(
  cbind(MAE, RMSE, sMAPE_pct, MASE) ~ model,
  data = fold_metrics,
  FUN = mean
)

names(mean_metrics)[-1] <- paste0(
  "mean_fold_",
  names(mean_metrics)[-1]
)

models_available <- unique(predictions$model)

pooled_metrics <- do.call(
  rbind,
  lapply(models_available, function(model_name) {

    d <- predictions[
      predictions$model == model_name,
      ,
      drop = FALSE
    ]

    data.frame(
      model = model_name,
      validation_days = nrow(d),
      validation_folds = length(unique(d$fold)),
      pooled_MAE = mean(abs(d$error)),
      pooled_RMSE = sqrt(mean(d$error^2)),
      pooled_sMAPE_pct = mean(
        ifelse(
          abs(d$actual) + abs(d$predicted) == 0,
          0,
          200 * abs(d$error) /
            (abs(d$actual) + abs(d$predicted))
        )
      ),
      negative_forecast_count = sum(d$negative_prediction)
    )
  })
)

model_summary <- merge(
  mean_metrics,
  pooled_metrics,
  by = "model",
  all = TRUE
)

model_summary$complete_validation <-
  model_summary$validation_folds == length(origins)

model_summary$rank_by_pooled_MAE <- NA_integer_

complete_rows <- which(
  model_summary$complete_validation
)

if (length(complete_rows) > 0) {

  model_summary$rank_by_pooled_MAE[complete_rows] <-
    rank(
      model_summary$pooled_MAE[complete_rows],
      ties.method = "min"
    )
}

model_summary <- model_summary[
  order(
    !model_summary$complete_validation,
    model_summary$pooled_MAE
  ),
]

write.csv(
  model_summary,
  file.path(output_dir, "model_comparison_summary.csv"),
  row.names = FALSE
)

# ------------------------------------------------------------
# 10. Model failures
# ------------------------------------------------------------

if (length(failure_rows) > 0) {

  failures <- do.call(
    rbind,
    failure_rows
  )

} else {

  failures <- data.frame(
    fold = integer(),
    model = character(),
    error = character()
  )
}

write.csv(
  failures,
  file.path(output_dir, "model_fit_failures.csv"),
  row.names = FALSE
)

# ------------------------------------------------------------
# 11. Validation plots
# ------------------------------------------------------------

p_validation <- ggplot(
  predictions,
  aes(x = date)
) +
  geom_line(
    aes(y = actual),
    color = "grey30",
    linewidth = 0.55
  ) +
  geom_line(
    aes(y = predicted, color = model),
    linewidth = 0.7
  ) +
  facet_wrap(
    ~ model,
    ncol = 1
  ) +
  labs(
    title = "TLC Rolling-Origin Forecast Validation",
    subtitle = "Grey: actual demand | Colored: model forecasts",
    x = "Date",
    y = "Daily trips",
    color = "Model"
  ) +
  theme_minimal()

ggsave(
  file.path(output_dir, "01_rolling_origin_forecasts.png"),
  p_validation,
  width = 12,
  height = 14,
  dpi = 150
)

p_errors <- ggplot(
  fold_metrics,
  aes(x = model, y = MAE)
) +
  geom_boxplot() +
  coord_flip() +
  labs(
    title = "MAE Across Rolling-Origin Folds",
    x = "Model",
    y = "Mean Absolute Error"
  ) +
  theme_minimal()

ggsave(
  file.path(output_dir, "02_model_mae_comparison.png"),
  p_errors,
  width = 10,
  height = 6,
  dpi = 150
)

# ------------------------------------------------------------
# 12. Methodology and limitations
# ------------------------------------------------------------

methodology <- c(
  "NYC URBAN MOBILITY & CITY SERVICES INTELLIGENCE",
  "TLC FORECASTING MODEL COMPARISON",
  "",
  "SOURCE",
  "Gold fact_tlc_daily.parquet joined with Gold dim_date.parquet.",
  "Source data were read only.",
  "",
  "VALIDATION DESIGN",
  "Expanding-window rolling-origin validation.",
  paste("Initial training window:", initial_window, "days."),
  paste("Forecast horizon:", horizon, "days."),
  paste("Step size:", step_size, "days."),
  paste("Expected folds:", length(origins), "."),
  paste("Expected total validation days:", length(origins) * horizon, "."),
  "",
  "MODELS",
  paste(candidate_models, collapse = ", "),
  "",
  "METRICS",
  "MAE: Mean Absolute Error.",
  "RMSE: Root Mean Squared Error.",
  "sMAPE: Symmetric Mean Absolute Percentage Error.",
  "MASE: Mean Absolute Scaled Error using weekly seasonal naive scaling.",
  "",
  "INTERPRETATION",
  "Lower forecast errors indicate better validation performance.",
  "Primary ranking is pooled MAE among models completing every fold.",
  "RMSE penalizes larger forecast errors more heavily.",
  "Negative forecasts are reported and are not silently clipped.",
  "",
  "LIMITATIONS",
  "Only 91 daily observations are available.",
  "Initial model training uses seven weekly cycles.",
  "Only six rolling-origin folds are available.",
  "Weekly seasonal estimates are based on one quarter.",
  "Model rankings are indicative and have sampling uncertainty.",
  "No annual seasonality can be established.",
  "Forecast associations are not causal evidence.",
  "",
  "NO FUTURE FORECAST CLAIM",
  "This script compares validation performance only.",
  "It does not claim future realized TLC demand."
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
# 13. Final report
# ------------------------------------------------------------

cat("\n============================================================\n")
cat("FORECAST MODEL COMPARISON COMPLETED\n")
cat("============================================================\n")

cat("\nMODEL COMPARISON SUMMARY\n")
print(model_summary)

cat("\nMODEL FAILURES:", nrow(failures), "\n")
cat("COMPLETED FOLDS:", length(origins), "\n")
cat("OUTPUT FILES:", length(list.files(output_dir)), "\n")
cat("OUTPUT DIRECTORY:", output_dir, "\n")
cat("SOURCE DATA MODIFIED: NO\n")
cat("RANDOM TRAIN-TEST SPLIT: NO\n")
cat("CAUSAL CLAIMS: NONE\n")

cat("\nFORECAST MODEL COMPARISON STATUS: COMPLETED\n")