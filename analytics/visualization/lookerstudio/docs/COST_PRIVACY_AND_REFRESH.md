# Cost, privacy and refresh controls

- The local export uses project `.venv` DuckDB and reads Parquet only. It does not call BigQuery, Snowflake or another external service.
- Data Studio CSV File Upload is described by Google as free. Current documented limits: 100 MB per file/dataset, 2 GB total per user and 100 uploads per dataset per day. Feature availability can be gradual.
- CSV upload appends rows; it does not merge or deduplicate. Do not upload a full refreshed snapshot into the same dataset unless you intentionally want an append and have a deduplication design.
- BigQuery direct connection is optional; query billing applies to the billing project. Check billing/quotas before use.
- Share reports only with intended recipients. Do not upload credentials or raw trip-level data. The included datasets are curated aggregates from public TLC/city sources, but published report visibility still needs review.
- Keep source extracts under versioned run folders and record SHA-256. Do not overwrite previous exports.
