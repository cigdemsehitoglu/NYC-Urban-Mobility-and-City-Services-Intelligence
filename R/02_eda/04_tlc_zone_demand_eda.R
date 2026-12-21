library(dplyr)
library(tidyr)
library(ggplot2)
library(tibble)

# Load validated Gold datasets
source("R/01_data_access/02_load_gold_parquet.R")

# Prepare dimensions and fact data
date_dim <- gold_data[["dim_date"]] %>%
  transmute(
    date_key = as.integer(date_key),
    calendar_date = as.Date(as.character(calendar_date))
  )

zone_dim <- gold_data[["dim_zone"]] %>%
  mutate(
    zone_id = as.integer(zone_id),
    borough_key = toupper(trimws(as.character(borough_key))),
    geography_type = toupper(trimws(as.character(geography_type)))
  )

zone_fact <- gold_data[["fact_tlc_zone_daily"]] %>%
  transmute(
    date_key = as.integer(date_key),
    zone_id = as.integer(zone_id),
    trip_count = as.numeric(trip_count)
  )

# Validate keys, references and measures
if (anyDuplicated(date_dim$date_key) > 0) {
  stop("Duplicate date keys detected.")
}

if (anyDuplicated(zone_dim$zone_id) > 0) {
  stop("Duplicate zone IDs detected.")
}

if (anyDuplicated(zone_fact[c("date_key", "zone_id")]) > 0) {
  stop("Duplicate date-zone fact records detected.")
}

if (any(!zone_fact$date_key %in% date_dim$date_key)) {
  stop("Unmatched date keys detected.")
}

if (any(!zone_fact$zone_id %in% zone_dim$zone_id)) {
  stop("Unmatched zone IDs detected.")
}

if (anyNA(zone_fact$trip_count) || any(zone_fact$trip_count < 0)) {
  stop("Missing or negative trip counts detected.")
}

if (anyNA(date_dim$calendar_date)) {
  stop("Invalid calendar dates detected.")
}

# Join fact and dimensions
zone_daily <- zone_fact %>%
  left_join(date_dim, by = "date_key") %>%
  left_join(zone_dim, by = "zone_id")

if (nrow(zone_daily) != nrow(zone_fact)) {
  stop("Unexpected row count change after dimension joins.")
}

if (anyNA(zone_daily$zone_name)) {
  stop("Zone dimension mapping contains missing zone names.")
}

# Calculate zone-date coverage
expected_pairs <- nrow(date_dim) * nrow(zone_dim)
observed_pairs <- nrow(zone_fact)
missing_pairs <- expected_pairs - observed_pairs

coverage_summary <- tibble(
  metric = c(
    "CALENDAR_DAYS",
    "ZONE_DIMENSION_ROWS",
    "EXPECTED_ZONE_DATE_PAIRS",
    "OBSERVED_ZONE_DATE_PAIRS",
    "UNOBSERVED_ZONE_DATE_PAIRS",
    "ZONE_DATE_COVERAGE_PCT",
    "ZONES_WITH_OBSERVATIONS",
    "ZONES_WITHOUT_OBSERVATIONS",
    "FACT_TRIP_COUNT_ZERO_ROWS"
  ),
  value = as.character(c(
    nrow(date_dim),
    nrow(zone_dim),
    expected_pairs,
    observed_pairs,
    missing_pairs,
    round(100 * observed_pairs / expected_pairs, 2),
    n_distinct(zone_fact$zone_id),
    nrow(zone_dim) - n_distinct(zone_fact$zone_id),
    sum(zone_fact$trip_count == 0)
  ))
)

# Aggregate observed zone activity
zone_metrics <- zone_daily %>%
  group_by(zone_id) %>%
  summarise(
    total_trips = sum(trip_count),
    active_days = n_distinct(date_key),
    mean_trips_active_day = mean(trip_count),
    median_trips_active_day = median(trip_count),
    max_daily_trips = max(trip_count),
    .groups = "drop"
  )

# Retain all dimension zones, including zones with no fact records
zone_summary <- zone_dim %>%
  left_join(zone_metrics, by = "zone_id") %>%
  mutate(
    total_trips = coalesce(total_trips, 0),
    active_days = coalesce(active_days, 0L),
    mean_trips_calendar_day = total_trips / nrow(date_dim),
    unobserved_days = nrow(date_dim) - active_days
  ) %>%
  arrange(desc(total_trips))

