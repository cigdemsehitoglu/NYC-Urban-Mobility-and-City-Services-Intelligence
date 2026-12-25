# Snowflake Cloud Data Warehouse & Advanced Platform Engineering

> Project: **NYC Urban Mobility & City Services Intelligence**  
> Platform: Snowflake Enterprise Edition  
> Database: `NYC_MOBILITY`  
> Primary warehouse: `NYC_TRANSFORM_WH` (X-Small)  
> Validation snapshot: 2026-12-21

## 1. Purpose and engineering approach

Snowflake is the primary cloud data warehouse for this project. The implementation moves the curated local Gold data into Snowflake, transforms it with dbt, and adds platform capabilities that have a clear operational purpose: CDC, managed refresh, recovery, workload/cost observation, and governed access.

The implementation deliberately favors **measured, low-cost, reversible changes** over feature checklists:

- Use one X-Small warehouse and a warehouse-level Resource Monitor.
- Keep the source Gold data and dbt marts separate from isolated feature-lab objects.
- Use clones for controlled tests rather than modifying production-facing dbt marts.
- Validate outcomes with row counts, bidirectional set comparisons, task history, refresh history, policy references, and role-based access tests.
- Do not claim large-scale performance improvements from a small aggregated Gold dataset.
- Do not enable Snowpipe, Search Optimization, clustering, or Query Acceleration without a workload that justifies the additional operational or credit cost.

## 2. Architecture and data flow

```text
Local Gold Parquet (Q2 2024)
        |
        | Python Snowflake Connector / PUT / GET round-trip SHA-256 verification
        v
NYC_MOBILITY.LANDING (7 tables)
        |
        | dbt Core + dbt-snowflake
        v
DBT_STAGING (7 views)
        |
        v
DBT_INTERMEDIATE (4 views)
        |
        v
DBT_MARTS (3 tables)
        |
        +--> CDC_LAB       Streams + Task Graph + event audit
        +--> DYNAMIC_LAB   Dynamic Tables + refresh evidence
        +--> RECOVERY_LAB  Zero-copy clone + Time Travel recovery
        +--> GOVERNANCE_LAB Tags + policies + Secure View
        +--> PERFORMANCE_LAB (reserved for workload evidence)
```

The seven Gold Parquet assets loaded to `LANDING` were:

| Landing table | Rows |
|---|---:|
| `DIM_BOROUGH` | 6 |
| `DIM_DATE` | 91 |
| `DIM_ZONE` | 265 |
| `FACT_311_DAILY_BOROUGH` | 545 |
| `FACT_TLC_DAILY` | 91 |
| `FACT_TLC_ZONE_DAILY` | 21,196 |
| `FACT_WEATHER_DAILY` | 91 |
| **Total** | **22,285** |

The Gold dataset covers **2024-04-01 through 2024-06-30 (91 days)**. The zone activity mart contains 261 rows. The Gold layer is intentionally aggregated; it is not the raw 41-million-row annual taxi dataset.

## 3. Core ingestion and dbt implementation

### Ingestion

- Seven local Gold Parquet files were uploaded to the internal stage `NYC_GOLD_STAGE`.
- `GET` round-trip verification compared local file SHA-256 hashes; **7/7 files verified**.
- Parquet file format: `NYC_PARQUET_FORMAT`.
- Landing tables were created from inferred Parquet schemas and loaded with `COPY INTO` using `MATCH_BY_COLUMN_NAME = CASE_INSENSITIVE`, `ON_ERROR = ABORT_STATEMENT`, `FORCE = FALSE`, and `PURGE = FALSE`.
- Landing column identifiers were normalized to uppercase to match dbt model references.

### dbt

- dbt Core: 1.12.8; dbt-snowflake: 1.12.6.
- Sources: 7.
- Models: 14 (7 staging, 4 intermediate, 3 marts).
- Materializations: staging views, intermediate views, marts tables.
- Snowflake schemas: `DBT_STAGING`, `DBT_INTERMEDIATE`, `DBT_MARTS`.
- Full Snowflake build: **14 models succeeded + 34 tests passed = 48/48 successful results**.
- The same local DuckDB dbt project was retained; Snowflake schema routing is handled by project configuration and `generate_schema_name` macro.

## 4. Reconciliation and data quality

### Ingestion reconciliation

The ingestion audit recorded seven table-level results for run `NYC_GOLD_Q2_2024_20261221_152314`:

- Expected rows: 22,285.
- Loaded rows: 22,285.
- Delta: 0.
- Passed tables: 7/7.
- Failed tables: 0.

### Data-quality results

