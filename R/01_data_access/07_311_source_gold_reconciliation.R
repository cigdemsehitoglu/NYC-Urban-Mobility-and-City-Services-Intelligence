library(dplyr)
library(tibble)

# Load Gold datasets
source("R/01_data_access/02_load_gold_parquet.R")

# Preserve original source and read the validated recovered copy
bronze_original_path <- "data/bronze/city_services_311/311_daily_borough.csv"
bronze_path <- "data/interim/city_services_311/311_daily_borough_recovered.csv"

if (!file.exists(bronze_original_path)) {
  stop("Original Bronze source not found: ", bronze_original_path)
}

if (!file.exists(bronze_path)) {
  stop("Recovered Bronze source not found: ", bronze_path)
}

# Verify and document the three contaminated lines in the original file
bronze_original_prefix <- readLines(
  bronze_original_path,
  n = 3,
  warn = FALSE
)

prefix_is_contaminated <-
  length(bronze_original_prefix) == 3 &&
  grepl("Get-ChildItem", bronze_original_prefix[1], fixed = TRUE) &&
  grepl("Where-Object", bronze_original_prefix[2], fixed = TRUE) &&
  grepl("Select-Object FullName", bronze_original_prefix[3], fixed = TRUE) &&
  grepl(
    '"request_date","borough","total_requests","closed_requests"',
    bronze_original_prefix[3],
    fixed = TRUE
  )

if (!prefix_is_contaminated) {
  stop("Original Bronze contamination pattern changed. Review required.")
}

excluded_prefix_lines <- data.frame(
  line_number = 1:3,
  line_content = bronze_original_prefix,
  disposition = rep("REMOVED_IN_RECOVERED_COPY", 3),
  stringsAsFactors = FALSE
)

# Read the clean recovered CSV with its actual header
bronze_raw <- read.csv(
  bronze_path,
  header = TRUE,
  colClasses = "character",
  stringsAsFactors = FALSE,
  check.names = FALSE
)

expected_bronze_columns <- c(
  "request_date",
  "borough",
  "total_requests",
  "closed_requests"
)

if (!identical(names(bronze_raw), expected_bronze_columns)) {
  stop("Recovered Bronze CSV columns do not match the expected schema.")
}

required_columns <- c(
  "request_date",
  "borough",
  "total_requests",
  "closed_requests"
)

missing_columns <- setdiff(required_columns, names(bronze_raw))

if (length(missing_columns) > 0) {
  stop(
    "Missing Bronze columns: ",
    paste(missing_columns, collapse = ", ")
  )
}

# Standardize Bronze keys and measures
bronze_311 <- tibble(
  request_date = bronze_raw$request_date,
  borough = bronze_raw$borough,
  date_key = as.integer(
    format(
      suppressWarnings(
        as.Date(substr(bronze_raw$request_date, 1, 10),
                format = "%Y-%m-%d")
      ),
      "%Y%m%d"
    )
  ),
  borough_key = toupper(trimws(bronze_raw$borough)),
  total_requests_source = suppressWarnings(
    as.integer(bronze_raw$total_requests)
  ),
  closed_requests_source = suppressWarnings(
    as.integer(bronze_raw$closed_requests)
  )
)

source_invalid <- bronze_311 %>%
  filter(
    is.na(date_key) |
      is.na(borough_key) |
      borough_key == "" |
      is.na(total_requests_source) |
      is.na(closed_requests_source)
  )

source_valid <- bronze_311 %>%
  filter(
    !is.na(date_key),
    !is.na(borough_key),
    borough_key != "",
    !is.na(total_requests_source),
    !is.na(closed_requests_source)
  )

# Standardize Gold keys and measures
gold_311 <- gold_data[["fact_311_daily_borough"]] %>%
  transmute(
    date_key = as.integer(date_key),
    borough_key = toupper(trimws(as.character(borough_key))),
    total_requests_gold = as.integer(total_requests),
    closed_requests_gold = as.integer(closed_requests)
  )

gold_invalid <- gold_311 %>%
  filter(
    is.na(date_key) |
      is.na(borough_key) |
      borough_key == "" |
      is.na(total_requests_gold) |
      is.na(closed_requests_gold)
  )

gold_valid <- gold_311 %>%
  filter(
    !is.na(date_key),
    !is.na(borough_key),
    borough_key != "",
    !is.na(total_requests_gold),
    !is.na(closed_requests_gold)
  )

# Detect duplicate date-borough keys
source_key_counts <- source_valid %>%
  count(date_key, borough_key, name = "n")

gold_key_counts <- gold_valid %>%
  count(date_key, borough_key, name = "n")

source_duplicate_keys <- source_key_counts %>%
  filter(n > 1)

gold_duplicate_keys <- gold_key_counts %>%
  filter(n > 1)

# Compare source and Gold key coverage
source_keys <- source_valid %>%
  distinct(date_key, borough_key)

gold_keys <- gold_valid %>%
  distinct(date_key, borough_key)

source_only_keys <- anti_join(
  source_keys,
  gold_keys,
  by = c("date_key", "borough_key")
)

gold_only_keys <- anti_join(
  gold_keys,
  source_keys,
  by = c("date_key", "borough_key")
)

matched_keys <- inner_join(
  source_keys,
  gold_keys,
  by = c("date_key", "borough_key")
)

# Compare measures only for keys unique on both sides
source_unique_records <- source_valid %>%
  semi_join(
    source_key_counts %>% filter(n == 1),
    by = c("date_key", "borough_key")
  )

