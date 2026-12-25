# Workflow, Board, Filters, and Reporting

## Recommended Kanban workflow

| Status | Meaning | Entry expectation | Exit expectation |
|---|---|---|---|
| Backlog | Identified but not selected | Clear summary and proposed outcome | Priority/dependencies reviewed |
| Selected | Ready to be worked | Ready criteria met | Owner starts work |
| In Progress | Active implementation/investigation | Scope and acceptance criteria agreed | Work and evidence prepared |
| In Review | Independent review/validation | Output exists; author self-check complete | Reviewer accepts or returns with findings |
| Done | Acceptance criteria met | Evidence link and limitations recorded | No known unaddressed acceptance failure |

Use a Blocked flag or a documented blocked reason. Keep workflow statuses simple. Configure status categories and transitions in the actual Jira project; this table is a recommendation only.

## Suggested board columns

`Backlog`, `Selected`, `In Progress`, `In Review`, `Done`.

## Useful saved filters (adapt field names to the Jira site)

- **Open portfolio work:** project = current project AND statusCategory != Done ORDER BY priority DESC
- **Snowflake pending:** project = current project AND labels in (snowflake, warehouse) AND statusCategory != Done
- **Power BI handoff:** project = current project AND labels in (powerbi) ORDER BY priority DESC
- **Evidence review:** project = current project AND labels in (evidence, reproducibility)
- **Documentation:** project = current project AND component = Documentation

These are examples, not guaranteed copy/paste filters if project key, field names, or permissions differ.

## Dashboard gadgets / metrics

1. Issue statistics by Epic or component.
2. Created vs resolved trend only after real Jira history exists.
3. Cumulative flow diagram for the configured Kanban board.
4. Filter results for pending Snowflake and Power BI tasks.
5. Pie chart by actual Jira status, not by the CSV's descriptive Evidence State.

## Reporting rules

- Do not report throughput or cycle-time trends before the project has actual issue history.
- Do not convert a pre-filled `Evidence State` into a historic Jira status.
- Separate completed technical evidence from Jira administrative work that is only prepared.
- Add report period and filter definition to screenshots used in the portfolio.
