# Source Inventory and Provenance

## Sources and periods

| Source | Coverage used | Typical grain | Role |
|---|---|---|---|
| NYC TLC Yellow Taxi | Jan–Dec 2024 | Trip-level monthly Parquet | Primary annual mobility population |
| NYC 311 service requests | Q2 2024 | Request-level source, modeled daily/borough | City-services context |
| NOAA station observations | Q2 2024 | Daily weather observations | Weather context; station-specific proxy |

## Authoritative provenance register

The local source register is `data/bronze/source_manifest.csv`. It is the source of truth for exact URLs, retrieval dates, hashes, row counts, and recorded source columns. Use that file when publishing exact acquisition metadata. Do not invent or infer missing source attributes.

## Questions answered

- What source files were used?
- What was each source's retrieval/provenance evidence?
- Which time window and grain apply?
- Which fields and identifiers support lineage?

## Provenance controls

- Retain source hashes and acquisition records.
- Distinguish original source data from transformed outputs.
- Keep rejected and out-of-scope populations visible.
- Use the actual source manifest for exact URLs/date values; do not hardcode unverified metadata in this page.
