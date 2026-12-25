from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError as exc:  # pragma: no cover - environment dependent
    raise SystemExit("PyYAML is required. Run this script with the project's .venv Python.") from exc

TEST_SQL = """-- Adapter-neutral Q2 mart row-count contract.
-- This is intentionally read-only: dbt test executes a SELECT and expects zero rows.
with observed as (
    select
        'mart_daily_mobility_weather' as model_name,
        count(*) as observed_rows,
        91 as expected_rows
    from {{ ref('mart_daily_mobility_weather') }}

    union all

    select
        'mart_borough_311_service' as model_name,
        count(*) as observed_rows,
        545 as expected_rows
    from {{ ref('mart_borough_311_service') }}

    union all

    select
        'mart_zone_activity_quarterly' as model_name,
        count(*) as observed_rows,
        261 as expected_rows
    from {{ ref('mart_zone_activity_quarterly') }}
)

select *
from observed
where observed_rows <> expected_rows
"""

SKIP_DIRS = {".git", ".venv", "venv", "target", "dbt_packages", "node_modules", "__pycache__", "backups"}


def find_dbt_project(root: Path) -> Path:
    matches: list[Path] = []
    for current, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        if "dbt_project.yml" in files:
            matches.append(Path(current))
    if len(matches) != 1:
        detail = "\n".join(str(p) for p in matches) or "No dbt_project.yml found."
        raise RuntimeError(
            f"Expected exactly one dbt_project.yml under {root}; found {len(matches)}.\n{detail}"
        )
    return matches[0]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project-root", required=True)
    args = parser.parse_args()

    project_root = Path(args.project_root).resolve()
    if not project_root.is_dir():
        raise SystemExit(f"Project root not found: {project_root}")

    dbt_dir = find_dbt_project(project_root)
    project_cfg = yaml.safe_load((dbt_dir / "dbt_project.yml").read_text(encoding="utf-8")) or {}
    test_paths = project_cfg.get("test-paths", ["tests"])
    if isinstance(test_paths, str):
        test_paths = [test_paths]
    if not test_paths:
        raise SystemExit("dbt_project.yml has no test-paths configured.")

    # Use the first configured dbt test path; it is the canonical location for this singular test.
    test_root = (dbt_dir / str(test_paths[0])).resolve()
    try:
        test_root.relative_to(dbt_dir.resolve())
    except ValueError:
        raise SystemExit("Configured dbt test path resolves outside the dbt project; refusing to write.")

    destination = test_root / "warehouse_validation" / "assert_q2_warehouse_mart_row_counts.sql"
    destination.parent.mkdir(parents=True, exist_ok=True)

    if destination.exists():
        existing = destination.read_text(encoding="utf-8")
        if existing != TEST_SQL:
            raise SystemExit(
                f"Refusing to overwrite an existing test with different content: {destination}"
            )
        status = "ALREADY_PRESENT"
    else:
        destination.write_text(TEST_SQL, encoding="utf-8", newline="\n")
        status = "INSTALLED"

    result = {
        "status": "PASS",
        "installation_status": status,
        "project_root": str(project_root),
        "dbt_project_dir": str(dbt_dir),
        "dbt_profile": project_cfg.get("profile"),
        "test_path": str(destination),
        "test_name": "assert_q2_warehouse_mart_row_counts",
        "expected_mart_rows": {
            "mart_daily_mobility_weather": 91,
            "mart_borough_311_service": 545,
            "mart_zone_activity_quarterly": 261,
        },
        "warehouse_mutations": False,
    }
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
