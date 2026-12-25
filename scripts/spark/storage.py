"""Filesystem storage primitives for the Spark incremental pipeline."""

from __future__ import annotations

import json
import os
import re
import shutil
import socket
import uuid

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


MONTH_PATTERN = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
SAFE_VERSION_PATTERN = re.compile(r"^[A-Za-z0-9._-]+$")
SHA256_PATTERN = re.compile(r"^[0-9a-f]{64}$")


class StorageError(RuntimeError):
    """Base exception for Spark storage failures."""


class ManifestError(StorageError):
    """Raised when a manifest is invalid or incompatible."""


class ConcurrentRunError(StorageError):
    """Raised when another pipeline process owns the run lock."""


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _is_within(path: Path, parent: Path) -> bool:
    try:
        path.relative_to(parent)
        return True
    except ValueError:
        return False


@dataclass(frozen=True)
class StoragePaths:
    """Resolved paths for one isolated Spark pipeline output."""

    project_root: Path
    output_dir: Path
    partitions_dir: Path
    staging_dir: Path
    runs_dir: Path
    manifest_path: Path
    run_log_path: Path
    lock_path: Path

    @classmethod
    def from_config(cls, config: Any) -> "StoragePaths":
        root = Path(config.project_root).resolve()
        output = Path(config.output_dir).resolve()

        if not _is_within(output, root) or output == root:
            raise ValueError(
                "Spark output directory must be a child of project_root."
            )

        return cls(
            project_root=root,
            output_dir=output,
            partitions_dir=output / "partitions",
            staging_dir=output / "_staging",
            runs_dir=output / "runs",
            manifest_path=output / "manifest.json",
            run_log_path=output / "runs" / "run_log.jsonl",
            lock_path=output / ".pipeline.lock",
        )

    def ensure_directories(self) -> None:
        """Create only the Spark output directory structure."""

        for path in (
            self.output_dir,
            self.partitions_dir,
            self.staging_dir,
            self.runs_dir,
        ):
            path.mkdir(parents=True, exist_ok=True)

    def relative_path(self, path: str | Path) -> str:
        """Return a project-relative, portable POSIX path."""

        resolved = Path(path).resolve()

        try:
            return resolved.relative_to(
                self.project_root
            ).as_posix()
        except ValueError as exc:
            raise ValueError(
                f"Path escapes project root: {resolved}"
            ) from exc

    def resolve_project_path(self, value: str) -> Path:
        """Resolve a manifest path and enforce the project boundary."""

        path = Path(value)

        if not path.is_absolute():
            path = self.project_root / path

        resolved = path.resolve()

        if not _is_within(resolved, self.project_root):
            raise ValueError(
                f"Manifest path escapes project root: {resolved}"
            )

        return resolved


def load_manifest(
    path: str | Path,
    *,
    pipeline_name: str,
) -> dict[str, Any]:
    """Load a manifest or return a new empty manifest."""

    manifest_path = Path(path)

    if not manifest_path.is_file():
        now = utc_now()

        return {
            "pipeline": pipeline_name,
            "pipeline_version": None,
            "created_at_utc": now,
            "updated_at_utc": now,
            "files": {},
        }

    try:
        with manifest_path.open(
            "r",
            encoding="utf-8",
        ) as stream:
            manifest = json.load(stream)

    except (OSError, json.JSONDecodeError) as exc:
        raise ManifestError(
            f"Unable to read manifest: {manifest_path}: {exc}"
        ) from exc

    if not isinstance(manifest, dict):
        raise ManifestError("Manifest root must be a JSON object.")

    if manifest.get("pipeline") != pipeline_name:
        raise ManifestError(
            "Manifest belongs to a different pipeline."
        )

    if not isinstance(manifest.get("files"), dict):
        raise ManifestError(
            "Manifest structure is invalid: 'files' must be an object."
        )

    return manifest


