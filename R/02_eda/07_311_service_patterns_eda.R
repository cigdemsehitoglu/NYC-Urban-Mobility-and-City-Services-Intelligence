library(dplyr)
library(tidyr)
library(ggplot2)
library(tibble)

source("R/01_data_access/02_load_gold_parquet.R")

# Prepare dimensions and fact data
dates <- gold_data[["dim_date"]] %>%
  transmute(
    date_key = as.integer(date_key),
    calendar_date = as.Date(as.character(calendar_date))
  )

boroughs <- gold_data[["dim_borough"]] %>%
  transmute(
    borough_key = toupper(trimws(borough_key)),
    borough_name = borough_name
  )

requests <- gold_data[["fact_311_daily_borough"]] %>%
  transmute(
    date_key = as.integer(date_key),
    borough_key = toupper(trimws(borough_key)),
    total_requests = as.numeric(total_requests),
    closed_requests = as.numeric(closed_requests)
  )

# Key and measure validation
if (anyDuplicated(requests[c("date_key", "borough_key")]) > 0) {
  stop("Duplicate 311 date-borough keys detected.")
}

if (any(!requests$date_key %in% dates$date_key)) {
  stop("Unmatched 311 date keys detected.")
}

if (any(!requests$borough_key %in% boroughs$borough_key)) {
  stop("Unmatched 311 borough keys detected.")
}

if (
  anyNA(requests$total_requests) ||
  anyNA(requests$closed_requests) ||
  any(requests$total_requests < 0) ||
  any(requests$closed_requests < 0) ||
  any(requests$closed_requests > requests$total_requests)
) {
  stop("Invalid 311 request measures detected.")
}

# Expected versus observed date-borough coverage
expected_pairs <- crossing(
  dates %>% select(date_key),
  boroughs %>% select(borough_key)
)

observed_pairs <- requests %>%
  distinct(date_key, borough_key)

missing_pairs <- anti_join(
  expected_pairs,
  observed_pairs,
  by = c("date_key", "borough_key")
) %>%
  left_join(dates, by = "date_key") %>%
  left_join(boroughs, by = "borough_key") %>%
  mutate(
    coverage_status = "NOT_PRESENT_IN_GOLD_SOURCE_GRAIN"
  )

expected_count <- nrow(expected_pairs)
observed_count <- nrow(observed_pairs)

coverage_summary <- tibble(
  metric = c(
    "CALENDAR_DAYS",
    "BOROUGH_DIMENSION_ROWS",
    "EXPECTED_DATE_BOROUGH_PAIRS",
    "OBSERVED_DATE_BOROUGH_PAIRS",
    "MISSING_DATE_BOROUGH_PAIRS",
    "DATE_BOROUGH_COVERAGE_PCT",
    "UNIQUE_311_FACT_ROWS",
    "DATES_WITH_OBSERVED_REQUESTS"
  ),
  value = as.character(c(
    nrow(dates),
    nrow(boroughs),
    expected_count,
    observed_count,
    nrow(missing_pairs),
    round(100 * observed_count / expected_count, 2),
    nrow(requests),
    n_distinct(requests$date_key)
  ))
)

# Attach dimensions without filling missing borough-date records
borough_daily <- requests %>%
  left_join(dates, by = "date_key") %>%
  left_join(boroughs, by = "borough_key") %>%
  mutate(
    weekday_number = as.integer(format(calendar_date, "%u")),
    weekday = factor(
      c(
        "Monday", "Tuesday", "Wednesday", "Thursday",
        "Friday", "Saturday", "Sunday"
      )[weekday_number],
      levels = c(
        "Monday", "Tuesday", "Wednesday", "Thursday",
        "Friday", "Saturday", "Sunday"
      )
    ),
    month = format(calendar_date, "%Y-%m"),
    unclosed_requests = total_requests - closed_requests,
    closed_share_pct = if_else(
      total_requests > 0,
      100 * closed_requests / total_requests,
      NA_real_
    )
  )

# Borough-level summary using weighted closure share
borough_summary <- borough_daily %>%
  group_by(borough_key, borough_name) %>%
  summarise(
    observed_days = n(),
    total_requests_borough = sum(total_requests),
    total_closed_requests = sum(closed_requests),
    total_unclosed_requests = sum(unclosed_requests),
    mean_daily_requests_observed = mean(total_requests),
    median_daily_requests_observed = median(total_requests),
    weighted_closed_share_pct = if_else(
      sum(total_requests) > 0,
      100 * sum(closed_requests) / sum(total_requests),
      NA_real_
    ),
    .groups = "drop"
  ) %>%
  arrange(desc(total_requests_borough))

