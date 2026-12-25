from __future__ import annotations

import csv
import hashlib
import gc
import importlib.util
import json
import sys
import traceback

from datetime import datetime, timezone
from pathlib import Path


# ------------------------------------------------------------
# Arguments
# ------------------------------------------------------------

SILVER_ROOT = Path(sys.argv[1])
CONTRACT_SCRIPT = Path(sys.argv[2])
IVY_CACHE = sys.argv[3]
SPARK_LOCAL = sys.argv[4]
REPORT_DIR = Path(sys.argv[5])
BATCH_ID = sys.argv[6]
APP_NAME = sys.argv[7]
SUMMARY_JSON = Path(sys.argv[8])
SUMMARY_CSV = Path(sys.argv[9])
DEEQU_JAR = Path(sys.argv[10])

MONTHLY_EXPECTED = {
    "2024-01": 2964624,
    "2024-02": 3007526,
    "2024-03": 3582628,
    "2024-04": 3514289,
    "2024-05": 3723833,
    "2024-06": 3539193,
    "2024-07": 3076903,
    "2024-08": 2979183,
    "2024-09": 3633030,
    "2024-10": 3833771,
    "2024-11": 3646369,
    "2024-12": 3668371,
}

ANNUAL_ACCEPTED = 41155980
ANNUAL_REJECTED = 13740
ANNUAL_TOTAL = 41169720

MONTHS = list(MONTHLY_EXPECTED.keys())

ACCEPTED_CONSTRAINTS_PER_MONTH = 26
REJECTED_CONSTRAINTS_PER_MONTH = 6
CONSTRAINTS_PER_MONTH = (
    ACCEPTED_CONSTRAINTS_PER_MONTH
    + REJECTED_CONSTRAINTS_PER_MONTH
)
EXPECTED_CONSTRAINT_APPLICATIONS = (
    len(MONTHS) * CONSTRAINTS_PER_MONTH
)

if len(MONTHS) != 12:
    raise RuntimeError("Expected exactly 12 months.")

if sum(MONTHLY_EXPECTED.values()) != ANNUAL_TOTAL:
    raise RuntimeError("Monthly expected source rows do not reconcile.")

started_at = datetime.now(timezone.utc).isoformat()

results = []
fatal_error = None
shutdown_warning = None
spark = None
contract = None


def now_utc():
    return datetime.now(timezone.utc).isoformat()


def write_json_atomic(path, payload):
    temporary = path.with_name(path.name + ".tmp")

    temporary.write_text(
        json.dumps(
            payload,
            indent=2,
            ensure_ascii=False,
            allow_nan=False,
        ),
        encoding="utf-8",
    )

    temporary.replace(path)



