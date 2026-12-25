# Bronze and Silver Engineering

## Bronze input inventory

Twelve monthly 2024 TLC Parquet inputs contain 41,169,720 rows in total.

## Silver reconciliation

| Implementation | Accepted | Rejected | Monthly state |
|---|---:|---:|---|
| DuckDB | 41,155,980 | 13,740 | Full-year output |
| Spark | 41,155,980 | 13,740 | 12/12 monthly partitions validated |

Spark evidence includes row-multiset parity and physical Parquet validation. The two implementations are retained because independent reconciliation adds meaningful engineering evidence; this is not tool-count padding.

## Questions answered

- How many raw rows entered the pipeline?
- How are accepted and rejected records defined and tracked?
- Do DuckDB and Spark agree at the population level?
- What does the monthly Spark validation prove?

## Exception policy

A record's presence in a reject or anomaly output must be interpreted using its documented rule and context. Unusual or negative fare amounts are not automatically invalid. Preserve reason codes and source context for review.
