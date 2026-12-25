# Confluence Knowledge Base — NYC Urban Mobility & City Services Intelligence

**Package type:** Confluence information architecture and complete page drafts  
**Suggested space name:** `NYC Mobility Intelligence` (space key must be chosen/confirmed in the actual Confluence site)  
**Home page:** `00_Home.md`  
**Page design:** one landing page plus focused technical pages, decision records, and operating guidance

## 1. Purpose

This knowledge base explains what the project does, how data moves through the platform, how each layer is validated, what analysis can and cannot conclude, and which platform stages remain open. It is designed for a reviewer who has not followed the development conversations and needs a self-contained explanation backed by traceable artifacts.

Confluence is the explanatory system of record. Jira tracks work, owners, priorities, and acceptance. The same evidence paths may be referenced from both, but they serve different purposes.

## 2. Project snapshot to be documented

- Annual NYC Yellow Taxi 2024 Bronze: 12 monthly Parquet files; 41,169,720 input rows.
- DuckDB Silver: 41,155,980 accepted, 13,740 rejected.
- Spark Silver: same accepted/rejected totals, 12/12 months, row-multiset parity and physical Parquet validation passed.
- Annual TLC Gold: 41,155,924 in-scope 2024 trips plus 56 separately retained out-of-year exceptions; four fact tables reconcile.
- Q2 integrated Gold: seven tables, 22,285 rows; 311 and NOAA integration is Q2-only.
- Deequ: 12/12 monthly PASS, 32 constraints/month, 384 applications, zero failures.
- R Analytics and Advanced R Analytics: completed with observational/statistical limitations disclosed.
- dbt: 14 models (7 staging, 4 intermediate, 3 marts), seven declared sources.
- BigQuery: debug and compile PASS; 35/35 tests PASS; mart rows 91/545/261; no dbt run/build in the validation execution.
- Snowflake: role-scoped key-pair authentication PASS and local dbt parse PASS; remote dbt debug/compile/test/run/build not completed.
- Power BI: planned final delivery phase; not yet implemented.

## 3. Questions the Confluence space must answer

1. What business/technical problem does this project address, and what is in scope?
2. Which data sources are used, over what period, at what grain, and with what provenance?
3. How do Bronze, Silver, and Gold layers connect?
4. Why are annual TLC and Q2-only 311/NOAA domains kept separate?
5. What validation proves DuckDB/Spark parity and annual Gold reconciliation?
6. What do Deequ and dbt validate, and what do their results actually mean?
7. Which analytical findings are robust descriptions, and which are limited by model assumptions or observational design?
8. What is genuinely validated on BigQuery versus Snowflake?
9. What risks, cost constraints, and governance decisions shape the next steps?
10. What must Power BI deliver before the portfolio is considered complete?
11. How can another engineer reproduce, audit, and inspect the artifacts?

## 4. Recommended page tree

| Order | Page | Main question answered |
|---|---|---|
| 00 | Home | What is the project and where should I start? |
| 01 | Project Overview & Scope | What is the problem, scope, and intended audience? |
| 02 | Architecture & Data Flow | How does data move from source to consumption? |
| 03 | Source Inventory & Provenance | Which sources, periods, grains, and lineage identifiers are used? |
| 04 | Bronze and Silver Engineering | How are raw inputs ingested and accepted/rejected? |
| 05 | Gold Data Products | What do the annual and Q2 Gold models represent? |
| 06 | Data Quality & Validation | Which contracts and checks support the data? |
| 07 | R Analytics & Findings | What patterns were observed and what are the limitations? |
| 08 | dbt Model Layer | What are the 14 models and three mart contracts? |
| 09 | BigQuery Validation | What was actually tested in BigQuery? |
| 10 | Snowflake Status & Cost Gate | What is verified on Snowflake and what remains? |
| 11 | Warehouse Comparison | How do evidence levels differ by target? |
| 12 | Governance, Risks & Decisions | What has been decided and what must not be overstated? |
| 13 | Power BI Handoff | What must the final BI layer contain? |
| 14 | Runbook & Reproducibility | Where are outputs and how can results be inspected? |
| 15 | Evidence Register | Where is the evidence for every material claim? |

## 5. Files in this package

- `README.md` — information architecture and package map.
- `README_TR.md` — Turkish setup and publishing instructions.
- `pages/` — 16 complete Markdown page drafts, in suggested parent/child order.
- `metadata/page_tree.csv` — page hierarchy, title, file, and purpose.
- `metadata/question_answer_matrix.csv` — project questions, page answers, evidence anchors, and boundaries.
- `metadata/evidence_matrix.csv` — traceability map from claims to evidence locations.
- `templates/standard_technical_page.md` — consistent page template.
- `templates/decision_record.md` — decision log template.
- `templates/data_product_contract.md` — data product and mart contract template.
- `templates/release_note.md` — release/update template.
- `PACK_MANIFEST.json` — file inventory and SHA-256 hashes.

## 6. Publishing sequence

1. Confirm or create the intended Confluence space; choose its real space key.
2. Publish `pages/00_Home.md` first as the space home/landing page.
3. Create the remaining pages in numerical order as child pages beneath Home or their logical parent.
4. Update links using the actual page titles/URLs generated by Confluence.
5. Apply labels consistently: `nyc-mobility`, `data-engineering`, `data-quality`, `analytics`, `dbt`, `bigquery`, `snowflake`, `power-bi`, `governance`.
6. Review code formatting, tables, Mermaid (if added later), and page permissions.
7. Add actual page URLs to the space register after publication. Do not fabricate page IDs or links.

Markdown import behavior depends on the Confluence edition and available import tools. If native Markdown import is unavailable, paste each page's Markdown content into a new page and convert headings/tables/code blocks using the editor. This package does not call Confluence or publish pages.

## 7. Page quality and governance rules

- Each page states its purpose, questions answered, evidence, and limitations.
- Every data metric states its period and grain.
- Annual TLC is never conflated with Q2-only 311/NOAA integration.
- BigQuery and Snowflake statuses are reported separately.
- Snowflake key-pair credentials and all secrets remain outside Confluence.
- Statistical associations are not represented as causal effects.
- Any new execution updates the evidence register with date, report path, and exact validation scope.
