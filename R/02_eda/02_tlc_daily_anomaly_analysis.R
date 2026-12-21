# ============================================================
# NYC Urban Mobility & City Services Intelligence
# RQ01.2 - TLC Daily Demand Anomaly Analysis
# Observation Period: Q2 2024
# ============================================================

library(dplyr)
library(ggplot2)

# ------------------------------------------------------------
# 1. Validate prerequisites
# ------------------------------------------------------------

if (!exists("gold_data")) {
  stop("Gold data is not loaded.")
}

daily <- gold_data$fact_tlc_daily %>%
  left_join(
    gold_data$dim_date %>%
      select(date_key, calendar_date, day_name),
    by = "date_key"
  ) %>%
  mutate(
    calendar_date = as.Date(calendar_date),
    day_name = as.character(day_name)
  ) %>%
  arrange(calendar_date)

if (nrow(daily) != 91 || anyNA(daily$total_trips)) {
  stop("Daily demand dataset failed validation.")
}

# ------------------------------------------------------------
# 2. Global IQR thresholds
# ------------------------------------------------------------

global_q1 <- quantile(daily$total_trips, 0.25)
global_q3 <- quantile(daily$total_trips, 0.75)
global_iqr <- global_q3 - global_q1

global_lower <- as.numeric(global_q1 - 1.5 * global_iqr)
global_upper <- as.numeric(global_q3 + 1.5 * global_iqr)

# ------------------------------------------------------------
# 3. Weekday-specific robust thresholds
# ------------------------------------------------------------

weekday_statistics <- daily %>%
  group_by(day_name) %>%
  summarise(
    weekday_observations = n(),
    weekday_median = median(total_trips),
    weekday_q1 = unname(quantile(total_trips, 0.25)),
    weekday_q3 = unname(quantile(total_trips, 0.75)),
    weekday_mad = mad(total_trips, constant = 1.4826),
    .groups = "drop"
  ) %>%
  mutate(
    weekday_iqr = weekday_q3 - weekday_q1,
    weekday_lower = weekday_q1 - 1.5 * weekday_iqr,
    weekday_upper = weekday_q3 + 1.5 * weekday_iqr
  )

# ------------------------------------------------------------
# 4. Anomaly assessment
# ------------------------------------------------------------

anomaly_assessment <- daily %>%
  left_join(weekday_statistics, by = "day_name") %>%
  mutate(
    global_iqr_flag =
      total_trips < global_lower |
      total_trips > global_upper,

    weekday_iqr_flag =
      total_trips < weekday_lower |
      total_trips > weekday_upper,

    weekday_robust_z = if_else(
      weekday_mad > 0,
      (total_trips - weekday_median) / weekday_mad,
      NA_real_
    ),

    weekday_mad_flag =
      !is.na(weekday_robust_z) &
      abs(weekday_robust_z) > 3.5,

    deviation_from_weekday_median_pct =
      (total_trips / weekday_median - 1) * 100,

    review_required =
      global_iqr_flag |
      weekday_iqr_flag |
      weekday_mad_flag,

    flag_reason = case_when(
      global_iqr_flag & weekday_iqr_flag & weekday_mad_flag ~
        "GLOBAL_IQR_AND_WEEKDAY_IQR_AND_MAD",

      global_iqr_flag & weekday_iqr_flag ~
        "GLOBAL_IQR_AND_WEEKDAY_IQR",

      global_iqr_flag & weekday_mad_flag ~
        "GLOBAL_IQR_AND_WEEKDAY_MAD",

      weekday_iqr_flag & weekday_mad_flag ~
        "WEEKDAY_IQR_AND_MAD",

      global_iqr_flag ~ "GLOBAL_IQR",

      weekday_iqr_flag ~ "WEEKDAY_IQR",

      weekday_mad_flag ~ "WEEKDAY_MAD",

      TRUE ~ "NO_FLAG"
    )
  ) %>%
  arrange(calendar_date)

# ------------------------------------------------------------
# 5. Extract review candidates
# ------------------------------------------------------------

outlier_candidates <- anomaly_assessment %>%
  filter(review_required) %>%
  select(
    calendar_date,
    day_name,
    total_trips,
    weekday_median,
    deviation_from_weekday_median_pct,
    weekday_robust_z,
    global_iqr_flag,
    weekday_iqr_flag,
    weekday_mad_flag,
    flag_reason
  )

# ------------------------------------------------------------
# 6. Method summary
# ------------------------------------------------------------

method_summary <- tibble(
  method = c(
    "Global IQR",
    "Weekday-specific IQR",
    "Weekday robust MAD z-score",
    "Combined review candidates"
  ),

  flagged_days = c(
    sum(anomaly_assessment$global_iqr_flag),
    sum(anomaly_assessment$weekday_iqr_flag),
    sum(anomaly_assessment$weekday_mad_flag),
    nrow(outlier_candidates)
  )
)