- Key-integrity controls: **23/23 PASS**.
- Business-rule controls: **11 PASS, 1 SOURCE_REVIEW, 0 FAIL**.
- Combined: **34 PASS, 1 SOURCE_REVIEW, 0 FAIL**.
- The one source review is 17 negative `AVG_FARE` values in the TLC zone aggregate source. The same records were found in the Bronze source; they were not introduced by Snowflake ingestion, dbt, or R transformations. They were intentionally preserved rather than silently corrected.

This is an important lineage conclusion: the anomalous values are source-level observations and should be investigated with the source provider/business definition, not overwritten in the warehouse.

## 5. Snowflake environment, roles, and cost controls

### Database and schemas

Database: `NYC_MOBILITY`

Schemas used:

- `LANDING`
- `DBT_STAGING`
- `DBT_INTERMEDIATE`
- `DBT_MARTS`
- `AUDIT`
- `CDC_LAB`
- `DYNAMIC_LAB`
- `RECOVERY_LAB`
- `GOVERNANCE_LAB`
- `PERFORMANCE_LAB`

### Roles

- `NYC_INGEST_ROLE`: controlled Parquet stage and Landing/Audit ingestion permissions.
- `NYC_DBT_ROLE`: dbt model build and validation permissions.
- `NYC_ADVANCED_ROLE`: advanced feature labs, policy ownership/application, and validation.
- `NYC_ANALYST_ROLE`: restricted analyst access through a Secure View.
- `ACCOUNTADMIN`: used only for account-level setup and narrowly scoped role grants.

Key-pair authentication was configured separately for ingestion and dbt roles. Private keys and passphrases are stored outside source control under `.secrets/`; that directory is excluded from Git. **Never commit private keys, passwords, tokens, or profile secrets.**

### Warehouse

| Setting | Observed configuration |
|---|---|
| Name | `NYC_TRANSFORM_WH` |
| Type / size | STANDARD / X-Small |
| Cluster count | 1 (min 1, max 1) |
| `AUTO_RESUME` | TRUE |
| `AUTO_SUSPEND` | 300 seconds |
| Query Acceleration | Disabled |
| Resource Monitor | `NYC_TRIAL_WH_MONITOR` |

The warehouse was manually suspended after the lab work. Auto-resume remains enabled so a future explicitly initiated dbt or SQL job can start it when needed.

### Resource Monitor

Observed snapshot:

| Setting | Value |
|---|---:|
| Credit quota | 5.00 |
| Used credits | 1.65 |
| Remaining credits | 3.35 |
| Notify thresholds | 60%, 80% |
| Suspend threshold | 90% |
| Frequency | NEVER |

`FREQUENCY = NEVER` means the monitor quota does not automatically reset on a daily or monthly cycle. This 5-credit warehouse monitor is distinct from the Snowflake trial-balance indicator shown in the Snowsight UI. The values above are a dated snapshot, not a live balance.

## 6. Advanced capability: Streams, Tasks, and CDC

### Why it was implemented

The TLC zone daily fact has a natural grain (`DATE_KEY`, `ZONE_ID`) and is suitable for a controlled CDC exercise. The lab demonstrates change capture, applying inserts/updates/deletes, and retaining an event audit without modifying the original Landing or dbt mart tables.

### Objects

- Source clone: `CDC_LAB.TLC_ZONE_CDC_SOURCE` (21,196 rows).
- Target clone: `CDC_LAB.TLC_ZONE_CDC_TARGET` (21,196 baseline rows).
- Streams: `TLC_ZONE_APPLY_STREAM`, `TLC_ZONE_CDC_DELETE_STREAM`, `TLC_ZONE_CDC_AUDIT_STREAM`.
- Event audit: `TLC_ZONE_CDC_EVENT_AUDIT`.
- Task graph: `TLC_ZONE_CDC_ROOT_TASK` → `TLC_ZONE_CDC_APPLY_TASK` → `TLC_ZONE_CDC_DELETE_TASK` → `TLC_ZONE_CDC_AUDIT_TASK`.

### Controlled scenario and observed results

The test performed one update, one insert, and one delete on the isolated source clone:

- Update: `(DATE_KEY=20240401, ZONE_ID=172)`; `TRIP_COUNT` changed from 1 to 2.
- Insert: `(DATE_KEY=20240401, ZONE_ID=5)`.
- Delete: `(DATE_KEY=20240410, ZONE_ID=31)`.
- All four task executions (root + three children) reported `SUCCEEDED`.
- Audit events: 4; synthetic insert marker: 1.
- Source and target both had 21,196 rows after processing; bidirectional differences: 0.
- All three streams were empty after consumption.
- The lab was reset from the original Landing table; post-reset checks: **11/11 PASS**.

