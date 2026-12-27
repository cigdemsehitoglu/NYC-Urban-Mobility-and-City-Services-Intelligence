from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]


def check(condition: bool, label: str) -> bool:
    print(f"{'PASS' if condition else 'FAIL'} | {label}")
    return bool(condition)


def load_yaml(path: Path) -> dict:
    value = yaml.safe_load(path.read_text(encoding="utf-8-sig"))
    if not isinstance(value, dict):
        raise ValueError(f"Expected YAML mapping: {path}")
    return value


def main() -> int:
    namespace = load_yaml(ROOT / "kubernetes/compatibility-copies/namespace.yaml")
    integration_job = load_yaml(ROOT / "kubernetes/jobs/incremental-etl-integration-test-job.yaml")
    fixture_config = load_yaml(ROOT / "kubernetes/config/etl-fixture-configmap.yaml")
    fixture_job = load_yaml(ROOT / "kubernetes/compatibility-copies/incremental-etl-fixture-job.yaml")
    workflow = load_yaml(ROOT / ".github/workflows/kubernetes-ci.yml")

    integration_dockerfile = (ROOT / "docker/kubernetes/Dockerfile").read_text(encoding="utf-8-sig")
    etl_dockerfile = (ROOT / "docker/kubernetes/etl.Dockerfile").read_text(encoding="utf-8-sig")

    steps = workflow["jobs"]["kubernetes-integration"]["steps"]
    raw_commands = "\n".join(step.get("run", "") for step in steps)
    commands = re.sub(r"\\\s*", " ", raw_commands)
    commands = " ".join(commands.split())

    integration_pod = integration_job["spec"]["template"]["spec"]
    integration_container = integration_pod["containers"][0]
    integration_image = integration_container["image"]

    fixture_pod = fixture_job["spec"]["template"]["spec"]
    fixture_containers = fixture_pod.get("containers", [])
    fixture_init_containers = fixture_pod.get("initContainers", [])
    fixture_image = "nyc-mobility-etl:ci"

    results: list[bool] = []

    print("========== CROSS-FILE KUBERNETES CI CONTRACT VALIDATION ==========")

    # Existing integration-test workload: preserve its image, entrypoint, and lifecycle.
    results.append(check(
        integration_job["metadata"]["namespace"] == namespace["metadata"]["name"],
        "Integration-test Job and Namespace names match",
    ))
    results.append(check(integration_image in commands, "Integration-test image is referenced in CI workflow"))
    results.append(check(f"--tag {integration_image}" in commands, "Integration-test Docker build tag matches its Job image"))
    results.append(check(f"kind load docker-image {integration_image}" in commands, "Kind loads the integration-test image"))
    results.append(check(integration_container["imagePullPolicy"] == "Never", "Integration-test Job uses its preloaded local image"))
    results.append(check(
        "kubectl apply --dry-run=server" in commands,
        "CI includes Kubernetes API server-side dry-run",
    ))
    results.append(check(
        "kubectl wait" in commands
        and "condition=complete" in commands
        and integration_job["metadata"]["name"] in commands,
        "CI waits for the integration-test Job to complete",
    ))
    results.append(check("python kubernetes/validation/validate_manifests.py" in commands, "CI runs manifest policy validation"))
    results.append(check("python kubernetes/validation/validate_docker.py" in commands, "CI runs integration-test Docker validation"))
    results.append(check("python kubernetes/validation/validate_ci_contract.py" in commands, "CI runs this cross-file contract validator"))
    results.append(check("python kubernetes/validation/validate_image_supply_chain.py" in commands, "CI runs the image supply-chain contract validator"))
    results.append(check("python kubernetes/validation/validate_integration_contract.py" in commands, "CI runs integration-test contract validation"))
    results.append(check("python scripts/etl/test_tlc_incremental_pipeline.py" in commands, "CI runs ETL recovery tests"))

    integration_entrypoints = [
        line.strip() for line in integration_dockerfile.splitlines()
        if line.strip().startswith("ENTRYPOINT ")
    ]
    integration_entrypoint_valid = False
    if len(integration_entrypoints) == 1:
        try:
            integration_entrypoint_valid = json.loads(
                integration_entrypoints[0][len("ENTRYPOINT "):]
            ) == ["python", "scripts/etl/test_tlc_incremental_pipeline.py"]
        except json.JSONDecodeError:
            pass
    results.append(check(integration_entrypoint_valid, "Integration-test image entrypoint remains the recovery test"))
    for source in [
        "scripts/etl/tlc_incremental_pipeline.py",
        "scripts/etl/test_tlc_incremental_pipeline.py",
    ]:
        results.append(check(
            (ROOT / source).is_file()
            and any(line.strip().startswith(f"COPY {source} ") for line in integration_dockerfile.splitlines()),
            f"Integration-test image includes {source}",
        ))
    results.append(check(
        integration_pod["securityContext"]["runAsUser"] == 10001
        and "USER 10001:10001" in integration_dockerfile,
        "Integration-test Kubernetes UID matches Docker image user",
    ))

    # ETL fixture workload: this is a distinct image and a distinct Kubernetes Job.
    results.append(check(
        fixture_config["kind"] == "ConfigMap"
        and fixture_config["metadata"]["namespace"] == namespace["metadata"]["name"],
        "ETL fixture ConfigMap uses the project Namespace",
    ))
    results.append(check(
        fixture_job["kind"] == "Job"
        and fixture_job["metadata"]["name"] == "incremental-etl-fixture"
        and fixture_job["metadata"]["namespace"] == namespace["metadata"]["name"],
        "ETL fixture Job has the expected name and Namespace",
    ))
    results.append(check(
        len(fixture_containers) == 1
        and fixture_containers[0].get("name") == "etl"
        and fixture_containers[0].get("image") == fixture_image
        and fixture_containers[0].get("imagePullPolicy") == "Never",
        "ETL fixture Job uses the preloaded ETL image",
    ))
    results.append(check(
        len(fixture_init_containers) == 1
        and fixture_init_containers[0].get("image") == fixture_image
        and fixture_init_containers[0].get("imagePullPolicy") == "Never",
        "ETL fixture init container uses the same preloaded ETL image",
    ))
    results.append(check("--file docker/kubernetes/etl.Dockerfile" in commands, "CI builds the ETL-specific Dockerfile"))
    results.append(check(f"--tag {fixture_image}" in commands, "ETL Docker build tag matches fixture Job image"))
    results.append(check(f"kind load docker-image {fixture_image}" in commands, "Kind loads the ETL runtime image"))
    results.append(check("python kubernetes/validation/validate_etl_docker.py" in commands, "CI runs ETL Dockerfile validation"))
    results.append(check("python kubernetes/validation/validate_etl_kubernetes.py" in commands, "CI runs ETL Kubernetes workload validation"))
    results.append(check("python scripts/etl/test_tlc_runtime_overrides.py" in commands, "CI runs ETL runtime-override integration test"))
    results.append(check("python scripts/storage/test_local_object_store.py" in commands, "CI runs local object-store contract tests"))
    results.append(check("python -m compileall -q" in commands and "scripts/storage" in commands, "CI compiles storage adapter and tests"))
    for source in ["scripts/storage/contracts.py", "scripts/storage/local_object_store.py", "scripts/storage/test_local_object_store.py"]:
        results.append(check((ROOT / source).is_file(), f"Storage CI source exists: {source}"))
    results.append(check("kubectl kustomize kubernetes/overlays/kind-ci" in commands, "CI renders the kind-ci Kustomize overlay"))
    results.append(check(
        "kubectl apply --dry-run=server -f \"$RUNNER_TEMP/nyc-mobility-etl-fixture.yaml\"" in commands,
        "CI validates rendered ETL resources against the Kubernetes API",
    ))
    results.append(check(
        "kubectl apply -f \"$RUNNER_TEMP/nyc-mobility-etl-fixture.yaml\"" in commands,
        "CI applies the rendered ETL Kustomize resources",
    ))
    results.append(check(
        "job/incremental-etl-fixture" in commands
        and "condition=complete" in commands,
        "CI waits for the ETL fixture Job to complete",
    ))
    results.append(check(
        "kubectl logs job/incremental-etl-fixture" in commands,
        "CI collects ETL fixture Job logs for diagnostics",
    ))

    etl_entrypoints = [
        line.strip() for line in etl_dockerfile.splitlines()
        if line.strip().startswith("ENTRYPOINT ")
    ]
    etl_entrypoint_valid = False
    if len(etl_entrypoints) == 1:
        try:
            etl_entrypoint_valid = json.loads(
                etl_entrypoints[0][len("ENTRYPOINT "):]
            ) == ["python", "scripts/etl/tlc_incremental_pipeline.py"]
        except json.JSONDecodeError:
            pass
    results.append(check(etl_entrypoint_valid, "ETL runtime image entrypoint launches the production ETL pipeline"))
    results.append(check(
        "USER 10001:10001" in etl_dockerfile
        and fixture_pod["securityContext"]["runAsUser"] == 10001,
        "ETL Kubernetes UID matches ETL Docker image user",
    ))
    for source in [
        "scripts/etl/tlc_incremental_pipeline.py",
        "scripts/etl/fixtures/create_tlc_k8s_fixture.py",
    ]:
        results.append(check(
            (ROOT / source).is_file()
            and any(line.strip().startswith(f"COPY {source} ") for line in etl_dockerfile.splitlines()),
            f"ETL runtime image includes {source}",
        ))

    # Namespace resource governance: manifest contracts and real CI admission tests.
    quota_manifest = load_yaml(ROOT / "kubernetes/config/resource-quota.yaml")
    limit_range_manifest = load_yaml(ROOT / "kubernetes/config/limit-range.yaml")
    service_account_manifest = load_yaml(ROOT / "kubernetes/config/etl-service-account.yaml")
    results.append(check(quota_manifest.get("kind") == "ResourceQuota", "ResourceQuota manifest is present and typed correctly"))
    results.append(check(limit_range_manifest.get("kind") == "LimitRange", "LimitRange manifest is present and typed correctly"))
    results.append(check(service_account_manifest.get("kind") == "ServiceAccount", "Dedicated ETL ServiceAccount manifest is present"))
    results.append(check(
        fixture_pod.get("serviceAccountName") == service_account_manifest.get("metadata", {}).get("name")
        and fixture_pod.get("automountServiceAccountToken") is False
        and service_account_manifest.get("automountServiceAccountToken") is False,
        "ETL Job uses the dedicated token-disabled ServiceAccount",
    ))
    results.append(check(
        "python kubernetes/validation/validate_resource_governance.py" in commands,
        "CI runs the resource governance contract validator",
    ))
    for manifest_path in [
        "kubernetes/config/resource-quota.yaml",
        "kubernetes/config/limit-range.yaml",
        "kubernetes/config/etl-service-account.yaml",
    ]:
        results.append(check(manifest_path in commands, f"Kubeconform validates governance manifest: {manifest_path}"))
    for manifest_path in [
        "kubernetes/config/resource-quota.yaml",
        "kubernetes/config/limit-range.yaml",
        "kubernetes/config/etl-service-account.yaml",
    ]:
        results.append(check(
            f"kubectl apply -f {manifest_path}" in commands,
            f"CI applies namespace governance prerequisite: {manifest_path}",
        ))
    quota_fixture_path = "kubernetes/tests/admission/resource-quota-exceeded-pod.yaml"
    limit_fixture_path = "kubernetes/tests/admission/limit-range-exceeded-pod.yaml"
    results.append(check(
        (ROOT / quota_fixture_path).is_file()
        and f"kubectl create --dry-run=server -f {quota_fixture_path}" in commands
        and "nyc-mobility-compute" in commands,
        "CI proves the API server rejects the ResourceQuota negative fixture for the expected quota",
    ))
    results.append(check(
        (ROOT / limit_fixture_path).is_file()
        and f"kubectl create --dry-run=server -f {limit_fixture_path}" in commands
        and "maximum cpu usage per Container" in commands,
        "CI proves the API server rejects the LimitRange negative fixture for the expected maximum",
    ))
    results.append(check(
        "kubectl auth can-i" in commands
        and "system:serviceaccount:nyc-mobility:nyc-mobility-etl" in commands
        and "check_denied get pods" in commands
        and "check_denied get secrets" in commands,
        "CI verifies the ETL ServiceAccount has no unnecessary API permissions",
    ))
    # Path filters must include every ETL fixture and test source file.
    path_filter_count = sum(
        1 for item in workflow.get("on", workflow.get(True, {})).get("push", {}).get("paths", [])
        if item == "scripts/etl/**"
    )
    pr_path_filter_count = sum(
        1 for item in workflow.get("on", workflow.get(True, {})).get("pull_request", {}).get("paths", [])
        if item == "scripts/etl/**"
    )
    results.append(check(path_filter_count == 1 and pr_path_filter_count == 1, "Push and pull_request filters cover scripts/etl/**"))
    storage_push_filter_count = sum(1 for item in workflow.get("on", workflow.get(True, {})).get("push", {}).get("paths", []) if item == "scripts/storage/**")
    storage_pr_filter_count = sum(1 for item in workflow.get("on", workflow.get(True, {})).get("pull_request", {}).get("paths", []) if item == "scripts/storage/**")
    results.append(check(storage_push_filter_count == 1 and storage_pr_filter_count == 1, "Push and pull_request filters cover scripts/storage/**"))

    # Trivy config accepts one scan target directory per invocation.
    security_scan_steps = [
        step for step in steps
        if step.get("name") == "Generate container SBOMs and security baseline"
    ]
    security_scan_run = (
        security_scan_steps[0].get("run", "")
        if len(security_scan_steps) == 1
        else ""
    )

    trivy_config_positions = [
        match.start()
        for match in re.finditer(r"\brun_trivy config\b", security_scan_run)
    ]

    trivy_config_contract_valid = (
        len(security_scan_steps) == 1
        and len(trivy_config_positions) == 2
    )

    if trivy_config_contract_valid:
        base_scan = security_scan_run[
            trivy_config_positions[0]:trivy_config_positions[1]
        ]
        docker_scan = security_scan_run[trivy_config_positions[1]:]

        trivy_config_contract_valid = (
            "/work/kubernetes/base" in base_scan
            and "/work/docker/kubernetes" not in base_scan
            and "/out/kubernetes-base-misconfigurations.json" in base_scan
            and "--exit-code 0" in base_scan
            and "/work/docker/kubernetes" in docker_scan
            and "/work/kubernetes/base" not in docker_scan
            and "/out/docker-kubernetes-misconfigurations.json" in docker_scan
            and "--exit-code 0" in docker_scan
        )

    results.append(check(
        trivy_config_contract_valid,
        "Trivy configuration scans use separate single-directory invocations",
    ))

    # Governance execution-order contract: namespace policies must be active before any Job API admission or execution.
    step_names = [step.get("name", "") for step in steps]
    storage_test_step_positions = [i for i, name in enumerate(step_names) if name == "Run local object-store contract tests"]
    runtime_override_step_positions = [i for i, name in enumerate(step_names) if name == "Run ETL runtime override integration test"]
    kind_cluster_step_positions = [i for i, name in enumerate(step_names) if name == "Create ephemeral kind cluster"]
    storage_test_order_valid = (
        len(storage_test_step_positions) == 1
        and len(runtime_override_step_positions) == 1
        and len(kind_cluster_step_positions) == 1
        and runtime_override_step_positions[0] < storage_test_step_positions[0] < kind_cluster_step_positions[0]
    )
    results.append(check(storage_test_order_valid, "Storage contract tests run after ETL runtime tests and before kind cluster creation"))
    ordered_step_names = [
        "Apply Kubernetes namespace",
        "Apply Namespace resource governance policies",
        "Verify ResourceQuota rejects an over-budget Pod",
        "Verify LimitRange rejects an over-limit Container",
        "Verify ETL ServiceAccount has no unnecessary API permissions",
        "Validate Job against Kubernetes API",
        "Run incremental ETL integration test Job",
        "Validate ETL fixture resources against Kubernetes API",
        "Run ETL fixture workload in Kubernetes",
    ]
    step_positions = {name: [i for i, value in enumerate(step_names) if value == name] for name in ordered_step_names}
    order_is_valid = all(len(step_positions[name]) == 1 for name in ordered_step_names)
    if order_is_valid:
        ordered_positions = [step_positions[name][0] for name in ordered_step_names]
        order_is_valid = ordered_positions == sorted(ordered_positions)
    results.append(check(
        order_is_valid,
        "Namespace governance and admission checks run before both Kubernetes Jobs",
    ))

    schema_steps = [step for step in steps if step.get("name") == "Validate Kubernetes schemas with Kubeconform"]
    schema_run = schema_steps[0].get("run", "") if len(schema_steps) == 1 else ""
    for governance_manifest in [
        "kubernetes/config/resource-quota.yaml",
        "kubernetes/config/limit-range.yaml",
        "kubernetes/config/etl-service-account.yaml",
    ]:
        results.append(check(
            governance_manifest in schema_run,
            f"Standalone Kubeconform step validates {governance_manifest}",
        ))
    print("\n========== SUMMARY ==========")
    passed = sum(results)
    failed = len(results) - passed
    print(f"Passed: {passed}")
    print(f"Failed: {failed}")
    if failed:
        print("CROSS-FILE KUBERNETES CI CONTRACT: FAIL")
        return 1
    print("CROSS-FILE KUBERNETES CI CONTRACT: PASS")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"VALIDATION ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(1)
