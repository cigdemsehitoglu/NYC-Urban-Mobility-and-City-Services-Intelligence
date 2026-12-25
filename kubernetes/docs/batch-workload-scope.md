# Kubernetes Batch Workload Scope

## Purpose

This project uses Kubernetes for finite ETL and integration-test workloads. It does not expose an HTTP application or a continuously running service. The Kubernetes design therefore focuses on `Job` resources and the supporting configuration, storage, security, and CI controls needed by batch processing.

## Implemented workload model

The `nyc-mobility` namespace contains two distinct workloads in the CI design:

| Workload | Image | Purpose |
|---|---|---|
| `incremental-etl-integration-test` | `nyc-mobility-k8s-test:ci` | Runs the incremental ETL failure/recovery test suite. |
| `incremental-etl-fixture` | `nyc-mobility-etl:ci` | Creates a synthetic Parquet input in an init container, then runs the actual incremental ETL application against that fixture. |

The ETL fixture workload is assembled by the Kustomize base at `kubernetes/base` and the `kind-ci` overlay at `kubernetes/overlays/kind-ci`.

The base manifests are kept byte-identical to the canonical manifests under `kubernetes/`. The ETL Kubernetes validator checks this condition to detect drift.

## Kubernetes concepts used

- **Namespace:** isolates project workloads and applies the Pod Security Admission `restricted` profile.
- **Job:** models finite test and ETL execution with bounded retries, deadline, and TTL cleanup.
- **Init container:** generates an isolated synthetic Parquet input before the ETL container starts.
- **ConfigMap:** supplies non-secret runtime settings such as project paths and DuckDB limits.
- **Volumes (`emptyDir`):** share the fixture workspace between containers and provide separate DuckDB scratch and temporary directories.
- **Resource requests and limits:** constrain the fixture workload. These values are for the small synthetic fixture only.
- **Pod/container security contexts:** use a non-root UID/GID, `RuntimeDefault` seccomp, no privilege escalation, a read-only root filesystem, and dropped Linux capabilities.
- **Kustomize:** composes the base resources and CI overlay without disabling Kustomize load restrictions.
- **kind:** provides an ephemeral Kubernetes cluster in the GitHub-hosted CI runner.
- **Kubeconform and API server dry-run:** validate schemas and admission/API compatibility before the workload is applied.

## Why several Kubernetes resource types are intentionally absent

| Resource | Reason it is not part of the current design |
|---|---|
| Deployment / ReplicaSet | The ETL process terminates; it is not a continuously running service. |
| Service / Ingress / Gateway | No network endpoint is exposed by these batch jobs. |
| HPA | Scaling a finite fixture Job horizontally is not an identified requirement. |
| CronJob | A recurring production schedule has not been defined for this portfolio workload. |
| PersistentVolumeClaim | The CI fixture is deliberately ephemeral and does not claim to persist production data. |
| Secret | The current fixture workload uses no cloud credentials or other secret values. |
| Project-specific RBAC | The Pods do not call the Kubernetes API; service-account token automount is disabled. |
| NetworkPolicy | The current fixture execution needs no runtime network access. Add a policy when a real network dependency is introduced and tested. |

These omissions are deliberate scope decisions, not unfinished placeholder manifests.

## Data lifecycle and production boundary

The ETL fixture Job uses synthetic input generated inside the Pod. Its workspace, DuckDB scratch space, and temporary directory are backed by `emptyDir` volumes. Those volumes are ephemeral and disappear with the Pod. The Job is configured with a TTL so completed test resources can be cleaned up.

The fixture proves that the real ETL entry point can run inside a constrained Kubernetes Pod. It does **not** prove that the full 12-month TLC dataset can be processed within the fixture resource limits, nor does it establish durable storage for accepted/rejected Parquet outputs.

A production-data Kubernetes workload requires additional, evidence-backed decisions before deployment:

1. A runtime source-data acquisition contract using immutable source versions, checksums, and explicit failure handling.
2. Durable input/output storage, such as a properly secured object-storage location or an appropriately managed persistent volume. The storage choice must match the eventual cloud architecture.
3. A tested output-retention and run-manifest strategy.
4. Cloud identity and secret handling without embedding credentials in images, manifests, or Git.
5. CPU, memory, scratch-space, and deadline sizing measured against representative full-size data.
6. Observability and recovery tests for storage, network, and partial-run failures.

The fixture's `128Mi` memory request, `512Mi` memory limit, `100m` CPU request, `500m` CPU limit, and `256Mi` ephemeral workspace/scratch limits are test-only values. They must not be copied into a production workload without measurement.

## CI execution boundary

The GitHub Actions workflow definition builds and loads both images, creates an ephemeral `kind` cluster, validates the rendered ETL resources, runs the integration-test Job and ETL fixture Job, and collects logs/events for diagnostics.

Local validation of the workflow and its cross-file contracts does not constitute a successful GitHub Actions run. Until the workflow has actually run, record the GitHub cluster execution as **not yet evidenced**. The design also does not claim experience operating a managed production Kubernetes service such as GKE, EKS, or OKE.

## Local validation

From the project root, run:

```powershell
.\kubernetes\validation\run_kubernetes_preflight.ps1
```

The preflight runs Python syntax checks, manifest and Dockerfile validators, cross-file contracts, ETL recovery/runtime tests, and an actual `kubectl kustomize` render check. It does not require Docker Desktop, create a local cluster, apply resources, or contact GitHub.

The GitHub-hosted `kind` execution is a separate later validation step.

## Evidence policy

Only record evidence that was actually produced. For a future GitHub Actions run, retain the workflow URL/run number, commit SHA, trigger, runner and Kubernetes versions, both Job completion statuses, relevant logs, Kubeconform summary, and any failure events. Never include tokens, credentials, or secret values.
