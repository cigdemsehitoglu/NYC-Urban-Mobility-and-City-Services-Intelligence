#!/usr/bin/env Rscript
# Advanced R Analytics add-on. Base R only; reads the existing compact R Analytics snapshot.

args <- commandArgs(trailingOnly = TRUE)
if (length(args) < 3L) stop("Usage: Rscript run_advanced_analytics.R <source_input_dir> <advanced_input_dir> <output_dir>")
source_dir <- normalizePath(args[[1]], winslash = "/", mustWork = TRUE)
advanced_input_dir <- normalizePath(args[[2]], winslash = "/", mustWork = TRUE)
output_dir <- normalizePath(args[[3]], winslash = "/", mustWork = FALSE)
if (!dir.exists(output_dir)) dir.create(output_dir, recursive = TRUE, showWarnings = FALSE)

read_csv <- function(dir, name) read.csv(file.path(dir, name), stringsAsFactors = FALSE,
    na.strings = c("", "NA"), check.names = FALSE)
write_csv <- function(x, name) write.csv(x, file.path(output_dir, name), row.names = FALSE, na = "")
write_plot <- function(name, expr, width = 1200, height = 760) {
  png(file.path(output_dir, name), width = width, height = height, res = 120)
  on.exit(dev.off(), add = TRUE); force(expr)
}

required <- c("daily.csv", "monthly.csv", "zone_annual.csv", "zone_monthly.csv",
              "payment_annual.csv", "payment_monthly.csv", "hourly.csv")
missing <- required[!file.exists(file.path(source_dir, required))]
if (length(missing)) stop(paste("Missing source snapshot files:", paste(missing, collapse = ", ")))
for (f in c("zone_enriched_annual.csv", "zone_lookup_manifest.json")) {
  if (!file.exists(file.path(advanced_input_dir, f))) stop(paste("Missing advanced input:", f))
}

daily <- read_csv(source_dir, "daily.csv")
monthly <- read_csv(source_dir, "monthly.csv")
zone <- read_csv(source_dir, "zone_annual.csv")
zone_monthly <- read_csv(source_dir, "zone_monthly.csv")
payment <- read_csv(source_dir, "payment_annual.csv")
payment_monthly <- read_csv(source_dir, "payment_monthly.csv")
hourly <- read_csv(source_dir, "hourly.csv")
zone_enriched <- read_csv(advanced_input_dir, "zone_enriched_annual.csv")

# Reassert the known, independently validated population before any inference.
daily$calendar_date <- as.Date(daily$calendar_date)
daily$trip_count <- as.numeric(daily$trip_count)
daily$weekday_sunday_zero <- as.integer(daily$weekday_sunday_zero)
daily$month_number <- as.integer(daily$month_number)
if (nrow(daily) != 366L || length(unique(daily$calendar_date)) != 366L ||
    min(daily$calendar_date) != as.Date("2024-01-01") ||
    max(daily$calendar_date) != as.Date("2024-12-31") || sum(daily$trip_count) != 41155924) {
  stop("Daily input snapshot failed 2024 grain/population reconciliation.")
}
hourly$calendar_date <- as.Date(hourly$calendar_date)
hourly$pickup_hour <- as.integer(hourly$pickup_hour)
hourly$trip_count <- as.numeric(hourly$trip_count)
if (nrow(hourly) != 8784L || sum(hourly$trip_count) != 41155924) stop("Hourly input snapshot failed reconciliation.")

weekday_levels <- c("Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday")
daily$weekday <- factor(weekday_levels[daily$weekday_sunday_zero + 1L], levels = weekday_levels)
daily$day_type <- factor(ifelse(daily$weekday_sunday_zero %in% c(0L, 6L), "Weekend", "Weekday"),
                         levels = c("Weekday", "Weekend"))
daily$month_factor <- factor(daily$month_number, levels = 1:12, labels = month.name)
daily$date_index <- as.numeric(daily$calendar_date - min(daily$calendar_date))