# ------------------------------------------------------------
# 7. Create unique output directory
# ------------------------------------------------------------

run_id <- format(Sys.time(), "%Y%m%d_%H%M%S")

output_dir <- file.path(
  "reports",
  "eda",
  "tlc_daily_anomalies",
  paste0("run_", run_id)
)

if (dir.exists(output_dir)) {
  stop("Output directory already exists.")
}

dir.create(output_dir, recursive = TRUE)

# ------------------------------------------------------------
# 8. Export assessment results
# ------------------------------------------------------------

write.csv(
  anomaly_assessment,
  file.path(output_dir, "daily_anomaly_assessment.csv"),
  row.names = FALSE
)

write.csv(
  outlier_candidates,
  file.path(output_dir, "outlier_candidates.csv"),
  row.names = FALSE
)

write.csv(
  method_summary,
  file.path(output_dir, "anomaly_method_summary.csv"),
  row.names = FALSE
)

# ------------------------------------------------------------
# 9. Visualization - Daily demand and global IQR
# ------------------------------------------------------------

p1 <- ggplot(
  anomaly_assessment,
  aes(x = calendar_date, y = total_trips)
) +
  geom_line(color = "#4C78A8", linewidth = 0.7) +
  geom_point(
    data = filter(anomaly_assessment, review_required),
    color = "#D1495B",
    size = 2.5
  ) +
  geom_hline(
    yintercept = global_lower,
    linetype = "dashed",
    color = "#E09F3E"
  ) +
  geom_hline(
    yintercept = global_upper,
    linetype = "dashed",
    color = "#E09F3E"
  ) +
  labs(
    title = "NYC Yellow Taxi - Daily Demand Anomaly Review",
    subtitle = "Red points indicate candidate days flagged by at least one method",
    x = "Date",
    y = "Daily trips"
  ) +
  theme_minimal(base_size = 12)

# ------------------------------------------------------------
# 10. Visualization - Deviation from weekday median
# ------------------------------------------------------------

p2 <- ggplot(
  anomaly_assessment,
  aes(
    x = calendar_date,
    y = deviation_from_weekday_median_pct
  )
) +
  geom_col(
    aes(fill = review_required),
    width = 0.85
  ) +
  geom_hline(
    yintercept = 0,
    linetype = "dashed",
    color = "grey40"
  ) +
  scale_fill_manual(
    values = c(
      "FALSE" = "#7895B2",
      "TRUE" = "#D1495B"
    ),
    labels = c(
      "FALSE" = "Not flagged",
      "TRUE" = "Review candidate"
    )
  ) +
  labs(
    title = "Daily Demand Deviation from Weekday Median",
    subtitle = "Comparison against the same weekday",
    x = "Date",
    y = "Deviation (%)",
    fill = NULL
  ) +
  theme_minimal(base_size = 12) +
  theme(legend.position = "bottom")

# ------------------------------------------------------------
# 11. Save visualizations
# ------------------------------------------------------------

ggsave(
  file.path(output_dir, "01_daily_anomaly_review.png"),
  p1,
  width = 11,
  height = 6,
  dpi = 300,
  bg = "white"
)

ggsave(
  file.path(output_dir, "02_weekday_adjusted_deviation.png"),
  p2,
  width = 11,
  height = 6,
  dpi = 300,
  bg = "white"
)

# ------------------------------------------------------------
# 12. Print results
# ------------------------------------------------------------

cat("\n========================================\n")
cat("RQ01.2 - TLC DAILY ANOMALY ANALYSIS\n")
cat("========================================\n")

cat("\nGLOBAL IQR THRESHOLDS\n")
cat("Lower:", round(global_lower, 2), "\n")
cat("Upper:", round(global_upper, 2), "\n")

cat("\nMETHOD SUMMARY\n")
print(as.data.frame(method_summary), row.names = FALSE)

cat("\nOUTLIER CANDIDATES\n")

if (nrow(outlier_candidates) > 0) {
  print(as.data.frame(outlier_candidates), row.names = FALSE)
} else {
  cat("No candidate days identified.\n")
}

cat("\nTOTAL OBSERVATIONS:", nrow(anomaly_assessment), "\n")
cat("FLAGGED DAYS:", nrow(outlier_candidates), "\n")
cat("SOURCE DATA MODIFIED: NO\n")

cat("\nOUTPUT DIRECTORY\n")
cat(normalizePath(output_dir, winslash = "/"), "\n")

cat("\nANOMALY REVIEW STATUS: COMPLETED\n")
