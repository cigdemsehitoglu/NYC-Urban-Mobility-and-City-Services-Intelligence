library(dplyr)
library(ggplot2)
library(tibble)

source("R/01_data_access/02_load_gold_parquet.R")

# Load and prepare Gold weather data
dates <- gold_data[["dim_date"]] %>%
  transmute(
    date_key = as.integer(date_key),
    calendar_date = as.Date(as.character(calendar_date)),
    month = format(
      as.Date(as.character(calendar_date)),
      "%Y-%m"
    )
  )

weather_source <- gold_data[["fact_weather_daily"]]

weather <- weather_source %>%
  transmute(
    date_key = as.integer(date_key),
    station_id = as.character(station_id),
    precipitation_mm = as.numeric(precipitation_mm),
    max_temperature_c = as.numeric(max_temperature_c),
    min_temperature_c = as.numeric(min_temperature_c)
  )

# Structural validation
if (anyDuplicated(dates$date_key) > 0) {
  stop("Duplicate date keys in dim_date.")
}

if (anyDuplicated(weather$date_key) > 0) {
  stop("Duplicate weather date keys detected.")
}

if (!all(weather$date_key %in% dates$date_key)) {
  stop("Weather contains unmatched date keys.")
}

if (nrow(weather) != nrow(dates)) {
  stop("Weather and calendar row counts do not match.")
}

if (n_distinct(weather$station_id) != 1) {
  stop("Expected exactly one NOAA weather station.")
}

if (
  anyNA(weather$precipitation_mm) ||
  anyNA(weather$max_temperature_c) ||
  anyNA(weather$min_temperature_c)
) {
  stop("Missing weather measurements detected.")
}

if (
  any(weather$precipitation_mm < 0) ||
  any(weather$min_temperature_c > weather$max_temperature_c)
) {
  stop("Invalid precipitation or temperature values detected.")
}

# Attach calendar attributes
weather_daily <- weather %>%
  left_join(dates, by = "date_key") %>%
  arrange(calendar_date) %>%
  mutate(
    temperature_range_c = max_temperature_c - min_temperature_c,
    is_wet_day = precipitation_mm > 0,
    precipitation_iqr_flag = FALSE,
    precipitation_p95_flag = FALSE
  )

if (anyNA(weather_daily$calendar_date)) {
  stop("Calendar date mapping failed.")
}

# Precipitation distribution thresholds
precip_q1 <- as.numeric(
  quantile(weather_daily$precipitation_mm, 0.25)
)

precip_q3 <- as.numeric(
  quantile(weather_daily$precipitation_mm, 0.75)
)

precip_iqr <- IQR(weather_daily$precipitation_mm)
precip_iqr_upper <- precip_q3 + 1.5 * precip_iqr

precip_p95 <- as.numeric(
  quantile(weather_daily$precipitation_mm, 0.95)
)

weather_daily <- weather_daily %>%
  mutate(
    precipitation_iqr_flag =
      precipitation_mm > precip_iqr_upper,
    precipitation_p95_flag =
      precipitation_mm > precip_p95
  )

