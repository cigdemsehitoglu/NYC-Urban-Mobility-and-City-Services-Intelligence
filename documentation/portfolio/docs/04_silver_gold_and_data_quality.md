# Silver, Gold, and Data Quality Controls

## Silver implementations

The project includes two independent Silver paths:

- **DuckDB Silver**: incremental full-year 2024 processing; accepted 41,155,980 and rejected 13,740.
- **Spark Silver**: incremental processing of all 12 months; same counts; row-multiset parity and physical Parquet validation passed.

The Spark annual output contains 24 accepted Parquet files across the monthly partitions. Downstream analytics consume validated Silver/Gold outputs read-only.

## Annual TLC Gold

Annual Gold was independently validated after build with 44/44 checks passing. The annual scope is based on 2024 pickup date. Timestamp/date mismatch checks were zero. The 56 accepted out-of-year records are preserved in `exception_tlc_out_of_scope_2024.parquet`, rather than silently discarded.

Four fact table trip-count totals each equal 41,155,924. The Gold documentation closeout recorded:

- `README.md` SHA-256: `3CB1C7AA1DE68883C654BF026CAB9C8073CBF151D681574E1009C85108D54A79`
- `data_dictionary.csv` SHA-256: `9D9406B54A9B0CEA0F769E06638B538C8D74F677664896484B20083FC6DAF185`
- `model_contracts.json` SHA-256: `9FAEA742432582AC80FA15486DEC13659821FE3E33CA9A76CC7826EE125FE12B`

These hashes identify the validated closeout artefacts as of the recorded run; regenerate them if those files are intentionally changed.

## Deequ annual validation

- 12/12 months PASS.
- 32 constraints per month.
- 384 constraint applications in total.
- 0 failures.
- The runner uses the verified local Deequ JAR rather than `spark.jars.packages`.

Do not rerun simply to reproduce the same result; preserve the report outputs as evidence.

## Data-quality interpretation

- **Rejected rows** are records that failed the implemented Silver acceptance rules; preserve reject reasons and counts.
- **Negative fare anomalies** are not automatically invalid. A previous Bronze zone snapshot showed 17 source-origin negative fare anomalies; an annual advanced analysis counted 730,965 rows with negative fare values retained for investigation. These are different snapshots/definitions and should not be conflated.
- **311 closure metrics** use a creation-cohort framing where defined; same-day resolution is not treated as the only valid closure interpretation.
- **Unknown/uncoded values** should be documented explicitly. Raw payment codes remain raw where a verified lookup is not applied.

## Validation principle

Every reported PASS should be accompanied by its report path, date/time, population, and rule set in the project's evidence register. A test suite PASS does not imply that every source-data limitation has been eliminated.