def save_manifest_atomic(
    path: str | Path,
    manifest: dict[str, Any],
    *,
    pipeline_version: str,
) -> None:
    """
    Persist a manifest through a same-directory temporary file.

    The previous manifest remains intact if serialization or writing fails.
    """

    manifest_path = Path(path)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)

    payload = dict(manifest)
    payload["pipeline_version"] = pipeline_version
    payload["updated_at_utc"] = utc_now()

    temporary_path = manifest_path.with_name(
        f".{manifest_path.name}.{uuid.uuid4().hex}.tmp"
    )

    try:
        with temporary_path.open(
            "x",
            encoding="utf-8",
            newline="\n",
        ) as stream:
            json.dump(
                payload,
                stream,
                indent=2,
                ensure_ascii=False,
            )
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())

        os.replace(
            temporary_path,
            manifest_path,
        )

    finally:
        temporary_path.unlink(missing_ok=True)


def append_run_event(
    path: str | Path,
    event: str,
    run_id: str,
    **details: Any,
) -> None:
    """Append one durable JSONL event."""

    log_path = Path(path)
    log_path.parent.mkdir(parents=True, exist_ok=True)

    payload = {
        "timestamp_utc": utc_now(),
        "run_id": run_id,
        "event": event,
        **details,
    }

    with log_path.open(
        "a",
        encoding="utf-8",
    ) as stream:
        stream.write(
            json.dumps(
                payload,
                ensure_ascii=False,
            ) + "\n"
        )
        stream.flush()
        os.fsync(stream.fileno())


class RunLock:
    """
    Exclusive cross-process lock for a single pipeline output directory.

    Existing lock files are never removed automatically. Stale-lock
    recovery must be an explicit operator action.
    """

    def __init__(
        self,
        lock_path: str | Path,
        *,
        run_id: str,
    ):
        self.path = Path(lock_path)
        self.run_id = run_id
        self.token = uuid.uuid4().hex
        self.acquired = False

    def __enter__(self) -> "RunLock":
        self.path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        payload = {
            "token": self.token,
            "run_id": self.run_id,
            "pid": os.getpid(),
            "hostname": socket.gethostname(),
            "started_at_utc": utc_now(),
        }

        encoded = (
            json.dumps(payload, ensure_ascii=False) + "\n"
        ).encode("utf-8")

        try:
            descriptor = os.open(
                self.path,
                os.O_CREAT | os.O_EXCL | os.O_WRONLY,
                0o600,
            )

        except FileExistsError as exc:
            try:
                details = self.path.read_text(
                    encoding="utf-8"
                ).strip()
            except OSError:
                details = "<lock details unavailable>"

            raise ConcurrentRunError(
                f"Another pipeline run owns {self.path}. "
                f"Lock details: {details}"
            ) from exc

        try:
            os.write(descriptor, encoded)
            os.fsync(descriptor)
            self.acquired = True

        except Exception:
            os.close(descriptor)
            self.path.unlink(missing_ok=True)
            raise

        os.close(descriptor)

        return self

    def __exit__(self, exc_type, exc_value, traceback) -> bool:
        if not self.acquired:
            return False

        try:
            if not self.path.is_file():
                raise StorageError(
                    "Run lock disappeared before release."
                )

            current = json.loads(
                self.path.read_text(encoding="utf-8")
            )

            if current.get("token") != self.token:
                raise StorageError(
                    "Run lock ownership changed unexpectedly."
                )

            self.path.unlink()

        finally:
            self.acquired = False

        return False


def _validate_run_id(run_id: str) -> None:
    if (
        not isinstance(run_id, str)
        or not run_id
        or not SAFE_VERSION_PATTERN.fullmatch(run_id)
    ):
        raise ValueError(
            f"Invalid run_id: {run_id!r}"
        )


def _validate_month(month_key: str) -> None:
    if not MONTH_PATTERN.fullmatch(month_key):
        raise ValueError(
            f"Invalid month key: {month_key!r}"
        )


