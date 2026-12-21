# ============================================================
# NYC Urban Mobility & City Services Intelligence
# Gold Parquet Data Access
# ============================================================

library(arrow)
library(dplyr)

project_root <- normalizePath(
  getwd(),
  winslash = "/",
  mustWork = TRUE
)

gold_path <- file.path(
  project_root,
  "data",
  "gold",
  "nyc_mobility_services_q2_2024"
)

gold_files <- c(
  "dim_date.parquet",
  "dim_zone.parquet",
  "dim_borough.parquet",
  "fact_tlc_daily.parquet",
  "fact_tlc_zone_daily.parquet",
  "fact_311_daily_borough.parquet",
  "fact_weather_daily.parquet"
)

gold_data <- list()

for (file_name in gold_files) {

  file_path <- file.path(gold_path, file_name)

  if (!file.exists(file_path)) {
    stop("Missing Gold dataset: ", file_name)
  }

  object_name <- tools::file_path_sans_ext(file_name)

  gold_data[[object_name]] <- read_parquet(file_path)

  cat(
    "LOADED:",
    object_name,
    "| ROWS:",
    nrow(gold_data[[object_name]]),
    "| COLUMNS:",
    ncol(gold_data[[object_name]]),
    "\n"
  )
}

cat("\nTOTAL DATASETS:", length(gold_data), "\n")