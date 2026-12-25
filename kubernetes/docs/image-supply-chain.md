# Container Image Supply-Chain Security

**Project:** NYC Urban Mobility & City Services Intelligence  
**Scope:** CI-built Kubernetes integration-test and ETL runtime images  
**Status:** Workflow configured; remote image scans and artifact outputs are pending the final GitHub Actions run.  
**Last reviewed:** 2026-12-22

## 1. Tooling decision

The workflow uses the official Trivy container from GitHub Container Registry, pinned to version `0.77.0` and image digest:

`ghcr.io/aquasecurity/trivy:0.77.0@sha256:6c905f47039ccead7e05e9c452b9a880e02d5a410d7eb6b70fa71fd9f7f54a36`

Trivy is used because one tool can inventory container packages, generate CycloneDX SBOMs, and report vulnerabilities, secrets, and licenses. Trivy's official documentation lists CycloneDX and SPDX SBOM output formats. The current workflow standardizes on CycloneDX JSON.

References:

- Trivy release: https://github.com/aquasecurity/trivy/releases/tag/v0.77.0
- Trivy official image: https://github.com/aquasecurity/trivy/pkgs/container/trivy
- Trivy SBOM guide: https://trivy.dev/docs/latest/guide/supply-chain/sbom/
- Trivy container image source resolution and archive input: https://trivy.dev/docs/latest/target/container_image/

## 2. Images in scope

| Image | Purpose | Reports |
|---|---|---|
| `nyc-mobility-k8s-test:ci` | ETL recovery/integration test harness | CycloneDX SBOM and JSON findings |
| `nyc-mobility-etl:ci` | Runtime image that launches the incremental TLC ETL pipeline | CycloneDX SBOM and JSON findings |

The workflow exports both locally built images with `docker save` and mounts those archives read-only into Trivy. This avoids giving the scanner container access to the runner's Docker socket and does not require either image to be pushed to a registry.

## 3. Scan coverage

- Image vulnerability inventory (OS and language packages).
- Secret detection against image content.
- Package license inventory.
- CycloneDX SBOM for each image.
- Trivy configuration scan over `kubernetes/base` and `docker/kubernetes`.

The scanner stores JSON reports and SBOM files in the workflow runner's temporary directory and uploads them as a GitHub Actions artifact with a 14-day retention period.

## 4. Initial policy: report-only baseline

The initial scan uses `--exit-code 0`. This is intentional. The first remote scan must establish the actual vulnerability and license baseline for the exact images produced by CI. The scanner still fails on operational errors such as a missing image archive, an unreadable report path, or an unsuccessful database download; vulnerability findings themselves do not yet block the workflow.

After reviewing the first reports:

1. classify findings by severity, exploitability, and whether a fix is available;
2. verify transitive Python and OS package findings;
3. resolve or document each accepted risk;
4. introduce a blocking threshold only after the baseline is understood;
5. avoid broad ignore rules; every suppression must have a reason, owner, and review date.

## 5. Base-image reproducibility

Both Dockerfiles currently use the mutable reference `python:3.12-slim`. Docker recommends digest pinning when exact reproducibility is required, while also noting that pinned digests need an update process to receive security fixes.

This project deliberately does not pin a newly discovered digest before the first Trivy baseline. The first report will establish the exact base-image content and findings associated with the current CI build. A follow-up decision will select a reviewed digest and an automated update process (for example Dependabot Docker ecosystem updates) rather than freezing an unreviewed image indefinitely.

Reference: https://docs.docker.com/build/building/best-practices/#pin-base-image-versions

## 6. Evidence and boundaries

A successful local validator proves that the workflow contains the expected scanner, digest, report paths, and artifact upload configuration. It does not prove that images were built, scanned, or found free of vulnerabilities. Those results require a completed GitHub Actions run and inspection of the uploaded artifact.

The initial scan is a CI security baseline, not a production certification, vulnerability-free guarantee, registry publication, image signature, or provenance attestation. Registry publication, immutable production image references, signature verification, and build provenance remain separate production-readiness work.