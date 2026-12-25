# Kubernetes Workload Orchestration

**Architecture rationale:** [Why Kubernetes is used](WHY_KUBERNETES.md).

A Kubernetes execution and validation layer for the **NYC Urban Mobility & City Services Intelligence** data platform.

The goal is to run the TLC Yellow Taxi incremental Silver ETL as a containerized batch workload, orchestrated by Kubernetes, validated in CI, and operated with explicit security, resource, failure-handling, and evidence-collection practices.

> **Platform boundary:** The intended execution environment is an ephemeral `kind` cluster created on a GitHub-hosted Linux runner. This is real Kubernetes API and workload execution, but it is not a persistent managed cloud cluster or a production multi-node deployment. OCI/OKE resources are not part of this implementation.

## Current implementation status

| Area | Status | What is true today |
|---|---|---|
| Windows Kubernetes client | Implemented | `kubectl` 1.38.0 is installed. Its embedded Kustomize reports 5.8.3. |
| OCI CLI | Installed, unused | OCI CLI 3.94.2 is installed locally, but no OCI credentials or cloud resources are configured. |
| Namespace security baseline | Implemented | `kubernetes/compatibility-copies/namespace.yaml` contains the project namespace and Pod Security labels. |
| Kubernetes integration-test Job | Implemented as a test harness | `kubernetes/jobs/incremental-etl-integration-test-job.yaml` runs `nyc-mobility-k8s-test:ci`; it does **not** run the production TLC ETL. |
| Static validation | Implemented locally | Manifest, integration-contract, and Dockerfile validation scripts exist under `kubernetes/validation/`. |
| Kustomize | Implemented locally | `kubernetes/base/kustomization.yaml` and `kubernetes/overlays/kind-ci/kustomization.yaml` define the Base/overlay. |
| GitHub Actions workflow definition | Present; remote execution not yet evidenced | `.github/workflows/kubernetes-ci.yml` exists. A successful GitHub-hosted run must be captured before claiming CI execution. |
| Production ETL container | Planned | `docker/kubernetes/Dockerfile` currently uses the integration-test script as its entrypoint. |
| Kubernetes ETL Job | Planned | Runtime paths, data transfer, storage, and resource sizing must be designed before creating it. |
| Persistent cloud cluster | Out of scope | No OCI account, OKE cluster, or paid cloud resource is being created. |

This status table is intentionally conservative. Update it only when the corresponding implementation and test evidence exist.

## Architecture at a glance

```text
GitHub repository
      |
      v
GitHub Actions - hosted Linux runner
      |
      +--> Static checks: Python validators, YAML/schema checks, Dockerfile checks
      |
      +--> Build container image
      |
      +--> Create ephemeral kind Kubernetes cluster
      |       |
      |       +--> Apply namespace and restricted Pod Security baseline
      |       +--> Apply ConfigMap and runtime-created Secret when needed
      |       +--> Run Kubernetes Job
      |               |
      |               +--> Execute TLC incremental ETL container
      |               +--> Capture Pod logs and Job status
      |               +--> Export selected outputs before cluster teardown
      |
      +--> Validate results and publish small, sanitized CI evidence
      |
      +--> Delete the kind cluster with the runner
```

The cluster is temporary. Data and evidence that must survive the run have to be exported to the runner workspace before cluster deletion.

## Repository structure

Legend: **EXISTS** = present in the repository now; **DOCS** = documentation created by this setup script; **PLANNED** = implementation target, not an existing working component yet.

