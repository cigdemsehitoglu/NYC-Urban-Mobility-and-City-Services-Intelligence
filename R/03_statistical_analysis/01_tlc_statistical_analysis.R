library(dplyr)
library(tidyr)
library(ggplot2)
library(tibble)

source("R/01_data_access/02_load_gold_parquet.R")

# ---------------------------------------------------------
# 1. Prepare daily analytical dataset
# ---------------------------------------------------------

dates <- gold_data[["dim_date"]] %>%
  transmute(
    date_key = as.integer(date_key),
    calendar_date = as.Date(as.character(calendar_date)),
    month = format(
      as.Date(as.character(calendar_date)), "%Y-%m"
    ),
    weekday_number = as.integer(
      format(as.Date(as.character(calendar_date)), "%u")
    )
  ) %>%
  mutate(
    weekday = factor(
      c("Monday", "Tuesday", "Wednesday", "Thursday",
        "Friday", "Saturday", "Sunday")[weekday_number],
      levels = c("Monday", "Tuesday", "Wednesday", "Thursday",
                 "Friday", "Saturday", "Sunday")
    ),
    day_type = if_else(
      weekday_number >= 6,
      "Weekend",
      "Weekday"
    )
  )

tlc <- gold_data[["fact_tlc_daily"]] %>%
  transmute(
    date_key = as.integer(date_key),
    total_trips = as.numeric(total_trips)
  )

weather <- gold_data[["fact_weather_daily"]] %>%
  transmute(
    date_key = as.integer(date_key),
    precipitation_mm = as.numeric(precipitation_mm),
    max_temperature_c = as.numeric(max_temperature_c),
    min_temperature_c = as.numeric(min_temperature_c)
  )

requests <- gold_data[["fact_311_daily_borough"]] %>%
  group_by(date_key) %>%
  summarise(
    total_311_requests = sum(total_requests),
    .groups = "drop"
  ) %>%
  mutate(date_key = as.integer(date_key))

daily <- dates %>%
  left_join(tlc, by = "date_key") %>%
  left_join(weather, by = "date_key") %>%
  left_join(requests, by = "date_key") %>%
  mutate(
    temperature_range_c =
      max_temperature_c - min_temperature_c,
    wet_day = precipitation_mm > 0
  ) %>%
  arrange(calendar_date)

# ---------------------------------------------------------
# 2. Structural and measure validation
# ---------------------------------------------------------

if (nrow(daily) != 91) {
  stop("Expected 91 daily observations.")
}

if (anyDuplicated(daily$date_key) > 0) {
  stop("Duplicate daily keys detected.")
}

if (anyNA(daily)) {
  stop("Missing values detected in the analytical dataset.")
}

if (any(daily$total_trips < 0)) {
  stop("Negative daily trip totals detected.")
}

if (any(daily$total_311_requests < 0)) {
  stop("Negative 311 totals detected.")
}

# ---------------------------------------------------------
# 3. Overall statistical distribution
# ---------------------------------------------------------

x <- daily$total_trips

distribution_statistics <- tibble(
  metric = c(
    "OBSERVATIONS",
    "TOTAL_TRIPS",
    "MEAN",
    "MEDIAN",
    "STANDARD_DEVIATION",
    "VARIANCE",
    "MINIMUM",
    "FIRST_QUARTILE",
    "THIRD_QUARTILE",
    "MAXIMUM",
    "RANGE",
    "INTERQUARTILE_RANGE",
    "COEFFICIENT_OF_VARIATION_PCT",
    "SKEWNESS_MOMENT",
    "EXCESS_KURTOSIS_MOMENT"
  ),
  value = as.character(c(
    length(x),
    sum(x),
    mean(x),
    median(x),
    sd(x),
    var(x),
    min(x),
    quantile(x, 0.25),
    quantile(x, 0.75),
    max(x),
    diff(range(x)),
    IQR(x),
    100 * sd(x) / mean(x),
    mean((x - mean(x))^3) / sd(x)^3,
    mean((x - mean(x))^4) / sd(x)^4 - 3
  ))
)

# ---------------------------------------------------------
# 4. Seven-day circular block bootstrap
# ---------------------------------------------------------

block_bootstrap_ci <- function(
    values,
    statistic_function,
    B = 2000,
    block_length = 7
) {
  n <- length(values)

  if (n < block_length) {
    stop("Series shorter than the selected block length.")
  }

  number_of_blocks <- ceiling(n / block_length)
  bootstrap_estimates <- numeric(B)

  for (b in seq_len(B)) {
    starts <- sample.int(
      n,
      number_of_blocks,
      replace = TRUE
    )

    indices <- unlist(
      lapply(
        starts,
        function(s) {
          ((s - 1 + 0:(block_length - 1)) %% n) + 1
        }
      ),
      use.names = FALSE
    )

    sampled_values <- values[indices[seq_len(n)]]

    bootstrap_estimates[b] <-
      statistic_function(sampled_values)
  }

  quantile(
    bootstrap_estimates,
    probs = c(0.025, 0.975),
    names = FALSE
  )
}

