library(dplyr)
library(tidyr)
library(ggplot2)
library(tibble)

source("R/01_data_access/02_load_gold_parquet.R")

# ---------------------------------------------------------
# 1. Load Gold tables and standardize daily keys
# ---------------------------------------------------------

dates <- gold_data[["dim_date"]] %>%
  transmute(
    date_key = as.integer(date_key),
    calendar_date = as.Date(as.character(calendar_date)),
    month = format(
      as.Date(as.character(calendar_date)),
      "%Y-%m"
    ),
    weekday_number = as.integer(
      format(as.Date(as.character(calendar_date)), "%u")
    )
  ) %>%
  mutate(
    weekday = factor(
      c(
        "Monday", "Tuesday", "Wednesday", "Thursday",
        "Friday", "Saturday", "Sunday"
      )[weekday_number],
      levels = c(
        "Monday", "Tuesday", "Wednesday", "Thursday",
        "Friday", "Saturday", "Sunday"
      )
    )
  )

tlc_daily <- gold_data[["fact_tlc_daily"]] %>%
  transmute(
    date_key = as.integer(date_key),
    total_tlc_trips = as.numeric(total_trips)
  )

zone_dimension <- gold_data[["dim_zone"]] %>%
  mutate(
    zone_id = as.integer(zone_id),
    geography_type = toupper(trimws(geography_type))
  )

zone_fact <- gold_data[["fact_tlc_zone_daily"]] %>%
  transmute(
    date_key = as.integer(date_key),
    zone_id = as.integer(zone_id),
    trip_count = as.numeric(trip_count)
  )

weather <- gold_data[["fact_weather_daily"]] %>%
  transmute(
    date_key = as.integer(date_key),
    station_id = as.character(station_id),
    precipitation_mm = as.numeric(precipitation_mm),
    max_temperature_c = as.numeric(max_temperature_c),
    min_temperature_c = as.numeric(min_temperature_c)
  )

requests <- gold_data[["fact_311_daily_borough"]] %>%
  transmute(
    date_key = as.integer(date_key),
    borough_key = toupper(trimws(borough_key)),
    total_requests = as.numeric(total_requests),
    closed_requests = as.numeric(closed_requests)
  )

# ---------------------------------------------------------
# 2. Structural validation
# ---------------------------------------------------------

if (anyDuplicated(dates$date_key) > 0) {
  stop("Duplicate calendar dates detected.")
}

if (anyDuplicated(tlc_daily$date_key) > 0) {
  stop("Duplicate TLC daily keys detected.")
}

if (anyDuplicated(weather$date_key) > 0) {
  stop("Duplicate weather daily keys detected.")
}

if (anyDuplicated(zone_fact[c("date_key", "zone_id")]) > 0) {
  stop("Duplicate zone-date keys detected.")
}

if (anyDuplicated(requests[c("date_key", "borough_key")]) > 0) {
  stop("Duplicate 311 date-borough keys detected.")
}

if (!all(tlc_daily$date_key %in% dates$date_key)) {
  stop("TLC daily date reference validation failed.")
}

if (!all(weather$date_key %in% dates$date_key)) {
  stop("Weather date reference validation failed.")
}

if (!all(zone_fact$date_key %in% dates$date_key)) {
  stop("Zone fact date reference validation failed.")
}

if (!all(zone_fact$zone_id %in% zone_dimension$zone_id)) {
  stop("Zone dimension reference validation failed.")
}

if (!all(requests$date_key %in% dates$date_key)) {
  stop("311 daily date reference validation failed.")
}

if (anyNA(tlc_daily$total_tlc_trips) ||
    any(tlc_daily$total_tlc_trips < 0)) {
  stop("Invalid TLC daily trip totals.")
}

if (n_distinct(weather$station_id) != 1) {
  stop("Expected a single NOAA station.")
}

if (anyNA(weather$precipitation_mm) ||
    anyNA(weather$max_temperature_c) ||
    anyNA(weather$min_temperature_c)) {
  stop("Missing weather measurements detected.")
}

if (anyNA(requests$total_requests) ||
    anyNA(requests$closed_requests)) {
  stop("Missing 311 request measurements detected.")
}

# ---------------------------------------------------------
# 3. Aggregate zone facts at daily grain
# ---------------------------------------------------------

