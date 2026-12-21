# ============================================================
# NYC Urban Mobility & City Services Intelligence
# 05 - Time Series Analysis
# 01 - TLC Daily Time Series Diagnostics
#
# Scope:
#   Q2 2024 daily TLC trip demand
#   2024-04-01 through 2024-06-30
#
# Methods:
#   Descriptive time-series profile
#   Seven-day rolling mean
#   Weekly STL decomposition
#   ACF / PACF
#   ADF and KPSS stationarity tests
#
# Source data are read-only.
# No causal claims are made.
# ============================================================

suppressPackageStartupMessages({
  library(arrow)
  library(dplyr)
  library(ggplot2)
  library(forecast)
  library(tseries)
  library(urca)
})

cat("\n============================================================\n")
cat("TLC DAILY TIME SERIES DIAGNOSTICS\n")
cat("============================================================\n")

# ------------------------------------------------------------
# 1. Project paths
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

if (!file.exists(fact_path)) {
  stop("Missing Gold fact file: ", fact_path)
}

if (!file.exists(date_path)) {
  stop("Missing Gold date dimension: ", date_path)
}

run_id <- format(Sys.time(), "%Y%m%d_%H%M%S")

output_dir <- file.path(
  project_root,
  "reports",
  "time_series",
  "tlc_diagnostics",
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
  arrow::read_parquet(fact_path)
)

date_dim <- as.data.frame(
  arrow::read_parquet(date_path)
)

cat("\nLOADED fact_tlc_daily:", nrow(fact), "rows\n")
cat("LOADED dim_date:", nrow(date_dim), "rows\n")

# ------------------------------------------------------------
# 3. Identify required columns
# ------------------------------------------------------------

find_column <- function(data, candidates) {

  matched <- match(
    tolower(candidates),
    tolower(names(data))
  )

  matched <- matched[!is.na(matched)]

  if (length(matched) == 0) {
    return(NULL)
  }

  names(data)[matched[1]]
}

fact_key <- find_column(
  fact,
  c("date_key", "datekey")
)

dim_key <- find_column(
  date_dim,
  c("date_key", "datekey")
)

trip_col <- find_column(
  fact,
  c(
    "total_trips",
    "trip_count",
    "total_trip_count",
    "daily_trips",
    "trip_total"
  )
)

if (is.null(trip_col)) {
  stop(
    "Could not identify daily trip count column. Available columns: ",
    paste(names(fact), collapse = ", ")
  )
}

if (is.null(fact_key) || is.null(dim_key)) {
  stop(
    "Could not identify date_key in both fact and dimension tables. ",
    "Fact columns: ", paste(names(fact), collapse = ", "),
    " | Dimension columns: ", paste(names(date_dim), collapse = ", ")
  )
}

# ------------------------------------------------------------
# 4. Parse calendar dates
# ------------------------------------------------------------

parse_date_column <- function(x) {

  if (inherits(x, "Date")) {
    return(as.Date(x))
  }

  if (inherits(x, "POSIXct") || inherits(x, "POSIXlt")) {
    return(as.Date(x))
  }

  x <- trimws(as.character(x))
  x[is.na(x) | x == ""] <- NA_character_

  result <- rep(as.Date(NA), length(x))

  date_formats <- c(
    "%Y-%m-%d",
    "%Y%m%d",
    "%m/%d/%Y",
    "%Y/%m/%d",
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%dT%H:%M:%OS",
    "%m/%d/%Y %H:%M:%S"
  )

  for (fmt in date_formats) {

    unresolved <- which(
      is.na(result) & !is.na(x)
    )

    if (length(unresolved) == 0) {
      break
    }

    parsed <- tryCatch(
      suppressWarnings(
        as.Date(x[unresolved], format = fmt)
      ),
      error = function(e) {
        rep(as.Date(NA), length(unresolved))
      }
    )

    result[unresolved] <- parsed
  }

  # ISO date fallback for timestamps
  unresolved <- which(
    is.na(result) &
      !is.na(x) &
      grepl("^\\d{4}-\\d{2}-\\d{2}", x)
  )

  if (length(unresolved) > 0) {
    result[unresolved] <- suppressWarnings(
      as.Date(substr(x[unresolved], 1, 10), format = "%Y-%m-%d")
    )
  }

  result
}

date_candidates <- names(date_dim)[
  grepl("date", names(date_dim), ignore.case = TRUE)
]

date_candidates <- unique(
  c(setdiff(date_candidates, dim_key), dim_key)
)

date_scores <- vapply(
  date_candidates,
  function(column_name) {
    parsed <- parse_date_column(date_dim[[column_name]])
    mean(!is.na(parsed))
  },
  numeric(1)
)

best_date_index <- which.max(date_scores)