# Distribution summaries
weather_distribution <- tibble(
  metric = c(
    "PRECIPITATION_MEAN_MM",
    "PRECIPITATION_MEDIAN_MM",
    "PRECIPITATION_SD_MM",
    "PRECIPITATION_MIN_MM",
    "PRECIPITATION_MAX_MM",
    "PRECIPITATION_Q1_MM",
    "PRECIPITATION_Q3_MM",
    "PRECIPITATION_P95_MM",
    "PRECIPITATION_IQR_UPPER_FENCE_MM",
    "MAX_TEMPERATURE_MEAN_C",
    "MAX_TEMPERATURE_MEDIAN_C",
    "MAX_TEMPERATURE_MIN_C",
    "MAX_TEMPERATURE_MAX_C",
    "MIN_TEMPERATURE_MEAN_C",
    "MIN_TEMPERATURE_MEDIAN_C",
    "MIN_TEMPERATURE_MIN_C",
    "MIN_TEMPERATURE_MAX_C",
    "TEMPERATURE_RANGE_MEAN_C",
    "WET_DAYS",
    "DRY_DAYS",
    "WET_DAY_SHARE_PCT",
    "PRECIPITATION_IQR_CANDIDATES",
    "PRECIPITATION_P95_CANDIDATES"
  ),
  value = as.character(c(
    mean(weather_daily$precipitation_mm),
    median(weather_daily$precipitation_mm),
    sd(weather_daily$precipitation_mm),
    min(weather_daily$precipitation_mm),
    max(weather_daily$precipitation_mm),
    precip_q1,
    precip_q3,
    precip_p95,
    precip_iqr_upper,
    mean(weather_daily$max_temperature_c),
    median(weather_daily$max_temperature_c),
    min(weather_daily$max_temperature_c),
    max(weather_daily$max_temperature_c),
    mean(weather_daily$min_temperature_c),
    median(weather_daily$min_temperature_c),
    min(weather_daily$min_temperature_c),
    max(weather_daily$min_temperature_c),
    mean(weather_daily$temperature_range_c),
    sum(weather_daily$is_wet_day),
    sum(!weather_daily$is_wet_day),
    100 * mean(weather_daily$is_wet_day),
    sum(weather_daily$precipitation_iqr_flag),
    sum(weather_daily$precipitation_p95_flag)
  ))
)

# Monthly weather summary
monthly_weather <- weather_daily %>%
  group_by(month) %>%
  summarise(
    observed_days = n(),
    total_precipitation_mm = sum(precipitation_mm),
    mean_daily_precipitation_mm = mean(precipitation_mm),
    max_daily_precipitation_mm = max(precipitation_mm),
    wet_days = sum(is_wet_day),
    mean_max_temperature_c = mean(max_temperature_c),
    mean_min_temperature_c = mean(min_temperature_c),
    mean_temperature_range_c = mean(temperature_range_c),
    hottest_day_max_temperature_c = max(max_temperature_c),
    coldest_day_min_temperature_c = min(min_temperature_c),
    .groups = "drop"
  ) %>%
  arrange(month)

# Precipitation review candidates
precipitation_candidates <- weather_daily %>%
  filter(
    precipitation_iqr_flag |
      precipitation_p95_flag
  ) %>%
  arrange(desc(precipitation_mm)) %>%
  select(
    calendar_date,
    precipitation_mm,
    max_temperature_c,
    min_temperature_c,
    temperature_range_c,
    precipitation_iqr_flag,
    precipitation_p95_flag
  )

# Temperature extremes
temperature_extremes <- bind_rows(
  weather_daily %>%
    arrange(desc(max_temperature_c)) %>%
    slice_head(n = 10) %>%
    mutate(extreme_type = "HIGHEST_DAILY_MAX_TEMPERATURE"),
  weather_daily %>%
    arrange(min_temperature_c) %>%
    slice_head(n = 10) %>%
    mutate(extreme_type = "LOWEST_DAILY_MIN_TEMPERATURE")
) %>%
  select(
    extreme_type,
    calendar_date,
    precipitation_mm,
    max_temperature_c,
    min_temperature_c,
    temperature_range_c
  )

# Daily weather quality and coverage checks
coverage_summary <- tibble(
  metric = c(
    "CALENDAR_DAYS",
    "WEATHER_RECORDS",
    "WEATHER_STATIONS",
    "UNIQUE_WEATHER_DATES",
    "MISSING_WEATHER_DATES",
    "MISSING_MEASUREMENTS",
    "NEGATIVE_PRECIPITATION_RECORDS",
    "MIN_GREATER_THAN_MAX_TEMPERATURE_RECORDS",
    "DATE_COVERAGE_PCT"
  ),
  value = as.character(c(
    nrow(dates),
    nrow(weather_daily),
    n_distinct(weather_daily$station_id),
    n_distinct(weather_daily$date_key),
    nrow(anti_join(
      dates,
      weather %>% distinct(date_key),
      by = "date_key"
    )),
    sum(
      is.na(weather$precipitation_mm) |
        is.na(weather$max_temperature_c) |
        is.na(weather$min_temperature_c)
    ),
    sum(weather$precipitation_mm < 0),
    sum(weather$min_temperature_c > weather$max_temperature_c),
    100 * n_distinct(weather_daily$date_key) / nrow(dates)
  ))
)

