# Agent and Contributor Instructions

## Project identity

Project: **NYC Urban Mobility & City Services Intelligence**
Repository: `nyc-urban-mobility-service-intelligence`

The project is a compact, reproducible data engineering and analytics MVP using three public sources: NYC Yellow Taxi, NYC 311 Service Requests, and NOAA daily weather.

## Fixed scope

- Study window: 2024-04-01 through 2024-06-30 inclusive (91 days).
- Taxi source: NYC Open Data dataset `rwwi-khbc`.
- 311 source: NYC Open Data dataset `erm2-nwe9`.
- Weather source: NOAA NCEI GHCND station `GHCND:USW00094728`.
- NOAA data types: `TMAX`, `TMIN`, `PRCP`.
- Use source-side filters and aggregation. Never download full trip-level or request-level archives for this MVP.
- The target metric is Yellow Taxi trip count, not all-city traffic.
- Modeling methods: mean baseline, LinearRegression, DecisionTreeRegressor; time-aware evaluation only.

## Architecture

1. Python extraction creates compact Bronze aggregates and provenance manifests.
2. Local PySpark standardizes Bronze into Silver.
3. Local PySpark creates Gold analytical tables.
4. Four validation modules and pytest tests check schemas, business rules, temporal coverage, and joins.
5. Advanced quality analysis profiles aggregate outputs and flags temporal/statistical anomalies.
6. Six Jupyter notebooks cover validation, advanced quality, two EDA areas, intelligence research, and model comparison.
7. R provides statistical comparisons and charts. BigQuery receives only small Gold tables.

## Required working practices

- Read the relevant stage README before editing that stage.
- Keep source URLs, dataset identifiers, extraction date, query window, row counts, file size, and transformation lineage.
- Use explicit schemas and deterministic transformations.
- Keep secrets in `.env`; never print or commit tokens.
- Do not commit large datasets, raw archives, credentials, notebook checkpoints, caches, or virtual environments.
- Do not delete, rename, or overwrite user-created files without explicit approval.
- Do not claim code, tests, API calls, tables, notebooks, or findings are complete unless executed and verified.
- Do not invent data-quality results, row counts, model scores, or statistical significance.
- Do not silently coerce unknown boroughs, missing weather, or absent groups to zero.
- Distinguish a missing observation from a verified zero.
- State whether a result is source-derived, transformed, inferred, or exploratory.
- Avoid causal wording for observational correlations.
- Explicitly document local single-machine Spark execution; do not imply a distributed cluster.

## Coding conventions

- Python code, comments, variable names, SQL, configuration keys, and technical documentation are in English.
- Keep functions small and testable; use structured logging rather than print-based operational logs.
- Use `pathlib` for filesystem paths.
- Use Parquet for intermediate analytical datasets.
- Validate API responses, HTTP status codes, pagination, expected fields, and date boundaries.
- Use retry/backoff for transient API failures and respect source rate limits.
- Put data rules in reusable validation modules rather than duplicating them across notebooks.
- Notebooks orchestrate analysis; production-style extraction and ETL logic belongs in `.py` modules.
- Fix random seeds where model reproducibility requires them.
- Never randomly shuffle temporal records for the final model test split.

## Definition of done for a stage

A stage is complete only when its code exists, its README commands are accurate, its outputs are generated, relevant tests pass, evidence is saved, and limitations are documented. Update the root README only after these conditions are met.