if (
  length(best_date_index) == 0 ||
  date_scores[best_date_index] < 0.95
) {
  stop(
    "Could not identify a sufficiently parseable calendar date column."
  )
}

date_col <- date_candidates[best_date_index]

calendar <- data.frame(
  join_key = as.character(date_dim[[dim_key]]),
  date = parse_date_column(date_dim[[date_col]]),
  stringsAsFactors = FALSE
)

if (anyDuplicated(calendar$join_key)) {
  stop("Duplicate date keys found in dim_date.")
}

fact_daily <- data.frame(
  join_key = as.character(fact[[fact_key]]),
  total_trips = as.numeric(fact[[trip_col]]),
  stringsAsFactors = FALSE
)

if (anyDuplicated(fact_daily$join_key)) {
  stop("Duplicate daily date keys found in fact_tlc_daily.")
}

daily <- merge(
  fact_daily,
  calendar,
  by = "join_key",
  all = FALSE,
  sort = FALSE
)

daily <- daily[
  order(daily$date),
  c("date", "total_trips")
]

# ------------------------------------------------------------
# 5. Data validation
# ------------------------------------------------------------

if (nrow(daily) != 91) {
  stop(
    "Expected 91 daily observations, found: ",
    nrow(daily)
  )
}

if (anyNA(daily$date) || anyNA(daily$total_trips)) {
  stop("Missing date or trip count values detected.")
}

if (anyDuplicated(daily$date)) {
  stop("Duplicate calendar dates detected.")
}

if (any(!is.finite(daily$total_trips))) {
  stop("Non-finite trip count values detected.")
}

if (any(daily$total_trips < 0)) {
  stop("Negative daily trip count detected.")
}

expected_dates <- seq.Date(
  as.Date("2024-04-01"),
  as.Date("2024-06-30"),
  by = "day"
)

if (
  length(daily$date) != length(expected_dates) ||
  anyNA(daily$date) ||
  !all(daily$date == expected_dates)
) {
  stop("Daily date sequence does not match the expected Q2 2024 calendar.")
}

cat("\nDATA VALIDATION: PASS\n")
cat("OBSERVATIONS:", nrow(daily), "\n")
cat("START DATE:", as.character(min(daily$date)), "\n")
cat("END DATE:", as.character(max(daily$date)), "\n")
cat("TOTAL TRIPS:", sum(daily$total_trips), "\n")

# ------------------------------------------------------------
# 6. Descriptive time-series statistics
# ------------------------------------------------------------

y <- daily$total_trips

descriptive_summary <- data.frame(
  observations = length(y),
  total_trips = sum(y),
  mean_daily_trips = mean(y),
  median_daily_trips = median(y),
  standard_deviation = sd(y),
  variance = var(y),
  minimum = min(y),
  first_quartile = unname(quantile(y, 0.25)),
  third_quartile = unname(quantile(y, 0.75)),
  maximum = max(y),
  range = diff(range(y)),
  coefficient_of_variation_pct = sd(y) / mean(y) * 100
)

write.csv(
  descriptive_summary,
  file.path(output_dir, "descriptive_summary.csv"),
  row.names = FALSE
)

print(descriptive_summary)

# ------------------------------------------------------------
# 7. Seven-day rolling mean
# ------------------------------------------------------------

daily$rolling_mean_7d <- as.numeric(
  stats::filter(
    daily$total_trips,
    filter = rep(1 / 7, 7),
    sides = 2
  )
)

write.csv(
  daily,
  file.path(output_dir, "daily_series_and_rolling_mean.csv"),
  row.names = FALSE
)

p_daily <- ggplot(
  daily,
  aes(x = date, y = total_trips)
) +
  geom_line(linewidth = 0.55) +
  geom_line(
    aes(y = rolling_mean_7d),
    linewidth = 0.9,
    na.rm = TRUE
  ) +
  labs(
    title = "NYC TLC Daily Trip Demand - Q2 2024",
    subtitle = "Daily observations and centered seven-day rolling mean",
    x = "Date",
    y = "Total trips",
    caption = "Source: Gold fact_tlc_daily | Descriptive analysis"
  ) +
  theme_minimal()

ggsave(
  file.path(output_dir, "01_daily_demand_and_rolling_mean.png"),
  p_daily,
  width = 12,
  height = 6,
  dpi = 150
)

# ------------------------------------------------------------
# 8. Weekday demand profile
# ------------------------------------------------------------

weekday_number <- as.POSIXlt(daily$date)$wday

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

daily$weekday <- factor(
  weekday_labels[weekday_number],
  levels = weekday_labels
)

weekday_profile <- daily |>
  group_by(weekday) |>
  summarise(
    observations = n(),
    mean_daily_trips = mean(total_trips),
    median_daily_trips = median(total_trips),
    minimum_daily_trips = min(total_trips),
    maximum_daily_trips = max(total_trips),
    .groups = "drop"
  )

