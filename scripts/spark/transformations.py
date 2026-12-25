from __future__ import annotations

from pyspark.sql import DataFrame
from pyspark.sql import functions as F


PICKUP_COLUMN = "tpep_pickup_datetime"
DROPOFF_COLUMN = "tpep_dropoff_datetime"

REQUIRED_INPUT_COLUMNS = (
    PICKUP_COLUMN,
    DROPOFF_COLUMN,
    "trip_distance",
    "PULocationID",
    "DOLocationID",
    "fare_amount",
    "passenger_count",
    "RatecodeID",
)

DERIVED_OUTPUT_COLUMNS = (
    "source_file",
    "source_month",
    "trip_duration_minutes",
    "reject_reason",
    "pickup_date",
    "pickup_year",
    "pickup_month",
    "pickup_hour",
    "pickup_day_of_week",
    "trip_speed_mph",
    "fare_per_mile",
    "quality_zero_distance",
    "quality_negative_fare",
    "quality_missing_passenger_count",
    "quality_distance_over_100",
    "quality_distance_over_500",
    "quality_distance_over_1000",
    "quality_speed_over_100",
    "quality_extreme_distance_missing_ratecode",
    "quality_missing_ratecode",
    "quality_review_required",
    "quality_status",
)

UTC_ALIASES = {
    "UTC",
    "ETC/UTC",
    "GMT",
    "ETC/GMT",
}


def _validate_input(df: DataFrame) -> None:
    """Validate the input DataFrame before adding derived columns."""
    if not isinstance(df, DataFrame):
        raise TypeError("df must be a pyspark.sql.DataFrame.")

    missing = [
        column
        for column in REQUIRED_INPUT_COLUMNS
        if column not in df.columns
    ]

    if missing:
        raise ValueError(
            "Missing required TLC input columns: "
            + ", ".join(missing)
        )

    conflicts = [
        column
        for column in DERIVED_OUTPUT_COLUMNS
        if column in df.columns
    ]

    if conflicts:
        raise ValueError(
            "Input DataFrame already contains reserved transformation "
            "columns: "
            + ", ".join(conflicts)
        )

    session_timezone = (
        df.sparkSession.conf.get("spark.sql.session.timeZone", "UTC")
        .strip()
        .upper()
    )

    if session_timezone not in UTC_ALIASES:
        raise ValueError(
            "Spark session timezone must be UTC to preserve the "
            "DuckDB timestamp-difference semantics. "
            f"Current timezone: {session_timezone}"
        )


def classify_tlc_trips(
    df: DataFrame,
    *,
    source_file: str | None = None,
    source_month: str | None = None,
) -> DataFrame:
    """
    Validate and classify TLC records.

    Returns the shared classified DataFrame before it is split
    into accepted and rejected records.

    The Spark session timezone must be UTC.
    """
    _validate_input(df)

    if source_file is not None:
        if not isinstance(source_file, str) or not source_file.strip():
            raise ValueError("source_file must be a non-empty string.")

    if source_month is not None:
        if not isinstance(source_month, str) or not source_month.strip():
            raise ValueError("source_month must be a non-empty string.")

    source = df

    if source_file is not None:
        source = source.withColumn(
            "source_file",
            F.lit(source_file),
        )

    if source_month is not None:
        source = source.withColumn(
            "source_month",
            F.lit(source_month),
        )

    pickup = F.col(PICKUP_COLUMN)
    dropoff = F.col(DROPOFF_COLUMN)

    # Casting to Spark TIMESTAMP makes TIMESTAMP_NTZ input handling
    # explicit. UTC is required to avoid local timezone/DST differences.
    pickup_epoch = F.unix_timestamp(pickup.cast("timestamp"))
    dropoff_epoch = F.unix_timestamp(dropoff.cast("timestamp"))

    duration_seconds = dropoff_epoch - pickup_epoch

    derived = source.withColumn(
        "trip_duration_minutes",
        duration_seconds.cast("double") / F.lit(60.0),
    )

    # Preserve DuckDB CASE priority exactly.
    reject_reason = (
        F.when(
            pickup.isNull(),
            F.lit("MISSING_PICKUP_DATETIME"),
        )
        .when(
            dropoff.isNull(),
            F.lit("MISSING_DROPOFF_DATETIME"),
        )
        .when(
            dropoff <= pickup,
            F.lit("INVALID_TIME_ORDER"),
        )
        .when(
            F.col("trip_duration_minutes") > F.lit(1440.0),
            F.lit("DURATION_OVER_24_HOURS"),
        )
        .when(
            F.col("trip_distance").isNull(),
            F.lit("MISSING_TRIP_DISTANCE"),
        )
        .when(
            F.col("trip_distance") < F.lit(0.0),
            F.lit("NEGATIVE_TRIP_DISTANCE"),
        )
        .when(
            F.col("PULocationID").isNull()
            | (F.col("PULocationID") <= F.lit(0)),
            F.lit("INVALID_PICKUP_LOCATION"),
        )
        .when(
            F.col("DOLocationID").isNull()
            | (F.col("DOLocationID") <= F.lit(0)),
            F.lit("INVALID_DROPOFF_LOCATION"),
        )
        .otherwise(F.lit(None).cast("string"))
    )

    return derived.withColumn(
        "reject_reason",
        reject_reason,
    )


