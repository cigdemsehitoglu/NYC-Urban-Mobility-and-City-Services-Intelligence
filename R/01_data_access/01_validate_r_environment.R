# ============================================================
# NYC Urban Mobility & City Services Intelligence
# R Environment Validation
# ============================================================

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

warehouse_path <- file.path(
  project_root,
  "dbt",
  "warehouse",
  "nyc_mobility_dbt.duckdb"
)

required_packages <- c(
  "languageserver"
)

cat("PROJECT ROOT:", project_root, "\n")
cat("GOLD DIRECTORY:", dir.exists(gold_path), "\n")
cat("DUCKDB WAREHOUSE:", file.exists(warehouse_path), "\n")

cat("\nPACKAGE VALIDATION\n")

for (pkg in required_packages) {
  cat(
    pkg, ":",
    requireNamespace(pkg, quietly = TRUE),
    "\n"
  )
}
cat("\nGOLD PARQUET FILES\n")

if (dir.exists(gold_path)) {
  print(list.files(
    gold_path,
    pattern = "\\.parquet$",
    full.names = FALSE
  ))
}