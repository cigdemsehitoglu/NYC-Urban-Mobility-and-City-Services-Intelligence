# Spark Performance Engineering

## 1. Scope

This document records the performance investigation of the Spark
incremental TLC Yellow Taxi pipeline.

The objective was to establish a production baseline, inspect Spark
execution evidence, evaluate DataFrame caching, and make an evidence-based
optimization decision.

Production pipeline:

- Spark version: 4.1.4
- Execution mode: `local[2]`
- Hadoop native runtime: 3.4.2
- AQE: enabled
- Adaptive partition coalescing: enabled
- Shuffle partitions: 8
- Session timezone: UTC

## 2. Production workload

The production pipeline processed the twelve monthly 2024 TLC Yellow Taxi
Parquet files.

| Metric | Result |
|---|---:|
| Input records | 41,169,720 |
| Accepted records | 41,155,980 |
| Rejected records | 13,740 |
| Spark application duration | 206.372 seconds |
| SQL executions | 24 |
| Stage attempts | 36 |
| Completed stages | 36 |
| Failed stages | 0 |
| Task attempts | 60 |
| Successful task attempts | 60 |
| Failed task attempts | 0 |

Production output reconciliation:

`accepted_records + rejected_records = input_records`

The production output passed direct Spark Parquet versus DuckDB Parquet
row-level multiset parity for all twelve months.

## 3. Execution evidence

The production event log showed:

| Metric | Observed value |
|---|---:|
| Executor run time | 306,269 ms |
| Aggregate executor CPU time | 277.266 seconds |
| JVM GC time | 2,881 ms |
| Shuffle read | 0 MB |
| Shuffle write | 0 MB |
| Memory spill | 0 MB |
| Disk spill | 0 MB |
| Output records | 41,169,720 |
| Output bytes | 1,358,278,945 |

The sum of executor task times is not equivalent to application wall-clock
duration because tasks can execute concurrently.

### 3.1 Repeated source processing

The event log contains two write SQL executions per month:

- Accepted Parquet output.
- Rejected Parquet output.

The physical plans show a source Parquet scan in both write paths.

Task input record counters total 82,339,440, exactly twice the annual
source record count. This is consistent with repeated logical processing
of the source lineage.

This counter is not a measurement of physical disk bytes. It should not
be interpreted as proof that all source bytes were read from storage twice.

## 4. AQE evidence

The production application recorded:

| Property | Value |
|---|---|
| `spark.sql.adaptive.enabled` | true |
| `spark.sql.adaptive.coalescePartitions.enabled` | true |
| `spark.sql.shuffle.partitions` | 8 |
| SQL execution start events | 24 |
| SQL execution end events | 24 |
| Adaptive execution update events | 0 |

No adaptive plan update events were recorded.

The workload had no shuffle read or write activity. The absence of adaptive
plan updates does not mean AQE was disabled or malfunctioning.

## 5. Cache optimization experiments

Two cache strategies were tested against January 2024.

### 5.1 Raw DataFrame cache

The first experiment persisted the aligned source DataFrame using
`MEMORY_AND_DISK`.

| Measurement | Result |
|---|---:|
| Baseline median | 28.810 seconds |
| Cached median | 53.587 seconds |
| Reported performance change | -86.00% |
| Manifest count validation | PASS |
| Production output parity | PASS |
| Cache adoption | Rejected |

The cache was reused, but its overhead outweighed the observed benefit.

### 5.2 Classified DataFrame cache

The second experiment persisted the shared classified DataFrame containing
the derived duration and rejection reason.

| Measurement | Result |
|---|---:|
| Baseline median | 17.164 seconds |
| Classified cache median | 22.253 seconds |
| Reported performance change | -29.65% |
| Manifest count validation | PASS |
| In-memory cache reuse | PASS |
| Production output parity | PASS |
| Cache adoption | Rejected |

The classified cache successfully avoided recomputing the shared
classification lineage, but it still performed worse than the baseline.

### 5.3 Decision

**DO NOT ADOPT CACHE OPTIMIZATION**

Neither cache strategy is adopted in the production incremental pipeline.

Reasons:

1. Both cache strategies passed correctness validation.
2. Both cache strategies were slower than their respective baselines.
3. The benchmarks cover January only.
4. Three runs per classified-cache strategy do not constitute a formal
   statistical performance study.
5. Warm filesystem cache and run-order effects may influence timings.

The production `_process_month()` implementation remains unchanged.

## 6. Transformation refactoring

The transformation module now exposes two reusable helpers:

- `classify_tlc_trips()`
- `build_accepted_tlc_trips()`

The existing `transform_tlc_trips()` interface remains backward-compatible
and continues returning:

`(accepted_df, rejected_df)`

The refactoring passed the Spark regression suite:

**70 / 70 tests passed.**

The helper functions are available for future experiments, but the
production pipeline does not persist their DataFrames.

## 7. Evidence inventory

### Production parity

`reports/spark/production_parity/production_parity_all_20261223T121301.json`

### Production event log performance

`reports/spark/performance/production_eventlog_performance_20261223T123239.json`

### Corrected stage metrics

`reports/spark/performance/eventlog_stage_metrics_20261223T131029.json`

### Raw DataFrame cache benchmark

`reports/spark/performance/source_cache_benchmark_20261223T124325.json`

### Classified DataFrame cache benchmark

`reports/spark/performance/classified_cache_benchmark_20261223T125549.json`

### Final optimization decision

- `reports/spark/performance/spark_optimization_decision_20261223T131202.json`
- `reports/spark/performance/spark_optimization_decision_20261223T131202.md`

### Analysis scripts

- `scripts/spark/performance/analyze_production_eventlog.py`
- `scripts/spark/performance/inspect_eventlog_stage_metrics.py`
- `scripts/spark/performance/benchmark_spark_source_cache.py`
- `scripts/spark/performance/benchmark_spark_classified_cache.py`
- `scripts/spark/performance/build_performance_decision_report.py`

## 8. Limitations

- Cache benchmarks cover one month rather than the full annual workload.
- Event-log input record metrics are logical task counters, not physical
  storage I/O measurements.
- Aggregate task execution time can exceed application wall-clock time.
- A zero shuffle count is specific to this workload and transformation.
- No system-wide CPU or memory utilization profile was collected.
- No cache optimization has been approved for production.

## 9. Next engineering activities

1. Complete the Spark performance evidence documentation.
2. Continue the Deequ distributed data quality evaluation.
3. Inspect partition sizing and Parquet output file characteristics.
4. Retain the current production Spark baseline for future comparisons.
5. Proceed to analytical and downstream Gold-layer work only after the
   remaining data engineering validation is complete.