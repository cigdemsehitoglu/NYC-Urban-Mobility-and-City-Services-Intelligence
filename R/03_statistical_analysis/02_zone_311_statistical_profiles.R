library(dplyr)
library(ggplot2)
library(tibble)

source("R/01_data_access/02_load_gold_parquet.R")

# ---------------------------------------------------------
# 1. Zone-level statistical profile
# ---------------------------------------------------------

zones <- gold_data[["dim_zone"]]
facts <- gold_data[["fact_tlc_zone_daily"]]

zone_daily <- facts %>%
  left_join(zones, by = "zone_id")

nyc_daily <- zone_daily %>%
  filter(geography_type == "NYC_BOROUGH")

if (nrow(nyc_daily) == 0) {
  stop("No NYC zone observations.")
}

zone_profile <- nyc_daily %>%
  group_by(zone_id, zone_name, borough, borough_key) %>%
  summarise(
    observed_days = n(),
    total_trips_zone = sum(trip_count),
    mean_daily_trips = mean(trip_count),
    median_daily_trips = median(trip_count),
    sd_daily_trips = sd(trip_count),
    min_daily_trips = min(trip_count),
    max_daily_trips = max(trip_count),
    .groups = "drop"
  ) %>%
  arrange(desc(total_trips_zone))

# Distribution of zone totals within each borough
borough_zone_statistics <- zone_profile %>%
  group_by(borough_key, borough) %>%
  summarise(
    zones_with_observations = n(),
    borough_total_trips = sum(total_trips_zone),
    mean_trips_per_zone = mean(total_trips_zone),
    median_trips_per_zone = median(total_trips_zone),
    sd_trips_per_zone = sd(total_trips_zone),
    q1_trips_per_zone = quantile(total_trips_zone, 0.25),
    q3_trips_per_zone = quantile(total_trips_zone, 0.75),
    min_trips_per_zone = min(total_trips_zone),
    max_trips_per_zone = max(total_trips_zone),
    .groups = "drop"
  ) %>%
  arrange(desc(borough_total_trips))

# Zone coverage without imputing absent zones
nyc_zone_dimension <- zones %>%
  filter(geography_type == "NYC_BOROUGH")

observed_nyc_zone_ids <- unique(nyc_daily$zone_id)

unobserved_nyc_zones <- nyc_zone_dimension %>%
  filter(!zone_id %in% observed_nyc_zone_ids)

# ---------------------------------------------------------
# 2. 311 borough-level statistical profile
# ---------------------------------------------------------

dates <- gold_data[["dim_date"]] %>%
  transmute(
    date_key = as.integer(date_key),
    calendar_date = as.Date(as.character(calendar_date)),
    weekday_number = as.integer(
      format(as.Date(as.character(calendar_date)), "%u")
    )
  )

borough_dim <- gold_data[["dim_borough"]]

requests <- gold_data[["fact_311_daily_borough"]] %>%
  left_join(dates, by = "date_key") %>%
  left_join(borough_dim, by = "borough_key") %>%
  mutate(
    unclosed_requests = total_requests - closed_requests,
    daily_closure_rate_pct = if_else(
      total_requests > 0,
      100 * closed_requests / total_requests,
      NA_real_
    )
  )

if (any(requests$closed_requests > requests$total_requests)) {
  stop("Invalid 311 closure counts.")
}

if (any(requests$total_requests < 0) ||
    any(requests$closed_requests < 0)) {
  stop("Negative 311 request counts.")
}

# Descriptive daily distribution for each borough
borough_311_statistics <- requests %>%
  group_by(borough_key, borough_name) %>%
  summarise(
    observed_days = n(),
    borough_total_requests = sum(.data$total_requests),
    mean_daily_requests = mean(.data$total_requests),
    median_daily_requests = median(.data$total_requests),
    sd_daily_requests = sd(.data$total_requests),
    q1_daily_requests = quantile(.data$total_requests, 0.25),
    q3_daily_requests = quantile(.data$total_requests, 0.75),
    min_daily_requests = min(.data$total_requests),
    max_daily_requests = max(.data$total_requests),
    weighted_closure_rate_pct =
      100 * sum(.data$closed_requests) /
      sum(.data$total_requests),
    median_daily_closure_rate_pct =
      median(.data$daily_closure_rate_pct, na.rm = TRUE),
    .groups = "drop"
  ) %>%
  arrange(desc(borough_total_requests))

