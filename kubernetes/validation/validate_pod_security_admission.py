from __future__ import annotations

import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
NAMESPACE_PATH = ROOT / "kubernetes/compatibility-copies/namespace.yaml"
FIXTURE_PATH = ROOT / "kubernetes/tests/admission/pod-security-violating-pod.yaml"
WORKFLOW_PATH = ROOT / ".github/workflows/kubernetes-ci.yml"
PREFLIGHT_PATH = ROOT / "kubernetes/validation/run_kubernetes_preflight.ps1"


def load_yaml(path: Path) -> dict:
    value = yaml.safe_load(path.read_text(encoding="utf-8-sig"))
    if not isinstance(value, dict):
        raise ValueError(f"Expected YAML mapping: {path}")
    return value


def check(condition: bool, description: str) -> None:
    print(f"{'PASS' if condition else 'FAIL'} | {description}")
    if not condition:
        raise AssertionError(description)


def main() -> int:
    print("========== POD SECURITY ADMISSION CONTRACT ==========")
    namespace = load_yaml(NAMESPACE_PATH)
    fixture = load_yaml(FIXTURE_PATH)
    workflow = load_yaml(WORKFLOW_PATH)
    preflight = PREFLIGHT_PATH.read_text(encoding="utf-8-sig")

    labels = namespace.get("metadata", {}).get("labels", {})
    check(labels.get("pod-security.kubernetes.io/enforce") == "restricted",
          "Namespace enforces the restricted Pod Security Standard")

    metadata = fixture.get("metadata", {})
    pod = fixture.get("spec", {})
    containers = pod.get("containers", [])
    check(fixture.get("apiVersion") == "v1" and fixture.get("kind") == "Pod",
          "Negative fixture is a core/v1 Pod")
    check(metadata.get("name") == "pod-security-privileged" and metadata.get("namespace") == "nyc-mobility",
          "Negative fixture targets the project Namespace")
    check(pod.get("serviceAccountName") == "nyc-mobility-etl" and pod.get("automountServiceAccountToken") is False,
          "Negative fixture uses the dedicated token-disabled ServiceAccount")
    pod_security = pod.get("securityContext", {})
    check(pod_security.get("runAsNonRoot") is True and pod_security.get("runAsUser") == 10001,
          "Pod-level identity remains non-root")
    check(pod_security.get("seccompProfile", {}).get("type") == "RuntimeDefault",
          "Pod-level seccomp remains RuntimeDefault")
    check(len(containers) == 1, "Negative fixture contains exactly one container")

    if len(containers) == 1:
        container = containers[0]
        security = container.get("securityContext", {})
        resources = container.get("resources", {})
        requests = resources.get("requests", {})
        limits = resources.get("limits", {})
        check(security.get("privileged") is True,
              "The fixture has the single deliberate restricted-policy violation: privileged mode")
        check(security.get("allowPrivilegeEscalation") is False and security.get("capabilities", {}).get("drop") == ["ALL"],
              "Other container security controls remain compliant")
        check(requests.get("cpu") == "100m" and requests.get("memory") == "128Mi"
              and limits.get("cpu") == "500m" and limits.get("memory") == "512Mi",
              "Fixture resource values remain within namespace governance limits")

    steps = workflow["jobs"]["kubernetes-integration"]["steps"]
    validator_step = next((i for i, step in enumerate(steps)
                           if "validate_pod_security_admission.py" in step.get("run", "")), None)
    schema_step = next((i for i, step in enumerate(steps)
                        if step.get("name") == "Validate Kubernetes schemas with Kubeconform"), None)
    governance_step = next((i for i, step in enumerate(steps)
                            if step.get("name") == "Apply Namespace resource governance policies"), None)
    admission_step = next((i for i, step in enumerate(steps)
                           if step.get("name") == "Verify Pod Security Admission rejects a privileged Pod"), None)
    integration_step = next((i for i, step in enumerate(steps)
                             if step.get("name") == "Run incremental ETL integration test Job"), None)
    fixture_step = next((i for i, step in enumerate(steps)
                         if step.get("name") == "Run ETL fixture workload in Kubernetes"), None)

    check(validator_step is not None, "GitHub Actions runs the Pod Security Admission contract validator")
    check(schema_step is not None and validator_step < schema_step,
          "Pod Security contract validation runs before cluster deployment")
    check(governance_step is not None and admission_step is not None and integration_step is not None and fixture_step is not None,
          "Workflow contains governance, PSA admission, and both Job steps")
    if None not in (governance_step, admission_step, integration_step, fixture_step):
        check(governance_step < admission_step < integration_step < fixture_step,
              "Governance and PSA negative admission run before both Kubernetes Jobs")

    admission_run = steps[admission_step].get("run", "") if admission_step is not None else ""
    check("kubectl create --dry-run=server" in admission_run
          and "kubernetes/tests/admission/pod-security-violating-pod.yaml" in admission_run,
          "CI submits the negative fixture through Kubernetes server-side admission")
    check("violates PodSecurity" in admission_run and "restricted" in admission_run,
          "CI requires the rejection to identify the restricted Pod Security policy")
    check("validate_pod_security_admission.py" in preflight,
          "Local preflight includes the Pod Security Admission contract validator")

    print("POD SECURITY ADMISSION CONTRACT: PASS")
    print("This is a static contract check; API-server rejection is only proven by the later kind run.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"POD SECURITY ADMISSION CONTRACT: FAIL | {type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(1)
