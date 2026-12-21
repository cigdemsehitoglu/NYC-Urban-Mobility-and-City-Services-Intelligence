# ============================================================
# NYC Urban Mobility & City Services Intelligence
# Gold Measurement Validation
# ============================================================

library(dplyr)
library(tibble)

# ------------------------------------------------------------
# 1. Validate Gold measurement rules
# ------------------------------------------------------------

measurement_checks <- tibble(
  check_name = c(
    "TLC daily trips non-negative",
    "TLC zone trip counts non-negative",
    "TLC average distance non-negative",
    "311 total requests non-negative",
    "311 closed requests non-negative",
    "311 closed requests <= total requests",
    "Weather precipitation non-negative",
    "Weather maximum temperature >= minimum temperature"
  ),

  invalid_rows = c(
    sum(
      gold_data$fact_tlc_daily$total_trips < 0,
      na.rm = TRUE
    ),

    sum(
      gold_data$fact_tlc_zone_daily$trip_count < 0,
      na.rm = TRUE
    ),

    sum(
      gold_data$fact_tlc_daily$avg_trip_distance < 0,
      na.rm = TRUE
    ) +
      sum(
        gold_data$fact_tlc_zone_daily$avg_trip_distance < 0,
        na.rm = TRUE
      ),

    sum(
      gold_data$fact_311_daily_borough$total_requests < 0,
      na.rm = TRUE
    ),

    sum(
      gold_data$fact_311_daily_borough$closed_requests < 0,
      na.rm = TRUE
    ),

    sum(
      gold_data$fact_311_daily_borough$closed_requests >
        gold_data$fact_311_daily_borough$total_requests,
      na.rm = TRUE
    ),

    sum(
      gold_data$fact_weather_daily$precipitation_mm < 0,
      na.rm = TRUE
    ),

    sum(
      gold_data$fact_weather_daily$max_temperature_c <
        gold_data$fact_weather_daily$min_temperature_c,
      na.rm = TRUE
    )
  )
)

measurement_checks <- measurement_checks %>%
  mutate(passed = invalid_rows == 0)

cat("\nGOLD MEASUREMENT VALIDATION\n")

print(
  as.data.frame(measurement_checks),
  row.names = FALSE
)

cat(
  "\nPASSED:",
  sum(measurement_checks$passed),
  "/",
  nrow(measurement_checks),
  "\n"
)

# ------------------------------------------------------------
# 2. Identify negative average fare source anomalies
# ------------------------------------------------------------

negative_fares <- bind_rows(
  gold_data$fact_tlc_daily %>%
    filter(avg_fare < 0) %>%
    transmute(
      source_table = "fact_tlc_daily",
      date_key,
      zone_id = NA_integer_,
      avg_fare
    ),

  gold_data$fact_tlc_zone_daily %>%
    filter(avg_fare < 0) %>%
    transmute(
      source_table = "fact_tlc_zone_daily",
      date_key,
      zone_id,
      avg_fare
    )
) %>%
  mutate(
    anomaly_type = "NEGATIVE_AVERAGE_FARE",
    quality_class = "SOURCE_ANOMALY",
    review_status = "SOURCE_ORIGIN_CONFIRMED_CAUSE_UNRESOLVED"
  ) %>%
  arrange(date_key, zone_id)

cat("\nNEGATIVE AVERAGE FARE SOURCE ANOMALIES\n")

if (nrow(negative_fares) > 0) {

  print(
    as.data.frame(negative_fares),
    row.names = FALSE
  )

} else {

  cat("No negative average fare records found.\n")

}

# ------------------------------------------------------------
# 3. Anomaly summary
# ------------------------------------------------------------

cat("\nFARE ANOMALY SUMMARY\n")

cat(
  "Negative average fare records:",
  nrow(negative_fares),
  "\n"
)

cat(
  "Quality classification: SOURCE_ANOMALY\n"
)

cat(
  "Source origin: CONFIRMED\n"
)

cat(
  "Root cause: UNRESOLVED\n"
)

cat(
  "Source values: PRESERVED\n"
)