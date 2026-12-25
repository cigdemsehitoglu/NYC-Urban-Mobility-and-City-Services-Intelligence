# ADR-002: Model the TLC ETL as a Kubernetes Job

- **Status:** Accepted
- **Date:** 2026-12-22

## Context

The TLC incremental ETL is a finite batch process. It reads monthly Parquet files, evaluates checksums, writes accepted/rejected outputs, updates a manifest, and exits with a status.

## Decision

Use a Kubernetes `Job` as the primary controller for the ETL execution. Use a single active execution initially because the current manifest and run-state files are shared mutable state and have not been designed for concurrent writers.

## Consequences

- Kubernetes exposes completion/failure state for the batch task.
- Retry behavior, active deadline, backoff, and cleanup can be configured explicitly.
- Logs and terminal status can be collected by CI.
- Concurrency must remain bounded until manifest locking and output isolation are reviewed.

## Deferred resources

- **CronJob:** only after a genuine recurring ingestion schedule is defined. A fixed 2024 dataset does not itself justify a recurring schedule.
- **Deployment/Service:** only for a real long-running API or service, such as a future ETL status endpoint.
- **StatefulSet:** not appropriate for the current one-shot batch workload.
