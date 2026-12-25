#!/usr/bin/env Rscript
# Annual TLC R Analytics. Base R only: no CRAN packages are required.

args <- commandArgs(trailingOnly = TRUE)
if (length(args) < 2) {
  stop("Usage: Rscript run_analytics.R <input_dir> <output_dir> [run_id]")
}
input_dir <- normalizePath(args[[1]], winslash = "/", mustWork = TRUE)
output_dir <- normalizePath(args[[2]], winslash = "/", mustWork = FALSE)
run_id <- if (length(args) >= 3) args[[3]] else format(Sys.time(), "%Y%m%d_%H%M%S")
if (!dir.exists(output_dir)) dir.create(output_dir, recursive = TRUE, showWarnings = FALSE)

required <- c("daily.csv", "hourly.csv", "monthly.csv", "weekly.csv",
              "weekday_hour_profile.csv", "zone_annual.csv", "zone_monthly.csv",
              "payment_annual.csv", "payment_monthly.csv", "input_manifest.json")
missing <- required[!file.exists(file.path(input_dir, required))]
if (length(missing)) stop(paste("Missing extracted inputs:", paste(missing, collapse = ", ")))

read_csv <- function(name) {
  read.csv(file.path(input_dir, name), stringsAsFactors = FALSE, na.strings = c("", "NA"), check.names = FALSE)
}
write_csv <- function(x, name) {
  write.csv(x, file.path(output_dir, name), row.names = FALSE, na = "")
}
write_plot <- function(name, expr, width = 1200, height = 760) {
  png(file.path(output_dir, name), width = width, height = height, res = 120)
  on.exit(dev.off(), add = TRUE)
  force(expr)
}

# Read and validate the compact Gold-derived extracts.
daily <- read_csv("daily.csv")
hourly <- read_csv("hourly.csv")
monthly <- read_csv("monthly.csv")
weekly <- read_csv("weekly.csv")
weekday_hour <- read_csv("weekday_hour_profile.csv")
zone_annual <- read_csv("zone_annual.csv")
zone_monthly <- read_csv("zone_monthly.csv")
payment_annual <- read_csv("payment_annual.csv")
payment_monthly <- read_csv("payment_monthly.csv")

required_daily <- c("calendar_date", "weekday_sunday_zero", "weekday_name", "month_number", "trip_count")
if (!all(required_daily %in% names(daily))) stop("daily.csv is missing required columns.")
daily$calendar_date <- as.Date(daily$calendar_date)
if (anyNA(daily$calendar_date)) stop("daily.csv contains invalid dates.")
daily <- daily[order(daily$calendar_date), ]
daily$trip_count <- as.numeric(daily$trip_count)
daily$weekday_sunday_zero <- as.integer(daily$weekday_sunday_zero)
daily$month_number <- as.integer(daily$month_number)
if (nrow(daily) != 366L || length(unique(daily$calendar_date)) != 366L) stop("Daily grain must be 366 unique dates.")
if (min(daily$calendar_date) != as.Date("2024-01-01") || max(daily$calendar_date) != as.Date("2024-12-31")) stop("Daily date range is not the 2024 calendar year.")
if (sum(daily$trip_count) != 41155924) stop("Daily trip count does not reconcile to the validated Gold population.")

hourly$calendar_date <- as.Date(hourly$calendar_date)
hourly$pickup_hour <- as.integer(hourly$pickup_hour)
hourly$trip_count <- as.numeric(hourly$trip_count)
if (nrow(hourly) != 8784L || length(unique(paste(hourly$calendar_date, hourly$pickup_hour))) != 8784L) stop("Hourly grain must be 8,784 unique date-hour keys.")
if (sum(hourly$trip_count) != 41155924) stop("Hourly trip count does not reconcile.")

weekday_levels <- c("Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday")
daily$weekday <- factor(weekday_levels[daily$weekday_sunday_zero + 1L], levels = weekday_levels)
daily$day_type <- ifelse(daily$weekday_sunday_zero %in% c(0L, 6L), "Weekend", "Weekday")
daily$month_factor <- factor(daily$month_number, levels = 1:12, labels = month.name)
daily$date_index <- as.numeric(daily$calendar_date - min(daily$calendar_date))

