library(dplyr)
library(tidyr)
library(ggplot2)
library(tibble)

source("R/01_data_access/02_load_gold_parquet.R")

date_dim <- gold_data[["dim_date"]] %>%
  transmute(
    date_key = as.integer(date_key),
    calendar_date = as.Date(as.character(calendar_date)),
    month = format(as.Date(as.character(calendar_date)), "%Y-%m")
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

# NYC borough zones only
nyc_dim <- zone_dim %>%
  filter(geography_type == "NYC_BOROUGH")

nyc_fact <- zone_fact %>%
  inner_join(nyc_dim, by = "zone_id") %>%
  left_join(date_dim, by = "date_key")

if (nrow(nyc_fact) == 0) {
  stop("No NYC zone records found.")
}

if (anyDuplicated(nyc_fact[c("date_key", "zone_id")]) > 0) {
  stop("Duplicate NYC date-zone records detected.")
}

# Zone-level total demand
zone_metrics <- nyc_fact %>%
  group_by(zone_id) %>%
  summarise(
    total_trips = sum(trip_count),
    active_days = n_distinct(date_key),
    mean_trips_active_day = mean(trip_count),
    max_daily_trips = max(trip_count),
    .groups = "drop"
  )

zone_ranked <- nyc_dim %>%
  left_join(zone_metrics, by = "zone_id") %>%
  mutate(
    total_trips = coalesce(total_trips, 0),
    active_days = coalesce(active_days, 0L),
    mean_trips_calendar_day = total_trips / nrow(date_dim)
  ) %>%
  arrange(desc(total_trips)) %>%
  mutate(
    demand_rank = row_number(),
    demand_share_pct = 100 * total_trips / sum(total_trips),
    cumulative_demand_share_pct = cumsum(demand_share_pct)
  )

total_nyc_trips <- sum(zone_ranked$total_trips)

if (total_nyc_trips <= 0) {
  stop("NYC total demand is not positive.")
}

# Top-N concentration
top_n_values <- c(1, 5, 10, 15, 20, 25, 50)

top_n_concentration <- tibble(top_n = top_n_values) %>%
  rowwise() %>%
  mutate(
    zone_count = min(top_n, nrow(zone_ranked)),
    trips = sum(head(zone_ranked$total_trips, top_n)),
    demand_share_pct = 100 * trips / total_nyc_trips
  ) %>%
  ungroup()

# Pareto threshold
pareto_zones <- zone_ranked %>%
  filter(total_trips > 0)

zones_for_80_pct <- which(
  pareto_zones$cumulative_demand_share_pct >= 80
)[1]

# Zone distribution and Gini coefficient
zone_values <- sort(zone_ranked$total_trips)

n_zones <- length(zone_values)

gini_value <- if (sum(zone_values) > 0) {
  sum((2 * seq_along(zone_values) - n_zones - 1) * zone_values) /
    (n_zones * sum(zone_values))
} else {
  NA_real_
}

zone_q1 <- as.numeric(quantile(zone_values, 0.25))
zone_q3 <- as.numeric(quantile(zone_values, 0.75))
zone_iqr <- IQR(zone_values)
zone_upper_fence <- zone_q3 + 1.5 * zone_iqr

zone_distribution <- tibble(
  metric = c(
    "NYC_ZONE_COUNT",
    "TOTAL_NYC_TRIPS",
    "MEAN_TRIPS_PER_ZONE",
    "MEDIAN_TRIPS_PER_ZONE",
    "Q1_TRIPS_PER_ZONE",
    "Q3_TRIPS_PER_ZONE",
    "MAX_TRIPS_PER_ZONE",
    "MIN_TRIPS_PER_ZONE",
    "GINI_COEFFICIENT",
    "HHI",
    "ZONE_IQR_UPPER_FENCE",
    "HIGH_IQR_OUTLIER_ZONE_COUNT",
    "ZONES_NEEDED_FOR_80_PERCENT_DEMAND"
  ),
  value = as.character(c(
    n_zones,
    total_nyc_trips,
    mean(zone_values),
    median(zone_values),
    zone_q1,
    zone_q3,
    max(zone_values),
    min(zone_values),
    gini_value,
    sum((zone_values / total_nyc_trips)^2) * 10000,
    zone_upper_fence,
    sum(zone_values > zone_upper_fence),
    zones_for_80_pct
  ))
)

# Borough-level shares
borough_summary <- zone_ranked %>%
  group_by(borough_key, borough) %>%
  summarise(
    borough_total_trips = sum(.data$total_trips),
    zone_count = n(),
    mean_zone_total_trips = mean(.data$total_trips),
    .groups = "drop"
  ) %>%
  mutate(
    demand_share_pct = 100 * borough_total_trips /
      sum(borough_total_trips)
  ) %>%
  arrange(desc(borough_total_trips))

# Monthly zone demand grid
monthly_observed <- nyc_fact %>%
  group_by(month, zone_id) %>%
  summarise(
    total_trips = sum(trip_count),
    .groups = "drop"
  )

monthly_zone_grid <- crossing(
  month = sort(unique(date_dim$month)),
  nyc_dim %>% select(zone_id, zone_name, borough)
) %>%
  left_join(
    monthly_observed,
    by = c("month", "zone_id")
  ) %>%
  mutate(total_trips = coalesce(total_trips, 0))

# Monthly top 15 zone rankings
monthly_rankings <- monthly_zone_grid %>%
  filter(total_trips > 0) %>%
  group_by(month) %>%
  mutate(
    monthly_rank = min_rank(desc(total_trips))
  ) %>%
  filter(monthly_rank <= 15) %>%
  ungroup() %>%
  arrange(month, monthly_rank)

# Monthly concentration indices
monthly_concentration <- monthly_zone_grid %>%
  group_by(month) %>%
  summarise(
    monthly_total_trips = sum(total_trips),
    active_zones = sum(total_trips > 0),
    top_10_share_pct = {
      x <- sort(total_trips, decreasing = TRUE)
      100 * sum(head(x, 10)) / sum(x)
    },
    hhi = {
      x <- total_trips
      10000 * sum((x / sum(x))^2)
    },
    .groups = "drop"
  )

# Lorenz curve
lorenz_data <- tibble(
  cumulative_zone_share = seq_len(n_zones) / n_zones,
  cumulative_demand_share = cumsum(zone_values) / sum(zone_values)
) %>%
  add_row(
    cumulative_zone_share = 0,
    cumulative_demand_share = 0,
    .before = 1
  )

# Full geographic reconciliation
geography_reconciliation <- zone_fact %>%
  inner_join(
    zone_dim %>% select(zone_id, geography_type),
    by = "zone_id"
  ) %>%
  group_by(geography_type) %>%
  summarise(
    fact_rows = n(),
    total_trips = sum(trip_count),
    .groups = "drop"
  )

# Create output directory
run_stamp <- format(Sys.time(), "%Y%m%d_%H%M%S")
output_dir <- file.path(
  "reports/eda/tlc_zone_concentration",
  paste0("run_", run_stamp)
)

if (dir.exists(output_dir)) {
  stop("Output directory already exists.")
}

dir.create(output_dir, recursive = TRUE)

# CSV outputs
write.csv(zone_ranked,
          file.path(output_dir, "nyc_zone_demand_ranking.csv"),
          row.names = FALSE)

write.csv(top_n_concentration,
          file.path(output_dir, "top_n_demand_concentration.csv"),
          row.names = FALSE)

write.csv(zone_distribution,
          file.path(output_dir, "zone_demand_distribution.csv"),
          row.names = FALSE)

write.csv(borough_summary,
          file.path(output_dir, "borough_demand_shares.csv"),
          row.names = FALSE)

write.csv(monthly_rankings,
          file.path(output_dir, "monthly_top15_zone_rankings.csv"),
          row.names = FALSE)

write.csv(monthly_concentration,
          file.path(output_dir, "monthly_concentration_trends.csv"),
          row.names = FALSE)

write.csv(geography_reconciliation,
          file.path(output_dir, "geography_demand_reconciliation.csv"),
          row.names = FALSE)

write.csv(lorenz_data,
          file.path(output_dir, "zone_lorenz_curve.csv"),
          row.names = FALSE)

# Chart 1: Lorenz curve
p1 <- ggplot(
  lorenz_data,
  aes(x = cumulative_zone_share, y = cumulative_demand_share)
) +
  geom_line(linewidth = 1) +
  geom_abline(
    intercept = 0,
    slope = 1,
    linetype = "dashed"
  ) +
  labs(
    title = "NYC Taxi Zone Demand Concentration",
    x = "Cumulative share of zones",
    y = "Cumulative share of trips"
  ) +
  theme_minimal()

ggsave(
  file.path(output_dir, "01_zone_lorenz_curve.png"),
  p1, width = 8, height = 7, dpi = 150
)

# Chart 2: Top 20 zone shares
top20 <- zone_ranked %>%
  slice_head(n = 20) %>%
  mutate(
    zone_label = paste(zone_name, borough, sep = " - "),
    zone_label = factor(zone_label, levels = rev(zone_label))
  )

p2 <- ggplot(
  top20,
  aes(x = zone_label, y = demand_share_pct)
) +
  geom_col() +
  coord_flip() +
  labs(
    title = "Top 20 NYC Zones: Share of Total Taxi Demand",
    x = NULL,
    y = "Demand share (%)"
  ) +
  theme_minimal()

ggsave(
  file.path(output_dir, "02_top20_zone_shares.png"),
  p2, width = 12, height = 8, dpi = 150
)

# Chart 3: Monthly top 15 ranking
p3 <- ggplot(
  monthly_rankings,
  aes(
    x = month,
    y = monthly_rank,
    group = zone_id,
    color = zone_name
  )
) +
  geom_line(alpha = 0.7) +
  geom_point() +
  scale_y_reverse(breaks = 1:15) +
  labs(
    title = "Monthly Ranking Stability: Top 15 NYC Zones",
    x = "Month",
    y = "Demand rank",
    color = "Zone"
  ) +
  theme_minimal() +
  theme(legend.position = "none")

ggsave(
  file.path(output_dir, "03_monthly_zone_rankings.png"),
  p3, width = 11, height = 7, dpi = 150
)

# Notes
notes <- c(
  "RQ02 - ZONE DEMAND CONCENTRATION",
  paste("Run:", run_stamp),
  paste("NYC zones:", n_zones),
  paste("Total NYC trips:", total_nyc_trips),
  paste("Gini coefficient:", round(gini_value, 4)),
  paste("HHI:", round(sum((zone_values / total_nyc_trips)^2) * 10000, 2)),
  paste("Zones accounting for 80% of trips:", zones_for_80_pct),
  "",
  "METHOD NOTES:",
  "- Only zones classified as NYC_BOROUGH are included in NYC concentration metrics.",
  "- Zone rankings use observed fact trip counts.",
  "- Missing zone-date combinations are not imputed as zero observations.",
  "- Monthly grid zeroes are used only for calculating descriptive monthly shares and rankings.",
  "- IQR flags are descriptive high-demand review candidates, not data errors.",
  "- Gini and HHI describe concentration, not causal mechanisms.",
  "- EWR, outside NYC and UNKNOWN records are kept separate.",
  "- No inferential tests or causal claims were performed."
)

writeLines(notes, file.path(output_dir, "rq02_concentration_notes.txt"))

expected_outputs <- c(
  "nyc_zone_demand_ranking.csv",
  "top_n_demand_concentration.csv",
  "zone_demand_distribution.csv",
  "borough_demand_shares.csv",
  "monthly_top15_zone_rankings.csv",
  "monthly_concentration_trends.csv",
  "geography_demand_reconciliation.csv",
  "zone_lorenz_curve.csv",
  "01_zone_lorenz_curve.png",
  "02_top20_zone_shares.png",
  "03_monthly_zone_rankings.png",
  "rq02_concentration_notes.txt"
)

missing_outputs <- expected_outputs[
  !file.exists(file.path(output_dir, expected_outputs))
]

if (length(missing_outputs) > 0) {
  stop("Missing outputs: ", paste(missing_outputs, collapse = ", "))
}

cat("\nTOP-N CONCENTRATION\n")
print(top_n_concentration, n = Inf)

cat("\nZONE DISTRIBUTION\n")
print(zone_distribution, n = Inf)

cat("\nBOROUGH DEMAND SHARES\n")
print(borough_summary, n = Inf)

cat("\nMONTHLY CONCENTRATION\n")
print(monthly_concentration, n = Inf)

cat("\nGEOGRAPHIC RECONCILIATION\n")
print(geography_reconciliation, n = Inf)

cat("\nOUTPUT FILES:", length(expected_outputs), "\n")
cat("OUTPUT DIRECTORY:\n")
cat(normalizePath(output_dir, winslash = "/", mustWork = TRUE), "\n")
cat("\nSOURCE DATA MODIFIED: NO\n")
cat("CAUSAL CLAIMS: NONE\n")
cat("RQ02 CONCENTRATION STATUS: COMPLETED\n")