write.csv(
  weekday_profile,
  file.path(output_dir, "weekday_demand_profile.csv"),
  row.names = FALSE
)

p_weekday <- ggplot(
  weekday_profile,
  aes(x = weekday, y = mean_daily_trips)
) +
  geom_col() +
  labs(
    title = "Average TLC Trips by Weekday",
    x = "Day of week",
    y = "Mean daily trips"
  ) +
  theme_minimal() +
  theme(
    axis.text.x = element_text(angle = 35, hjust = 1)
  )

ggsave(
  file.path(output_dir, "02_weekday_demand_profile.png"),
  p_weekday,
  width = 10,
  height = 6,
  dpi = 150
)

# ------------------------------------------------------------
# 9. Weekly STL decomposition
# ------------------------------------------------------------

# Frequency 7 represents the recurring weekly calendar pattern.
# There are 13 weekly cycles in this 91-day Q2 dataset.

ts_y <- stats::ts(
  y,
  frequency = 7
)

stl_fit <- stats::stl(
  ts_y,
  s.window = "periodic",
  robust = TRUE
)

stl_components <- data.frame(
  date = daily$date,
  observed = as.numeric(stl_fit$time.series[, "remainder"]) +
    as.numeric(stl_fit$time.series[, "trend"]) +
    as.numeric(stl_fit$time.series[, "seasonal"]),
  trend = as.numeric(stl_fit$time.series[, "trend"]),
  seasonal = as.numeric(stl_fit$time.series[, "seasonal"]),
  remainder = as.numeric(stl_fit$time.series[, "remainder"])
)

write.csv(
  stl_components,
  file.path(output_dir, "stl_weekly_components.csv"),
  row.names = FALSE
)

png(
  file.path(output_dir, "03_stl_weekly_decomposition.png"),
  width = 1600,
  height = 1100,
  res = 150
)

plot(
  stl_fit,
  main = "STL Decomposition - TLC Daily Trips"
)

dev.off()

# ------------------------------------------------------------
# 10. ACF and PACF diagnostics
# ------------------------------------------------------------

max_lag <- 28

acf_raw <- stats::acf(
  y,
  lag.max = max_lag,
  plot = FALSE
)

pacf_raw <- stats::pacf(
  y,
  lag.max = max_lag,
  plot = FALSE
)

difference_1 <- diff(y)

acf_diff <- stats::acf(
  difference_1,
  lag.max = max_lag,
  plot = FALSE
)

pacf_diff <- stats::pacf(
  difference_1,
  lag.max = max_lag,
  plot = FALSE
)

acf_table <- data.frame(
  lag = seq_len(max_lag),
  acf_level = as.numeric(acf_raw$acf)[-1],
  pacf_level = as.numeric(pacf_raw$acf),
  acf_first_difference = as.numeric(acf_diff$acf)[-1],
  pacf_first_difference = as.numeric(pacf_diff$acf)
)

write.csv(
  acf_table,
  file.path(output_dir, "acf_pacf_values.csv"),
  row.names = FALSE
)

png(
  file.path(output_dir, "04_acf_levels.png"),
  width = 1200,
  height = 800,
  res = 130
)

stats::acf(
  y,
  lag.max = max_lag,
  main = "ACF - Daily TLC Trips"
)

dev.off()

png(
  file.path(output_dir, "05_pacf_levels.png"),
  width = 1200,
  height = 800,
  res = 130
)

stats::pacf(
  y,
  lag.max = max_lag,
  main = "PACF - Daily TLC Trips"
)

dev.off()

png(
  file.path(output_dir, "06_acf_first_difference.png"),
  width = 1200,
  height = 800,
  res = 130
)

stats::acf(
  difference_1,
  lag.max = max_lag,
  main = "ACF - First-Differenced TLC Trips"
)

dev.off()

png(
  file.path(output_dir, "07_pacf_first_difference.png"),
  width = 1200,
  height = 800,
  res = 130
)

stats::pacf(
  difference_1,
  lag.max = max_lag,
  main = "PACF - First-Differenced TLC Trips"
)

dev.off()

# ------------------------------------------------------------
# 11. Stationarity tests
# ------------------------------------------------------------

run_stationarity_test <- function(
  test_name,
  null_hypothesis,
  test_function
) {

  result <- tryCatch(
    suppressWarnings(test_function()),
    error = function(e) e
  )

  if (inherits(result, "error")) {

    return(
      data.frame(
        test = test_name,
        null_hypothesis = null_hypothesis,
        statistic = NA_real_,
        p_value = NA_real_,
        status = paste("ERROR:", conditionMessage(result))
      )
    )
  }

  data.frame(
    test = test_name,
    null_hypothesis = null_hypothesis,
    statistic = as.numeric(result$statistic[1]),
    p_value = as.numeric(result$p.value),
    status = "COMPLETED"
  )
}

