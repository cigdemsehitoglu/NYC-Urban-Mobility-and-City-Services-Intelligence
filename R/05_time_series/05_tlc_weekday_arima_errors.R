# ============================================================
# NYC Urban Mobility & City Services Intelligence
# 05 - Time Series Analysis
# 05 - Weekday Regression with ARIMA Errors
#
# Dynamic regression:
#   Daily trips ~ weekday effects + ARIMA errors
#
# Evaluation:
#   Six expanding-window rolling-origin folds
#   Initial training: 49 days
#   Forecast horizon: 7 days
#   Step size: 7 days
# ============================================================

suppressPackageStartupMessages({
  library(arrow)
  library(forecast)
  library(ggplot2)
})

cat("\nWEEKDAY REGRESSION WITH ARIMA ERRORS\n")

# ------------------------------------------------------------
# 1. Paths
# ------------------------------------------------------------

root <- getwd()

gold_dir <- file.path(
  root,
  "data",
  "gold",
  "nyc_mobility_services_q2_2024"
)

refinement_root <- file.path(
  root,
  "reports",
  "time_series",
  "tlc_weekday_trend_refinement"
)

if (!dir.exists(refinement_root)) {
  stop("Weekday trend refinement directory not found.")
}

refinement_dirs <- list.dirs(
  refinement_root,
  recursive = FALSE,
  full.names = TRUE
)

valid_dirs <- refinement_dirs[
  vapply(refinement_dirs, function(d) {
    file.exists(file.path(d, "all_model_predictions.csv"))
  }, logical(1))
]

if (length(valid_dirs) == 0) {
  stop("No valid refinement run found.")
}

refinement_dir <- valid_dirs[
  order(basename(valid_dirs), decreasing = TRUE)[1]
]

cat("SELECTED REFINEMENT RUN:", refinement_dir, "\n")

baseline_file <- file.path(
  refinement_dir,
  "all_model_predictions.csv"
)

if (!file.exists(baseline_file)) {
  stop("Refinement prediction file not found.")
}
run_id <- format(Sys.time(), "%Y%m%d_%H%M%S")

output_dir <- file.path(
  root,
  "reports",
  "time_series",
  "tlc_weekday_arima_errors",
  paste0("run_", run_id)
)

dir.create(
  output_dir,
  recursive = TRUE,
  showWarnings = FALSE
)

# ------------------------------------------------------------
# 2. Load Gold daily data
# ------------------------------------------------------------

fact <- as.data.frame(
  arrow::read_parquet(
    file.path(gold_dir, "fact_tlc_daily.parquet")
  )
)

date_dim <- as.data.frame(
  arrow::read_parquet(
    file.path(gold_dir, "dim_date.parquet")
  )
)

daily <- merge(
  data.frame(
    join_key = as.character(fact[["date_key"]]),
    total_trips = as.numeric(fact[["total_trips"]])
  ),
  data.frame(
    join_key = as.character(date_dim[["date_key"]]),
    date = as.Date(date_dim[["calendar_date"]])
  ),
  by = "join_key",
  all = FALSE
)

daily <- daily[
  order(daily$date),
  c("date", "total_trips")
]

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
  stop("Gold daily series validation failed.")
}

# ------------------------------------------------------------
# 3. Load previous model predictions
# ------------------------------------------------------------

baseline <- read.csv(
  baseline_file,
  stringsAsFactors = FALSE
)

baseline$date <- as.Date(baseline$date)
baseline$fold <- as.integer(baseline$fold)

expected_models <- c(
  "Weekday_Mean",
  "Weekday_Trend_Regression",
  "ETS",
  "ARIMA_Weekly_Seasonal",
  "ARIMA_Nonseasonal",
  "Seasonal_Naive",
  "Naive"
)

if (
  nrow(baseline) != 294 ||
  length(unique(baseline$model)) != 7 ||
  !setequal(unique(baseline$model), expected_models) ||
  length(unique(baseline$fold)) != 6
) {
  stop("Expected seven-model baseline: 294 predictions, 7 models and 6 folds.")
}

if (any(table(baseline$model) != 42)) {
  stop("Each baseline model must contain exactly 42 predictions.")
}

if (anyDuplicated(baseline[c("model", "date")])) {
  stop("Duplicate model-date records found.")
}

reference_dates <- sort(unique(
  as.character(baseline$date[baseline$model == expected_models[1]])
))

