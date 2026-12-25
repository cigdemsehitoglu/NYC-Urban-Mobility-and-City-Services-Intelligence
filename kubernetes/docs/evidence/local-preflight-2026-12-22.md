# Local Kubernetes Preflight Evidence â€” 2026-12-22

**Evidence source:** User-run PowerShell output supplied during the project session.  
**Project environment:** Windows PowerShell, Python 3.12.16, `kubectl` v1.38.0, Kustomize v5.8.3.  
**Result:** `LOCAL KUBERNETES PREFLIGHT: PASS`.

## Validation results

| Validation | Result |
|---|---:|
| `validate_manifests.py` | 32 passed, 0 failed |
| `validate_docker.py` | 19 passed, 0 failed |
| `validate_integration_contract.py` | 13 passed, 0 failed |
| `validate_etl_docker.py` | 21 passed, 0 failed |
| `validate_etl_kubernetes.py` | 56 passed, 0 failed |
| `validate_ci_contract.py` | 36 passed, 0 failed |
| `validate_kustomize_render.py` | PASS; all four render checks passed |
| Incremental ETL recovery suite | PASS; six scenarios completed |
| Runtime override integration test | PASS; initial load, idempotent rerun, and output validation completed |
| Python compile checks | PASS |

## ETL recovery scenarios

1. Initial load succeeded.
2. Unchanged source was skipped idempotently.
3. Changed source was reprocessed.
4. A deliberately malformed schema failed with a non-zero exit code as expected.
5. Retry after the controlled failure succeeded.
6. Post-recovery unchanged source was skipped idempotently.

The suite also reported no orphan staging directories, preservation of the previous successful partition, and test isolation in a temporary directory.

## Runtime override evidence

The runtime-override test ran with DuckDB memory limit `256MB`, two threads, and a temporary DuckDB scratch directory outside the fixture project root. The initial run processed three rows (two accepted, one rejected); the second run was skipped as unchanged. Manifest, run log, source, accepted Parquet, rejected Parquet, and external scratch directory checks passed.

## Strict limitations

- No Docker image was built on the local Windows machine.
- No Kubernetes cluster was created.
- No Kubernetes resource was applied to a cluster.
- The full 12-month TLC dataset was not processed by the Kubernetes fixture Job.
- No Git commit or push was performed.
- GitHub Actions has not yet been executed; workflow success is not established by this local evidence.

This record documents local validation only. It must not be cited as proof of a successful Kubernetes cluster execution or production deployment.
