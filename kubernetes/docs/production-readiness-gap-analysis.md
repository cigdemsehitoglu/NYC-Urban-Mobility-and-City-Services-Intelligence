# Kubernetes Production-Readiness Gap Analysis

**Assessment date:** 2026-12-22  
**Current deployment level:** Local validation and rendered-manifest checks  
**Target proof:** Ephemeral `kind` integration run on a GitHub-hosted runner  
**Production status:** Not production-ready; managed-cluster execution has not been performed.

## Executive assessment

The project now has a coherent Kubernetes batch-workload definition and local contract validation. It does not yet have a production data plane. The current Job generates a synthetic three-row fixture and runs the incremental ETL pipeline against disposable volumes. This is useful integration evidence, but it is not a full-data deployment.

## Gap register

| Area | Current state | Required before a real managed-cluster run |
|---|---|---|
| Cluster | No local cluster; planned CI uses ephemeral single-node `kind`. | Select a managed cluster only when cost, access, region, and operational ownership are approved. |
| CI execution | Workflow and cross-file contracts pass locally. | Run the workflow on GitHub and retain the actual job logs and cluster diagnostics. |
| Source data | CI init container generates a tiny synthetic Parquet file. | Define a supported source-data location and a repeatable, integrity-checked ingestion contract for the 12 monthly files. |
| Output durability | Fixture outputs are written to `emptyDir`. | Persist accepted/rejected Parquet, manifest, and run log outside the Pod. |
| Cloud identity | Service-account-token automount is disabled; no cloud identity is configured. | Use the target platform's workload identity with least-privilege access. Do not commit service-account JSON or other long-lived secrets. |
| Container registry | `nyc-mobility-etl:ci` is preloaded into `kind`; pull policy is `Never`. | Publish to a controlled registry and deploy by immutable digest. |
| Resource sizing | Fixture profile uses DuckDB `256MB`, 2 threads, and a 512Mi container memory limit. | Measure full-data peak memory, CPU, scratch-disk usage, and runtime before selecting production requests and limits. |
| Scratch capacity | Fixture `emptyDir` volumes are size-limited. | Define capacity and failure behavior for full-data staging and DuckDB temporary files. |
| Retry semantics | Fixture Job has `backoffLimit: 0`; ETL recovery tests demonstrate retry after a controlled failure. | Separate transient infrastructure failures from deterministic data/schema failures and choose a bounded retry policy. |
| Scheduling | No schedule is configured. | Introduce a CronJob only after ingestion frequency, overlap policy, and late-data handling are defined. |
| Network controls | No NetworkPolicy is included. | Identify required egress destinations and use a cluster networking implementation that enforces the chosen policy. |
| Observability | CI collects Job status, logs, descriptions, and namespace events. | Add retained centralized logs, metrics, alerting, and operational ownership for a persistent cluster. |
| Data lifecycle | Fixture Job TTL is one hour. | Define durable output retention and cleanup separately from Kubernetes Job-object TTL. |
| Supply chain | Python dependency is pinned; Kubeconform and kind action are pinned in the workflow. | Pin the base image by digest and establish image scanning, SBOM, and provenance/signing controls before production deployment. |
| Security | Non-root execution, read-only root filesystem, dropped capabilities, seccomp, restricted namespace labels, and no API token automount. | Validate policies against the target cluster admission configuration and document cloud IAM boundaries. |

## Execution gates

### Gate A â€” Local contracts

Status: **PASS based on the user-run local preflight output dated 2026-12-22.** The evidence file `local-preflight-2026-12-22.md` records the exact checks and the remaining limitations.

### Gate B â€” GitHub-hosted `kind` integration

Pending. Run only after the project is ready for GitHub-side execution. The workflow must build both images, create the ephemeral cluster, run both Jobs, and retain diagnostics. A local validator pass is not a substitute for this gate.

### Gate C â€” Full-data Kubernetes execution

Pending. Requires a durable storage and cloud identity design, a registry image, measured resource sizing, and a full-data run that verifies output row counts, manifest consistency, and recovery behavior.

### Gate D â€” Managed-cluster operations

Pending and optional for the portfolio unless a genuinely free/approved target is available. Requires cluster costs and limitations to be understood, plus monitoring, IAM, network controls, backup/retention, and an operational runbook.

## Decision rule

Do not add Kubernetes resource types only to increase the apparent size of the project. Add a CronJob, PVC, Secret, ServiceAccount/RBAC, NetworkPolicy, quota, or other resource only when a concrete workload requirement exists and its behavior can be tested.