# Bartlett/Newey-West HAC covariance; lag sensitivity is reported rather than hidden.
hac_vcov <- function(model, lag = 7L) {
  X <- model.matrix(model); e <- as.numeric(residuals(model)); n <- nrow(X); k <- ncol(X)
  if (n <= k) stop("Insufficient observations for HAC covariance.")
  Z <- sweep(X, 1L, e, `*`); meat <- crossprod(Z); L <- min(as.integer(lag), n - 1L)
  if (L > 0L) for (j in seq_len(L)) {
    G <- crossprod(Z[(j + 1L):n, , drop = FALSE], Z[1L:(n - j), , drop = FALSE])
    w <- 1 - j / (L + 1); meat <- meat + w * (G + t(G))
  }
  bread <- solve(crossprod(X)); (n / (n - k)) * bread %*% meat %*% bread
}

trend_model <- lm(trip_count ~ date_index + weekday + month_factor, data = daily)
hac_lags <- c(7L, 14L, 21L, 28L)
hac_rows <- list(); idx <- 1L
for (lag in hac_lags) {
  V <- hac_vcov(trend_model, lag); b <- coef(trend_model); se <- sqrt(pmax(diag(V), 0))
  for (term in names(b)) {
    tval <- b[[term]] / se[[term]]; df <- df.residual(trend_model)
    hac_rows[[idx]] <- data.frame(hac_lag = lag, term = term, estimate = unname(b[[term]]),
      hac_se = unname(se[[term]]), t_value = unname(tval), p_value = 2 * pt(abs(tval), df, lower.tail = FALSE),
      conf_low_95 = unname(b[[term]] - qt(.975, df) * se[[term]]),
      conf_high_95 = unname(b[[term]] + qt(.975, df) * se[[term]]))
    idx <- idx + 1L
  }
}
hac_sensitivity <- do.call(rbind, hac_rows)
write_csv(hac_sensitivity, "hac_lag_sensitivity.csv")

# Month-adjusted weekend association. This model does not include weekday dummies,
# because day_type is deterministically composed from weekday.
day_model <- lm(trip_count ~ day_type + month_factor, data = daily)
Vday <- hac_vcov(day_model, 7L); bday <- coef(day_model); seday <- sqrt(pmax(diag(Vday), 0))
dfday <- df.residual(day_model)
adjusted_day_type <- data.frame(term = names(bday), estimate = as.numeric(bday), hac_se_lag7 = as.numeric(seday),
  t_value = as.numeric(bday / seday), p_value = 2 * pt(abs(bday / seday), dfday, lower.tail = FALSE),
  conf_low_95 = as.numeric(bday - qt(.975, dfday) * seday),
  conf_high_95 = as.numeric(bday + qt(.975, dfday) * seday),
  note = "Month-adjusted association; observational daily aggregates, not a causal estimate.")
write_csv(adjusted_day_type, "month_adjusted_day_type_model.csv")

# Residual diagnostics for the weekday + month + linear trend specification.
r <- residuals(trend_model); fitted_values <- fitted(trend_model); n <- length(r)
acf_obj <- acf(r, lag.max = 42, plot = FALSE)
acf_table <- data.frame(lag = 1:42, autocorrelation = as.numeric(acf_obj$acf)[-1])
write_csv(acf_table, "regression_residual_acf.csv")
lb_lags <- c(7L, 14L, 21L, 28L, 42L)
lb <- do.call(rbind, lapply(lb_lags, function(L) {
  z <- Box.test(r, lag = L, type = "Ljung-Box", fitdf = 0)
  data.frame(lag = L, statistic = unname(z$statistic), df = unname(z$parameter), p_value = z$p.value,
             note = "Residual serial-correlation diagnostic; interpret alongside model specification.")
}))
write_csv(lb, "ljung_box_residual_tests.csv")
bp_aux <- lm(I(r^2) ~ fitted_values)
bp_stat <- n * summary(bp_aux)$r.squared
bp <- data.frame(test = "Breusch-Pagan-style auxiliary regression", statistic = bp_stat, df = 1,
                 p_value = pchisq(bp_stat, df = 1, lower.tail = FALSE),
                 note = "Base-R auxiliary-regression diagnostic; not a substitute for full model validation.")
