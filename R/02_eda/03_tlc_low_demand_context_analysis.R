# ============================================================
# NYC Urban Mobility & City Services Intelligence
# RQ01.3 - Low Demand Context Analysis
# TLC + NOAA + NYC 311 | Q2 2024
# ============================================================

library(dplyr)
library(ggplot2)

# ------------------------------------------------------------
# 1. Validate prerequisites
# ------------------------------------------------------------

required_tables <- c(
  "dim_date",
  "fact_tlc_daily",
  "fact_weather_daily",
  "fact_311_daily_borough"
)

if (!exists("gold_data")) {
  stop("Gold data is not loaded. Run 02_load_gold_parquet.R first.")
}

missing_tables <- setdiff(required_tables, names(gold_data))

if (length(missing_tables) > 0) {
  stop("Missing tables: ", paste(missing_tables, collapse = ", "))
}

# ------------------------------------------------------------
# 2. Validate source grain and keys
# ------------------------------------------------------------

date_dimension <- gold_data$dim_date %>%
  select(
    date_key,
    calendar_date,
    day_name,
    month_name,
    is_weekend
  ) %>%
  mutate(calendar_date = as.Date(calendar_date))

tlc <- gold_data$fact_tlc_daily

weather <- gold_data$fact_weather_daily %>%
  select(
    date_key,
    station_id,
    precipitation_mm,
    max_temperature_c,
    min_temperature_c
  )

services <- gold_data$fact_311_daily_borough

if (anyDuplicated(date_dimension$date_key) > 0) {
  stop("Duplicate date dimension keys detected.")
}

if (anyDuplicated(tlc$date_key) > 0) {
  stop("Duplicate TLC daily keys detected.")
}

if (anyDuplicated(weather$date_key) > 0) {
  stop("Weather data is not unique at daily grain.")
}

if (anyDuplicated(paste(services$date_key, services$borough_key)) > 0) {
  stop("Duplicate 311 date-borough keys detected.")
}

# ------------------------------------------------------------
# 3. Aggregate 311 to daily grain
# ------------------------------------------------------------

services_daily <- services %>%
  group_by(date_key) %>%
  summarise(
    borough_records = n(),
    boroughs_observed = n_distinct(borough_key),

    total_requests = sum(total_requests, na.rm = TRUE),

    closed_requests = sum(closed_requests, na.rm = TRUE),

    .groups = "drop"
  ) %>%
  mutate(
    closure_rate_pct = if_else(
      total_requests > 0,
      closed_requests / total_requests * 100,
      NA_real_
    )
  )

# ------------------------------------------------------------
# 4. Validate daily coverage
# ------------------------------------------------------------

expected_dates <- seq(
  as.Date("2024-04-01"),
  as.Date("2024-06-30"),
  by = "day"
)

if (nrow(tlc) != 91) {
  stop("TLC daily fact must contain 91 records.")
}

if (nrow(weather) != 91) {
  stop("NOAA daily fact must contain 91 records.")
}

if (nrow(services_daily) != 91) {
  stop(
    "311 daily aggregation must contain 91 dates. Found: ",
    nrow(services_daily)
  )
}

# ------------------------------------------------------------
# 5. Build integrated daily dataset
# ------------------------------------------------------------

daily_context <- date_dimension %>%
  inner_join(
    tlc %>%
      select(date_key, total_trips, avg_trip_distance, avg_fare),
    by = "date_key"
  ) %>%
  left_join(weather, by = "date_key") %>%
  left_join(services_daily, by = "date_key") %>%
  arrange(calendar_date)

if (nrow(daily_context) != 91) {
  stop("Integrated dataset does not contain exactly 91 rows.")
}

if (anyNA(daily_context$total_requests)) {
  stop("311 daily coverage has missing dates.")
}

if (anyNA(daily_context$precipitation_mm)) {
  stop("NOAA precipitation coverage has missing values.")
}

if (anyNA(daily_context$max_temperature_c) ||
    anyNA(daily_context$min_temperature_c)) {
  stop("NOAA temperature coverage has missing values.")
}

# ------------------------------------------------------------
# 6. Load previously identified demand candidates
# ------------------------------------------------------------

anomaly_root <- "reports/eda/tlc_daily_anomalies"

if (!dir.exists(anomaly_root)) {
  stop("Previous anomaly analysis directory not found.")
}

run_dirs <- list.dirs(
  anomaly_root,
  recursive = FALSE,
  full.names = TRUE
)

run_dirs <- run_dirs[
  grepl("^run_[0-9]{8}_[0-9]{6}$", basename(run_dirs))
]

if (length(run_dirs) == 0) {
  stop("No previous anomaly analysis run found.")
}

latest_run <- run_dirs[
  order(basename(run_dirs), decreasing = TRUE)[1]
]

candidate_file <- file.path(
  latest_run,
  "outlier_candidates.csv"
)

if (!file.exists(candidate_file)) {
  stop("Outlier candidate file not found.")
}