gold_unique_records <- gold_valid %>%
  semi_join(
    gold_key_counts %>% filter(n == 1),
    by = c("date_key", "borough_key")
  )

measure_comparison <- inner_join(
  source_unique_records,
  gold_unique_records,
  by = c("date_key", "borough_key")
)

measure_mismatches <- measure_comparison %>%
  filter(
    total_requests_source != total_requests_gold |
      closed_requests_source != closed_requests_gold
  )

# Determine validation status
key_set_result <- if (
  nrow(source_only_keys) == 0 &&
    nrow(gold_only_keys) == 0
) {
  "PASS"
} else {
  "REVIEW_REQUIRED"
}

measure_result <- if (
  nrow(measure_mismatches) == 0 &&
    nrow(source_duplicate_keys) == 0 &&
    nrow(gold_duplicate_keys) == 0
) {
  "PASS"
} else {
  "REVIEW_REQUIRED"
}

overall_result <- if (
  nrow(source_invalid) == 0 &&
    nrow(gold_invalid) == 0 &&
    nrow(source_duplicate_keys) == 0 &&
    nrow(gold_duplicate_keys) == 0 &&
    nrow(source_only_keys) == 0 &&
    nrow(gold_only_keys) == 0 &&
    nrow(measure_mismatches) == 0
) {
  "PASS"
} else {
  "REVIEW_REQUIRED"
}

# Build summary
summary_report <- data.frame(
  metric = c(
    "BRONZE_SOURCE_ROWS",
    "BRONZE_PREFIX_LINES_EXCLUDED",
    "BRONZE_VALID_ROWS",
    "BRONZE_INVALID_ROWS",
    "GOLD_ROWS",
    "GOLD_VALID_ROWS",
    "GOLD_INVALID_ROWS",
    "BRONZE_UNIQUE_KEYS",
    "GOLD_UNIQUE_KEYS",
    "BRONZE_DUPLICATE_KEY_GROUPS",
    "GOLD_DUPLICATE_KEY_GROUPS",
    "BRONZE_ONLY_KEYS",
    "GOLD_ONLY_KEYS",
    "MATCHED_UNIQUE_KEYS",
    "MEASURE_MISMATCHES",
    "KEY_SET_RESULT",
    "MEASURE_RESULT",
    "OVERALL_RESULT"
  ),
  value = as.character(c(
    nrow(bronze_raw),
    nrow(excluded_prefix_lines),
    nrow(source_valid),
    nrow(source_invalid),
    nrow(gold_311),
    nrow(gold_valid),
    nrow(gold_invalid),
    nrow(source_keys),
    nrow(gold_keys),
    nrow(source_duplicate_keys),
    nrow(gold_duplicate_keys),
    nrow(source_only_keys),
    nrow(gold_only_keys),
    nrow(matched_keys),
    nrow(measure_mismatches),
    key_set_result,
    measure_result,
    overall_result
  ))
)

# Save timestamped audit outputs without overwriting previous runs
report_root <- "reports/data_quality/311_source_gold_reconciliation"

run_stamp <- format(Sys.time(), "%Y%m%d_%H%M%S")
run_dir <- file.path(report_root, paste0("run_", run_stamp))

if (dir.exists(run_dir)) {
  stop("Report directory already exists. No files were overwritten: ", run_dir)
}

dir.create(run_dir, recursive = TRUE, showWarnings = FALSE)

utils::write.csv(
  summary_report,
  file.path(run_dir, "reconciliation_summary.csv"),
  row.names = FALSE
)

utils::write.csv(
  excluded_prefix_lines,
  file.path(run_dir, "excluded_bronze_prefix_lines.csv"),
  row.names = FALSE
)

utils::write.csv(
  as.data.frame(source_only_keys),
  file.path(run_dir, "bronze_only_keys.csv"),
  row.names = FALSE
)

utils::write.csv(
  as.data.frame(gold_only_keys),
  file.path(run_dir, "gold_only_keys.csv"),
  row.names = FALSE
)

utils::write.csv(
  as.data.frame(measure_mismatches),
  file.path(run_dir, "measure_mismatches.csv"),
  row.names = FALSE
)

utils::write.csv(
  as.data.frame(source_invalid),
  file.path(run_dir, "invalid_bronze_rows.csv"),
  row.names = FALSE
)

utils::write.csv(
  as.data.frame(gold_invalid),
  file.path(run_dir, "invalid_gold_rows.csv"),
  row.names = FALSE
)

utils::write.csv(
  as.data.frame(source_duplicate_keys),
  file.path(run_dir, "bronze_duplicate_keys.csv"),
  row.names = FALSE
)

utils::write.csv(
  as.data.frame(gold_duplicate_keys),
  file.path(run_dir, "gold_duplicate_keys.csv"),
  row.names = FALSE
)

# Print results
cat("\n311 BRONZE-GOLD RECONCILIATION\n")
print(summary_report, row.names = FALSE)

cat("\nBRONZE-ONLY KEYS:\n")
print(as.data.frame(source_only_keys), row.names = FALSE)

cat("\nGOLD-ONLY KEYS:\n")
print(as.data.frame(gold_only_keys), row.names = FALSE)

cat("\nMEASURE MISMATCHES:\n")
print(as.data.frame(measure_mismatches), row.names = FALSE)

cat("\nOUTPUT DIRECTORY:\n")
cat(normalizePath(run_dir, winslash = "/", mustWork = TRUE), "\n")

cat("\nRECONCILIATION STATUS:", overall_result, "\n")