library(dplyr)
library(tidyr)
library(ggplot2)
library(tibble)

source("R/01_data_access/02_load_gold_parquet.R")

# Prepare Gold data
dates <- gold_data[["dim_date"]] %>%
  transmute(
    date_key = as.integer(date_key),
    calendar_date = as.Date(as.character(calendar_date)),
    month = format(as.Date(as.character(calendar_date)), "%Y-%m")
  )

zones <- gold_data[["dim_zone"]] %>%
  mutate(
    zone_id = as.integer(zone_id),
    geography_type = toupper(trimws(geography_type))
  )

facts <- gold_data[["fact_tlc_zone_daily"]] %>%
  transmute(
    date_key = as.integer(date_key),
    zone_id = as.integer(zone_id),
    trip_count = as.numeric(trip_count),
    avg_trip_distance = as.numeric(avg_trip_distance),
    avg_fare = as.numeric(avg_fare)
  )

if (anyDuplicated(facts[c("date_key", "zone_id")]) > 0) {
  stop("Duplicate date-zone records detected.")
}

# Preserve source values and classify review conditions
analysis_data <- facts %>%
  left_join(dates, by = "date_key") %>%
  left_join(zones, by = "zone_id")

if (anyNA(analysis_data$zone_name)) {
  stop("Zone dimension mapping failed.")
}

analysis_data <- analysis_data %>%
  mutate(
    fare_status = case_when(
      is.na(avg_fare) ~ "MISSING_AVG_FARE",
      avg_fare < 0 ~ "SOURCE_ANOMALY_NEGATIVE_AVG_FARE",
      avg_fare == 0 ~ "ZERO_AVG_FARE_REVIEW",
      TRUE ~ "NON_NEGATIVE_AVG_FARE"
    ),
    distance_status = case_when(
      is.na(avg_trip_distance) ~ "MISSING_DISTANCE",
      avg_trip_distance < 0 ~ "NEGATIVE_DISTANCE_REVIEW",
      TRUE ~ "NON_NEGATIVE_DISTANCE"
    )
  )

# Separate NYC geography
nyc_data <- analysis_data %>%
  filter(geography_type == "NYC_BOROUGH")

# Negative fare source anomalies: preserved, not removed from source
fare_anomalies <- analysis_data %>%
  filter(!is.na(avg_fare), avg_fare < 0) %>%
  select(
    date_key, calendar_date, zone_id, zone_name,
    borough, borough_key, service_zone, trip_count,
    avg_fare, fare_status
  ) %>%
  arrange(calendar_date, zone_id)

# Validity counts
fare_quality <- analysis_data %>%
  group_by(geography_type, fare_status) %>%
  summarise(
    record_count = n(),
    trip_count = sum(trip_count, na.rm = TRUE),
    .groups = "drop"
  )

distance_quality <- analysis_data %>%
  group_by(geography_type, distance_status) %>%
  summarise(
    record_count = n(),
    .groups = "drop"
  )

# Analysis subsets
fare_valid <- nyc_data %>%
  filter(!is.na(avg_fare), avg_fare >= 0)

distance_valid <- nyc_data %>%
  filter(!is.na(avg_trip_distance), avg_trip_distance >= 0)

# Zone-level descriptive characteristics
zone_characteristics <- nyc_data %>%
  group_by(zone_id, zone_name, borough, service_zone) %>%
  summarise(
    fact_days = n(),
    total_trips = sum(trip_count, na.rm = TRUE),
    median_daily_avg_distance = median(
      avg_trip_distance, na.rm = TRUE
    ),
    median_daily_avg_fare = {
      x <- avg_fare[!is.na(avg_fare) & avg_fare >= 0]
      if (length(x) > 0) median(x) else NA_real_
    },
    negative_fare_days = sum(
      !is.na(avg_fare) & avg_fare < 0
    ),
    .groups = "drop"
  ) %>%
  arrange(desc(total_trips))

# Borough-level characteristics
borough_characteristics <- nyc_data %>%
  group_by(borough_key, borough) %>%
  summarise(
    zone_count = n_distinct(zone_id),
    observed_zone_days = n(),
    total_trips = sum(trip_count, na.rm = TRUE),
    median_zone_day_distance = median(
      avg_trip_distance, na.rm = TRUE
    ),
    median_valid_zone_day_fare = {
      x <- avg_fare[!is.na(avg_fare) & avg_fare >= 0]
      if (length(x) > 0) median(x) else NA_real_
    },
    negative_fare_days = sum(
      !is.na(avg_fare) & avg_fare < 0
    ),
    weighted_mean_zone_day_distance = {
      valid <- !is.na(avg_trip_distance) &
        avg_trip_distance >= 0 &
        !is.na(trip_count) & trip_count > 0
      if (any(valid)) {
        weighted.mean(
          avg_trip_distance[valid],
          trip_count[valid]
        )
      } else {
        NA_real_
      }
    },
    weighted_mean_valid_zone_day_fare = {
      valid <- !is.na(avg_fare) &
        avg_fare >= 0 &
        !is.na(trip_count) & trip_count > 0
      if (any(valid)) {
        weighted.mean(
          avg_fare[valid],
          trip_count[valid]
        )
      } else {
        NA_real_
      }
    },
    .groups = "drop"
  ) %>%
  arrange(desc(total_trips))

