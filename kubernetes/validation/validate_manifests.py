from __future__ import annotations

import sys
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[2]

NAMESPACE_FILE = ROOT / "kubernetes" / "compatibility-copies" / "namespace.yaml"
JOB_FILE = ROOT / "kubernetes" / "jobs" / "incremental-etl-integration-test-job.yaml"

checks_passed = 0
checks_failed = 0


def check(condition: bool, description: str) -> None:
    global checks_passed, checks_failed

    if condition:
        checks_passed += 1
        print(f"PASS | {description}")
    else:
        checks_failed += 1
        print(f"FAIL | {description}")


def load_manifest(path: Path) -> dict:
    if not path.is_file():
        raise FileNotFoundError(f"Manifest not found: {path}")

    with path.open("r", encoding="utf-8-sig") as file:
        document = yaml.safe_load(file)

    if not isinstance(document, dict):
        raise ValueError(f"Manifest must contain a YAML object: {path}")

    return document


def validate_namespace(document: dict) -> None:
    print("\n========== NAMESPACE VALIDATION ==========")

    metadata = document.get("metadata", {})
    labels = metadata.get("labels", {})

    check(document.get("apiVersion") == "v1", "Namespace API version")
    check(document.get("kind") == "Namespace", "Namespace resource kind")
    check(metadata.get("name") == "nyc-mobility", "Namespace name")
    check(
        labels.get("pod-security.kubernetes.io/enforce") == "restricted",
        "Restricted Pod Security enforcement",
    )
    check(
        labels.get("pod-security.kubernetes.io/audit") == "restricted",
        "Restricted Pod Security audit",
    )
    check(
        labels.get("pod-security.kubernetes.io/warn") == "restricted",
        "Restricted Pod Security warning",
    )


def validate_job(document: dict) -> None:
    print("\n========== JOB VALIDATION ==========")

    metadata = document.get("metadata", {})
    spec = document.get("spec", {})
    template = spec.get("template", {})
    pod_spec = template.get("spec", {})
    pod_metadata = template.get("metadata", {})
    containers = pod_spec.get("containers", [])

    check(document.get("apiVersion") == "batch/v1", "Job API version")
    check(document.get("kind") == "Job", "Job resource kind")
    check(metadata.get("name") == "incremental-etl-integration-test", "Job name")
    check(metadata.get("namespace") == "nyc-mobility", "Job namespace")
    check(spec.get("backoffLimit") == 0, "Job retry policy")
    check(spec.get("activeDeadlineSeconds", 0) <= 600, "Job execution deadline")
    check(spec.get("ttlSecondsAfterFinished") == 3600, "Job cleanup TTL")
    check(pod_spec.get("restartPolicy") == "Never", "Pod restart policy")
    check(
        pod_spec.get("automountServiceAccountToken") is False,
        "Service account token automount disabled",
    )

    security = pod_spec.get("securityContext", {})

    check(security.get("runAsNonRoot") is True, "Pod runs as non-root")
    check(security.get("runAsUser") == 10001, "Pod user ID")
    check(security.get("runAsGroup") == 10001, "Pod group ID")
    check(
        security.get("seccompProfile", {}).get("type") == "RuntimeDefault",
        "Pod seccomp profile",
    )

    check(len(containers) == 1, "Exactly one application container")

    if len(containers) != 1:
        return

    container = containers[0]
    container_security = container.get("securityContext", {})
    resources = container.get("resources", {})
    requests = resources.get("requests", {})
    limits = resources.get("limits", {})

    check(container.get("name") == "integration-tests", "Container name")
    check(
        container.get("image") == "nyc-mobility-k8s-test:ci",
        "Container image matches CI workflow",
    )
    check(
        container.get("imagePullPolicy") == "Never",
        "Local kind image pull policy",
    )
    check(
        container_security.get("allowPrivilegeEscalation") is False,
        "Privilege escalation disabled",
    )
    check(
        container_security.get("readOnlyRootFilesystem") is True,
        "Read-only root filesystem",
    )
    check(
        container_security.get("capabilities", {}).get("drop") == ["ALL"],
        "All Linux capabilities dropped",
    )

    check(requests.get("cpu") == "100m", "CPU request")
    check(requests.get("memory") == "128Mi", "Memory request")
    check(limits.get("cpu") == "1000m", "CPU limit")
    check(limits.get("memory") == "512Mi", "Memory limit")

    mounts = container.get("volumeMounts", [])
    volumes = pod_spec.get("volumes", [])

    temporary_mount = next(
        (mount for mount in mounts if mount.get("name") == "temporary-storage"),
        None,
    )
    temporary_volume = next(
        (volume for volume in volumes if volume.get("name") == "temporary-storage"),
        None,
    )

    check(
        temporary_mount is not None
        and temporary_mount.get("mountPath") == "/tmp",
        "Temporary storage mounted at /tmp",
    )
    check(
        temporary_volume is not None
        and temporary_volume.get("emptyDir", {}).get("medium") == "Memory",
        "Temporary storage uses memory-backed emptyDir",
    )


def main() -> int:
    print("NYC PROJECT — KUBERNETES MANIFEST VALIDATION")
    print("=" * 52)

    namespace = load_manifest(NAMESPACE_FILE)
    job = load_manifest(JOB_FILE)

    validate_namespace(namespace)
    validate_job(job)

    print("\n========== VALIDATION SUMMARY ==========")
    print(f"Passed: {checks_passed}")
    print(f"Failed: {checks_failed}")

    if checks_failed:
        print("KUBERNETES MANIFEST VALIDATION: FAIL")
        return 1

    print("KUBERNETES MANIFEST VALIDATION: PASS")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"VALIDATION ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(1)
