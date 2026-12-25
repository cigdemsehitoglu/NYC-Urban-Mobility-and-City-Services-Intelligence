from __future__ import annotations

import json
import tempfile
import unittest

from pathlib import Path
from types import SimpleNamespace

from scripts.spark.storage import (
    ConcurrentRunError,
    ManifestError,
    RunLock,
    StoragePaths,
    append_run_event,
    build_version_directory,
    cleanup_run_staging,
    cleanup_staging_directory,
    create_staging_directory,
    load_manifest,
    output_pair_is_valid,
    publish_staging_directory,
    save_manifest_atomic,
)


class TestSparkStorage(unittest.TestCase):

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(
            prefix="nyc_spark_storage_"
        )

        self.root = Path(self.temporary.name).resolve()
        self.output = self.root / "data" / "spark_output"

        config = SimpleNamespace(
            project_root=self.root,
            output_dir=self.output,
        )

        self.paths = StoragePaths.from_config(config)

    def tearDown(self):
        self.temporary.cleanup()

    def test_storage_layout_is_separate_and_project_bounded(self):
        self.paths.ensure_directories()

        self.assertTrue(self.paths.output_dir.is_dir())
        self.assertTrue(self.paths.partitions_dir.is_dir())
        self.assertTrue(self.paths.staging_dir.is_dir())
        self.assertTrue(self.paths.runs_dir.is_dir())

        self.assertTrue(
            self.paths.output_dir.is_relative_to(self.root)
        )

        self.assertEqual(
            "data/spark_output/partitions",
            self.paths.relative_path(self.paths.partitions_dir),
        )

    def test_output_outside_project_root_is_rejected(self):
        config = SimpleNamespace(
            project_root=self.root,
            output_dir=self.root.parent / "outside_spark",
        )

        with self.assertRaises(ValueError):
            StoragePaths.from_config(config)

    def test_manifest_creation_and_atomic_update(self):
        self.paths.ensure_directories()

        manifest = load_manifest(
            self.paths.manifest_path,
            pipeline_name="NYC TLC Spark Incremental ETL",
        )

        self.assertEqual({}, manifest["files"])

        manifest["files"]["2024-01"] = {
            "status": "SUCCESS",
            "input_records": 100,
        }

        save_manifest_atomic(
            self.paths.manifest_path,
            manifest,
            pipeline_version="1.0.0",
        )

        loaded = load_manifest(
            self.paths.manifest_path,
            pipeline_name="NYC TLC Spark Incremental ETL",
        )

        self.assertEqual(
            100,
            loaded["files"]["2024-01"]["input_records"],
        )

        self.assertEqual(
            "1.0.0",
            loaded["pipeline_version"],
        )

        temporary_files = list(
            self.paths.output_dir.glob("*.tmp")
        )

        self.assertEqual([], temporary_files)

    def test_manifest_from_different_pipeline_is_rejected(self):
        self.paths.ensure_directories()

        self.paths.manifest_path.write_text(
            json.dumps({
                "pipeline": "DIFFERENT PIPELINE",
                "files": {},
            }),
            encoding="utf-8",
        )

        with self.assertRaises(ManifestError):
            load_manifest(
                self.paths.manifest_path,
                pipeline_name="NYC TLC Spark Incremental ETL",
            )

    def test_invalid_manifest_structure_is_rejected(self):
        self.paths.ensure_directories()

        self.paths.manifest_path.write_text(
            json.dumps({
                "pipeline": "NYC TLC Spark Incremental ETL",
                "files": [],
            }),
            encoding="utf-8",
        )

        with self.assertRaises(ManifestError):
            load_manifest(
                self.paths.manifest_path,
                pipeline_name="NYC TLC Spark Incremental ETL",
            )

    def test_run_events_are_valid_jsonl(self):
        self.paths.ensure_directories()

        append_run_event(
            self.paths.run_log_path,
            "RUN_STARTED",
            "run_001",
            month_count=12,
        )

        append_run_event(
            self.paths.run_log_path,
            "RUN_COMPLETED",
            "run_001",
            status="SUCCESS",
        )

        lines = self.paths.run_log_path.read_text(
            encoding="utf-8"
        ).splitlines()

        self.assertEqual(2, len(lines))

        events = [
            json.loads(line)
            for line in lines
        ]

        self.assertEqual(
            ["RUN_STARTED", "RUN_COMPLETED"],
            [event["event"] for event in events],
        )

        self.assertEqual(
            "run_001",
            events[0]["run_id"],
        )

    def test_run_lock_blocks_another_process(self):
        self.paths.ensure_directories()

        with RunLock(
            self.paths.lock_path,
            run_id="run_001",
        ):
            self.assertTrue(
                self.paths.lock_path.is_file()
            )

            with self.assertRaises(ConcurrentRunError):
                with RunLock(
                    self.paths.lock_path,
                    run_id="run_002",
                ):
                    pass

        self.assertFalse(
            self.paths.lock_path.exists()
        )

    def test_run_lock_releases_after_exception(self):
        self.paths.ensure_directories()

        with self.assertRaises(RuntimeError):
            with RunLock(
                self.paths.lock_path,
                run_id="run_exception",
            ):
                raise RuntimeError("Simulated pipeline failure.")

        self.assertFalse(
            self.paths.lock_path.exists()
        )

    def test_staging_directory_is_run_and_month_scoped(self):
        self.paths.ensure_directories()

        stage = create_staging_directory(
            self.paths,
            run_id="run_001",
            month_key="2024-01",
        )

        self.assertTrue(stage.is_dir())

        with self.assertRaises(FileExistsError):
            create_staging_directory(
                self.paths,
                run_id="run_001",
                month_key="2024-01",
            )

        self.assertTrue(
            cleanup_run_staging(
                self.paths,
                "run_001",
            )
        )

        self.assertFalse(stage.exists())

    def test_staging_cleanup_rejects_paths_outside_staging(self):
        self.paths.ensure_directories()

        outside = self.root / "unrelated"

        outside.mkdir()

        with self.assertRaises(ValueError):
            cleanup_staging_directory(
                self.paths,
                outside,
            )

        self.assertTrue(outside.is_dir())

    def test_version_directory_uses_immutable_identifiers(self):
        self.paths.ensure_directories()

        schema_hash = "a" * 64
        source_hash = "b" * 64

        result = build_version_directory(
            self.paths,
            month_key="2024-01",
            pipeline_version="1.0.0",
            schema_fingerprint=schema_hash,
            source_sha256=source_hash,
        )

        self.assertEqual(
            schema_hash[:12],
            result.parent.name,
        )

        self.assertEqual(
            source_hash[:16],
            result.name,
        )

        self.assertTrue(
            result.is_relative_to(
                self.paths.partitions_dir
            )
        )

    def test_invalid_version_hash_is_rejected(self):
        with self.assertRaises(ValueError):
            build_version_directory(
                self.paths,
                month_key="2024-01",
                pipeline_version="1.0.0",
                schema_fingerprint="invalid",
                source_sha256="b" * 64,
            )

    def test_atomic_publication_moves_staging_directory(self):
        self.paths.ensure_directories()

        stage = create_staging_directory(
            self.paths,
            run_id="run_publish",
            month_key="2024-01",
        )

        (stage / "accepted").mkdir()
        (stage / "rejected").mkdir()

        (
            stage / "accepted" / "part-00000.parquet"
        ).write_bytes(b"accepted-test-data")

        (
            stage / "rejected" / "part-00000.parquet"
        ).write_bytes(b"rejected-test-data")

        target = build_version_directory(
            self.paths,
            month_key="2024-01",
            pipeline_version="1.0.0",
            schema_fingerprint="a" * 64,
            source_sha256="b" * 64,
        )

        published = publish_staging_directory(
            self.paths,
            staging_path=stage,
            final_path=target,
        )

        self.assertEqual(target, published)
        self.assertFalse(stage.exists())
        self.assertTrue(target.is_dir())
        self.assertTrue(output_pair_is_valid(target))

    def test_existing_immutable_output_is_never_overwritten(self):
        self.paths.ensure_directories()

        target = build_version_directory(
            self.paths,
            month_key="2024-01",
            pipeline_version="1.0.0",
            schema_fingerprint="a" * 64,
            source_sha256="b" * 64,
        )

        target.mkdir(parents=True)
        marker = target / "existing.marker"
        marker.write_text("original", encoding="utf-8")

        stage = create_staging_directory(
            self.paths,
            run_id="run_collision",
            month_key="2024-01",
        )

        (stage / "new.marker").write_text(
            "new",
            encoding="utf-8",
        )

        with self.assertRaises(FileExistsError):
            publish_staging_directory(
                self.paths,
                staging_path=stage,
                final_path=target,
            )

        self.assertEqual(
            "original",
            marker.read_text(encoding="utf-8"),
        )

        self.assertTrue(stage.is_dir())

    def test_invalid_output_pair_is_not_reusable(self):
        self.paths.ensure_directories()

        version = self.paths.partitions_dir / "test"

        version.mkdir(parents=True)
        (version / "accepted").mkdir()
        (version / "rejected").mkdir()

        self.assertFalse(
            output_pair_is_valid(version)
        )

    def test_valid_output_pair_requires_both_parquet_directories(self):
        self.paths.ensure_directories()

        version = self.paths.partitions_dir / "test"

        accepted = version / "accepted"
        rejected = version / "rejected"

        accepted.mkdir(parents=True)
        rejected.mkdir(parents=True)

        (accepted / "part-00000.parquet").write_bytes(b"test")
        (rejected / "part-00000.parquet").write_bytes(b"test")

        self.assertTrue(
            output_pair_is_valid(version)
        )


if __name__ == "__main__":
    unittest.main()