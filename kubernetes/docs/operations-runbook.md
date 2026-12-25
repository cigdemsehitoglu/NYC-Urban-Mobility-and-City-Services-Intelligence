# Kubernetes Operations Runbook

This runbook applies to the ephemeral `kind` cluster created by the GitHub Actions workflow. It is not a guide to a persistent production cluster.

## Safety checks

Before issuing cluster commands:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
```

Stop if the context is not the expected `kind` context. Never apply project manifests to an unknown context.

## Inspect the workload

```bash
kubectl get namespaces
kubectl -n nyc-mobility get jobs,pods -o wide
kubectl -n nyc-mobility describe job <job-name>
kubectl -n nyc-mobility get events --sort-by=.metadata.creationTimestamp
```

## Read logs

```bash
kubectl -n nyc-mobility logs job/<job-name>
```

If the Job has multiple Pods or a named container, inspect Pods first and use `kubectl logs <pod-name> -c <container-name>`.

## Failure triage

1. Inspect Job conditions and Pod phase.
2. Read container logs and Pod events.
3. Check image name, image availability in kind, and pull policy.
4. Check ConfigMap/Secret references without printing secret values.
5. Check input file count, names, checksums, and mount paths.
6. Check writable paths, filesystem permissions for UID/GID 10001, and DuckDB scratch space.
7. Check termination reason and exit code for OOMKilled, deadline, or application exceptions.
8. Preserve diagnostics before cluster cleanup.

## Expected exit behavior

- **Complete:** Job completed successfully; validate manifest, run summary, and output files.
- **Failed:** Job failed or exceeded its deadline; retain logs/events and mark the workflow failed.
- **Unknown:** Do not infer success from a created Pod or a running container. Wait for a terminal Job condition.

## Evidence collection

Collect only the evidence needed to explain the run:
- cluster and node versions;
- rendered manifest or resource names (no secret values);
- Job status and Pod description;
- container logs;
- ETL summary, manifest, and run log;
- source manifest/checksum verification summary;
- validation results.

Export required files before deleting the kind cluster. Keep the full raw and Silver Parquet datasets out of Git history and avoid uploading them as CI artifacts by default.

## Cleanup

The workflow must use an `always()` cleanup step (or equivalent) to delete the temporary cluster even when ETL or validation fails. Evidence collection must run before cluster deletion.