# Daily city-wide request volume
daily_summary <- borough_daily %>%
  group_by(date_key, calendar_date) %>%
  summarise(
    total_requests_city = sum(total_requests),
    total_closed_city = sum(closed_requests),
    total_unclosed_city = sum(unclosed_requests),
    city_closed_share_pct = if_else(
      sum(total_requests) > 0,
      100 * sum(closed_requests) / sum(total_requests),
      NA_real_
    ),
    observed_borough_count = n_distinct(borough_key),
    .groups = "drop"
  ) %>%
  arrange(calendar_date)

if (nrow(daily_summary) != nrow(dates)) {
  stop("Expected daily 311 coverage does not match the calendar.")
}

# Monthly request patterns
monthly_summary <- borough_daily %>%
  group_by(month) %>%
  summarise(
    total_requests = sum(total_requests),
    closed_requests = sum(closed_requests),
    unclosed_requests = sum(unclosed_requests),
    observed_borough_days = n(),
    weighted_closed_share_pct =
      100 * sum(closed_requests) / sum(total_requests),
    mean_daily_requests = mean(
      daily_summary$total_requests_city[
        match(
          unique(calendar_date),
          daily_summary$calendar_date
        )
      ],
      na.rm = TRUE
    ),
    .groups = "drop"
  ) %>%
  arrange(month)

# Weekday request volume by borough
weekday_summary <- borough_daily %>%
  group_by(borough_key, borough_name, weekday) %>%
  summarise(
    observed_days = n(),
    mean_daily_requests = mean(total_requests),
    median_daily_requests = median(total_requests),
    mean_closed_share_pct = mean(closed_share_pct, na.rm = TRUE),
    .groups = "drop"
  )

# Overall quality summary
quality_summary <- tibble(
  metric = c(
    "TOTAL_REQUESTS",
    "TOTAL_CLOSED_REQUESTS",
    "TOTAL_UNCLOSED_REQUESTS",
    "OVERALL_WEIGHTED_CLOSED_SHARE_PCT",
    "NEGATIVE_REQUEST_COUNTS",
    "CLOSED_GREATER_THAN_TOTAL_RECORDS",
    "MISSING_REQUEST_MEASURES",
    "MISSING_DATE_BOROUGH_PAIRS"
  ),
  value = as.character(c(
    sum(requests$total_requests),
    sum(requests$closed_requests),
    sum(requests$total_requests - requests$closed_requests),
    100 * sum(requests$closed_requests) /
      sum(requests$total_requests),
    sum(requests$total_requests < 0 | requests$closed_requests < 0),
    sum(requests$closed_requests > requests$total_requests),
    sum(is.na(requests$total_requests) |
          is.na(requests$closed_requests)),
    nrow(missing_pairs)
  ))
)

# Create timestamped output directory
run_stamp <- format(Sys.time(), "%Y%m%d_%H%M%S")
output_dir <- file.path(
  "reports/eda/311_service_patterns",
  paste0("run_", run_stamp)
)

if (dir.exists(output_dir)) {
  stop("Output directory already exists. No overwrite performed.")
}

dir.create(output_dir, recursive = TRUE)

# Export tables
write.csv(
  borough_summary,
  file.path(output_dir, "borough_311_summary.csv"),
  row.names = FALSE
)

write.csv(
  borough_daily,
  file.path(output_dir, "borough_daily_311.csv"),
  row.names = FALSE
)

write.csv(
  daily_summary,
  file.path(output_dir, "city_daily_311_summary.csv"),
  row.names = FALSE
)

write.csv(
  monthly_summary,
  file.path(output_dir, "monthly_311_summary.csv"),
  row.names = FALSE
)

write.csv(
  weekday_summary,
  file.path(output_dir, "weekday_borough_311_summary.csv"),
  row.names = FALSE
)

write.csv(
  missing_pairs,
  file.path(output_dir, "missing_borough_date_pairs.csv"),
  row.names = FALSE
)

write.csv(
  coverage_summary,
  file.path(output_dir, "311_coverage_summary.csv"),
  row.names = FALSE
)

write.csv(
  quality_summary,
  file.path(output_dir, "311_quality_summary.csv"),
  row.names = FALSE
)

