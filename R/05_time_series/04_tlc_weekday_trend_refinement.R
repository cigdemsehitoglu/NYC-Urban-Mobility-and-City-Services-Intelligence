# ============================================================
# NYC Urban Mobility & City Services Intelligence
# 05 - Time Series Analysis
# 04 - Weekday and Trend Regression Refinement
#
# Compare a weekday + linear trend regression against
# six existing models on identical rolling-origin dates.
# ============================================================

suppressPackageStartupMessages({
  library(arrow)
  library(ggplot2)
})

cat("\nWEEKDAY + TREND MODEL REFINEMENT\n")

# ------------------------------------------------------------
# 1. Paths
# ------------------------------------------------------------

root <- getwd()

gold <- file.path(
  root,
  "data",
  "gold",
  "nyc_mobility_services_q2_2024"
)

baseline_root <- file.path(
  root,
  "reports",
  "time_series",
  "tlc_model_comparison"
)

if (!dir.exists(baseline_root)) {
  stop("Model comparison output directory not found.")
}

baseline_dirs <- list.dirs(
  baseline_root,
  recursive = FALSE,
  full.names = TRUE
)

valid_baseline_dirs <- baseline_dirs[
  vapply(baseline_dirs, function(run_dir) {
    file.exists(file.path(run_dir, "rolling_origin_predictions.csv")) &&
      file.exists(file.path(run_dir, "rolling_origin_fold_metrics.csv"))
  }, logical(1))
]

if (length(valid_baseline_dirs) == 0) {
  stop("No valid model comparison run found.")
}

baseline_dir <- valid_baseline_dirs[
  order(basename(valid_baseline_dirs), decreasing = TRUE)[1]
]

cat("SELECTED BASELINE RUN:", baseline_dir, "\n")
prediction_file <- file.path(
  baseline_dir,
  "rolling_origin_predictions.csv"
)

if (!file.exists(prediction_file)) {
  stop("Baseline prediction file not found.")
}

run_id <- format(Sys.time(), "%Y%m%d_%H%M%S")

output_dir <- file.path(
  root,
  "reports",
  "time_series",
  "tlc_weekday_trend_refinement",
  paste0("run_", run_id)
)

dir.create(
  output_dir,
  recursive = TRUE,
  showWarnings = FALSE
)

# ------------------------------------------------------------
# 2. Load Gold data
# ------------------------------------------------------------

fact <- as.data.frame(
  arrow::read_parquet(
    file.path(gold, "fact_tlc_daily.parquet")
  )
)