def save_summary(finalize=False):

    completed = [
        item for item in results
        if item["status"] in ("PASS", "QUALITY_FAIL")
    ]

    passed = [
        item for item in results
        if item["status"] == "PASS"
    ]

    quality_failed = [
        item for item in results
        if item["status"] == "QUALITY_FAIL"
    ]

    actual_accepted = sum(
        int(item["accepted_rows"])
        for item in completed
    )

    actual_rejected = sum(
        int(item["rejected_rows"])
        for item in completed
    )

    actual_total = sum(
        int(item["total_rows"])
        for item in completed
    )

    total_constraints = sum(
        int(item.get("total_constraints", 0))
        for item in completed
    )

    failed_constraints = sum(
        int(item.get("failed_constraints", 0))
        for item in completed
    )

    annual_reconciled = (
        len(completed) == 12
        and actual_accepted == ANNUAL_ACCEPTED
        and actual_rejected == ANNUAL_REJECTED
        and actual_total == ANNUAL_TOTAL
    )

    monthly_constraint_counts_valid = (
        len(completed) == 12
        and all(
            int(item.get("total_constraints", 0))
            == CONSTRAINTS_PER_MONTH
            for item in completed
        )
    )

    constraints_reconciled = (
        monthly_constraint_counts_valid
        and total_constraints == EXPECTED_CONSTRAINT_APPLICATIONS
        and failed_constraints == 0
    )

    if not finalize and fatal_error is None:
        batch_status = "RUNNING"

    elif fatal_error:
        batch_status = "INCOMPLETE"

    elif len(completed) != 12:
        batch_status = "INCOMPLETE"

    elif not annual_reconciled:
        batch_status = "ANNUAL_RECONCILIATION_MISMATCH"

    elif quality_failed or not constraints_reconciled:
        batch_status = "COMPLETED_WITH_QUALITY_FAILURES"

    else:
        batch_status = "PASS"

    contract_hash = (
        hashlib.sha256(CONTRACT_SCRIPT.read_bytes()).hexdigest()
        if CONTRACT_SCRIPT.is_file()
        else None
    )

    summary = {
        "project": "NYC Urban Mobility & City Services Intelligence",
        "year": 2024,
        "batch_run_id": BATCH_ID,
        "application": APP_NAME,
        "execution_mode": "single_spark_session",
        "started_at_utc": started_at,
        "finished_at_utc": now_utc() if finalize else None,
        "status": batch_status,
        "months_planned": 12,
        "months_completed": len(completed),
        "months_passed": len(passed),
        "months_with_quality_failures": len(quality_failed),
        "fatal_error": fatal_error,
        "spark_shutdown_warning": shutdown_warning,
        "production_data_modified": False,
        "contract": {
            "script": str(CONTRACT_SCRIPT),
            "sha256": contract_hash,
            "allowed_reject_reason_count": 8,
            "dependency_loading_mode": "local_jar",
            "deequ_jar": str(DEEQU_JAR),
            "deequ_jar_sha256": hashlib.sha256(
                DEEQU_JAR.read_bytes()
            ).hexdigest(),
        },
        "quality_contract": {
            "accepted_constraints_per_month": ACCEPTED_CONSTRAINTS_PER_MONTH,
            "rejected_constraints_per_month": REJECTED_CONSTRAINTS_PER_MONTH,
            "constraints_per_month": CONSTRAINTS_PER_MONTH,
            "expected_constraint_applications": EXPECTED_CONSTRAINT_APPLICATIONS,
            "actual_constraint_applications": total_constraints,
            "failed_constraints": failed_constraints,
            "passed": constraints_reconciled,
        },
        "annual_reconciliation": {
            "accepted_rows": actual_accepted,
            "expected_accepted_rows": ANNUAL_ACCEPTED,
            "rejected_rows": actual_rejected,
            "expected_rejected_rows": ANNUAL_REJECTED,
            "total_rows": actual_total,
            "expected_total_rows": ANNUAL_TOTAL,
            "passed": annual_reconciled,
        },
        "results": results,
    }

    write_json_atomic(SUMMARY_JSON, summary)

    csv_fields = [
        "month",
        "status",
        "accepted_rows",
        "rejected_rows",
        "total_rows",
        "expected_source_rows",
        "accepted_constraints",
        "rejected_constraints",
        "total_constraints",
        "failed_constraints",
        "elapsed_seconds",
        "report_path",
        "error",
    ]

    with SUMMARY_CSV.open(
        "w",
        newline="",
        encoding="utf-8-sig",
    ) as stream:

        writer = csv.DictWriter(
            stream,
            fieldnames=csv_fields,
            extrasaction="ignore",
        )

        writer.writeheader()
        writer.writerows(results)

    return summary


def load_contract_module():

    placeholder_report = REPORT_DIR / "_module_import_placeholder.json"

    original_argv = sys.argv[:]

    try:
        sys.argv = [
            str(CONTRACT_SCRIPT),
            str(SILVER_ROOT),
            MONTHS[0],
            IVY_CACHE,
            SPARK_LOCAL,
            str(placeholder_report),
            APP_NAME,
        ]

        spec = importlib.util.spec_from_file_location(
            "nyc_monthly_deequ_contract",
            CONTRACT_SCRIPT,
        )

        if spec is None or spec.loader is None:
            raise RuntimeError("Could not load monthly contract module.")

        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)

        return module

    finally:
        sys.argv = original_argv