# Descriptive statistics by weekday and day type.
weekday_split <- split(daily$trip_count, daily$weekday)
weekday_summary <- do.call(rbind, lapply(names(weekday_split), function(day) {
  x <- weekday_split[[day]]
  data.frame(weekday = day, n = length(x), mean_daily_trips = mean(x), median_daily_trips = median(x),
             sd_daily_trips = sd(x), min_daily_trips = min(x), max_daily_trips = max(x))
}))
weekday_summary$weekday <- factor(weekday_summary$weekday, levels = weekday_levels)
weekday_summary <- weekday_summary[order(weekday_summary$weekday), ]
weekday_summary$weekday <- as.character(weekday_summary$weekday)
write_csv(weekday_summary, "weekday_summary.csv")

weekend <- daily$trip_count[daily$day_type == "Weekend"]
weekday <- daily$trip_count[daily$day_type == "Weekday"]
ttest <- t.test(weekend, weekday, var.equal = FALSE)
wtest <- wilcox.test(weekend, weekday, exact = FALSE, conf.int = TRUE)
pooled_sd <- sqrt(((length(weekend) - 1) * var(weekend) + (length(weekday) - 1) * var(weekday)) /
                  (length(weekend) + length(weekday) - 2))
cohens_d <- (mean(weekend) - mean(weekday)) / pooled_sd
weekend_weekday_test <- data.frame(
  comparison = "Weekend vs Weekday daily trip counts",
  weekend_n = length(weekend), weekday_n = length(weekday),
  weekend_mean = mean(weekend), weekday_mean = mean(weekday),
  mean_difference_weekend_minus_weekday = mean(weekend) - mean(weekday),
  cohens_d = cohens_d,
  welch_t_statistic = unname(ttest$statistic), welch_degrees_freedom = unname(ttest$parameter),
  welch_p_value = ttest$p.value, wilcoxon_statistic = unname(wtest$statistic),
  wilcoxon_p_value = wtest$p.value,
  interpretation_note = "Exploratory unadjusted comparison; daily serial dependence and calendar effects limit naive p-value interpretation."
)
write_csv(weekend_weekday_test, "weekend_weekday_test.csv")

# OLS with Newey-West-style HAC covariance (Bartlett weights), lag 7.
hac_vcov <- function(model, lag = 7L) {
  X <- model.matrix(model)
  e <- as.numeric(residuals(model))
  n <- nrow(X); k <- ncol(X)
  if (n <= k) stop("Not enough observations for HAC covariance.")
  Z <- sweep(X, 1L, e, `*`)
  meat <- crossprod(Z)
  L <- min(as.integer(lag), n - 1L)
  if (L > 0L) {
    for (j in seq_len(L)) {
      G <- crossprod(Z[(j + 1L):n, , drop = FALSE], Z[1L:(n - j), , drop = FALSE])
      w <- 1 - j / (L + 1)
      meat <- meat + w * (G + t(G))
    }
  }
  bread <- solve(crossprod(X))
  (n / (n - k)) * bread %*% meat %*% bread
}
model <- lm(trip_count ~ date_index + weekday + month_factor, data = daily)
hac <- hac_vcov(model, lag = 7L)
se <- sqrt(pmax(diag(hac), 0))
coef <- coef(model)
t_values <- coef / se
p_values <- 2 * pt(abs(t_values), df = df.residual(model), lower.tail = FALSE)
regression_results <- data.frame(
  term = names(coef), estimate = as.numeric(coef), hac_se_lag7 = as.numeric(se),
  t_value = as.numeric(t_values), p_value = as.numeric(p_values),
  conf_low_95 = as.numeric(coef - qt(0.975, df.residual(model)) * se),
  conf_high_95 = as.numeric(coef + qt(0.975, df.residual(model)) * se)
)
write_csv(regression_results, "daily_volume_regression_hac.csv")

# Weekly seasonal decomposition. This is descriptive, not a causal decomposition.
stl_fit <- stl(ts(daily$trip_count, frequency = 7), s.window = "periodic", robust = TRUE)
stl_components <- data.frame(
  calendar_date = daily$calendar_date,
  observed = as.numeric(stl_fit$time.series[, "seasonal"] + stl_fit$time.series[, "trend"] + stl_fit$time.series[, "remainder"]),
  seasonal_weekly = as.numeric(stl_fit$time.series[, "seasonal"]),
  trend = as.numeric(stl_fit$time.series[, "trend"]),
  remainder = as.numeric(stl_fit$time.series[, "remainder"])
)
write_csv(stl_components, "weekly_stl_components.csv")

