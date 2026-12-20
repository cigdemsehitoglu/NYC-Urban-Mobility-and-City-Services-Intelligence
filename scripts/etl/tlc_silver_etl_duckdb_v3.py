from pathlib import Path
import duckdb
import json
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data/bronze/tlc/yellow_tripdata_2024_raw"
OUTPUT = ROOT / "data/silver/tlc/yellow_trips_2024_v3"

ACCEPTED = OUTPUT / "accepted"
REJECTED = OUTPUT / "rejected"

EXPECTED_INPUT = 41_169_720
EXPECTED_ACCEPTED = 41_155_980
EXPECTED_REJECTED = 13_740

if OUTPUT.exists():
    raise FileExistsError(f"Output already exists: {OUTPUT}")

files = sorted(RAW.glob("*.parquet"))

if len(files) != 12:
    raise RuntimeError(f"Expected 12 Parquet files, found {len(files)}")

OUTPUT.mkdir(parents=True)
ACCEPTED.mkdir()
REJECTED.mkdir()

con = duckdb.connect()

try:
    con.execute("SET memory_limit = '6GB'")
    con.execute("SET threads = 4")
    con.execute(
        f"SET temp_directory = '{(OUTPUT / 'duckdb_temp').as_posix()}'"
    )

    file_list = "[" + ", ".join(
        "'" + str(p.resolve()).replace("\\", "/").replace("'", "''") + "'"
        for p in files
    ) + "]"

    source = f"""
    SELECT
        * EXCLUDE (filename),
        filename AS source_file,
        regexp_extract(
            filename,
            'yellow_tripdata_(\\d{{4}}-\\d{{2}})\\.parquet',
            1
        ) AS source_month
    FROM read_parquet(
        {file_list},
        union_by_name = true,
        filename = true
    )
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
                WHEN tpep_pickup_datetime IS NULL
                    THEN 'MISSING_PICKUP_DATETIME'
                WHEN tpep_dropoff_datetime IS NULL
                    THEN 'MISSING_DROPOFF_DATETIME'
                WHEN tpep_dropoff_datetime <= tpep_pickup_datetime
                    THEN 'INVALID_TIME_ORDER'
                WHEN trip_duration_minutes > 1440
                    THEN 'DURATION_OVER_24_HOURS'
                WHEN trip_distance IS NULL
                    THEN 'MISSING_TRIP_DISTANCE'
                WHEN trip_distance < 0
                    THEN 'NEGATIVE_TRIP_DISTANCE'
                WHEN PULocationID IS NULL OR PULocationID <= 0
                    THEN 'INVALID_PICKUP_LOCATION'
                WHEN DOLocationID IS NULL OR DOLocationID <= 0
                    THEN 'INVALID_DROPOFF_LOCATION'
                ELSE NULL
            END AS reject_reason
        FROM derived
    )
    """

    accepted_path = (
        ACCEPTED / "yellow_trips_2024.parquet"
    ).as_posix()

    rejected_path = (
        REJECTED / "yellow_trips_2024_rejected.parquet"
    ).as_posix()

    print("Starting Silver ETL v3...")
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

                trip_distance /
                    NULLIF(trip_duration_minutes / 60.0, 0)
                    AS trip_speed_mph,

                fare_amount /
                    NULLIF(trip_distance, 0)
                    AS fare_per_mile,

                (trip_distance = 0)
                    AS quality_zero_distance,

                (fare_amount < 0)
                    AS quality_negative_fare,

                (passenger_count IS NULL)
                    AS quality_missing_passenger_count,

                (trip_distance > 100)
                    AS quality_distance_over_100,

                (trip_distance > 500)
                    AS quality_distance_over_500,

                (trip_distance > 1000)
                    AS quality_distance_over_1000,

                (
                    trip_distance /
                    NULLIF(trip_duration_minutes / 60.0, 0)
                ) > 100 AS quality_speed_over_100,

                (
                    trip_distance > 1000
                    AND RatecodeID IS NULL
                ) AS quality_extreme_distance_missing_ratecode,

                (RatecodeID IS NULL)
                    AS quality_missing_ratecode,

                (
                    trip_distance = 0
                    OR fare_amount < 0
                    OR passenger_count IS NULL
                    OR trip_distance > 100
                    OR (
                        trip_distance /
                        NULLIF(trip_duration_minutes / 60.0, 0)
                    ) > 100
                    OR RatecodeID IS NULL
                ) AS quality_review_required,

                CASE
                    WHEN trip_distance > 1000
                         AND RatecodeID IS NULL
                        THEN 'HIGH_PRIORITY_REVIEW'
                    WHEN trip_distance > 1000
                        THEN 'HIGH_PRIORITY_REVIEW'
                    WHEN trip_distance > 500
                        THEN 'REVIEW'
                    WHEN (
                        trip_distance = 0
                        OR fare_amount < 0
                        OR passenger_count IS NULL
                        OR trip_distance > 100
                        OR (
                            trip_distance /
                            NULLIF(trip_duration_minutes / 60.0, 0)
                        ) > 100
                        OR RatecodeID IS NULL
                    )
                        THEN 'REVIEW'
                    ELSE 'CLEAN'
                END AS quality_status

            FROM classified
            WHERE reject_reason IS NULL
        )
        TO '{accepted_path}'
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
        TO '{rejected_path}'
        (FORMAT PARQUET, COMPRESSION ZSTD)
    """)

    print("Rejected Parquet written.")

    input_count = con.execute(f"""
        SELECT COUNT(*)
        FROM read_parquet({file_list})
    """).fetchone()[0]

    accepted_count = con.execute(
        f"SELECT COUNT(*) FROM read_parquet('{accepted_path}')"
    ).fetchone()[0]

    rejected_count = con.execute(
        f"SELECT COUNT(*) FROM read_parquet('{rejected_path}')"
    ).fetchone()[0]

    quality_counts = con.execute(f"""
        SELECT
            COUNT(*) FILTER (
                WHERE quality_zero_distance
            ) AS zero_distance,

            COUNT(*) FILTER (
                WHERE quality_negative_fare
            ) AS negative_fare,

            COUNT(*) FILTER (
                WHERE quality_missing_passenger_count
            ) AS missing_passenger_count,

            COUNT(*) FILTER (
                WHERE quality_distance_over_100
            ) AS distance_over_100,

            COUNT(*) FILTER (
                WHERE quality_distance_over_500
            ) AS distance_over_500,

            COUNT(*) FILTER (
                WHERE quality_distance_over_1000
            ) AS distance_over_1000,

            COUNT(*) FILTER (
                WHERE quality_speed_over_100
            ) AS speed_over_100,

            COUNT(*) FILTER (
                WHERE quality_extreme_distance_missing_ratecode
            ) AS extreme_distance_missing_ratecode,

            COUNT(*) FILTER (
                WHERE quality_missing_ratecode
            ) AS missing_ratecode,

            COUNT(*) FILTER (
                WHERE quality_review_required
            ) AS review_required,

            COUNT(*) FILTER (
                WHERE quality_status = 'HIGH_PRIORITY_REVIEW'
            ) AS high_priority_review

        FROM read_parquet('{accepted_path}')
    """).fetchone()

    quality_names = [
        "zero_distance",
        "negative_fare",
        "missing_passenger_count",
        "distance_over_100",
        "distance_over_500",
        "distance_over_1000",
        "speed_over_100",
        "extreme_distance_missing_ratecode",
        "missing_ratecode",
        "review_required",
        "high_priority_review"
    ]

    quality_summary = dict(zip(quality_names, quality_counts))

    validation = {
        "record_balance": (
            input_count == accepted_count + rejected_count
        ),
        "expected_input_count": input_count == EXPECTED_INPUT,
        "expected_accepted_count": accepted_count == EXPECTED_ACCEPTED,
        "expected_rejected_count": rejected_count == EXPECTED_REJECTED,
        "accepted_parquet_exists": Path(accepted_path).exists(),
        "rejected_parquet_exists": Path(rejected_path).exists()
    }

    summary = {
        "pipeline": "NYC TLC Yellow Taxi Silver ETL",
        "version": "v3",
        "engine": "DuckDB",
        "execution_timestamp_utc": datetime.now(
            timezone.utc
        ).isoformat(),
        "source_files": len(files),
        "input_records": input_count,
        "accepted_records": accepted_count,
        "rejected_records": rejected_count,
        "acceptance_rate_pct": round(
            accepted_count / input_count * 100, 4
        ),
        "rejection_rate_pct": round(
            rejected_count / input_count * 100, 4
        ),
        "quality_flags": quality_summary,
        "quality_thresholds": {
            "distance_review_miles": 100,
            "distance_high_review_miles": 500,
            "distance_very_high_review_miles": 1000,
            "speed_review_mph": 100,
            "note": (
                "Project-specific exploratory thresholds; "
                "not official TLC invalidity limits."
            )
        },
        "validation": validation
    }

    with open(
        OUTPUT / "quality_summary.json",
        "w",
        encoding="utf-8"
    ) as f:
        json.dump(summary, f, indent=4)

    print("\nSILVER ETL V3 SUMMARY")
    print(json.dumps(summary, indent=4))

    if not all(validation.values()):
        raise RuntimeError(
            "V3 validation failed. Review quality_summary.json."
        )

    print("\nSILVER ETL V3: SUCCESS")

finally:
    con.close()
