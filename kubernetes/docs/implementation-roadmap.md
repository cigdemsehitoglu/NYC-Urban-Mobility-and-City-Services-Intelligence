# Kubernetes Implementation Roadmap

This roadmap separates existing foundations from planned work. A phase is complete only when its exit criteria are met and evidence is recorded.

## Phase 0 - Documentation and baseline

**Status:** Documentation baseline being established.

Tasks:
- [x] Install and verify the Windows `kubectl` client.
- [x] Verify embedded Kustomize availability.
- [x] Add namespace and restricted Pod Security labels.
- [x] Add a Kubernetes integration-test Job manifest.
- [x] Add local manifest, integration-contract, and Dockerfile validators.
- [x] Define a GitHub Actions Kubernetes workflow file.
- [ ] Capture a successful GitHub-hosted workflow run.
- [ ] Keep this README and the evidence index aligned with the actual repository state.

Exit criteria: local validators pass; the workflow has a successful recorded run; current test-only versus production ETL boundaries are clear.

## Phase 1 - ETL runtime contract

**Status:** Planned.

Tasks:
- [ ] Review all ETL path constants and DuckDB temporary-directory configuration.
- [ ] Introduce an explicit runtime configuration contract for input, output, staging, run logs, manifest, and DuckDB scratch paths.
- [ ] Keep current Windows defaults backward compatible.
- [ ] Add validation for missing input directory, unexpected file count, file naming, and checksum/source manifest.
- [ ] Add a container smoke test that proves the image can read a small Parquet fixture and write output as UID/GID 10001.
- [ ] Ensure repeated execution against unchanged inputs remains idempotent.

Exit criteria: the ETL can run in a clean container without relying on paths from the developer's Windows workstation.

## Phase 2 - Data acquisition and storage contract

**Status:** Planned; design gate before building the real Job.

Tasks:
- [ ] Identify authoritative download URLs for each of the 12 TLC monthly Parquet files.
- [ ] Record retrieval date, source URL, expected filename, file size, and SHA-256 in a source manifest.
- [ ] Download data in the CI runner or a controlled Kubernetes preparation step; never copy raw data into the Git repository or application image.
- [ ] Benchmark available runner disk, memory, and execution time with the real source files.
- [ ] Select and test input, scratch, and output volumes.
- [ ] Export the manifest, run log, summary, and required outputs before cluster teardown.
- [ ] Set artifact retention and size boundaries; do not upload the full Silver dataset by default.

Exit criteria: the full 12-file input set is available to the Job; output survives cluster deletion in the intended evidence location; checksums and counts reconcile.

## Phase 3 - Production-purpose container image

**Status:** Planned. The current Dockerfile is integration-test-only.

Tasks:
- [ ] Change the image entrypoint to the actual ETL command only after Phase 1 is complete.
- [ ] Pin the Python base image and runtime dependencies.
- [ ] Run as non-root UID/GID 10001.
- [ ] Keep the root filesystem read-only and provide explicit writable mounts.
- [ ] Add image metadata/labels and a deterministic build context.
- [ ] Add image build, smoke, and security checks to CI.

Exit criteria: a built image runs the real ETL on a controlled fixture and writes only to declared writable paths.

## Phase 4 - Kubernetes manifests and Kustomize

**Status:** Planned.

Tasks:
- [ ] Create a Kustomize base for namespace/configuration/workload resources.
- [ ] Create a `kind-ci` overlay for CI-specific image and measured resources.
- [ ] Add a ConfigMap for non-sensitive ETL settings.
- [ ] Add a Job manifest for the real ETL.
- [ ] Create Secrets at workflow runtime only if required; never commit Secret values.
- [ ] Configure deadlines, retry policy, cleanup TTL, security context, resource requests/limits, and volume mounts.
- [ ] Validate rendered manifests with `kubectl kustomize` and Kubeconform.

Exit criteria: rendered manifests are schema-valid and pass the repository policy validators.

## Phase 5 - Ephemeral kind execution in GitHub Actions

**Status:** Workflow definition exists; successful remote execution still needs evidence.

Tasks:
- [ ] Create the temporary cluster on a standard GitHub-hosted Linux runner.
- [ ] Wait for node readiness and capture cluster version information.
- [ ] Build and load the ETL image into kind.
- [ ] Apply resources with Kustomize.
- [ ] Wait for the ETL Job and enforce a bounded deadline.
- [ ] Capture Job description, Pod events, logs, exit status, and exported output metadata.
- [ ] Always collect diagnostics on failure, then delete the cluster.

Exit criteria: a successful run and a controlled failing run are both visible in GitHub Actions logs/artifacts, with cleanup verified.

## Phase 6 - Reliability, quality, and security

**Status:** Planned; reuse existing ETL recovery tests where applicable.

Tasks:
- [ ] Unchanged source -> idempotent skip.
- [ ] Changed source -> only affected month is reprocessed.
- [ ] Schema failure -> controlled Job failure and clear diagnostics.
- [ ] Recovery after correction -> successful retry.
- [ ] Post-recovery rerun -> idempotency preserved.
- [ ] Validate accepted/rejected counts and manifest consistency.
- [ ] Validate non-root execution, no privilege escalation, dropped capabilities, seccomp, read-only root filesystem, no unnecessary API token, and bounded resources.
- [ ] Test cleanup and artifact export on both success and failure.

Exit criteria: repeatable CI execution with documented results and no unsupported production claims.

## Phase 7 - Optional extensions

Only add these when the project has a genuine use case:
- CronJob for a defined recurring source-ingestion schedule.
- Deployment/Service for a real ETL status or metadata API.
- PersistentVolumeClaim backed by a tested provisioner when data must persist across Jobs.
- NetworkPolicy after confirming CNI enforcement.
- Metrics/monitoring integration when there is a running service or operational signal to monitor.

Do not add Helm, service mesh, operators, autoscaling, or multi-node complexity solely to increase the tool count.
