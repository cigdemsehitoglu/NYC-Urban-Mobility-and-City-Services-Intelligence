from __future__ import annotations

import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
CONFIGMAP_PATH = ROOT / "kubernetes/config/etl-fixture-configmap.yaml"
JOB_PATH = ROOT / "kubernetes/compatibility-copies/incremental-etl-fixture-job.yaml"
KUSTOMIZATION_PATH = ROOT / "kubernetes/overlays/kind-ci/kustomization.yaml"
BASE_KUSTOMIZATION_PATH = ROOT / "kubernetes/base/kustomization.yaml"
NAMESPACE_PATH = ROOT / "kubernetes/compatibility-copies/namespace.yaml"
BASE_NAMESPACE_PATH = ROOT / "kubernetes/base/namespace.yaml"
BASE_CONFIGMAP_PATH = ROOT / "kubernetes/base/config/etl-fixture-configmap.yaml"
BASE_JOB_PATH = ROOT / "kubernetes/base/incremental-etl-fixture-job.yaml"

passed = 0
failed = 0


def check(condition: bool, description: str) -> None:
    global passed, failed
    if condition:
        passed += 1
        print(f"PASS | {description}")
    else:
        failed += 1
        print(f"FAIL | {description}")


def load_yaml(path: Path) -> dict:
    if not path.is_file():
        raise FileNotFoundError(path)
    with path.open("r", encoding="utf-8-sig") as stream:
        value = yaml.safe_load(stream)
    if not isinstance(value, dict):
        raise ValueError(f"Expected a YAML mapping: {path}")
    return value