write_csv(bp, "heteroskedasticity_diagnostic.csv")
std_r <- rstandard(trend_model)
outlier_idx <- which(abs(std_r) > 3)
outlier_days <- if (length(outlier_idx)) data.frame(calendar_date = daily$calendar_date[outlier_idx],
  trip_count = daily$trip_count[outlier_idx], fitted = fitted_values[outlier_idx],
  residual = r[outlier_idx], standardized_residual = std_r[outlier_idx]) else
  data.frame(calendar_date = as.Date(character()), trip_count = numeric(), fitted = numeric(), residual = numeric(), standardized_residual = numeric())
write_csv(outlier_days, "large_residual_days_abs_gt_3.csv")
resid_summary <- data.frame(n = n, r_squared = summary(trend_model)$r.squared,
  adjusted_r_squared = summary(trend_model)$adj.r.squared, residual_sd = sd(r),
  residual_mean = mean(r), abs_standardized_residual_gt_3 = length(outlier_idx),
  zero_trip_hours = sum(hourly$trip_count == 0, na.rm = TRUE))
write_csv(resid_summary, "regression_diagnostic_summary.csv")

# Concentration metrics by known pickup location ID only; NULL remains excluded from the ranking
# and its population was zero in the initial R Analytics extraction.
zone$trip_count <- as.numeric(zone$trip_count)
known <- zone[!is.na(zone$pickup_location_id), , drop = FALSE]
x <- known$trip_count[known$trip_count >= 0]
shares <- x / sum(x); xs <- sort(x)
N <- length(xs); gini <- if (N && sum(xs) > 0) (2 * sum(seq_len(N) * xs) / (N * sum(xs))) - (N + 1) / N else NA_real_
share_at <- function(k) sum(sort(shares, decreasing = TRUE)[seq_len(min(k, length(shares)))])
zone_metrics <- data.frame(known_zone_groups = N, known_zone_trips = sum(x),
  hhi_0_1 = sum(shares^2), hhi_0_10000 = 10000 * sum(shares^2), gini = gini,
  top_1_share = share_at(1), top_5_share = share_at(5), top_10_share = share_at(10),
  top_20_share = share_at(20), top_50_share = share_at(50),
  note = "Concentration across known pickup_location_id groups; not population-normalized demand.")
write_csv(zone_metrics, "zone_concentration_annual.csv")

# Month-level concentration and rank stability use explicit zeroes for missing zone-month cells.
zone_monthly$month_number <- as.integer(zone_monthly$month_number)
zone_monthly$trip_count <- as.numeric(zone_monthly$trip_count)
ids <- sort(unique(known$pickup_location_id))
zmat <- matrix(0, nrow = length(ids), ncol = 12, dimnames = list(as.character(ids), month.name))
for (i in seq_len(nrow(zone_monthly))) {
  id <- as.character(zone_monthly$pickup_location_id[i]); m <- zone_monthly$month_number[i]
  if (!is.na(id) && id %in% rownames(zmat) && !is.na(m) && m >= 1 && m <= 12) zmat[id, m] <- zone_monthly$trip_count[i]
}
monthly_conc <- do.call(rbind, lapply(1:12, function(m) {
  v <- zmat[, m]; s <- if (sum(v) > 0) v / sum(v) else rep(0, length(v))
  data.frame(month_number = m, month_name = month.name[m], trips = sum(v), hhi_0_10000 = 10000 * sum(s^2),
    gini = if (sum(v) > 0) (2 * sum(seq_along(sort(v)) * sort(v)) / (length(v) * sum(v))) - (length(v) + 1) / length(v) else NA_real_,
    top_10_share = sum(sort(s, decreasing = TRUE)[seq_len(min(10, length(s)))]) )
}))
write_csv(monthly_conc, "zone_concentration_monthly.csv")
rank_mat <- apply(zmat, 2, function(v) rank(-v, ties.method = "average"))
rank_corr <- do.call(rbind, lapply(1:11, function(m) {
  data.frame(month_from = month.name[m], month_to = month.name[m + 1L],
             spearman_rank_correlation = cor(rank_mat[, m], rank_mat[, m + 1L], method = "pearson"),
             note = "Ranks calculated across known pickup IDs; missing zone-month cells set to zero.")
}))
write_csv(rank_corr, "zone_monthly_rank_stability.csv")

