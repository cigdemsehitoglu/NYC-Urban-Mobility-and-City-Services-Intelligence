from __future__ import annotations

import ast
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

DAG_DIR = ROOT / "orchestration/airflow/dags"
CONTRACT_VALIDATOR = ROOT / "orchestration/airflow/validate_orchestration_contracts.py"
RAW_TLC = ROOT / "data/bronze/tlc/yellow_tripdata_2024_raw"
SILVER = ROOT / "data/silver/tlc/yellow_trips_2024_incremental_v1"
MANIFEST = SILVER / "manifest.json"
RUN_LOG = SILVER / "runs/run_log.jsonl"
GOLD = ROOT / "data/gold/nyc_mobility_services_q2_2024"
DBT_PROJECT = ROOT / "dbt"
DBT_SOURCES = DBT_PROJECT / "models/sources.yml"
DBT_PROFILE = Path.home() / ".dbt/profiles.yml"
DBT_EXECUTABLE = ROOT / ".venv/Scripts/dbt.exe"

GOLD_FILES = {
    "dim_date.parquet",
    "dim_zone.parquet",
    "dim_borough.parquet",
    "fact_tlc_daily.parquet",
    "fact_tlc_zone_daily.parquet",
    "fact_311_daily_borough.parquet",
    "fact_weather_daily.parquet",
}

checks: list[tuple[str, bool, str]] = []