for (model_name in expected_models) {

  model_dates <- sort(unique(
    as.character(baseline$date[baseline$model == model_name])
  ))

  if (!identical(model_dates, reference_dates)) {
    stop("Validation dates do not match across baseline models.")
  }
}

cat("BASELINE VALIDATION: PASS\n")
cat("BASELINE MODELS:", length(expected_models), "\n")
cat("BASELINE PREDICTIONS:", nrow(baseline), "\n")
initial_window <- 49
horizon <- 7
step_size <- 7

origins <- seq(
  initial_window,
  nrow(daily) - horizon,
  by = step_size
)

if (length(origins) != 6) {
  stop("Expected six rolling-origin folds.")
}

# ------------------------------------------------------------
# 5. Weekday design matrix
# ------------------------------------------------------------

make_weekday_xreg <- function(dates) {

  weekday <- factor(
    as.POSIXlt(dates)$wday,
    levels = 0:6
  )

  design <- stats::model.matrix(
    ~ weekday,
    data = data.frame(weekday = weekday)
  )

  design[, -1, drop = FALSE]
}

# ------------------------------------------------------------
# 6. Fit dynamic regression at every fold
# ------------------------------------------------------------

model_name <- "Weekday_ARIMA_Errors"

prediction_rows <- list()
metric_rows <- list()
specification_rows <- list()
failure_rows <- list()

for (fold_id in seq_along(origins)) {

  origin <- origins[fold_id]

  train_idx <- seq_len(origin)

  test_idx <- seq.int(
    origin + 1,
    origin + horizon
  )

  train_y <- daily$total_trips[train_idx]

  actual <- daily$total_trips[test_idx]

  train_dates <- daily$date[train_idx]
  test_dates <- daily$date[test_idx]

  train_xreg <- make_weekday_xreg(train_dates)
  test_xreg <- make_weekday_xreg(test_dates)

  if (!identical(
    colnames(train_xreg),
    colnames(test_xreg)
  )) {
    stop("Training and forecasting regressors do not match.")
  }

  cat(
    "\nFOLD:", fold_id,
    "| TRAIN:", length(train_y),
    "| TEST:", horizon,
    "| ORIGIN:", as.character(max(train_dates)),
    "\n"
  )

  result <- tryCatch({

    fit <- forecast::auto.arima(
      train_y,
      xreg = train_xreg,
      seasonal = FALSE,
      stepwise = TRUE,
      approximation = FALSE,
      max.p = 2,
      max.q = 2,
      max.d = 1,
      max.order = 4,
      allowmean = TRUE,
      allowdrift = TRUE,
      trace = FALSE
    )

    prediction <- forecast::forecast(
      fit,
      xreg = test_xreg,
      h = horizon
    )

    predicted <- as.numeric(prediction$mean)

    if (
      length(predicted) != horizon ||
      any(!is.finite(predicted))
    ) {
      stop("Invalid prediction values.")
    }

    list(
      success = TRUE,
      fit = fit,
      predicted = predicted,
      error = NA_character_
    )

  }, error = function(e) {

    list(
      success = FALSE,
      fit = NULL,
      predicted = NULL,
      error = conditionMessage(e)
    )
  })

  if (!result$success) {

    failure_rows[[length(failure_rows) + 1]] <-
      data.frame(
        fold = fold_id,
        model = model_name,
        error = result$error
      )

    cat("FAILED:", result$error, "\n")
    next
  }

  predicted <- result$predicted
  errors <- actual - predicted

  mase_scale <- mean(
    abs(
      train_y[8:length(train_y)] -
        train_y[1:(length(train_y) - 7)]
    )
  )

  denominator <- abs(actual) + abs(predicted)

  smape <- mean(
    ifelse(
      denominator == 0,
      0,
      200 * abs(errors) / denominator
    )
  )

  prediction_rows[[length(prediction_rows) + 1]] <-
    data.frame(
      fold = fold_id,
      model = model_name,
      origin_date = max(train_dates),
      date = test_dates,
      actual = actual,
      predicted = predicted,
      error = errors,
      abs_error = abs(errors),
      squared_error = errors^2,
      negative_prediction = predicted < 0
    )

  metric_rows[[length(metric_rows) + 1]] <-
    data.frame(
      fold = fold_id,
      model = model_name,
      training_observations = length(train_y),
      MAE = mean(abs(errors)),
      RMSE = sqrt(mean(errors^2)),
      sMAPE_pct = smape,
      MASE = mean(abs(errors)) / mase_scale
    )

  order_info <- forecast::arimaorder(result$fit)

  specification_rows[[length(specification_rows) + 1]] <-
    data.frame(
      fold = fold_id,
      p = unname(order_info["p"]),
      d = unname(order_info["d"]),
      q = unname(order_info["q"]),
      AICc = result$fit$aicc
    )

  cat(
    "COMPLETED",
    "| ARIMA:",
    paste(order_info, collapse = ","),
    "| MAE:",
    round(mean(abs(errors)), 2),
    "| RMSE:",
    round(sqrt(mean(errors^2)), 2),
    "\n"
  )
}

