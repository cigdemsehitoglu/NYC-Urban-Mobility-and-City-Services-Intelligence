from __future__ import annotations

import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]


def load_yaml(relative_path: str) -> dict:
    path = ROOT / relative_path
    with path.open("r", encoding="utf-8-sig") as stream:
        value = yaml.safe_load(stream)
    if not isinstance(value, dict):
        raise ValueError(f"Expected a YAML mapping: {relative_path}")
    return value


def check(condition: bool, label: str) -> None:
    print(f"{'PASS' if condition else 'FAIL'} | {label}")
    if not condition:
        raise AssertionError(label)


def cpu_millicores(value: str) -> int:
    value = str(value)
    return int(value[:-1]) if value.endswith("m") else int(float(value) * 1000)


def memory_mib(value: str) -> int:
    value = str(value)
    units = {"Ki": 1 / 1024, "Mi": 1, "Gi": 1024, "Ti": 1024 * 1024}
    for suffix, multiplier in units.items():
        if value.endswith(suffix):
            return int(float(value[:-len(suffix)]) * multiplier)
    return int(value) // (1024 * 1024)


def container_resources(container: dict) -> tuple[dict, dict]:
    resources = container.get("resources", {})
    requests = resources.get("requests", {})
    limits = resources.get("limits", {})
    for section_name, section in (("requests", requests), ("limits", limits)):
        if "cpu" not in section or "memory" not in section:
            raise AssertionError(f"{container.get('name')} must define CPU and memory {section_name}")
    return requests, limits


