# Streamlit Metric Catalogue and Interpretation Rules

**Status:** Definitions baseline; validate each expression against the current local model SQL and column dictionary before implementation.  
**Last reviewed:** 24 December 2026.

## 1. Mandatory metric metadata

Every visible metric must carry:

- Metric ID and display name.
- Business definition.
- SQL/formula.
- Numerator and denominator, where applicable.
- Unit.
- Source table(s) and column(s).
- Table grain.
- Date window and timezone convention.
- Filters and exclusions.
- Null/zero handling.
- Known limitations.
- Validation query or test reference.

## 2. Annual TLC pipeline metrics

| Metric | Definition | Formula / rule | Interpretation guardrail |
|---|---|---|---|
| Input records | Rows presented to the annual Silver workflow in the recorded run | 41,169,720 in the recorded snapshot | A processing-run count, not automatically a unique-passenger count |
| Accepted records | Rows routed to accepted Silver outputs | 41,155,980 in the recorded snapshot | Do not confuse with Q2 Gold table rows |
| Rejected records | Rows routed to rejected Silver outputs | 13,740 in the recorded snapshot | Show reject reasons and rules; rejection does not necessarily mean source-invalid forever |
| Accepted rate | Accepted share of input | accepted / input × 100 | Keep the run ID and denominator visible |
| Rejected rate | Rejected share of input | rejected / input × 100 | Keep the run ID and denominator visible |
| File integrity | Accepted Parquet integrity checks | 24/24 passed in the recorded monitoring snapshot | A file-integrity pass does not prove business correctness |
| Manifest flags | Source/output manifest validation flags | 48/48 passed in the recorded snapshot | Display the exact validation run |

The recorded arithmetic reconciles: accepted + rejected = input. This is a pipeline-level reconciliation, not proof that every business field is correct.

## 3. Q2 Gold and dbt metrics

| Asset / metric | Recorded definition | Recorded value | Guardrail |
|---|---|---:|---|
| Study period | Inclusive 1 Apr 2024 through 30 Jun 2024 | 91 days | This is not annual coverage |
| Gold inventory | Sum of row counts in seven Gold Parquet files | 22,285 rows | Not 22,285 taxi trips |
| `fact_tlc_daily` | Date-grain taxi aggregate | 91 rows | Confirm exact columns and filters in schema |
| `fact_tlc_zone_daily` | Date × pickup-zone aggregate | 21,196 rows | One row per date-zone must be validated |
| `fact_311_daily_borough` | Request date × borough aggregate | 545 rows | Request creation and closure dates are separate concepts |
| `fact_weather_daily` | Date-grain NOAA observation | 91 rows | One station, not a citywide sensor network |
| `mart_daily_mobility_weather` | Daily mobility-weather mart | 91 rows | Cross-source association is not causation |
| `mart_borough_311_service` | Date × borough service mart | 545 rows | Cohort closure logic must be explained |
| `mart_zone_activity_quarterly` | Pickup-zone Q2 summary | 261 rows | Only zones with recorded activity appear, per current documentation |

The seven Gold sources, their exact schemas, and model grain must be loaded from the current repository rather than inferred from these summary counts.

## 4. Zone activity metrics

### Total trips by zone

Use the documented sum of `trip_count` for a pickup zone across the selected date range. Show the selected period, inclusion of special zones, and whether unresolved zone IDs are included.

### Active days

Preferred definition:

`COUNT(DISTINCT calendar_date)` for a pickup zone after the selected filters.

If using row count instead, prove that `(calendar_date, pickup_location_id)` is unique in the source. Do not label raw group row count as active days before this check.

### Daily average trips

`total_trips / active_days`

Show the denominator. A zone with fewer active days can have a misleading comparison if the period differs.

### Total recorded amount per mile

For the annual zone-day aggregate:

`SUM(total_amount_sum) / SUM(trip_distance_sum)`

Display as **Total Recorded Trip Amount per Mile (USD/mile)**, not `Fare per Mile`, `Profit per Mile`, or driver earnings.

The ratio is a ratio of sums (distance-weighted aggregate), not the arithmetic average of each daily or individual trip's amount-per-mile ratio. Require a positive, non-zero distance denominator and flag very small denominators and small trip counts.

The TLC Yellow Taxi dictionary defines `total_amount` as the total amount charged to passengers and says cash tips are excluded. It is not equivalent to meter `fare_amount` alone. The total can contain multiple fare-related charges/surcharges as represented by the source fields.

### Known zone anomaly example

The supplied annual `tlc_zone_day_2024.csv` aggregation produced:

| Zone ID | ActiveDays (row-count proxy) | Trips | Total amount (USD) | Distance (miles) | Amount per mile (USD) |
|---|---:|---:|---:|---:|---:|
| 1 | 366 | 5,930 | 563,039.50 | 4,803.43 | 117.22 |
| 5 | 7 | 7 | 602.98 | 23.66 | 25.49 |
| 204 | 16 | 18 | 1,942.51 | 85.64 | 22.68 |

Zone 1 is EWR/Newark Airport in the TLC zone reference. It is an external airport geography and must not be silently treated as a standard NYC borough/neighborhood. The $117.22/mile result is an investigation flag, not proof of high efficiency or profitability. Its aggregate average distance is about 0.81 miles/trip; inspect source-level trip distances, rate codes, fare components, pickup/dropoff patterns, and filters before explaining the result.

Zones 5 and 204 have only 7 and 18 trips respectively in this snapshot. Their per-mile ratios are low-sample estimates and must be labeled as such or placed in a separate low-volume group.

