"""Parquet source discovery, metadata inspection, and inventory validation."""

from __future__ import annotations

import hashlib
import re

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .config import SparkPipelineConfig
from .schema_contract import (
    SCHEMA_CONTRACT_VERSION,
    validate_schema,
)


FILE_PATTERN = re.compile(
    r"yellow_tripdata_(\d{4})-(\d{2})\.parquet$"
)

SHA256_CHUNK_SIZE = 8 * 1024 * 1024


@dataclass(frozen=True)
class RowGroupMetadata:
    """Metadata for one Parquet row group."""

    index: int
    row_count: int
    uncompressed_bytes: int
    compressed_bytes: int


@dataclass(frozen=True)
class SourceFileMetadata:
    """Metadata and schema validation result for one source file."""

    month_key: str
    file_name: str
    relative_path: str
    file_size_bytes: int
    sha256: str
    row_count: int
    row_group_count: int
    row_group_rows_min: int | None
    row_group_rows_max: int | None
    row_group_compressed_bytes: int
    row_group_uncompressed_bytes: int
    schema_column_count: int
    schema_fingerprint: str
    schema_contract_version: str
    schema_valid: bool
    schema_validation: dict[str, Any]
    row_groups: tuple[RowGroupMetadata, ...]

    def to_dict(self) -> dict[str, Any]:
        result = asdict(self)
        return result


@dataclass(frozen=True)
class InventoryFailure:
    """A source-file inspection failure isolated to one monthly file."""

    month_key: str
    file_name: str
    error_type: str
    error_message: str

    def to_dict(self) -> dict[str, str]:
        return asdict(self)


@dataclass(frozen=True)
class SourceInventory:
    """Complete inventory result for the configured source year."""

    expected_year: int
    expected_months: tuple[str, ...]
    discovered_file_count: int
    inspected_file_count: int
    missing_months: tuple[str, ...]
    files: tuple[SourceFileMetadata, ...]
    failures: tuple[InventoryFailure, ...]

    @property
    def total_records(self) -> int:
        return sum(item.row_count for item in self.files)

    @property
    def total_size_bytes(self) -> int:
        return sum(item.file_size_bytes for item in self.files)

    @property
    def total_row_groups(self) -> int:
        return sum(item.row_group_count for item in self.files)

    @property
    def schema_valid_file_count(self) -> int:
        return sum(item.schema_valid for item in self.files)

    @property
    def invalid_schema_file_count(self) -> int:
        return sum(not item.schema_valid for item in self.files)

    @property
    def schema_fingerprints(self) -> tuple[str, ...]:
        return tuple(sorted({
            item.schema_fingerprint for item in self.files
        }))

    @property
    def is_valid(self) -> bool:
        return (
            self.discovered_file_count == len(self.expected_months)
            and not self.missing_months
            and not self.failures
            and len(self.files) == len(self.expected_months)
            and self.invalid_schema_file_count == 0
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "expected_year": self.expected_year,
            "expected_months": list(self.expected_months),
            "discovered_file_count": self.discovered_file_count,
            "inspected_file_count": self.inspected_file_count,
            "missing_months": list(self.missing_months),
            "total_records": self.total_records,
            "total_size_bytes": self.total_size_bytes,
            "total_size_gb": round(
                self.total_size_bytes / (1024 ** 3), 6
            ),
            "total_row_groups": self.total_row_groups,
            "schema_valid_file_count": self.schema_valid_file_count,
            "invalid_schema_file_count": self.invalid_schema_file_count,
            "schema_fingerprints": list(self.schema_fingerprints),
            "is_valid": self.is_valid,
            "files": [
                item.to_dict()
                for item in self.files
            ],
            "failures": [
                item.to_dict()
                for item in self.failures
            ],
        }