candidate_lookup <- read.csv(
  candidate_file,
  stringsAsFactors = FALSE
) %>%
  mutate(
    calendar_date = as.Date(calendar_date)
  ) %>%
  select(
    calendar_date,
    anomaly_reason = flag_reason,
    taxi_deviation_vs_weekday_median_pct =
      deviation_from_weekday_median_pct,
    taxi_weekday_median = weekday_median
  )

# ------------------------------------------------------------
# 7. Add official holiday context
# ------------------------------------------------------------

# Source:
# U.S. Office of Personnel Management
# https://www.opm.gov/policy-data-oversight/pay-leave/federal-holidays/
#
# 2024-05-27: Memorial Day
# 2024-06-19: Juneteenth National Independence Day

daily_context <- daily_context %>%
  mutate(
    holiday_context = case_when(
      calendar_date == as.Date("2024-05-27") ~
        "Memorial Day",

      calendar_date %in% as.Date(c(
        "2024-05-25",
        "2024-05-26"
      )) ~
        "Memorial Day weekend",

      calendar_date == as.Date("2024-06-19") ~
        "Juneteenth",

      TRUE ~ "No listed holiday context"
    ),

    is_federal_holiday = calendar_date %in% as.Date(c(
      "2024-05-27",
      "2024-06-19"
    )),

    temperature_range_c =
      max_temperature_c - min_temperature_c
  ) %>%
  left_join(candidate_lookup, by = "calendar_date") %>%
  mutate(
    is_outlier_candidate = !is.na(anomaly_reason)
  )

# ------------------------------------------------------------
# 8. Compare 311 demand with weekday baseline
# ------------------------------------------------------------

daily_context <- daily_context %>%
  group_by(day_name) %>%
  mutate(
    weekday_311_median = median(
      total_requests,
      na.rm = TRUE
    )
  ) %>%
  ungroup() %>%
  mutate(
    requests_vs_weekday_median_pct = if_else(
      weekday_311_median > 0,
      (total_requests / weekday_311_median - 1) * 100,
      NA_real_
    ),

    precipitation_percentile = percent_rank(precipitation_mm)
  )

# ------------------------------------------------------------
# 9. Candidate day context table
# ------------------------------------------------------------

candidate_context <- daily_context %>%
  filter(is_outlier_candidate) %>%
  select(
    calendar_date,
    day_name,
    total_trips,
    taxi_weekday_median,
    taxi_deviation_vs_weekday_median_pct,
    precipitation_mm,
    precipitation_percentile,
    max_temperature_c,
    min_temperature_c,
    temperature_range_c,
    total_requests,
    weekday_311_median,
    requests_vs_weekday_median_pct,
    closed_requests,
    closure_rate_pct,
    holiday_context,
    is_federal_holiday,
    anomaly_reason
  ) %>%
  arrange(calendar_date)

if (nrow(candidate_context) != 5) {
  stop(
    "Expected 5 candidate days from previous analysis. Found: ",
    nrow(candidate_context)
  )
}

# ------------------------------------------------------------
# 10. Candidate versus other day summary
# ------------------------------------------------------------

comparison_summary <- daily_context %>%
  mutate(
    day_group = if_else(
      is_outlier_candidate,
      "Demand review candidates",
      "Other days"
    )
  ) %>%
  group_by(day_group) %>%
  summarise(
    observed_days = n(),
    mean_daily_trips = mean(total_trips),
    mean_precipitation_mm = mean(precipitation_mm),
    mean_max_temperature_c = mean(max_temperature_c),
    mean_min_temperature_c = mean(min_temperature_c),
    mean_311_requests = mean(total_requests),
    mean_311_closure_rate_pct = mean(closure_rate_pct, na.rm = TRUE),
    .groups = "drop"
  )

# ------------------------------------------------------------
# 11. Exploratory Spearman associations
# ------------------------------------------------------------

spearman_pair <- function(x, y, x_name, y_name) {

  valid <- complete.cases(x, y)

  rho <- if (sum(valid) >= 3) {
    cor(
      x[valid],
      y[valid],
      method = "spearman"
    )
  } else {
    NA_real_
  }

  tibble(
    variable_x = x_name,
    variable_y = y_name,
    complete_observations = sum(valid),
    spearman_rho = rho
  )
}

association_summary <- bind_rows(
  spearman_pair(
    daily_context$total_trips,
    daily_context$precipitation_mm,
    "Daily taxi trips",
    "Daily precipitation"
  ),

  spearman_pair(
    daily_context$total_trips,
    daily_context$max_temperature_c,
    "Daily taxi trips",
    "Maximum temperature"
  ),

  spearman_pair(
    daily_context$total_trips,
    daily_context$total_requests,
    "Daily taxi trips",
    "Daily 311 requests"
  ),

  spearman_pair(
    daily_context$precipitation_mm,
    daily_context$total_requests,
    "Daily precipitation",
    "Daily 311 requests"
  )
)

# ------------------------------------------------------------
# 12. Create unique output directory
# ------------------------------------------------------------

run_id <- format(
  Sys.time(),
  "%Y%m%d_%H%M%S"
)

output_dir <- file.path(
  "reports",
  "eda",
  "tlc_low_demand_context",
  paste0("run_", run_id)
)