zone_enriched <- zone_fact %>%
  left_join(
    zone_dimension %>%
      select(zone_id, geography_type),
    by = "zone_id"
  )

if (anyNA(zone_enriched$geography_type)) {
  stop("Unmapped zone geography detected.")
}

zone_daily <- zone_enriched %>%
  group_by(date_key) %>%
  summarise(
    zone_fact_daily_total = sum(trip_count),
    nyc_zone_trips = sum(
      trip_count[geography_type == "NYC_BOROUGH"]
    ),
    other_geography_zone_trips = sum(
      trip_count[geography_type != "NYC_BOROUGH"]
    ),
    observed_zone_count = n_distinct(zone_id),
    .groups = "drop"
  )

if (anyDuplicated(zone_daily$date_key) > 0) {
  stop("Zone daily aggregation produced duplicate dates.")
}

# Geography reconciliation
geography_reconciliation <- zone_enriched %>%
  group_by(geography_type) %>%
  summarise(
    fact_rows = n(),
    total_trips = sum(trip_count),
    .groups = "drop"
  )

# ---------------------------------------------------------
# 4. Aggregate 311 at daily grain
# ---------------------------------------------------------

requests_daily <- requests %>%
  group_by(date_key) %>%
  summarise(
    total_311_requests_observed = sum(total_requests),
    closed_311_requests_observed = sum(closed_requests),
    observed_311_borough_count = n_distinct(borough_key),
    .groups = "drop"
  ) %>%
  mutate(
    closure_rate_311_pct = if_else(
      total_311_requests_observed > 0,
      100 * closed_311_requests_observed /
        total_311_requests_observed,
      NA_real_
    )
  )

# Identify missing date-borough combinations
borough_dimension <- gold_data[["dim_borough"]] %>%
  transmute(
    borough_key = toupper(trimws(borough_key)),
    borough_name
  )

expected_311_pairs <- tidyr::crossing(
  dates %>% select(date_key, calendar_date),
  borough_dimension %>% select(borough_key, borough_name)
)

observed_311_pairs <- requests %>%
  distinct(date_key, borough_key)

missing_311_pairs <- expected_311_pairs %>%
  anti_join(
    observed_311_pairs,
    by = c("date_key", "borough_key")
  ) %>%
  mutate(
    coverage_status = "ABSENT_FROM_SOURCE_GRAIN"
  )

# ---------------------------------------------------------
# 5. Build integrated daily dataset
# ---------------------------------------------------------

daily_integrated <- dates %>%
  left_join(tlc_daily, by = "date_key") %>%
  left_join(zone_daily, by = "date_key") %>%
  left_join(weather, by = "date_key") %>%
  left_join(requests_daily, by = "date_key") %>%
  mutate(
    wet_day = !is.na(precipitation_mm) &
      precipitation_mm > 0,
    wet_day_class = if_else(wet_day, "Wet", "Dry"),
    temperature_range_c =
      max_temperature_c - min_temperature_c,
    observed_311_borough_coverage_pct =
      100 * observed_311_borough_count /
      nrow(borough_dimension),
    tlc_zone_reconciliation_difference =
      total_tlc_trips - zone_fact_daily_total
  ) %>%
  arrange(calendar_date)

if (nrow(daily_integrated) != nrow(dates)) {
  stop("Integrated daily dataset does not match calendar grain.")
}

if (anyNA(daily_integrated$total_tlc_trips) ||
    anyNA(daily_integrated$precipitation_mm)) {
  stop("Incomplete TLC or weather coverage in integrated dataset.")
}

if (anyNA(daily_integrated$total_311_requests_observed)) {
  stop("Missing daily 311 aggregates.")
}

# ---------------------------------------------------------
# 6. Reconcile city totals
# ---------------------------------------------------------

total_tlc_trips <- sum(daily_integrated$total_tlc_trips)
total_zone_trips <- sum(daily_integrated$zone_fact_daily_total)
total_nyc_zone_trips <- sum(daily_integrated$nyc_zone_trips)

total_other_geography_trips <- sum(
  daily_integrated$other_geography_zone_trips
)

total_311_requests <- sum(
  daily_integrated$total_311_requests_observed
)

