# Cloud Data Warehousing - NYC Urban Mobility & City Services Intelligence

**Documentation snapshot:** 2026-12-22

## 1. Purpose

This document describes the cloud data warehouse implementation for the NYC Urban Mobility & City Services Intelligence project.

The project extends the local DuckDB/dbt implementation to two cloud platforms:

- **Snowflake:** primary cloud data warehouse.
- **Google BigQuery:** comparative cloud warehouse.

The workstream covers source ingestion, dbt transformations, model validation, cross-platform SQL compatibility, mart reconciliation, query performance observations, and cost monitoring.

This document distinguishes full-workstream validation evidence from targeted changes performed after the earlier full dbt runs.

## 2. Platform strategy and implementation status

| Platform | Project role | Status |
|---|---|---|
| DuckDB | Local/reference warehouse | Existing implementation retained |
| Snowflake | Primary cloud warehouse | Implemented and validated |
| Google BigQuery | Comparative cloud warehouse | Implemented and validated |

Snowflake is the primary cloud warehouse. BigQuery is used as a comparative implementation, not as a replacement for Snowflake.

The project does not claim that the two platforms have identical physical execution engines or identical cost models. The objective is to compare equivalent analytical outputs and document platform-specific behavior.

## 3. Architecture and data flow

The cloud warehouse workstream uses the same validated local Gold source inventory.

```text
Validated local Gold Parquet datasets
                  |
          Controlled ingestion
                  |
          +-------+-------+
          |               |
          v               v
      Snowflake        BigQuery
       LANDING          landing
          |               |
          v               v
      dbt staging      dbt staging
          |               |
          v               v
    dbt intermediate  dbt intermediate
          |               |
          v               v
       dbt marts       dbt marts
          |               |
          +-------+-------+
                  |
         Cross-platform mart
            reconciliation
                  |
          Performance and cost
              evaluation
```

Snowflake also has an `AUDIT` schema for supporting operational and ingestion evidence.

The exact implementation of each advanced operational capability is documented separately in the Snowflake implementation README.

## 4. dbt project and installed versions

The project currently contains 14 SQL models.

| Component | Version / count |
|---|---:|
| dbt Core | 1.12.8 |
| dbt-duckdb | 1.12.0 |
| dbt-snowflake | 1.12.6 |
| dbt-bigquery | 1.12.5 |
| Staging models | 7 |
| Intermediate models | 4 |
| Mart models | 3 |
| Total SQL models | 14 |
| Declared Gold sources | 7 |
| Existing dbt data tests | 34 |

### 4.1 Full dbt validation baseline

Earlier full cloud dbt execution evidence established:

| Platform | Models | Data tests | Result |
|---|---:|---:|---|
| Snowflake | 14 | 34 | PASS |
| BigQuery | 14 | 34 | PASS |

These results are the full-build baseline.

After the cross-platform percentage macro was introduced, targeted validation was performed separately:

- All three mart models compiled successfully for Snowflake.
- All three mart models compiled successfully for BigQuery.
- All three BigQuery mart SQL files passed BigQuery dry-run.
- `mart_borough_311_service` was rebuilt individually in Snowflake.
- `mart_borough_311_service` was rebuilt individually in BigQuery.
- The updated Borough mart's physical percentage type was verified in both platforms.

The full 14-model / 34-test suite was not rerun after this targeted percentage-macro change. The baseline results and the later targeted results must therefore be interpreted separately.

### 4.2 Local dbt profile and cloud profiles

The persistent local dbt profile uses DuckDB:

- Profile: `nyc_mobility_services_intelligence`
- Target: `dev`
- Adapter: `duckdb`

Temporary isolated profiles were used for cloud compilation and model execution. The persistent local `profiles.yml` was not replaced with cloud credentials.

Cloud credentials and private keys must remain outside Git.

## 5. Source inventory

The validated Gold inventory contains seven source datasets and 22,285 rows.

