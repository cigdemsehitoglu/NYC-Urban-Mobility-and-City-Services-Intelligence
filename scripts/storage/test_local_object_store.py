from __future__ import annotations

import hashlib
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from contracts import StoragePreconditionFailed
from local_object_store import LocalDirectoryObjectStore


class LocalDirectoryObjectStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="nyc_storage_contract_")
        self.root = Path(self.temp.name)
        self.store = LocalDirectoryObjectStore(self.root / "objects")

    def tearDown(self) -> None:
        self.temp.cleanup()

    def test_write_and_read_bytes_preserves_checksum(self) -> None:
        payload = b"nyc-tlc-storage-contract"
        info = self.store.write_bytes("bronze/2024-01.parquet", payload, if_absent=True)
        self.assertEqual(self.store.read_bytes(info.key), payload)
        self.assertEqual(info.sha256, hashlib.sha256(payload).hexdigest())
        self.assertEqual(info.size_bytes, len(payload))

    def test_create_only_write_rejects_existing_object(self) -> None:
        self.store.write_bytes("metadata/manifest.json", b"{}", if_absent=True)
        with self.assertRaises(StoragePreconditionFailed):
            self.store.write_bytes("metadata/manifest.json", b'{"changed":true}', if_absent=True)

    def test_generation_matched_update_succeeds(self) -> None:
        original = self.store.write_bytes("metadata/manifest.json", b'{"v":1}', if_absent=True)
        updated = self.store.write_bytes(
            "metadata/manifest.json", b'{"v":2}', if_generation_match=original.generation
        )
        self.assertNotEqual(original.generation, updated.generation)
        self.assertEqual(self.store.read_bytes("metadata/manifest.json"), b'{"v":2}')

    def test_stale_generation_update_is_rejected(self) -> None:
        original = self.store.write_bytes("metadata/manifest.json", b'{"v":1}', if_absent=True)
        self.store.write_bytes("metadata/manifest.json", b'{"v":2}', if_generation_match=original.generation)
        with self.assertRaises(StoragePreconditionFailed):
            self.store.write_bytes(
                "metadata/manifest.json", b'{"v":3}', if_generation_match=original.generation
            )

    def test_file_upload_and_download_verify_sha256(self) -> None:
        source = self.root / "accepted.parquet"
        source.write_bytes(b"accepted-parquet-fixture")
        info = self.store.upload_file("silver/2024-01/accepted.parquet", source, if_absent=True)
        destination = self.root / "downloaded" / "accepted.parquet"
        downloaded = self.store.download_file(info.key, destination, expected_sha256=info.sha256)
        self.assertEqual(source.read_bytes(), destination.read_bytes())
        self.assertEqual(info.sha256, downloaded.sha256)

    def test_download_rejects_wrong_expected_checksum_without_replacing_destination(self) -> None:
        self.store.write_bytes("bronze/source.parquet", b"content", if_absent=True)
        destination = self.root / "existing.parquet"
        destination.write_bytes(b"keep-existing-content")
        with self.assertRaises(ValueError):
            self.store.download_file("bronze/source.parquet", destination, expected_sha256="0" * 64)
        self.assertEqual(destination.read_bytes(), b"keep-existing-content")

    def test_list_returns_only_matching_prefix(self) -> None:
        self.store.write_bytes("bronze/2024-01.parquet", b"jan", if_absent=True)
        self.store.write_bytes("bronze/2024-02.parquet", b"feb", if_absent=True)
        self.store.write_bytes("silver/manifest.json", b"{}", if_absent=True)
        found = self.store.list("bronze/")
        self.assertEqual([item.key for item in found], ["bronze/2024-01.parquet", "bronze/2024-02.parquet"])

    def test_path_traversal_and_reserved_segments_are_rejected(self) -> None:
        for key in ("../outside.txt", "/absolute/path.txt", "a/../outside.txt", "a//b", "a/./b", "a/.object-metadata/b"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.store.write_bytes(key, b"no")

    def test_read_bytes_detects_corrupted_blob(self) -> None:
        info = self.store.write_bytes("bronze/source.parquet", b"trusted-content", if_absent=True)
        record = self.store._load_record(info.key)
        blob_path = self.store._blob_path(record["blob_id"])
        blob_path.write_bytes(b"tampered-content")
        with self.assertRaises(ValueError):
            self.store.read_bytes(info.key)

    def test_failed_pointer_publication_preserves_previous_generation(self) -> None:
        original = self.store.write_bytes("metadata/manifest.json", b'{"version":1}', if_absent=True)
        with patch.object(self.store, "_write_record_atomic", side_effect=OSError("injected pointer failure")):
            with self.assertRaises(OSError):
                self.store.write_bytes(
                    "metadata/manifest.json", b'{"version":2}', if_generation_match=original.generation
                )
        current = self.store.stat("metadata/manifest.json")
        self.assertEqual(current.generation, original.generation)
        self.assertEqual(self.store.read_bytes("metadata/manifest.json"), b'{"version":1}')

    def test_conditional_create_is_serialized_across_store_instances(self) -> None:
        other_store = LocalDirectoryObjectStore(self.root / "objects")
        barrier = threading.Barrier(2)

        def attempt(store: LocalDirectoryObjectStore, payload: bytes) -> str:
            barrier.wait(timeout=5)
            try:
                store.write_bytes("metadata/shared.json", payload, if_absent=True)
                return "created"
            except StoragePreconditionFailed:
                return "rejected"

        with ThreadPoolExecutor(max_workers=2) as executor:
            outcomes = list(executor.map(
                lambda args: attempt(*args),
                [(self.store, b"one"), (other_store, b"two")],
            ))
        self.assertCountEqual(outcomes, ["created", "rejected"])
        self.assertIn(self.store.read_bytes("metadata/shared.json"), (b"one", b"two"))

    def test_conflicting_preconditions_are_rejected(self) -> None:
        with self.assertRaises(ValueError):
            self.store.write_bytes(
                "metadata/manifest.json", b"{}", if_absent=True, if_generation_match="generation"
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)