# Join coverage from the Q2 Gold reference dimension is explicitly reported; unmatched IDs are not guessed.
lookup_manifest <- readLines(file.path(advanced_input_dir, "zone_lookup_manifest.json"), warn = FALSE)
lookup_status <- if (any(grepl('"zone_lookup_status"\\s*:\\s*"MATCHED"', lookup_manifest))) "MATCHED" else "NOT_MATCHED_OR_UNAVAILABLE"
matched <- if ("zone_mapping_status" %in% names(zone_enriched)) sum(zone_enriched$zone_mapping_status == "MATCHED", na.rm = TRUE) else 0L
zone_enriched$trip_share <- as.numeric(zone_enriched$trip_count) / 41155924
write_csv(zone_enriched[order(-as.numeric(zone_enriched$trip_count)), ], "zone_annual_with_reference_names.csv")
zone_coverage <- data.frame(reference_lookup_status = lookup_status, known_zone_groups = nrow(known),
  matched_zone_groups = matched, unmatched_zone_groups = nrow(known) - matched,
  mapping_source = "Existing Q2 Gold dim_zone reference only; no annual service/weather join.")
write_csv(zone_coverage, "zone_reference_mapping_coverage.csv")

# Payment codes remain source codes; analyze shares and concentration without inventing labels.
payment$trip_count <- as.numeric(payment$trip_count)
payment$payment_type_display <- ifelse(is.na(payment$payment_type), "NULL", as.character(payment$payment_type))
ps <- payment$trip_count / sum(payment$trip_count)
pay_conc <- data.frame(code_groups = length(ps), shannon_entropy_bits = -sum(ps[ps > 0] * log2(ps[ps > 0])),
  normalized_entropy_0_1 = if (length(ps) > 1) (-sum(ps[ps > 0] * log2(ps[ps > 0]))) / log2(length(ps)) else NA_real_,
  code_0_trip_share = if (any(payment$payment_type == 0, na.rm = TRUE)) sum(payment$trip_count[payment$payment_type == 0], na.rm = TRUE) / sum(payment$trip_count) else 0,
  note = "Raw payment_type codes preserved; code 0 is flagged for source-dictionary review, not assigned a guessed label.")
write_csv(pay_conc, "payment_code_concentration.csv")
payment_monthly$month_number <- as.integer(payment_monthly$month_number)
payment_monthly$trip_count <- as.numeric(payment_monthly$trip_count)
pmt_tot <- aggregate(trip_count ~ month_number, payment_monthly, sum)
payment_monthly <- merge(payment_monthly, pmt_tot, by = "month_number", suffixes = c("", "_month_total"))
payment_monthly$trip_share <- payment_monthly$trip_count / payment_monthly$trip_count_month_total
payment_monthly$payment_type_display <- ifelse(is.na(payment_monthly$payment_type), "NULL", as.character(payment_monthly$payment_type))
write_csv(payment_monthly[order(payment_monthly$month_number, payment_monthly$payment_type_display), ], "payment_monthly_share.csv")

# Source quality anomaly summary, retaining rather than filtering negative fare observations.
monthly$negative_fare_trip_count <- as.numeric(monthly$negative_fare_trip_count)
negative_fares <- data.frame(month_number = monthly$month_number, month_name = monthly$month_name,
  negative_fare_trip_count = monthly$negative_fare_trip_count,
  note = "Source anomaly count retained in Gold; not interpreted as invalid trip count.")
write_csv(negative_fares, "negative_fare_monthly.csv")