## 5. Annual scope reconciliation and fare-quality metrics

### Silver versus Annual Gold population

- Annual Silver accepted records: **41,155,980**.
- Annual Gold in-scope 2024 population: **41,155,924**.
- Accepted Silver records outside the annual Gold scope: **56**.

The annual Gold model defines `accepted_2024` using the 2024 pickup-date boundary (`2024-01-01` inclusive to `2025-01-01` exclusive) and requires `pickup_date` to equal the date derived from `tpep_pickup_datetime`.

The 56 accepted Silver records outside this annual scope are retained separately in `exception_tlc_out_of_scope_2024.parquet` and excluded from the annual Gold facts. This is a documented scope reconciliation, not an unexplained missing-row discrepancy.

The four annual Gold fact-table trip-count totals each reconcile to **41,155,924**. Do not describe this number as a previously reported zone-day aggregate total.

### Annual negative-fare source anomaly rows

**Reported 2024 total: 730,965 accepted Annual Gold trip records with a negative `fare_amount`.**

- **Source population:** accepted TLC Silver records selected into the annual Gold `accepted_2024` population.
- **Date scope:** `pickup_date >= 2024-01-01` and `pickup_date < 2025-01-01`, with `pickup_date = CAST(tpep_pickup_datetime AS DATE)`.
- **Source field and predicate:** `fare_amount`, evaluated with `TRY_CAST(fare_amount AS DOUBLE) < 0`.
- **Gold calculation:** `COUNT(*) FILTER (WHERE TRY_CAST(fare_amount AS DOUBLE) < 0)` in the annual daily Gold fact, stored as `negative_fare_trip_count`.
- **Counting grain:** one accepted trip record per qualifying source row at the counting stage; the daily Gold fact stores the count by date.
- **Monthly aggregation:** `scripts/analytics/prepare_r_analytics_inputs.py` sums the daily Gold counts by calendar month into the R Analytics `monthly.csv` input.
- **R hand-off:** `R/analytics/advanced/run_advanced_analytics.R` consumes the prepared monthly count and writes `negative_fare_monthly.csv`; it transfers the field rather than independently recalculating the source predicate.
- **Observed report validation:** the saved report contains exactly 12 distinct calendar months, January through December 2024. Their `negative_fare_trip_count` values sum to **730,965**.
- **Interpretation:** this is a count of accepted source trip rows, not the sum of negative fare amounts, unique incidents, or monetary losses. A negative fare by itself does not establish that a trip is invalid.

The saved monthly report validates the reported monthly arithmetic. A fresh end-to-end rebuild must also verify the matching annual Gold source snapshot and the run-specific `monthly.csv` intermediate input.

This annual trip-record measure is distinct from the **17 negative `AVG_FARE` values** in the Q2 zone-day source aggregate. Those 17 findings are aggregate values at `pickup_date × pickup_zone_id` grain, not individual negative-fare trip records.
## 6. 311 metrics

### Request volume

Count 311 request records by request creation date and borough, or use the documented Gold aggregate. Keep the analysis population and filters visible.

### Closed and unclosed requests

Show counts and status definitions from the actual source fields. Do not substitute closure date for creation date.

### Cohort closure rate

Use the project mart's documented formula: number of closed requests in the created-request cohort divided by total requests in that cohort. This is not the percentage closed on the same calendar day. The app must use the exact SQL definition and clarify observation/censoring timing.

## 7. Weather and cross-source metrics

Use the daily NOAA measurements in the current Q2 source, retaining source units and quality flags. Do not silently convert units or interpret a station observation as a citywide average.

For correlation charts, show:
- Number of aligned dates.
- Missing-date treatment.
- Correlation method (Pearson/Spearman).
- Confidence interval/p-value only if actually calculated and saved.
- The possibility of temporal trend, autocorrelation, seasonality, and confounding.

No causal wording is allowed for observational TLC/311/NOAA comparisons.

## 8. Statistical outputs

The app must not calculate or publish test results from a prose list of candidate methods. For each executed analysis, read the actual report and carry its exact:

- Method and formula.
- Analysis sample and date range.
- Test statistic and degrees of freedom.
- P-value.
- Effect size and confidence interval, if available.
- Assumption diagnostics.
- Multiple-comparison adjustment.
- Practical interpretation.

If one of these fields is unavailable in the run report, mark it `Not reported` rather than estimating or inventing it.

## 9. Cloud parity metrics

A row-count match across Snowflake and BigQuery proves only equal row totals for the matched mart tables. It does not prove row-value parity, data-type compatibility, null parity, or semantic equivalence.

The comparison module should separately report:
- Row counts.
- Column names/order.
- Data types.
- Null counts.
- Key uniqueness.
- Row-level two-way differences.
- Numeric tolerance rules.
- Timestamp precision and NULL comparison rules.

## 10. Visualization labels

Use explicit metric names:

- `Total Taxi Trips` — not simply `Volume`.
- `Average Trip Distance (miles)` — not `Distance` when the aggregation is average.
- `Fare Amount (USD)` — only when using `fare_amount`/fare sum.
- `Total Recorded Trip Amount (USD)` — when using `total_amount`/total amount sum.
- `Total Recorded Trip Amount per Mile (USD/mile)` — for the ratio defined above.
- `311 Requests` — not `Complaints` unless the source field actually represents a complaint category.
- `Cohort Closure Rate (%)` — not `Same-Day Closure Rate`.
- `Daily Precipitation` and `Daily Maximum/Minimum Temperature` — include source units.

Every chart must display the time window, data grain, filters, and sample size either in the title/subtitle, caption, or a nearby evidence panel.
