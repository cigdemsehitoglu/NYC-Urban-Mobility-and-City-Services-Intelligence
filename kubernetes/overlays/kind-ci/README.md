# kind-ci Kustomize Overlay

## 1. Purpose

This directory contains the executable Kustomize overlay used by the
ephemeral GitHub Actions Kind integration-testing environment.

It references the reusable Kubernetes Base through `../../base`.

The overlay is designed for isolated integration testing, not production
ETL deployment.

## 2. Rendered Resources

The current Base contains six Kubernetes resources:

- Namespace.
- ResourceQuota.
- LimitRange.
- Dedicated ETL ServiceAccount.
- Synthetic ETL fixture ConfigMap.
- Incremental ETL fixture Job.

Render the configuration with:

`kubectl kustomize kubernetes/overlays/kind-ci`

The current overlay references the Base without additional patches.
Environment-specific modifications should be introduced as explicit
Kustomize patches rather than silently changing shared Base behavior.

## 3. ETL Fixture Execution

The fixture Job uses two container stages:

1. An init container creates a synthetic TLC January 2024 Parquet source.
2. The ETL container executes the actual incremental TLC ETL pipeline.

The workload uses:

- `/workspace` for synthetic source and Silver output.
- `/scratch` for DuckDB temporary files.
- `/tmp` for temporary runtime files.

The fixture uses a small synthetic dataset. It does not copy or modify
the real annual Bronze or Silver datasets.

## 4. Container Configuration

The ETL image is built from `docker/kubernetes/etl.Dockerfile`.

The CI workflow builds and loads the image into Kind using the local
image reference `nyc-mobility-etl:ci`.

The Kubernetes workload uses `imagePullPolicy: Never`, so it does not
require an external container registry.

## 5. Security and Resource Governance

The workload uses:

- Non-root UID/GID 10001.
- Read-only container root filesystems.
- No privilege escalation.
- All Linux capabilities dropped.
- RuntimeDefault seccomp.
- Disabled automatic ServiceAccount token mounting.
- ResourceQuota and LimitRange controls.
- Restricted Pod Security Admission.

## 6. Storage Boundaries

The local object-store contract tests run independently in CI.

The Kubernetes fixture Job does not currently integrate a cloud
object-storage provider or external object-transfer mechanism.

The local object-store adapter must not be described as a deployed
cloud storage integration.

## 7. Validation Boundary

Local Kustomize rendering and YAML parsing validate configuration
structure, but do not prove successful Kubernetes API admission or
workload execution.

The GitHub-hosted Kind workflow is responsible for validating:

- Kubernetes server-side dry-run.
- Resource governance admission.
- Pod Security Admission.
- Integration-test Job execution.
- Synthetic ETL fixture Job execution.
- Job and Pod diagnostics.

A successful CI run will provide runtime evidence for these checks.