# Weekday distribution of borough-level 311 demand
weekday_311_statistics <- requests %>%
  mutate(
    weekday = factor(
      c("Monday", "Tuesday", "Wednesday", "Thursday",
        "Friday", "Saturday", "Sunday")[weekday_number],
      levels = c("Monday", "Tuesday", "Wednesday",
                 "Thursday", "Friday", "Saturday", "Sunday")
    )
  ) %>%
  group_by(borough_key, borough_name, weekday) %>%
  summarise(
    observed_days = n(),
    mean_daily_requests = mean(total_requests),
    median_daily_requests = median(total_requests),
    mean_daily_closure_rate_pct =
      mean(daily_closure_rate_pct, na.rm = TRUE),
    .groups = "drop"
  )

# ---------------------------------------------------------
# 3. Statistical quality summary
# ---------------------------------------------------------

expected_311_pairs <- nrow(dates) *
  nrow(borough_dim)

observed_311_pairs <- nrow(requests)

quality_summary <- tibble(
  metric = c(
    "NYC_ZONE_DIMENSION_COUNT",
    "NYC_ZONES_WITH_OBSERVATIONS",
    "NYC_ZONES_WITHOUT_OBSERVATIONS",
    "NYC_ZONE_DATE_FACT_ROWS",
    "NYC_TOTAL_TRIPS",
    "311_BOROUGH_DIMENSION_COUNT",
    "311_EXPECTED_DATE_BOROUGH_PAIRS",
    "311_OBSERVED_DATE_BOROUGH_PAIRS",
    "311_MISSING_DATE_BOROUGH_PAIRS",
    "311_NEGATIVE_REQUEST_RECORDS",
    "311_INVALID_CLOSURE_RECORDS",
    "311_TOTAL_REQUESTS",
    "311_TOTAL_CLOSED_REQUESTS"
  ),
  value = as.character(c(
    nrow(nyc_zone_dimension),
    length(observed_nyc_zone_ids),
    nrow(unobserved_nyc_zones),
    nrow(nyc_daily),
    sum(nyc_daily$trip_count),
    nrow(borough_dim),
    expected_311_pairs,
    observed_311_pairs,
    expected_311_pairs - observed_311_pairs,
    sum(requests$total_requests < 0 |
          requests$closed_requests < 0),
    sum(requests$closed_requests > requests$total_requests),
    sum(requests$total_requests),
    sum(requests$closed_requests)
  ))
)

# ---------------------------------------------------------
# 4. Create output directory
# ---------------------------------------------------------

run_stamp <- format(Sys.time(), "%Y%m%d_%H%M%S")

output_dir <- file.path(
  "reports/statistical_analysis/zone_311",
  paste0("run_", run_stamp)
)

if (dir.exists(output_dir)) {
  stop("Output directory already exists.")
}

dir.create(output_dir, recursive = TRUE)

# ---------------------------------------------------------
# 5. Export statistical tables
# ---------------------------------------------------------

write.csv(
  zone_profile,
  file.path(output_dir, "nyc_zone_statistical_profile.csv"),
  row.names = FALSE
)

write.csv(
  borough_zone_statistics,
  file.path(output_dir, "borough_zone_distribution_statistics.csv"),
  row.names = FALSE
)

write.csv(
  unobserved_nyc_zones,
  file.path(output_dir, "nyc_zones_without_observations.csv"),
  row.names = FALSE
)

write.csv(
  borough_311_statistics,
  file.path(output_dir, "borough_311_statistical_profile.csv"),
  row.names = FALSE
)

write.csv(
  weekday_311_statistics,
  file.path(output_dir, "weekday_311_statistical_profile.csv"),
  row.names = FALSE
)

write.csv(
  quality_summary,
  file.path(output_dir, "zone_311_statistical_quality.csv"),
  row.names = FALSE
)

# ---------------------------------------------------------
# 6. Statistical visualizations
# ---------------------------------------------------------

