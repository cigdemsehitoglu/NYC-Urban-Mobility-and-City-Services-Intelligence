# ============================================================
# NYC Urban Mobility & City Services Intelligence
# Gold Data Quality Assessment
# ============================================================

library(dplyr)
library(tibble)

quality_report <- bind_rows(
  lapply(names(gold_data), function(table_name) {

    data <- gold_data[[table_name]]

    tibble(
      table_name = table_name,
      row_count = nrow(data),
      column_count = ncol(data),
      missing_cells = sum(is.na(data)),
      duplicate_rows = sum(duplicated(data)),
      missing_percentage = round(
        sum(is.na(data)) / (nrow(data) * ncol(data)) * 100,
        4
      )
    )
  })
)

print(quality_report, n = Inf)

cat("\nTOTAL ROWS:",
    sum(quality_report$row_count), "\n")

cat("TOTAL MISSING CELLS:",
    sum(quality_report$missing_cells), "\n")

cat("TOTAL DUPLICATE ROWS:",
    sum(quality_report$duplicate_rows), "\n")