zone_reconciliation_difference <-
  total_tlc_trips - total_zone_trips

if (zone_reconciliation_difference != 0) {
  stop(
    "TLC daily versus zone fact total reconciliation failed: ",
    zone_reconciliation_difference
  )
}

# ---------------------------------------------------------
# 7. Descriptive Spearman associations
# ---------------------------------------------------------

association_pairs <- tribble(
  ~variable_x, ~variable_y,
  "total_tlc_trips", "precipitation_mm",
  "total_tlc_trips", "max_temperature_c",
  "total_tlc_trips", "min_temperature_c",
  "total_tlc_trips", "total_311_requests_observed",
  "nyc_zone_trips", "precipitation_mm",
  "nyc_zone_trips", "max_temperature_c",
  "nyc_zone_trips", "total_311_requests_observed",
  "total_311_requests_observed", "precipitation_mm",
  "total_311_requests_observed", "max_temperature_c"
)

spearman_results <- bind_rows(
  lapply(seq_len(nrow(association_pairs)), function(i) {
    x_name <- association_pairs$variable_x[i]
    y_name <- association_pairs$variable_y[i]

    x <- daily_integrated[[x_name]]
    y <- daily_integrated[[y_name]]

    valid <- complete.cases(x, y)
    rho <- if (
      sum(valid) >= 3 &&
      sd(x[valid]) > 0 &&
      sd(y[valid]) > 0
    ) {
      cor(x[valid], y[valid], method = "spearman")
    } else {
      NA_real_
    }

    tibble(
      variable_x = x_name,
      variable_y = y_name,
      complete_observations = sum(valid),
      spearman_rho = rho
    )
  })
)

# ---------------------------------------------------------
# 8. Wet versus dry day comparison
# ---------------------------------------------------------

wet_dry_summary <- daily_integrated %>%
  group_by(wet_day_class) %>%
  summarise(
    observed_days = n(),
    mean_daily_tlc_trips = mean(total_tlc_trips),
    median_daily_tlc_trips = median(total_tlc_trips),
    mean_daily_nyc_zone_trips = mean(nyc_zone_trips),
    mean_daily_311_requests = mean(
      total_311_requests_observed
    ),
    mean_max_temperature_c = mean(max_temperature_c),
    mean_precipitation_mm = mean(precipitation_mm),
    .groups = "drop"
  )

dry_tlc_mean <- wet_dry_summary %>%
  filter(wet_day_class == "Dry") %>%
  pull(mean_daily_tlc_trips)

wet_tlc_mean <- wet_dry_summary %>%
  filter(wet_day_class == "Wet") %>%
  pull(mean_daily_tlc_trips)

wet_dry_difference <- tibble(
  metric = c(
    "DRY_DAY_MEAN_TLC_TRIPS",
    "WET_DAY_MEAN_TLC_TRIPS",
    "WET_MINUS_DRY_MEAN_TRIPS",
    "WET_VS_DRY_MEAN_DIFFERENCE_PCT"
  ),
  value = as.character(c(
    dry_tlc_mean,
    wet_tlc_mean,
    wet_tlc_mean - dry_tlc_mean,
    100 * (wet_tlc_mean - dry_tlc_mean) / dry_tlc_mean
  ))
)

# Weekday-stratified descriptive comparison
weekday_wet_dry <- daily_integrated %>%
  group_by(weekday, wet_day_class) %>%
  summarise(
    observed_days = n(),
    mean_daily_tlc_trips = mean(total_tlc_trips),
    mean_daily_nyc_zone_trips = mean(nyc_zone_trips),
    mean_daily_311_requests = mean(
      total_311_requests_observed
    ),
    .groups = "drop"
  )

# ---------------------------------------------------------
# 9. Precipitation intensity groups
# ---------------------------------------------------------

precipitation_iqr_fence <- quantile(
  daily_integrated$precipitation_mm,
  0.75
) + 1.5 * IQR(daily_integrated$precipitation_mm)

daily_integrated <- daily_integrated %>%
  mutate(
    precipitation_group = case_when(
      precipitation_mm == 0 ~ "Dry (0 mm)",
      precipitation_mm <= precipitation_iqr_fence ~
        "Wet up to IQR fence",
      TRUE ~ "Higher precipitation"
    )
  )