if (dir.exists(output_dir)) {
  stop("Output directory already exists.")
}

dir.create(
  output_dir,
  recursive = TRUE
)

# ------------------------------------------------------------
# 13. Export analytical outputs
# ------------------------------------------------------------

write.csv(
  daily_context,
  file.path(output_dir, "integrated_daily_context.csv"),
  row.names = FALSE
)

write.csv(
  candidate_context,
  file.path(output_dir, "low_demand_candidate_context.csv"),
  row.names = FALSE
)

write.csv(
  comparison_summary,
  file.path(output_dir, "candidate_vs_other_days_summary.csv"),
  row.names = FALSE
)

write.csv(
  association_summary,
  file.path(output_dir, "exploratory_spearman_associations.csv"),
  row.names = FALSE
)

# ------------------------------------------------------------
# 14. Visualization - Taxi demand context
# ------------------------------------------------------------

p1 <- ggplot(
  daily_context,
  aes(x = calendar_date, y = total_trips)
) +
  geom_line(color = "#4C78A8", linewidth = 0.7) +
  geom_point(
    data = filter(daily_context, is_outlier_candidate),
    color = "#D1495B",
    size = 2.5
  ) +
  labs(
    title = "Yellow Taxi Demand with Contextual Review Days",
    subtitle = "Q2 2024 | Red points indicate previously flagged days",
    x = "Date",
    y = "Daily trips"
  ) +
  theme_minimal(base_size = 12)

# ------------------------------------------------------------
# 15. Visualization - Weather context
# ------------------------------------------------------------

p2 <- ggplot(
  daily_context,
  aes(x = calendar_date, y = precipitation_mm)
) +
  geom_col(fill = "#72A0C1", width = 0.85) +
  geom_point(
    data = filter(daily_context, is_outlier_candidate),
    aes(y = precipitation_mm),
    color = "#D1495B",
    size = 2.5
  ) +
  labs(
    title = "Daily Precipitation and Low-Demand Review Days",
    subtitle = "NOAA daily station observations",
    x = "Date",
    y = "Precipitation (mm)"
  ) +
  theme_minimal(base_size = 12)

# ------------------------------------------------------------
# 16. Visualization - 311 service demand context
# ------------------------------------------------------------

p3 <- ggplot(
  daily_context,
  aes(x = calendar_date, y = total_requests)
) +
  geom_line(color = "#4C78A8", linewidth = 0.7) +
  geom_point(
    data = filter(daily_context, is_outlier_candidate),
    color = "#D1495B",
    size = 2.5
  ) +
  labs(
    title = "Daily 311 Requests and Low-Demand Review Days",
    subtitle = "311 borough records aggregated to date level",
    x = "Date",
    y = "Daily 311 requests"
  ) +
  theme_minimal(base_size = 12)

# ------------------------------------------------------------
# 17. Save visualizations
# ------------------------------------------------------------

ggsave(
  file.path(output_dir, "01_taxi_demand_context.png"),
  p1,
  width = 11,
  height = 6,
  dpi = 300,
  bg = "white"
)

ggsave(
  file.path(output_dir, "02_precipitation_context.png"),
  p2,
  width = 11,
  height = 6,
  dpi = 300,
  bg = "white"
)

ggsave(
  file.path(output_dir, "03_311_demand_context.png"),
  p3,
  width = 11,
  height = 6,
  dpi = 300,
  bg = "white"
)

# ------------------------------------------------------------
# 18. Print results
# ------------------------------------------------------------

cat("\n========================================\n")
cat("RQ01.3 - LOW DEMAND CONTEXT ANALYSIS\n")
cat("========================================\n")

cat("\nDATA COVERAGE\n")
cat("Integrated daily rows:", nrow(daily_context), "\n")
cat("NOAA stations:", n_distinct(daily_context$station_id), "\n")
cat("311 borough rows before aggregation:", nrow(services), "\n")
cat("311 daily rows after aggregation:", nrow(services_daily), "\n")

cat("\nLOW-DEMAND CANDIDATE CONTEXT\n")
print(as.data.frame(candidate_context), row.names = FALSE)

cat("\nCANDIDATE VERSUS OTHER DAYS\n")
print(as.data.frame(comparison_summary), row.names = FALSE)

cat("\nEXPLORATORY SPEARMAN ASSOCIATIONS\n")
print(as.data.frame(association_summary), row.names = FALSE)

cat("\nHOLIDAY CONTEXT\n")
print(
  as.data.frame(
    candidate_context %>%
      select(
        calendar_date,
        holiday_context,
        is_federal_holiday
      )
  ),
  row.names = FALSE
)

cat("\nSOURCE DATA MODIFIED: NO\n")
cat("CAUSAL CLAIMS: NONE\n")
cat("INFERENCE TESTS: NOT PERFORMED\n")

cat("\nOUTPUT DIRECTORY\n")
cat(normalizePath(output_dir, winslash = "/"), "\n")

cat("\nCONTEXT ANALYSIS STATUS: COMPLETED\n")