# Prospective design aid only: standardized two-arm independent means; no historical treatment effect is claimed.
effect_sizes <- c(0.10, 0.20, 0.30, 0.50)
power_rows <- lapply(effect_sizes, function(d) {
  p <- power.t.test(delta = d, sd = 1, sig.level = 0.05, power = 0.80,
                    type = "two.sample", alternative = "two.sided")
  data.frame(standardized_effect_d = d, alpha = 0.05, target_power = 0.80,
    estimated_n_per_arm = ceiling(p$n), estimated_total_n = 2 * ceiling(p$n),
    assumptions = "Independent units, equal variance, two-sided two-sample t-test; no clustering, attrition, or serial dependence adjustment.")
})
experiment_power <- do.call(rbind, power_rows)
write_csv(experiment_power, "prospective_experiment_power_scenarios.csv")

# Charts.
write_plot("08_regression_residual_acf.png", { acf(r, lag.max = 42, main = "Advanced Diagnostics — Regression Residual ACF") })
write_plot("09_residuals_vs_fitted.png", {
  plot(fitted_values, r, pch = 19, cex = .65, xlab = "Fitted daily trips", ylab = "Residual",
       main = "Residuals vs Fitted — Weekday + Month + Linear Trend")
  abline(h = 0, lty = 2); lines(lowess(fitted_values, r), lwd = 2)
})
write_plot("10_zone_concentration_curve.png", {
  ss <- sort(shares, decreasing = TRUE); plot(seq_along(ss) / length(ss), cumsum(ss), type = "l", lwd = 2,
       xlab = "Cumulative share of known pickup-location groups", ylab = "Cumulative trip share",
       main = "Pickup Activity Concentration — 2024"); abline(0, 1, lty = 2)
})
write_plot("11_zone_monthly_hhi.png", {
  barplot(monthly_conc$hhi_0_10000, names.arg = month.abb, xlab = "Month", ylab = "HHI (0–10,000)",
          main = "Monthly Pickup-Location Concentration")
})
write_plot("12_payment_monthly_share.png", {
  codes <- sort(unique(payment_monthly$payment_type_display)); mat <- matrix(0, nrow = length(codes), ncol = 12,
    dimnames = list(codes, month.abb))
  for (i in seq_len(nrow(payment_monthly))) mat[payment_monthly$payment_type_display[i], payment_monthly$month_number[i]] <- payment_monthly$trip_share[i]
  barplot(mat, beside = FALSE, names.arg = month.abb, xlab = "Month", ylab = "Share within month",
          main = "Monthly Payment-Type Code Mix", legend.text = rownames(mat), args.legend = list(x = "topright", cex = .7, bty = "n"))
})
write_plot("13_negative_fare_monthly.png", {
  barplot(negative_fares$negative_fare_trip_count, names.arg = month.abb, xlab = "Month",
          ylab = "Rows with negative fare_amount", main = "Source Negative-Fare Anomaly Counts — 2024")
})