def expected_month_keys(year: int) -> tuple[str, ...]:
    """Return the twelve canonical month keys for one year."""
    if year < 1900 or year > 9999:
        raise ValueError(f"Invalid year: {year}")

    return tuple(
        f"{year}-{month:02d}"
        for month in range(1, 13)
    )


def _month_key_from_name(
    file_name: str,
    expected_year: int,
) -> str:
    match = FILE_PATTERN.fullmatch(file_name)

    if match is None:
        raise ValueError(
            f"Unexpected Parquet filename: {file_name}"
        )

    year_text, month_text = match.groups()
    year = int(year_text)
    month = int(month_text)

    if not 1 <= month <= 12:
        raise ValueError(
            f"Invalid month in source filename: {file_name}"
        )

    if year != expected_year:
        raise ValueError(
            f"Expected year {expected_year}, found {year}: {file_name}"
        )

    return f"{year}-{month:02d}"


def discover_monthly_files(
    raw_data_dir: str | Path,
    *,
    expected_year: int = 2024,
    require_all_months: bool = True,
) -> list[tuple[str, Path]]:
    """Discover monthly Parquet files and validate their filenames."""

    raw_dir = Path(raw_data_dir).expanduser().resolve()

    if not raw_dir.is_dir():
        raise FileNotFoundError(
            f"Source directory not found: {raw_dir}"
        )

    parquet_files = sorted(raw_dir.glob("*.parquet"))

    if not parquet_files:
        raise FileNotFoundError(
            f"No Parquet files found in: {raw_dir}"
        )

    discovered: list[tuple[str, Path]] = []
    seen_months: set[str] = set()

    for path in parquet_files:
        month_key = _month_key_from_name(
            path.name,
            expected_year,
        )

        if month_key in seen_months:
            raise ValueError(
                f"Duplicate monthly source detected: {month_key}"
            )

        seen_months.add(month_key)
        discovered.append((month_key, path))

    discovered.sort(key=lambda item: item[0])

    if require_all_months:
        expected = set(expected_month_keys(expected_year))
        missing = sorted(expected - seen_months)

        if missing:
            raise ValueError(
                f"Missing monthly source files: {missing}"
            )

    return discovered


def sha256_file(
    path: str | Path,
    *,
    chunk_size: int = SHA256_CHUNK_SIZE,
) -> str:
    """Calculate SHA-256 in bounded-memory chunks."""

    source = Path(path)

    if not source.is_file():
        raise FileNotFoundError(source)

    if chunk_size < 1:
        raise ValueError("chunk_size must be positive.")

    digest = hashlib.sha256()

    with source.open("rb") as stream:
        for chunk in iter(
            lambda: stream.read(chunk_size),
            b"",
        ):
            digest.update(chunk)

    return digest.hexdigest()