def run_month(spark, contract, month):

    month_started = datetime.now(timezone.utc)

    expected_rows = int(MONTHLY_EXPECTED[month])

    report_path = REPORT_DIR / (
        f"deequ_quality_contract_{month}_{BATCH_ID}.json"
    )

    if report_path.exists():
        raise FileExistsError(
            f"Refusing to overwrite report: {report_path}"
        )

    month_root = SILVER_ROOT / "partitions" / month

    accepted_files = contract.find_parquet_files(
        month_root,
        "accepted",
    )

    rejected_files = contract.find_parquet_files(
        month_root,
        "rejected",
    )

    if not accepted_files:
        raise RuntimeError(f"{month}: accepted Parquet files not found.")

    if not rejected_files:
        raise RuntimeError(f"{month}: rejected Parquet files not found.")

    print(
        f"\n[{month}] Accepted files: {len(accepted_files)}",
        flush=True,
    )
    print(
        f"[{month}] Rejected files: {len(rejected_files)}",
        flush=True,
    )

    accepted_df = None
    rejected_df = None

    try:

        accepted_df = spark.read.parquet(
            *[str(path) for path in accepted_files]
        )

        rejected_df = spark.read.parquet(
            *[str(path) for path in rejected_files]
        )

        accepted_required = {
            "source_file",
            "source_month",
            "quality_status",
            "passenger_count",
            "RatecodeID",
            "trip_distance",
            "trip_speed_mph",
            "fare_amount",
            *contract.QUALITY_FLAGS,
        }

        rejected_required = {
            "source_file",
            "source_month",
            "reject_reason",
        }

        accepted_missing = sorted(
            accepted_required - set(accepted_df.columns)
        )

        rejected_missing = sorted(
            rejected_required - set(rejected_df.columns)
        )

        if accepted_missing:
            raise RuntimeError(
                f"{month}: accepted schema missing {accepted_missing}"
            )

        if rejected_missing:
            raise RuntimeError(
                f"{month}: rejected schema missing {rejected_missing}"
            )

        accepted_count = int(accepted_df.count())
        rejected_count = int(rejected_df.count())

        total_count = accepted_count + rejected_count

        print(
            f"[{month}] Accepted rows: {accepted_count:,}",
            flush=True,
        )

        print(
            f"[{month}] Rejected rows: {rejected_count:,}",
            flush=True,
        )

        if total_count != expected_rows:
            raise RuntimeError(
                f"{month}: row count mismatch. "
                f"Expected {expected_rows:,}, got {total_count:,}."
            )

        # The original monthly contract uses MONTH globally.
        contract.MONTH = month
        contract.SILVER_ROOT = SILVER_ROOT
        contract.APP_NAME = APP_NAME

        # ----------------------------------------------------
        # Accepted profiling
        # ----------------------------------------------------

        accepted_analyzers = [
            contract.Size(),
            contract.Completeness("source_file"),
            contract.Completeness("source_month"),
            contract.Completeness("quality_status"),
            contract.Minimum("trip_distance"),
            contract.Maximum("trip_distance"),
            contract.Minimum("fare_amount"),
            contract.Maximum("fare_amount"),
            contract.Minimum("trip_speed_mph"),
            contract.Maximum("trip_speed_mph"),
        ]

        for flag in contract.QUALITY_FLAGS:
            accepted_analyzers.append(
                contract.Completeness(flag)
            )

        print(
            f"[{month}] Running accepted profiling...",
            flush=True,
        )

        accepted_metrics = contract.run_analysis(
            spark,
            accepted_df,
            accepted_analyzers,
        )

        # ----------------------------------------------------
        # Rejected profiling
        # ----------------------------------------------------

        rejected_metrics = contract.run_analysis(
            spark,
            rejected_df,
            [
                contract.Size(),
                contract.Completeness("source_file"),
                contract.Completeness("source_month"),
                contract.Completeness("reject_reason"),
            ],
        )

        # ----------------------------------------------------
        # Accepted verification
        # ----------------------------------------------------

        print(
            f"[{month}] Running accepted quality contract...",
            flush=True,
        )

        accepted_check = contract.build_accepted_check(spark)

        accepted_verification = contract.run_verification(
            spark,
            accepted_df,
            accepted_check,
        )

        # ----------------------------------------------------
        # Rejected verification
        # ----------------------------------------------------

        print(
            f"[{month}] Running rejected quality contract...",
            flush=True,
        )

        rejected_check = contract.build_rejected_check(spark)

        rejected_verification = contract.run_verification(
            spark,
            rejected_df,
            rejected_check,
        )

        total_constraints = (
            accepted_verification["constraint_count"]
            + rejected_verification["constraint_count"]
        )

        failed_constraints = (
            accepted_verification["failed_constraint_count"]
            + rejected_verification["failed_constraint_count"]
        )

        contract_status = (
            "PASS"
            if total_constraints == 32 and failed_constraints == 0
            else "FAIL"
        )

        finished_at = datetime.now(timezone.utc)

        report = {
            "application": APP_NAME,
            "batch_run_id": BATCH_ID,
            "execution_mode": "single_spark_session",
            "month": month,
            "started_at_utc": month_started.isoformat(),
            "finished_at_utc": finished_at.isoformat(),
            "spark_version_expected": "4.1.4",
            "pydeequ_version": contract.pydeequ.__version__,
            "pyspark_version": contract.pyspark.__version__,
            "deequ_maven_coordinate": contract.pydeequ.deequ_maven_coord,
            "scope": {
                "accepted_files": len(accepted_files),
                "rejected_files": len(rejected_files),
                "accepted_rows": accepted_count,
                "rejected_rows": rejected_count,
                "total_rows": total_count,
                "expected_source_rows": expected_rows,
            },
            "profiling": {
                "accepted": accepted_metrics,
                "rejected": rejected_metrics,
            },
            "verification": {
                "accepted": accepted_verification,
                "rejected": rejected_verification,
            },
            "summary": {
                "total_constraints": total_constraints,
                "failed_constraints": failed_constraints,
                "accepted_status": accepted_verification["overall_status"],
                "rejected_status": rejected_verification["overall_status"],
                "production_data_modified": False,
            },
            "status": contract_status,
        }

        write_json_atomic(
            report_path,
            contract.json_safe(report),
        )

        elapsed = (
            finished_at - month_started
        ).total_seconds()

        result = {
            "month": month,
            "status": (
                "PASS" if contract_status == "PASS"
                else "QUALITY_FAIL"
            ),
            "accepted_rows": accepted_count,
            "rejected_rows": rejected_count,
            "total_rows": total_count,
            "expected_source_rows": expected_rows,
            "accepted_constraints": accepted_verification["constraint_count"],
            "rejected_constraints": rejected_verification["constraint_count"],
            "total_constraints": total_constraints,
            "failed_constraints": failed_constraints,
            "elapsed_seconds": round(elapsed, 2),
            "report_path": str(report_path),
            "error": None,
        }

        print(
            f"[{month}] Constraints: {total_constraints}; "
            f"failed: {failed_constraints}; "
            f"status: {contract_status}",
            flush=True,
        )

        print(
            f"[{month}] Report: {report_path}",
            flush=True,
        )

        return result

    finally:

        if accepted_df is not None:
            del accepted_df

        if rejected_df is not None:
            del rejected_df

        # Do not persist monthly DataFrames between months.
        spark.catalog.clearCache()

        gc.collect()



