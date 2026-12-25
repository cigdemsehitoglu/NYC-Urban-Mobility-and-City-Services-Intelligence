# Snowflake Status and Cost Gate

## Verified connection context

- Account identifier used by the key-pair test: `WKMIPQT-ZK38613`
- Role: `NYC_DBT_ROLE`
- Database: `NYC_MOBILITY`
- Requested schema: `DBT_STAGING`
- Intended dbt schemas: `DBT_STAGING`, `DBT_INTERMEDIATE`, `DBT_MARTS`
- dbt Core: 1.12.8
- Snowflake adapter: 1.12.6
- Profile warehouse: `COMPUTE_WH`

## Completed

- New role-scoped key pair was registered and shown ACTIVE.
- Connection-only test: **PASS**.
- No warehouse parameter supplied to the connection test.
- SQL statements executed by connection test: 0.
- Warehouse start requested by connection test: NO.
- Local `dbt parse`: **PASS** from the correct `dbt/` project directory; Snowflake adapter registered.

## Not completed

Snowflake `dbt debug`, `dbt compile`, `dbt test`, `dbt run`, and `dbt build` have not been completed. No Snowflake transformation writes are evidenced.

## Questions answered

- Does key-pair authentication work for the intended role? Yes, connection-only test PASS.
- Has dbt parsed the project using the Snowflake adapter? Yes, local parse PASS.
- Have remote Snowflake models/tests been executed? No.
- What is the compute-cost boundary? The profile specifies `COMPUTE_WH`; query-generating commands may start compute and incur charges.

## Cost gate

Before remote `dbt debug` or tests, review the profile, warehouse auto-resume/auto-suspend settings, and cost acceptance. Do not state absolute zero cost. Do not execute `dbt run/build` or mart-count SQL without separate approval.

## Security

Never publish the `.p8` private key, DPAPI blob, passphrase, token, or local secret location. Report only the authentication outcome and non-secret role scope.