# Rank active known pickup zones; keep NULL/unknown as a separate summary bucket.
zone_annual$trip_count <- as.numeric(zone_annual$trip_count)
known_zones <- zone_annual[!is.na(zone_annual$pickup_location_id), ]
known_zones$pickup_location_id <- as.integer(known_zones$pickup_location_id)
known_zones <- known_zones[order(-known_zones$trip_count), ]
top_zones <- head(known_zones, 20L)
top_zones$trip_share_of_all_trips <- top_zones$trip_count / 41155924
write_csv(top_zones, "top20_pickup_zones.csv")
unknown_zone_trips <- if (any(is.na(zone_annual$pickup_location_id))) sum(zone_annual$trip_count[is.na(zone_annual$pickup_location_id)]) else 0

# Preserve raw payment codes; do not invent labels for TLC source values.
payment_annual$trip_count <- as.numeric(payment_annual$trip_count)
payment_annual$payment_type_display <- ifelse(is.na(payment_annual$payment_type), "NULL", as.character(payment_annual$payment_type))
payment_annual$trip_share <- payment_annual$trip_count / 41155924
payment_annual <- payment_annual[order(-payment_annual$trip_count), ]
write_csv(payment_annual, "payment_type_mix.csv")

# Rolling mean and plot outputs.
daily$rolling_7d_mean <- as.numeric(stats::filter(daily$trip_count, rep(1 / 7, 7), sides = 1))
write_csv(daily[, c("calendar_date", "trip_count", "rolling_7d_mean", "weekday", "day_type", "month_factor")], "daily_time_series.csv")

write_plot("01_daily_trip_volume.png", {
  plot(daily$calendar_date, daily$trip_count, type = "l", col = "grey55", lwd = 0.6,
       xlab = "Pickup date", ylab = "Daily trips", main = "NYC Yellow Taxi — Daily Trip Volume, 2024")
  lines(daily$calendar_date, daily$rolling_7d_mean, col = "blue", lwd = 2)
  legend("topright", legend = c("Daily trips", "Trailing 7-day mean"), col = c("grey55", "blue"), lty = 1, bty = "n")
})
write_plot("02_monthly_trip_volume.png", {
  barplot(monthly$trip_count, names.arg = substr(monthly$month_name, 1, 3),
          xlab = "Month", ylab = "Trips", main = "Monthly Trip Volume — 2024")
})
write_plot("03_weekday_hour_profile.png", {
  types <- c("Weekday", "Weekend")
  mat <- sapply(types, function(type) {
    x <- weekday_hour[weekday_hour$day_type == type, ]
    x$mean_trips_per_day[match(0:23, x$pickup_hour)]
  })
  matplot(0:23, mat, type = "l", lty = 1, lwd = 2,
          xlab = "Pickup hour (0–23)", ylab = "Mean trips per calendar day",
          main = "Hourly Profile — Weekday vs Weekend")
  legend("topleft", legend = types, col = 1:2, lty = 1, bty = "n")
})
write_plot("04_top20_pickup_zones.png", {
  if (nrow(top_zones) > 0L) {
    par(mar = c(5, 8, 4, 2))
    barplot(rev(top_zones$trip_count), names.arg = rev(top_zones$pickup_location_id), horiz = TRUE,
            las = 1, xlab = "Trips", main = "Top 20 Pickup Location IDs — 2024")
  } else {
    plot.new(); title("No non-NULL pickup location groups found")
  }
})
write_plot("05_payment_type_mix.png", {
  barplot(payment_annual$trip_count, names.arg = payment_annual$payment_type_display,
          xlab = "Source payment_type code (NULL retained)", ylab = "Trips",
          main = "Payment Type Mix — Source Codes")
})
write_plot("06_weekly_stl_decomposition.png", {
  plot(stl_fit, main = "Weekly Seasonal Decomposition — Daily Trips")
}, height = 900)
write_plot("07_daily_acf.png", {
  acf(daily$trip_count, lag.max = 42, main = "Daily Trip Count — ACF (42-day window)")
})

# Compact machine-readable result tables and a narrative summary.
peak_month <- monthly[which.max(monthly$trip_count), ]
peak_weekday <- weekday_summary[which.max(weekday_summary$mean_daily_trips), ]
peak_weekday_hour <- weekday_hour[weekday_hour$day_type == "Weekday", ]
peak_weekend_hour <- weekday_hour[weekday_hour$day_type == "Weekend", ]
peak_weekday_hour <- peak_weekday_hour[which.max(peak_weekday_hour$mean_trips_per_day), ]
peak_weekend_hour <- peak_weekend_hour[which.max(peak_weekend_hour$mean_trips_per_day), ]
peak_zone <- if (nrow(top_zones)) top_zones[1, ] else NULL
peak_payment <- payment_annual[1, ]