set.seed(20261221)

mean_ci <- block_bootstrap_ci(x, mean)
median_ci <- block_bootstrap_ci(x, median)

bootstrap_uncertainty <- tibble(
  statistic = c("MEAN", "MEDIAN"),
  point_estimate = c(mean(x), median(x)),
  lower_95_pct = c(mean_ci[1], median_ci[1]),
  upper_95_pct = c(mean_ci[2], median_ci[2]),
  bootstrap_replicates = 2000,
  block_length_days = 7
)

# ---------------------------------------------------------
# 5. Monthly statistical profile
# ---------------------------------------------------------

monthly_statistics <- daily %>%
  group_by(month) %>%
  summarise(
    observations = n(),
    total_trips_month = sum(total_trips),
    mean_daily_trips = mean(total_trips),
    median_daily_trips = median(total_trips),
    sd_daily_trips = sd(total_trips),
    min_daily_trips = min(total_trips),
    max_daily_trips = max(total_trips),
    .groups = "drop"
  )

if (sum(monthly_statistics$total_trips_month) != sum(x)) {
  stop("Monthly and overall TLC totals do not reconcile.")
}

# ---------------------------------------------------------
# 6. Weekday statistical profile
# ---------------------------------------------------------

weekday_statistics <- daily %>%
  group_by(weekday) %>%
  summarise(
    observations = n(),
    mean_daily_trips = mean(total_trips),
    median_daily_trips = median(total_trips),
    sd_daily_trips = sd(total_trips),
    q1_daily_trips = quantile(total_trips, 0.25),
    q3_daily_trips = quantile(total_trips, 0.75),
    .groups = "drop"
  )

# Weekday/weekend profile
day_type_statistics <- daily %>%
  group_by(day_type) %>%
  summarise(
    observations = n(),
    mean_daily_trips = mean(total_trips),
    median_daily_trips = median(total_trips),
    sd_daily_trips = sd(total_trips),
    .groups = "drop"
  )

# ---------------------------------------------------------
# 7. Association estimates
# ---------------------------------------------------------

association_pairs <- tribble(
  ~variable_x, ~variable_y,
  "total_trips", "precipitation_mm",
  "total_trips", "max_temperature_c",
  "total_trips", "min_temperature_c",
  "total_trips", "total_311_requests",
  "total_trips", "temperature_range_c",
  "precipitation_mm", "total_311_requests"
)

association_statistics <- bind_rows(
  lapply(seq_len(nrow(association_pairs)), function(i) {

    x_name <- association_pairs$variable_x[i]
    y_name <- association_pairs$variable_y[i]

    x_values <- daily[[x_name]]
    y_values <- daily[[y_name]]

    valid <- complete.cases(x_values, y_values)

    tibble(
      variable_x = x_name,
      variable_y = y_name,
      observations = sum(valid),
      pearson_r = cor(
        x_values[valid],
        y_values[valid],
        method = "pearson"
      ),
      spearman_rho = cor(
        x_values[valid],
        y_values[valid],
        method = "spearman"
      )
    )
  })
)

# ---------------------------------------------------------
# 8. Statistical visualizations
# ---------------------------------------------------------

p1 <- ggplot(daily, aes(x = total_trips)) +
  geom_histogram(bins = 20) +
  labs(
    title = "Distribution of Daily TLC Trips",
    x = "Daily trips",
    y = "Frequency"
  ) +
  theme_minimal()

p2 <- ggplot(daily, aes(sample = total_trips)) +
  stat_qq() +
  stat_qq_line() +
  labs(
    title = "Normal Q-Q Plot of Daily TLC Trips",
    x = "Theoretical quantiles",
    y = "Sample quantiles"
  ) +
  theme_minimal()

p3 <- ggplot(
  bootstrap_uncertainty,
  aes(x = statistic, y = point_estimate)
) +
  geom_point(size = 3) +
  geom_errorbar(
    aes(
      ymin = lower_95_pct,
      ymax = upper_95_pct
    ),
    width = 0.15
  ) +
  labs(
    title = "Seven-Day Block Bootstrap Uncertainty",
    x = "Statistic",
    y = "Daily trips"
  ) +
  theme_minimal()

# ---------------------------------------------------------
# 9. Create timestamped outputs
# ---------------------------------------------------------

