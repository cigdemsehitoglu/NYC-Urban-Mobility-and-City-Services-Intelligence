# Apache Spark Engineering

**Evidence review date:** 26 December 2026

## Project scope

Apache Spark provides an independent annual processing and validation path
for the 2024 NYC Yellow Taxi monthly Parquet dataset.

The DuckDB incremental pipeline remains the reference implementation.
Spark execution was performed locally with `local[2]`; this is not described
as a multi-node Spark cluster.

## Runtime

| Component | Recorded version / mode |
|---|---|
| Apache Spark | 4.1.4 |
| PySpark | 4.1.4 |
| Execution profile | `local[2]` |
| Java | 17 |
| PyDeequ | 1.7.0 |
| Deequ | 2.0.18-spark-4.1 |
| Deequ dependency mode | Local JAR |

## Annual processing reconciliation

The recorded annual Spark execution covered all twelve monthly 2024 partitions.

| Measure | Records |
|---|---:|
| Input | 41,169,720 |
| Accepted | 41,155,980 |
| Rejected | 13,740 |
| Accepted + rejected | 41,169,720 |

The accepted and rejected records reconcile exactly to the input.
The output consists of 24 monthly Parquet files: twelve accepted and
twelve rejected partitions.

The execution report records `SUCCESS`, twelve processed months,
zero failed months, and zero skipped months.

[Annual Spark incremental execution report](../../reports/spark/incremental_pipeline/run_20261223T110841071956_1b9f51ad0277.json)

## Validation evidence

| Validation | Recorded result |
|---|---|
| Spark regression suite | 70/70 PASS |
| Spark vs DuckDB monthly parity | 12/12 months PASS |
| Annual accepted/rejected reconciliation | PASS |
| Deequ annual validation | 12/12 months PASS |
| Deequ constraint applications | 384 |
| Failed Deequ constraints | 0 |

### Cross-engine parity

The annual row-multiset comparison records twelve validated months,
matching annual input, accepted, and rejected totals, and passing
accepted/rejected multiset checks.

[Annual Spark–DuckDB row-multiset parity report](../../reports/spark/duckdb_comparison/annual_row_multiset_parity_2024_20261223T095859_475233Z.json)

The production parity report independently records twelve of twelve
months passing with zero failed or errored months.

[Production parity summary](../../reports/spark/production_parity/production_parity_all_20261223T121301.json)

### Deequ annual quality validation

The full-year local-JAR execution passed all twelve monthly partitions.
It evaluated 384 constraint applications and reported zero failed
constraints. Its reconciliation matched 41,155,980 accepted rows,
13,740 rejected rows, and 41,169,720 total rows.

[Full-year Deequ validation JSON](../../reports/spark/deequ/deequ_full_year_2024_20261223_192400_834_localjar_full_year.json)

[Full-year Deequ validation CSV](../../reports/spark/deequ/deequ_full_year_2024_20261223_192400_834_localjar_full_year.csv)

## Performance decision

**Decision: `DO_NOT_ADOPT_CACHE_OPTIMIZATION`.**

The recorded January benchmark found both tested cache strategies slower
than their corresponding baselines:

| Strategy | Baseline median | Cache median |
|---|---:|---:|
| Raw DataFrame | 28.810 s | 53.587 s |
| Classified DataFrame | 17.164 s | 22.253 s |

The benchmark is exploratory and covers January rather than a formal
annual cache-performance study. The existing production incremental
pipeline was therefore retained without cache adoption.

[Spark performance and optimization decision](../../reports/spark/performance/spark_optimization_decision_20261223T131202.md)

## Data publication boundary

The validated Spark Silver Parquet outputs remain in the local project
directory:

`data/silver/tlc/yellow_trips_2024_spark_incremental_v1/`

The local publication audit measured approximately 1.3 GB across
146 files. The directory is deliberately excluded from ordinary Git
publication. Consequently, its physical directory is not a valid
public GitHub file link.

The smaller execution, parity, Deequ, and performance reports are
versioned under `reports/spark/` and linked above. They provide
reviewable execution evidence without publishing the entire Silver
output directory.

## Related analytical products

- [Q2 2024 integrated Gold package](../../data/gold/nyc_mobility_services_q2_2024/)
- [Annual TLC 2024 Gold package](../../data/gold/tlc_annual_2024_v1/)
- [Spark performance documentation](performance/README.md)

## Interpretation and limitations

- Spark was executed locally with `local[2]`; no distributed cluster
  deployment is claimed.
- Parity evidence covers the documented annual partitions and tested
  row-level comparisons. It does not imply that all schema data types
  are identical across engines.
- Deequ results are tied to the recorded execution snapshot.
- Cache benchmark results are exploratory and should not be generalized
  to all months or future workloads.
- The Silver output directory is not publicly hosted in this repository.