def record(name: str, passed: bool, detail: str = "") -> None:
    checks.append((name, passed, detail))
    status = "PASS" if passed else "FAIL"
    suffix = f" | {detail}" if detail else ""
    print(f"{status} | {name}{suffix}")


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    print("NYC URBAN MOBILITY — LOCAL ORCHESTRATION PREFLIGHT")
    print(f"Project root: {ROOT}")
    print("Mode: READ-ONLY PREFLIGHT; ETL AND DBT WILL NOT BE EXECUTED")
    print("=" * 72)

    # DAG file and Python syntax checks.
    dag_files = [
        DAG_DIR / "nyc_tlc_incremental_pipeline.py",
        DAG_DIR / "nyc_city_intelligence_dbt.py",
    ]
    dag_syntax_ok = True
    dag_details = []
    for dag_file in dag_files:
        if not dag_file.is_file():
            dag_syntax_ok = False
            dag_details.append(f"missing: {dag_file.name}")
            continue
        try:
            ast.parse(dag_file.read_text(encoding="utf-8"), filename=str(dag_file))
            dag_details.append(f"{dag_file.name}=syntax-ok")
        except SyntaxError as exc:
            dag_syntax_ok = False
            dag_details.append(f"{dag_file.name}=syntax-error:{exc}")
    record("Airflow DAG source files and syntax", dag_syntax_ok, "; ".join(dag_details))

    # Existing AST contract validator. This validates source contracts only.
    if CONTRACT_VALIDATOR.is_file():
        result = subprocess.run(
            [sys.executable, str(CONTRACT_VALIDATOR)],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        contract_ok = result.returncode == 0
        record(
            "Airflow DAG orchestration contracts",
            contract_ok,
            "validator exit code=" + str(result.returncode),
        )
        if result.stdout.strip():
            print("--- Contract validator output ---")
            print(result.stdout.strip())
        if result.stderr.strip():
            print("--- Contract validator stderr ---")
            print(result.stderr.strip())
    else:
        record("Airflow DAG orchestration contracts", False, "contract validator missing")

    # Annual TLC Bronze inventory.
    source_files = sorted(RAW_TLC.glob("yellow_tripdata_2024-*.parquet")) if RAW_TLC.is_dir() else []
    actual_months = {
        match.group(1)
        for path in source_files
        if (match := re.search(r"yellow_tripdata_(2024-\d{2})\.parquet$", path.name))
    }
    expected_months = {f"2024-{month:02d}" for month in range(1, 13)}
    record(
        "TLC Bronze monthly inventory",
        len(source_files) == 12 and actual_months == expected_months,
        f"found={len(source_files)}; expected=12",
    )

    # Incremental Silver manifest and its referenced output files.
    manifest_ok = False
    manifest = None
    manifest_entries = {}
    if MANIFEST.is_file():
        try:
            manifest = load_json(MANIFEST)
            manifest_entries = manifest.get("files", {})
            manifest_ok = len(manifest_entries) == 12
            for month, entry in manifest_entries.items():
                accepted_rel = entry.get("accepted_path", "")
                rejected_rel = entry.get("rejected_path", "")
                accepted_path = ROOT / accepted_rel
                rejected_path = ROOT / rejected_rel
                entry_ok = (
                    entry.get("status") == "SUCCESS"
                    and len(entry.get("sha256", "")) == 64
                    and entry.get("input_records")
                    == entry.get("accepted_records", -1) + entry.get("rejected_records", -1)
                    and accepted_path.is_file()
                    and rejected_path.is_file()
                    and all(entry.get("validation", {}).values())
                )
                manifest_ok = manifest_ok and entry_ok
        except Exception as exc:  # Report validation issue, do not modify source.
            manifest_ok = False
            print(f"Manifest read error: {type(exc).__name__}: {exc}")
    record(
        "Incremental Silver manifest and partition references",
        manifest_ok,
        f"monthly entries={len(manifest_entries)}; expected=12",
    )

    # Run log shape and latest run status.
    log_ok = False
    event_counts: Counter[str] = Counter()
    if RUN_LOG.is_file():
        try:
            events = [
                json.loads(line)
                for line in RUN_LOG.read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            event_counts = Counter(str(event.get("event", "UNKNOWN")) for event in events)
            completions = [event for event in events if event.get("event") == "RUN_COMPLETED"]
            log_ok = bool(completions) and completions[-1].get("status") == "SUCCESS"
            print("Run log events:", dict(sorted(event_counts.items())))
        except Exception as exc:
            print(f"Run log read error: {type(exc).__name__}: {exc}")
    record(
        "Incremental Silver run log",
        log_ok,
        f"RUN_COMPLETED={event_counts.get('RUN_COMPLETED', 0)}; latest status=SUCCESS required",
    )

    # Q2 Gold inputs.
    gold_present = sorted(name for name in GOLD_FILES if (GOLD / name).is_file())
    record(
        "Q2 2024 Gold source inventory",
        len(gold_present) == len(GOLD_FILES),
        f"found={len(gold_present)}/7",
    )

    # Windows dbt source paths must resolve to the seven current Gold Parquet files.
    source_paths_ok = False
    source_count = 0
    if DBT_SOURCES.is_file():
        try:
            source_text = DBT_SOURCES.read_text(encoding="utf-8")
            locations = re.findall(r"external_location:\s*[\"']([^\"']+)[\"']", source_text)
            source_count = len(locations)
            resolved = {Path(location).resolve() for location in locations}
            expected = {(GOLD / name).resolve() for name in GOLD_FILES}
            source_paths_ok = source_count == 7 and resolved == expected and all(path.is_file() for path in resolved)
        except Exception as exc:
            print(f"dbt sources read error: {type(exc).__name__}: {exc}")
    record(
        "dbt Gold external_location mapping (Windows)",
        source_paths_ok,
        f"external_location entries={source_count}; expected=7",
    )

    # dbt executable and profile availability (existence only; do not read secrets).
    record("dbt project file", (DBT_PROJECT / "dbt_project.yml").is_file())
    record("dbt executable available", DBT_EXECUTABLE.is_file(), str(DBT_EXECUTABLE))
    record("dbt profiles.yml available", DBT_PROFILE.is_file(), str(DBT_PROFILE))

    print("=" * 72)
    failed = [name for name, passed, _ in checks if not passed]
    print(f"Checks passed: {len(checks) - len(failed)}/{len(checks)}")
    print(f"Checks failed: {len(failed)}")
    if failed:
        print("Failed checks:", ", ".join(failed))
        print("LOCAL ORCHESTRATION PREFLIGHT: FAIL")
        return 1

    print("LOCAL ORCHESTRATION PREFLIGHT: PASS")
    print("No TLC ETL command was executed.")
    print("No dbt command was executed.")
    print("No source, manifest, run log, or warehouse file was modified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