# ------------------------------------------------------------
# 7. Save candidate outputs
# ------------------------------------------------------------

if (length(prediction_rows) > 0) {

  candidate_predictions <- do.call(
    rbind,
    prediction_rows
  )

  write.csv(
    candidate_predictions,
    file.path(output_dir, "dynamic_regression_predictions.csv"),
    row.names = FALSE
  )

} else {

  candidate_predictions <- data.frame()
}

if (length(metric_rows) > 0) {

  candidate_metrics <- do.call(
    rbind,
    metric_rows
  )

} else {

  candidate_metrics <- data.frame()
}

if (length(specification_rows) > 0) {

  candidate_specs <- do.call(
    rbind,
    specification_rows
  )

} else {

  candidate_specs <- data.frame()
}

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
  candidate_metrics,
  file.path(output_dir, "dynamic_regression_fold_metrics.csv"),
  row.names = FALSE
)

write.csv(
  candidate_specs,
  file.path(output_dir, "dynamic_regression_arima_orders.csv"),
  row.names = FALSE
)

write.csv(
  failures,
  file.path(output_dir, "model_fit_failures.csv"),
  row.names = FALSE
)

# ------------------------------------------------------------
# 8. Combine with six baseline models
# ------------------------------------------------------------

if (nrow(candidate_predictions) > 0) {

  combined <- rbind(
    baseline,
    candidate_predictions
  )

} else {

  combined <- baseline
}

write.csv(
  combined,
  file.path(output_dir, "all_model_predictions.csv"),
  row.names = FALSE
)

# ------------------------------------------------------------
# 9. Calculate common comparison metrics
# ------------------------------------------------------------

all_models <- sort(unique(combined$model))

summary_rows <- lapply(
  all_models,
  function(name) {

    d <- combined[
      combined$model == name,
      ,
      drop = FALSE
    ]

    folds_present <- length(unique(d$fold))

    complete <- (
      nrow(d) == 42 &&
      folds_present == 6
    )

    denominator <- abs(d$actual) + abs(d$predicted)

    smape <- ifelse(
      denominator == 0,
      0,
      200 * abs(d$error) / denominator
    )

    model_fold_metrics <- lapply(
      sort(unique(d$fold)),
      function(fold_id) {

        fd <- d[d$fold == fold_id, , drop = FALSE]

        origin <- origins[fold_id]

        train_y <- daily$total_trips[seq_len(origin)]

        scale <- mean(
          abs(
            train_y[8:length(train_y)] -
              train_y[1:(length(train_y) - 7)]
          )
        )

        data.frame(
          fold = fold_id,
          MAE = mean(abs(fd$error)),
          MASE = mean(abs(fd$error)) / scale
        )
      }
    )

    fm <- do.call(rbind, model_fold_metrics)

    data.frame(
      model = name,
      validation_days = nrow(d),
      validation_folds = folds_present,
      complete_validation = complete,
      bias = mean(d$error),
      pooled_MAE = mean(abs(d$error)),
      pooled_RMSE = sqrt(mean(d$error^2)),
      pooled_sMAPE_pct = mean(smape),
      mean_fold_MAE = mean(fm$MAE),
      sd_fold_MAE = if (nrow(fm) > 1) sd(fm$MAE) else NA_real_,
      mean_fold_MASE = mean(fm$MASE)
    )
  }
)

model_summary <- do.call(
  rbind,
  summary_rows
)

model_summary$fold_wins <- 0L

complete_models <- model_summary$model[
  model_summary$complete_validation
]

for (fold_id in seq_along(origins)) {

  fold_data <- combined[
    combined$fold == fold_id &
      combined$model %in% complete_models,
    ,
    drop = FALSE
  ]

  fold_mae <- aggregate(
    abs(error) ~ model,
    data = fold_data,
    FUN = mean
  )

  winner <- fold_mae$model[
    which.min(fold_mae$`abs(error)`)
  ]

  model_summary$fold_wins[
    model_summary$model == winner
  ] <- model_summary$fold_wins[
    model_summary$model == winner
  ] + 1L
}

