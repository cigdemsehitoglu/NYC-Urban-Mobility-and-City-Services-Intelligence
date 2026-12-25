from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime
from pathlib import Path

import duckdb


def required_path(name: str) -> Path:
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"Required environment variable is missing: {name}")
    return Path(value).expanduser().resolve()


def main() -> int:
    project_root = required_path("PROJECT_ROOT")
    raw_dir = required_path("RAW_DATA_DIR")

    try:
        raw_dir.relative_to(project_root)
    except ValueError as exc:
        raise ValueError("RAW_DATA_DIR must be inside PROJECT_ROOT.") from exc

    raw_dir.mkdir(parents=True, exist_ok=True)
    existing_parquet = sorted(raw_dir.glob("*.parquet"))
    if existing_parquet:
        raise RuntimeError(
            "Fixture directory is not empty; refusing to overwrite Parquet files: "
            + ", ".join(path.name for path in existing_parquet)
        )

    source_file = raw_dir / "yellow_tripdata_2024-01.parquet"
    rows = [
        ("2024-01-05 09:00:00", "2024-01-05 09:20:00", 2.0, 1, 2, 10.0, 1, 1),
        ("2024-01-05 10:00:00", "2024-01-05 10:30:00", 0.0, 1, 2, 5.0, 1, 1),
        ("2024-01-05 11:00:00", "2024-01-05 11:20:00", -1.0, 1, 2, 8.0, 1, 1),
    ]
    normalized_rows = [
        (datetime.fromisoformat(row[0]), datetime.fromisoformat(row[1]), *row[2:])
        for row in rows
    ]

    connection = duckdb.connect()
    try:
        connection.execute(
            """
            CREATE TABLE fixture (
                tpep_pickup_datetime TIMESTAMP,
                tpep_dropoff_datetime TIMESTAMP,
                trip_distance DOUBLE,
                PULocationID INTEGER,
                DOLocationID INTEGER,
                fare_amount DOUBLE,
                passenger_count INTEGER,
                RatecodeID INTEGER
            )
            """
        )
        connection.executemany(
            "INSERT INTO fixture VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            normalized_rows,
        )
        escaped_path = source_file.as_posix().replace("'", "''")
        connection.execute(
            f"COPY fixture TO '{escaped_path}' (FORMAT PARQUET, COMPRESSION ZSTD)"
        )
        row_count = int(
            connection.execute(
                f"SELECT COUNT(*) FROM read_parquet('{escaped_path}')"
            ).fetchone()[0]
        )
    finally:
        connection.close()

    digest = hashlib.sha256(source_file.read_bytes()).hexdigest()
    print(
        json.dumps(
            {
                "status": "FIXTURE_CREATED",
                "source_file": source_file.name,
                "source_path": source_file.as_posix(),
                "rows": row_count,
                "size_bytes": source_file.stat().st_size,
                "sha256": digest,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