precipitation_group_summary <- daily_integrated %>%
  group_by(precipitation_group) %>%
  summarise(
    observed_days = n(),
    mean_precipitation_mm = mean(precipitation_mm),
    mean_daily_tlc_trips = mean(total_tlc_trips),
    median_daily_tlc_trips = median(total_tlc_trips),
    mean_daily_nyc_zone_trips = mean(nyc_zone_trips),
    mean_daily_311_requests = mean(
      total_311_requests_observed
    ),
    .groups = "drop"
  )

# ---------------------------------------------------------
# 10. Monthly integrated summary
# ---------------------------------------------------------

monthly_integrated <- daily_integrated %>%
  group_by(month) %>%
  summarise(
    observed_days = n(),
    month_total_tlc_trips = sum(.data$total_tlc_trips),
    mean_daily_tlc_trips = mean(.data$total_tlc_trips),
    total_nyc_zone_trips = sum(.data$nyc_zone_trips),
    mean_daily_nyc_zone_trips = mean(.data$nyc_zone_trips),
    mean_daily_311_requests = mean(.data$total_311_requests_observed),
    month_total_311_requests = sum(.data$total_311_requests_observed),
    total_precipitation_mm = sum(.data$precipitation_mm),
    mean_daily_precipitation_mm = mean(.data$precipitation_mm),
    mean_max_temperature_c = mean(.data$max_temperature_c),
    wet_days = sum(.data$wet_day),
    .groups = "drop"
  ) %>%
  arrange(month)

if (sum(monthly_integrated$month_total_tlc_trips) != total_tlc_trips) {
  stop("Monthly TLC totals do not reconcile with the daily total.")
}

if (any(abs(
  monthly_integrated$mean_daily_tlc_trips -
    monthly_integrated$month_total_tlc_trips /
    monthly_integrated$observed_days
) > 1e-8)) {
  stop("Monthly TLC daily means failed validation.")
}

# ---------------------------------------------------------
# 11. Integrated quality and coverage metrics
# ---------------------------------------------------------

quality_summary <- tibble(
  metric = c(
    "CALENDAR_DAYS",
    "TLC_DAILY_RECORDS",
    "ZONE_DAILY_AGGREGATE_RECORDS",
    "WEATHER_RECORDS",
    "311_DAILY_AGGREGATE_RECORDS",
    "NOAA_STATIONS",
    "TOTAL_TLC_TRIPS",
    "TOTAL_ZONE_FACT_TRIPS",
    "TLC_ZONE_RECONCILIATION_DIFFERENCE",
    "TOTAL_NYC_BOROUGH_ZONE_TRIPS",
    "TOTAL_OTHER_GEOGRAPHY_TRIPS",
    "TOTAL_311_REQUESTS_OBSERVED",
    "EXPECTED_311_DATE_BOROUGH_PAIRS",
    "OBSERVED_311_DATE_BOROUGH_PAIRS",
    "MISSING_311_DATE_BOROUGH_PAIRS",
    "DATES_WITH_INCOMPLETE_311_BOROUGH_COVERAGE",
    "WET_DAYS",
    "DRY_DAYS"
  ),
  value = as.character(c(
    nrow(dates),
    nrow(tlc_daily),
    nrow(zone_daily),
    nrow(weather),
    nrow(requests_daily),
    n_distinct(weather$station_id),
    total_tlc_trips,
    total_zone_trips,
    zone_reconciliation_difference,
    total_nyc_zone_trips,
    total_other_geography_trips,
    total_311_requests,
    nrow(expected_311_pairs),
    nrow(observed_311_pairs),
    nrow(missing_311_pairs),
    sum(
      daily_integrated$observed_311_borough_count <
        nrow(borough_dimension)
    ),
    sum(daily_integrated$wet_day),
    sum(!daily_integrated$wet_day)
  ))
)

# ---------------------------------------------------------
# 12. Create output folder and export CSV reports
# ---------------------------------------------------------

run_stamp <- format(Sys.time(), "%Y%m%d_%H%M%S")

output_dir <- file.path(
  "reports/eda/integrated_mobility_weather",
  paste0("run_", run_stamp)
)

if (dir.exists(output_dir)) {
  stop("Output directory already exists. No overwriting.")
}

