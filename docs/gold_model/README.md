# Annual TLC Yellow Taxi Gold Model — 2024 (v2)

**Lifecycle status:** Built and independently validated  
**Model version:** `v2`  
**Gold location:** `data/gold/tlc_annual_2024_v1`

## 1. Purpose and analytical scope

This Gold layer provides annual 2024 Yellow Taxi mobility aggregates from the accepted Spark Silver dataset. It separates calendar-year scope from the source-file naming convention: a row belongs in the 2024 facts only when `pickup_date` is in `[2024-01-01, 2025-01-01)` and equals the date portion of `tpep_pickup_datetime`.

The model is descriptive. It supports temporal, hourly, pickup-zone, and payment-type analysis; it does not by itself establish causality, service quality, or passenger demand beyond the observed TLC trip records.

## 2. Source population and reconciliation

| Population | Rows | Treatment |
|---|---:|---|
| 2024 Bronze monthly source snapshot | 41,169,720 | 12 monthly Parquet files |
| Accepted Spark Silver | 41,155,980 | Read-only input; 24 accepted Parquet files |
| Accepted records in calendar-year 2024 | 41,155,924 | Included in the four Gold fact tables |
| Accepted records outside calendar-year 2024 | 56 | Retained in the exception Parquet; excluded from 2024 facts |
| Silver rejected population | 13,740 | Not read by this Gold build |

**Reconciliation:** `41,155,980 = 41,155,924 + 56`.

The 56 out-of-year records were independently observed in both Bronze and accepted Silver, with matching per-month counts. Their pickup-year distribution is:

| Pickup year | Rows |
|---:|---:|
| 2002 | 11 |
| 2008 | 10 |
| 2009 | 18 |
| 2023 | 10 |
| 2025 | 5 |
| 2026 | 2 |
| **Total** | **56** |

Out-of-year counts by source month: Jan 15, Feb 2, Mar 2, Apr 4, May 7, Jun 6, Jul 3, Aug 2, Sep 3, Oct 1, Nov 3, Dec 8.

Date quality checks on accepted Silver found zero null/invalid pickup timestamps, zero null/invalid `pickup_date` values, and zero mismatches between `pickup_date` and `CAST(tpep_pickup_datetime AS DATE)`. The annual model therefore does not repair, reinterpret, or silently discard these 56 source records; it preserves them with `exception_reason = OUT_OF_CALENDAR_YEAR_2024`.

## 3. Published data products

All six Parquet files below are present in `data/gold/tlc_annual_2024_v1`.

| Output | Grain | Expected / validated population |
|---|---|---:|
| `dim_date_2024.parquet` | One row per calendar date | 366 |
| `fact_tlc_daily_2024.parquet` | One row per calendar date | 366; `SUM(trip_count) = 41,155,924` |
| `fact_tlc_hourly_2024.parquet` | Calendar date × pickup hour (0–23) | 8,784; `SUM(trip_count) = 41,155,924` |
| `fact_tlc_zone_daily_2024.parquet` | Calendar date × pickup location ID (including NULL group) | Variable grouped row count; `SUM(trip_count) = 41,155,924` |
| `fact_tlc_payment_daily_2024.parquet` | Calendar date × payment type (including NULL group) | Variable grouped row count; `SUM(trip_count) = 41,155,924` |
| `exception_tlc_out_of_scope_2024.parquet` | One row per accepted record outside 2024 scope | 56 |

The Gold folder also contains `validation_report.json` (build-time input/output reconciliation) and `build_manifest.json` (published output mapping and row counts). The exception output carries the accepted Silver source columns through, the DuckDB Parquet `filename` provenance column, and the added `exception_reason` and `target_calendar_year` fields. `source_file` retains Bronze source-file provenance.

## 4. Grain, measure, and interpretation rules

- **Date dimension:** 2024-01-01 through 2024-12-31 inclusive; leap-year calendar; `date_key` uses `YYYYMMDD`.
- **Daily fact:** all 366 calendar dates are represented. Additive measures for dates with no trips are zero; averages remain NULL where there is no denominator.
- **Hourly fact:** dense 366 × 24 calendar, with one row for every date/hour pair. The validated output contains one zero-trip hour; its additive amount/distance measures are zero and its averages are NULL. This is a valid dense-grid row, not a missing observation.
- **Zone/payment facts:** grouped at their declared grains. NULL pickup location IDs and NULL payment types remain explicit groups; they are not dropped.
- **Financial measures:** sums and averages are calculated from accepted Silver values. Negative fare values are retained; `negative_fare_trip_count` makes the daily occurrence visible. No blanket non-negative fare filter is applied.
- **Averages:** computed over non-NULL source values. An average can be NULL when no valid denominator exists.
- **Scope:** pickup date determines annual inclusion. Source filename and Silver partition folder are provenance, not the analytic date filter.

