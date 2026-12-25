from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

try:
    import duckdb
except ImportError:  # Lazy environment check; statistical helper tests remain runnable without DuckDB.
    duckdb = None

import numpy as np
import pandas as pd


def _quote_identifier(value: str) -> str:
    return '"' + value.replace('"', '""') + '"'


def find_parquet_files(project_root: Path, config: dict[str, Any], input_path: str | None = None) -> list[Path]:
    if input_path:
        candidate = Path(input_path)
        if not candidate.is_absolute():
            candidate = project_root / candidate
        candidate = candidate.resolve()
        if candidate.is_file() and candidate.suffix.lower() == ".parquet":
            files = [candidate]
        elif candidate.is_dir():
            files = sorted(p.resolve() for p in candidate.rglob("*.parquet"))
        else:
            raise FileNotFoundError(f"Input path does not exist or is not Parquet: {candidate}")
        if not files:
            raise FileNotFoundError(f"No Parquet files found under: {candidate}")
        return files

    gold_root = (project_root / config["source_gold_root"]).resolve()
    if not gold_root.exists():
        raise FileNotFoundError(f"Gold root not found: {gold_root}")

    target_name = config["source_table"]
    matching_dirs = [p for p in gold_root.rglob(target_name) if p.is_dir()]
    files: list[Path] = []
    for directory in matching_dirs:
        files.extend(p.resolve() for p in directory.rglob("*.parquet"))
    if not files:
        raise FileNotFoundError(
            f"Could not locate Parquet files in a directory named '{target_name}' under {gold_root}. "
            "Pass --input-path with the exact Gold table directory or Parquet file."
        )
    return sorted(set(files))


def _sql_file_list(files: list[Path]) -> str:
    escaped = ["'" + p.as_posix().replace("'", "''") + "'" for p in files]
    return "[" + ", ".join(escaped) + "]"


