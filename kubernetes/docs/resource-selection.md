# Kubernetes Resource Selection and Workload Boundaries

**Project:** NYC Urban Mobility & City Services Intelligence  
**Workload type:** Batch ETL  
**Current execution target:** Ephemeral single-node `kind` cluster in GitHub Actions  
**Status:** Local contract and rendering checks pass; remote Kubernetes execution is pending.

## 1. Workload model

The Kubernetes workload is a finite batch process. A Kubernetes `Job` starts a Pod, runs the incremental TLC ETL pipeline, and exits. The workload does not expose an HTTP endpoint and does not provide a continuously running application service.

The current CI proof is intentionally a small synthetic fixture. An init container generates a tiny Parquet source file in an ephemeral workspace. The ETL container then runs the same pipeline entrypoint used by the project. This validates container and Job wiring without copying the 12-month source dataset into the image or Git repository.

## 2. Resources intentionally used

| Resource / feature | Decision | Why it is used |
|---|---|---|
| Namespace | Used | Isolates project workloads and carries the Pod Security Admission `restricted` labels. |
| ConfigMap | Used | Supplies non-sensitive runtime paths and DuckDB fixture settings. |
| Job | Used | Represents finite, retry-bounded batch execution. |
| Init container | Used | Creates the synthetic fixture before the ETL application container starts. |
| `emptyDir` volumes | Used for CI fixture only | Share the fixture and outputs between containers; workspace, DuckDB scratch, and `/tmp` have explicit size bounds. |
| Pod and container security contexts | Used | Non-root UID/GID 10001, RuntimeDefault seccomp, no privilege escalation, read-only root filesystem, and dropped capabilities. |
| Resource requests and limits | Used | Give the fixture Pod explicit CPU and memory bounds. These values are not production sizing evidence. |
| Kustomize Base and overlay | Used | Keeps reusable manifests separate from the `kind-ci` deployment configuration. |
| Job deadline, retry policy, and TTL | Used | Bounds execution, exposes fixture failures rather than hiding them with retries, and cleans up completed test Jobs. |
| CI log and event collection | Used | Preserves diagnostics when the integration or fixture Job fails. |

## 3. Resources intentionally not used

| Resource | Decision | Reason it is not appropriate now |
|---|---|---|
| Deployment / ReplicaSet | Not used | The ETL process is finite and should not be restarted indefinitely as a service. |
| Service / Ingress / Gateway | Not used | The workload has no inbound network endpoint. |
| StatefulSet | Not used | The project is not deploying a stateful service or database inside Kubernetes. |
| DaemonSet | Not used | No node-level agent is required for this workload. |
| CronJob | Deferred | No production ingestion schedule or service-level deadline has been agreed. Add it only when a real recurrence is defined. |
| HorizontalPodAutoscaler | Not used | HPA is designed around scalable workloads and metrics; this Job is a single finite execution. Job parallelism should be considered separately if the ETL is later partitioned safely. |
| PodDisruptionBudget | Not used | A PDB does not create high availability for a single Pod in an ephemeral, single-node CI cluster. |
| PersistentVolumeClaim | Deferred | The current fixture uses disposable `emptyDir` data. A real run must first define durable source and output storage; an ephemeral volume must not be presented as persistent storage. |
| Secret | Not used yet | The current workload has no credentials. Do not create placeholder secrets. For future cloud access, prefer workload identity and short-lived credentials over committed service-account keys. |
| Dedicated ServiceAccount | Used | The ETL Job uses `nyc-mobility-etl`; token automount is disabled on both the ServiceAccount and Pod. |
| Role / RoleBinding | Not used | The ETL process does not call the Kubernetes API. CI verifies that the ServiceAccount is denied Pod and Secret access; add RBAC only for a demonstrated future requirement. |
| NetworkPolicy | Deferred | A policy is meaningful only when the target cluster networking implementation enforces it and the allowed ingress/egress requirements are known. |
| Sidecar | Not used | No proxy, log shipper, or service mesh function is required by the current batch proof. CI collects logs externally. |
| Readiness / liveness probes | Not used | The Job does not serve traffic and terminates naturally. Job conditions, container exit status, logs, and events are the appropriate current signals. |
| ResourceQuota | Used | A bounded CI namespace quota limits aggregate CPU, memory, and selected object counts. Values are explicitly test-environment limits, not production sizing. |
| LimitRange | Used | Per-container minimum, maximum, defaults, and limit/request ratios provide admission-time guardrails in the CI namespace. |

## 4. Important storage boundary

`emptyDir` storage is ephemeral and is deleted with the Pod. The current fixture Job is designed to prove that the ETL program runs in Kubernetes, not to persist the complete TLC dataset or its outputs.

Before running the full 2024 dataset in a managed cluster, choose and test a durable storage contract. The design must specify:

- where the source Parquet objects live;
- how the Job authenticates to that storage without a long-lived key;
- whether source files are streamed, staged to local scratch, or mounted through a supported storage integration;
- where accepted and rejected Parquet partitions, manifests, and run logs are persisted;
- how partial writes and retries remain safe;
- retention, lifecycle, and recovery behavior.

A PVC is not automatically the right answer. Object storage may be more appropriate for immutable Parquet inputs and outputs; a filesystem volume is needed only if the application requires filesystem semantics that the chosen object-storage integration does not provide.

## 5. Image-publishing boundary

The `nyc-mobility-etl:ci` tag and `imagePullPolicy: Never` are intended for a preloaded image in the ephemeral `kind` cluster. A managed cluster must pull from a registry. Before that deployment, use an immutable image digest, a controlled registry, vulnerability scanning, and an image provenance/signing policy appropriate to the target platform.

## 6. Do not overstate the current result

Passing local validators and Kustomize rendering proves that the authored contracts are internally consistent. It does not prove that a GitHub-hosted runner built the images, created the cluster, admitted the Pods, or completed either Job. Those claims require a successful GitHub Actions run and retained logs.
