from __future__ import annotations

import csv
import hashlib
import sys
from datetime import datetime, timezone
from pathlib import Path

import snowflake.connector
from getpass import getpass


PROJECT_ROOT = Path(__file__).resolve().parents[3]
GOLD_ROOT = (
    PROJECT_ROOT
    / "data"
    / "gold"
    / "nyc_mobility_services_q2_2024"
)

STAGE = "@NYC_MOBILITY.LANDING.NYC_GOLD_STAGE"

EXPECTED_FILES = {
    "dim_date.parquet",
    "dim_zone.parquet",
    "dim_borough.parquet",
    "fact_tlc_daily.parquet",
    "fact_tlc_zone_daily.parquet",
    "fact_311_daily_borough.parquet",
    "fact_weather_daily.parquet",
}


def file_hash(path: Path, algorithm: str) -> str:
    digest = hashlib.new(algorithm)

    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)

    return digest.hexdigest()


def stage_inventory(cursor):
    cursor.execute(f"LIST {STAGE}")
    rows = cursor.fetchall()

    inventory = {}

    for row in rows:
        file_name = Path(str(row[0]).replace("\\", "/")).name

        if file_name in inventory:
            raise RuntimeError(
                f"Duplicate filename in stage: {file_name}"
            )

        inventory[file_name] = {
            "size": int(row[1]),
            "md5": str(row[2]).lower() if row[2] else "",
        }

    return inventory