def main() -> int:
    print("========== KUBERNETES ETL FIXTURE CONTRACT VALIDATION ==========")
    namespace = load_yaml(NAMESPACE_PATH)
    config = load_yaml(CONFIGMAP_PATH)
    job = load_yaml(JOB_PATH)
    base_kustomization = load_yaml(BASE_KUSTOMIZATION_PATH)
    kustomization = load_yaml(KUSTOMIZATION_PATH)

    namespace_name = namespace.get("metadata", {}).get("name")
    config_data = config.get("data", {})
    pod = job.get("spec", {}).get("template", {}).get("spec", {})
    init = pod.get("initContainers", [])
    containers = pod.get("containers", [])
    volumes = {v.get("name"): v for v in pod.get("volumes", [])}

    check(namespace_name == "nyc-mobility", "Existing namespace name is unchanged")
    check(config.get("apiVersion") == "v1" and config.get("kind") == "ConfigMap", "Fixture configuration is a ConfigMap")
    check(config.get("metadata", {}).get("namespace") == namespace_name, "ConfigMap uses the project namespace")

    expected_config = {
        "PROJECT_ROOT": "/workspace",
        "RAW_DATA_DIR": "/workspace/data/bronze/tlc/yellow_tripdata_2024_raw",
        "OUTPUT_DIR": "/workspace/data/silver/tlc/yellow_trips_2024_k8s_fixture",
        "DUCKDB_TEMP_DIR": "/scratch/duckdb_temp",
        "DUCKDB_MEMORY_LIMIT": "256MB",
        "DUCKDB_THREADS": "2",
        "TMPDIR": "/tmp",
    }
    for key, value in expected_config.items():
        check(config_data.get(key) == value, f"ConfigMap value is correct: {key}")

    check(job.get("apiVersion") == "batch/v1" and job.get("kind") == "Job", "ETL workload is a batch/v1 Job")
    metadata = job.get("metadata", {})
    spec = job.get("spec", {})
    check(metadata.get("name") == "incremental-etl-fixture", "Fixture ETL Job has an explicit test-only name")
    check(metadata.get("namespace") == namespace_name, "Fixture ETL Job uses the project namespace")
    check(spec.get("backoffLimit") == 0, "Fixture Job does not hide failures behind retries")
    check(spec.get("activeDeadlineSeconds") == 300, "Fixture Job has a bounded deadline")
    check(spec.get("ttlSecondsAfterFinished") == 3600, "Fixture Job has cleanup TTL")
    check(pod.get("restartPolicy") == "Never", "Job Pod restart policy is Never")
    check(pod.get("automountServiceAccountToken") is False, "Service account token automount is disabled")

    security = pod.get("securityContext", {})
    check(security.get("runAsNonRoot") is True, "Pod runs as non-root")
    check(security.get("runAsUser") == 10001 and security.get("runAsGroup") == 10001, "Pod UID/GID are 10001")
    check(security.get("fsGroup") == 10001, "Shared ephemeral volumes use fsGroup 10001")
    check(security.get("seccompProfile", {}).get("type") == "RuntimeDefault", "Pod uses RuntimeDefault seccomp")

    check(len(init) == 1 and init[0].get("name") == "create-fixture", "Exactly one fixture init container is defined")
    check(len(containers) == 1 and containers[0].get("name") == "etl", "Exactly one real ETL application container is defined")

    expected_image = "nyc-mobility-etl:ci"
    if len(init) == 1:
        fixture = init[0]
        check(fixture.get("image") == expected_image and fixture.get("imagePullPolicy") == "Never", "Fixture init container uses the preloaded ETL image")
        check(fixture.get("command") == ["python", "scripts/etl/fixtures/create_tlc_k8s_fixture.py"], "Init container runs the synthetic fixture generator")
        check(any(ref.get("configMapRef", {}).get("name") == config.get("metadata", {}).get("name") for ref in fixture.get("envFrom", [])), "Fixture init container consumes the ConfigMap")

    if len(containers) == 1:
        app = containers[0]
        check(app.get("image") == expected_image and app.get("imagePullPolicy") == "Never", "ETL container uses the preloaded ETL image")
        check(any(ref.get("configMapRef", {}).get("name") == config.get("metadata", {}).get("name") for ref in app.get("envFrom", [])), "ETL container consumes the ConfigMap")
        app_security = app.get("securityContext", {})
        check(app_security.get("allowPrivilegeEscalation") is False, "ETL privilege escalation is disabled")
        check(app_security.get("readOnlyRootFilesystem") is True, "ETL root filesystem is read-only")
        check(app_security.get("capabilities", {}).get("drop") == ["ALL"], "ETL container drops all capabilities")
        requests = app.get("resources", {}).get("requests", {})
        limits = app.get("resources", {}).get("limits", {})
        check(requests.get("memory") == "128Mi" and limits.get("memory") == "512Mi", "Fixture-only ETL memory profile is bounded")
        check(requests.get("cpu") == "100m" and limits.get("cpu") == "500m", "Fixture-only ETL CPU profile is bounded")

    expected_volumes = {
        "workspace": ("/workspace", "256Mi"),
        "duckdb-scratch": ("/scratch", "256Mi"),
        "temporary-storage": ("/tmp", "64Mi"),
    }
    for volume_name, (mount_path, size_limit) in expected_volumes.items():
        volume = volumes.get(volume_name, {})
        check(volume.get("emptyDir", {}).get("sizeLimit") == size_limit, f"Ephemeral volume size is defined: {volume_name}")
        for container in (init + containers):
            matching = [m for m in container.get("volumeMounts", []) if m.get("name") == volume_name]
            # The fixture init container does not need DuckDB scratch; the ETL container does.
            should_mount = not (container.get("name") == "create-fixture" and volume_name == "duckdb-scratch")
            check((len(matching) == 1 and matching[0].get("mountPath") == mount_path) if should_mount else not matching, f"Volume mount contract: {container.get('name')} / {volume_name}")

    check(base_kustomization.get("kind") == "Kustomization", "Dedicated kubernetes/base directory is a Kustomize base")
    base_resources = set(base_kustomization.get("resources", []))
    check("namespace.yaml" in base_resources, "Kustomize base includes Namespace")
    check("config/etl-fixture-configmap.yaml" in base_resources, "Kustomize base includes fixture ConfigMap")
    check("incremental-etl-fixture-job.yaml" in base_resources, "Kustomize base includes fixture ETL Job")

    check(BASE_NAMESPACE_PATH.is_file() and BASE_NAMESPACE_PATH.read_bytes() == NAMESPACE_PATH.read_bytes(), "Base Namespace is byte-identical to the canonical manifest")
    check(BASE_CONFIGMAP_PATH.is_file() and BASE_CONFIGMAP_PATH.read_bytes() == CONFIGMAP_PATH.read_bytes(), "Base ConfigMap is byte-identical to the canonical manifest")
    check(BASE_JOB_PATH.is_file() and BASE_JOB_PATH.read_bytes() == JOB_PATH.read_bytes(), "Base fixture Job is byte-identical to the canonical manifest")

    check(kustomization.get("kind") == "Kustomization", "kind-ci overlay is a Kustomization")
    overlay_resources = set(kustomization.get("resources", []))
    check("../../base" in overlay_resources, "kind-ci overlay references the dedicated sibling Base without a directory cycle")

    # Guardrail: this workload is deliberately a synthetic fixture proof, not the 12-month production-data Job.
    check(metadata.get("name") == "incremental-etl-fixture", "Workload is explicitly identified as fixture-only")
    dockerfile = (ROOT / "docker/kubernetes/etl.Dockerfile").read_text(encoding="utf-8-sig")
    check("FROM python:3.12-slim" in dockerfile, "ETL image uses the expected Python base")
    check('USER 10001:10001' in dockerfile, "ETL image runs as UID/GID 10001")
    check('ENTRYPOINT ["python", "scripts/etl/tlc_incremental_pipeline.py"]' in dockerfile, "ETL image entrypoint launches the real pipeline")

    print("\n========== VALIDATION SUMMARY ==========")
    print(f"Passed: {passed}")
    print(f"Failed: {failed}")
    if failed:
        print("KUBERNETES ETL FIXTURE CONTRACT: FAIL")
        return 1
    print("KUBERNETES ETL FIXTURE CONTRACT: PASS")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"VALIDATION ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(1)