def build_accepted_tlc_trips(
    classified_df: DataFrame,
) -> DataFrame:
    """
    Build the accepted output from a shared classified DataFrame.
    """
    pickup = F.col(PICKUP_COLUMN)

    accepted_df = classified_df.filter(
        F.col("reject_reason").isNull()
    )

    # Derived time dimensions. DuckDB DAYOFWEEK uses Sunday=0;
    # Spark dayofweek uses Sunday=1, so subtract one.
    accepted_df = (
        accepted_df
        .withColumn("pickup_date", F.to_date(pickup))
        .withColumn("pickup_year", F.year(pickup))
        .withColumn("pickup_month", F.month(pickup))
        .withColumn("pickup_hour", F.hour(pickup))
        .withColumn(
            "pickup_day_of_week",
            F.dayofweek(pickup) - F.lit(1),
        )
    )

    duration_hours = (
        F.col("trip_duration_minutes") / F.lit(60.0)
    )

    safe_duration_hours = F.when(
        duration_hours != F.lit(0.0),
        duration_hours,
    ).otherwise(F.lit(None).cast("double"))

    safe_trip_distance = F.when(
        F.col("trip_distance") != F.lit(0.0),
        F.col("trip_distance"),
    ).otherwise(F.lit(None).cast("double"))

    accepted_df = (
        accepted_df
        .withColumn(
            "trip_speed_mph",
            F.col("trip_distance") / safe_duration_hours,
        )
        .withColumn(
            "fare_per_mile",
            F.col("fare_amount") / safe_trip_distance,
        )
    )

    # Individual quality flags. Do not coalesce nullable expressions:
    # DuckDB preserves SQL three-valued boolean logic.
    accepted_df = (
        accepted_df
        .withColumn(
            "quality_zero_distance",
            F.col("trip_distance") == F.lit(0.0),
        )
        .withColumn(
            "quality_negative_fare",
            F.col("fare_amount") < F.lit(0.0),
        )
        .withColumn(
            "quality_missing_passenger_count",
            F.col("passenger_count").isNull(),
        )
        .withColumn(
            "quality_distance_over_100",
            F.col("trip_distance") > F.lit(100.0),
        )
        .withColumn(
            "quality_distance_over_500",
            F.col("trip_distance") > F.lit(500.0),
        )
        .withColumn(
            "quality_distance_over_1000",
            F.col("trip_distance") > F.lit(1000.0),
        )
        .withColumn(
            "quality_speed_over_100",
            F.col("trip_speed_mph") > F.lit(100.0),
        )
        .withColumn(
            "quality_extreme_distance_missing_ratecode",
            (
                (F.col("trip_distance") > F.lit(1000.0))
                & F.col("RatecodeID").isNull()
            ),
        )
        .withColumn(
            "quality_missing_ratecode",
            F.col("RatecodeID").isNull(),
        )
    )

    review_required = (
        (F.col("trip_distance") == F.lit(0.0))
        | (F.col("fare_amount") < F.lit(0.0))
        | F.col("passenger_count").isNull()
        | (F.col("trip_distance") > F.lit(100.0))
        | (F.col("trip_speed_mph") > F.lit(100.0))
        | F.col("RatecodeID").isNull()
    )

    accepted_df = accepted_df.withColumn(
        "quality_review_required",
        review_required,
    )

    # Preserve DuckDB status precedence and strict greater-than
    # thresholds. The two >1000 branches in the source SQL are
    # equivalent and are represented by one branch here.
    quality_status = (
        F.when(
            F.col("trip_distance") > F.lit(1000.0),
            F.lit("HIGH_PRIORITY_REVIEW"),
        )
        .when(
            F.col("trip_distance") > F.lit(500.0),
            F.lit("REVIEW"),
        )
        .when(
            F.col("quality_review_required"),
            F.lit("REVIEW"),
        )
        .otherwise(F.lit("CLEAN"))
    )

    return accepted_df.withColumn(
        "quality_status",
        quality_status,
    )


def transform_tlc_trips(
    df: DataFrame,
    *,
    source_file: str | None = None,
    source_month: str | None = None,
) -> tuple[DataFrame, DataFrame]:
    """
    Apply the TLC transformation and quality rules.

    Returns:
        (accepted_df, rejected_df)

    The rejection priority and quality classification mirror the
    DuckDB reference implementation.

    Timestamp differences are calculated at whole-second precision.
    The Spark session timezone must be UTC.
    """
    classified_df = classify_tlc_trips(
        df,
        source_file=source_file,
        source_month=source_month,
    )

    rejected_df = classified_df.filter(
        F.col("reject_reason").isNotNull()
    )

    accepted_df = build_accepted_tlc_trips(
        classified_df
    )

    return accepted_df, rejected_df