summary_lines <- c(
  "# R Analytics — 2024 Annual TLC Yellow Taxi",
  "",
  paste0("Run ID: `", run_id, "`"),
  paste0("Generated: `", format(Sys.time(), "%Y-%m-%d %H:%M:%S %Z"), "`"),
  "",
  "## Population and scope",
  "",
  "- Dataset: validated 2024 annual Yellow Taxi Gold facts.",
  "- In-scope trips: **41,155,924**.",
  "- Daily observations: **366**; hourly date-hour cells: **8,784**.",
  "- The 56 out-of-calendar-year accepted Silver rows remain in the separate exception Parquet and are not part of these analyses.",
  "",
  "## Descriptive findings",
  "",
  paste0("- Highest monthly trip total: **", peak_month$month_name, "** (", format(peak_month$trip_count, big.mark = ","), " trips)."),
  paste0("- Weekday with the highest mean daily volume: **", peak_weekday$weekday, "** (", round(peak_weekday$mean_daily_trips), " trips/day)."),
  paste0("- Mean daily volume: **", round(mean(daily$trip_count)), "**; median: **", round(median(daily$trip_count)), "**."),
  paste0("- Weekend mean daily volume: **", round(mean(weekend)), "**; weekday mean: **", round(mean(weekday)), "**."),
  paste0("- Highest average weekday pickup hour: **", peak_weekday_hour$pickup_hour, ":00**."),
  paste0("- Highest average weekend pickup hour: **", peak_weekend_hour$pickup_hour, ":00**."),
  if (!is.null(peak_zone)) paste0("- Highest-volume known pickup location ID: **", peak_zone$pickup_location_id, "** (", format(peak_zone$trip_count, big.mark = ","), " trips).") else "- No known pickup location groups available.",
  paste0("- Trips with NULL pickup location ID: **", format(unknown_zone_trips, big.mark = ","), "**."),
  paste0("- Most frequent payment source code: **", payment_annual$payment_type_display[1], "** (", format(peak_payment$trip_count, big.mark = ","), " trips)."),
  "",
  "## Statistical analysis",
  "",
  paste0("- Weekend vs weekday unadjusted mean difference: **", round(mean(weekend) - mean(weekday)), " trips/day** (Cohen's d = ", round(cohens_d, 3), ")."),
  paste0("- Welch t-test p-value: `", format.pval(ttest$p.value, digits = 4), "`; Wilcoxon p-value: `", format.pval(wtest$p.value, digits = 4), "`. These are exploratory unadjusted tests and should not be treated as causal evidence."),
  "- A daily-volume linear model adjusts for weekday and month indicators and reports lag-7 HAC standard errors. See `daily_volume_regression_hac.csv`.",
  "- STL and ACF outputs are descriptive diagnostics of weekly structure and serial dependence.",
  "",
  "## Interpretation limits",
  "",
  "- Trip records are not unique passengers, residents, or complete city mobility.",
  "- Payment types are preserved as source codes; this report does not assign semantic labels.",
  "- Pickup location IDs are analyzed as IDs; borough/zone names are not inferred or fabricated.",
  "- The annual TLC dataset is not directly joined to Q2-only 311/NOAA snapshots.",
  "- No randomized treatment assignment or intervention metadata exists in these historical aggregates. No A/B test, DiD, or causal effect is estimated.",
  "- Daily observations may be serially dependent. HAC errors mitigate some dependence in the regression but do not solve omitted-variable or causal-identification problems."
)
writeLines(summary_lines, file.path(output_dir, "analysis_summary.md"), useBytes = TRUE)

run_summary <- data.frame(
  run_id = run_id,
  status = "PASS",
  annual_trip_count = sum(daily$trip_count),
  daily_rows = nrow(daily), hourly_rows = nrow(hourly), monthly_rows = nrow(monthly),
  top_month = as.character(peak_month$month_name),
  top_weekday_by_mean = as.character(peak_weekday$weekday),
  weekend_mean_daily_trips = mean(weekend), weekday_mean_daily_trips = mean(weekday),
  weekend_weekday_cohens_d = cohens_d,
  welch_p_value = ttest$p.value,
  wilcoxon_p_value = wtest$p.value,
  zero_trip_hours = sum(hourly$trip_count == 0, na.rm = TRUE)
)
write_csv(run_summary, "run_summary.csv")

cat("=== R ANALYTICS: PASS ===\n")
cat("Base R only; no CRAN packages required.\n")
cat("Annual trips:", format(sum(daily$trip_count), big.mark = ","), "\n")
cat("Daily / hourly observations:", nrow(daily), "/", nrow(hourly), "\n")
cat("Plots:", 7, "\n")
cat("Output directory:", output_dir, "\n")