# Chart 1: Borough request volume
p1 <- ggplot(
  borough_summary,
  aes(
    x = reorder(borough_name, total_requests_borough),
    y = total_requests_borough
  )
) +
  geom_col() +
  coord_flip() +
  labs(
    title = "NYC 311 Requests by Borough",
    x = NULL,
    y = "Total requests"
  ) +
  theme_minimal()

ggsave(
  file.path(output_dir, "01_borough_request_volume.png"),
  p1, width = 11, height = 7, dpi = 150
)

# Chart 2: Daily city-wide demand
p2 <- ggplot(
  daily_summary,
  aes(x = calendar_date, y = total_requests_city)
) +
  geom_line() +
  labs(
    title = "Daily NYC 311 Request Volume",
    x = "Date",
    y = "Daily requests"
  ) +
  theme_minimal()

ggsave(
  file.path(output_dir, "02_daily_311_volume.png"),
  p2, width = 13, height = 6, dpi = 150
)

# Chart 3: Borough closed-request shares
p3 <- ggplot(
  borough_summary,
  aes(
    x = reorder(borough_name, weighted_closed_share_pct),
    y = weighted_closed_share_pct
  )
) +
  geom_col() +
  coord_flip() +
  labs(
    title = "Weighted Closed-Request Share by Borough",
    x = NULL,
    y = "Closed requests (%)"
  ) +
  theme_minimal()

ggsave(
  file.path(output_dir, "03_borough_closed_share.png"),
  p3, width = 11, height = 7, dpi = 150
)

# Chart 4: Weekday pattern by borough
p4 <- ggplot(
  weekday_summary,
  aes(x = weekday, y = mean_daily_requests, group = borough_name)
) +
  geom_line() +
  geom_point() +
  facet_wrap(~ borough_name, scales = "free_y") +
  labs(
    title = "Average 311 Requests by Weekday and Borough",
    x = NULL,
    y = "Mean daily requests"
  ) +
  theme_minimal() +
  theme(axis.text.x = element_text(angle = 45, hjust = 1))

ggsave(
  file.path(output_dir, "04_weekday_borough_patterns.png"),
  p4, width = 13, height = 9, dpi = 150
)

# Methodology notes
notes <- c(
  "RQ04 - NYC 311 BOROUGH AND SERVICE PATTERNS",
  paste("Run:", run_stamp),
  paste("Calendar days:", nrow(dates)),
  paste("Observed date-borough pairs:", observed_count),
  paste("Missing date-borough pairs:", nrow(missing_pairs)),
  "",
  "METHOD NOTES:",
  "- Unit of analysis is the borough-day record.",
  "- Borough summaries use observed source records.",
  "- The missing 2024-04-03 UNSPECIFIED pair is not converted to zero.",
  "- Daily city-wide totals aggregate the borough records observed on each date.",
  "- Closed-request share is calculated as total closed divided by total requests.",
  "- Borough closure shares are weighted by request volume.",
  "- A closed request in this aggregate is not interpreted as a measure of service quality.",
  "- No causal claims or inferential tests are made.",
  "- Gold source records are not modified."
)

writeLines(
  notes,
  file.path(output_dir, "rq04_311_analysis_notes.txt")
)

# Validate generated files
expected_outputs <- c(
  "borough_311_summary.csv",
  "borough_daily_311.csv",
  "city_daily_311_summary.csv",
  "monthly_311_summary.csv",
  "weekday_borough_311_summary.csv",
  "missing_borough_date_pairs.csv",
  "311_coverage_summary.csv",
  "311_quality_summary.csv",
  "01_borough_request_volume.png",
  "02_daily_311_volume.png",
  "03_borough_closed_share.png",
  "04_weekday_borough_patterns.png",
  "rq04_311_analysis_notes.txt"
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

cat("\n311 COVERAGE\n")
print(coverage_summary, n = Inf)

cat("\n311 QUALITY\n")
print(quality_summary, n = Inf)

cat("\nBOROUGH SUMMARY\n")
print(borough_summary, n = Inf)

cat("\nMONTHLY SUMMARY\n")
print(monthly_summary, n = Inf)

cat("\nOUTPUT FILES:", length(expected_outputs), "\n")
cat("OUTPUT DIRECTORY:\n")
cat(normalizePath(output_dir, winslash = "/", mustWork = TRUE), "\n")

cat("\nSOURCE DATA MODIFIED: NO\n")
cat("MISSING PAIRS IMPUTED: NO\n")
cat("CAUSAL CLAIMS: NONE\n")
cat("RQ04 STATUS: COMPLETED\n")