# Apache Spark Engineering

## Project scope

This workstream introduces an independent Apache Spark processing layer
for the NYC Yellow Taxi 2024 monthly Parquet dataset.

The existing DuckDB incremental pipeline remains unchanged and serves
as the reference implementation for reconciliation.

## Runtime baseline

- Apache Spark: 4.1.4
- PySpark: 4.1.4
- Java: 17
- PyDeequ: 1.7.0
- Deequ Maven coordinate: 2.0.18-spark-4.1

## Source data

- 12 monthly Parquet files
- Observed annual input: 41,169,720 records
- Observed total compressed size: approximately 0.6454 GB
- Observed monthly schemas: identical
- Schema contract version: 1.0.0

## Engineering principles

1. Keep the DuckDB reference pipeline immutable.
2. Validate each monthly source schema independently.
3. Preserve the distinction between rejected records and accepted
   records requiring quality review.
4. Keep output versions immutable.
5. Publish manifests only after output validation succeeds.
6. Reconcile Spark output against verified DuckDB results.
7. Measure execution plans, shuffle, spill, and task metrics before
   claiming performance improvements.
8. Do not describe single-machine Spark execution as a multi-node cluster.

## Initial implementation status

- [x] Package directory structure
- [x] Initial source schema contract
- [x] Schema contract unit tests
- [ ] Spark runtime configuration
- [ ] Parquet ingestion
- [ ] Spark transformations
- [ ] Incremental output publication
- [ ] Deequ analyzers and verification
- [ ] Performance benchmarks
- [ ] DuckDB-to-Spark reconciliation
- [ ] GitHub Actions integration