| Source | Rows | Columns |
|---|---:|---:|
| `dim_date` | 91 | 21 |
| `dim_zone` | 265 | 6 |
| `dim_borough` | 6 | 3 |
| `fact_tlc_daily` | 91 | 4 |
| `fact_tlc_zone_daily` | 21,196 | 5 |
| `fact_311_daily_borough` | 545 | 4 |
| `fact_weather_daily` | 91 | 5 |
| **Total** | **22,285** | **49** |

The source inventory and ingestion evidence cover the seven Landing datasets.

Snowflake ingestion validation established the expected source/target row counts and SHA-256 round-trip checks for all seven datasets.

BigQuery Landing validation also recorded seven tables with the expected row counts and SHA-256 values.

The source file manifest and ingestion run evidence are retained separately from the analytical mart reconciliation reports.

## 6. Snowflake implementation

### 6.1 Environment

| Setting | Value |
|---|---|
| Cloud provider | AWS |
| Reported region | `AWS_EU_CENTRAL_2` |
| Database | `NYC_MOBILITY` |
| Warehouse | `NYC_TRANSFORM_WH` |
| Warehouse size | X-Small |
| Cluster configuration | Single cluster |
| Auto-resume | Enabled |
| Auto-suspend | 300 seconds |
| Resource Monitor | `NYC_TRIAL_WH_MONITOR` |
| Resource Monitor quota | 5 credits |
| Transformation role | `NYC_DBT_ROLE` |

The project schemas are:

- `LANDING`
- `DBT_STAGING`
- `DBT_INTERMEDIATE`
- `DBT_MARTS`
- `AUDIT`

The 5-credit Resource Monitor is attached to the project warehouse. It is not an account-wide spending cap and does not represent a universal limit for every Snowflake service.

Auto-resume means that a future query or dbt command can start the warehouse. Warehouse state must be checked at operational handoff rather than inferred from an earlier suspended state.

### 6.2 Role and access validation

`NYC_DBT_ROLE` was created and assigned to the project user.

The role has the required transformation and warehouse permissions.

Table ownership was verified for all three analytical marts:

- `MART_BOROUGH_311_SERVICE`
- `MART_DAILY_MOBILITY_WEATHER`
- `MART_ZONE_ACTIVITY_QUARTERLY`

The reconciliation connection was successfully authenticated using the separate DBT RSA key and `NYC_DBT_ROLE`.

Secondary roles were absent in the successful reconciliation session.

### 6.3 Advanced Snowflake capabilities

Additional Snowflake engineering work is documented in:

- Streams and Tasks / CDC
- Dynamic Tables
- Time Travel and recovery
- Governance tags, masking policies, and row access policies
- Secure Views
- Warehouse and resource monitoring

See the dedicated Snowflake implementation document for object names, scenarios, test results, safety boundaries, and operational handoff status.

## 7. BigQuery implementation

| Setting | Value |
|---|---|
| Google Cloud project | `nyc-mobility-intel-2026` |
| Dataset | `dbt_marts` |
| Location | `europe-west6` |
| Adapter | `dbt-bigquery` 1.12.5 |
| Authentication | Application Default Credentials |
| Sandbox setup | BigQuery Sandbox |

The three validated mart tables are:

- `mart_borough_311_service`
- `mart_daily_mobility_weather`
- `mart_zone_activity_quarterly`

The project was configured for BigQuery Sandbox without billing or free-trial activation at setup. The recorded bytes metrics do not, by themselves, establish a USD charge.

## 8. Cross-platform SQL compatibility

### 8.1 Adapter-aware percentage calculation

The shared dbt mart includes the `cohort_closure_rate_pct` calculation.

The physical result type is standardized through a target-aware Jinja macro:

`dbt/macros/nyc_percentage_macros.sql`

The macro uses platform-specific SQL:

