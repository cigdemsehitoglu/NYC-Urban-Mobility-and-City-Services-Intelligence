# ============================================================
# NYC Urban Mobility & City Services Intelligence
# Gold Fare Anomaly - Bronze Reconciliation
# ============================================================

library(dplyr)

# ------------------------------------------------------------
# 1. Validate prerequisites
# ------------------------------------------------------------

bronze_path <- file.path(
  "data",
  "bronze",
  "tlc",
  "tlc_zone_daily.csv"
)

if (!exists("gold_data")) {
  stop("gold_data is not loaded. Run 02_load_gold_parquet.R first.")
}

if (!file.exists(bronze_path)) {
  stop("Bronze TLC source file not found.")
}

# ------------------------------------------------------------
# 2. Load negative Bronze fare records
# ------------------------------------------------------------

bronze_negative <- read.csv(
  bronze_path,
  stringsAsFactors = FALSE
) %>%
  mutate(
    pickup_date = as.Date(substr(pickup_date, 1, 10)),
    pickup_zone_id = as.integer(pickup_zone_id),
    trip_count = as.integer(trip_count),
    avg_fare = as.numeric(avg_fare)
  ) %>%
  filter(!is.na(avg_fare), avg_fare < 0) %>%
  transmute(
    pickup_date,
    pickup_zone_id,
    bronze_trip_count = trip_count,
    bronze_avg_fare = avg_fare
  )

# ------------------------------------------------------------
# 3. Extract negative Gold fare records
# ------------------------------------------------------------

gold_negative <- gold_data$fact_tlc_zone_daily %>%
  mutate(
    pickup_date = as.Date(
      as.character(date_key),
      format = "%Y%m%d"
    ),
    pickup_zone_id = as.integer(zone_id)
  ) %>%
  filter(!is.na(avg_fare), avg_fare < 0) %>%
  transmute(
    pickup_date,
    pickup_zone_id,
    gold_trip_count = trip_count,
    gold_avg_fare = avg_fare
  )

# ------------------------------------------------------------
# 4. Reconcile Bronze and Gold
# ------------------------------------------------------------

fare_reconciliation <- full_join(
  bronze_negative,
  gold_negative,
  by = c("pickup_date", "pickup_zone_id")
) %>%
  mutate(
    count_matches =
      !is.na(bronze_trip_count) &
      !is.na(gold_trip_count) &
      bronze_trip_count == gold_trip_count,

    avg_matches =
      !is.na(bronze_avg_fare) &
      !is.na(gold_avg_fare) &
      abs(bronze_avg_fare - gold_avg_fare) < 0.0000001,

    reconciliation_status = case_when(
      is.na(bronze_trip_count) ~ "MISSING_IN_BRONZE",
      is.na(gold_trip_count) ~ "MISSING_IN_GOLD",
      !count_matches | !avg_matches ~ "MISMATCH",
      TRUE ~ "MATCHED_SOURCE_ANOMALY"
    )
  ) %>%
  arrange(pickup_date, pickup_zone_id)

# ------------------------------------------------------------
# 5. Print reconciliation results
# ------------------------------------------------------------

cat("\nBRONZE-GOLD FARE RECONCILIATION\n")

print(as.data.frame(fare_reconciliation), row.names = FALSE)

cat("\nRECONCILIATION SUMMARY\n")

cat(
  "Bronze negative groups:",
  nrow(bronze_negative),
  "\n"
)

cat(
  "Gold negative groups:",
  nrow(gold_negative),
  "\n"
)

cat(
  "Matched groups:",
  sum(fare_reconciliation$reconciliation_status ==
        "MATCHED_SOURCE_ANOMALY"),
  "\n"
)

cat(
  "Mismatched groups:",
  sum(fare_reconciliation$reconciliation_status ==
        "MISMATCH"),
  "\n"
)

cat(
  "Missing groups:",
  sum(grepl("^MISSING", fare_reconciliation$reconciliation_status)),
  "\n"
)