```text
NYC Urban Mobility & City Services Intelligence/
|
+-- .github/
|   +-- workflows/
|       +-- kubernetes-ci.yml                 [EXISTS - workflow definition]
|
+-- docker/
|   +-- kubernetes/
|       +-- Dockerfile                        [EXISTS - integration-test image]
|
+-- kubernetes/
    +-- README.md                             [DOCS - project entry point]
    +-- namespace.yaml                        [EXISTS - namespace/security labels]
    +-- incremental-etl-integration-test-job.yaml
    |                                           [EXISTS - test harness Job only]
    |
    +-- validation/                           [EXISTS - static validation]
    |   +-- validate_manifests.py
    |   +-- validate_integration_contract.py
    |   +-- validate_docker.py
    |   +-- run_local_validation.ps1
    |
    +-- docs/                                 [DOCS]
    |   +-- architecture.md
    |   +-- implementation-roadmap.md
    |   +-- operations-runbook.md
    |   +-- security.md
    |   +-- decisions/
    |   |   +-- ADR-001-ephemeral-kind-ci.md
    |   |   +-- ADR-002-batch-job-workload.md
    |   +-- evidence/
    |       +-- README.md
    |
    +-- config/                               [DOCS now; manifests later]
    |   +-- README.md
    |
    +-- jobs/                                 [DOCS now; real Job later]
    |   +-- README.md
    |   +-- incremental-etl-job.yaml           [PLANNED]
    |
    +-- base/                                 [PLANNED - Kustomize base]
    |   +-- kustomization.yaml
    |   +-- namespace.yaml
    |   +-- configmap.yaml
    |   +-- jobs/
    |       +-- integration-test-job.yaml
    |       +-- incremental-etl-job.yaml
    |
    +-- overlays/                             [DOCS now; manifests later]
    |   +-- kind-ci/
    |       +-- README.md
    |       +-- kustomization.yaml             [PLANNED]
    |       +-- job-resource-patch.yaml        [PLANNED]
    |
    +-- scripts/                              [PLANNED]
    |   +-- create-kind-cluster.sh
    |   +-- collect-job-evidence.sh
    |   +-- cleanup-kind-cluster.sh
    |
    +-- policies/                             [PLANNED]
        +-- resource-sizing.md
        +-- network-policy.yaml                [only if enforced by the chosen CNI]
```

The existing files will not be moved as part of the documentation setup. The later Kustomize refactor will preserve and revalidate their behavior before changing paths.

## Workload design

| Kubernetes object | Intended use | Decision |
|---|---|---|
| Namespace | Isolate project workloads and apply Pod Security Admission labels | Existing baseline |
| Job | Run one TLC incremental ETL execution to completion | Primary workload |
| ConfigMap | Non-sensitive runtime settings such as input/output paths and run mode | Planned; exact keys follow ETL configuration refactor |
| Secret | Sensitive values only when a real integration requires them | Runtime-created; never commit secret values or base64 payloads |
| ServiceAccount | Dedicated identity only if a Pod must call the Kubernetes API | Default token remains disabled unless justified |
| Volume | Provide input, scratch, and output paths to the Job | Storage design pending data-path review |
| CronJob | Schedule recurring ingestion | Deferred until the source-ingestion cadence is defined |
| Deployment and Service | Host a continuously running project API, if one is built | Not required for the current batch ETL |

A Kubernetes Job is the correct controller for a finite task that must run to completion. A CronJob is a later option for genuinely recurring ingestion. A Deployment is not added merely to demonstrate a resource type; it requires a real long-running service.

## Implementation phases

1. **Documentation and baseline** - document the current state, architecture, decisions, runbook, and evidence format.
2. **ETL containerization** - make the ETL runtime configurable, build a non-root image, and replace the test-only entrypoint only after container tests pass.
3. **Data and storage contract** - define how the 12 public TLC Parquet files reach the Job, where DuckDB scratch files live, and how outputs/manifest/run logs leave the ephemeral cluster.
4. **Kustomize manifests** - create a reusable base and a `kind-ci` overlay for namespace, ConfigMap, and Jobs.
5. **kind execution in CI** - build/load the image, create the cluster, apply resources, run the Job, inspect status/logs, collect evidence, and clean up.
6. **Reliability and security** - validate success, idempotency, changed-source behavior, controlled failure, recovery, resource limits, non-root execution, and secret handling.
7. **Portfolio evidence** - retain sanitized workflow links, Job status, logs, validation summaries, and architecture/decision records.

See [Implementation Roadmap](docs/implementation-roadmap.md) for entry criteria and completion evidence.

## Local validation

From the repository root in PowerShell:

```powershell
.\kubernetes\validation\run_local_validation.ps1
```

This validates the repository's local static contracts. It does not create a local Kubernetes cluster and does not prove that the ETL has run on Kubernetes.

## Operational commands (after a cluster exists)

