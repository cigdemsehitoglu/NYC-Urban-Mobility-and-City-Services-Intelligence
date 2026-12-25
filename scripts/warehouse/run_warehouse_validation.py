from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError as exc:  # pragma: no cover - environment dependent
    raise SystemExit("PyYAML is required. Run with the project .venv Python.") from exc

SKIP_DIRS = {".git", ".venv", "venv", "target", "dbt_packages", "node_modules", "__pycache__", "backups"}
ADAPTERS = ("snowflake", "bigquery")


def find_dbt_project(root: Path) -> Path:
    matches: list[Path] = []
    for current, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        if "dbt_project.yml" in files:
            matches.append(Path(current))
    if len(matches) != 1:
        detail = "\n".join(str(p) for p in matches) or "No dbt_project.yml found."
        raise RuntimeError(f"Expected exactly one dbt_project.yml under {root}; found {len(matches)}.\n{detail}")
    return matches[0]


def profiles_file_candidates(project_dir: Path) -> list[Path]:
    candidates: list[Path] = []
    env_dir = os.environ.get("DBT_PROFILES_DIR")
    if env_dir:
        candidates.append(Path(env_dir).expanduser() / "profiles.yml")
    candidates.append(Path.home() / ".dbt" / "profiles.yml")
    candidates.append(project_dir / "profiles.yml")
    result: list[Path] = []
    seen: set[str] = set()
    for candidate in candidates:
        resolved = candidate.resolve()
        key = str(resolved).casefold()
        if key not in seen and resolved.is_file():
            seen.add(key)
            result.append(resolved)
    return result


def load_profiles(project_dir: Path, configured_profile: str) -> list[dict[str, Any]]:
    profile_sources: list[dict[str, Any]] = []
    for path in profiles_file_candidates(project_dir):
        try:
            profiles = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        except Exception as exc:
            raise RuntimeError(f"Could not parse dbt profiles file {path}: {exc}") from exc
        if not isinstance(profiles, dict):
            raise RuntimeError(f"dbt profiles file must contain a YAML mapping: {path}")
        profile_sources.append({"path": path, "profiles": profiles})
    if not profile_sources:
        raise RuntimeError(
            "profiles.yml not found in DBT_PROFILES_DIR, %USERPROFILE%/.dbt, or dbt project folder."
        )
    if not any(configured_profile in source["profiles"] for source in profile_sources):
        available = sorted({name for source in profile_sources for name in source["profiles"]})
        raise RuntimeError(
            f"Configured dbt profile '{configured_profile}' was not found. "
            f"Available profile names: {available}. No credential values were read into the report."
        )
    return profile_sources


def matching_outputs(profile_cfg: dict[str, Any], adapter: str) -> list[str]:
    outputs = profile_cfg.get("outputs") or {}
    return [
        str(name)
        for name, cfg in outputs.items()
        if isinstance(cfg, dict) and str(cfg.get("type", "")).lower() == adapter
    ]


def select_output_name(profile_cfg: dict[str, Any], adapter: str, candidates: list[str]) -> str:
    default_target = profile_cfg.get("target")
    if default_target in candidates:
        return str(default_target)
    if len(candidates) == 1:
        return candidates[0]
    named = [name for name in candidates if adapter in name.lower()]
    if len(named) == 1:
        return named[0]
    raise RuntimeError(
        f"Profile has multiple '{adapter}' outputs with no unambiguous choice: {candidates}. "
        "Set that profile's target or rename the intended output clearly."
    )


