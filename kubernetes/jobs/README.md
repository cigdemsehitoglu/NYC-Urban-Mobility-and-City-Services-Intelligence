# Kubernetes Jobs

## Existing integration-test Job

`incremental-etl-integration-test-job.yaml` currently runs the integration-test harness using `nyc-mobility-k8s-test:ci`.

It is useful for testing the container/Kubernetes contract, but it is **not** the real TLC ETL workload.

## Planned incremental ETL Job

`incremental-etl-job.yaml` will be authored after the application configuration and data/storage contract are complete.

It must define:

- immutable or run-specific image reference;
- explicit command/entrypoint for the real ETL;
- ConfigMap references for supported non-sensitive settings;
- Secret references only when genuinely required;
- input, scratch, and output volume mounts;
- non-root security context and read-only root filesystem;
- measured CPU/memory/ephemeral-storage requests and limits;
- `backoffLimit`, `activeDeadlineSeconds`, and cleanup behavior;
- labels for project, component, and run identification.

Start with one Job execution at a time. The manifest update and run-state behavior must be reviewed before parallel Jobs are allowed.

## Fixture-Based ETL Job

The synthetic-fixture Kubernetes Job is documented in [etl-fixture-job.md](etl-fixture-job.md). It runs the real ETL entrypoint against a three-row generated Parquet fixture; it is a Kubernetes integration proof, not the full 12-month TLC processing workload.