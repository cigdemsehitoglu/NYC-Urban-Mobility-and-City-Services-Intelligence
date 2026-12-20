# Data Management

## Project
NYC Urban Mobility & City Services Intelligence

## Purpose
This directory stores the source datasets and analytical data layers used by the project.

## Observation Period
2024-04-01 to 2024-06-30 (91 calendar days).

## Data Sources
1. NYC Taxi and Limousine Commission (TLC)
2. NYC Open Data - 311 Service Requests
3. NOAA National Centers for Environmental Information (NCEI)

## Data Architecture

| Layer | Purpose |
|---|---|
| Bronze | Source-preserved and source-side aggregated extracts |
| Silver | Standardized, cleaned and validated datasets |
| Gold | Business-ready analytical datasets |
| Samples | Small development and testing samples |

## Resource Strategy
Full TLC and 311 raw archives are not downloaded.
Server-side filtering and aggregation are used to reduce transfer size.

## Data Governance
- Preserve source extracts.
- Record source provenance and extraction logic.
- Maintain file sizes, row counts and SHA-256 checksums.
- Never overwrite original files without authorization.
- Keep credentials outside version control.
- Document quality issues instead of silently deleting records.

## Current Status
Six Bronze source files have been downloaded.
Formal Bronze validation is pending.
Silver and Gold transformations are pending.
