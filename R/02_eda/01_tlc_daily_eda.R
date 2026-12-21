# ============================================================
# NYC Urban Mobility & City Services Intelligence
# RQ01 - TLC Daily Demand Exploratory Data Analysis
# Observation Period: Q2 2024
# ============================================================

library(dplyr)
library(ggplot2)

# ------------------------------------------------------------
# 1. Prerequisites
# ------------------------------------------------------------

if (!exists("gold_data")) {
  stop("Gold data is not loaded. Run 02_load_gold_parquet.R first.")
}

required_tables <- c("dim_date", "fact_tlc_daily")

if (!all(required_tables %in% names(gold_data))) {
  stop("Required Gold tables are missing.")
}

required_date_columns <- c(
  "date_key", "calendar_date", "month",
  "month_name", "day_name", "is_weekend"
)

required_fact_columns <- c(
  "date_key", "total_trips",
  "avg_trip_distance", "avg_fare"
)

if (!all(required_date_columns %in% names(gold_data$dim_date))) {
  stop("Required date dimension columns are missing.")
}

if (!all(required_fact_columns %in% names(gold_data$fact_tlc_daily))) {
  stop("Required TLC fact columns are missing.")
}

# ------------------------------------------------------------
# 2. Prepare analytical dataset
# ------------------------------------------------------------

date_dimension <- gold_data$dim_date %>%
  select(all_of(required_date_columns)) %>%
  mutate(calendar_date = as.Date(calendar_date))

daily_tlc_eda <- gold_data$fact_tlc_daily %>%
  left_join(date_dimension, by = "date_key") %>%
  arrange(calendar_date)

# ------------------------------------------------------------
# 3. Data coverage and grain validation
# ------------------------------------------------------------

expected_dates <- seq(
  as.Date("2024-04-01"),
  as.Date("2024-06-30"),
  by = "day"
)

if (nrow(daily_tlc_eda) != 91) {
  stop("Expected 91 daily records.")
}

if (anyDuplicated(daily_tlc_eda$date_key) > 0) {
  stop("Duplicate date keys detected.")
}

if (anyNA(daily_tlc_eda$calendar_date)) {
  stop("Date dimension join produced missing dates.")
}

if (length(setdiff(expected_dates, daily_tlc_eda$calendar_date)) > 0) {
  stop("Missing calendar dates detected.")
}

if (anyNA(daily_tlc_eda$total_trips)) {
  stop("Missing daily trip counts detected.")
}

if (any(daily_tlc_eda$total_trips < 0)) {
  stop("Negative daily trip counts detected.")
}

# ------------------------------------------------------------
# 4. Feature engineering
# ------------------------------------------------------------

weekday_order <- c(
  "Monday", "Tuesday", "Wednesday", "Thursday",
  "Friday", "Saturday", "Sunday"
)

daily_tlc_eda <- daily_tlc_eda %>%
  mutate(
    day_name = factor(day_name, levels = weekday_order),
    day_type = factor(
      if_else(is_weekend, "Weekend", "Weekday"),
      levels = c("Weekday", "Weekend")
    )
  ) %>%
  arrange(calendar_date)

if (anyNA(daily_tlc_eda$day_name)) {
  stop("Unexpected weekday labels detected.")
}

daily_tlc_eda <- daily_tlc_eda %>%
  mutate(
    moving_avg_7d = as.numeric(
      stats::filter(
        total_trips,
        filter = rep(1 / 7, 7),
        sides = 2
      )
    )
  )

# ------------------------------------------------------------
# 5. Overall demand summary
# ------------------------------------------------------------

daily_summary <- daily_tlc_eda %>%
  summarise(
    observation_days = n(),
    total_trips_q2 = sum(total_trips),
    mean_daily_trips = mean(total_trips),
    median_daily_trips = median(total_trips),
    sd_daily_trips = sd(total_trips),
    min_daily_trips = min(total_trips),
    q1_daily_trips = unname(quantile(total_trips, 0.25)),
    q3_daily_trips = unname(quantile(total_trips, 0.75)),
    max_daily_trips = max(total_trips),
    cv_daily_trips_pct = sd(total_trips) / mean(total_trips) * 100
  )

# ------------------------------------------------------------
# 6. Monthly summary
# ------------------------------------------------------------

