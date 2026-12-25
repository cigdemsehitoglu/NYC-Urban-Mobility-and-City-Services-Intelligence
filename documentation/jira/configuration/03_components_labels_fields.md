# Components, Labels, and Optional Fields

## Recommended components

| Component | Scope |
|---|---|
| Project Governance | Scope, decisions, security, portfolio release |
| Source & Lineage | Source manifest, provenance, raw inventory |
| DuckDB ETL | DuckDB Silver implementation and validations |
| Spark ETL | Spark Silver and distributed validation |
| Gold Model | Annual TLC and Q2 integrated Gold |
| Data Quality | Deequ contracts, reconciliation, exception policy |
| R Analytics | Base R and advanced diagnostics |
| dbt | Model structure, sources, contracts, tests |
| BigQuery | GCP warehouse validation |
| Snowflake | Key-pair auth, profile, future warehouse validation |
| Power BI | Semantic model and report layer |
| Documentation | Jira, Confluence, README, runbooks |

Create only the components you intend to maintain. If the Jira plan or project type does not support components, use labels consistently.

## Label conventions

Use lowercase, hyphen-separated labels. Suggested families:

- Workstream: `governance`, `lineage`, `bronze`, `silver`, `gold`, `analytics`, `warehouse`, `powerbi`, `documentation`.
- Technology: `duckdb`, `spark`, `deequ`, `r`, `dbt`, `bigquery`, `snowflake`.
- Cross-cutting: `security`, `reproducibility`, `evidence`, `scope-control`, `cost-review`.

Avoid labels that encode volatile status (e.g. `done`) unless they are intentionally maintained as portfolio tags.

## Optional custom fields

| Field | Type | Use |
|---|---|---|
| Evidence State | Select list | Descriptive snapshot: `Completed`, `Prepared`, `Pending`, `Not Started` |
| Evidence Path | URL or text | Project-relative artifact path or approved repository URL |
| Acceptance Evidence Reviewed | Checkbox | Reviewer confirms that evidence supports the criteria |
| Blocked Reason | Paragraph | Why work cannot proceed |
| Data Period | Text | e.g. `2024-01-01 to 2024-12-31` or `Q2 2024` |
| Data Grain | Text | Trip, daily, hourly, zone-daily, borough-daily, etc. |

If optional fields are not configured, leave them unmapped on CSV import. Do not create a custom field solely to import an optional column if it adds maintenance with little value.

## Important mapping note

`Proposed Epic` in the work-item CSV is a human-readable Epic name for linking after import. It is not assumed to match a native `Epic Link` or `Parent` field in every Jira version. Use the mapping CSV after actual Epic keys are generated.
