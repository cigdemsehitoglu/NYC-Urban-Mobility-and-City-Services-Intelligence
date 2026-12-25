"""Incremental Spark ETL pipeline for NYC TLC Yellow Taxi data."""

from __future__ import annotations

import json
import os
import uuid

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import SparkPipelineConfig
from .ingestion import (
    SourceFileMetadata,
    build_source_inventory,
)
from .schema_contract import (
    EXPECTED_SCHEMA,
    OPTIONAL_COLUMNS,
)
from .storage import (
    RunLock,
    StoragePaths,
    append_run_event,
    build_version_directory,
    cleanup_staging_directory,
    cleanup_run_staging,
    create_staging_directory,

    load_manifest,
    output_pair_is_valid,
    publish_staging_directory,
    save_manifest_atomic,
    utc_now,
)
from .transformations import transform_tlc_trips


PIPELINE_NAME = "NYC TLC Yellow Taxi Spark Incremental ETL"
PIPELINE_VERSION = "1.0.0"

UTC_ALIASES = {
    "UTC",
    "ETC/UTC",
    "GMT",
    "ETC/GMT",
}

SPARK_CAST_TYPES = {
    "int32": "int",
    "int64": "bigint",
    "double": "double",
    "large_string": "string",
    "timestamp[us]": "timestamp_ntz",
}


class PipelineError(RuntimeError):
    """Raised when the incremental pipeline cannot safely continue."""


@dataclass(frozen=True)
class PipelineRunSummary:
    """Machine-readable summary of one incremental pipeline run."""

    run_id: str
    status: str
    expected_year: int
    source_month_count: int
    source_records: int
    processed_months: tuple[str, ...]
    skipped_months: tuple[str, ...]
    recovered_months: tuple[str, ...]
    failed_months: tuple[dict[str, str], ...]
    published_input_records: int
    accepted_records: int
    rejected_records: int
    report_path: str


def _utc_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat()


def align_optional_columns(df: Any) -> Any:
    """
    Add absent optional TLC fields as typed NULL columns.

    Required fields must already exist. Unexpected fields are rejected.
    The returned DataFrame follows the canonical contract column order.
    """

    from pyspark.sql import functions as F

    observed = set(df.columns)
    expected = set(EXPECTED_SCHEMA)

    missing_required = [
        name
        for name in EXPECTED_SCHEMA
        if name not in observed and name not in OPTIONAL_COLUMNS
    ]

    if missing_required:
        raise ValueError(
            "Missing required columns: "
            + ", ".join(missing_required)
        )

    unexpected = sorted(observed - expected)

    if unexpected:
        raise ValueError(
            "Unexpected source columns: "
            + ", ".join(unexpected)
        )

    for name in OPTIONAL_COLUMNS:
        if name not in observed:
            arrow_type = EXPECTED_SCHEMA[name]
            spark_type = SPARK_CAST_TYPES.get(arrow_type)

            if spark_type is None:
                raise ValueError(
                    f"No Spark type mapping for optional field "
                    f"{name}: {arrow_type}"
                )

            df = df.withColumn(
                name,
                F.lit(None).cast(spark_type),
            )

    return df.select(*EXPECTED_SCHEMA.keys())


def count_parquet_rows(directory: str | Path) -> int:
    """
    Count Parquet rows from file metadata without reading row data.

    Empty datasets are valid when Spark has written a Parquet part file
    with zero rows.
    """

    root = Path(directory)

    if not root.is_dir():
        raise FileNotFoundError(
            f"Parquet directory not found: {root}"
        )

    files = sorted(
        path
        for path in root.rglob("*.parquet")
        if path.is_file()
    )

    if not files:
        raise PipelineError(
            f"No Parquet files found in output directory: {root}"
        )

    try:
        import pyarrow.parquet as parquet
    except ImportError as exc:
        raise RuntimeError(
            "PyArrow is required to validate Parquet output metadata."
        ) from exc

    total_rows = 0

    for path in files:
        reader = parquet.ParquetFile(path)

        try:
            total_rows += int(reader.metadata.num_rows)
        finally:
            reader.close(force=True)

    return total_rows