```bash
kubectl cluster-info
kubectl get nodes -o wide
kubectl get namespaces
kubectl -n nyc-mobility get jobs,pods
kubectl -n nyc-mobility describe job <job-name>
kubectl -n nyc-mobility logs job/<job-name>
```

These commands are run inside the GitHub Actions job or another explicitly configured Kubernetes context. Do not run `kubectl apply` against an unknown context.

## Design constraints and limitations

- The CI cluster is single-node and ephemeral; it is a Kubernetes integration environment, not a highly available production cluster.
- The Windows machine needs the Kubernetes client for inspection and authoring, but cluster creation is delegated to GitHub-hosted Linux runners. WSL, Hyper-V, and Docker Desktop are not project prerequisites.
- The TLC Parquet source files must not be baked into the application image or committed to Git. Data acquisition and checksum verification are part of the runtime contract.
- A successful local ETL run is not evidence of a successful Kubernetes ETL run.
- Job resource requests/limits must be based on measured container execution. The current integration-test Job's 512 MiB memory limit and 64 MiB memory-backed `/tmp` volume are test-harness settings, not ETL sizing recommendations.
- GitHub Actions usage is subject to repository visibility, included usage, and account limits. The workflow must use standard hosted runners and bounded timeouts; no paid runner is required by this design.

## Official references

- [Kubernetes Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/job/)
- [Kubernetes CronJobs](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/)
- [Kubernetes ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/)
- [Kubernetes Secrets](https://kubernetes.io/docs/concepts/configuration/secret/)
- [Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/)
- [Kustomize](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/)
- [kind](https://kind.sigs.k8s.io/)
- [GitHub Actions hosted runners](https://docs.github.com/en/actions/using-github-hosted-runners/about-github-hosted-runners)


## Consolidated Kubernetes YAML inventory

> Audited on 2026-12-25. This inventory covers all 18 YAML/YML files.
> Manifest contents are preserved. The compatibility copies are retained
> for traceability and are not part of the active Kustomize Base.

### Kustomize execution path

```text
overlays/kind-ci/kustomization.yaml
    └── ../../base
        └── base/kustomization.yaml
            ├── namespace.yaml
            ├── config/resource-quota.yaml
            ├── config/limit-range.yaml
            ├── config/etl-service-account.yaml
            ├── config/etl-fixture-configmap.yaml
            └── incremental-etl-fixture-job.yaml
```

### Manifest groups

#### Kustomize Base

- `base/kustomization.yaml`
- `base/namespace.yaml`

#### Base configuration and governance

- `base/config/etl-fixture-configmap.yaml`
- `base/config/etl-service-account.yaml`
- `base/config/limit-range.yaml`
- `base/config/resource-quota.yaml`

#### Base fixture workload

- `base/incremental-etl-fixture-job.yaml`

#### CI overlay

- `overlays/kind-ci/kustomization.yaml`

#### Standalone integration-test Job

- `jobs/incremental-etl-integration-test-job.yaml`

#### Admission test fixtures

- `tests/admission/limit-range-exceeded-pod.yaml`
- `tests/admission/pod-security-violating-pod.yaml`
- `tests/admission/resource-quota-exceeded-pod.yaml`

#### Preserved configuration copies

- `config/etl-fixture-configmap.yaml`
- `config/etl-service-account.yaml`
- `config/limit-range.yaml`
- `config/resource-quota.yaml`

#### Preserved compatibility copies

- `compatibility-copies/namespace.yaml`
- `compatibility-copies/incremental-etl-fixture-job.yaml`

### Duplicate-content preservation

The four files under `config/` mirror the corresponding Base configuration
files. The two files under `compatibility-copies/` are byte-identical to
the corresponding Base namespace and fixture Job files. They are retained
without deletion. Review references before any future cleanup.

### Operational boundaries

- The standalone integration-test Job is separate from the Base fixture Job.
- Admission YAML files are negative-test fixtures, not proof of a live API-server test.
- Local Kustomize rendering does not establish a successful live cluster deployment.
- Do not add credentials or live Secret values to committed YAML files.

### Related documentation

- [Configuration and Secret handling](config/README.md)
- [Kubernetes Jobs](jobs/README.md)
- [kind-ci overlay](overlays/kind-ci/README.md)
- [Evidence collection](docs/evidence/README.md)