# Descriptive associations among weather measures
weather_associations <- tibble(
  variable_x = c(
    "Precipitation",
    "Precipitation",
    "Maximum temperature"
  ),
  variable_y = c(
    "Maximum temperature",
    "Temperature range",
    "Temperature range"
  ),
  spearman_rho = c(
    cor(
      weather_daily$precipitation_mm,
      weather_daily$max_temperature_c,
      method = "spearman"
    ),
    cor(
      weather_daily$precipitation_mm,
      weather_daily$temperature_range_c,
      method = "spearman"
    ),
    cor(
      weather_daily$max_temperature_c,
      weather_daily$temperature_range_c,
      method = "spearman"
    )
  ),
  complete_observations = nrow(weather_daily)
)

# Create timestamped report folder
run_stamp <- format(Sys.time(), "%Y%m%d_%H%M%S")

output_dir <- file.path(
  "reports/eda/noaa_weather",
  paste0("run_", run_stamp)
)

if (dir.exists(output_dir)) {
  stop("Output directory already exists. No overwriting.")
}

dir.create(output_dir, recursive = TRUE)

# Export CSV outputs
write.csv(
  weather_daily,
  file.path(output_dir, "daily_weather_analysis.csv"),
  row.names = FALSE
)

write.csv(
  monthly_weather,
  file.path(output_dir, "monthly_weather_summary.csv"),
  row.names = FALSE
)

write.csv(
  weather_distribution,
  file.path(output_dir, "weather_distribution_summary.csv"),
  row.names = FALSE
)

write.csv(
  precipitation_candidates,
  file.path(output_dir, "precipitation_review_candidates.csv"),
  row.names = FALSE
)

write.csv(
  temperature_extremes,
  file.path(output_dir, "temperature_extremes.csv"),
  row.names = FALSE
)

write.csv(
  coverage_summary,
  file.path(output_dir, "weather_coverage_quality.csv"),
  row.names = FALSE
)

write.csv(
  weather_associations,
  file.path(output_dir, "weather_spearman_associations.csv"),
  row.names = FALSE
)

# Chart 1: Daily precipitation
p1 <- ggplot(
  weather_daily,
  aes(x = calendar_date, y = precipitation_mm)
) +
  geom_col() +
  labs(
    title = "Daily Precipitation - NOAA Station",
    x = "Date",
    y = "Precipitation (mm)"
  ) +
  theme_minimal()

ggsave(
  file.path(output_dir, "01_daily_precipitation.png"),
  p1, width = 13, height = 6, dpi = 150
)

# Chart 2: Daily minimum and maximum temperature
temperature_long <- weather_daily %>%
  select(
    calendar_date,
    max_temperature_c,
    min_temperature_c
  ) %>%
  tidyr::pivot_longer(
    cols = c(max_temperature_c, min_temperature_c),
    names_to = "temperature_type",
    values_to = "temperature_c"
  ) %>%
  mutate(
    temperature_type = recode(
      temperature_type,
      max_temperature_c = "Daily maximum",
      min_temperature_c = "Daily minimum"
    )
  )

p2 <- ggplot(
  temperature_long,
  aes(
    x = calendar_date,
    y = temperature_c,
    color = temperature_type
  )
) +
  geom_line(linewidth = 0.7) +
  labs(
    title = "Daily Minimum and Maximum Temperature",
    x = "Date",
    y = "Temperature (°C)",
    color = "Measure"
  ) +
  theme_minimal()

ggsave(
  file.path(output_dir, "02_daily_temperature.png"),
  p2, width = 13, height = 6, dpi = 150
)

# Chart 3: Precipitation distribution
p3 <- ggplot(
  weather_daily,
  aes(x = precipitation_mm)
) +
  geom_histogram(bins = 30) +
  labs(
    title = "Daily Precipitation Distribution",
    x = "Precipitation (mm)",
    y = "Number of days"
  ) +
  theme_minimal()

