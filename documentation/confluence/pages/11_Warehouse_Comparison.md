# Warehouse Comparison — BigQuery and Snowflake

The architecture direction is Snowflake as the intended primary warehouse and BigQuery as the comparative validation target. Evidence depth is not symmetrical.

| Validation item | BigQuery | Snowflake |
|---|---|---|
| Authentication / connection | dbt debug PASS | Connection-only key-pair test PASS |
| Local dbt parse | Passed through compile flow; no separate parse claim needed | PASS |
| dbt compile | PASS | Not executed |
| dbt tests | 35/35 PASS | Not executed |
| Mart row counts | 91 / 545 / 261 verified | Not queried |
| dbt run/build in the stated 2026-12-23 validation | Not executed | Not executed |
| Warehouse start in connection-only test | Not applicable to this result | No warehouse start requested |

## Questions answered

- Which target has complete dbt test evidence?
- What was verified on Snowflake without starting a warehouse?
- What is still needed for a fair target comparison?
- Why must warehouse statuses be described independently?

## Next comparison gate

Only after compute cost review and approval, run an agreed Snowflake validation sequence and save timestamped results. Compare adapter compatibility, source resolution, model compilation, test outcomes, and mart counts. Do not compare performance unless runs use controlled, comparable warehouse sizes and settings.