def _valid_nonnegative_int(value: Any) -> bool:
    return (
        isinstance(value, int)
        and not isinstance(value, bool)
        and value >= 0
    )


def _expected_output_path(
    paths: StoragePaths,
    source: SourceFileMetadata,
) -> Path:
    return build_version_directory(
        paths,
        month_key=source.month_key,
        pipeline_version=PIPELINE_VERSION,
        schema_fingerprint=source.schema_fingerprint,
        source_sha256=source.sha256,
    )


def _build_manifest_entry(
    paths: StoragePaths,
    source: SourceFileMetadata,
    final_directory: Path,
    accepted_count: int,
    rejected_count: int,
    *,
    recovered_publication: bool = False,
) -> dict[str, Any]:
    return {
        "month_key": source.month_key,
        "status": "SUCCESS",
        "pipeline_version": PIPELINE_VERSION,
        "schema_contract_version": source.schema_contract_version,
        "source_file": source.relative_path,
        "source_sha256": source.sha256,
        "schema_fingerprint": source.schema_fingerprint,
        "source_row_count": source.row_count,
        "input_count": source.row_count,
        "accepted_count": accepted_count,
        "rejected_count": rejected_count,
        "output_directory": paths.relative_path(final_directory),
        "accepted_path": paths.relative_path(
            final_directory / "accepted"
        ),
        "rejected_path": paths.relative_path(
            final_directory / "rejected"
        ),
        "recovered_publication": recovered_publication,
        "completed_at_utc": _utc_timestamp(),
    }


def manifest_entry_is_reusable(
    entry: Any,
    source: SourceFileMetadata,
    paths: StoragePaths,
) -> bool:
    """
    Validate a previous manifest entry before skipping a source month.

    Identity, pipeline version, paths, Parquet metadata counts, and
    input/output reconciliation must all match.
    """

    if not isinstance(entry, dict):
        return False

    if entry.get("status") != "SUCCESS":
        return False

    if entry.get("pipeline_version") != PIPELINE_VERSION:
        return False

    if entry.get("source_sha256") != source.sha256:
        return False

    if entry.get("schema_fingerprint") != source.schema_fingerprint:
        return False

    if entry.get("schema_contract_version") != source.schema_contract_version:
        return False

    if entry.get("source_file") != source.relative_path:
        return False

    if entry.get("input_count") != source.row_count:
        return False

    accepted_count = entry.get("accepted_count")
    rejected_count = entry.get("rejected_count")

    if not _valid_nonnegative_int(accepted_count):
        return False

    if not _valid_nonnegative_int(rejected_count):
        return False

    if accepted_count + rejected_count != source.row_count:
        return False

    final_directory = _expected_output_path(paths, source)

    if entry.get("output_directory") != paths.relative_path(final_directory):
        return False

    if entry.get("accepted_path") != paths.relative_path(
        final_directory / "accepted"
    ):
        return False

    if entry.get("rejected_path") != paths.relative_path(
        final_directory / "rejected"
    ):
        return False

    if not output_pair_is_valid(final_directory):
        return False

    try:
        actual_accepted = count_parquet_rows(
            final_directory / "accepted"
        )
        actual_rejected = count_parquet_rows(
            final_directory / "rejected"
        )
    except Exception:
        return False

    return (
        actual_accepted == accepted_count
        and actual_rejected == rejected_count
        and actual_accepted + actual_rejected == source.row_count
    )


def _recover_existing_publication(
    paths: StoragePaths,
    source: SourceFileMetadata,
) -> dict[str, Any] | None:
    """
    Recover a previously published output if manifest persistence was
    interrupted after the immutable directory was published.

    Existing output is never overwritten or automatically deleted.
    """

    final_directory = _expected_output_path(paths, source)

    if not final_directory.exists():
        return None

    if not output_pair_is_valid(final_directory):
        raise PipelineError(
            "An immutable publication already exists but does not "
            f"contain a valid accepted/rejected pair: {final_directory}"
        )

    accepted_count = count_parquet_rows(
        final_directory / "accepted"
    )
    rejected_count = count_parquet_rows(
        final_directory / "rejected"
    )

    if accepted_count + rejected_count != source.row_count:
        raise PipelineError(
            "Existing immutable publication does not reconcile with "
            f"the source row count for {source.month_key}."
        )

    return _build_manifest_entry(
        paths,
        source,
        final_directory,
        accepted_count,
        rejected_count,
        recovered_publication=True,
    )