p1 <- ggplot(
  zone_profile,
  aes(x = log10(total_trips_zone + 1))
) +
  geom_histogram(bins = 25) +
  labs(
    title = "Distribution of NYC Zone Total Trips",
    x = "Log10 of zone total trips + 1",
    y = "Number of zones"
  ) +
  theme_minimal()

ggsave(
  file.path(output_dir, "01_zone_total_trip_distribution.png"),
  p1, width = 10, height = 6, dpi = 150
)

p2 <- ggplot(
  zone_profile,
  aes(
    x = reorder(borough, total_trips_zone, FUN = median),
    y = total_trips_zone
  )
) +
  geom_boxplot() +
  coord_flip() +
  scale_y_log10() +
  labs(
    title = "Zone-Level Total Trip Distribution by Borough",
    x = NULL,
    y = "Total trips per zone (log scale)"
  ) +
  theme_minimal()

ggsave(
  file.path(output_dir, "02_zone_distribution_by_borough.png"),
  p2, width = 11, height = 7, dpi = 150
)

p3 <- ggplot(
  requests,
  aes(
    x = reorder(borough_name, total_requests, FUN = median),
    y = total_requests
  )
) +
  geom_boxplot() +
  coord_flip() +
  labs(
    title = "Daily 311 Request Distribution by Borough",
    x = NULL,
    y = "Daily requests"
  ) +
  theme_minimal()

ggsave(
  file.path(output_dir, "03_daily_311_distribution_by_borough.png"),
  p3, width = 11, height = 7, dpi = 150
)

# ---------------------------------------------------------
# 7. Methodology
# ---------------------------------------------------------

notes <- c(
  "STATISTICAL ANALYSIS - ZONE AND 311 PROFILES",
  paste("Run:", run_stamp),
  "",
  "METHODS:",
  "- Zone profile statistics use observed NYC zone-day records.",
  "- Borough zone distributions summarize 91-day zone totals.",
  "- Zones without fact observations are separately listed.",
  "- 311 daily distributions use observed borough-day records.",
  "- Unspecified remains a separate category.",
  "- Weighted closure rate is total closed divided by total requests.",
  "- Daily closure rate median is reported separately.",
  "- No missing borough-date combinations are imputed.",
  "- No formal hypothesis tests were performed.",
  "- Descriptive statistics do not establish causality."
)

writeLines(
  notes,
  file.path(output_dir, "zone_311_statistical_methodology.txt")
)

# ---------------------------------------------------------
# 8. Validate outputs and print results
# ---------------------------------------------------------

expected_outputs <- c(
  "nyc_zone_statistical_profile.csv",
  "borough_zone_distribution_statistics.csv",
  "nyc_zones_without_observations.csv",
  "borough_311_statistical_profile.csv",
  "weekday_311_statistical_profile.csv",
  "zone_311_statistical_quality.csv",
  "01_zone_total_trip_distribution.png",
  "02_zone_distribution_by_borough.png",
  "03_daily_311_distribution_by_borough.png",
  "zone_311_statistical_methodology.txt"
)

missing_outputs <- expected_outputs[
  !file.exists(file.path(output_dir, expected_outputs))
]

if (length(missing_outputs) > 0) {
  stop("Missing outputs: ", paste(missing_outputs, collapse = ", "))
}

cat("\nZONE QUALITY AND COVERAGE\n")
print(quality_summary, n = Inf)

cat("\nBOROUGH ZONE DISTRIBUTIONS\n")
print(borough_zone_statistics, n = Inf)

cat("\n311 BOROUGH STATISTICS\n")
print(borough_311_statistics, n = Inf)

cat("\nWEEKDAY 311 STATISTICS\n")
print(weekday_311_statistics, n = Inf)

cat("\nOUTPUT FILES:", length(expected_outputs), "\n")
cat("OUTPUT DIRECTORY:\n")
cat(normalizePath(output_dir, winslash = "/", mustWork = TRUE), "\n")

cat("\nSOURCE DATA MODIFIED: NO\n")
cat("MISSING RECORDS IMPUTED: NO\n")
cat("FORMAL HYPOTHESIS TESTS: NOT PERFORMED\n")
cat("CAUSAL CLAIMS: NONE\n")
cat("STATISTICAL PROFILE STATUS: COMPLETED\n")