The root task was suspended after testing. Its child tasks still display `STARTED`; this is their state, not evidence that the graph continues scheduling without its suspended root. The three streams were recreated empty after the reset. Audit records were retained.

## 7. Advanced capability: Dynamic Tables

### Production-style comparison

`DYNAMIC_LAB.DT_ZONE_ACTIVITY_Q2` was created from `DBT_MARTS.MART_ZONE_ACTIVITY_QUARTERLY` with:

- `TARGET_LAG = '10 minutes'` (a freshness target, not a guaranteed ten-minute execution schedule).
- `REFRESH_MODE = INCREMENTAL`.
- Warehouse `NYC_TRANSFORM_WH`.
- Initial row count: 261.

The dbt mart and Dynamic Table were compared in both directions with `MINUS`: 261 rows each and zero differences in both directions (**4/4 PASS** including row counts).

### Isolated incremental-refresh test

The dbt mart source was transient, so the isolated clone and test Dynamic Table were also created as transient objects to respect Snowflake's permanent/transient clone rules.

- Test source: `DYNAMIC_LAB.DT_ZONE_ACTIVITY_TEST_SOURCE`.
- Test Dynamic Table: `DYNAMIC_LAB.DT_ZONE_ACTIVITY_REFRESH_TEST`.
- One test value for `ZONE_ID=1` was increased by 1 in the test source.
- Manual refresh succeeded and the Dynamic Table matched the source (`1587` vs `1587`; difference 0).
- Refresh history recorded 4 successful entries: 1 `CREATION / INCREMENTAL`, 2 `MANUAL / INCREMENTAL`, and 1 `SCHEDULED / NO_DATA`.
- Full source/Dynamic Table comparison: 261 rows on each side, bidirectional differences 0, duplicate `ZONE_ID` counts 0 (**6/6 PASS**).
- Refresh history was archived to `DYNAMIC_LAB.DT_ZONE_ACTIVITY_REFRESH_EVIDENCE`.

Both Dynamic Tables were suspended after testing. Their stored data and refresh evidence remain available; automatic refresh compute is stopped while suspended.

## 8. Advanced capability: Time Travel and recovery

### Objects

- `RECOVERY_LAB.TLC_ZONE_TIME_TRAVEL_DEMO` — permanent demo table, retention 7 days.
- `RECOVERY_LAB.TLC_ZONE_TIME_TRAVEL_BACKUP` — zero-copy clone.
- `RECOVERY_LAB.TLC_ZONE_TIME_TRAVEL_RECOVERED` — clone created from the state immediately before the controlled UPDATE.
- `RECOVERY_LAB.TLC_ZONE_UNDROP_DEMO` — dropped and successfully restored test table.

### Scenarios and evidence

1. The baseline table and zero-copy backup both had 261 rows; bidirectional differences were 0 (**4/4 PASS**).
2. A controlled UPDATE changed `ZONE_ID=1` from `TOTAL_TRIPS_Q2=1585` to `1685` (+100) on the demo table only.
3. UPDATE statement Query ID: `01c9392e-0000-cc07-0001-69ee000153de`.
4. `CREATE TABLE ... CLONE ... BEFORE (STATEMENT => '<query_id>')` produced the pre-update recovery clone. It had 261 rows, the baseline value 1585, and bidirectional differences of 0 against the backup (**4/4 PASS**).
5. `TLC_ZONE_UNDROP_DEMO` was dropped and restored with `UNDROP TABLE`. The restored table had 261 rows; `ZONE_ID=1` returned to 1585; bidirectional differences against the backup were 0 (**4/4 PASS**).

The demo table intentionally remains at the modified value 1685. The backup, recovered clone, and restored UNDROP demo represent the original 1585 baseline. This is a lab artifact, not a production data correction.

## 9. Performance and workload observation

### Query History and Query Profile

The project captured Query History and Snowsight Query Profile for a recovery comparison SELECT and a single-row UPDATE.

| Measurement | Recovery comparison SELECT | Controlled UPDATE |
|---|---:|---:|
| Query Profile total execution time | 49 ms | 96 ms |
| Bytes scanned (profile) | 0.04 MB | 0.01 MB |
| Percentage scanned from cache | 100% | 100% |
| Partitions scanned | 5 / 5 | 1 / 1 |
| Rows updated | — | 1 |
| Bytes written | — | 0.01 MB |
| Query insights | None detected | None detected |

Observed plans:

- SELECT: TableScan, Aggregate, Join, UnionAll, Sort, Result. The two bidirectional `MINUS` comparisons account for full-row comparisons between the backup and restored table.
- UPDATE: TableScan → Filter (`ZONE_ID = 1`) → Update → Result.

