# Confluence Publishing Guide

## Recommended order

1. Create/select the real Confluence space and verify who can publish.
2. Set `pages/00_Home.md` as the parent or space home.
3. Publish pages 01–15 in numerical order as children.
4. Use `metadata/page_tree.csv` to preserve order and parent relationship.
5. Use `metadata/question_answer_matrix.csv` to test topic coverage.
6. Use `metadata/evidence_matrix.csv` to check every material claim.
7. Replace relative Markdown links with actual Confluence page links after creation.
8. Add labels: `nyc-mobility`, `data-engineering`, `data-quality`, `analytics`, `dbt`, `bigquery`, `snowflake`, `power-bi`, `governance`.
9. Review page permissions and remove any accidental secrets or sensitive logs.
10. Record actual URLs and publication dates in a site-specific page register.

## If Markdown import is unavailable

Create a Confluence page, paste the content from each Markdown file, then format headings, tables, code blocks, and links with the editor. Do not paste the raw contents of credential/config files into a page.

## Page acceptance checklist

- [ ] Title and parent are correct.
- [ ] Time period and grain are visible.
- [ ] Numeric results match the evidence register.
- [ ] BigQuery and Snowflake status is not conflated.
- [ ] The page states what was not tested where relevant.
- [ ] Links resolve to the intended page or project path.
- [ ] No secrets or private identifiers are exposed.
- [ ] Page is reviewed before publication.
