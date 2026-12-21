library(dplyr)
library(tidyr)
library(tibble)

source("R/01_data_access/02_load_gold_parquet.R")

# ---------------------------------------------------------
# 1. Prepare daily analytical dataset
# ---------------------------------------------------------

dates <- gold_data[["dim_date"]] %>%
  transmute(
    date_key = as.integer(date_key),
    calendar_date = as.Date(as.character(calendar_date))
  ) %>%
  arrange(calendar_date) %>%
  mutate(
    month = factor(format(calendar_date, "%Y-%m")),
    weekday_number = as.integer(format(calendar_date, "%u")),
    weekday = factor(
      c("Monday", "Tuesday", "Wednesday", "Thursday",
        "Friday", "Saturday", "Sunday")[weekday_number],
      levels = c("Monday", "Tuesday", "Wednesday",
                 "Thursday", "Friday", "Saturday", "Sunday")
    ),
    day_type = if_else(weekday_number <= 5, "Weekday", "Weekend"),
    week_id = floor(
      as.numeric(calendar_date - min(calendar_date)) / 7
    ) + 1
  )

tlc <- gold_data[["fact_tlc_daily"]] %>%
  transmute(
    date_key = as.integer(date_key),
    total_trips = as.numeric(total_trips)
  )

weather <- gold_data[["fact_weather_daily"]] %>%
  transmute(
    date_key = as.integer(date_key),
    precipitation_mm = as.numeric(precipitation_mm),
    max_temperature_c = as.numeric(max_temperature_c),
    min_temperature_c = as.numeric(min_temperature_c)
  )

requests <- gold_data[["fact_311_daily_borough"]] %>%
  transmute(
    date_key = as.integer(date_key),
    borough_key = toupper(trimws(borough_key)),
    total_requests = as.numeric(total_requests),
    closed_requests = as.numeric(closed_requests)
  )

borough_dim <- gold_data[["dim_borough"]] %>%
  transmute(
    borough_key = toupper(trimws(borough_key)),
    borough_name
  )

requests <- requests %>%
  left_join(dates, by = "date_key")

requests_daily <- requests %>%
  group_by(date_key) %>%
  summarise(
    total_311_requests = sum(total_requests),
    observed_311_borough_count = n_distinct(borough_key),
    .groups = "drop"
  )

daily <- dates %>%
  left_join(tlc, by = "date_key") %>%
  left_join(weather, by = "date_key") %>%
  left_join(requests_daily, by = "date_key") %>%
  mutate(
    wet_day = as.integer(precipitation_mm > 0),
    requests_per_1000 = total_311_requests / 1000
  ) %>%
  arrange(calendar_date)

if (nrow(daily) != 91 ||
    anyNA(daily$total_trips) ||
    anyNA(daily$precipitation_mm) ||
    anyNA(daily$total_311_requests)) {
  stop("Daily analysis dataset validation failed.")
}

# ---------------------------------------------------------
# 2. H1: Weekday versus weekend demand
# Paired weekly comparison (13 complete weeks)
# ---------------------------------------------------------

weekly_paired <- daily %>%
  group_by(week_id) %>%
  summarise(
    weekday_days = sum(weekday_number <= 5),
    weekend_days = sum(weekday_number >= 6),
    weekday_mean_trips = mean(total_trips[weekday_number <= 5]),
    weekend_mean_trips = mean(total_trips[weekday_number >= 6]),
    weekday_minus_weekend =
      weekday_mean_trips - weekend_mean_trips,
    .groups = "drop"
  )

if (
  nrow(weekly_paired) != 13 ||
  any(weekly_paired$weekday_days != 5) ||
  any(weekly_paired$weekend_days != 2)
) {
  stop("Expected 13 complete Monday-Sunday weeks.")
}

h1_difference <- weekly_paired$weekday_minus_weekend

h1_shapiro <- shapiro.test(h1_difference)

h1_ttest <- t.test(
  weekly_paired$weekday_mean_trips,
  weekly_paired$weekend_mean_trips,
  paired = TRUE,
  alternative = "two.sided"
)

h1_wilcox <- wilcox.test(
  weekly_paired$weekday_mean_trips,
  weekly_paired$weekend_mean_trips,
  paired = TRUE,
  alternative = "two.sided",
  exact = FALSE
)

h1_primary_method <- if (h1_shapiro$p.value >= 0.05) {
  "Paired t-test"
} else {
  "Paired Wilcoxon signed-rank"
}

h1_primary_p <- if (h1_primary_method == "Paired t-test") {
  h1_ttest$p.value
} else {
  h1_wilcox$p.value
}

h1_effect <- if (h1_primary_method == "Paired t-test") {
  mean(h1_difference)
} else {
  median(h1_difference)
}