def select_adapter_profiles(
    profile_sources: list[dict[str, Any]], configured_profile: str
) -> dict[str, dict[str, str]]:
    selected: dict[str, dict[str, str]] = {}
    for adapter in ADAPTERS:
        # Prefer the profile named by dbt_project.yml when it contains this adapter.
        preferred: list[tuple[dict[str, Any], str, dict[str, Any], list[str]]] = []
        for source in profile_sources:
            cfg = source["profiles"].get(configured_profile)
            if isinstance(cfg, dict):
                outputs = matching_outputs(cfg, adapter)
                if outputs:
                    preferred.append((source, configured_profile, cfg, outputs))
        if preferred:
            source, profile_name, profile_cfg, outputs = preferred[0]
            target = select_output_name(profile_cfg, adapter, outputs)
            selected[adapter] = {
                "profile": profile_name,
                "target": target,
                "profiles_file": str(source["path"]),
            }
            continue

        # A warehouse may be maintained as a separate named dbt profile. Discover it
        # across the standard profiles.yml locations without exposing credentials.
        candidates: list[tuple[dict[str, Any], str, dict[str, Any], list[str]]] = []
        for source in profile_sources:
            for profile_name, profile_cfg in source["profiles"].items():
                if not isinstance(profile_cfg, dict):
                    continue
                outputs = matching_outputs(profile_cfg, adapter)
                if outputs:
                    candidates.append((source, str(profile_name), profile_cfg, outputs))

        # Remove duplicate profile definitions that are repeated in more than one
        # candidate profiles.yml file, while preserving source priority.
        unique: list[tuple[dict[str, Any], str, dict[str, Any], list[str]]] = []
        seen: set[tuple[str, str]] = set()
        for item in candidates:
            key = (str(item[0]["path"]).casefold(), item[1].casefold())
            if key not in seen:
                seen.add(key)
                unique.append(item)
        named = [item for item in unique if adapter in item[1].lower()]
        if len(named) == 1:
            chosen = named[0]
        elif len(unique) == 1:
            chosen = unique[0]
        elif len(unique) == 0:
            available = []
            for source in profile_sources:
                for profile_name, profile_cfg in source["profiles"].items():
                    if isinstance(profile_cfg, dict):
                        types = sorted({
                            str(cfg.get("type", "")).lower()
                            for cfg in (profile_cfg.get("outputs") or {}).values()
                            if isinstance(cfg, dict) and cfg.get("type")
                        })
                        available.append({"profile": str(profile_name), "adapter_types": types})
            raise RuntimeError(
                f"No '{adapter}' output was found in the discovered profiles.yml files. "
                f"Discovered profiles and adapter types: {available}. "
                "The validator will not invent a target or modify dbt configuration."
            )
        else:
            choices = [
                {"profile": item[1], "profiles_file": str(item[0]["path"]), "outputs": item[3]}
                for item in unique
            ]
            raise RuntimeError(
                f"Multiple '{adapter}' profiles were discovered and selection is ambiguous: {choices}. "
                "Set the intended profile explicitly in the dbt project or ask for a targeted profile selection."
            )

        source, profile_name, profile_cfg, outputs = chosen
        target = select_output_name(profile_cfg, adapter, outputs)
        selected[adapter] = {
            "profile": profile_name,
            "target": target,
            "profiles_file": str(source["path"]),
        }
    return selected


def find_dbt(project_root: Path) -> str:
    candidates = [project_root / ".venv" / "Scripts" / "dbt.exe", project_root / ".venv" / "Scripts" / "dbt"]
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    found = shutil.which("dbt")
    if found:
        return found
    raise RuntimeError("dbt executable not found. Activate the project .venv before running this tool.")


def run_dbt(dbt: str, args: list[str], cwd: Path, log_path: Path) -> tuple[bool, str]:
    cmd = [dbt, *args]
    completed = subprocess.run(cmd, cwd=str(cwd), text=True, capture_output=True, errors="replace")
    content = (
        f"COMMAND: {' '.join(cmd)}\nEXIT CODE: {completed.returncode}\n\n"
        f"--- STDOUT ---\n{completed.stdout}\n--- STDERR ---\n{completed.stderr}\n"
    )
    log_path.write_text(content, encoding="utf-8")
    combined = (completed.stdout + "\n" + completed.stderr).strip()
    tail = "\n".join(combined.splitlines()[-18:])
    return completed.returncode == 0, tail