ggsave(
  file.path(output_dir, "03_precipitation_distribution.png"),
  p3, width = 10, height = 6, dpi = 150
)

# Chart 4: Monthly precipitation
p4 <- ggplot(
  monthly_weather,
  aes(x = month, y = total_precipitation_mm)
) +
  geom_col() +
  labs(
    title = "Monthly Total Precipitation",
    x = "Month",
    y = "Precipitation (mm)"
  ) +
  theme_minimal()

ggsave(
  file.path(output_dir, "04_monthly_precipitation.png"),
  p4, width = 10, height = 6, dpi = 150
)

# Chart 5: Daily temperature range
p5 <- ggplot(
  weather_daily,
  aes(x = calendar_date, y = temperature_range_c)
) +
  geom_line() +
  labs(
    title = "Daily Temperature Range",
    x = "Date",
    y = "Maximum minus minimum (°C)"
  ) +
  theme_minimal()

ggsave(
  file.path(output_dir, "05_daily_temperature_range.png"),
  p5, width = 13, height = 6, dpi = 150
)

# Methodology and limitations
notes <- c(
  "RQ05 - NOAA WEATHER EXPLORATORY DATA ANALYSIS",
  paste("Run timestamp:", run_stamp),
  paste("Station ID:", unique(weather_daily$station_id)),
  paste("Start date:", min(weather_daily$calendar_date)),
  paste("End date:", max(weather_daily$calendar_date)),
  paste("Observation days:", nrow(weather_daily)),
  "",
  "METHOD NOTES:",
  "- Weather observations come from one NOAA station: USW00094728.",
  "- Daily precipitation is measured in millimeters.",
  "- Daily maximum and minimum temperatures are measured in Celsius.",
  "- Wet day is defined operationally as precipitation greater than zero.",
  "- Precipitation IQR and P95 flags are data-driven review candidates, not official severe-weather classifications.",
  "- Temperature range is calculated as daily maximum minus daily minimum.",
  "- Spearman coefficients are descriptive associations only.",
  "- One station cannot fully represent spatial weather variability across NYC.",
  "- No causal claims or inferential tests are made.",
  "- Gold source records are not modified."
)

writeLines(
  notes,
  file.path(output_dir, "rq05_weather_analysis_notes.txt")
)

# Validate all expected outputs
expected_outputs <- c(
  "daily_weather_analysis.csv",
  "monthly_weather_summary.csv",
  "weather_distribution_summary.csv",
  "precipitation_review_candidates.csv",
  "temperature_extremes.csv",
  "weather_coverage_quality.csv",
  "weather_spearman_associations.csv",
  "01_daily_precipitation.png",
  "02_daily_temperature.png",
  "03_precipitation_distribution.png",
  "04_monthly_precipitation.png",
  "05_daily_temperature_range.png",
  "rq05_weather_analysis_notes.txt"
)

missing_outputs <- expected_outputs[
  !file.exists(file.path(output_dir, expected_outputs))
]

if (length(missing_outputs) > 0) {
  stop(
    "Missing output files: ",
    paste(missing_outputs, collapse = ", ")
  )
}

cat("\nWEATHER COVERAGE AND QUALITY\n")
print(coverage_summary, n = Inf)

cat("\nWEATHER DISTRIBUTION\n")
print(weather_distribution, n = Inf)

cat("\nMONTHLY WEATHER SUMMARY\n")
print(monthly_weather, n = Inf)

cat("\nPRECIPITATION REVIEW CANDIDATES\n")
print(precipitation_candidates, n = Inf)

cat("\nWEATHER ASSOCIATIONS\n")
print(weather_associations, n = Inf)

cat("\nOUTPUT FILES:", length(expected_outputs), "\n")
cat("OUTPUT DIRECTORY:\n")
cat(normalizePath(output_dir, winslash = "/", mustWork = TRUE), "\n")

cat("\nSOURCE DATA MODIFIED: NO\n")
cat("CAUSAL CLAIMS: NONE\n")
cat("RQ05 STATUS: COMPLETED\n")