monthly_summary <- daily_tlc_eda %>%
  group_by(month, month_name) %>%
  summarise(
    observed_days = n(),
    total_trips_month = sum(total_trips),
    mean_daily_trips = mean(total_trips),
    median_daily_trips = median(total_trips),
    sd_daily_trips = sd(total_trips),
    min_daily_trips = min(total_trips),
    max_daily_trips = max(total_trips),
    .groups = "drop"
  ) %>%
  arrange(month)

# ------------------------------------------------------------
# 7. Day-of-week summary
# ------------------------------------------------------------

weekday_summary <- daily_tlc_eda %>%
  group_by(day_name, .drop = FALSE) %>%
  summarise(
    observed_days = n(),
    total_trips_by_weekday = sum(total_trips),
    mean_daily_trips = mean(total_trips),
    median_daily_trips = median(total_trips),
    sd_daily_trips = sd(total_trips),
    .groups = "drop"
  )

# ------------------------------------------------------------
# 8. Weekday versus weekend
# ------------------------------------------------------------

weekday_weekend_summary <- daily_tlc_eda %>%
  group_by(day_type) %>%
  summarise(
    observed_days = n(),
    total_trips_by_day_type = sum(total_trips),
    mean_daily_trips = mean(total_trips),
    median_daily_trips = median(total_trips),
    sd_daily_trips = sd(total_trips),
    .groups = "drop"
  )

weekday_mean <- weekday_weekend_summary %>%
  filter(day_type == "Weekday") %>%
  pull(mean_daily_trips)

weekend_mean <- weekday_weekend_summary %>%
  filter(day_type == "Weekend") %>%
  pull(mean_daily_trips)

weekend_comparison_pct <- (weekend_mean / weekday_mean - 1) * 100

# ------------------------------------------------------------
# 9. Create unique output directory
# ------------------------------------------------------------

run_id <- format(Sys.time(), "%Y%m%d_%H%M%S")

output_dir <- file.path(
  "reports", "eda", "tlc_daily",
  paste0("run_", run_id)
)

if (dir.exists(output_dir)) {
  stop("Output directory already exists. No overwrite performed.")
}

dir.create(output_dir, recursive = TRUE)

# ------------------------------------------------------------
# 10. Export analytical tables
# ------------------------------------------------------------

write.csv(
  daily_tlc_eda,
  file.path(output_dir, "daily_tlc_eda.csv"),
  row.names = FALSE
)

write.csv(
  daily_summary,
  file.path(output_dir, "overall_daily_summary.csv"),
  row.names = FALSE
)

write.csv(
  monthly_summary,
  file.path(output_dir, "monthly_demand_summary.csv"),
  row.names = FALSE
)

write.csv(
  weekday_summary,
  file.path(output_dir, "day_of_week_summary.csv"),
  row.names = FALSE
)

write.csv(
  weekday_weekend_summary,
  file.path(output_dir, "weekday_weekend_summary.csv"),
  row.names = FALSE
)

# ------------------------------------------------------------
# 11. Daily demand trend
# ------------------------------------------------------------

p1 <- ggplot(daily_tlc_eda, aes(x = calendar_date)) +
  geom_line(aes(y = total_trips, color = "Daily trips"), linewidth = 0.6) +
  geom_line(
    aes(y = moving_avg_7d, color = "7-day moving average"),
    linewidth = 1.1,
    na.rm = TRUE
  ) +
  scale_color_manual(
    values = c(
      "Daily trips" = "#7895B2",
      "7-day moving average" = "#D1495B"
    )
  ) +
  labs(
    title = "NYC Yellow Taxi - Daily Demand",
    subtitle = "Q2 2024 | Daily trips and centered 7-day moving average",
    x = "Pickup date",
    y = "Number of trips",
    color = NULL
  ) +
  theme_minimal(base_size = 12) +
  theme(legend.position = "bottom")

# ------------------------------------------------------------
# 12. Demand distribution
# ------------------------------------------------------------

p2 <- ggplot(daily_tlc_eda, aes(x = total_trips)) +
  geom_histogram(bins = 18, fill = "#4C78A8", color = "white") +
  geom_vline(
    xintercept = mean(daily_tlc_eda$total_trips),
    color = "#D1495B",
    linetype = "dashed",
    linewidth = 1
  ) +
  labs(
    title = "Daily Taxi Demand Distribution",
    subtitle = "Q2 2024",
    x = "Daily number of trips",
    y = "Number of days"
  ) +
  theme_minimal(base_size = 12)