def _assert_utc_session(spark: Any) -> None:
    timezone_name = (
        spark.conf.get("spark.sql.session.timeZone", "UTC")
        .strip()
        .upper()
    )

    if timezone_name not in UTC_ALIASES:
        raise PipelineError(
            "Spark session timezone must be UTC. "
            f"Current timezone: {timezone_name}"
        )


def _build_spark_runtime_conf(
    config: SparkPipelineConfig,
) -> dict[str, str]:
    """
    Build Spark configuration using Windows-safe runtime directories.

    Project reports and Silver outputs remain in their configured
    project locations. Only JVM filesystem working paths are redirected.
    """

    local_value = os.environ.get("NYC_SPARK_RUNTIME_LOCAL_DIR")
    event_value = os.environ.get("NYC_SPARK_RUNTIME_EVENT_LOG_DIR")

    if not local_value or not event_value:
        raise PipelineError(
            "NYC_SPARK_RUNTIME_LOCAL_DIR and "
            "NYC_SPARK_RUNTIME_EVENT_LOG_DIR must be configured."
        )

    local_directory = Path(local_value).expanduser().resolve()
    event_directory = Path(event_value).expanduser().resolve()

    for name, directory in (
        ("Spark local directory", local_directory),
        ("Spark event log directory", event_directory),
    ):
        value = str(directory)

        if any(character.isspace() for character in value) or "&" in value:
            raise PipelineError(
                f"{name} must not contain whitespace or '&': {value}"
            )

    local_directory.mkdir(parents=True, exist_ok=True)
    event_directory.mkdir(parents=True, exist_ok=True)

    runtime_conf = dict(config.spark_conf())
    runtime_conf["spark.local.dir"] = str(local_directory)
    runtime_conf["spark.eventLog.dir"] = event_directory.as_uri()

    return runtime_conf


def _create_spark_session(config: SparkPipelineConfig) -> Any:
    """Create SparkSession with Windows-safe JVM runtime paths."""

    from pyspark.sql import SparkSession

    runtime_conf = _build_spark_runtime_conf(config)

    builder = (
        SparkSession.builder
        .master(config.master)
        .appName(config.app_name)
    )

    for key, value in runtime_conf.items():
        builder = builder.config(key, value)

    return builder.getOrCreate()


def _process_month(
    spark: Any,
    config: SparkPipelineConfig,
    paths: StoragePaths,
    run_id: str,
    source: SourceFileMetadata,
) -> tuple[dict[str, Any], bool]:
    """
    Process one month and publish its immutable output pair.

    Returns:
        (manifest_entry, recovered_existing_publication)
    """

    recovered = _recover_existing_publication(paths, source)

    if recovered is not None:
        return recovered, True

    stage_directory: Path | None = None

    try:
        stage_directory = create_staging_directory(
            paths,
            run_id=run_id,
            month_key=source.month_key,
        )

        source_path = paths.resolve_project_path(
            source.relative_path
        )

        source_df = spark.read.parquet(str(source_path))
        aligned_df = align_optional_columns(source_df)

        accepted_df, rejected_df = transform_tlc_trips(
            aligned_df,
            source_file=source.relative_path,
            source_month=source.month_key,
        )

        accepted_path = stage_directory / "accepted"
        rejected_path = stage_directory / "rejected"

        (
            accepted_df.write
            .mode("errorifexists")
            .option("compression", "snappy")
            .parquet(str(accepted_path))
        )

        (
            rejected_df.write
            .mode("errorifexists")
            .option("compression", "snappy")
            .parquet(str(rejected_path))
        )

        accepted_count = count_parquet_rows(accepted_path)
        rejected_count = count_parquet_rows(rejected_path)

        if accepted_count + rejected_count != source.row_count:
            raise PipelineError(
                f"Record reconciliation failed for {source.month_key}: "
                f"source={source.row_count}, "
                f"accepted={accepted_count}, "
                f"rejected={rejected_count}"
            )

        final_directory = _expected_output_path(paths, source)

        published_path = publish_staging_directory(
            paths,
            staging_path=stage_directory,
            final_path=final_directory,
        )

        entry = _build_manifest_entry(
            paths,
            source,
            published_path,
            accepted_count,
            rejected_count,
        )

        return entry, False

    finally:
        if (
            stage_directory is not None
            and stage_directory.exists()
        ):
            cleanup_staging_directory(
                paths,
                stage_directory,
            )