# Service-zone comparison
service_zone_characteristics <- nyc_data %>%
  group_by(service_zone) %>%
  summarise(
    zone_count = n_distinct(zone_id),
    observed_zone_days = n(),
    total_trips = sum(trip_count, na.rm = TRUE),
    median_zone_day_distance = median(
      avg_trip_distance, na.rm = TRUE
    ),
    median_valid_zone_day_fare = {
      x <- avg_fare[!is.na(avg_fare) & avg_fare >= 0]
      if (length(x) > 0) median(x) else NA_real_
    },
    negative_fare_days = sum(
      !is.na(avg_fare) & avg_fare < 0
    ),
    .groups = "drop"
  ) %>%
  arrange(desc(total_trips))

# Monthly borough characteristics
monthly_borough <- nyc_data %>%
  group_by(month, borough_key, borough) %>%
  summarise(
    total_trips = sum(trip_count, na.rm = TRUE),
    median_zone_day_distance = median(
      avg_trip_distance, na.rm = TRUE
    ),
    median_valid_zone_day_fare = {
      x <- avg_fare[!is.na(avg_fare) & avg_fare >= 0]
      if (length(x) > 0) median(x) else NA_real_
    },
    negative_fare_days = sum(
      !is.na(avg_fare) & avg_fare < 0
    ),
    .groups = "drop"
  )

# Overall diagnostic metrics
overall_metrics <- tibble(
  metric = c(
    "TOTAL_ZONE_DATE_RECORDS",
    "NYC_ZONE_DATE_RECORDS",
    "NEGATIVE_AVG_FARE_RECORDS",
    "ZERO_AVG_FARE_RECORDS",
    "MISSING_AVG_FARE_RECORDS",
    "MISSING_DISTANCE_RECORDS",
    "NEGATIVE_DISTANCE_RECORDS",
    "VALID_NON_NEGATIVE_FARE_RECORDS",
    "VALID_NON_NEGATIVE_DISTANCE_RECORDS",
    "KNOWN_NEGATIVE_FARE_REFERENCE"
  ),
  value = as.character(c(
    nrow(analysis_data),
    nrow(nyc_data),
    sum(!is.na(analysis_data$avg_fare) &
          analysis_data$avg_fare < 0),
    sum(!is.na(analysis_data$avg_fare) &
          analysis_data$avg_fare == 0),
    sum(is.na(analysis_data$avg_fare)),
    sum(is.na(analysis_data$avg_trip_distance)),
    sum(!is.na(analysis_data$avg_trip_distance) &
          analysis_data$avg_trip_distance < 0),
    nrow(fare_valid),
    nrow(distance_valid),
    17
  ))
)

# Output directory
run_stamp <- format(Sys.time(), "%Y%m%d_%H%M%S")
output_dir <- file.path(
  "reports/eda/tlc_zone_trip_characteristics",
  paste0("run_", run_stamp)
)

if (dir.exists(output_dir)) {
  stop("Output directory already exists.")
}

dir.create(output_dir, recursive = TRUE)

# Export CSV reports
write.csv(
  zone_characteristics,
  file.path(output_dir, "zone_trip_characteristics.csv"),
  row.names = FALSE
)

write.csv(
  borough_characteristics,
  file.path(output_dir, "borough_trip_characteristics.csv"),
  row.names = FALSE
)

write.csv(
  service_zone_characteristics,
  file.path(output_dir, "service_zone_characteristics.csv"),
  row.names = FALSE
)

write.csv(
  monthly_borough,
  file.path(output_dir, "monthly_borough_characteristics.csv"),
  row.names = FALSE
)

write.csv(
  fare_anomalies,
  file.path(output_dir, "negative_avg_fare_source_anomalies.csv"),
  row.names = FALSE
)

write.csv(
  fare_quality,
  file.path(output_dir, "fare_quality_summary.csv"),
  row.names = FALSE
)

write.csv(
  distance_quality,
  file.path(output_dir, "distance_quality_summary.csv"),
  row.names = FALSE
)

