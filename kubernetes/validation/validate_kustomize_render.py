from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
OVERLAY = "kubernetes/overlays/kind-ci"
EXPECTED = {
    ("v1", "Namespace", "nyc-mobility"),
    ("v1", "ResourceQuota", "nyc-mobility-compute"),
    ("v1", "LimitRange", "nyc-mobility-container-limits"),
    ("v1", "ServiceAccount", "nyc-mobility-etl"),
    ("v1", "ConfigMap", "nyc-mobility-etl-fixture-config"),
    ("batch/v1", "Job", "incremental-etl-fixture"),
}


def main() -> int:
    print("========== KUSTOMIZE RENDER VALIDATION ==========")
    kubectl = shutil.which("kubectl")
    if not kubectl:
        raise RuntimeError("kubectl was not found on PATH")

    result = subprocess.run(
        [kubectl, "kustomize", OVERLAY],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        if result.stdout:
            print(result.stdout)
        if result.stderr:
            print(result.stderr, file=sys.stderr)
        raise RuntimeError(f"kubectl kustomize exited with code {result.returncode}")

    documents = [doc for doc in yaml.safe_load_all(result.stdout) if doc is not None]
    actual = []
    for document in documents:
        metadata = document.get("metadata") or {}
        actual.append((document.get("apiVersion"), document.get("kind"), metadata.get("name")))

    if len(actual) != len(set(actual)):
        raise AssertionError("Rendered output contains duplicate Kubernetes resources")
    if set(actual) != EXPECTED or len(actual) != len(EXPECTED):
        raise AssertionError(
            "Unexpected rendered resources. "
            f"Expected={sorted(EXPECTED)!r}; actual={sorted(actual)!r}"
        )

    by_kind = {document.get("kind"): document for document in documents}
    namespace = by_kind["Namespace"]
    quota = by_kind["ResourceQuota"]
    limit_range = by_kind["LimitRange"]
    service_account = by_kind["ServiceAccount"]
    configmap = by_kind["ConfigMap"]
    job = by_kind["Job"]

    expected_namespace = "nyc-mobility"
    for resource in (quota, limit_range, service_account, configmap, job):
        if resource.get("metadata", {}).get("namespace") != expected_namespace:
            raise AssertionError(f"{resource.get('kind')} is outside the project namespace")
    if namespace.get("metadata", {}).get("name") != expected_namespace:
        raise AssertionError("Rendered Namespace name is incorrect")

    hard = quota.get("spec", {}).get("hard", {})
    if hard.get("requests.cpu") != "2" or hard.get("requests.memory") != "2Gi":
        raise AssertionError("Rendered ResourceQuota request ceilings are incorrect")
    if hard.get("limits.cpu") != "4" or hard.get("limits.memory") != "4Gi":
        raise AssertionError("Rendered ResourceQuota limit ceilings are incorrect")

    limits = limit_range.get("spec", {}).get("limits", [])
    if len(limits) != 1 or limits[0].get("type") != "Container":
        raise AssertionError("Expected exactly one container LimitRange policy")
    if limits[0].get("max", {}).get("cpu") != "1" or limits[0].get("max", {}).get("memory") != "1Gi":
        raise AssertionError("Rendered LimitRange maximums are incorrect")

    if service_account.get("automountServiceAccountToken") is not False:
        raise AssertionError("ETL ServiceAccount must disable token automount")
    if job.get("metadata", {}).get("namespace") != expected_namespace:
        raise AssertionError("Rendered fixture Job is outside the project namespace")

    pod = job["spec"]["template"]["spec"]
    if pod.get("serviceAccountName") != "nyc-mobility-etl":
        raise AssertionError("Fixture Job does not use the dedicated ETL ServiceAccount")
    if pod.get("automountServiceAccountToken") is not False:
        raise AssertionError("Fixture Job must disable service account token automount")

    containers = pod.get("containers") or []
    init_containers = pod.get("initContainers") or []
    if [container.get("name") for container in containers] != ["etl"]:
        raise AssertionError("Rendered Job must contain exactly one ETL application container")
    if [container.get("name") for container in init_containers] != ["create-fixture"]:
        raise AssertionError("Rendered Job must contain exactly one fixture init container")

    for container in [*init_containers, *containers]:
        if container.get("image") != "nyc-mobility-etl:ci":
            raise AssertionError(f"Unexpected image in container {container.get('name')!r}")
        if container.get("imagePullPolicy") != "Never":
            raise AssertionError("Fixture Job must use the image preloaded into kind")

    volume_names = {volume.get("name") for volume in pod.get("volumes", [])}
    expected_volumes = {"workspace", "duckdb-scratch", "temporary-storage"}
    if volume_names != expected_volumes:
        raise AssertionError(
            f"Unexpected fixture volume set: expected={expected_volumes}, actual={volume_names}"
        )

    print("PASS | Kustomize rendered successfully")
    print("PASS | Namespace, ResourceQuota, LimitRange, ServiceAccount, ConfigMap, and Job rendered once")
    print("PASS | ResourceQuota aggregate CPU and memory ceilings are present")
    print("PASS | LimitRange per-container bounds are present")
    print("PASS | Dedicated ETL ServiceAccount has token automount disabled")
    print("PASS | ETL and fixture init containers use the preloaded image")
    print("PASS | Fixture workspace, DuckDB scratch, and temporary volumes are present")
    print("KUSTOMIZE RENDER VALIDATION: PASS")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"KUSTOMIZE RENDER VALIDATION: FAIL | {type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(1)