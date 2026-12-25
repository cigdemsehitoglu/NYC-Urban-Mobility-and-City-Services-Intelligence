# Kubernetes Evidence

This directory is an index for sanitized evidence from successful and failed CI runs. Do not commit raw TLC datasets, Silver Parquet outputs, credentials, private keys, or unredacted environment dumps.

## Evidence to capture

| Evidence | What it proves | Collection point |
|---|---|---|
| GitHub Actions run URL | The workflow executed on a hosted runner | After first successful remote run |
| Cluster/node version | A real kind cluster was created and became Ready | Before workload apply |
| Rendered Kustomize output | The exact declarative resources applied by CI | Before `kubectl apply -k` |
| Job/Pod status | Kubernetes scheduled and completed the workload | After Job completion |
| Pod logs and events | Runtime behavior and failure diagnostics | Before cluster cleanup |
| ETL summary | Input/accepted/rejected/skipped/failure counts | After ETL execution |
| Manifest and run log | Incremental state and run provenance | After ETL execution |
| Security validation summary | Non-root and policy assertions passed | Image/Pod validation stage |
| Recovery test summary | Failure and recovery behavior is repeatable | Reliability test stage |

## Naming convention

Use a run-scoped directory or artifact name, for example:

`kubernetes-evidence-<github-run-id>-<attempt>/`

Include commit SHA and run timestamp in metadata. Avoid personally identifying information and redact any secret-like values.

## Evidence status

No successful GitHub-hosted Kubernetes ETL run is claimed yet. Populate this index only after the workflow produces verifiable results.