stationarity_results <- rbind(

  run_stationarity_test(
    "ADF_LEVELS",
    "The series has a unit root.",
    function() {
      tseries::adf.test(y)
    }
  ),

  run_stationarity_test(
    "KPSS_LEVELS",
    "The series is level-stationary.",
    function() {
      tseries::kpss.test(y, null = "Level")
    }
  ),

  run_stationarity_test(
    "ADF_FIRST_DIFFERENCE",
    "The differenced series has a unit root.",
    function() {
      tseries::adf.test(difference_1)
    }
  ),

  run_stationarity_test(
    "KPSS_FIRST_DIFFERENCE",
    "The differenced series is level-stationary.",
    function() {
      tseries::kpss.test(difference_1, null = "Level")
    }
  )
)

write.csv(
  stationarity_results,
  file.path(output_dir, "stationarity_tests.csv"),
  row.names = FALSE
)

print(stationarity_results)

# ------------------------------------------------------------
# 12. STL component strength diagnostics
# ------------------------------------------------------------

seasonal_component <- stl_fit$time.series[, "seasonal"]
trend_component <- stl_fit$time.series[, "trend"]
remainder_component <- stl_fit$time.series[, "remainder"]

seasonal_strength <- max(
  0,
  1 - var(remainder_component) /
    var(seasonal_component + remainder_component)
)

trend_strength <- max(
  0,
  1 - var(remainder_component) /
    var(trend_component + remainder_component)
)

component_strength <- data.frame(
  component = c(
    "Weekly seasonal strength",
    "Trend strength"
  ),
  value = c(
    seasonal_strength,
    trend_strength
  )
)

write.csv(
  component_strength,
  file.path(output_dir, "stl_component_strength.csv"),
  row.names = FALSE
)

# ------------------------------------------------------------
# 13. Methodology and limitations
# ------------------------------------------------------------

methodology <- c(
  "NYC URBAN MOBILITY & CITY SERVICES INTELLIGENCE",
  "TLC DAILY TIME SERIES DIAGNOSTICS",
  "",
  "SOURCE",
  "Gold fact_tlc_daily.parquet joined to Gold dim_date.parquet.",
  "Source data were read only. No source records were modified.",
  "",
  "ANALYTICAL SCOPE",
  "2024-04-01 through 2024-06-30.",
  "91 daily observations.",
  "Daily TLC trip count is the analyzed variable.",
  "",
  "METHODS",
  "Descriptive statistics and seven-day centered rolling mean.",
  "Weekday demand profile.",
  "STL decomposition with weekly frequency 7 and periodic seasonal window.",
  "ACF and PACF diagnostics up to lag 28.",
  "ADF and KPSS tests on levels and first differences.",
  "",
  "INTERPRETATION",
  "ADF null hypothesis: the series has a unit root.",
  "KPSS null hypothesis: the series is level-stationary.",
  "The tests have different null hypotheses and must be interpreted together.",
  "STL weekly seasonality is descriptive and based on only 13 weekly cycles.",
  "",
  "LIMITATIONS",
  "The dataset covers one quarter only.",
  "Annual seasonality cannot be reliably assessed from this period.",
  "A 13-week sample limits the reliability of long-lag inference.",
  "ACF/PACF and stationarity tests are diagnostic, not causal evidence.",
  "No forecasting model has been selected or validated in this stage.",
  "",
  "NEXT STEP",
  "Review diagnostics before selecting ARIMA or ETS candidates.",
  "Any forecasting evaluation should use chronological rolling-origin validation."
)

writeLines(
  methodology,
  file.path(output_dir, "methodology_and_limitations.txt"),
  useBytes = TRUE
)

# ------------------------------------------------------------
# 14. Final status
# ------------------------------------------------------------

cat("\n============================================================\n")
cat("TIME SERIES DIAGNOSTICS COMPLETED\n")
cat("============================================================\n")

cat("OBSERVATIONS:", nrow(daily), "\n")
cat("STL FREQUENCY: 7 (weekly)\n")
cat("WEEKLY CYCLES: 13\n")
cat("ADF/KPSS TESTS:", nrow(stationarity_results), "\n")
cat("OUTPUT FILES:", length(list.files(output_dir)), "\n")
cat("OUTPUT DIRECTORY:", output_dir, "\n")
cat("SOURCE DATA MODIFIED: NO\n")
cat("FORECAST MODEL SELECTED: NO\n")
cat("CAUSAL CLAIMS: NONE\n")

cat("\nTIME SERIES DIAGNOSTICS STATUS: COMPLETED\n")