### Physical date-column type note

The current v2 Parquet output has a physical type difference that must be preserved in downstream documentation: `calendar_date` is `TIMESTAMP` (midnight `00:00:00`) in `dim_date_2024`, `fact_tlc_daily_2024`, and `fact_tlc_hourly_2024`, because the date dimension is generated with DuckDB `generate_series`; it is `DATE` in `fact_tlc_zone_daily_2024` and `fact_tlc_payment_daily_2024`, which derive from the Silver `pickup_date`. These values represent the same calendar-day grain, but the physical types are not identical. The 44-check post-build validator normalizes date values for date-range assertions and does not enforce a cross-table physical type standard. When creating warehouse joins or the Power BI semantic model, explicitly normalize these fields to `DATE` in a downstream staging/semantic layer. A future schema-harmonized Gold release should be published as a new version rather than editing this validated dataset in place.

## 5. Build and independent validation evidence

The build completed successfully on 2026-12-23 using `scripts/gold/Run-TlcAnnualGoldBuild.ps1` and `scripts/gold/build_tlc_annual_gold.py`.

The independent, read-only post-build validator `validate_tlc_annual_gold_outputs_v2.py` completed **44/44 checks PASS**. It checked the build report and manifest, all six physical Parquet schemas and row counts, date and fact grains, fact trip-count reconciliation, grouped-fact uniqueness/date scope, NULL-dimension group handling, exception population/provenance/year distribution, and physical values against the build report. The one zero-trip hour passed its additive/average measure-integrity check.

Evidence paths:

- Gold build evidence: `data/gold/tlc_annual_2024_v1/validation_report.json`
- Gold output manifest: `data/gold/tlc_annual_2024_v1/build_manifest.json`
- Final independent validation JSON: `reports/gold/annual_tlc_gold_postbuild_validation_20261223T172450Z/postbuild_validation.json`
- Final physical table inventory (including column lists, byte sizes, and SHA-256): `reports/gold/annual_tlc_gold_postbuild_validation_20261223T172450Z/table_inventory.csv`

The final validator result is `status = PASS`, `checks_total = 44`, `checks_passed = 44`, `checks_failed = 0`. The earlier v1 validator's 3 failures were resolved in validator v2: DATE values are normalized before comparing date ranges, and the zero-trip hourly row is tested as a valid dense-grid row with zero additive measures and NULL averages.

## 6. Re-running and overwrite protection

Run the build only when intentionally creating a new annual output in a fresh target location. The launcher targets `data/gold/tlc_annual_2024_v1` and deliberately refuses to overwrite an existing target. Since the validated target already exists, **do not rerun the build launcher against this target**.

To independently revalidate the existing Gold output from the project root:

```powershell
& ".\.venv\Scripts\python.exe" ".\validate_tlc_annual_gold_outputs_v2.py"
if ($LASTEXITCODE -ne 0) { throw "Annual TLC Gold validation failed." }
```

The validator reads Gold Parquet and build evidence only. It writes a new report directory under `reports/gold`; it does not modify Gold, Silver, Q2 Gold, or dbt artifacts.

## 7. Preservation and limitations

- Spark Silver is read-only input and remains unchanged.
- Existing Q2 Gold at `data/gold/nyc_mobility_services_q2_2024` remains unchanged.
- Existing dbt models and tests remain unchanged.
- The 56 non-2024 accepted source records are preserved outside the 2024 facts rather than being silently dropped.
- TLC trip aggregates are observational. They should not be presented as causal evidence for weather, 311 requests, or other city-service changes without a suitable research design and assumptions.

## 8. Next stage

The annual TLC Gold model implementation and its independent post-build verification are complete. The next roadmap stage is R and advanced analytics on documented Gold grains, including descriptive statistics, time-series analysis, hypothesis testing, and experimental-design methodology where actual random assignment exists. Observational TLC/311/weather data must not be described as a randomized A/B test; quasi-experimental methods require explicit assumptions and diagnostics.
