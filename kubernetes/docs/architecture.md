# Kubernetes Architecture

## Purpose

This architecture runs a finite TLC Yellow Taxi incremental ETL workload inside a Kubernetes Job. GitHub Actions supplies the temporary Linux execution host; `kind` supplies a real Kubernetes cluster API and node environment for integration testing.

## Logical flow

1. GitHub Actions checks out the repository and runs static validation.
2. The workflow obtains the TLC source files using a documented source manifest and verifies their expected names/checksums.
3. The workflow builds the ETL container image and loads it into the `kind` node.
4. The workflow creates a single-node `kind` cluster and waits for the node to become Ready.
5. Kustomize applies the namespace and workload configuration.
6. A Kubernetes Job starts the non-root ETL container.
7. The ETL reads the 12 monthly Parquet inputs, evaluates checksums, and performs the incremental Silver processing.
8. The workflow captures Job state, Pod logs, manifest, run log, and selected output evidence before deleting the cluster.
9. The workflow validates the outputs and removes the temporary cluster.

## Data boundaries

| Data | Source | Runtime destination | Retention |
|---|---|---|---|
| TLC raw Parquet | Public TLC source, retrieved by a controlled workflow step | Job input volume | Temporary CI workspace/cluster only |
| DuckDB temporary files | ETL runtime | Dedicated writable scratch path | Deleted with the Job/cluster |
| Accepted/rejected Parquet | ETL output | Writable output volume | Export only when required and within artifact limits |
| `manifest.json` | ETL | Output volume | Export as run evidence |
| `run_log.jsonl` | ETL | Output volume | Export as run evidence |
| Credentials | GitHub Actions secret store, only if a genuine external integration needs them | Kubernetes Secret created at runtime | Never committed to Git |

The exact volume implementation is not yet selected. The decision must account for the ephemeral `kind` lifecycle, the 12 source files, DuckDB scratch space, output size, and export mechanism. Do not assume a PVC exists until a StorageClass/provisioner and a tested claim are implemented.

## Kubernetes resource responsibilities

- **Namespace:** project boundary and Pod Security Admission labels.
- **Job:** one bounded ETL execution; success/failure is observable through Job and Pod status.
- **ConfigMap:** non-sensitive runtime configuration. It must not contain credentials.
- **Secret:** optional sensitive values, created at runtime only when needed.
- **ServiceAccount:** no API access is granted by default. The current batch ETL does not need to call the Kubernetes API.
- **Volume:** provides input, scratch, and output paths. Its implementation is pending data-transfer tests.
- **CronJob:** deferred until the source ingestion has a real recurring schedule.
- **Deployment/Service:** deferred until the project has a real long-running service, such as an ETL status API.

## Kustomize layout

A reusable base will hold common resources. The `kind-ci` overlay will apply CI-specific image names, resource settings, and runtime details. Kustomize is available through the installed `kubectl` client (`kubectl kustomize` and `kubectl apply -k`). No Helm chart is currently needed.

## Network and security boundaries

The initial cluster does not expose the ETL Job publicly. The workload should not need an Ingress, LoadBalancer, NodePort, or externally reachable Service. Outbound network access is limited to the source download step and package/image retrieval required by CI. NetworkPolicy enforcement will only be claimed if the selected CNI actually enforces the policy.

## Explicit non-goals

- No OCI/OKE cluster or cloud account is provisioned.
- No always-on cluster is maintained.
- No production availability, multi-node failover, or autoscaling claim is made.
- No Docker-in-Docker daemon is introduced inside the ETL Pod.
- No raw TLC dataset is stored in Git history or baked into the application image.
