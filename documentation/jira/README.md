# Jira Delivery Design — NYC Urban Mobility & City Services Intelligence

**Package type:** Jira project and backlog design, ready for administrator review and controlled CSV import  
**Project name:** NYC Urban Mobility & City Services Intelligence  
**Suggested project key:** `NYCM` (availability must be checked in the target Jira site)  
**Recommended delivery model:** Kanban, with no fabricated sprint dates or assignees

## 1. What this Jira project is for

Use Jira to manage delivery work, evidence, dependencies, quality gates, and the remaining portfolio handoff. It should make the engineering lifecycle visible from source acquisition through Bronze/Silver, Gold, quality validation, analytics, warehouse validation, documentation, and Power BI.

The Jira project is a work-management layer. It is not the data platform, a data catalog, or proof that a cloud task ran. Each issue should point to a local report, code path, or documentation page where possible. Do not attach credentials, raw personal data, private keys, DPAPI files, access tokens, or unredacted account material.

## 2. Project facts this backlog is designed around

| Area | Evidence-backed project context |
|---|---|
| Annual TLC Bronze | 12 monthly Parquet files; 41,169,720 input rows |
| DuckDB Silver | 41,155,980 accepted; 13,740 rejected |
| Spark Silver | 12/12 monthly partitions; same accepted/rejected totals; row-multiset parity and physical Parquet validation passed |
| Annual TLC Gold | 41,155,924 in-scope 2024 trips; 56 accepted out-of-year exceptions retained separately; four annual facts reconcile to the in-scope population |
| Q2 integrated Gold | 7 tables; 22,285 total table rows; 311 and NOAA scope is Q2 2024 only |
| Deequ | 12/12 monthly PASS; 32 constraints/month; 384 applications; zero failures |
| dbt | 14 models: 7 staging, 4 intermediate, 3 marts; 7 declared sources |
| BigQuery | dbt debug and compile PASS; 35/35 tests PASS; stored failures 0; mart counts 91/545/261; no dbt run/build in this validation |
| Snowflake | Role-scoped key-pair authentication PASS and local dbt parse PASS; no Snowflake dbt debug/compile/test/run/build completed |
| R Analytics | Base R and advanced diagnostic analysis completed; inferential results are observational and limitations remain |
| Power BI | Final planned phase; not yet implemented |

These values are the 2026-12-23 verified project snapshot. If an artifact changes, update the evidence link and date instead of silently changing historical results.

## 3. Questions Jira should answer

1. What workstreams make up the project, and what is the current delivery state of each?
2. Which acceptance criteria demonstrate that a work item is complete?
3. Which tasks depend on earlier data, quality, modeling, or documentation work?
4. Where is the evidence for each claimed result?
5. Which items are complete, merely prepared, or still pending?
6. What prevents Snowflake execution from being marked complete?
7. What must be true before Power BI is released?
8. Are credentials, cloud usage, scope, and observational limitations being handled safely?

The `Evidence State` column in the CSVs is descriptive portfolio metadata. It is not a claim that Jira statuses or issues already exist.

## 4. Recommended project structure

### Epics

1. Project Governance & Source Lineage
2. Bronze and Silver Data Engineering
3. Gold Modeling & Data Quality
4. R Analytics & Statistical Interpretation
5. dbt & Warehouse Validation
6. Documentation, Power BI & Portfolio Release

### Issue types

- **Epic:** cross-functional delivery workstream.
- **Task:** bounded implementation, validation, or documentation work.
- **Bug:** use only for a reproducible defect with steps and expected/actual behavior.
- **Spike:** time-boxed investigation that ends with a decision or evidence artifact.
- **Story:** optional; use only when there is a clear user/business outcome. The supplied backlog uses Tasks under Epics to stay portable.

### Components

`Project Governance`, `Source & Lineage`, `DuckDB ETL`, `Spark ETL`, `Gold Model`, `Data Quality`, `R Analytics`, `dbt`, `BigQuery`, `Snowflake`, `Power BI`, `Documentation`.