| Adapter | Physical type |
|---|---|
| Snowflake | `NUMBER(38,2)` |
| BigQuery | `NUMERIC` |
| DuckDB | `DECIMAL(38,2)` |

The common business rule is a percentage rounded to two decimal places, with a NULL result when the denominator is not positive.

This implementation avoids relying on implicit floating-point type inference, which previously produced a `FLOAT64` result in BigQuery while Snowflake returned `NUMBER(38,2)`.

### 8.2 Latest targeted compatibility validation

| Validation | Snowflake | BigQuery |
|---|---|---|
| Three mart models compiled | PASS | PASS |
| Percentage macro compiled | `NUMBER(38,2)` | `NUMERIC` |
| Three mart dry-runs | Not applicable | 3/3 PASS |
| Borough mart rebuilt | 545 rows, PASS | 545 rows, PASS |
| Physical percentage column | `NUMBER(38,2)` | `NUMERIC` |

## 9. Cross-platform mart reconciliation

The reconciliation script is:

`scripts/cloud_warehouse/reconcile_snowflake_bigquery_marts.py`

The script compares rows by defined grain keys and checks:

- Expected row count
- Column names and column ordering
- Logical data types
- Nullability
- Grain-key uniqueness
- Missing keys in either platform
- Field-level value differences

Floating-point comparisons use a defined tolerance. Decimal and numeric values are compared as numeric values rather than as formatted strings.

### 9.1 Final reconciliation result

**Execution date:** 2026-12-22

| Mart | Grain key | Snowflake rows | BigQuery rows | Value mismatch cells | Result |
|---|---|---:|---:|---:|---|
| `mart_borough_311_service` | `date_key, borough_key` | 545 | 545 | 0 | PASS |
| `mart_daily_mobility_weather` | `date_key` | 91 | 91 | 0 | PASS |
| `mart_zone_activity_quarterly` | `zone_id` | 261 | 261 | 0 | PASS |
| **Total** | | **897** | **897** | **0** | **3/3 PASS** |

Additional final checks:

| Validation | Result |
|---|---:|
| Column names match | 3/3 |
| Column order matches | 3/3 |
| Logical types match | 3/3 |
| Nullability differences | 0 |
| Snowflake duplicate grain keys | 0 |
| BigQuery duplicate grain keys | 0 |
| Missing keys | 0 |
| Value mismatch cells | 0 |

This provides evidence that the three analytical marts produced equivalent results for the validated data snapshot.

### 9.2 Historical failed reconciliation

An earlier reconciliation attempt produced false duplicate-key results because the Python reconciliation implementation used uppercase grain-key names against lowercase row dictionary keys.

The issue was corrected by normalizing grain-key lookup:

```python
row.get(k.lower())
```

The corrected grain-key logic passed three local tests.

The failed attempt is retained as historical evidence and must not be interpreted as a source-data quality failure.

## 10. Query performance observations

The following values come from Snowflake Query History and BigQuery job statistics for the three reconciliation queries.

### 10.1 Snowflake server-side query metrics

| Mart | Total elapsed | Compilation | Execution | Queue | Bytes scanned |
|---|---:|---:|---:|---:|---:|
| Borough 311 | 241 ms | 213 ms | 28 ms | 0 ms | 17,408 |
| Daily Mobility | 64 ms | 62 ms | 2 ms | 0 ms | 0 |
| Zone Activity | 56 ms | 54 ms | 2 ms | 0 ms | 0 |
| **Total** | **361 ms** | **329 ms** | **32 ms** | **0 ms** | **17,408** |

The server-side elapsed time is not the same as the Python client fetch duration.

Recorded client elapsed values, including fetch, were:

- Borough: 1,637.47 ms
- Daily: 178.47 ms
- Zone: 179.79 ms

The execution times are very small because the marts are small. These observations are not a large-scale performance benchmark.

A zero `BYTES_SCANNED` value does not by itself prove that a query was served from cache.