model_summary$rank_by_pooled_MAE <- NA_integer_

complete_idx <- which(
  model_summary$complete_validation
)

model_summary$rank_by_pooled_MAE[complete_idx] <-
  rank(
    model_summary$pooled_MAE[complete_idx],
    ties.method = "min"
  )

model_summary <- model_summary[
  order(
    !model_summary$complete_validation,
    model_summary$pooled_MAE
  ),
]

write.csv(
  model_summary,
  file.path(output_dir, "dynamic_regression_model_comparison.csv"),
  row.names = FALSE
)

# ------------------------------------------------------------
# 10. Error ACF for complete candidate and benchmark models
# ------------------------------------------------------------

acf_models <- intersect(
  c(
    "Weekday_Mean",
    "ETS",
    "Weekday_Trend_Regression",
    model_name
  ),
  complete_models
)

acf_rows <- lapply(
  acf_models,
  function(name) {

    d <- combined[
      combined$model == name,
      ,
      drop = FALSE
    ]

    d <- d[order(d$date), ]

    values <- as.numeric(
      stats::acf(
        d$error,
        lag.max = 14,
        plot = FALSE
      )$acf
    )[-1]

    data.frame(
      model = name,
      lag = seq_along(values),
      acf = values
    )
  }
)

error_acf <- do.call(rbind, acf_rows)

write.csv(
  error_acf,
  file.path(output_dir, "comparison_error_acf.csv"),
  row.names = FALSE
)

# ------------------------------------------------------------
# 11. Model comparison chart
# ------------------------------------------------------------

plot_data <- model_summary[
  model_summary$complete_validation,
  ,
  drop = FALSE
]

p <- ggplot(
  plot_data,
  aes(
    x = reorder(model, pooled_MAE),
    y = pooled_MAE
  )
) +
  geom_col() +
  coord_flip() +
  labs(
    title = "Dynamic Regression with ARIMA Errors",
    subtitle = "Comparison on common rolling-origin dates",
    x = "Model",
    y = "Pooled MAE"
  ) +
  theme_minimal()

ggsave(
  file.path(output_dir, "01_dynamic_regression_model_comparison.png"),
  p,
  width = 10,
  height = 6,
  dpi = 150
)

# ------------------------------------------------------------
# 12. Methodology
# ------------------------------------------------------------

methodology <- c(
  "NYC URBAN MOBILITY & CITY SERVICES INTELLIGENCE",
  "WEEKDAY REGRESSION WITH ARIMA ERRORS",
  "",
  "MODEL",
  "Daily trips regressed on weekday categorical effects.",
  "Regression errors modeled with non-seasonal ARIMA.",
  "ARIMA order selected independently within each training fold.",
  "",
  "VALIDATION",
  "Six expanding-window rolling-origin folds.",
  "Initial training window: 49 days.",
  "Forecast horizon: 7 days.",
  "Step size: 7 days.",
  "Same validation dates as the six baseline models.",
  "",
  "METRICS",
  "Pooled MAE, RMSE, sMAPE, bias and MASE.",
  "Fold-level order and AICc recorded.",
  "Forecast error ACF compared across leading models.",
  "",
  "LIMITATIONS",
  "Only 91 daily observations are available.",
  "Initial estimation window contains seven weeks.",
  "Six rolling-origin folds provide limited evidence.",
  "The selected ARIMA orders may be unstable in small samples.",
  "No formal statistical superiority claim.",
  "No causal inference.",
  "Gold data were not modified."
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
cat("DYNAMIC REGRESSION COMPARISON COMPLETED\n")
cat("============================================================\n")

cat("\nMODEL COMPARISON\n")
print(model_summary)

cat("\nARIMA ORDERS BY FOLD\n")
print(candidate_specs)

cat("\nMODEL FAILURES:", nrow(failures), "\n")
cat("OUTPUT FILES:", length(list.files(output_dir)), "\n")
cat("OUTPUT DIRECTORY:", output_dir, "\n")
cat("SOURCE DATA MODIFIED: NO\n")
cat("CAUSAL CLAIMS: NONE\n")

cat("\nDYNAMIC REGRESSION STATUS: COMPLETED\n")