def manifest_inventory(path: Path) -> dict[str, Any]:
    manifest_path = path / "manifest.json"
    if not manifest_path.is_file():
        raise RuntimeError(f"dbt manifest.json missing after compile: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    nodes = manifest.get("nodes", {})
    models = sorted(uid for uid, node in nodes.items() if node.get("resource_type") == "model")
    tests = sorted(uid for uid, node in nodes.items() if node.get("resource_type") == "test")
    store_failures = [
        uid for uid in tests if bool((nodes[uid].get("config") or {}).get("store_failures", False))
    ]
    return {
        "models": models,
        "tests": tests,
        "model_count": len(models),
        "test_count": len(tests),
        "store_failures_tests": store_failures,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project-root", required=True)
    parser.add_argument("--threads", type=int, default=2)
    args = parser.parse_args()

    project_root = Path(args.project_root).resolve()
    dbt_project_dir = find_dbt_project(project_root)
    project_cfg = yaml.safe_load((dbt_project_dir / "dbt_project.yml").read_text(encoding="utf-8")) or {}
    configured_profile = project_cfg.get("profile")
    if not configured_profile:
        raise RuntimeError("dbt_project.yml does not define a profile.")
    profile_sources = load_profiles(dbt_project_dir, str(configured_profile))
    targets = select_adapter_profiles(profile_sources, str(configured_profile))
    dbt = find_dbt(project_root)

    run_id = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    report_dir = project_root / "reports" / "warehouse_validation" / run_id
    report_dir.mkdir(parents=True, exist_ok=False)
    report: dict[str, Any] = {
        "run_id": run_id,
        "status": "RUNNING",
        "project_root": str(project_root),
        "dbt_project_dir": str(dbt_project_dir),
        "configured_profile": str(configured_profile),
        "dbt_executable": dbt,
        "targets": {},
        "cross_target": {},
        "warehouse_mutations": False,
        "notes": [
            "No dbt run/build command is invoked.",
            "Each adapter is resolved from the configured profile first, then uniquely discovered from standard profiles.yml locations.",
            "dbt debug and compile run against both adapters; dbt test runs existing tests plus the row-count contract.",
            "Tests with store_failures enabled are blocked to avoid creating warehouse relations.",
            "Credential values are never copied into the JSON report.",
        ],
    }

    print("=== WAREHOUSE VALIDATION ===")
    print(f"dbt project: {dbt_project_dir}")
    print(f"dbt configured profile: {configured_profile}")
    for adapter in ADAPTERS:
        print(f"{adapter.title()} profile/target: {targets[adapter]['profile']} / {targets[adapter]['target']}")
    print("Warehouse write policy: READ-ONLY (no dbt run/build)")
    print(f"Report directory: {report_dir}")

    inventories: dict[str, dict[str, Any]] = {}
    failures: list[str] = []

    for adapter in ADAPTERS:
        target_cfg = targets[adapter]
        profile_name = target_cfg["profile"]
        target = target_cfg["target"]
        profiles_file = Path(target_cfg["profiles_file"])
        target_dir = report_dir / adapter
        target_dir.mkdir()
        target_path = target_dir / "dbt_target"
        common = [
            "--project-dir", str(dbt_project_dir),
            "--profiles-dir", str(profiles_file.parent),
            "--profile", profile_name,
            "--target", target,
        ]
        entry: dict[str, Any] = {
            "adapter": adapter,
            "profile": profile_name,
            "profiles_file": str(profiles_file),
            "target": target,
            "debug": "NOT_RUN",
            "compile": "NOT_RUN",
            "test": "NOT_RUN",
        }
        report["targets"][adapter] = entry

        ok, tail = run_dbt(dbt, ["debug", *common], dbt_project_dir, target_dir / "dbt_debug.log")
        entry["debug"] = "PASS" if ok else "FAIL"
        if not ok:
            entry["debug_tail"] = tail
            failures.append(f"{adapter}: dbt debug failed")
            print(f"{adapter}: debug=FAIL")
            continue

        compile_args = ["compile", *common, "--target-path", str(target_path), "--threads", str(args.threads)]
        ok, tail = run_dbt(dbt, compile_args, dbt_project_dir, target_dir / "dbt_compile.log")
        entry["compile"] = "PASS" if ok else "FAIL"
        if not ok:
            entry["compile_tail"] = tail
            failures.append(f"{adapter}: dbt compile failed")
            print(f"{adapter}: debug={entry['debug']} compile=FAIL")
            continue

        try:
            inventory = manifest_inventory(target_path)
        except Exception as exc:
            entry["manifest_error"] = str(exc)
            failures.append(f"{adapter}: compiled manifest validation failed")
            continue
        inventories[adapter] = inventory
        entry["model_count"] = inventory["model_count"]
        entry["test_count"] = inventory["test_count"]
        entry["new_row_count_test_present"] = any(
            uid.endswith(".assert_q2_warehouse_mart_row_counts") for uid in inventory["tests"]
        )
        entry["store_failures_tests"] = inventory["store_failures_tests"]

        if not entry["new_row_count_test_present"]:
            entry["test"] = "BLOCKED"
            failures.append(f"{adapter}: row-count contract test not present in compiled manifest")
        elif inventory["store_failures_tests"]:
            entry["test"] = "BLOCKED_STORE_FAILURES_ENABLED"
            failures.append(f"{adapter}: store_failures enabled; refused to execute potentially writing tests")
        else:
            test_args = ["test", *common, "--target-path", str(target_path), "--threads", str(args.threads)]
            ok, tail = run_dbt(dbt, test_args, dbt_project_dir, target_dir / "dbt_test.log")
            entry["test"] = "PASS" if ok else "FAIL"
            if not ok:
                entry["test_tail"] = tail
                failures.append(f"{adapter}: dbt test failed")
        print(
            f"{adapter}: debug={entry['debug']} compile={entry['compile']} test={entry['test']} "
            f"models={entry['model_count']} tests={entry['test_count']}"
        )

    if len(inventories) == 2:
        model_equal = inventories["snowflake"]["models"] == inventories["bigquery"]["models"]
        test_equal = inventories["snowflake"]["tests"] == inventories["bigquery"]["tests"]
        report["cross_target"] = {
            "model_inventory_equal": model_equal,
            "test_inventory_equal": test_equal,
            "snowflake_model_count": inventories["snowflake"]["model_count"],
            "bigquery_model_count": inventories["bigquery"]["model_count"],
            "snowflake_test_count": inventories["snowflake"]["test_count"],
            "bigquery_test_count": inventories["bigquery"]["test_count"],
        }
        if not model_equal or not test_equal:
            failures.append("Snowflake and BigQuery dbt resource inventories differ")

    all_targets_pass = len(report["targets"]) == 2 and all(
        item.get("debug") == "PASS" and item.get("compile") == "PASS" and item.get("test") == "PASS"
        for item in report["targets"].values()
    )
    report["status"] = "PASS" if all_targets_pass and not failures else "FAIL"
    report["failures"] = failures
    report["report_dir"] = str(report_dir)
    (report_dir / "warehouse_validation.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    lines = [
        "# Warehouse Validation", "", f"- Run ID: `{run_id}`", f"- Status: **{report['status']}**",
        f"- dbt project: `{dbt_project_dir}`", f"- Configured profile: `{configured_profile}`",
        "- Warehouse writes: **None (dbt run/build not invoked)**", "", "## Adapter results", "",
        "| Adapter | Profile | Target | Debug | Compile | Test | Models | Tests |",
        "|---|---|---|---|---|---|---:|---:|",
    ]
    for adapter, entry in report["targets"].items():
        lines.append(
            f"| {adapter} | {entry.get('profile')} | {entry.get('target')} | {entry.get('debug')} | "
            f"{entry.get('compile')} | {entry.get('test')} | {entry.get('model_count', '—')} | {entry.get('test_count', '—')} |"
        )
    if report.get("cross_target"):
        lines += [
            "", "## Cross-target resource parity", "",
            f"- Model inventory equal: **{report['cross_target']['model_inventory_equal']}**",
            f"- Test inventory equal: **{report['cross_target']['test_inventory_equal']}**",
        ]
    lines += ["", "## Failures", ""]
    lines += [f"- {item}" for item in failures] if failures else ["- None"]
    lines += [
        "", "## Contract checked", "", "| dbt mart | Expected rows |", "|---|---:|",
        "| `mart_daily_mobility_weather` | 91 |", "| `mart_borough_311_service` | 545 |",
        "| `mart_zone_activity_quarterly` | 261 |", "",
        "This is an adapter-neutral row-count contract. It is not a byte-for-byte cross-warehouse data diff.",
    ]
    (report_dir / "warehouse_validation_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"Warehouse validation: {report['status']}")
    print(f"JSON: {report_dir / 'warehouse_validation.json'}")
    print(f"Summary: {report_dir / 'warehouse_validation_summary.md'}")
    if failures:
        for failure in failures:
            print(f"FAIL: {failure}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
