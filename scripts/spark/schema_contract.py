"""Source schema contract and Parquet schema validation.

The contract is based on the observed 2024 NYC TLC Yellow Taxi
Parquet schema. Required fields support the current ETL rules.
Optional fields may be aligned as typed NULLs by downstream code.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


SCHEMA_CONTRACT_VERSION = "1.0.0"

EXPECTED_SCHEMA: dict[str, str] = {
    "VendorID": "int32",
    "tpep_pickup_datetime": "timestamp[us]",
    "tpep_dropoff_datetime": "timestamp[us]",
    "passenger_count": "int64",
    "trip_distance": "double",
    "RatecodeID": "int64",
    "store_and_fwd_flag": "large_string",
    "PULocationID": "int32",
    "DOLocationID": "int32",
    "payment_type": "int64",
    "fare_amount": "double",
    "extra": "double",
    "mta_tax": "double",
    "tip_amount": "double",
    "tolls_amount": "double",
    "improvement_surcharge": "double",
    "total_amount": "double",
    "congestion_surcharge": "double",
    "Airport_fee": "double",
}

REQUIRED_COLUMNS: tuple[str, ...] = (
    "tpep_pickup_datetime",
    "tpep_dropoff_datetime",
    "trip_distance",
    "PULocationID",
    "DOLocationID",
    "fare_amount",
    "passenger_count",
    "RatecodeID",
)

OPTIONAL_COLUMNS: tuple[str, ...] = tuple(
    name
    for name in EXPECTED_SCHEMA
    if name not in REQUIRED_COLUMNS
)


@dataclass(frozen=True)
class SchemaValidationResult:
    """Structured result of validating one source schema."""

    valid: bool
    observed_column_count: int
    missing_required: tuple[str, ...]
    missing_optional: tuple[str, ...]
    unexpected_columns: tuple[str, ...]
    type_mismatches: dict[str, dict[str, str]]

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable representation."""
        return asdict(self)


class SchemaContractError(ValueError):
    """Raised when a source schema violates the schema contract."""

    def __init__(self, result: SchemaValidationResult) -> None:
        self.result = result

        details = [
            "Source schema violates the TLC schema contract.",
            f"Missing required columns: {list(result.missing_required)}",
            f"Type mismatches: {result.type_mismatches}",
            f"Unexpected columns: {list(result.unexpected_columns)}",
        ]

        super().__init__(" ".join(details))


def _schema_to_mapping(schema: Any) -> dict[str, str]:
    """Normalize a mapping, PyArrow schema, or compatible schema object."""
    if isinstance(schema, Mapping):
        return {
            str(name): str(data_type)
            for name, data_type in schema.items()
        }

    fields = getattr(schema, "fields", None)

    if fields is None:
        try:
            fields = list(schema)
        except TypeError as exc:
            raise TypeError(
                "Schema must be a mapping or a supported schema object."
            ) from exc

    result: dict[str, str] = {}

    for field in fields:
        name = getattr(field, "name", None)
        data_type = getattr(field, "type", None)

        if data_type is None:
            data_type = getattr(field, "dataType", None)

        if name is None or data_type is None:
            raise TypeError(
                "Each schema field must expose a name and a data type."
            )

        result[str(name)] = str(data_type)

    return result


def validate_schema(
    schema: Any,
    *,
    allow_extra_columns: bool = False,
) -> SchemaValidationResult:
    """Validate observed column names and types against the TLC contract.

    Missing optional fields are reported but do not invalidate the schema.
    Downstream Spark alignment must explicitly add them as typed NULLs.

    Unexpected fields are rejected by default.
    """
    observed = _schema_to_mapping(schema)

    missing_required = tuple(
        name
        for name in REQUIRED_COLUMNS
        if name not in observed
    )

    missing_optional = tuple(
        name
        for name in OPTIONAL_COLUMNS
        if name not in observed
    )

    unexpected = tuple(
        name
        for name in observed
        if name not in EXPECTED_SCHEMA
    )

    mismatches: dict[str, dict[str, str]] = {}

    for name, expected_type in EXPECTED_SCHEMA.items():
        actual_type = observed.get(name)

        if actual_type is not None and actual_type != expected_type:
            mismatches[name] = {
                "expected": expected_type,
                "actual": actual_type,
            }

    valid = (
        not missing_required
        and not mismatches
        and (allow_extra_columns or not unexpected)
    )

    return SchemaValidationResult(
        valid=valid,
        observed_column_count=len(observed),
        missing_required=missing_required,
        missing_optional=missing_optional,
        unexpected_columns=unexpected,
        type_mismatches=mismatches,
    )


def assert_valid_schema(
    schema: Any,
    *,
    allow_extra_columns: bool = False,
) -> SchemaValidationResult:
    """Validate a schema and raise SchemaContractError on failure."""
    result = validate_schema(
        schema,
        allow_extra_columns=allow_extra_columns,
    )

    if not result.valid:
        raise SchemaContractError(result)

    return result


def read_parquet_schema(path: str | Path) -> Any:
    """Read Parquet metadata without loading the full dataset into memory."""
    source_path = Path(path)

    if not source_path.is_file():
        raise FileNotFoundError(
            f"Parquet source file not found: {source_path}"
        )

    try:
        import pyarrow.parquet as parquet
    except ImportError as exc:
        raise RuntimeError(
            "PyArrow is required for Parquet metadata inspection."
        ) from exc

    return parquet.ParquetFile(source_path).schema_arrow


def validate_parquet_file(
    path: str | Path,
    *,
    allow_extra_columns: bool = False,
) -> SchemaValidationResult:
    """Inspect and validate a Parquet file's schema metadata."""
    schema = read_parquet_schema(path)

    return validate_schema(
        schema,
        allow_extra_columns=allow_extra_columns,
    )