# Classify the five NYC boroughs
borough_keys <- c(
  "BRONX",
  "BROOKLYN",
  "MANHATTAN",
  "QUEENS",
  "STATEN ISLAND"
)

borough_lookup <- zone_dim %>%
  filter(
    geography_type == "NYC_BOROUGH",
    borough_key %in% borough_keys
  ) %>%
  distinct(borough_key) %>%
  mutate(
    borough_name = case_when(
      borough_key == "BRONX" ~ "Bronx",
      borough_key == "BROOKLYN" ~ "Brooklyn",
      borough_key == "MANHATTAN" ~ "Manhattan",
      borough_key == "QUEENS" ~ "Queens",
      borough_key == "STATEN ISLAND" ~ "Staten Island"
    )
  )

if (nrow(borough_lookup) != 5) {
  stop("Expected five NYC boroughs. Review zone geography mapping.")
}

# NYC zone-level analysis excludes non-NYC geography
nyc_zone_daily <- zone_daily %>%
  filter(
    geography_type == "NYC_BOROUGH",
    borough_key %in% borough_keys
  )

if (nrow(nyc_zone_daily) == 0) {
  stop("No NYC zone records available.")
}

# Borough-date aggregation
borough_daily_observed <- nyc_zone_daily %>%
  group_by(date_key, calendar_date, borough_key) %>%
  summarise(
    trip_count = sum(trip_count),
    .groups = "drop"
  )

borough_daily <- crossing(
  date_dim,
  borough_lookup
) %>%
  left_join(
    borough_daily_observed,
    by = c("date_key", "calendar_date", "borough_key")
  ) %>%
  mutate(trip_count = coalesce(trip_count, 0))

borough_summary <- borough_daily %>%
  group_by(borough_key, borough_name) %>%
  summarise(
    total_trips = sum(trip_count),
    mean_daily_trips = mean(trip_count),
    median_daily_trips = median(trip_count),
    max_daily_trips = max(trip_count),
    active_days = sum(trip_count > 0),
    .groups = "drop"
  ) %>%
  arrange(desc(total_trips))

# NYC daily demand and weekday patterns
nyc_daily_observed <- nyc_zone_daily %>%
  group_by(date_key, calendar_date) %>%
  summarise(
    nyc_trip_count = sum(trip_count),
    .groups = "drop"
  )

nyc_daily <- date_dim %>%
  left_join(
    nyc_daily_observed,
    by = c("date_key", "calendar_date")
  ) %>%
  mutate(
    nyc_trip_count = coalesce(nyc_trip_count, 0),
    weekday_number = as.integer(format(calendar_date, "%u"))
  )

weekday_labels <- c(
  "Monday", "Tuesday", "Wednesday", "Thursday",
  "Friday", "Saturday", "Sunday"
)

nyc_daily <- nyc_daily %>%
  mutate(
    weekday = factor(
      weekday_labels[weekday_number],
      levels = weekday_labels
    )
  )

weekday_summary <- nyc_daily %>%
  group_by(weekday) %>%
  summarise(
    mean_daily_trips = mean(nyc_trip_count),
    median_daily_trips = median(nyc_trip_count),
    sd_daily_trips = sd(nyc_trip_count),
    number_of_days = n(),
    .groups = "drop"
  )

# Rank the 15 busiest NYC zones
top15 <- zone_summary %>%
  filter(
    geography_type == "NYC_BOROUGH",
    borough_key %in% borough_keys
  ) %>%
  arrange(desc(total_trips)) %>%
  slice_head(n = 15) %>%
  mutate(
    zone_label = paste(zone_name, borough, sep = " - ")
  )

if (nrow(top15) == 0) {
  stop("Unable to calculate top NYC zones.")
}

# Complete top-zone daily grid for visualization
top15_daily <- crossing(
  date_dim,
  top15 %>% select(zone_id, zone_label)
) %>%
  left_join(
    nyc_zone_daily %>%
      select(date_key, zone_id, trip_count),
    by = c("date_key", "zone_id")
  ) %>%
  mutate(
    trip_count = coalesce(trip_count, 0),
    zone_label = factor(zone_label, levels = top15$zone_label)
  )

