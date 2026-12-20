"""Airflow 3 DAG for Q2 2024 Gold validation and dbt build.

Deployment contract:
- Mount/clone the project into the Airflow runtime and set NYC_PROJECT_ROOT.
- Set DBT_PROFILES_DIR to a directory containing profiles.yml.
- Ensure dbt Core and dbt-duckdb are installed in the task runtime.
- The existing sources.yml contains Windows absolute paths. On Linux this DAG
  deliberately stops at the portability gate until those paths are parameterized.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from datetime import timedelta
from pathlib import Path

import pendulum
from airflow.sdk import dag, task

PROJECT_ROOT_ENV = "NYC_PROJECT_ROOT"
DEFAULT_PROJECT_ROOT = "/opt/airflow/project"
DBT_PROFILES_ENV = "DBT_PROFILES_DIR"
DBT_EXECUTABLE_ENV = "DBT_EXECUTABLE"

GOLD_FILES = (
    "dim_date.parquet",
    "dim_zone.parquet",
    "dim_borough.parquet",
    "fact_tlc_daily.parquet",
    "fact_tlc_zone_daily.parquet",
    "fact_311_daily_borough.parquet",
    "fact_weather_daily.parquet",
)


def _project_root() -> Path:
    root = Path(os.environ.get(PROJECT_ROOT_ENV, DEFAULT_PROJECT_ROOT)).expanduser()
    if not root.is_dir():
        raise FileNotFoundError(
            f"Project root is unavailable: {root}. Mount the project and set {PROJECT_ROOT_ENV}."
        )
    return root.resolve()


def _run_checked(command: list[str], cwd: Path, env: dict[str, str]) -> None:
    result = subprocess.run(
        command,
        cwd=str(cwd),
        env=env,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        check=False,
    )
    if result.stdout:
        print(result.stdout)
    if result.stderr:
        print(result.stderr)
    if result.returncode != 0:
        raise subprocess.CalledProcessError(
            result.returncode, command, output=result.stdout, stderr=result.stderr
        )


@dag(
    dag_id="nyc_q2_2024_city_intelligence_dbt",
    description="Validate the Q2 2024 Gold Parquet sources and build the dbt warehouse models and tests.",
    schedule=None,
    start_date=pendulum.datetime(2024, 4, 1, tz="UTC"),
    catchup=False,
    max_active_runs=1,
    default_args={
        "owner": "data-engineering",
        "retries": 1,
        "retry_delay": timedelta(minutes=5),
    },
    tags=["nyc", "gold", "dbt", "duckdb", "311", "weather", "q2-2024"],
)
def nyc_q2_2024_city_intelligence_dbt():
    @task
    def validate_gold_sources() -> str:
        root = _project_root()
        gold_dir = root / "data/gold/nyc_mobility_services_q2_2024"
        if not gold_dir.is_dir():
            raise FileNotFoundError(f"Q2 2024 Gold directory not found: {gold_dir}")

        missing = [name for name in GOLD_FILES if not (gold_dir / name).is_file()]
        if missing:
            raise FileNotFoundError(f"Missing Gold Parquet sources: {missing}")

        print(f"Validated {len(GOLD_FILES)} Q2 2024 Gold Parquet sources.")
        return str(gold_dir)

    @task
    def validate_dbt_source_portability(gold_directory: str) -> str:
        root = _project_root()
        gold_dir = Path(gold_directory).resolve()
        source_file = root / "dbt/models/sources.yml"
        if not source_file.is_file():
            raise FileNotFoundError(f"dbt sources.yml not found: {source_file}")

        source_text = source_file.read_text(encoding="utf-8")
        locations = re.findall(
            r"external_location:\s*['\"]([^'\"]+)['\"]", source_text
        )
        if len(locations) != len(GOLD_FILES):
            raise ValueError(
                f"Expected {len(GOLD_FILES)} external_location entries, found {len(locations)}."
            )

        env_pattern = re.compile(
            r"\{\{\s*env_var\(['\"]NYC_GOLD_ROOT['\"]\)\s*\}\}"
        )
        resolved_locations: list[Path] = []
        unresolved_templates: list[str] = []
        for location in locations:
            if env_pattern.search(location):
                gold_root = os.environ.get("NYC_GOLD_ROOT")
                if not gold_root:
                    unresolved_templates.append(location)
                    continue
                rendered = env_pattern.sub(gold_root.replace("\\", "/"), location)
                resolved_locations.append(Path(rendered))
            else:
                candidate = Path(location)
                if os.name != "nt" and re.match(r"^[A-Za-z]:[/\\]", location):
                    raise RuntimeError(
                        "dbt sources.yml still contains Windows absolute paths. "
                        "For Linux Airflow deployment, parameterize external_location "
                        "with env_var('NYC_GOLD_ROOT') and set NYC_GOLD_ROOT to the mounted Gold directory."
                    )
                resolved_locations.append(candidate if candidate.is_absolute() else root / candidate)

        if unresolved_templates:
            raise RuntimeError(
                "NYC_GOLD_ROOT is required to render dbt source paths: "
                f"{unresolved_templates}"
            )

        missing = [str(path) for path in resolved_locations if not path.is_file()]
        if missing:
            raise FileNotFoundError(f"dbt source paths do not resolve: {missing}")

        expected_paths = {str((gold_dir / name).resolve()) for name in GOLD_FILES}
        actual_paths = {str(path.resolve()) for path in resolved_locations}
        if expected_paths != actual_paths:
            raise ValueError(
                "dbt external_location paths do not match the validated Q2 Gold source set."
            )

        print("dbt external_location paths are portable and match all seven Gold sources.")
        return str(root / "dbt")

    @task
    def run_dbt_build(dbt_project_directory: str) -> None:
        root = _project_root()
        dbt_project = Path(dbt_project_directory).resolve()
        if not (dbt_project / "dbt_project.yml").is_file():
            raise FileNotFoundError(f"dbt_project.yml not found: {dbt_project}")

        profiles_dir_value = os.environ.get(DBT_PROFILES_ENV)
        if not profiles_dir_value:
            raise RuntimeError(
                f"Set {DBT_PROFILES_ENV} to the Airflow runtime directory containing profiles.yml."
            )
        profiles_dir = Path(profiles_dir_value).expanduser().resolve()
        if not (profiles_dir / "profiles.yml").is_file():
            raise FileNotFoundError(f"profiles.yml not found in: {profiles_dir}")

        dbt_executable = os.environ.get(DBT_EXECUTABLE_ENV, "dbt")
        executable_path = shutil.which(dbt_executable)
        if executable_path is None and not Path(dbt_executable).is_file():
            raise FileNotFoundError(
                f"dbt executable not found: {dbt_executable}. Install dbt Core and dbt-duckdb in the Airflow task runtime."
            )
        command = [
            executable_path or dbt_executable,
            "build",
            "--project-dir",
            str(dbt_project),
            "--profiles-dir",
            str(profiles_dir),
        ]
        env = os.environ.copy()
        _run_checked(command, root, env)
        print("dbt build completed. dbt build includes model execution and configured tests.")

    gold = validate_gold_sources()
    portable_sources = validate_dbt_source_portability(gold)
    run_dbt_build(portable_sources)


nyc_q2_2024_city_intelligence_dbt()