date_dim <- as.data.frame(
  arrow::read_parquet(
    file.path(gold, "dim_date.parquet")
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
# 3. Load existing baseline predictions
# ------------------------------------------------------------

baseline <- read.csv(
  prediction_file,
  stringsAsFactors = FALSE
)

baseline$date <- as.Date(baseline$date)
baseline$fold <- as.integer(baseline$fold)

if (
  nrow(baseline) != 252 ||
  length(unique(baseline$model)) != 6 ||
  length(unique(baseline$fold)) != 6
) {
  stop("Baseline validation prediction structure is unexpected.")
}

# ------------------------------------------------------------
# 4. Rolling-origin configuration
# ------------------------------------------------------------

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

weekday_labels <- c(
  "Sunday",
  "Monday",
  "Tuesday",
  "Wednesday",
  "Thursday",
  "Friday",
  "Saturday"
)

# ------------------------------------------------------------
# 5. Fit weekday + time trend regression
# ------------------------------------------------------------

candidate_predictions <- list()
candidate_fold_metrics <- list()

for (fold_id in seq_along(origins)) {

  origin <- origins[fold_id]

  train_idx <- seq_len(origin)

  test_idx <- seq.int(
    origin + 1,
    origin + horizon
  )

  train_y <- daily$total_trips[train_idx]
  actual <- daily$total_trips[test_idx]

  train_weekday <- factor(
    as.POSIXlt(daily$date[train_idx])$wday,
    levels = 0:6
  )

  test_weekday <- factor(
    as.POSIXlt(daily$date[test_idx])$wday,
    levels = 0:6
  )

  train_data <- data.frame(
    trips = train_y,
    weekday = train_weekday,
    time_index = seq_along(train_y)
  )

  future_data <- data.frame(
    weekday = test_weekday,
    time_index = origin + seq_len(horizon)
  )

  fit <- lm(
    trips ~ weekday + time_index,
    data = train_data
  )

  predicted <- as.numeric(
    predict(fit, newdata = future_data)
  )

  if (
    length(predicted) != horizon ||
    any(!is.finite(predicted))
  ) {
    stop("Invalid regression forecast in fold ", fold_id)
  }

  error <- actual - predicted

  mase_scale <- mean(
    abs(
      train_y[8:length(train_y)] -
        train_y[1:(length(train_y) - 7)]
    )
  )

  smape <- mean(
    ifelse(
      abs(actual) + abs(predicted) == 0,
      0,
      200 * abs(error) /
        (abs(actual) + abs(predicted))
    )
  )

  candidate_predictions[[fold_id]] <- data.frame(
    fold = fold_id,
    model = "Weekday_Trend_Regression",
    origin_date = max(daily$date[train_idx]),
    date = daily$date[test_idx],
    actual = actual,
    predicted = predicted,
    error = error,
    abs_error = abs(error),
    squared_error = error^2,
    negative_prediction = predicted < 0
  )

  candidate_fold_metrics[[fold_id]] <- data.frame(
    fold = fold_id,
    model = "Weekday_Trend_Regression",
    training_observations = length(train_y),
    MAE = mean(abs(error)),
    RMSE = sqrt(mean(error^2)),
    sMAPE_pct = smape,
    MASE = mean(abs(error)) / mase_scale
  )

  cat(
    "FOLD:", fold_id,
    "| MAE:", round(mean(abs(error)), 2),
    "| RMSE:", round(sqrt(mean(error^2)), 2),
    "\n"
  )
}

candidate_predictions <- do.call(
  rbind,
  candidate_predictions
)

candidate_fold_metrics <- do.call(
  rbind,
  candidate_fold_metrics
)

# ------------------------------------------------------------
# 6. Combine predictions on identical test dates
# ------------------------------------------------------------

combined <- rbind(
  baseline,
  candidate_predictions
)

if (
  nrow(combined) != 294 ||
  length(unique(combined$model)) != 7 ||
  anyDuplicated(combined[c("model", "date")])
) {
  stop("Combined model comparison validation failed.")
}

write.csv(
  candidate_predictions,
  file.path(output_dir, "weekday_trend_predictions.csv"),
  row.names = FALSE
)

write.csv(
  candidate_fold_metrics,
  file.path(output_dir, "weekday_trend_fold_metrics.csv"),
  row.names = FALSE
)

write.csv(
  combined,
  file.path(output_dir, "all_model_predictions.csv"),
  row.names = FALSE
)

# ------------------------------------------------------------
# 7. Recalculate fold metrics consistently
# ------------------------------------------------------------

fold_groups <- split(
  combined,
  interaction(combined$model, combined$fold, drop = TRUE)
)

fold_metric_rows <- lapply(
  fold_groups,
  function(d) {

    fold_id <- unique(d$fold)

    origin <- origins[fold_id]

    train_y <- daily$total_trips[seq_len(origin)]

    scale <- mean(
      abs(
        train_y[8:length(train_y)] -
          train_y[1:(length(train_y) - 7)]
      )
    )

    error <- d$error

    data.frame(
      fold = fold_id,
      model = unique(d$model),
      MAE = mean(abs(error)),
      RMSE = sqrt(mean(error^2)),
      bias = mean(error),
      MASE = mean(abs(error)) / scale
    )
  }
)

all_fold_metrics <- do.call(
  rbind,
  fold_metric_rows
)

all_fold_metrics <- all_fold_metrics[
  order(all_fold_metrics$fold, all_fold_metrics$MAE),
]

write.csv(
  all_fold_metrics,
  file.path(output_dir, "all_model_fold_metrics.csv"),
  row.names = FALSE
)

# ------------------------------------------------------------
# 8. Model summary and fold wins
# ------------------------------------------------------------

models <- unique(combined$model)

wins <- setNames(
  rep(0L, length(models)),
  models
)

for (fold_id in sort(unique(all_fold_metrics$fold))) {

  d <- all_fold_metrics[
    all_fold_metrics$fold == fold_id,
    ,
    drop = FALSE
  ]

  winner <- d$model[which.min(d$MAE)]

  wins[winner] <- wins[winner] + 1L
}

summary_rows <- lapply(
  models,
  function(model_name) {

    d <- combined[
      combined$model == model_name,
      ,
      drop = FALSE
    ]

    fm <- all_fold_metrics[
      all_fold_metrics$model == model_name,
      ,
      drop = FALSE
    ]

    denominator <- abs(d$actual) + abs(d$predicted)

    smape <- ifelse(
      denominator == 0,
      0,
      200 * abs(d$error) / denominator
    )

    data.frame(
      model = model_name,
      validation_days = nrow(d),
      validation_folds = length(unique(d$fold)),
      bias = mean(d$error),
      pooled_MAE = mean(abs(d$error)),
      pooled_RMSE = sqrt(mean(d$error^2)),
      pooled_sMAPE_pct = mean(smape),
      mean_fold_MAE = mean(fm$MAE),
      sd_fold_MAE = sd(fm$MAE),
      mean_fold_MASE = mean(fm$MASE),
      fold_wins = wins[model_name],
      negative_forecasts = sum(d$predicted < 0)
    )
  }
)

model_summary <- do.call(
  rbind,
  summary_rows
)

model_summary <- model_summary[
  order(model_summary$pooled_MAE),
]

model_summary$rank_by_MAE <- seq_len(nrow(model_summary))

write.csv(
  model_summary,
  file.path(output_dir, "refined_model_comparison.csv"),
  row.names = FALSE
)

# ------------------------------------------------------------
# 9. Weekday-specific errors for leading models
# ------------------------------------------------------------

selected_models <- c(
  "Weekday_Mean",
  "ETS",
  "Weekday_Trend_Regression"
)

weekday_data <- combined[
  combined$model %in% selected_models,
  ,
  drop = FALSE
]

weekday_data$weekday <- factor(
  weekday_labels[
    as.POSIXlt(weekday_data$date)$wday + 1
  ],
  levels = weekday_labels
)

weekday_error_rows <- lapply(
  split(
    weekday_data,
    interaction(
      weekday_data$model,
      weekday_data$weekday,
      drop = TRUE
    )
  ),
  function(d) {

    data.frame(
      model = unique(d$model),
      weekday = as.character(unique(d$weekday)),
      observations = nrow(d),
      bias = mean(d$error),
      MAE = mean(abs(d$error)),
      RMSE = sqrt(mean(d$error^2))
    )
  }
)

weekday_errors <- do.call(
  rbind,
  weekday_error_rows
)

weekday_errors$weekday <- factor(
  weekday_errors$weekday,
  levels = weekday_labels
)

weekday_errors <- weekday_errors[
  order(weekday_errors$model, weekday_errors$weekday),
]

write.csv(
  weekday_errors,
  file.path(output_dir, "weekday_error_comparison.csv"),
  row.names = FALSE
)

# ------------------------------------------------------------
# 10. Error ACF for leading models
# ------------------------------------------------------------

acf_rows <- lapply(
  selected_models,
  function(model_name) {

    d <- combined[
      combined$model == model_name,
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
      model = model_name,
      lag = seq_along(values),
      acf = values
    )
  }
)

error_acf <- do.call(rbind, acf_rows)

write.csv(
  error_acf,
  file.path(output_dir, "leading_model_error_acf.csv"),
  row.names = FALSE
)

# ------------------------------------------------------------
# 11. Plot model comparison
# ------------------------------------------------------------

p_comparison <- ggplot(
  model_summary,
  aes(
    x = reorder(model, pooled_MAE),
    y = pooled_MAE
  )
) +
  geom_col() +
  coord_flip() +
  labs(
    title = "Rolling-Origin Model Refinement",
    subtitle = "Common 42 validation dates",
    x = "Model",
    y = "Pooled MAE"
  ) +
  theme_minimal()

ggsave(
  file.path(output_dir, "01_refined_model_mae.png"),
  p_comparison,
  width = 10,
  height = 6,
  dpi = 150
)

# ------------------------------------------------------------
# 12. Methodology
# ------------------------------------------------------------

methodology <- c(
  "NYC URBAN MOBILITY & CITY SERVICES INTELLIGENCE",
  "WEEKDAY + TREND REGRESSION REFINEMENT",
  "",
  "NEW MODEL",
  "Linear regression with weekday categorical effects and a linear time trend.",
  "Model re-estimated independently at each rolling origin.",
  "",
  "COMPARISON",
  "Six existing models plus one new regression candidate.",
  "All models evaluated on identical 42 out-of-sample dates.",
  "Six rolling-origin folds, seven days per fold.",
  "",
  "METRICS",
  "Pooled MAE, RMSE, sMAPE, bias, MASE and fold wins.",
  "Weekday-specific error profiles and forecast-error ACF.",
  "",
  "LIMITATIONS",
  "Only one quarter and six validation folds are available.",
  "The trend is assumed linear within each training window.",
  "No formal statistical superiority claim is made.",
  "No causal inference.",
  "Gold source data were not modified."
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

cat("\nREFINED MODEL COMPARISON\n")
print(model_summary)

cat("\nWEEKDAY ERROR COMPARISON\n")
print(weekday_errors)

cat("\nOUTPUT FILES:", length(list.files(output_dir)), "\n")
cat("OUTPUT DIRECTORY:", output_dir, "\n")
cat("SOURCE DATA MODIFIED: NO\n")
cat("COMMON VALIDATION DATES: 42\n")
cat("MODELS COMPARED:", length(models), "\n")
cat("CAUSAL CLAIMS: NONE\n")
cat("\nWEEKDAY TREND REFINEMENT STATUS: COMPLETED\n")