def main() -> int:
    print("========== KUBERNETES RESOURCE GOVERNANCE VALIDATION ==========")
    quota = load_yaml("kubernetes/config/resource-quota.yaml")
    limit_range = load_yaml("kubernetes/config/limit-range.yaml")
    service_account = load_yaml("kubernetes/config/etl-service-account.yaml")
    job = load_yaml("kubernetes/compatibility-copies/incremental-etl-fixture-job.yaml")
    base_kustomization = load_yaml("kubernetes/base/kustomization.yaml")
    quota_test = load_yaml("kubernetes/tests/admission/resource-quota-exceeded-pod.yaml")
    limit_test = load_yaml("kubernetes/tests/admission/limit-range-exceeded-pod.yaml")

    check(quota.get("apiVersion") == "v1" and quota.get("kind") == "ResourceQuota", "Namespace compute policy is a core ResourceQuota")
    check(limit_range.get("apiVersion") == "v1" and limit_range.get("kind") == "LimitRange", "Per-container policy is a core LimitRange")
    check(service_account.get("kind") == "ServiceAccount", "ETL workload has a dedicated ServiceAccount")

    for resource in (quota, limit_range, service_account, job):
        check(resource.get("metadata", {}).get("namespace") == "nyc-mobility", f"{resource.get('kind')} targets nyc-mobility")

    hard = quota.get("spec", {}).get("hard", {})
    expected_quota = {
        "pods": "10",
        "count/jobs.batch": "5",
        "count/configmaps": "10",
        "count/serviceaccounts": "5",
        "count/secrets": "5",
        "requests.cpu": "2",
        "requests.memory": "2Gi",
        "limits.cpu": "4",
        "limits.memory": "4Gi",
    }
    for key, expected in expected_quota.items():
        check(str(hard.get(key)) == expected, f"ResourceQuota ceiling is defined: {key}={expected}")

    limit_items = limit_range.get("spec", {}).get("limits", [])
    check(len(limit_items) == 1 and limit_items[0].get("type") == "Container", "Exactly one container LimitRange is defined")
    policy = limit_items[0]
    check(policy.get("min", {}).get("cpu") == "50m" and policy.get("min", {}).get("memory") == "64Mi", "Container minimum resources are defined")
    check(policy.get("max", {}).get("cpu") == "1" and policy.get("max", {}).get("memory") == "1Gi", "Container maximum resources are defined")
    check(policy.get("defaultRequest", {}).get("cpu") == "100m" and policy.get("defaultRequest", {}).get("memory") == "128Mi", "Default container requests are defined")
    check(policy.get("default", {}).get("cpu") == "500m" and policy.get("default", {}).get("memory") == "512Mi", "Default container limits are defined")
    check(policy.get("maxLimitRequestRatio", {}).get("cpu") == "10" and policy.get("maxLimitRequestRatio", {}).get("memory") == "4", "Maximum limit-to-request ratios are defined")

    check(service_account.get("metadata", {}).get("name") == "nyc-mobility-etl", "Dedicated ETL ServiceAccount name is correct")
    check(service_account.get("automountServiceAccountToken") is False, "ServiceAccount token automount is disabled")
    pod = job.get("spec", {}).get("template", {}).get("spec", {})
    check(pod.get("serviceAccountName") == "nyc-mobility-etl", "ETL Job uses the dedicated ServiceAccount")
    check(pod.get("automountServiceAccountToken") is False, "ETL Pod token automount remains disabled")

    expected_resources = {
        "namespace.yaml",
        "config/resource-quota.yaml",
        "config/limit-range.yaml",
        "config/etl-service-account.yaml",
        "config/etl-fixture-configmap.yaml",
        "incremental-etl-fixture-job.yaml",
    }
    resources = set(base_kustomization.get("resources", []))
    check(expected_resources.issubset(resources), "Kustomize Base includes all governance and ETL resources")

    mirror_pairs = [
        ("kubernetes/compatibility-copies/namespace.yaml", "kubernetes/base/namespace.yaml", "Namespace"),
        ("kubernetes/config/etl-fixture-configmap.yaml", "kubernetes/base/config/etl-fixture-configmap.yaml", "Fixture ConfigMap"),
        ("kubernetes/compatibility-copies/incremental-etl-fixture-job.yaml", "kubernetes/base/incremental-etl-fixture-job.yaml", "Fixture ETL Job"),
        ("kubernetes/config/resource-quota.yaml", "kubernetes/base/config/resource-quota.yaml", "ResourceQuota"),
        ("kubernetes/config/limit-range.yaml", "kubernetes/base/config/limit-range.yaml", "LimitRange"),
        ("kubernetes/config/etl-service-account.yaml", "kubernetes/base/config/etl-service-account.yaml", "ETL ServiceAccount"),
    ]
    for canonical, base_copy, label in mirror_pairs:
        check((ROOT / canonical).read_bytes() == (ROOT / base_copy).read_bytes(), f"Base copy is byte-identical: {label}")

    quota_pod = quota_test.get("spec", {})
    quota_containers = quota_pod.get("containers", [])
    check(quota_test.get("kind") == "Pod" and quota_test.get("metadata", {}).get("namespace") == "nyc-mobility", "ResourceQuota negative fixture is a namespaced Pod")
    check(quota_pod.get("serviceAccountName") == "nyc-mobility-etl" and quota_pod.get("automountServiceAccountToken") is False, "ResourceQuota negative fixture follows workload identity policy")
    check(len(quota_containers) == 3, "ResourceQuota negative fixture has three bounded containers")

    total_request_cpu = 0
    total_limit_cpu = 0
    total_request_memory = 0
    total_limit_memory = 0
    max_cpu = cpu_millicores(policy["max"]["cpu"])
    max_memory = memory_mib(policy["max"]["memory"])
    min_cpu = cpu_millicores(policy["min"]["cpu"])
    min_memory = memory_mib(policy["min"]["memory"])
    for container in quota_containers:
        requests, limits = container_resources(container)
        request_cpu = cpu_millicores(requests["cpu"])
        limit_cpu = cpu_millicores(limits["cpu"])
        request_memory = memory_mib(requests["memory"])
        limit_memory = memory_mib(limits["memory"])
        check(min_cpu <= request_cpu <= limit_cpu <= max_cpu, f"Quota fixture CPU stays within per-container range: {container.get('name')}")
        check(min_memory <= request_memory <= limit_memory <= max_memory, f"Quota fixture memory stays within per-container range: {container.get('name')}")
        total_request_cpu += request_cpu
        total_limit_cpu += limit_cpu
        total_request_memory += request_memory
        total_limit_memory += limit_memory

    check(total_request_cpu > cpu_millicores(hard["requests.cpu"]), "ResourceQuota fixture exceeds aggregate CPU requests")
    check(total_limit_cpu <= cpu_millicores(hard["limits.cpu"]), "ResourceQuota fixture stays below aggregate CPU limits")
    check(total_request_memory <= memory_mib(hard["requests.memory"]), "ResourceQuota fixture stays below aggregate memory requests")
    check(total_limit_memory <= memory_mib(hard["limits.memory"]), "ResourceQuota fixture stays below aggregate memory limits")

    limit_pod = limit_test.get("spec", {})
    limit_containers = limit_pod.get("containers", [])
    check(limit_test.get("kind") == "Pod" and limit_test.get("metadata", {}).get("namespace") == "nyc-mobility", "LimitRange negative fixture is a namespaced Pod")
    check(limit_pod.get("serviceAccountName") == "nyc-mobility-etl" and limit_pod.get("automountServiceAccountToken") is False, "LimitRange negative fixture follows workload identity policy")
    check(len(limit_containers) == 1, "LimitRange negative fixture has exactly one container")
    if len(limit_containers) == 1:
        requests, limits = container_resources(limit_containers[0])
        req_cpu = cpu_millicores(requests["cpu"])
        lim_cpu = cpu_millicores(limits["cpu"])
        check(lim_cpu > max_cpu, "LimitRange fixture deliberately exceeds the per-container CPU maximum")
        check(lim_cpu / req_cpu <= float(policy["maxLimitRequestRatio"]["cpu"]), "LimitRange fixture does not fail the CPU ratio rule")
        check(req_cpu <= cpu_millicores(hard["requests.cpu"]), "LimitRange fixture stays below aggregate CPU requests quota")
        check(lim_cpu <= cpu_millicores(hard["limits.cpu"]), "LimitRange fixture stays below aggregate CPU limits quota")
        check(memory_mib(requests["memory"]) <= memory_mib(hard["requests.memory"]), "LimitRange fixture stays below aggregate memory requests quota")
        check(memory_mib(limits["memory"]) <= memory_mib(hard["limits.memory"]), "LimitRange fixture stays below aggregate memory limits quota")

    print("RESOURCE GOVERNANCE VALIDATION: PASS")
    print("Admission fixtures are static test inputs; API-server rejection has not yet been exercised.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"RESOURCE GOVERNANCE VALIDATION: FAIL | {type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(1)