Query History separately reported `EXECUTION_TIME` and `TOTAL_ELAPSED_TIME` (for example, the recovery SELECT showed 34 ms execution and 350 ms elapsed; the UPDATE showed 229 ms execution and 302 ms elapsed). Query Profile's total execution figure is a different UI/profile metric; the two timing definitions should not be mixed or presented as contradictory measurements.

These are small-data observations with 100% cache-hit readings. They are **not** a benchmark proving scalability or a cold-cache performance claim. No Query Acceleration, clustering, or Search Optimization tuning was justified by these observations.

### Warehouse Load History

For the sampled recent 5-minute intervals:

- Maximum observed `AVG_RUNNING`: 0.02.
- `AVG_QUEUED_LOAD`: 0.00 in all returned intervals.
- `AVG_QUEUED_PROVISIONING`: 0.00.
- `AVG_BLOCKED`: 0.00.

This indicates a very light observed workload with no queueing or blocking in the sampled intervals. It is not a full historical capacity study.

## 10. Cost monitoring and limitations

### Warehouse metering snapshot

Six hourly rows from `WAREHOUSE_METERING_HISTORY` were reviewed:

| Metric | Observed total |
|---|---:|
| Compute credits | 1.300277780 |
| Cloud Services credits | 0.013338335 |
| Total metered credits | **1.313616115** |

The 09:00–10:00 Snowflake-time hour was the largest compute interval (0.846111113 compute credits). The `CREDITS_ATTRIBUTED_COMPUTE_QUERIES` column returned 0 for these rows at the time of capture.

`QUERY_ATTRIBUTION_HISTORY` returned zero rows in the inspected 7-day window. This does **not** prove that query compute cost was zero or that the entire difference is idle cost. Attribution data can have latency and may not provide useful per-query attribution for small/short queries. The project therefore reports metered warehouse totals but does not invent per-query credit allocations or label the difference as confirmed idle cost.

The `SNOWFLAKE.USAGE_VIEWER` database role was granted to `NYC_ADVANCED_ROLE` for usage-history inspection.

## 11. Governance and security

Governance objects were applied to an isolated transient clone, not to the production dbt mart.

### Classification tag

- Tag: `GOVERNANCE_LAB.DATA_CLASSIFICATION`.
- Allowed values: `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`.
- Table default: `INTERNAL`.
- `BOROUGH`: manually tagged `PUBLIC`.
- `TOTAL_TRIPS_Q2`: manually tagged `INTERNAL`.
- Remaining columns inherit the table-level `INTERNAL` classification.

### Policies and Secure View

- Test table: `GOVERNANCE_LAB.GOV_ZONE_ACTIVITY` (261 rows).
- Row Access Policy: `GOVERNANCE_LAB.RAP_NYC_BOROUGH_ACCESS`, attached to `BOROUGH`.
- Masking Policy: `GOVERNANCE_LAB.MP_NYC_TOTAL_TRIPS_MASK`, attached to `TOTAL_TRIPS_Q2`.
- Secure View: `GOVERNANCE_LAB.SECURE_VW_NYC_ZONE_ACTIVITY`.
- Analyst role: `NYC_ANALYST_ROLE`.

The policy logic allows `NYC_ADVANCED_ROLE` and `ACCOUNTADMIN` to see all rows and unmasked metrics. `NYC_ANALYST_ROLE` sees only rows where `BOROUGH = 'Manhattan'`; `TOTAL_TRIPS_Q2` is returned as NULL.

### Least-privilege validation

`NYC_ANALYST_ROLE` was granted database usage, Governance schema usage, warehouse usage, and SELECT on the Secure View only. It was not granted direct SELECT on `GOV_ZONE_ACTIVITY`.

An important test finding: the user had multiple secondary roles active (`ACCOUNTADMIN`, `NYC_ADVANCED_ROLE`, `NYC_DBT_ROLE`, `NYC_INGEST_ROLE`, and others). Initial direct-table access was therefore affected by secondary-role privileges even though `CURRENT_ROLE()` showed `NYC_ANALYST_ROLE`. The definitive tests used `USE SECONDARY ROLES NONE`.

Observed role results with secondary roles disabled:

| Metric | `NYC_ANALYST_ROLE` | `NYC_ADVANCED_ROLE` |
|---|---:|---:|
| Visible zones | 67 | 261 |
| Visible boroughs | 1 | 8 |
| Non-NULL `TOTAL_TRIPS_Q2` rows | 0 | 261 |
| Sum of visible trips | NULL | 10,777,308 |
| Manhattan zones | 67 | 67 |

