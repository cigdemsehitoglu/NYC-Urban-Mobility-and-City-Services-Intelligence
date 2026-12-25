from __future__ import annotations

import errno
import hashlib
import json
import os
import shutil
import tempfile
import threading
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from contracts import ObjectInfo, StoragePreconditionFailed


class LocalDirectoryObjectStore:
    """Filesystem-backed test adapter for the ObjectStore contract.

    Object bytes are stored as immutable blobs. A single atomically replaced
    metadata pointer publishes the blob, its checksum, size, and generation
    together. A cross-process file lock protects conditional writes. This is
    a deterministic local test adapter, not a production cloud backend.
    """

    METADATA_DIRECTORY = ".object-metadata"

    def __init__(self, root: Path) -> None:
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.metadata_root = self.root / self.METADATA_DIRECTORY
        self.index_root = self.metadata_root / "index"
        self.blob_root = self.metadata_root / "blobs"
        self.index_root.mkdir(parents=True, exist_ok=True)
        self.blob_root.mkdir(parents=True, exist_ok=True)
        self._lock_path = self.metadata_root / "write.lock"
        self._thread_lock = threading.RLock()

    def _safe_parts(self, key: str) -> tuple[str, ...]:
        if not isinstance(key, str) or not key:
            raise ValueError("Object key must be a non-empty string.")
        if "\\" in key or "\x00" in key or key.startswith("/"):
            raise ValueError("Object keys must be safe relative POSIX paths.")
        parts = key.split("/")
        if any(part in {"", ".", ".."} for part in parts):
            raise ValueError(f"Unsafe object key: {key!r}")
        if self.METADATA_DIRECTORY in parts:
            raise ValueError("Object key uses a reserved metadata path segment.")
        return tuple(parts)

    def _index_path(self, key: str) -> Path:
        self._safe_parts(key)
        digest = hashlib.sha256(key.encode("utf-8")).hexdigest()
        return self.index_root / f"{digest}.json"

    def _blob_path(self, blob_id: str) -> Path:
        if len(blob_id) != 32 or any(ch not in "0123456789abcdef" for ch in blob_id):
            raise RuntimeError("Object metadata contains an invalid blob identifier.")
        return self.blob_root / f"{blob_id}.blob"

    @contextmanager
    def _exclusive_write_lock(self) -> Iterator[None]:
        """Serialize conditional writes across threads, instances, and processes."""
        with self._thread_lock:
            with self._lock_path.open("a+b") as lock_stream:
                if os.name == "nt":
                    import msvcrt

                    lock_stream.seek(0, os.SEEK_END)
                    if lock_stream.tell() == 0:
                        lock_stream.write(b"0")
                        lock_stream.flush()
                    acquired = False
                    while not acquired:
                        lock_stream.seek(0)
                        try:
                            msvcrt.locking(lock_stream.fileno(), msvcrt.LK_NBLCK, 1)
                            acquired = True
                        except OSError as exc:
                            if exc.errno not in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
                                raise
                            time.sleep(0.05)
                    try:
                        yield
                    finally:
                        lock_stream.seek(0)
                        msvcrt.locking(lock_stream.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(lock_stream.fileno(), fcntl.LOCK_EX)
                    try:
                        yield
                    finally:
                        fcntl.flock(lock_stream.fileno(), fcntl.LOCK_UN)

    @staticmethod
    def _hash_file(path: Path) -> tuple[int, str]:
        digest = hashlib.sha256()
        size = 0
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                size += len(chunk)
                digest.update(chunk)
        return size, digest.hexdigest()

    def _load_record(self, key: str) -> dict | None:
        index_path = self._index_path(key)
        if not index_path.is_file():
            return None
        try:
            record = json.loads(index_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise RuntimeError(f"Object metadata is unreadable for {key!r}.") from exc
        if not isinstance(record, dict) or record.get("key") != key:
            raise RuntimeError(f"Object metadata key mismatch for {key!r}.")
        if not isinstance(record.get("size_bytes"), int) or record["size_bytes"] < 0:
            raise RuntimeError(f"Object metadata size is invalid for {key!r}.")
        digest = record.get("sha256")
        if not isinstance(digest, str) or len(digest) != 64 or any(ch not in "0123456789abcdef" for ch in digest):
            raise RuntimeError(f"Object metadata checksum is invalid for {key!r}.")
        if not isinstance(record.get("generation"), str) or not record["generation"]:
            raise RuntimeError(f"Object metadata generation is invalid for {key!r}.")
        blob_path = self._blob_path(str(record.get("blob_id", "")))
        if not blob_path.is_file():
            raise RuntimeError(f"Object blob is missing for {key!r}.")
        return record

    @staticmethod
    def _to_info(record: dict) -> ObjectInfo:
        return ObjectInfo(
            key=str(record["key"]),
            size_bytes=int(record["size_bytes"]),
            sha256=str(record["sha256"]),
            generation=str(record["generation"]),
        )

    def stat(self, key: str) -> ObjectInfo | None:
        record = self._load_record(key)
        return None if record is None else self._to_info(record)

    def read_bytes(self, key: str) -> bytes:
        record = self._load_record(key)
        if record is None:
            raise FileNotFoundError(key)
        payload = self._blob_path(record["blob_id"]).read_bytes()
        digest = hashlib.sha256(payload).hexdigest()
        if len(payload) != record["size_bytes"] or digest != record["sha256"]:
            raise ValueError(f"Stored object content does not match metadata: {key}")
        return payload

    @staticmethod
    def _validate_preconditions(if_absent: bool, if_generation_match: str | None) -> None:
        if if_absent and if_generation_match is not None:
            raise ValueError("if_absent and if_generation_match are mutually exclusive.")

    def write_bytes(
        self,
        key: str,
        data: bytes,
        *,
        if_absent: bool = False,
        if_generation_match: str | None = None,
    ) -> ObjectInfo:
        if not isinstance(data, bytes):
            raise TypeError("data must be bytes")
        self._validate_preconditions(if_absent, if_generation_match)
        self._index_path(key)  # Validate before creating any temporary files.
        fd, temporary_name = tempfile.mkstemp(prefix=".blob-upload-", dir=self.blob_root)
        temporary_path = Path(temporary_name)
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            return self._publish_temp(
                key,
                temporary_path,
                if_absent=if_absent,
                if_generation_match=if_generation_match,
            )
        finally:
            temporary_path.unlink(missing_ok=True)

    def upload_file(
        self,
        key: str,
        source: Path,
        *,
        if_absent: bool = False,
        if_generation_match: str | None = None,
    ) -> ObjectInfo:
        self._validate_preconditions(if_absent, if_generation_match)
        self._index_path(key)
        source = Path(source)
        if not source.is_file():
            raise FileNotFoundError(source)
        fd, temporary_name = tempfile.mkstemp(prefix=".blob-upload-", dir=self.blob_root)
        temporary_path = Path(temporary_name)
        try:
            with source.open("rb") as input_stream, os.fdopen(fd, "wb") as output_stream:
                shutil.copyfileobj(input_stream, output_stream, length=1024 * 1024)
                output_stream.flush()
                os.fsync(output_stream.fileno())
            return self._publish_temp(
                key,
                temporary_path,
                if_absent=if_absent,
                if_generation_match=if_generation_match,
            )
        finally:
            temporary_path.unlink(missing_ok=True)

    def _write_record_atomic(self, key: str, record: dict) -> None:
        index_path = self._index_path(key)
        fd, temporary_name = tempfile.mkstemp(prefix=".index-upload-", dir=self.index_root)
        temporary_path = Path(temporary_name)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(record, stream, sort_keys=True)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary_path, index_path)
        finally:
            temporary_path.unlink(missing_ok=True)

    def _publish_temp(
        self,
        key: str,
        temporary_path: Path,
        *,
        if_absent: bool,
        if_generation_match: str | None,
    ) -> ObjectInfo:
        index_path = self._index_path(key)
        size, digest = self._hash_file(temporary_path)
        with self._exclusive_write_lock():
            current = self._load_record(key)
            if if_absent and current is not None:
                raise StoragePreconditionFailed(f"Object already exists: {key}")
            if if_generation_match is not None:
                if current is None or current["generation"] != if_generation_match:
                    actual = current["generation"] if current else None
                    raise StoragePreconditionFailed(
                        f"Generation precondition failed for {key}: expected "
                        f"{if_generation_match!r}, actual {actual!r}"
                    )

            blob_id = uuid.uuid4().hex
            blob_path = self._blob_path(blob_id)
            os.replace(temporary_path, blob_path)
            record = {
                "key": key,
                "size_bytes": size,
                "sha256": digest,
                "generation": uuid.uuid4().hex,
                "blob_id": blob_id,
            }
            try:
                # One atomic pointer replacement publishes content and metadata together.
                self._write_record_atomic(key, record)
            except Exception:
                blob_path.unlink(missing_ok=True)
                raise
            return self._to_info(record)

    def download_file(
        self,
        key: str,
        destination: Path,
        *,
        expected_sha256: str | None = None,
    ) -> ObjectInfo:
        record = self._load_record(key)
        if record is None:
            raise FileNotFoundError(key)
        info = self._to_info(record)
        if expected_sha256 is not None and info.sha256 != expected_sha256:
            raise ValueError(
                f"SHA-256 mismatch for {key}: expected {expected_sha256}, got {info.sha256}"
            )
        destination = Path(destination)
        destination.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary_name = tempfile.mkstemp(prefix=".download-tmp-", dir=destination.parent)
        temporary_path = Path(temporary_name)
        try:
            with self._blob_path(record["blob_id"]).open("rb") as source, os.fdopen(fd, "wb") as target:
                shutil.copyfileobj(source, target, length=1024 * 1024)
                target.flush()
                os.fsync(target.fileno())
            size, digest = self._hash_file(temporary_path)
            if size != info.size_bytes or digest != info.sha256:
                raise ValueError(f"Stored object metadata does not match content: {key}")
            os.replace(temporary_path, destination)
            return info
        finally:
            temporary_path.unlink(missing_ok=True)

    def list(self, prefix: str = "") -> list[ObjectInfo]:
        if prefix:
            normalized = prefix[:-1] if prefix.endswith("/") else prefix
            self._safe_parts(normalized)
        results: list[ObjectInfo] = []
        for index_path in self.index_root.glob("*.json"):
            try:
                record = json.loads(index_path.read_text(encoding="utf-8"))
                key = record.get("key")
            except (OSError, json.JSONDecodeError, AttributeError) as exc:
                raise RuntimeError(f"Object index entry is unreadable: {index_path.name}") from exc
            if isinstance(key, str) and key.startswith(prefix):
                loaded = self._load_record(key)
                if loaded is not None:
                    results.append(self._to_info(loaded))
        return sorted(results, key=lambda item: item.key)