def validate_output_paths():

    if not SILVER_ROOT.is_dir():
        raise FileNotFoundError(
            f"Silver root does not exist: {SILVER_ROOT}"
        )

    if not CONTRACT_SCRIPT.is_file():
        raise FileNotFoundError(
            f"Monthly contract does not exist: {CONTRACT_SCRIPT}"
        )

    if not DEEQU_JAR.is_file():
        raise FileNotFoundError(
            f"Local Deequ JAR does not exist: {DEEQU_JAR}"
        )

    if sum(MONTHLY_EXPECTED.values()) != ANNUAL_TOTAL:
        raise RuntimeError("Annual source-row expectations do not reconcile.")

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    SUMMARY_JSON.parent.mkdir(parents=True, exist_ok=True)
    SUMMARY_CSV.parent.mkdir(parents=True, exist_ok=True)

    planned_outputs = [
        SUMMARY_JSON,
        SUMMARY_CSV,
    ]

    planned_outputs.extend(
        REPORT_DIR / f"deequ_quality_contract_{month}_{BATCH_ID}.json"
        for month in MONTHS
    )

    resolved_paths = [
        str(path.resolve()).casefold()
        for path in planned_outputs
    ]

    if len(resolved_paths) != len(set(resolved_paths)):
        raise RuntimeError("Output paths are not unique.")

    existing = [
        str(path)
        for path in planned_outputs
        if path.exists()
    ]

    if existing:
        raise FileExistsError(
            "Refusing to overwrite existing batch outputs: "
            + "; ".join(existing)
        )