# Geography coverage
geography_type_summary <- zone_dim %>%
  count(geography_type, name = "dimension_zones") %>%
  left_join(
    zone_daily %>%
      group_by(geography_type) %>%
      summarise(
        fact_rows = n(),
        total_trips = sum(trip_count),
        .groups = "drop"
      ),
    by = "geography_type"
  ) %>%
  mutate(
    fact_rows = coalesce(fact_rows, 0L),
    total_trips = coalesce(total_trips, 0)
  )

# Create a unique timestamped output directory
run_stamp <- format(Sys.time(), "%Y%m%d_%H%M%S")
output_root <- "reports/eda/tlc_zone_demand"
output_dir <- file.path(output_root, paste0("run_", run_stamp))

if (dir.exists(output_dir)) {
  stop("Output directory already exists. No overwriting.")
}

dir.create(output_dir, recursive = TRUE)

# Export analytical datasets
write.csv(zone_summary,
          file.path(output_dir, "zone_demand_summary.csv"),
          row.names = FALSE)

write.csv(borough_summary,
          file.path(output_dir, "borough_demand_summary.csv"),
          row.names = FALSE)

write.csv(borough_daily,
          file.path(output_dir, "borough_daily_demand.csv"),
          row.names = FALSE)

write.csv(nyc_daily,
          file.path(output_dir, "nyc_daily_demand.csv"),
          row.names = FALSE)

write.csv(weekday_summary,
          file.path(output_dir, "weekday_demand_summary.csv"),
          row.names = FALSE)

write.csv(top15_daily,
          file.path(output_dir, "top15_zone_daily_demand.csv"),
          row.names = FALSE)

write.csv(coverage_summary,
          file.path(output_dir, "zone_date_coverage.csv"),
          row.names = FALSE)

write.csv(geography_type_summary,
          file.path(output_dir, "geography_type_summary.csv"),
          row.names = FALSE)

write.csv(
  zone_summary %>% filter(geography_type != "NYC_BOROUGH"),
  file.path(output_dir, "non_nyc_zone_summary.csv"),
  row.names = FALSE
)

# Chart 1: Top 15 NYC zones by total trips
top15_plot <- top15 %>%
  mutate(
    zone_label = factor(zone_label, levels = rev(zone_label))
  )

p1 <- ggplot(
  top15_plot,
  aes(x = zone_label, y = total_trips)
) +
  geom_col() +
  coord_flip() +
  labs(
    title = "Top 15 NYC Taxi Zones by Total Trips",
    x = NULL,
    y = "Total trips"
  ) +
  theme_minimal()

ggsave(
  file.path(output_dir, "01_top15_zone_demand.png"),
  p1, width = 12, height = 8, dpi = 150
)

# Chart 2: Daily demand heatmap for the top 15 zones
p2 <- ggplot(
  top15_daily,
  aes(x = calendar_date, y = zone_label, fill = trip_count)
) +
  geom_tile() +
  scale_fill_viridis_c() +
  labs(
    title = "Daily Demand Heatmap: Top 15 NYC Zones",
    x = "Date",
    y = "Zone",
    fill = "Trips"
  ) +
  theme_minimal()

ggsave(
  file.path(output_dir, "02_top15_zone_heatmap.png"),
  p2, width = 14, height = 8, dpi = 150
)

# Chart 3: Borough-level daily demand trends
p3 <- ggplot(
  borough_daily,
  aes(x = calendar_date, y = trip_count, color = borough_name)
) +
  geom_line(linewidth = 0.7) +
  labs(
    title = "Daily Taxi Demand by NYC Borough",
    x = "Date",
    y = "Daily trips",
    color = "Borough"
  ) +
  theme_minimal()

ggsave(
  file.path(output_dir, "03_borough_daily_trends.png"),
  p3, width = 13, height = 7, dpi = 150
)

# Chart 4: Average daily demand by weekday
p4 <- ggplot(
  weekday_summary,
  aes(x = weekday, y = mean_daily_trips)
) +
  geom_col() +
  labs(
    title = "Average NYC Taxi Demand by Weekday",
    x = NULL,
    y = "Average daily trips"
  ) +
  theme_minimal()

