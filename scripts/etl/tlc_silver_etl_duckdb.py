from pathlib import Path
import duckdb
import json
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data/bronze/tlc/yellow_tripdata_2024_raw"
OUTPUT = ROOT / "data/silver/tlc/yellow_trips_2024_v2"

ACCEPTED = OUTPUT / "accepted"
REJECTED = OUTPUT / "rejected"

if OUTPUT.exists():
    raise FileExistsError(f"Output already exists: {OUTPUT}")

files = sorted(RAW.glob("*.parquet"))

if len(files) != 12:
    raise RuntimeError(f"Expected 12 Parquet files, found {len(files)}")

OUTPUT.mkdir(parents=True)
ACCEPTED.mkdir()
REJECTED.mkdir()

con = duckdb.connect()

con.execute("SET memory_limit = '6GB'")
con.execute("SET threads = 4")
con.execute(f"SET temp_directory = '{(OUTPUT / 'duckdb_temp').as_posix()}'")

file_list = "[" + ", ".join(
    "'" + str(p.resolve()).replace("\\", "/").replace("'", "''") + "'"
    for p in files
) + "]"

source = f"""
SELECT
    *,
    filename AS source_file,
    regexp_extract(filename, 'yellow_tripdata_(\\d{{4}}-\\d{{2}})\\.parquet', 1)
        AS source_month
FROM read_parquet({file_list}, union_by_name = true, filename = true)
"""

classified = f"""
WITH source_data AS (
    {source}
),
derived AS (
    SELECT
        *,
        date_diff(
            'second',
            tpep_pickup_datetime,
            tpep_dropoff_datetime
        ) / 60.0 AS trip_duration_minutes
    FROM source_data
),
classified AS (
    SELECT
        *,
        CASE
            WHEN tpep_pickup_datetime IS NULL THEN 'MISSING_PICKUP_DATETIME'
            WHEN tpep_dropoff_datetime IS NULL THEN 'MISSING_DROPOFF_DATETIME'
            WHEN tpep_dropoff_datetime <= tpep_pickup_datetime THEN 'INVALID_TIME_ORDER'
            WHEN trip_duration_minutes > 1440 THEN 'DURATION_OVER_24_HOURS'
            WHEN trip_distance IS NULL THEN 'MISSING_TRIP_DISTANCE'
            WHEN trip_distance < 0 THEN 'NEGATIVE_TRIP_DISTANCE'
            WHEN PULocationID IS NULL OR PULocationID <= 0 THEN 'INVALID_PICKUP_LOCATION'
            WHEN DOLocationID IS NULL OR DOLocationID <= 0 THEN 'INVALID_DROPOFF_LOCATION'
            ELSE NULL
        END AS reject_reason
    FROM derived
)
"""

try:
    print("Starting Silver ETL...")
    print("Input files:", len(files))

    con.execute(f"""
        COPY (
            {classified}
            SELECT
                *,
                CAST(tpep_pickup_datetime AS DATE) AS pickup_date,
                YEAR(tpep_pickup_datetime) AS pickup_year,
                MONTH(tpep_pickup_datetime) AS pickup_month,
                HOUR(tpep_pickup_datetime) AS pickup_hour,
                DAYOFWEEK(tpep_pickup_datetime) AS pickup_day_of_week,
                trip_distance / NULLIF(trip_duration_minutes / 60.0, 0)
                    AS trip_speed_mph,
                fare_amount / NULLIF(trip_distance, 0) AS fare_per_mile,
                (trip_distance = 0) AS quality_zero_distance,
                (fare_amount < 0) AS quality_negative_fare
            FROM classified
            WHERE reject_reason IS NULL
        )
        TO '{(ACCEPTED / "yellow_trips_2024.parquet").as_posix()}'
        (FORMAT PARQUET, COMPRESSION ZSTD)
    """)

    print("Accepted Parquet written.")

    con.execute(f"""
        COPY (
            {classified}
            SELECT *
            FROM classified
            WHERE reject_reason IS NOT NULL
        )
        TO '{(REJECTED / "yellow_trips_2024_rejected.parquet").as_posix()}'
        (FORMAT PARQUET, COMPRESSION ZSTD)
    """)

    print("Rejected Parquet written.")

    accepted_path = (ACCEPTED / "yellow_trips_2024.parquet").as_posix()
    rejected_path = (REJECTED / "yellow_trips_2024_rejected.parquet").as_posix()

    accepted_count = con.execute(
        f"SELECT COUNT(*) FROM read_parquet('{accepted_path}')"
    ).fetchone()[0]

    rejected_count = con.execute(
        f"SELECT COUNT(*) FROM read_parquet('{rejected_path}')"
    ).fetchone()[0]

    input_count = accepted_count + rejected_count

    summary = {
        "pipeline": "NYC TLC Yellow Taxi Silver ETL",
        "version": "v2",
        "engine": "DuckDB",
        "execution_timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "source_files": len(files),
        "input_records": input_count,
        "accepted_records": accepted_count,
        "rejected_records": rejected_count,
        "acceptance_rate_pct": round(accepted_count / input_count * 100, 4),
        "rejection_rate_pct": round(rejected_count / input_count * 100, 4),
        "validation": {
            "record_balance": input_count == accepted_count + rejected_count,
            "accepted_parquet_exists": (ACCEPTED / "yellow_trips_2024.parquet").exists(),
            "rejected_parquet_exists": (REJECTED / "yellow_trips_2024_rejected.parquet").exists()
        }
    }

    with open(OUTPUT / "quality_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=4)

    print("\nSILVER ETL SUMMARY")
    print(json.dumps(summary, indent=4))

    if input_count != 41_169_720:
        raise RuntimeError(f"Unexpected input count: {input_count}")

    if accepted_count != 41_155_980 or rejected_count != 13_740:
        print("WARNING: Counts differ from the previous Spark run.")

    print("\nSILVER ETL: SUCCESS")

finally:
    con.close()