def main():

    global contract
    global spark
    global fatal_error
    global shutdown_warning

    validate_output_paths()
    save_summary(finalize=False)

    try:

        if not CONTRACT_SCRIPT.is_file():
            raise FileNotFoundError(CONTRACT_SCRIPT)

        contract = load_contract_module()

        print(
            "\nCreating ONE Spark session for all 12 months...",
            flush=True,
        )

        spark = (
            contract.SparkSession.builder
            .appName(APP_NAME)
            .master("local[2]")
            # Load the verified local Deequ JAR directly.
            # This bypasses Maven/Ivy package resolution.
            .config("spark.jars", str(DEEQU_JAR))
            .config("spark.jars.ivy", IVY_CACHE)
            .config("spark.driver.host", "127.0.0.1")
            .config("spark.driver.bindAddress", "127.0.0.1")
            .config("spark.driver.memory", "2g")
            .config("spark.executor.memory", "2g")
            .config("spark.executor.heartbeatInterval", "10s")
            .config("spark.executor.heartbeat.maxFailures", "10")
            .config("spark.network.timeout", "300s")
            .config("spark.local.dir", SPARK_LOCAL)
            .config("spark.ui.enabled", "false")
            .config("spark.sql.shuffle.partitions", "4")
            .config("spark.sql.adaptive.enabled", "true")
            .config("spark.sql.session.timeZone", "UTC")
            .config(
                "spark.sql.warehouse.dir",
                "file:///D:/NYC_Mobility_Deequ_Cluster/spark-warehouse",
            )
            .getOrCreate()
        )

        contract.ACTIVE_SPARK_SESSION = spark

        spark.sparkContext.setLogLevel("WARN")

        if spark.version != "4.1.4":
            raise RuntimeError(
                f"Unexpected Spark version: {spark.version}"
            )

        loaded_jars = (
            spark.sparkContext._jsc.sc().listJars().toString()
        )

        if "deequ" not in loaded_jars.lower():
            raise RuntimeError("Deequ JAR was not registered.")

        print(
            "SPARK_SESSION_CREATED",
            flush=True,
        )

        print("Spark:", spark.version, flush=True)
        print("Deequ JAR registered: True", flush=True)
        print("Heartbeat maximum failures: 10", flush=True)

        for month in MONTHS:

            print(
                f"\n========== MONTH STARTED: {month} ==========",
                flush=True,
            )

            result = run_month(
                spark,
                contract,
                month,
            )

            results.append(result)

            # Persist the checkpoint after every completed month.
            current_summary = save_summary(finalize=False)

            print(
                f"MONTH_FINISHED: {month} | "
                f"status={result['status']} | "
                f"completed={current_summary['months_completed']}/12",
                flush=True,
            )

        print(
            "\nALL MONTHS PROCESSED IN ONE SPARK SESSION.",
            flush=True,
        )

    except Exception as exc:

        fatal_error = f"{type(exc).__name__}: {exc}"

        print(
            "\nANNUAL DEEQU EXECUTION ERROR",
            flush=True,
        )

        traceback.print_exc()

    finally:

        if spark is not None:

            try:
                spark.stop()

                print(
                    "Spark session stopped successfully.",
                    flush=True,
                )

            except Exception as exc:

                shutdown_warning = (
                    f"{type(exc).__name__}: {exc}"
                )

                print(
                    "Spark shutdown warning:",
                    shutdown_warning,
                    flush=True,
                )

                traceback.print_exc()

        if contract is not None:
            contract.ACTIVE_SPARK_SESSION = None

    final_summary = save_summary(finalize=True)

    print(
        "\n========== ANNUAL DEEQU RESULT ==========",
        flush=True,
    )

    print(
        "Batch status:",
        final_summary["status"],
        flush=True,
    )

    print(
        "Months completed:",
        final_summary["months_completed"],
        flush=True,
    )

    print(
        "Months passed:",
        final_summary["months_passed"],
        flush=True,
    )

    print(
        "Accepted rows:",
        final_summary["annual_reconciliation"]["accepted_rows"],
        flush=True,
    )

    print(
        "Rejected rows:",
        final_summary["annual_reconciliation"]["rejected_rows"],
        flush=True,
    )

    print(
        "Total rows:",
        final_summary["annual_reconciliation"]["total_rows"],
        flush=True,
    )

    print(
        "Annual reconciliation:",
        final_summary["annual_reconciliation"]["passed"],
        flush=True,
    )

    print(
        "Summary JSON:",
        SUMMARY_JSON,
        flush=True,
    )

    print(
        "Summary CSV:",
        SUMMARY_CSV,
        flush=True,
    )

    if final_summary["status"] == "PASS":
        return 0

    if final_summary["status"] == "COMPLETED_WITH_QUALITY_FAILURES":
        return 4

    return 10


if __name__ == "__main__":
    sys.exit(main())