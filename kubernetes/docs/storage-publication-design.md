# TLC ETL Storage and Publication Design

**Status:** Provider-neutral contract prototype; no cloud bucket or credentials configured.

## 1. Current ETL boundary

The TLC incremental pipeline is a local-filesystem application. It discovers `*.parquet` with `Path.glob`, reads sources through DuckDB `read_parquet`, writes accepted/rejected Parquet files into a local `_staging` directory, and promotes a completed partition with `os.replace`. It writes a local `manifest.json` through a temporary file and `os.replace`, and appends a local `run_log.jsonl` with `fsync`.

`RAW_DATA_DIR` and `OUTPUT_DIR` must remain within `PROJECT_ROOT`; manifest paths are project-root-relative. Therefore, cloud object URIs must not be passed directly as these paths without a deliberate ETL refactor.

## 2. Recommended execution boundary

Keep the existing transform engine local and add a storage orchestration layer around it:

1. Discover remote source objects through a storage adapter.
2. Download each source into the configured local Bronze workspace and verify SHA-256 before processing.
3. Run the existing DuckDB pipeline against local paths; keep DuckDB scratch on a bounded local scratch volume.
4. Upload accepted/rejected outputs to a unique immutable attempt prefix.
5. Verify uploaded object size and checksum.
6. Write a partition commit marker only after both outputs are verified.
7. Publish the remote manifest update with a conditional generation/ETag precondition.
8. Upload a final run summary. For mid-run diagnostics, rely on the platform's centralized container logs or add event-level remote logging later.

The local `os.replace` operation remains useful inside one mounted filesystem. It must not be represented as an atomic directory rename in object storage.

## 3. Object layout proposal

```text
bronze/tlc/yellow_tripdata_2024-01.parquet
silver/tlc/partitions/2024-01/<pipeline-version>/<schema-hash>/<source-sha>/<attempt-id>/accepted.parquet
silver/tlc/partitions/2024-01/<pipeline-version>/<schema-hash>/<source-sha>/<attempt-id>/rejected.parquet
silver/tlc/commits/2024-01/<pipeline-version>/<schema-hash>/<source-sha>.json
silver/tlc/manifests/manifest.json
silver/tlc/runs/<run-id>/run_summary.json
```

Consumers must treat a partition as published only when its commit marker exists and references both verified outputs. Incomplete attempts remain uncommitted and can be cleaned by a lifecycle policy after a safe retention period.

## 4. Idempotency and concurrency

The current local skip check requires both prior accepted and rejected files to exist under the project root. In an ephemeral Kubernetes Pod, those files disappear between runs. The cloud-aware path must instead verify the committed remote artifacts (including hashes and metadata) before returning `SKIPPED`.

Manifest updates must be conditional. The storage adapter exposes a generation token and supports create-only writes and generation-matched replacement. A stale writer must reload the latest manifest, merge its month entry, and retry or fail safely. Do not implement a blind overwrite of a shared manifest.

The first cloud implementation should keep one ETL Job active at a time. If concurrent month-level jobs are introduced later, use per-month commit records plus conditional manifest updates or a provider-native lease; do not rely on a process-local lock.

## 5. Run logs and crash recovery

The current `run_log.jsonl` is local to the workspace. It can be uploaded as a final immutable run artifact after the pipeline completes. That alone does not preserve events if the Pod is terminated mid-run. In a managed platform, stream stdout/stderr to centralized logging; if durable event-by-event object storage is required, write immutable event objects or batches rather than assuming object storage supports ordinary file append.

## 6. Provider selection and cost boundary

Google Cloud Storage is a natural candidate because the project already has a GCP project and a planned BigQuery location. However, the Cloud Storage Always Free allowance is limited to `us-west1`, `us-central1`, and `us-east1`; it does not cover `europe-west6`. Keeping data in `europe-west6` therefore requires checking the live regional storage, operation, and network prices before creating a bucket. Moving data to a US free-tier region changes the data-location and network-cost assumptions and must not be done silently.

For a future GKE deployment, Workload Identity Federation for GKE is the preferred way to grant a Kubernetes workload fine-grained Google Cloud access without service-account key files. The current `kind` CI cluster does not automatically receive GKE Workload Identity; GitHub-hosted CI authentication is a separate design.

## 7. Local contract prototype

`scripts/storage/contracts.py` defines the provider-neutral `ObjectStore` protocol. `scripts/storage/local_object_store.py` implements a filesystem-backed test adapter for checksum, create-only writes, generation-matched updates, and path validation. This adapter is not a production object store and its lock is process-local.

Run its tests with:

```powershell
python .\scripts\storage\test_local_object_store.py
```

The prototype does not modify the existing ETL pipeline, Bronze/Silver data, cloud resources, or Kubernetes manifests.
## Local adapter hardening

The local test adapter stores payloads as immutable blobs and publishes a single metadata pointer atomically. The pointer contains the object key, content checksum, size, generation, and blob identifier. Conditional writes are serialized with a filesystem lock across independent adapter instances/processes; this is still a local test implementation and is not a substitute for cloud-provider generation preconditions or a distributed lock service.

Reads and downloads verify the stored size and SHA-256 before returning content or replacing a destination. Interrupted pointer publication leaves the previous generation visible; an unreferenced blob may remain and can be garbage-collected separately. These tests validate the local contract only. They do not prove GCS/S3 semantics or Kubernetes publication behavior.