h1_sensitivity <- tibble(
  test = c(
    "Paired t-test",
    "Paired Wilcoxon signed-rank"
  ),
  estimate_mean_weekly_difference = mean(h1_difference),
  median_weekly_difference = median(h1_difference),
  p_value = c(
    h1_ttest$p.value,
    h1_wilcox$p.value
  ),
  observations = 13
)

# ---------------------------------------------------------
# 3. HAC covariance estimator
# Newey-West Bartlett kernel, maximum lag = 7
# ---------------------------------------------------------

hac_coefficient <- function(model, coefficient_name, lag = 7) {

  X <- model.matrix(model)
  residual_vector <- as.numeric(residuals(model))

  n <- nrow(X)
  k <- ncol(X)

  if (n <= lag + k) {
    stop("Insufficient observations for the selected HAC lag.")
  }

  if (!(coefficient_name %in% colnames(X))) {
    stop("Coefficient not found: ", coefficient_name)
  }

  score_matrix <- X * residual_vector

  meat <- crossprod(score_matrix)

  for (ell in seq_len(lag)) {

    gamma <- crossprod(
      score_matrix[(ell + 1):n, , drop = FALSE],
      score_matrix[1:(n - ell), , drop = FALSE]
    )

    weight <- 1 - ell / (lag + 1)

    meat <- meat + weight * (gamma + t(gamma))
  }

  bread <- solve(crossprod(X))

  covariance_matrix <- (n / (n - k)) *
    bread %*% meat %*% bread

  coefficient_index <- match(
    coefficient_name,
    colnames(X)
  )

  estimate <- coef(model)[coefficient_name]
  standard_error <- sqrt(
    covariance_matrix[coefficient_index, coefficient_index]
  )

  t_statistic <- estimate / standard_error
  degrees_freedom <- n - k

  p_value <- 2 * pt(
    abs(t_statistic),
    df = degrees_freedom,
    lower.tail = FALSE
  )

  tibble(
    estimate = as.numeric(estimate),
    hac_standard_error = standard_error,
    t_statistic = t_statistic,
    degrees_freedom = degrees_freedom,
    p_value = p_value,
    observations = n,
    hac_max_lag = lag
  )
}

# ---------------------------------------------------------
# 4. H2: Wet-day association with demand
# Controls: weekday, month and maximum temperature
# ---------------------------------------------------------

model_wet <- lm(
  total_trips ~ wet_day + weekday + month + max_temperature_c,
  data = daily
)

h2_result <- hac_coefficient(
  model_wet,
  coefficient_name = "wet_day",
  lag = 7
) %>%
  mutate(
    hypothesis = "H2_WET_DAY_ASSOCIATION",
    method = "OLS with Newey-West HAC standard errors"
  ) %>%
  select(hypothesis, method, everything())

# ---------------------------------------------------------
# 5. H3: Daily 311 and taxi demand association
# Controls: weekday, month, precipitation and temperature
# Exclude the single incomplete 311 borough-coverage date
# ---------------------------------------------------------

model_311_data <- daily %>%
  filter(observed_311_borough_count == nrow(borough_dim))

if (nrow(model_311_data) != 90) {
  stop("Expected 90 complete-coverage 311 dates for H3.")
}

model_311 <- lm(
  total_trips ~ requests_per_1000 +
    weekday + month +
    precipitation_mm + max_temperature_c,
  data = model_311_data
)

h3_result <- hac_coefficient(
  model_311,
  coefficient_name = "requests_per_1000",
  lag = 7
) %>%
  mutate(
    hypothesis = "H3_311_DEMAND_ASSOCIATION",
    method = "OLS with Newey-West HAC standard errors"
  ) %>%
  select(hypothesis, method, everything())

# ---------------------------------------------------------
# 6. H4: Borough differences in 311 demand
# Five major boroughs, matched by calendar week
# ---------------------------------------------------------

major_boroughs <- c(
  "BRONX",
  "BROOKLYN",
  "MANHATTAN",
  "QUEENS",
  "STATEN ISLAND"
)

borough_weekly <- requests %>%
  filter(borough_key %in% major_boroughs) %>%
  group_by(week_id, borough_key) %>%
  summarise(
    weekly_requests = sum(total_requests),
    .groups = "drop"
  )

borough_weekly_wide <- borough_weekly %>%
  pivot_wider(
    names_from = borough_key,
    values_from = weekly_requests
  ) %>%
  arrange(week_id)

if (
  nrow(borough_weekly_wide) != 13 ||
  anyNA(borough_weekly_wide)
) {
  stop("Incomplete borough-week matrix for H4.")
}