def create_staging_directory(
    paths: StoragePaths,
    *,
    run_id: str,
    month_key: str,
) -> Path:
    """Create a new isolated staging directory."""

    _validate_run_id(run_id)
    _validate_month(month_key)

    run_dir = paths.staging_dir / run_id
    stage_dir = run_dir / month_key

    if not _is_within(
        stage_dir.resolve(),
        paths.staging_dir.resolve(),
    ):
        raise ValueError(
            "Staging directory escapes the configured staging root."
        )

    run_dir.mkdir(parents=True, exist_ok=True)

    stage_dir.mkdir(
        parents=False,
        exist_ok=False,
    )

    return stage_dir


def build_version_directory(
    paths: StoragePaths,
    *,
    month_key: str,
    pipeline_version: str,
    schema_fingerprint: str,
    source_sha256: str,
) -> Path:
    """Build an immutable monthly output version path."""

    _validate_month(month_key)

    if not SAFE_VERSION_PATTERN.fullmatch(pipeline_version):
        raise ValueError("Invalid pipeline version.")

    if not SHA256_PATTERN.fullmatch(schema_fingerprint):
        raise ValueError("Invalid schema SHA-256 fingerprint.")

    if not SHA256_PATTERN.fullmatch(source_sha256):
        raise ValueError("Invalid source SHA-256 fingerprint.")

    result = (
        paths.partitions_dir
        / month_key
        / pipeline_version
        / schema_fingerprint[:12]
        / source_sha256[:16]
    )

    resolved = result.resolve()

    if not _is_within(
        resolved,
        paths.partitions_dir.resolve(),
    ):
        raise ValueError(
            "Version directory escapes the partitions directory."
        )

    return resolved


def publish_staging_directory(
    paths: StoragePaths,
    *,
    staging_path: str | Path,
    final_path: str | Path,
) -> Path:
    """
    Atomically publish a staging directory.

    Staging and final paths must be on the same filesystem.
    Existing immutable versions are never overwritten.
    """

    source = Path(staging_path).resolve()
    target = Path(final_path).resolve()

    if not source.is_dir():
        raise FileNotFoundError(
            f"Staging directory not found: {source}"
        )

    if source == paths.staging_dir.resolve() or not _is_within(
        source,
        paths.staging_dir.resolve(),
    ):
        raise ValueError(
            "Publication source must be inside the Spark staging directory."
        )

    if not _is_within(
        target,
        paths.partitions_dir.resolve(),
    ):
        raise ValueError(
            "Publication target must be inside the partitions directory."
        )

    if target.exists():
        raise FileExistsError(
            f"Immutable version already exists: {target}"
        )

    target.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    source_device = os.stat(source).st_dev
    target_device = os.stat(target.parent).st_dev

    if source_device != target_device:
        raise StorageError(
            "Staging and publication paths must share the same filesystem."
        )

    # Destination must not exist. os.rename on Windows refuses
    # to replace an existing destination directory.
    os.rename(source, target)

    return target


def cleanup_staging_directory(
    paths: StoragePaths,
    staging_path: str | Path,
) -> bool:
    """Remove one staging directory without touching published outputs."""

    target = Path(staging_path).resolve()
    staging_root = paths.staging_dir.resolve()

    if target == staging_root or not _is_within(
        target,
        staging_root,
    ):
        raise ValueError(
            "Cleanup target must be a child of the staging directory."
        )

    if not target.exists():
        return False

    if target.is_dir():
        shutil.rmtree(target)
    else:
        target.unlink()

    return True


def cleanup_run_staging(
    paths: StoragePaths,
    run_id: str,
) -> bool:
    """Remove a single run's staging subtree."""

    _validate_run_id(run_id)

    return cleanup_staging_directory(
        paths,
        paths.staging_dir / run_id,
    )


def output_pair_is_valid(
    version_directory: str | Path,
) -> bool:
    """
    Return True only when accepted and rejected directories each
    contain at least one Parquet file.
    """

    root = Path(version_directory)

    accepted = root / "accepted"
    rejected = root / "rejected"

    if not accepted.is_dir() or not rejected.is_dir():
        return False

    accepted_files = list(accepted.rglob("*.parquet"))
    rejected_files = list(rejected.rglob("*.parquet"))

    return bool(accepted_files and rejected_files)