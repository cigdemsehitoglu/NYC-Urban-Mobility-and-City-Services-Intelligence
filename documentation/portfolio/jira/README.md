# Jira Backlog Import

`jira_import.csv` is a proposed backlog snapshot, not a record of existing Jira issues. No Jira project, issue key, sprint, assignee, or status is assumed.

## Import guidance

1. Select the intended Jira project in Jira's CSV import workflow.
2. Upload `jira_import.csv`.
3. Map `Issue Type`, `Summary`, `Description`, `Priority`, `Labels`, and `Components` to the corresponding Jira fields.
4. Review line breaks and acceptance criteria in Description before finalizing the import.
5. Set project-specific workflow status, sprint, assignee, and Epic hierarchy after import if required by the Jira configuration.

The CSV deliberately avoids invented issue keys, sprint dates, and unsupported parent references. Workstreams are represented by labels and component names so the file remains portable across Jira projects. A Jira administrator may convert them into native Epics/parent relationships after import.