borough_matrix <- t(
  as.matrix(
    borough_weekly_wide %>%
      select(all_of(major_boroughs))
  )
)

h4_friedman <- friedman.test(borough_matrix)

# Pairwise matched weekly Wilcoxon tests
borough_pairs <- combn(
  major_boroughs,
  2,
  simplify = FALSE
)

h4_pairwise <- bind_rows(
  lapply(borough_pairs, function(pair) {

    a <- pair[1]
    b <- pair[2]

    result <- wilcox.test(
      borough_weekly_wide[[a]],
      borough_weekly_wide[[b]],
      paired = TRUE,
      exact = FALSE
    )

    tibble(
      borough_a = a,
      borough_b = b,
      mean_weekly_difference = mean(
        borough_weekly_wide[[a]] -
          borough_weekly_wide[[b]]
      ),
      median_weekly_difference = median(
        borough_weekly_wide[[a]] -
          borough_weekly_wide[[b]]
      ),
      p_value = result$p.value,
      observations = 13
    )
  })
) %>%
  mutate(
    p_adjusted_BH = p.adjust(p_value, method = "BH")
  )

# ---------------------------------------------------------
# 7. Primary hypothesis result table
# BH correction across the four primary hypotheses
# ---------------------------------------------------------

primary_results <- tibble(
  hypothesis = c(
    "H1_WEEKDAY_VS_WEEKEND",
    "H2_WET_DAY_ASSOCIATION",
    "H3_311_DEMAND_ASSOCIATION",
    "H4_BOROUGH_311_DIFFERENCES"
  ),
  null_hypothesis = c(
    "Mean weekly weekday and weekend demand difference is zero.",
    "Adjusted wet-day association coefficient is zero.",
    "Adjusted 311 association coefficient is zero.",
    "Weekly 311 demand distributions do not differ across five boroughs."
  ),
  test_method = c(
    h1_primary_method,
    "OLS with Newey-West HAC",
    "OLS with Newey-West HAC",
    "Friedman repeated-block test"
  ),
  estimate = c(
    h1_effect,
    h2_result$estimate,
    h3_result$estimate,
    NA_real_
  ),
  test_statistic = c(
    if (h1_primary_method == "Paired t-test") {
      unname(h1_ttest$statistic)
    } else {
      unname(h1_wilcox$statistic)
    },
    h2_result$t_statistic,
    h3_result$t_statistic,
    unname(h4_friedman$statistic)
  ),
  p_value = c(
    h1_primary_p,
    h2_result$p_value,
    h3_result$p_value,
    h4_friedman$p.value
  ),
  observations = c(
    13,
    h2_result$observations,
    h3_result$observations,
    13
  )
) %>%
  mutate(
    p_adjusted_BH = p.adjust(p_value, method = "BH"),
    significance_level = 0.05,
    reject_null_BH_005 = p_adjusted_BH < 0.05
  )

# ---------------------------------------------------------
# 8. Assumption and method diagnostics
# ---------------------------------------------------------

residual_acf <- function(model, lag_value) {
  a <- acf(
    residuals(model),
    plot = FALSE,
    lag.max = lag_value
  )
  as.numeric(a$acf[lag_value + 1])
}

assumption_diagnostics <- tibble(
  diagnostic = c(
    "H1_SHAPIRO_PAIRED_WEEK_DIFFERENCES",
    "H1_WEEKLY_PAIR_COUNT",
    "H2_RESIDUAL_ACF_LAG_1",
    "H2_RESIDUAL_ACF_LAG_7",
    "H2_HAC_MAX_LAG",
    "H3_RESIDUAL_ACF_LAG_1",
    "H3_RESIDUAL_ACF_LAG_7",
    "H3_HAC_MAX_LAG",
    "H3_COMPLETE_311_DATES",
    "H4_FIVE_BOROUGH_COUNT",
    "H4_WEEKLY_BLOCK_COUNT",
    "H4_PAIRWISE_COMPARISON_COUNT"
  ),
  value = as.character(c(
    h1_shapiro$p.value,
    nrow(weekly_paired),
    residual_acf(model_wet, 1),
    residual_acf(model_wet, 7),
    7,
    residual_acf(model_311, 1),
    residual_acf(model_311, 7),
    7,
    nrow(model_311_data),
    length(major_boroughs),
    nrow(borough_weekly_wide),
    nrow(h4_pairwise)
  ))
)

# ---------------------------------------------------------
# 9. Export results
# ---------------------------------------------------------

run_stamp <- format(Sys.time(), "%Y%m%d_%H%M%S")

output_dir <- file.path(
  "reports/hypothesis_testing/core_tests",
  paste0("run_", run_stamp)
)