### 10.2 BigQuery job metrics

| Mart | Job execution | Bytes processed | Bytes billed | Slot ms |
|---|---:|---:|---:|---:|
| Borough 311 | 138 ms | 71,096 | 10,485,760 | 9 |
| Daily Mobility | 124 ms | 9,476 | 10,485,760 | 11 |
| Zone Activity | 117 ms | 26,370 | 10,485,760 | 5 |
| **Total** | **379 ms** | **106,942** | **31,457,280** | **25** |

Each query was billed at the recorded 10 MiB minimum.

BigQuery client elapsed measurements were longer than server job execution because they also include client-side polling, fetch, and network overhead.

### 10.3 Benchmarking limitation

The Snowflake server-side elapsed values and BigQuery job execution values are useful operational observations, but they are not a fully controlled benchmark.

The platforms use different execution engines, metadata handling, compilation behavior, caching, resource allocation, and billing mechanisms.

No claim is made that one platform is categorically faster or cheaper based on these three small marts.

## 11. Cost and resource observations

### 11.1 BigQuery

For the three reconciliation queries:

- Total bytes processed: 106,942 bytes
- Total bytes billed: 31,457,280 bytes
- Approximate billed volume: 30 MiB

The report records bytes processed and billed, not a verified USD charge.

### 11.2 Snowflake Query History

The three reconciliation query IDs are retained in the final JSON evidence.

| Mart | Query ID |
|---|---|
| Borough 311 | `01c93ee1-0000-ccb9-0001-69ee000490d2` |
| Daily Mobility | `01c93ee1-0000-cca2-0001-69ee0004f026` |
| Zone Activity | `01c93ee1-0000-cca2-0001-69ee0004f02a` |

The three Query History rows reported the following `CREDITS_USED_CLOUD_SERVICES` values:

- Borough: 0.000033 credits
- Daily: 0.000010 credits
- Zone: 0.000008 credits
- Recorded sum: 0.000051 credits

These query-history values must not be treated as warehouse compute credits.

### 11.3 Snowflake hourly warehouse metering

The measured warehouse interval was:

`2026-12-22 10:00:00 -0800` to `2026-12-22 11:00:00 -0800`

| Metering metric | Credits |
|---|---:|
| Total credits | 0.139166667 |
| Compute credits | 0.139166667 |
| Cloud Services credits | 0.000000000 |

This is the total hourly consumption of `NYC_TRANSFORM_WH`, not a per-query cost attribution for the three SELECT statements.

The interval may include the Borough mart materialization and other warehouse activity. The total must not be allocated entirely to the three reconciliation queries.

Query History cloud-services values and the hourly metering result are retained as separate accounting observations. They are not added together to derive a billed amount.

No USD comparison is claimed because the available evidence does not establish equivalent contractual pricing for both platforms.

## 12. Evidence register and reproducibility

### 12.1 Final reconciliation

- [Final reconciliation CSV](../../reports/cloud_warehouse/reconciliation/mart_reconciliation_20261222_210946_556505.csv)
- [Final reconciliation JSON](../../reports/cloud_warehouse/reconciliation/mart_reconciliation_20261222_210946_556505.json)

### 12.2 Historical failed attempt

- [Historical failed reconciliation CSV](../../reports/cloud_warehouse/reconciliation/mart_reconciliation_20261222_205037_594535.csv)
- [Historical failed reconciliation JSON](../../reports/cloud_warehouse/reconciliation/mart_reconciliation_20261222_205037_594535.json)

The historical failure is retained to document the debugging process. The later successful report is the authoritative reconciliation result.

### 12.3 BigQuery dry-run evidence

- [BigQuery marts dry-run report](../../reports/cloud_warehouse/bigquery/bigquery_marts_dry_run_20261222_180319.csv)
- [BigQuery validation script](../../scripts/cloud_warehouse/bigquery/dry_run_dbt_marts.py)

The report records three successful mart dry-runs.