dir.create(output_dir, recursive = TRUE)

write.csv(
  daily_integrated,
  file.path(output_dir, "integrated_daily_dataset.csv"),
  row.names = FALSE
)

write.csv(
  spearman_results,
  file.path(output_dir, "integrated_spearman_associations.csv"),
  row.names = FALSE
)

write.csv(
  wet_dry_summary,
  file.path(output_dir, "wet_dry_daily_comparison.csv"),
  row.names = FALSE
)

write.csv(
  wet_dry_difference,
  file.path(output_dir, "wet_dry_tlc_difference.csv"),
  row.names = FALSE
)

write.csv(
  weekday_wet_dry,
  file.path(output_dir, "weekday_wet_dry_comparison.csv"),
  row.names = FALSE
)

write.csv(
  precipitation_group_summary,
  file.path(output_dir, "precipitation_group_summary.csv"),
  row.names = FALSE
)

write.csv(
  monthly_integrated,
  file.path(output_dir, "monthly_integrated_summary.csv"),
  row.names = FALSE
)

write.csv(
  missing_311_pairs,
  file.path(output_dir, "missing_311_borough_date_pairs.csv"),
  row.names = FALSE
)

write.csv(
  geography_reconciliation,
  file.path(output_dir, "geography_reconciliation.csv"),
  row.names = FALSE
)

write.csv(
  quality_summary,
  file.path(output_dir, "integrated_quality_summary.csv"),
  row.names = FALSE
)

# ---------------------------------------------------------
# 13. Visualizations
# ---------------------------------------------------------

p1 <- ggplot(
  daily_integrated,
  aes(x = precipitation_mm, y = total_tlc_trips)
) +
  geom_point() +
  geom_smooth(method = "loess", se = FALSE) +
  labs(
    title = "Daily TLC Trips and Precipitation",
    x = "Daily precipitation (mm)",
    y = "Daily TLC trips"
  ) +
  theme_minimal()

ggsave(
  file.path(output_dir, "01_tlc_trips_vs_precipitation.png"),
  p1, width = 10, height = 7, dpi = 150
)

p2 <- ggplot(
  daily_integrated,
  aes(x = max_temperature_c, y = total_tlc_trips)
) +
  geom_point() +
  geom_smooth(method = "loess", se = FALSE) +
  labs(
    title = "Daily TLC Trips and Maximum Temperature",
    x = "Maximum temperature (°C)",
    y = "Daily TLC trips"
  ) +
  theme_minimal()

ggsave(
  file.path(output_dir, "02_tlc_trips_vs_temperature.png"),
  p2, width = 10, height = 7, dpi = 150
)

p3 <- ggplot(
  daily_integrated,
  aes(x = wet_day_class, y = total_tlc_trips)
) +
  geom_boxplot() +
  labs(
    title = "Daily TLC Trips: Wet versus Dry Days",
    x = NULL,
    y = "Daily TLC trips"
  ) +
  theme_minimal()

ggsave(
  file.path(output_dir, "03_wet_dry_tlc_comparison.png"),
  p3, width = 9, height = 6, dpi = 150
)

p4 <- ggplot(
  daily_integrated,
  aes(
    x = total_311_requests_observed,
    y = total_tlc_trips
  )
) +
  geom_point() +
  geom_smooth(method = "loess", se = FALSE) +
  labs(
    title = "Daily NYC 311 Requests and TLC Trips",
    x = "Observed daily 311 requests",
    y = "Daily TLC trips"
  ) +
  theme_minimal()

ggsave(
  file.path(output_dir, "04_tlc_trips_vs_311_requests.png"),
  p4, width = 10, height = 7, dpi = 150
)

monthly_long <- monthly_integrated %>%
  select(
    month,
    mean_daily_tlc_trips,
    mean_daily_nyc_zone_trips,
    mean_daily_311_requests,
    mean_daily_precipitation_mm
  ) %>%
  pivot_longer(
    cols = -month,
    names_to = "measure",
    values_to = "monthly_daily_mean"
  )

p5 <- ggplot(
  monthly_long,
  aes(x = month, y = monthly_daily_mean, group = measure)
) +
  geom_line() +
  geom_point() +
  facet_wrap(~ measure, scales = "free_y") +
  labs(
    title = "Monthly Average Daily Mobility, Services and Weather",
    x = "Month",
    y = "Daily average"
  ) +
  theme_minimal()

