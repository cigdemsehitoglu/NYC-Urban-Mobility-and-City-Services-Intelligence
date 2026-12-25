# Fixture-Based TLC ETL Kubernetes Job

## Status

Manifest and local static contract validator are prepared. This workload has **not yet been executed in a Kubernetes cluster**. A successful local fixture-generator run is not Kubernetes execution evidence.

## Purpose

This Job proves that the actual `tlc_incremental_pipeline.py` application can run as a non-root container in the `nyc-mobility` namespace. It uses a tiny synthetic Parquet fixture, not the 12 monthly TLC source files.

## Pod flow

1. The `create-fixture` init container runs `scripts/etl/fixtures/create_tlc_k8s_fixture.py`.
2. The init container writes one three-row synthetic Parquet file into the shared `/workspace` `emptyDir` volume.
3. The `etl` application container starts using the image's real ETL entrypoint.
4. The ETL writes accepted/rejected Parquet outputs, manifest, and run log under the fixture output directory.
5. `/scratch` is a separate ephemeral volume for DuckDB temporary files; `/tmp` is a small memory-backed temporary volume.

## Configuration

`etl-fixture-configmap.yaml` supplies non-sensitive runtime paths and fixture-only DuckDB settings. No Kubernetes Secret is needed for this synthetic test. Do not put credentials or private keys into the ConfigMap.

## Security

Both containers run as UID/GID 10001, with a read-only root filesystem, no privilege escalation, all Linux capabilities dropped, and the RuntimeDefault seccomp profile. The Pod does not mount a service-account token.

## Resource limits

The current `128Mi` request / `512Mi` limit and the small `emptyDir` capacities are **fixture-smoke-test settings only**. They are not recommendations for the full 41-million-row TLC workload. Production-purpose sizing must follow measured Linux container execution and disk usage.

## Ephemeral storage and evidence

All three volumes are `emptyDir`; their contents disappear with the Pod. The CI workflow must collect the Job logs, manifest, run log, output counts, and any required fixture output before the Job/cluster is removed. This fixture Job is not a persistent data-processing deployment.

## Kustomize

The `overlays/kind-ci` Kustomization includes the fixture ConfigMap and fixture Job. The Namespace is created by the existing CI namespace step.