def main() -> int:
    private_key_path = (
        PROJECT_ROOT
        / ".secrets"
        / "snowflake"
        / "nyc_ingest_rsa_key.p8"
    )

    if not private_key_path.is_file():
        raise FileNotFoundError(
            f"Encrypted private key not found: {private_key_path}"
        )

    if not GOLD_ROOT.is_dir():
        raise FileNotFoundError(
            f"Gold directory not found: {GOLD_ROOT}"
        )

    files = sorted(GOLD_ROOT.glob("*.parquet"))

    actual_names = {path.name for path in files}

    if actual_names != EXPECTED_FILES:
        raise RuntimeError(
            "Gold inventory mismatch. "
            f"Missing={EXPECTED_FILES - actual_names}; "
            f"Unexpected={actual_names - EXPECTED_FILES}"
        )

    local_metadata = {}

    for path in files:
        local_metadata[path.name] = {
            "size": path.stat().st_size,
            "md5": file_hash(path, "md5"),
            "sha256": file_hash(path, "sha256"),
        }

    print("LOCAL INVENTORY: PASS")
    print(f"Files: {len(files)}")
    print(
        "Total bytes:",
        sum(item["size"] for item in local_metadata.values()),
    )

    connection = None
    statuses = {}

    try:
        private_key_passphrase = getpass(
            "Snowflake private-key passphrase: "
        )

        connection = snowflake.connector.connect(
            account="FO10931.eu-central-2.aws",
            user="CIGDEMSEHITOGLU",
            authenticator="SNOWFLAKE_JWT",
            private_key_file=str(private_key_path),
            private_key_password=private_key_passphrase,
            role="NYC_INGEST_ROLE",
            database="NYC_MOBILITY",
            schema="LANDING",
            application="NYC_MOBILITY_GOLD_INGESTION_06",
            session_parameters={
                "QUERY_TAG": "NYC_MOBILITY_GOLD_INGESTION_06"
            },
        )

        cursor = connection.cursor()

        try:
            cursor.execute(
                """
                SELECT
                    CURRENT_ROLE(),
                    CURRENT_DATABASE(),
                    CURRENT_SCHEMA(),
                    CURRENT_WAREHOUSE()
                """
            )

            context = cursor.fetchone()

            print("\nSNOWFLAKE SESSION")
            print(f"Role: {context[0]}")
            print(f"Database: {context[1]}")
            print(f"Schema: {context[2]}")
            print(f"Warehouse: {context[3]}")

            if (
                context[0] != "NYC_INGEST_ROLE"
                or context[1] != "NYC_MOBILITY"
                or context[2] != "LANDING"
            ):
                raise RuntimeError(
                    "Unexpected Snowflake session context."
                )

            existing = stage_inventory(cursor)

            unexpected = set(existing) - EXPECTED_FILES

            if unexpected:
                raise RuntimeError(
                    "Unexpected files already exist in stage: "
                    f"{sorted(unexpected)}"
                )

            for path in files:
                name = path.name
                local = local_metadata[name]

                if name in existing:
                    statuses[name] = "ALREADY_STAGED"
                    print(
                        f"EXISTS: {name} "
                        "(content will be verified by GET)"
                    )
                    continue

                # Windows file URI; quoting protects paths containing spaces.
                # Snowflake PUT requires forward slashes for Windows paths
                # when the path contains spaces or special characters.
                windows_path = path.resolve().as_posix()
                file_uri = "file://" + windows_path
                escaped_uri = file_uri.replace("'", "''")

                put_sql = (
                    f"PUT '{escaped_uri}' {STAGE} "
                    "AUTO_COMPRESS=FALSE "
                    "OVERWRITE=FALSE "
                    "PARALLEL=4"
                )

                cursor.execute(put_sql)
                results = cursor.fetchall()

                if len(results) != 1:
                    raise RuntimeError(
                        f"Unexpected PUT result for {name}: {results}"
                    )

                result = results[0]
                put_status = str(result[6]).upper()

                if put_status not in {"UPLOADED", "SKIPPED"}:
                    raise RuntimeError(
                        f"PUT failed for {name}: {result}"
                    )

                statuses[name] = put_status
                print(
                    f"{put_status}: {name} "
                    f"({local['size']:,} bytes)"
                )

            final_inventory = stage_inventory(cursor)

            if set(final_inventory) != EXPECTED_FILES:
                raise RuntimeError(
                    "Final stage inventory mismatch. "
                    f"Found={sorted(final_inventory)}"
                )

            # Download staged files to a temporary directory.
            # GET automatically decrypts files from the internal stage.
            import tempfile

            with tempfile.TemporaryDirectory(
                prefix="nyc_sf_stage_verify_"
            ) as download_dir:

                download_uri = (
                    "file://"
                    + Path(download_dir).resolve().as_posix()
                )
                escaped_download_uri = download_uri.replace("'", "''")

                cursor.execute(
                    f"GET {STAGE} "
                    f"'{escaped_download_uri}' PARALLEL=4"
                )
                cursor.fetchall()

                downloaded_paths = {}

                for downloaded_path in Path(download_dir).rglob("*"):
                    if downloaded_path.is_file():
                        name = downloaded_path.name

                        if name in downloaded_paths:
                            raise RuntimeError(
                                f"Duplicate downloaded filename: {name}"
                            )

                        downloaded_paths[name] = downloaded_path

                if set(downloaded_paths) != EXPECTED_FILES:
                    raise RuntimeError(
                        "Downloaded file inventory mismatch. "
                        f"Found={sorted(downloaded_paths)}"
                    )

                for name, local in local_metadata.items():
                    downloaded = downloaded_paths[name]

                    if downloaded.stat().st_size != local["size"]:
                        raise RuntimeError(
                            f"Round-trip size validation failed: {name}"
                        )

                    downloaded_sha256 = file_hash(
                        downloaded,
                        "sha256"
                    )

                    if downloaded_sha256 != local["sha256"]:
                        raise RuntimeError(
                            f"Round-trip SHA256 validation failed: {name}"
                        )

                    transfer_status = statuses.get(
                        name,
                        "ALREADY_STAGED"
                    )

                    statuses[name] = (
                        f"{transfer_status}_ROUND_TRIP_SHA256_VERIFIED"
                    )

                    print(
                        f"SHA256 VERIFIED: {name} "
                        f"({local['size']:,} bytes)"
                    )

            print("\\nSTAGE ROUND-TRIP VALIDATION: PASS")
            print(f"Verified files: {len(EXPECTED_FILES)}")

            print("\nSTAGE VALIDATION: PASS")
            print(f"Verified files: {len(final_inventory)}")

        finally:
            cursor.close()

    finally:
        if connection is not None:
            connection.close()

    run_id = datetime.now(timezone.utc).strftime(
        "run_%Y%m%d_%H%M%S"
    )

    report_dir = (
        PROJECT_ROOT
        / "reports"
        / "cloud_warehouse"
        / "snowflake"
        / "ingestion_runs"
        / run_id
    )

    report_dir.mkdir(parents=True, exist_ok=False)

    manifest_path = report_dir / "upload_manifest.csv"

    with manifest_path.open(
        "w",
        newline="",
        encoding="utf-8",
    ) as output:
        writer = csv.DictWriter(
            output,
            fieldnames=[
                "file_name",
                "source_path",
                "file_size_bytes",
                "md5",
                "sha256",
                "stage",
                "status",
                "verified_at_utc",
            ],
        )

        writer.writeheader()

        for path in files:
            metadata = local_metadata[path.name]

            writer.writerow({
                "file_name": path.name,
                "source_path": str(path),
                "file_size_bytes": metadata["size"],
                "md5": metadata["md5"],
                "sha256": metadata["sha256"],
                "stage": STAGE,
                "status": statuses[path.name],
                "verified_at_utc": datetime.now(
                    timezone.utc
                ).isoformat(),
            })

    print("\nUPLOAD COMPLETE")
    print(f"Files: {len(files)}")
    print(f"Manifest: {manifest_path}")

    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"\nINGESTION FAILED: {exc}", file=sys.stderr)
        raise