# Summary report.
weekend_row <- adjusted_day_type[grepl("day_typeWeekend", adjusted_day_type$term), , drop = FALSE]
zone_top <- zone_enriched[order(-as.numeric(zone_enriched$trip_count)), , drop = FALSE]
zone_top <- head(zone_top, 5L)
con <- zone_metrics[1, ]
lines <- c("# Advanced R Analytics — 2024 Annual TLC", "",
  paste0("Generated: ", format(Sys.time(), "%Y-%m-%d %H:%M:%S %Z")), "",
  "## Validated scope", "", "- Annual Yellow Taxi Gold population: 41,155,924 trips.",
  "- Existing independent Gold validation: 44/44 PASS (the source R Analytics snapshot was produced from that validated output).",
  "- 56 out-of-year accepted Silver rows remain excluded in the exception Parquet.", "",
  "## Model diagnostics", "",
  paste0("- OLS R-squared: ", round(summary(trend_model)$r.squared, 4), "; adjusted R-squared: ", round(summary(trend_model)$adj.r.squared, 4), "."),
  paste0("- Absolute standardized residuals > 3: ", length(outlier_idx), " day(s)."),
  paste0("- Ljung–Box p-values by lag: ", paste(paste0(lb$lag, "d=", format.pval(lb$p_value, digits = 3)), collapse = "; "), "."),
  paste0("- Breusch–Pagan-style auxiliary test p-value: ", format.pval(bp$p_value, digits = 4), "."),
  "- HAC coefficient estimates are compared across lags 7, 14, 21, and 28 in `hac_lag_sensitivity.csv`.",
  "- Residual diagnostics identify specification issues; they do not establish causality.", "",
  "## Month-adjusted weekend association", "",
  if (nrow(weekend_row)) paste0("- Weekend coefficient: ", round(weekend_row$estimate[1]),
    " trips/day (HAC lag 7 p=", format.pval(weekend_row$p_value[1], digits = 4), ").") else "- Weekend coefficient unavailable.",
  "- Observational association only; no treatment assignment or causal interpretation.", "",
  "## Pickup-location concentration", "",
  paste0("- Known pickup ID groups: ", con$known_zone_groups, "; HHI: ", round(con$hhi_0_10000),
         " (0–10,000 scale); Gini: ", round(con$gini, 4), "."),
  paste0("- Top 10 known pickup IDs share: ", round(100 * con$top_10_share, 2), "%; top 20 share: ", round(100 * con$top_20_share, 2), "%."),
  paste0("- Q2 reference-zone mapping matched ", matched, " of ", nrow(known), " known pickup IDs. Unmatched IDs remain explicit; labels are not guessed."),
  "- Zone IDs are location categories, not people, neighborhoods inferred from IDs, or population-normalized demand.", "",
  "## Payment-code and quality diagnostics", "",
  paste0("- Raw payment code 0 share: ", round(100 * pay_conc$code_0_trip_share, 2), "%; investigate against the authoritative source dictionary."),
  paste0("- Negative-fare source anomaly rows: ", sum(negative_fares$negative_fare_trip_count, na.rm = TRUE), "; retained, not filtered."),
  "- Payment-type codes remain raw source codes; no semantic label is inferred.", "",
  "## Prospective experiment design", "",
  "- Power scenarios assume independent randomized units, equal variance, two-sided two-sample tests, alpha 0.05, and 80% power.",
  "- Scenarios are planning aids only. They omit clustering, exposure imbalance, attrition, and serial correlation; real design must use the randomized unit and outcome variance appropriate to the intervention.",
  "- The historical 2024 aggregates contain no randomized treatment assignment; no A/B test or causal effect is estimated.", "",
  "## Outputs", "",
  "- HAC lag sensitivity, residual ACF/Ljung–Box, heteroskedasticity diagnostic, and large-residual-day tables.",
  "- Annual/monthly pickup concentration, monthly rank stability, and reference-name mapping coverage.",
  "- Payment-code monthly shares, negative-fare counts, and prospective sample-size scenarios.",
  "- Figures `08` through `13` provide diagnostic and concentration views.", "",
  "## Limitations", "",
  "- Analysis uses daily/aggregate facts, not trip-level passengers or complete city mobility.",
  "- The Q2 `dim_zone` is used only as a reference lookup; Q2-only 311/NOAA facts are not joined to annual TLC.",
  "- HAC lag choice, residual diagnostics, and multiple model checks are sensitivity tools, not a substitute for a pre-registered model or causal design.")
writeLines(lines, file.path(output_dir, "advanced_analysis_summary.md"), useBytes = TRUE)

cat("=== ADVANCED R ANALYTICS: PASS ===\n")
cat("Population: 41,155,924 trips\n")
cat("HAC lags: 7, 14, 21, 28\n")
cat("Residual diagnostics: Ljung-Box, auxiliary heteroskedasticity, large residual days\n")
cat("Zone concentration: annual + monthly + rank stability\n")
cat("Zone reference matches: ", matched, "/", nrow(known), "\n", sep = "")
cat("Payment code 0 share: ", round(100 * pay_conc$code_0_trip_share, 2), "% (raw code; review only)\n", sep = "")
cat("Outputs: 16 CSV tables + 1 Markdown summary and 6 plots\n")
cat("Output directory: ", output_dir, "\n", sep = "")