def _write_json_atomic(
    path: str | Path,
    payload: dict[str, Any],
) -> None:
    """Atomically persist a JSON report."""

    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)

    temporary = destination.with_name(
        f".{destination.name}.{uuid.uuid4().hex}.tmp"
    )

    try:
        with temporary.open("x", encoding="utf-8") as stream:
            json.dump(
                payload,
                stream,
                indent=2,
                ensure_ascii=False,
            )
            stream.write(chr(10))
            stream.flush()
            os.fsync(stream.fileno())

        os.replace(temporary, destination)

    finally:
        temporary.unlink(missing_ok=True)


def run_spark_incremental_pipeline(
    config: SparkPipelineConfig | None = None,
    *,
    spark: Any | None = None,
    expected_year: int = 2024,
    require_all_months: bool = True,
) -> PipelineRunSummary:
    """
    Execute the monthly incremental TLC Spark pipeline.

    A supplied SparkSession remains owned by the caller. A session
    created internally by this function is stopped before returning.
    """

    config = config or SparkPipelineConfig.from_env()

    if config.session_timezone.strip().upper() not in UTC_ALIASES:
        raise PipelineError(
            "Configured Spark timezone must be UTC."
        )

    config.prepare_directories()

    paths = StoragePaths.from_config(config)
    paths.ensure_directories()

    run_id = (
        datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f")
        + "_"
        + uuid.uuid4().hex[:12]
    )

    processed_months: list[str] = []
    skipped_months: list[str] = []
    recovered_months: list[str] = []
    failed_months: list[dict[str, str]] = []

    with RunLock(paths.lock_path, run_id=run_id):
        append_run_event(
            paths.run_log_path,
            "RUN_STARTED",
            run_id,
            pipeline=PIPELINE_NAME,
            pipeline_version=PIPELINE_VERSION,
            expected_year=expected_year,
        )

        inventory = build_source_inventory(
            config,
            expected_year=expected_year,
            require_all_months=require_all_months,
        )

        append_run_event(
            paths.run_log_path,
            "SOURCE_INVENTORY_VALIDATED",
            run_id,
            is_valid=inventory.is_valid,
            discovered_file_count=inventory.discovered_file_count,
            inspected_file_count=inventory.inspected_file_count,
            total_records=inventory.total_records,
            failure_count=len(inventory.failures),
        )

        if not inventory.is_valid:
            append_run_event(
                paths.run_log_path,
                "RUN_FAILED",
                run_id,
                reason="Source inventory validation failed.",
                inventory=inventory.to_dict(),
            )

            raise PipelineError(
                "Source inventory validation failed. "
                "No monthly transformations were started."
            )

        manifest = load_manifest(
            paths.manifest_path,
            pipeline_name=PIPELINE_NAME,
        )

        manifest.setdefault("files", {})

        owns_spark_session = spark is None

        if owns_spark_session:
            spark = _create_spark_session(config)

        try:
            _assert_utc_session(spark)

            for source in inventory.files:
                previous_entry = manifest["files"].get(
                    source.month_key
                )

                if manifest_entry_is_reusable(
                    previous_entry,
                    source,
                    paths,
                ):
                    skipped_months.append(source.month_key)

                    append_run_event(
                        paths.run_log_path,
                        "FILE_SKIPPED",
                        run_id,
                        month_key=source.month_key,
                        reason="Source identity and published outputs are unchanged.",
                    )

                    continue

                append_run_event(
                    paths.run_log_path,
                    "FILE_STARTED",
                    run_id,
                    month_key=source.month_key,
                    source_file=source.relative_path,
                    source_sha256=source.sha256,
                    source_row_count=source.row_count,
                )

                try:
                    entry, was_recovered = _process_month(
                        spark,
                        config,
                        paths,
                        run_id,
                        source,
                    )

                    manifest["files"][source.month_key] = entry
                    manifest["pipeline_version"] = PIPELINE_VERSION

                    save_manifest_atomic(
                        paths.manifest_path,
                        manifest,
                        pipeline_version=PIPELINE_VERSION,
                    )

                    if was_recovered:
                        recovered_months.append(source.month_key)

                        append_run_event(
                            paths.run_log_path,
                            "FILE_RECOVERED",
                            run_id,
                            month_key=source.month_key,
                            accepted_count=entry["accepted_count"],
                            rejected_count=entry["rejected_count"],
                        )
                    else:
                        processed_months.append(source.month_key)

                        append_run_event(
                            paths.run_log_path,
                            "FILE_SUCCESS",
                            run_id,
                            month_key=source.month_key,
                            accepted_count=entry["accepted_count"],
                            rejected_count=entry["rejected_count"],
                            output_directory=entry["output_directory"],
                        )

                except Exception as exc:
                    failed_months.append(
                        {
                            "month_key": source.month_key,
                            "error_type": type(exc).__name__,
                            "error_message": str(exc),
                        }
                    )

                    append_run_event(
                        paths.run_log_path,
                        "FILE_FAILED",
                        run_id,
                        month_key=source.month_key,
                        error_type=type(exc).__name__,
                        error_message=str(exc),
                    )

        finally:
            try:
                if owns_spark_session and spark is not None:
                    spark.stop()
            finally:
                cleanup_run_staging(paths, run_id)

        successful_entries = []

        for source in inventory.files:
            entry = manifest["files"].get(source.month_key)

            if (
                isinstance(entry, dict)
                and entry.get("status") == "SUCCESS"
                and entry.get("pipeline_version") == PIPELINE_VERSION
                and entry.get("source_sha256") == source.sha256
                and entry.get("schema_fingerprint") == source.schema_fingerprint
            ):
                successful_entries.append(entry)

        published_input_records = sum(
            int(entry["input_count"])
            for entry in successful_entries
        )
        accepted_records = sum(
            int(entry["accepted_count"])
            for entry in successful_entries
        )
        rejected_records = sum(
            int(entry["rejected_count"])
            for entry in successful_entries
        )

        status = "FAILED" if failed_months else "SUCCESS"

        report_directory = (
            config.report_dir / "incremental_pipeline"
        )
        report_path = report_directory / f"run_{run_id}.json"

        summary = PipelineRunSummary(
            run_id=run_id,
            status=status,
            expected_year=expected_year,
            source_month_count=len(inventory.files),
            source_records=inventory.total_records,
            processed_months=tuple(processed_months),
            skipped_months=tuple(skipped_months),
            recovered_months=tuple(recovered_months),
            failed_months=tuple(failed_months),
            published_input_records=published_input_records,
            accepted_records=accepted_records,
            rejected_records=rejected_records,
            report_path=paths.relative_path(report_path),
        )

        append_run_event(
            paths.run_log_path,
            "RUN_COMPLETED",
            run_id,
            status=status,
            processed_month_count=len(processed_months),
            skipped_month_count=len(skipped_months),
            recovered_month_count=len(recovered_months),
            failed_month_count=len(failed_months),
            published_input_records=published_input_records,
            accepted_records=accepted_records,
            rejected_records=rejected_records,
            reconciliation_passed=(
                published_input_records
                == accepted_records + rejected_records
            ),
        )

        _write_json_atomic(
            report_path,
            asdict(summary),
        )

        return summary