def _resolve_column(columns: list[str], explicit: str | None, candidates: list[str], role: str) -> str:
    lookup = {name.lower(): name for name in columns}
    if explicit:
        if explicit.lower() not in lookup:
            raise ValueError(f"Configured {role} column '{explicit}' not found. Available columns: {columns}")
        return lookup[explicit.lower()]
    for candidate in candidates:
        if candidate.lower() in lookup:
            return lookup[candidate.lower()]
    raise ValueError(
        f"Could not identify the {role} column. Available columns: {columns}. "
        f"Set data_columns.{role} in config/experiment_config.json."
    )


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_zone_daily(
    files: list[Path],
    config: dict[str, Any],
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any], list[dict[str, Any]]]:
    if duckdb is None:
        raise RuntimeError("DuckDB is required to read the Gold Parquet input. Use the project .venv where duckdb is installed.")
    file_list_sql = _sql_file_list(files)
    connection = duckdb.connect(database=":memory:")
    try:
        description = connection.execute(f"DESCRIBE SELECT * FROM read_parquet({file_list_sql})").fetchdf()
        columns = description["column_name"].astype(str).tolist()

        mapping = config.get("data_columns", {})
        candidates = config.get("column_candidates", {})
        date_col = _resolve_column(columns, mapping.get("date"), candidates["date"], "date")
        zone_col = _resolve_column(columns, mapping.get("zone"), candidates["zone"], "zone")
        count_col = _resolve_column(columns, mapping.get("trip_count"), candidates["trip_count"], "trip_count")

        sql = f"""
            SELECT
                TRY_CAST({_quote_identifier(date_col)} AS DATE) AS pickup_date,
                NULLIF(TRIM(CAST({_quote_identifier(zone_col)} AS VARCHAR)), '') AS zone_id,
                TRY_CAST({_quote_identifier(count_col)} AS DOUBLE) AS trip_count
            FROM read_parquet({file_list_sql})
        """
        raw = connection.execute(sql).fetchdf()
    finally:
        connection.close()

    raw["pickup_date"] = pd.to_datetime(raw["pickup_date"], errors="coerce")
    raw["zone_id"] = raw["zone_id"].astype("string").str.strip()
    raw["trip_count"] = pd.to_numeric(raw["trip_count"], errors="coerce")

    quality: dict[str, Any] = {
        "source_table": config["source_table"],
        "source_files": len(files),
        "raw_rows": int(len(raw)),
        "resolved_columns": {"date": date_col, "zone": zone_col, "trip_count": count_col},
        "null_or_unparseable_dates": int(raw["pickup_date"].isna().sum()),
        "null_or_blank_zone_ids": int(raw["zone_id"].isna().sum()),
        "null_or_unparseable_trip_counts": int(raw["trip_count"].isna().sum()),
    }

    if raw.empty:
        raise ValueError("The selected Gold table contains no rows.")
    if quality["null_or_unparseable_dates"] or quality["null_or_blank_zone_ids"] or quality["null_or_unparseable_trip_counts"]:
        raise ValueError(f"Null or unparseable source values found. Review input_quality.json fields: {quality}")
    if not np.isfinite(raw["trip_count"].to_numpy(dtype=float)).all():
        raise ValueError("Non-finite trip_count values found.")
    if (raw["trip_count"] < 0).any():
        raise ValueError("Negative trip_count values found. No automatic filtering is permitted.")

    duplicate_rows = int(raw.duplicated(subset=["pickup_date", "zone_id"], keep=False).sum())
    duplicate_groups = int(
        raw.loc[raw.duplicated(subset=["pickup_date", "zone_id"], keep=False), ["pickup_date", "zone_id"]]
        .drop_duplicates()
        .shape[0]
    )
    quality["duplicate_zone_date_rows"] = duplicate_rows
    quality["duplicate_zone_date_groups"] = duplicate_groups
    if duplicate_rows and not config["data_assumptions"].get("allow_duplicate_zone_date_grain", False):
        raise ValueError(
            f"Found {duplicate_groups} duplicate zone/date groups ({duplicate_rows} rows). "
            "The Gold fact grain must be resolved before experiment analysis."
        )

    year = int(config["year"])
    out_of_year = int((raw["pickup_date"].dt.year != year).sum())
    quality["out_of_configured_year_rows"] = out_of_year
    if out_of_year:
        raise ValueError(f"Found {out_of_year} rows outside configured year {year}.")

    baseline_start = pd.Timestamp(config["baseline_period"]["start"])
    baseline_end = pd.Timestamp(config["baseline_period"]["end"])
    eval_start = pd.Timestamp(config["evaluation_period"]["start"])
    eval_end = pd.Timestamp(config["evaluation_period"]["end"])
    year_start = pd.Timestamp(year=year, month=1, day=1)
    year_end = pd.Timestamp(year=year, month=12, day=31)
    if not (baseline_start == year_start and eval_end == year_end and baseline_end + pd.Timedelta(days=1) == eval_start):
        raise ValueError("Configured periods must form a contiguous split covering the full configured calendar year.")
    if not (baseline_start <= baseline_end < eval_start <= eval_end):
        raise ValueError("Invalid baseline/evaluation date boundaries.")

    expected_dates = pd.date_range(year_start, year_end, freq="D")
    observed_dates = pd.DatetimeIndex(raw["pickup_date"].drop_duplicates().sort_values())
    missing_calendar_dates = expected_dates.difference(observed_dates)
    quality["calendar_days_expected"] = int(len(expected_dates))
    quality["calendar_days_observed"] = int(len(observed_dates))
    quality["calendar_dates_missing_globally"] = [d.strftime("%Y-%m-%d") for d in missing_calendar_dates]
    if config["data_assumptions"].get("require_all_dates_in_year_at_least_once", True) and len(missing_calendar_dates):
        raise ValueError(
            f"Gold table has no rows for {len(missing_calendar_dates)} calendar dates. "
            "Resolve source completeness before treating absent zone/date pairs as zero."
        )

    zones = sorted(raw["zone_id"].astype(str).unique().tolist())
    if len(zones) < 20:
        raise ValueError(f"Only {len(zones)} pickup zones found; at least 20 are required for this illustrative design.")

    # The Gold fact is sparse by zone/date. Missing pairs are zero-filled only because the config explicitly records that assumption.
    if not config["data_assumptions"].get("interpret_absent_zone_day_as_zero_trips", False):
        raise ValueError("Missing zone/day policy is not approved in config; refusing to zero-fill absent combinations.")

    indexed = raw.set_index([raw["zone_id"].astype(str), "pickup_date"])["trip_count"]
    full_index = pd.MultiIndex.from_product([zones, expected_dates], names=["zone_id", "pickup_date"])
    dense = indexed.reindex(full_index, fill_value=0.0).unstack("pickup_date")
    dense = dense.reindex(index=zones, columns=expected_dates).fillna(0.0)

    expected_zone_days = len(zones) * len(expected_dates)
    observed_zone_days = int(len(raw))
    missing_zone_days = expected_zone_days - observed_zone_days
    quality["unique_pickup_zones"] = int(len(zones))
    quality["observed_zone_day_rows"] = observed_zone_days
    quality["expected_zone_day_combinations"] = int(expected_zone_days)
    quality["absent_zone_day_combinations_zero_filled"] = int(missing_zone_days)
    quality["zone_day_observation_coverage_pct"] = round(100.0 * observed_zone_days / expected_zone_days, 4)
    quality["zero_fill_assumption"] = "Absent zone/date combinations are interpreted as zero trips; this must be consistent with the Gold fact contract."

    baseline_dates = pd.date_range(baseline_start, baseline_end, freq="D")
    evaluation_dates = pd.date_range(eval_start, eval_end, freq="D")
    units = pd.DataFrame({
        "zone_id": zones,
        "baseline_mean_daily_trips": dense.loc[:, baseline_dates].mean(axis=1).to_numpy(dtype=float),
        "evaluation_mean_daily_trips": dense.loc[:, evaluation_dates].mean(axis=1).to_numpy(dtype=float),
        "baseline_total_trips": dense.loc[:, baseline_dates].sum(axis=1).to_numpy(dtype=float),
        "evaluation_total_trips": dense.loc[:, evaluation_dates].sum(axis=1).to_numpy(dtype=float),
    })
    quality["baseline_days"] = int(len(baseline_dates))
    quality["evaluation_days"] = int(len(evaluation_dates))
    quality["baseline_start"] = baseline_start.strftime("%Y-%m-%d")
    quality["baseline_end"] = baseline_end.strftime("%Y-%m-%d")
    quality["evaluation_start"] = eval_start.strftime("%Y-%m-%d")
    quality["evaluation_end"] = eval_end.strftime("%Y-%m-%d")
    quality["baseline_mean_daily_trips_all_zones"] = float(units["baseline_mean_daily_trips"].mean())
    quality["evaluation_mean_daily_trips_all_zones"] = float(units["evaluation_mean_daily_trips"].mean())

    input_hashes: list[dict[str, Any]] = []
    provenance = config.get("provenance", {})
    if provenance.get("hash_input_files_sha256", True):
        max_hashes = int(provenance.get("max_input_file_hashes", 500))
        if len(files) > max_hashes:
            raise ValueError(f"Refusing to hash {len(files)} input files; configured maximum is {max_hashes}.")
        for path in files:
            stat = path.stat()
            input_hashes.append({
                "path": str(path),
                "size_bytes": int(stat.st_size),
                "modified_time_ns": int(stat.st_mtime_ns),
                "sha256": sha256_file(path),
            })

    return raw, units, quality, input_hashes
