from __future__ import annotations

import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW_PATH = ROOT / ".github/workflows/kubernetes-ci.yml"
TRIVY_IMAGE = "ghcr.io/aquasecurity/trivy:0.77.0@sha256:6c905f47039ccead7e05e9c452b9a880e02d5a410d7eb6b70fa71fd9f7f54a36"
UPLOAD_ARTIFACT_REF = "actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9"


def check(condition: bool, label: str) -> bool:
    print(f"{'PASS' if condition else 'FAIL'} | {label}")
    return bool(condition)


def main() -> int:
    print("========== CONTAINER IMAGE SUPPLY-CHAIN VALIDATION ==========")
    workflow = yaml.safe_load(WORKFLOW_PATH.read_text(encoding="utf-8-sig"))
    steps = workflow["jobs"]["kubernetes-integration"]["steps"]
    names = [step.get("name", "") for step in steps]
    results: list[bool] = []

    scan_name = "Generate container SBOMs and security baseline"
    upload_name = "Upload container security reports and SBOMs"
    apply_namespace_name = "Apply Kubernetes namespace"

    results.append(check(scan_name in names, "CI includes container SBOM and security baseline generation"))
    results.append(check(upload_name in names, "CI uploads security reports and SBOM artifacts"))
    if scan_name not in names or upload_name not in names or apply_namespace_name not in names:
        print("CONTAINER IMAGE SUPPLY-CHAIN VALIDATION: FAIL | Required workflow steps are missing")
        return 1

    scan_index = names.index(scan_name)
    upload_index = names.index(upload_name)
    namespace_index = names.index(apply_namespace_name)
    etl_load_index = names.index("Load ETL image into kind") if "Load ETL image into kind" in names else -1
    results.append(check(
        etl_load_index >= 0 and etl_load_index < scan_index < upload_index < namespace_index,
        "Both images are built and loaded before scanning; reports are uploaded before Kubernetes deployment",
    ))

    scan_step = steps[scan_index]
    scan_script = scan_step.get("run", "")
    upload_step = steps[upload_index]
    upload_with = upload_step.get("with", {})

    results.append(check(TRIVY_IMAGE in scan_script, "Trivy image is pinned to the verified v0.77.0 digest"))
    results.append(check("docker save nyc-mobility-k8s-test:ci" in scan_script and "docker save nyc-mobility-etl:ci" in scan_script, "CI exports both local images to scanner input archives"))
    results.append(check('--input "/images/${archive}"' in scan_script, "Trivy scans read-only Docker image archives without Docker socket access"))
    results.append(check("/var/run/docker.sock" not in scan_script, "Scanner container is not granted Docker socket access"))

    for image, name, archive in [
        ("nyc-mobility-k8s-test:ci", "integration-test", "integration-test.tar"),
        ("nyc-mobility-etl:ci", "etl-runtime", "etl-runtime.tar"),
    ]:
        results.append(check(image in scan_script, f"Supply-chain scan covers image: {image}"))
        results.append(check(archive in scan_script, f"Docker archive is prepared for {name}"))
        results.append(check(f'scan_image "{archive}" "{name}"' in scan_script, f"Image archive is passed to the per-image scan function: {name}"))

    results.append(check('"/out/${name}-sbom.cdx.json"' in scan_script, "Per-image CycloneDX SBOM output path is defined"))
    results.append(check('"/out/${name}-findings.json"' in scan_script, "Per-image JSON findings output path is defined"))
    results.append(check("--format cyclonedx" in scan_script, "SBOM output uses CycloneDX format"))
    results.append(check("--scanners vuln,secret,license" in scan_script, "Image baseline includes vulnerability, secret, and license scanners"))
    results.append(check("--exit-code 0" in scan_script, "Initial vulnerability findings are report-only pending baseline triage"))
    results.append(check("trivy config" in scan_script and "/work/kubernetes/base" in scan_script and "/work/docker/kubernetes" in scan_script, "Trivy config scan covers Kubernetes Base and Dockerfiles"))

    results.append(check(upload_step.get("if") == "always()", "Security artifacts are uploaded even when a later step fails"))
    results.append(check(upload_step.get("uses", "").startswith(UPLOAD_ARTIFACT_REF), "Artifact upload action is pinned to the verified v7.0.2 commit"))
    results.append(check("container-security-" in upload_with.get("name", ""), "Security artifact has a run-specific name"))
    results.append(check("container-security" in upload_with.get("path", ""), "Artifact upload points to the Trivy output directory"))
    results.append(check(str(upload_with.get("retention-days")) == "14", "Security evidence retention is bounded to 14 days"))

    print("\n========== SUMMARY ==========")
    passed = sum(results)
    failed = len(results) - passed
    print(f"Passed: {passed}")
    print(f"Failed: {failed}")
    if failed:
        print("CONTAINER IMAGE SUPPLY-CHAIN VALIDATION: FAIL")
        return 1
    print("CONTAINER IMAGE SUPPLY-CHAIN VALIDATION: PASS")
    print("Note: vulnerability findings are report-only until the first baseline is reviewed.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"CONTAINER IMAGE SUPPLY-CHAIN VALIDATION: FAIL | {type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(1)