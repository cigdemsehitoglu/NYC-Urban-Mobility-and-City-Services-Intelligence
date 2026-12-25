# Jira Questions, Metrics, and Ownership Design

## Questions Jira should answer

| Question | Jira object / report | Evidence expectation |
|---|---|---|
| What are the major delivery streams? | Epics and Epic component | Six proposed Epics |
| What is actively being worked? | Kanban board | Real statuses maintained in Jira after project creation |
| What is blocked? | Blocked flag / Blocked Reason | Explicit dependency or decision |
| What remains before Power BI? | Power BI label/component filter | Semantic model, visuals, reconciliation, release tasks |
| What remains before Snowflake can be called validated? | Snowflake component filter | Cost-reviewed debug/compile/test evidence, if approved and executed |
| Which results are evidence-backed? | Evidence Path + review checkbox | Timestamped report or artifact |
| Are 2024 annual and Q2 domains separated? | Data Period and Data Grain | Acceptance criteria and model contracts |
| Is work completed or only prepared? | Evidence State (custom, descriptive) | Distinguish prepared drafts from published system records |

## Recommended dashboard KPIs

Do not pre-populate these with invented values. Once Jira is in use, calculate from actual issues:

- Open issues by Epic.
- Work in progress by component.
- Blocked work count and aging.
- Accepted work vs total scoped issues.
- Work with evidence link but without reviewer confirmation.
- Pending release gates: Snowflake, Power BI, portfolio security review.

## Ownership model

Use roles rather than invented people:

- Project owner: approves scope and priority.
- Data engineering owner: Bronze/Silver/Gold implementation.
- Data quality reviewer: contracts, reconciliations, exceptions.
- Analytics owner: R analysis and interpretation.
- Analytics engineering owner: dbt and warehouse targets.
- BI owner: Power BI semantic model and report.
- Documentation reviewer: Jira/Confluence accuracy and security.

Assign real users only after the project exists and access has been approved.
