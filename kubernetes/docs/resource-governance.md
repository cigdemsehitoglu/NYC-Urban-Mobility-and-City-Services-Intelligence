# Kubernetes Resource Governance

## Scope

This policy set governs the `nyc-mobility` namespace used by the project's ephemeral `kind` CI integration environment. It is a bounded CI/test policy, not a production capacity recommendation.

## ResourceQuota

`nyc-mobility-compute` caps aggregate namespace consumption:

| Resource | Hard ceiling |
|---|---:|
| Active Pods | 10 |
| Job objects | 5 |
| ConfigMaps | 10 |
| ServiceAccounts | 5 |
| Secrets | 5 |
| CPU requests | 2 cores |
| Memory requests | 2 GiB |
| CPU limits | 4 cores |
| Memory limits | 4 GiB |

ResourceQuota limits aggregate namespace consumption and object counts. It does not reserve node capacity or make a workload schedulable by itself. New Pods that omit CPU or memory requests/limits can be rejected when the corresponding quota is active. See the Kubernetes ResourceQuota documentation: https://kubernetes.io/docs/concepts/policy/resource-quotas/.

## LimitRange

`nyc-mobility-container-limits` applies to each container:

| Setting | CPU | Memory |
|---|---:|---:|
| Minimum | 50m | 64Mi |
| Maximum | 1 core | 1Gi |
| Default request | 100m | 128Mi |
| Default limit | 500m | 512Mi |
| Maximum limit/request ratio | 10 | 4 |

The current integration-test and fixture containers explicitly set resources and fit within these per-container bounds. LimitRange defaults are a safety net for future Pods; they do not replace explicit resource declarations in workload manifests. See https://kubernetes.io/docs/concepts/policy/limit-range/.

## Workload identity

The ETL fixture Job uses `nyc-mobility-etl`. Token automount is disabled both on the ServiceAccount and Pod. No Role or RoleBinding is created because the ETL process does not call the Kubernetes API. If a future workload requires Kubernetes API access, add only the narrowly scoped permissions it demonstrably needs.

See https://kubernetes.io/docs/concepts/security/service-accounts/.

## Negative admission fixtures

Two Pods under `kubernetes/tests/admission/` are deliberately invalid and are never part of the Kustomize Base:

- `resource-quota-exceeded-pod.yaml`: each container remains below the per-container LimitRange maximum, but the sum of CPU requests exceeds the namespace CPU request quota.
- `limit-range-exceeded-pod.yaml`: its single container exceeds the per-container CPU maximum while remaining below aggregate ResourceQuota ceilings.

The local validator proves that each test fixture isolates its intended policy violation. It does not prove that a Kubernetes API server rejected the request. The GitHub Actions workflow is now configured to create the namespace policies and ServiceAccount, then submit both negative fixtures with `kubectl create --dry-run=server`. The workflow also checks that the ETL ServiceAccount is denied unnecessary Pod and Secret permissions. These are configured tests, not completed evidence: API-server rejection and authorization results remain unverified until a future GitHub-hosted `kind` run succeeds.

## Operational constraints

- The quota is sized for the current two small CI Jobs, not for the 12-month TLC dataset.
- The ETL fixture uses `emptyDir`; its generated Parquet and manifest outputs are ephemeral.
- Real data processing requires a separately designed persistent object-storage contract, workload identity, registry, and measured resource profile.
- Do not describe these limits as production sizing until the full-data workload has been benchmarked.
