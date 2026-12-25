import json
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]


def load_yaml(relative_path):
    path = ROOT / relative_path
    with path.open("r", encoding="utf-8-sig") as file:
        return yaml.safe_load(file)


def main():
    namespace = load_yaml("kubernetes/compatibility-copies/namespace.yaml")
    job = load_yaml("kubernetes/jobs/incremental-etl-integration-test-job.yaml")
    workflow = load_yaml(".github/workflows/kubernetes-ci.yml")

    dockerfile = (ROOT / "docker/kubernetes/Dockerfile").read_text(
        encoding="utf-8-sig"
    )

    steps = workflow["jobs"]["kubernetes-integration"]["steps"]
    step_map = {step.get("name"): step for step in steps}

    namespace_name = namespace["metadata"]["name"]
    job_metadata = job["metadata"]
    container = job["spec"]["template"]["spec"]["containers"][0]
    image = container["image"]

    passed = 0
    failed = 0

    def check(condition, description):
        nonlocal passed, failed
        if condition:
            passed += 1
            print(f"PASS | {description}")
        else:
            failed += 1
            print(f"FAIL | {description}")

    print("========== CROSS-FILE INTEGRATION VALIDATION ==========")

    check(
        job_metadata["namespace"] == namespace_name,
        "Job namespace matches Namespace manifest",
    )

    check(
        job_metadata["name"] == "incremental-etl-integration-test",
        "Job name is correct",
    )

    check(
        container["imagePullPolicy"] == "Never",
        "Job uses local image pull policy",
    )

    check(
        image == "nyc-mobility-k8s-test:ci",
        "Job image name is correct",
    )

    build_step = step_map.get("Build integration test image", {})
    load_step = step_map.get("Load image into kind", {})

    check(
        f"--tag {image}" in build_step.get("run", ""),
        "Docker build tag matches Job image",
    )

    check(
        image in load_step.get("run", ""),
        "kind image load matches Job image",
    )

    cluster_step = step_map.get("Create ephemeral kind cluster", {})
    cluster_name = cluster_step.get("with", {}).get("cluster_name")

    check(
        cluster_name == "nyc-mobility-ci"
        and f"--name {cluster_name}" in load_step.get("run", ""),
        "kind cluster name is consistent",
    )

    entrypoint_lines = [
        line.strip()
        for line in dockerfile.splitlines()
        if line.strip().startswith("ENTRYPOINT ")
    ]

    entrypoint_valid = False

    if len(entrypoint_lines) == 1:
        try:
            entrypoint = json.loads(
                entrypoint_lines[0][len("ENTRYPOINT "):]
            )
            entrypoint_valid = entrypoint == [
                "python",
                "scripts/etl/test_tlc_incremental_pipeline.py",
            ]
        except json.JSONDecodeError:
            pass

    check(entrypoint_valid, "Docker entrypoint invokes ETL recovery tests")

    for source in [
        "scripts/etl/tlc_incremental_pipeline.py",
        "scripts/etl/test_tlc_incremental_pipeline.py",
    ]:
        check(
            re.search(
                r"(?m)^COPY\s+" + re.escape(source) + r"\s",
                dockerfile,
            ) is not None,
            f"Dockerfile copies {source}",
        )

    dry_run = step_map.get("Validate Job against Kubernetes API", {}).get(
        "run", ""
    )
    run_job = step_map.get("Run incremental ETL integration test Job", {}).get(
        "run", ""
    )

    check(
        "kubernetes/compatibility-copies/namespace.yaml" in step_map.get(
            "Apply Kubernetes namespace", {}
        ).get("run", ""),
        "CI applies the expected namespace manifest",
    )

    check(
        "kubernetes/jobs/incremental-etl-integration-test-job.yaml" in dry_run,
        "API dry-run validates the expected Job manifest",
    )

    check(
        job_metadata["name"] in run_job
        and namespace_name in run_job,
        "CI executes the expected Job in the expected namespace",
    )

    print("\n========== VALIDATION SUMMARY ==========")
    print(f"Passed: {passed}")
    print(f"Failed: {failed}")

    if failed:
        print("CROSS-FILE INTEGRATION VALIDATION: FAIL")
        return 1

    print("CROSS-FILE INTEGRATION VALIDATION: PASS")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(f"VALIDATION ERROR: {type(exc).__name__}: {exc}")
        sys.exit(1)