### 12.4 Snowflake evidence

- [Snowflake evidence register](../../reports/cloud_warehouse/snowflake/snowflake_evidence_register.csv)
- [Snowflake implementation README](snowflake/README.md)
- [Snowflake SQL reference directory](../../sql/cloud_warehouse/snowflake/)

### 12.5 Reconciliation implementation

- [Reconciliation Python script](../../scripts/cloud_warehouse/reconcile_snowflake_bigquery_marts.py)
- [Adapter-aware percentage macro](../../dbt/macros/nyc_percentage_macros.sql)
- [Borough mart SQL model](../../dbt/models/marts/analytics/mart_borough_311_service.sql)

Credentials, private keys, application default credential files, and temporary profiles are not part of the evidence package and must not be committed.

## 13. Operational and validation limitations

The following distinctions are important:

1. The 14-model / 34-test cloud validation is a previously executed full-build baseline.
2. Following the percentage macro change, three marts were compiled on both cloud adapters.
3. All three BigQuery mart dry-runs passed after the macro change.
4. Only the Borough mart was materialized again on each cloud platform after the macro change.
5. The three actual marts were subsequently reconciled successfully with zero observed mismatches.
6. The three-mart performance test is a small-data observation, not a scale benchmark.
7. Snowflake hourly metering is not equivalent to per-query compute attribution.
8. BigQuery bytes billed are not directly comparable with Snowflake credits.
9. Warehouse and cloud billing configurations can change; the observations in this document are dated snapshots.

## 14. Next project stages

The next workstream is Advanced Data Quality.

| Tool | Intended layer | Actual engineering purpose |
|---|---|---|
| Great Expectations Core | Data validation | Expectation Suites and validation workflows |
| Soda Core | Data quality monitoring | YAML checks and data contracts |
| dbt tests | Cloud warehouse models | SQL-based model and warehouse tests |
| Pandera | Python DataFrames | DataFrame schema, type, null, range, and business-rule validation |
| Deequ | Apache Spark | Distributed profiling and constraint validation |

Each tool must solve a distinct technical need. No package will be installed or integrated merely to increase the technology count.

The subsequent planned stages are:

1. Advanced Data Quality.
2. Jira and Confluence.
3. Scikit-learn predictive analytics.
4. A/B testing or quasi-experimental research, only where the data and research design are appropriate.
5. Power BI semantic model, DAX, and dashboards.

## 15. Cloud warehouse workstream exit criteria

| Exit criterion | Status |
|---|---|
| Seven source datasets validated | COMPLETED |
| Snowflake Landing ingestion validated | COMPLETED |
| BigQuery Landing metadata and ingestion validated | COMPLETED |
| Snowflake full dbt baseline: 14 models / 34 tests | COMPLETED |
| BigQuery full dbt baseline: 14 models / 34 tests | COMPLETED |
| Targeted cross-platform adapter compilation | COMPLETED |
| BigQuery three-mart dry-run after macro change | COMPLETED |
| Snowflake and BigQuery Borough mart targeted rebuild | COMPLETED |
| Three-mart actual data reconciliation | COMPLETED |
| Schema, grain, and value equivalence | COMPLETED |
| Initial performance observations | COMPLETED |
| Warehouse/resource usage observations | COMPLETED |
| Final evidence and documentation review | IN PROGRESS |

The cloud warehouse comparison has passed its three-mart data reconciliation. The workstream is ready for final documentation review and handoff after the evidence references and operational status are checked.

## 16. Status convention

- `COMPLETED`: operation was executed and a successful result was observed.
- `VALIDATED`: a specific validation was run and passed.
- `PENDING`: not executed yet.
- `IN PROGRESS`: implementation or evidence review is ongoing.
- `PARTIAL`: some but not all requirements are complete.
- `NOT APPLICABLE`: not required for this implementation.

Status claims must always be supported by dated execution evidence.