ggsave(
  file.path(output_dir, "05_monthly_integrated_trends.png"),
  p5, width = 13, height = 8, dpi = 150
)

# ---------------------------------------------------------
# 14. Methodology and limitations
# ---------------------------------------------------------

notes <- c(
  "RQ06 - INTEGRATED MOBILITY AND WEATHER ANALYSIS",
  paste("Run timestamp:", run_stamp),
  paste("Calendar start:", min(daily_integrated$calendar_date)),
  paste("Calendar end:", max(daily_integrated$calendar_date)),
  paste("Daily observations:", nrow(daily_integrated)),
  "",
  "DATA GRAINS:",
  "- TLC daily: one city-wide daily record.",
  "- NYC zone demand: daily sum of zones classified as NYC_BOROUGH.",
  "- 311: daily sum of observed borough records.",
  "- Weather: one NOAA station daily record.",
  "",
  "METHOD NOTES:",
  "- Full TLC daily totals include all geographic classifications.",
  "- NYC zone trips include only NYC_BOROUGH zones.",
  "- Other geography and UNKNOWN trips remain separately reconciled.",
  "- The 311 total is the sum of borough records observed on that date.",
  "- The missing 2024-04-03 UNSPECIFIED record is not imputed.",
  "- 311 borough coverage is explicitly retained in the integrated dataset.",
  "- Wet day means precipitation greater than zero.",
  "- Wet/dry differences and Spearman coefficients are descriptive.",
  "- The IQR precipitation boundary is an exploratory sample threshold, not an official warning threshold.",
  "- One NOAA station does not represent all NYC microclimates.",
  "- Observational associations do not establish causation.",
  "- No inferential tests or causal models were performed.",
  "- Gold source records were not modified."
)

writeLines(
  notes,
  file.path(output_dir, "rq06_integrated_analysis_notes.txt")
)

# ---------------------------------------------------------
# 15. Validate all generated outputs
# ---------------------------------------------------------

expected_outputs <- c(
  "integrated_daily_dataset.csv",
  "integrated_spearman_associations.csv",
  "wet_dry_daily_comparison.csv",
  "wet_dry_tlc_difference.csv",
  "weekday_wet_dry_comparison.csv",
  "precipitation_group_summary.csv",
  "monthly_integrated_summary.csv",
  "missing_311_borough_date_pairs.csv",
  "geography_reconciliation.csv",
  "integrated_quality_summary.csv",
  "01_tlc_trips_vs_precipitation.png",
  "02_tlc_trips_vs_temperature.png",
  "03_wet_dry_tlc_comparison.png",
  "04_tlc_trips_vs_311_requests.png",
  "05_monthly_integrated_trends.png",
  "rq06_integrated_analysis_notes.txt"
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

cat("\nINTEGRATED QUALITY SUMMARY\n")
print(quality_summary, n = Inf)

cat("\nSPEARMAN ASSOCIATIONS\n")
print(spearman_results, n = Inf)

cat("\nWET VERSUS DRY DAY COMPARISON\n")
print(wet_dry_summary, n = Inf)

cat("\nWET-DRY TLC DIFFERENCE\n")
print(wet_dry_difference, n = Inf)

cat("\nWEEKDAY WET-DRY COMPARISON\n")
print(weekday_wet_dry, n = Inf)

cat("\nMONTHLY INTEGRATED SUMMARY\n")
print(monthly_integrated, n = Inf)

cat("\nGEOGRAPHIC RECONCILIATION\n")
print(geography_reconciliation, n = Inf)

cat("\nMISSING 311 BOROUGH-DATE PAIRS\n")
print(missing_311_pairs, n = Inf)

cat("\nOUTPUT FILES:", length(expected_outputs), "\n")
cat("OUTPUT DIRECTORY:\n")
cat(normalizePath(output_dir, winslash = "/", mustWork = TRUE), "\n")

cat("\nSOURCE DATA MODIFIED: NO\n")
cat("MISSING 311 RECORDS IMPUTED: NO\n")
cat("CAUSAL CLAIMS: NONE\n")
cat("RQ06 STATUS: COMPLETED\n")