# ============================================================
# NYC Urban Mobility & City Services Intelligence
# Gold Key Integrity Validation
# ============================================================

library(dplyr)
library(tibble)

key_checks <- tibble(
  check_name = c(
    "dim_date.date_key uniqueness",
    "dim_date.calendar_date uniqueness",
    "dim_zone.zone_id uniqueness",
    "dim_borough.borough_key uniqueness",
    "fact_tlc_daily.date_key reference",
    "fact_tlc_zone_daily.date_key reference",
    "fact_tlc_zone_daily.zone_id reference",
    "fact_311_daily_borough.date_key reference",
    "fact_311_daily_borough.borough_key reference",
    "fact_weather_daily.date_key reference"
  ),
  passed = c(
    !anyDuplicated(gold_data$dim_date$date_key),
    !anyDuplicated(gold_data$dim_date$calendar_date),
    !anyDuplicated(gold_data$dim_zone$zone_id),
    !anyDuplicated(gold_data$dim_borough$borough_key),

    all(gold_data$fact_tlc_daily$date_key %in%
          gold_data$dim_date$date_key),

    all(gold_data$fact_tlc_zone_daily$date_key %in%
          gold_data$dim_date$date_key),

    all(gold_data$fact_tlc_zone_daily$zone_id %in%
          gold_data$dim_zone$zone_id),

    all(gold_data$fact_311_daily_borough$date_key %in%
          gold_data$dim_date$date_key),

    all(gold_data$fact_311_daily_borough$borough_key %in%
          gold_data$dim_borough$borough_key),

    all(gold_data$fact_weather_daily$date_key %in%
          gold_data$dim_date$date_key)
  )
)

print(key_checks, n = Inf)

cat(
  "\nPASSED:",
  sum(key_checks$passed),
  "/",
  nrow(key_checks),
  "\n"
)

if (any(!key_checks$passed)) {
  cat("\nFAILED CHECKS:\n")
  print(filter(key_checks, !passed))
}