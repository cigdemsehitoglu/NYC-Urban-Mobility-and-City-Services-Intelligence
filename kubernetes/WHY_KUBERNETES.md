# Why Kubernetes Is Used in NYC Urban Mobility & City Services Intelligence

## 1. Purpose in the Project

Kubernetes is used to define and validate a repeatable execution contract for containerized batch workloads and ETL integration jobs.

It provides declarative workload definitions, environment configuration, workload isolation, and resource governance. It complements the project's data engineering stack; it does not replace Python, Spark, DuckDB, dbt, Parquet, or analytical warehouses.

## 2. Why Kubernetes Instead of Docker Alone?

Docker packages an application and its runtime dependencies into a container image.

Kubernetes addresses the next operational layer: how containerized workloads are configured, scheduled, isolated, and governed within a cluster.

In this architecture:

- Docker defines the container image and runtime environment.
- Kubernetes defines workload execution and cluster-level configuration.
- Kubernetes Jobs represent finite batch or integration-test executions.
- Kustomize composes reusable resources with environment-specific overlays.

This separation makes the execution contract declarative and inspectable.

## 3. Where Kubernetes Fits

The Kubernetes implementation is organized under `kubernetes/`.

The current Kustomize entry point is:

`kubernetes/overlays/kind-ci/kustomization.yaml`

It references:

`kubernetes/base/kustomization.yaml`

The base currently composes six resources:

| Resource | Purpose |
|---|---|
| Namespace | Groups project Kubernetes resources within a dedicated namespace. |
| ResourceQuota | Defines aggregate resource-consumption limits. |
| LimitRange | Defines resource constraints and defaults. |
| ServiceAccount | Provides a workload identity for the ETL Job. |
| Fixture ConfigMap | Supplies non-secret configuration or fixture data. |
| ETL fixture Job | Defines a finite integration workload. |

Other repository areas include:

- `kubernetes/jobs/` — standalone Job definitions.
- `kubernetes/config/` — configuration manifests.
- `kubernetes/tests/admission/` — admission and policy-related test materials.
- `kubernetes/validation/` — static, contract, and cross-file validation.
- `kubernetes/overlays/kind-ci/` — the kind-oriented Kustomize overlay.

The repository contains 18 YAML/YML Kubernetes manifests.

## 4. Why These Features Were Selected

### Jobs

ETL and integration-test operations are finite workloads. A Kubernetes Job models execution that should complete, rather than a permanently running service.

### Namespace

A dedicated namespace groups related resources and provides a boundary for applying configuration and resource policies.

### ResourceQuota and LimitRange

Batch and test workloads need explicit resource boundaries. These resources make resource governance part of the declarative configuration.

### ServiceAccount

A workload-specific ServiceAccount provides an explicit Kubernetes identity. A ServiceAccount alone does not prove that a workload has particular permissions; those must be granted through separately configured RBAC policies.

### ConfigMap

A ConfigMap separates non-secret configuration and test fixtures from the Job specification. Sensitive values should not be stored in ConfigMaps.

### Kustomize

Kustomize composes reusable base resources with an environment-specific overlay. It reduces duplicated definitions and makes the rendered configuration inspectable.

## 5. Relationship to the Data Platform

Kubernetes is an execution and workload-management layer. It is not the project's analytical database, data lake, or transformation framework.

| Technology | Responsibility |
|---|---|
| Python and Spark | Data processing and ETL implementation. |
| Parquet | Columnar analytical data files. |
| DuckDB | Local analytical querying and processing. |
| dbt | SQL transformation models and tests. |
| BigQuery and Snowflake | Cloud analytical warehouse environments. |
| Docker | Container packaging. |
| Kubernetes | Containerized workload execution and resource governance. |

Kubernetes strengthens the operational side of the project without changing the data transformation and analytical responsibilities of the other technologies.

## 6. Validation Evidence and Boundaries

The project's recorded local validation results include:

| Validation area | Recorded result |
|---|---:|
| Kubernetes manifest validation | 32/32 |
| Docker configuration validation | 19/19 |
| Cross-file integration checks | 13/13 |
| ETL Dockerfile checks | 21/21 |
| ETL Kubernetes contract checks | 56/56 |
| Resource governance checks | 56/56 |
| Pod Security checks | 17/17 |
| Image supply-chain contract checks | 24/24 |
| Kubernetes CI contract checks | 62/62 |
| ETL recovery checks | 6/6 |
| Kustomize overlay rendering | PASS |

These results describe recorded local static, structural, contract, and rendering validation. They do not establish that a production Kubernetes cluster has been deployed.

This documentation does not claim a successful live Kubernetes API admission test, a completed live Job execution, a production cluster deployment, or a successful remote GitHub Actions run without separate execution evidence.

## 7. Architectural Decision

Kubernetes was selected to make the containerized ETL execution model explicit, reproducible, and subject to configuration and resource controls.

Its value is the declarative deployment contract connecting container packaging, batch workload execution, environment configuration, and resource governance.

This keeps the project portable while distinguishing locally validated deployment specifications from workloads actually executed in a live cluster.