write.csv(
  overall_metrics,
  file.path(output_dir, "trip_characteristics_quality_metrics.csv"),
  row.names = FALSE
)

# Chart 1: Zone-day distance distribution
p1 <- ggplot(
  distance_valid,
  aes(x = avg_trip_distance)
) +
  geom_histogram(bins = 50) +
  labs(
    title = "Distribution of Zone-Day Average Trip Distance",
    x = "Average trip distance",
    y = "Zone-day records"
  ) +
  theme_minimal()

ggsave(
  file.path(output_dir, "01_distance_distribution.png"),
  p1, width = 11, height = 6, dpi = 150
)

# Chart 2: Valid non-negative average fare distribution
p2 <- ggplot(
  fare_valid,
  aes(x = avg_fare)
) +
  geom_histogram(bins = 50) +
  labs(
    title = "Distribution of Non-Negative Zone-Day Average Fare",
    x = "Zone-day average fare",
    y = "Zone-day records"
  ) +
  theme_minimal()

ggsave(
  file.path(output_dir, "02_fare_distribution.png"),
  p2, width = 11, height = 6, dpi = 150
)

# Chart 3: Borough-level distance comparison
p3 <- ggplot(
  distance_valid,
  aes(x = reorder(borough, avg_trip_distance),
      y = avg_trip_distance)
) +
  geom_boxplot() +
  coord_flip() +
  labs(
    title = "Zone-Day Average Trip Distance by Borough",
    x = NULL,
    y = "Average trip distance"
  ) +
  theme_minimal()

ggsave(
  file.path(output_dir, "03_distance_by_borough.png"),
  p3, width = 11, height = 7, dpi = 150
)

# Chart 4: Borough-level fare comparison
p4 <- ggplot(
  fare_valid,
  aes(x = reorder(borough, avg_fare), y = avg_fare)
) +
  geom_boxplot() +
  coord_flip() +
  labs(
    title = "Non-Negative Zone-Day Average Fare by Borough",
    x = NULL,
    y = "Zone-day average fare"
  ) +
  theme_minimal()

ggsave(
  file.path(output_dir, "04_fare_by_borough.png"),
  p4, width = 11, height = 7, dpi = 150
)

# Methodology notes
notes <- c(
  "RQ03 - ZONE-LEVEL TRIP CHARACTERISTICS",
  paste("Run:", run_stamp),
  paste("Negative average fare records:", nrow(fare_anomalies)),
  "",
  "METHOD NOTES:",
  "- Unit of analysis is a zone-day aggregated record.",
  "- avg_trip_distance and avg_fare are already aggregated measures.",
  "- Fare records below zero are retained and separately flagged as source anomalies.",
  "- Non-negative fare summaries exclude negative avg_fare records.",
  "- Zero fare records are reported separately and are not automatically treated as errors.",
  "- Borough weighted means use trip_count as weights over zone-day averages.",
  "- Weighted means are diagnostics, not exact trip-level estimates.",
  "- No causal claims or inferential tests are made.",
  "- Source Gold records are not modified."
)

writeLines(
  notes,
  file.path(output_dir, "rq03_trip_characteristics_notes.txt")
)

# Validate expected output files
expected_outputs <- c(
  "zone_trip_characteristics.csv",
  "borough_trip_characteristics.csv",
  "service_zone_characteristics.csv",
  "monthly_borough_characteristics.csv",
  "negative_avg_fare_source_anomalies.csv",
  "fare_quality_summary.csv",
  "distance_quality_summary.csv",
  "trip_characteristics_quality_metrics.csv",
  "01_distance_distribution.png",
  "02_fare_distribution.png",
  "03_distance_by_borough.png",
  "04_fare_by_borough.png",
  "rq03_trip_characteristics_notes.txt"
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

cat("\nOVERALL QUALITY METRICS\n")
print(overall_metrics, n = Inf)

cat("\nBOROUGH TRIP CHARACTERISTICS\n")
print(borough_characteristics, n = Inf)

cat("\nSERVICE ZONE CHARACTERISTICS\n")
print(service_zone_characteristics, n = Inf)

cat("\nNEGATIVE AVG_FARE SOURCE ANOMALIES\n")
cat("COUNT:", nrow(fare_anomalies), "\n")

cat("\nOUTPUT FILES:", length(expected_outputs), "\n")
cat("OUTPUT DIRECTORY:\n")
cat(normalizePath(output_dir, winslash = "/", mustWork = TRUE), "\n")

cat("\nSOURCE DATA MODIFIED: NO\n")
cat("NEGATIVE FARES DELETED: NO\n")
cat("CAUSAL CLAIMS: NONE\n")
cat("RQ03 STATUS: COMPLETED\n")