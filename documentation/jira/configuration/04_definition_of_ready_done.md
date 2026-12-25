# Definition of Ready and Definition of Done

## Definition of Ready

A task is ready when:

- The outcome and scope are written in plain language.
- The relevant data period and grain are identified.
- Dependencies and required access are known.
- Acceptance criteria are testable.
- The output/evidence location is identified or will be created.
- Security and cost implications are identified.
- The task can be reviewed without relying on undocumented chat context.

## Definition of Done

A task is done when:

- All acceptance criteria pass or any accepted exception is documented.
- The code, report, or decision artifact exists at the stated path.
- Reconciliation and data-quality boundaries are stated.
- A reviewer can reproduce or inspect the result.
- Actual platform execution is distinguished from local parsing or configuration checks.
- No secret or sensitive credential material is present in the issue or attachment.
- Evidence register and relevant README/Confluence page are updated.

## Special evidence rules for this project

- BigQuery `35/35 PASS` is the 2026-12-23 dbt validation result. It does not imply `dbt run/build` occurred during that validation.
- Snowflake has key-pair authentication and local `dbt parse` PASS. Do not mark Snowflake `dbt debug`, `compile`, `test`, `run`, or `build` as complete.
- Annual TLC Gold has 41,155,924 in-scope trips and 56 retained out-of-year exceptions.
- Q2 311 and NOAA data are not annual coverage.
- Negative fare anomalies are not universally invalid by default.
- A statistically significant observational coefficient is not a causal impact estimate.
- Power BI remains pending until a PBIX/report and reconciliation evidence exist.