# ------------------------------------------------------------
# 13. Demand by weekday
# ------------------------------------------------------------

p3 <- ggplot(daily_tlc_eda, aes(x = day_name, y = total_trips)) +
  geom_boxplot(
    fill = "#72A0C1",
    alpha = 0.8,
    outlier.color = "#D1495B"
  ) +
  labs(
    title = "Daily Taxi Demand by Day of Week",
    subtitle = "Q2 2024",
    x = "Day of week",
    y = "Daily trips"
  ) +
  theme_minimal(base_size = 12) +
  theme(axis.text.x = element_text(angle = 30, hjust = 1))

# ------------------------------------------------------------
# 14. Weekday versus weekend visualization
# ------------------------------------------------------------

p4 <- ggplot(
  daily_tlc_eda,
  aes(x = day_type, y = total_trips, fill = day_type)
) +
  geom_boxplot(width = 0.55, show.legend = FALSE) +
  scale_fill_manual(
    values = c("Weekday" = "#4C78A8", "Weekend" = "#F2A541")
  ) +
  labs(
    title = "Weekday versus Weekend Taxi Demand",
    subtitle = "Descriptive comparison - Q2 2024",
    x = NULL,
    y = "Daily trips"
  ) +
  theme_minimal(base_size = 12)

# ------------------------------------------------------------
# 15. Monthly average demand visualization
# ------------------------------------------------------------

p5 <- ggplot(
  monthly_summary,
  aes(
    x = factor(month_name, levels = c("April", "May", "June")),
    y = mean_daily_trips
  )
) +
  geom_col(fill = "#4C78A8", width = 0.65) +
  labs(
    title = "Average Daily Taxi Demand by Month",
    subtitle = "Daily averages account for unequal month lengths",
    x = "Month",
    y = "Mean daily trips"
  ) +
  theme_minimal(base_size = 12)

# ------------------------------------------------------------
# 16. Save plots
# ------------------------------------------------------------

ggsave(
  file.path(output_dir, "01_daily_demand_trend.png"),
  p1, width = 11, height = 6, dpi = 300, bg = "white"
)

ggsave(
  file.path(output_dir, "02_demand_distribution.png"),
  p2, width = 9, height = 6, dpi = 300, bg = "white"
)

ggsave(
  file.path(output_dir, "03_demand_by_day_of_week.png"),
  p3, width = 10, height = 6, dpi = 300, bg = "white"
)

ggsave(
  file.path(output_dir, "04_weekday_weekend_comparison.png"),
  p4, width = 8, height = 6, dpi = 300, bg = "white"
)

ggsave(
  file.path(output_dir, "05_monthly_average_demand.png"),
  p5, width = 9, height = 6, dpi = 300, bg = "white"
)

# ------------------------------------------------------------
# 17. Print analytical results
# ------------------------------------------------------------

cat("\n========================================\n")
cat("RQ01 - TLC DAILY DEMAND EDA\n")
cat("========================================\n")

cat("\nDATA COVERAGE\n")
cat("Start date:", as.character(min(daily_tlc_eda$calendar_date)), "\n")
cat("End date:", as.character(max(daily_tlc_eda$calendar_date)), "\n")
cat("Observed days:", nrow(daily_tlc_eda), "\n")

cat("\nOVERALL DAILY SUMMARY\n")
print(as.data.frame(daily_summary), row.names = FALSE)

cat("\nMONTHLY DEMAND SUMMARY\n")
print(as.data.frame(monthly_summary), row.names = FALSE)

cat("\nDAY-OF-WEEK SUMMARY\n")
print(as.data.frame(weekday_summary), row.names = FALSE)

cat("\nWEEKDAY-WEEKEND SUMMARY\n")
print(as.data.frame(weekday_weekend_summary), row.names = FALSE)

cat(
  "\nWeekend mean versus weekday mean (%):",
  round(weekend_comparison_pct, 2),
  "\n"
)

cat("\nOUTPUT DIRECTORY\n")
cat(normalizePath(output_dir, winslash = "/"), "\n")

cat("\nEDA STATUS: COMPLETED\n")