### Labels

Use concise labels for cross-cutting search: `portfolio`, `scope`, `lineage`, `bronze`, `silver`, `gold`, `deequ`, `r-analytics`, `dbt`, `bigquery`, `snowflake`, `powerbi`, `documentation`, `security`, `reproducibility`.

## 5. Recommended workflow

`Backlog → Selected → In Progress → In Review → Done`

Use Jira's Blocked flag or a blocked reason field rather than creating a parallel status unless the Jira administrator needs one. Configure transitions, permissions, and required fields according to the actual Jira project template. Do not assume the workflow already exists.

Suggested priority meanings:
- **Highest:** blocks a release or threatens data/security integrity.
- **High:** required for a stage acceptance gate.
- **Medium:** important but not a hard dependency for the next milestone.
- **Low:** optional refinement.

## 6. Files in this package

| Path | Purpose |
|---|---|
| `README.md` | Project purpose, facts, questions, structure, and design |
| `README_TR.md` | Turkish setup and import instructions |
| `configuration/01_project_setup.md` | Suggested project settings and initial configuration |
| `configuration/02_workflow_and_reporting.md` | Workflow, board, filters, and reporting |
| `configuration/03_components_labels_fields.md` | Components, labels, and optional custom fields |
| `configuration/04_definition_of_ready_done.md` | Ready/Done and evidence acceptance rules |
| `backlog/jira_epics.csv` | Epic import sheet |
| `backlog/jira_work_items.csv` | Task import sheet |
| `backlog/epic_work_item_map.csv` | Post-import Epic-to-Task linking map |
| `backlog/acceptance_criteria_register.csv` | Acceptance criteria register |
| `design/project_questions_and_metrics.md` | What the project board and reports should answer |
| `templates/task_template.md` | Standard task template |
| `templates/bug_template.md` | Reproducible defect template |
| `templates/spike_template.md` | Investigation template |
| `evidence/evidence_traceability.csv` | Evidence paths and claims supported |
| `PACK_MANIFEST.json` | File inventory, byte sizes, and SHA-256 checksums |

## 7. Safe import sequence

1. Confirm the Jira project key is available; `NYCM` is only a suggestion.
2. Create the intended Jira project and configure issue types/components/workflow.
3. Import `backlog/jira_epics.csv` first. Map `Issue Type`, `Summary`, `Epic Name`, `Description`, and `Priority` where supported.
4. Import `backlog/jira_work_items.csv` second. Map the common fields plus `Labels`, `Components`, and `Proposed Epic` if your importer supports a custom field. If not, leave `Proposed Epic` unmapped and use `epic_work_item_map.csv` to link issues manually after import.
5. Do not map `Evidence State` to Jira's native Status field unless you deliberately review and approve each transition. It is a snapshot label, not proof of an existing Jira state.
6. Review duplicate detection, field mapping, line breaks, priorities, and component names before confirming the import.
7. Record actual Jira issue keys and links in a separate site-specific register after import. No issue keys are fabricated in this package.

Jira Cloud and Data Center CSV import screens and field names can differ by site configuration. Treat the mapping as a controlled import plan, not a guarantee that every optional field is pre-created.

## 8. Portfolio evidence and security rules

- Point to reports and scripts using project-relative paths; do not paste secrets or credential contents.
- Keep full-year TLC separate from Q2-only 311/NOAA integration.
- Do not claim Snowflake model execution: only key-pair authentication and local parse are currently evidenced.
- Do not claim Power BI delivery until the PBIX, report screenshots, and reconciliation checks exist.
- Do not infer causality from observational taxi, 311, or weather data.
- Preserve original run reports and date-stamped output directories.

## 9. Completion boundary

This is a **Jira design and import package**. It does not create a Jira project, import issues, assign people, create sprints, or call the Jira API. Those actions must be performed in the user's Jira site after review.