def _schema_fingerprint(schema: Any) -> str:
    """Fingerprint ordered field names, types, and nullability."""

    signature = [
        {
            "name": field.name,
            "type": str(field.type),
            "nullable": bool(field.nullable),
        }
        for field in schema
    ]

    import json

    encoded = json.dumps(
        signature,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")

    return hashlib.sha256(encoded).hexdigest()


def inspect_parquet_file(
    path: str | Path,
    *,
    project_root: str | Path,
    raw_data_dir: str | Path,
    allow_extra_columns: bool = False,
) -> SourceFileMetadata:
    """Inspect one Parquet file without loading row data.

    The ParquetFile reader is explicitly closed in a finally block.
    This is important on Windows, where an open file handle prevents
    temporary-directory cleanup.
    """

    source = Path(path).expanduser().resolve()
    root = Path(project_root).expanduser().resolve()
    raw_root = Path(raw_data_dir).expanduser().resolve()

    try:
        relative_path = source.relative_to(root).as_posix()
        source.relative_to(raw_root)
    except ValueError as exc:
        raise ValueError(
            f"Source file must be inside the configured project Bronze path: {source}"
        ) from exc

    if not source.is_file():
        raise FileNotFoundError(source)

    match = FILE_PATTERN.fullmatch(source.name)

    if match is None:
        raise ValueError(
            f"Unexpected source filename: {source.name}"
        )

    year = int(match.group(1))
    month_key = _month_key_from_name(
        source.name,
        year,
    )

    try:
        import pyarrow.parquet as parquet
    except ImportError as exc:
        raise RuntimeError(
            "PyArrow is required for Parquet metadata inspection."
        ) from exc

    parquet_file = parquet.ParquetFile(source)

    try:
        metadata = parquet_file.metadata
        schema = parquet_file.schema_arrow

        schema_result = validate_schema(
            schema,
            allow_extra_columns=allow_extra_columns,
        )

        row_groups: list[RowGroupMetadata] = []

        for index in range(metadata.num_row_groups):
            row_group = metadata.row_group(index)

            compressed_bytes = sum(
                int(
                    getattr(
                        row_group.column(column_index),
                        "total_compressed_size",
                        0,
                    ) or 0
                )
                for column_index in range(row_group.num_columns)
            )

            row_groups.append(
                RowGroupMetadata(
                    index=index,
                    row_count=int(row_group.num_rows),
                    uncompressed_bytes=int(row_group.total_byte_size),
                    compressed_bytes=compressed_bytes,
                )
            )

        group_counts = [
            item.row_count
            for item in row_groups
        ]

        stat = source.stat()

        return SourceFileMetadata(
            month_key=month_key,
            file_name=source.name,
            relative_path=relative_path,
            file_size_bytes=int(stat.st_size),
            sha256=sha256_file(source),
            row_count=int(metadata.num_rows),
            row_group_count=int(metadata.num_row_groups),
            row_group_rows_min=(
                min(group_counts) if group_counts else None
            ),
            row_group_rows_max=(
                max(group_counts) if group_counts else None
            ),
            row_group_compressed_bytes=sum(
                item.compressed_bytes for item in row_groups
            ),
            row_group_uncompressed_bytes=sum(
                item.uncompressed_bytes for item in row_groups
            ),
            schema_column_count=len(schema),
            schema_fingerprint=_schema_fingerprint(schema),
            schema_contract_version=SCHEMA_CONTRACT_VERSION,
            schema_valid=schema_result.valid,
            schema_validation=schema_result.to_dict(),
            row_groups=tuple(row_groups),
        )

    finally:
        # Release the Windows file handle even when metadata
        # inspection or schema validation raises an exception.
        parquet_file.close(force=True)

def build_source_inventory(
    config: SparkPipelineConfig,
    *,
    expected_year: int = 2024,
    require_all_months: bool = True,
    allow_extra_columns: bool = False,
) -> SourceInventory:
    """Inspect each month independently and retain per-file failures."""

    discovered = discover_monthly_files(
        config.raw_data_dir,
        expected_year=expected_year,
        require_all_months=require_all_months,
    )

    expected = expected_month_keys(expected_year)
    discovered_months = {
        month_key for month_key, _ in discovered
    }

    missing_months = tuple(
        month
        for month in expected
        if month not in discovered_months
    )

    inspected: list[SourceFileMetadata] = []
    failures: list[InventoryFailure] = []

    for month_key, path in discovered:
        try:
            item = inspect_parquet_file(
                path,
                project_root=config.project_root,
                raw_data_dir=config.raw_data_dir,
                allow_extra_columns=allow_extra_columns,
            )
            inspected.append(item)

        except Exception as exc:
            failures.append(
                InventoryFailure(
                    month_key=month_key,
                    file_name=path.name,
                    error_type=type(exc).__name__,
                    error_message=str(exc),
                )
            )

    return SourceInventory(
        expected_year=expected_year,
        expected_months=expected,
        discovered_file_count=len(discovered),
        inspected_file_count=len(inspected),
        missing_months=missing_months,
        files=tuple(inspected),
        failures=tuple(failures),
    )