Direct source-table query under `NYC_ANALYST_ROLE` with secondary roles set to NONE returned an authorization error, while the Secure View query succeeded. This proves the intended Secure View-only path under the tested role context.

The attached-policy inventory returned both policies with `POLICY_STATUS = ACTIVE`.

## 12. Operational status at handoff

The following lab automation was stopped after validation:

- CDC root task: `SUSPENDED`.
- CDC child tasks: `STARTED` in metadata; the root is suspended, so new graph runs are not scheduled from the root.
- Main Dynamic Table `DT_ZONE_ACTIVITY_Q2`: `SUSPENDED`.
- Test Dynamic Table `DT_ZONE_ACTIVITY_REFRESH_TEST`: `SUSPENDED`.
- Warehouse `NYC_TRANSFORM_WH`: manually suspended after work; `AUTO_RESUME = TRUE` and `AUTO_SUSPEND = 300` remain configured.

Lab tables, audit rows, refresh evidence, backups, and recovery clones were retained. They were not dropped as part of cost cleanup.

## 13. Deliberately deferred features

The following were not enabled because the actual workload does not justify them:

- **Snowpipe:** current Gold delivery is a fixed batch of local Parquet files; there is no event-driven cloud object-storage ingestion requirement.
- **Search Optimization:** no selective lookup workload demonstrated a need.
- **Clustering / Automatic Clustering:** current tables are small aggregates; no measured pruning problem justified maintenance cost.
- **Query Acceleration:** no profile or queue evidence showed a need.
- **Multi-cluster warehouse:** the observed load history showed no queueing and the workload is small.

A strong platform implementation includes the decision not to enable features when the workload does not need them.

## 14. Important SQL files and safe execution guidance

The companion SQL files are organized under `sql/cloud_warehouse/snowflake/`:

| File | Purpose | Execution guidance |
|---|---|---|
| `01_ingestion_dbt_reconciliation.sql` | Landing counts, dbt mart counts, ingestion audit checks | Read-only validation; adapt run ID only if performing a new ingestion run |
| `02_cdc_validation.sql` | Task history, source/target equality, stream state, audit counts | Read-only; use the existing root task ID recorded in the file |
| `03_dynamic_tables_validation.sql` | dbt-vs-Dynamic-Table comparison and refresh history | Read-only; Dynamic Tables are currently suspended |
| `04_time_travel_recovery_reference.sql` | Recovery object checks and the historical clone statement | Contains a one-time historical Query ID; do not re-run CREATE/UNDROP statements blindly |
| `05_performance_cost_monitoring.sql` | Query History, Query Profile IDs, warehouse load, metering and attribution | Read-only; Account Usage views can have latency |
| `06_governance_reference_and_validation.sql` | Tag/policy/view definitions and role test queries | DDL is reference-only; rerun only after inspecting current objects and grants |
| `07_warehouse_cost_controls.sql` | Warehouse, Resource Monitor and safe suspend verification | Read-only checks; SUSPEND is a one-time operational action |

The SQL scripts are evidence/reference material, not a single deployment script. Run only the section indicated by its comment. Statements such as `CREATE OR REPLACE`, `UPDATE`, `DROP`, `UNDROP`, task enablement, and policy attachment can change state and must not be replayed blindly.

A concise evidence register is available at `reports/cloud_warehouse/snowflake/snowflake_evidence_register.csv`.

## 15. Snowflake phase exit criteria

| Exit criterion | Result |
|---|---|
| 7 Gold tables uploaded and hash-verified | PASS |
| 22,285 Landing rows reconciled | PASS |
| dbt 14 models + 34 tests | PASS |
| Key integrity 23/23 | PASS |
| Business rules 11 PASS + 1 source review, 0 fail | PASS with documented source issue |
| CDC apply, delete, audit tasks succeeded | PASS |
| CDC reset and source/target reconciliation | PASS |
| dbt mart vs Dynamic Table equality | PASS |
| Incremental refresh history | PASS |
| Time Travel clone recovery | PASS |
| UNDROP recovery | PASS |
| Query History / Query Profile inspection | PASS |
| Warehouse Load History / Metering | PASS with attribution limitation documented |
| Tag, Masking, Row Access, Secure View | PASS |
| Analyst direct-table denial with secondary roles NONE | PASS |
| Warehouse and lab automation cost controls | PASS |

**Snowflake implementation and validation are complete.** The documentation and SQL evidence package should be committed to the project repository. The next cloud-warehouse phase is the limited BigQuery comparison: reproduce the relevant dbt models, validate schema and row-level parity, and compare warehouse-specific behavior without duplicating every Snowflake-only feature.
