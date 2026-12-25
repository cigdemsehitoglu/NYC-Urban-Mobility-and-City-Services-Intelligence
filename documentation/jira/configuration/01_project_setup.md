# Jira Project Setup

## Suggested configuration

| Setting | Recommendation | Notes |
|---|---|---|
| Project name | NYC Urban Mobility & City Services Intelligence | Match portfolio title |
| Project key | `NYCM` (candidate only) | Check site availability before creation |
| Project type | Jira Software Kanban | Continuous delivery and evidence-driven work; no sprint dates assumed |
| Template | Company-managed or team-managed according to site governance | Do not choose until admin permissions and reporting needs are known |
| Board | Kanban board for the project | Use the recommended workflow in the companion guide |
| Issue hierarchy | Epic → Task | Keep supplied CSV import portable |
| Components | See `03_components_labels_fields.md` | Create only components used by the backlog |
| Versions/releases | Optional | Do not invent release dates or version names |

## Project description

A reproducible 2024 NYC Yellow Taxi data engineering and analytics portfolio. The project includes full-year TLC ingestion and Silver/Gold modeling, Q2-only 311 and NOAA integration, data-quality contracts, R analytics, dbt modeling, comparative BigQuery/Snowflake validation, and a planned Power BI presentation layer.

## Project avatar / category

Optional. Use a neutral NYC mobility icon only if one is available with appropriate rights. Do not use official city seals or imply city sponsorship.

## Permissions and access

- Limit project administration to designated administrators.
- Grant edit access to maintainers and read access to reviewers as appropriate.
- Keep credentials and raw restricted data outside Jira.
- Avoid exposing cloud account identifiers beyond what is operationally necessary; use the sanitized evidence description in issue content.

## Initial setup checklist

- [ ] Confirm project key availability.
- [ ] Confirm Jira project template and admin rights.
- [ ] Create the project.
- [ ] Configure issue types and workflow.
- [ ] Create components and label conventions.
- [ ] Import Epics.
- [ ] Import Tasks.
- [ ] Link Tasks to Epics using the mapping sheet.
- [ ] Review priorities, initial status, and ownership in Jira itself.
- [ ] Record created issue keys in a site-specific tracker.