ggsave(
  file.path(output_dir, "04_weekday_demand.png"),
  p4, width = 11, height = 6, dpi = 150
)

# Chart 5: Total trips by borough
p5 <- ggplot(
  borough_summary,
  aes(
    x = reorder(borough_name, total_trips),
    y = total_trips
  )
) +
  geom_col() +
  coord_flip() +
  labs(
    title = "Total NYC Taxi Trips by Borough",
    x = NULL,
    y = "Total trips"
  ) +
  theme_minimal()

ggsave(
  file.path(output_dir, "05_borough_total_demand.png"),
  p5, width = 11, height = 6, dpi = 150
)

# Analytical notes and assumptions
top_zone <- top15 %>% slice_max(total_trips, n = 1)

report_lines <- c(
  "RQ02 - TLC ZONE-LEVEL DEMAND EDA",
  paste("Run timestamp:", run_stamp),
  paste("Calendar start:", min(date_dim$calendar_date)),
  paste("Calendar end:", max(date_dim$calendar_date)),
  paste("Calendar days:", nrow(date_dim)),
  paste("Zone dimension rows:", nrow(zone_dim)),
  paste("Observed zone-date records:", observed_pairs),
  paste("Expected zone-date combinations:", expected_pairs),
  paste("Unobserved zone-date combinations:", missing_pairs),
  paste("NYC zone fact records:", nrow(nyc_zone_daily)),
  paste("NYC total trips:", sum(nyc_daily$nyc_trip_count)),
  paste("Top NYC zone:", top_zone$zone_name),
  paste("Top NYC zone borough:", top_zone$borough),
  paste("Top NYC zone total trips:", top_zone$total_trips),
  "",
  "METHOD NOTES:",
  "- Zone ranking uses observed trip_count sums.",
  "- Active-day averages use dates with a fact record.",
  "- Calendar-day averages divide total trips by all 91 calendar days.",
  "- Missing zone-date combinations are not assumed to be validated zero records.",
  "- Zero completion in heatmaps and borough daily grids is a visualization assumption for absent fact combinations.",
  "- Borough analysis includes the five NYC boroughs only.",
  "- Non-NYC geography records are reported separately.",
  "- avg_fare and avg_trip_distance are not interpreted in this demand analysis.",
  "- This is descriptive exploratory analysis; no causal claims are made."
)

writeLines(
  report_lines,
  file.path(output_dir, "rq02_analysis_notes.txt")
)

# Final validation
expected_outputs <- c(
  "zone_demand_summary.csv",
  "borough_demand_summary.csv",
  "borough_daily_demand.csv",
  "nyc_daily_demand.csv",
  "weekday_demand_summary.csv",
  "top15_zone_daily_demand.csv",
  "zone_date_coverage.csv",
  "geography_type_summary.csv",
  "non_nyc_zone_summary.csv",
  "01_top15_zone_demand.png",
  "02_top15_zone_heatmap.png",
  "03_borough_daily_trends.png",
  "04_weekday_demand.png",
  "05_borough_total_demand.png",
  "rq02_analysis_notes.txt"
)

missing_outputs <- expected_outputs[
  !file.exists(file.path(output_dir, expected_outputs))
]

if (length(missing_outputs) > 0) {
  stop(
    "Missing expected output files: ",
    paste(missing_outputs, collapse = ", ")
  )
}

cat("\nZONE-DATE COVERAGE\n")
print(coverage_summary, n = Inf)

cat("\nTOP 15 NYC ZONES\n")
print(
  top15 %>%
    select(zone_name, borough, total_trips, active_days,
           mean_trips_active_day, mean_trips_calendar_day),
  n = Inf
)

cat("\nBOROUGH DEMAND SUMMARY\n")
print(borough_summary, n = Inf)

cat("\nWEEKDAY DEMAND SUMMARY\n")
print(weekday_summary, n = Inf)

cat("\nOUTPUT FILES:", length(expected_outputs), "\n")
cat("OUTPUT DIRECTORY:\n")
cat(normalizePath(output_dir, winslash = "/", mustWork = TRUE), "\n")

cat("\nSOURCE DATA MODIFIED: NO\n")
cat("CAUSAL CLAIMS: NONE\n")
cat("RQ02 STATUS: COMPLETED\n")