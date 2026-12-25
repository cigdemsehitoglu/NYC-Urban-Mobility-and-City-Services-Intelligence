# Snowflake — Authentication and Local dbt Parse Record

**Status: Connection and local parse verified — 2026-12-23**

## Environment

| Setting | Value |
|---|---|
| Account identifier | `WKMIPQT-ZK38613` |
| Role | `NYC_DBT_ROLE` |
| Database | `NYC_MOBILITY` |
| Requested schema in connection check | `DBT_STAGING` |
| Intended dbt schemas | `DBT_STAGING`, `DBT_INTERMEDIATE`, `DBT_MARTS` |
| Warehouse configured in profile | `COMPUTE_WH` |
| dbt Core | 1.12.8 |
| dbt Snowflake adapter | 1.12.6 |
| Authentication method | Key-pair authentication |

A new key named `NYC_DBT_LOCAL_KEY` was registered and shown as `ACTIVE`, scoped to `NYC_DBT_ROLE`, with an expiry of 2027-01-22. The private key and passphrase remain local and are not part of this documentation package.

## Completed checks

### Key-pair connection check — PASS

The connection-only script reported:

- Account: `WKMIPQT-ZK38613`
- Role requested: `NYC_DBT_ROLE`
- Database/schema requested: `NYC_MOBILITY.DBT_STAGING`
- Warehouse parameter: not supplied
- SQL statements executed: 0
- Warehouse start requested: NO

The initial Windows ACL issues on the DPAPI passphrase file and `.p8` private key were corrected by granting the current Windows user read access to those individual files. Both files remained in place. Do not include ACL details, private key contents, or DPAPI material in public portfolio outputs.

### Local dbt parse — PASS

- Project directory: `dbt\`
- Profile directory: `config\dbt\snowflake_keypair`
- dbt Core: 1.12.8
- Registered adapter: `snowflake=1.12.6`
- Result: `DBT PARSE: PASS`
- Isolated target: `dbt\target\snowflake_keypair_parse_20261223_224817`

The first parse attempt used the repository root instead of the `dbt\` project directory and failed to locate `dbt_project.yml`. The corrected parse passed. The message about partial parsing not being available because no saved manifest existed was informational; dbt performed a full parse.

## Not completed — do not claim as done

| Operation | Status |
|---|---|
| `dbt debug` with Snowflake profile | Not completed; profile parsing initially stopped because `DBT_SNOWFLAKE_PRIVATE_KEY_PASSPHRASE` was not set in that process |
| `dbt compile` against Snowflake profile | Not executed |
| `dbt test` against Snowflake | Not executed |
| `dbt run` / `dbt build` on Snowflake | Not executed |
| Snowflake model writes | Not performed |
| Warehouse start by connection check | No |

## Cost and safety boundary

The profile contains `warehouse: COMPUTE_WH`. The connection-only test intentionally supplied no warehouse and executed no SQL. Local `dbt parse` is a local project operation. Do not infer from these checks that Snowflake compute was used. Conversely, future dbt tests or queries may start `COMPUTE_WH` and incur charges. Review the profile and intended execution plan before any warehouse-backed command.

## Portfolio wording

Recommended: “Implemented Snowflake key-pair authentication and validated dbt project parsing with a role-scoped credential. Snowflake warehouse model execution remains a planned validation step.”

Avoid: “Built and tested all dbt models in Snowflake” until a real Snowflake build/test run and its outputs exist.