if (dir.exists(output_dir)) {
  stop("Output directory already exists.")
}

dir.create(output_dir, recursive = TRUE)

write.csv(
  primary_results,
  file.path(output_dir, "primary_hypothesis_results.csv"),
  row.names = FALSE
)

write.csv(
  h1_sensitivity,
  file.path(output_dir, "h1_paired_test_sensitivity.csv"),
  row.names = FALSE
)

write.csv(
  h2_result,
  file.path(output_dir, "h2_wet_day_hac_regression.csv"),
  row.names = FALSE
)

write.csv(
  h3_result,
  file.path(output_dir, "h3_311_hac_regression.csv"),
  row.names = FALSE
)

write.csv(
  h4_pairwise,
  file.path(output_dir, "h4_borough_pairwise_wilcoxon.csv"),
  row.names = FALSE
)

write.csv(
  weekly_paired,
  file.path(output_dir, "weekly_weekday_weekend_pairs.csv"),
  row.names = FALSE
)

write.csv(
  borough_weekly_wide,
  file.path(output_dir, "borough_weekly_311_matrix.csv"),
  row.names = FALSE
)

write.csv(
  assumption_diagnostics,
  file.path(output_dir, "assumption_and_model_diagnostics.csv"),
  row.names = FALSE
)

notes <- c(
  "CORE HYPOTHESIS TESTING",
  paste("Run:", run_stamp),
  "",
  "H1:",
  "- Thirteen complete weeks are compared using paired weekly weekday and weekend means.",
  "- Shapiro-Wilk is a diagnostic for paired differences.",
  "- Paired t-test and paired Wilcoxon results are both retained.",
  "- The primary test is selected using the paired-difference normality diagnostic.",
  "",
  "H2:",
  "- Wet-day indicator is precipitation greater than zero.",
  "- Regression controls for weekday, month and maximum temperature.",
  "- Standard errors use a Newey-West Bartlett HAC estimator with maximum lag 7.",
  "",
  "H3:",
  "- 311 predictor is measured per 1,000 observed requests.",
  "- The one incomplete 311 borough-coverage date is excluded.",
  "- Regression controls for weekday, month, precipitation and maximum temperature.",
  "- Standard errors use Newey-West HAC with maximum lag 7.",
  "",
  "H4:",
  "- Friedman test compares five major boroughs using thirteen matched weekly totals.",
  "- Pairwise comparisons use matched weekly Wilcoxon signed-rank tests.",
  "- Pairwise p-values are adjusted using Benjamini-Hochberg.",
  "",
  "MULTIPLE TESTING:",
  "- Benjamini-Hochberg adjustment is applied across the four primary hypotheses.",
  "",
  "LIMITATIONS:",
  "- The study period contains one 91-day quarter.",
  "- Results are observational and do not establish causal effects.",
  "- HAC inference depends on the chosen maximum lag.",
  "- Thirteen weekly blocks provide limited power.",
  "- Borough counts are not normalized by population or service exposure.",
  "- No A/B test or randomized experiment was conducted."
)

writeLines(
  notes,
  file.path(output_dir, "hypothesis_testing_methodology.txt")
)

expected_outputs <- c(
  "primary_hypothesis_results.csv",
  "h1_paired_test_sensitivity.csv",
  "h2_wet_day_hac_regression.csv",
  "h3_311_hac_regression.csv",
  "h4_borough_pairwise_wilcoxon.csv",
  "weekly_weekday_weekend_pairs.csv",
  "borough_weekly_311_matrix.csv",
  "assumption_and_model_diagnostics.csv",
  "hypothesis_testing_methodology.txt"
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

# ---------------------------------------------------------
# 10. Print results
# ---------------------------------------------------------

cat("\nPRIMARY HYPOTHESIS TEST RESULTS\n")
print(primary_results, n = Inf)

cat("\nH1 TEST SENSITIVITY\n")
print(h1_sensitivity, n = Inf)

cat("\nH4 PAIRWISE BOROUGH TESTS\n")
print(h4_pairwise, n = Inf)

cat("\nASSUMPTION AND MODEL DIAGNOSTICS\n")
print(assumption_diagnostics, n = Inf)

cat("\nOUTPUT FILES:", length(expected_outputs), "\n")
cat("OUTPUT DIRECTORY:\n")
cat(normalizePath(output_dir, winslash = "/", mustWork = TRUE), "\n")

cat("\nSOURCE DATA MODIFIED: NO\n")
cat("MULTIPLE TEST CORRECTION: BENJAMINI-HOCHBERG\n")
cat("CAUSAL CLAIMS: NONE\n")
cat("HYPOTHESIS TESTING STATUS: COMPLETED\n")