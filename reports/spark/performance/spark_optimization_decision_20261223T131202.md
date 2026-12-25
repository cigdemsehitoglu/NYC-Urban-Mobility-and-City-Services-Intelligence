# Spark Production Performance and Optimization Decision

Generated at (UTC): 2026-12-23T13:12:02.338565+00:00

## Decision

**DO_NOT_ADOPT_CACHE_OPTIMIZATION**

The measured cache strategies are not adopted. Both were correct but slower
than their corresponding baseline medians.

## Production baseline

| Metric | Result |
|---|---:|
| Spark application duration | 206.372 seconds |
| Input records | 41,169,720 |
| Task input records | 82,339,440 |
| Task input / source ratio | 2.000 |
| Output records | 0 |
| Output bytes | 1,358,278,945 |
| Executor CPU | 277.266 seconds |
| JVM GC | 2881 ms |
| Shuffle read | 0.0 MB |
| Shuffle write | 0.0 MB |
| Memory spill | 0.0 MB |
| Disk spill | 0.0 MB |
| Stage task attempts | 60 |
| Successful stage tasks | 60 |
| Unsuccessful stage tasks | 0 |
| Stage/task metrics reconciliation | PASS |

## Cache benchmark comparison

| Strategy | Baseline median | Cache median | Reported change |
|---|---:|---:|---:|
| Raw DataFrame | 28.810 s | 53.587 s | -86.00% |
| Classified DataFrame | 17.164 s | 22.253 s | -29.65% |

Negative improvement means that the cache benchmark was slower.

## Production parity

- Status: PASS
- Months passed: 12/12
- Input records: 41,169,720
- Spark reconciliation: 41,169,720
- DuckDB reconciliation: 41,169,720

## Code and test status

- Transformation helper refactor: backward-compatible.
- Spark regression suite: 70/70 PASS.
- Production `_process_month` cache adoption: not performed.
- Production Silver output: unchanged by these cache benchmarks.

## Interpretation and limitations

The January benchmarks are exploratory measurements, not an annual performance
study. Warm filesystem cache and run-order effects may influence the results.
Task input record counts are not physical disk I/O measurements.

AQE was enabled in the production application. No adaptive plan update events
were recorded. This is consistent with the observed no-shuffle workload and
does not by itself indicate a configuration problem.

## Recommendation

Keep the existing production incremental pipeline unchanged. Do not introduce
DataFrame persistence based on the current measurements. Reconsider caching
only after a representative workload demonstrates a repeatable end-to-end
performance gain.

## Evidence files

- `production_parity`: `E:\Projects\NYC Urban Mobility & City Services Intelligence\reports\spark\production_parity\production_parity_all_20261223T121301.json`
- `eventlog_performance`: `E:\Projects\NYC Urban Mobility & City Services Intelligence\reports\spark\performance\production_eventlog_performance_20261223T123239.json`
- `stage_metrics`: `E:\Projects\NYC Urban Mobility & City Services Intelligence\reports\spark\performance\eventlog_stage_metrics_20261223T131029.json`
- `raw_cache_benchmark`: `E:\Projects\NYC Urban Mobility & City Services Intelligence\reports\spark\performance\source_cache_benchmark_20261223T124325.json`
- `classified_cache_benchmark`: `E:\Projects\NYC Urban Mobility & City Services Intelligence\reports\spark\performance\classified_cache_benchmark_20261223T125549.json`