run_stamp <- format(Sys.time(), "%Y%m%d_%H%M%S")

output_dir <- file.path(
  "reports/statistical_analysis/tlc_daily",
  paste0("run_", run_stamp)
)

if (dir.exists(output_dir)) {
  stop("Output directory already exists.")
}

dir.create(output_dir, recursive = TRUE)

write.csv(
  daily,
  file.path(output_dir, "daily_statistical_dataset.csv"),
  row.names = FALSE
)

write.csv(
  distribution_statistics,
  file.path(output_dir, "overall_distribution_statistics.csv"),
  row.names = FALSE
)

write.csv(
  bootstrap_uncertainty,
  file.path(output_dir, "block_bootstrap_uncertainty.csv"),
  row.names = FALSE
)

write.csv(
  monthly_statistics,
  file.path(output_dir, "monthly_statistical_profile.csv"),
  row.names = FALSE
)

write.csv(
  weekday_statistics,
  file.path(output_dir, "weekday_statistical_profile.csv"),
  row.names = FALSE
)

write.csv(
  day_type_statistics,
  file.path(output_dir, "weekday_weekend_statistical_profile.csv"),
  row.names = FALSE
)

write.csv(
  association_statistics,
  file.path(output_dir, "daily_association_statistics.csv"),
  row.names = FALSE
)

ggsave(
  file.path(output_dir, "01_daily_trip_distribution.png"),
  p1, width = 10, height = 6, dpi = 150
)

ggsave(
  file.path(output_dir, "02_daily_trip_qq_plot.png"),
  p2, width = 8, height = 6, dpi = 150
)

ggsave(
  file.path(output_dir, "03_block_bootstrap_intervals.png"),
  p3, width = 9, height = 6, dpi = 150
)

notes <- c(
  "STATISTICAL ANALYSIS - DAILY TLC DEMAND",
  paste("Run:", run_stamp),
  paste("Observations:", nrow(daily)),
  "",
  "METHODS:",
  "- Distributional statistics are descriptive.",
  "- Mean and median uncertainty intervals use a circular seven-day block bootstrap.",
  "- Bootstrap replicates: 2000.",
  "- Random seed: 20261221.",
  "- Pearson and Spearman coefficients are association estimates.",
  "- No formal hypothesis tests were performed.",
  "- No causal conclusions are made.",
  "",
  "LIMITATIONS:",
  "- The analysis contains 91 daily observations.",
  "- The bootstrap interval depends on the selected seven-day block length.",
  "- Block length sensitivity should be assessed in a later robustness analysis.",
  "- Temporal dependence and seasonal structure require dedicated time-series analysis.",
  "- Statistical association does not establish causation."
)

writeLines(
  notes,
  file.path(output_dir, "statistical_analysis_methodology.txt")
)

expected_outputs <- c(
  "daily_statistical_dataset.csv",
  "overall_distribution_statistics.csv",
  "block_bootstrap_uncertainty.csv",
  "monthly_statistical_profile.csv",
  "weekday_statistical_profile.csv",
  "weekday_weekend_statistical_profile.csv",
  "daily_association_statistics.csv",
  "01_daily_trip_distribution.png",
  "02_daily_trip_qq_plot.png",
  "03_block_bootstrap_intervals.png",
  "statistical_analysis_methodology.txt"
)

missing_outputs <- expected_outputs[
  !file.exists(file.path(output_dir, expected_outputs))
]

if (length(missing_outputs) > 0) {
  stop(
    "Missing outputs: ",
    paste(missing_outputs, collapse = ", ")
  )
}

cat("\nOVERALL DISTRIBUTION STATISTICS\n")
print(distribution_statistics, n = Inf)

cat("\nBLOCK BOOTSTRAP UNCERTAINTY\n")
print(bootstrap_uncertainty, n = Inf)

cat("\nMONTHLY STATISTICS\n")
print(monthly_statistics, n = Inf)

cat("\nWEEKDAY STATISTICS\n")
print(weekday_statistics, n = Inf)

cat("\nWEEKDAY / WEEKEND STATISTICS\n")
print(day_type_statistics, n = Inf)

cat("\nASSOCIATION STATISTICS\n")
print(association_statistics, n = Inf)

cat("\nOUTPUT FILES:", length(expected_outputs), "\n")
cat("OUTPUT DIRECTORY:\n")
cat(normalizePath(output_dir, winslash = "/", mustWork = TRUE), "\n")

cat("\nSOURCE DATA MODIFIED: NO\n")
cat("FORMAL HYPOTHESIS TESTS: NOT PERFORMED\n")
cat("CAUSAL CLAIMS: NONE\n")
cat("STATISTICAL ANALYSIS STATUS: COMPLETED\n")