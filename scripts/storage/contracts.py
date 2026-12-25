from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


@dataclass(frozen=True)
class ObjectInfo:
    """Provider-neutral metadata for one immutable or versioned object."""

    key: str
    size_bytes: int
    sha256: str
    generation: str


class StoragePreconditionFailed(RuntimeError):
    """Raised when a conditional object write does not match its precondition."""


class ObjectStore(Protocol):
    """Minimal contract required by the TLC ETL storage integration.

    Implementations must provide atomic visibility for an individual object and
    enforce create-only or generation-matched writes when requested. Multi-object
    partition publication is handled separately with a commit marker.
    """

    def stat(self, key: str) -> ObjectInfo | None: ...

    def read_bytes(self, key: str) -> bytes: ...

    def write_bytes(
        self,
        key: str,
        data: bytes,
        *,
        if_absent: bool = False,
        if_generation_match: str | None = None,
    ) -> ObjectInfo: ...

    def upload_file(
        self,
        key: str,
        source: Path,
        *,
        if_absent: bool = False,
        if_generation_match: str | None = None,
    ) -> ObjectInfo: ...

    def download_file(
        self,
        key: str,
        destination: Path,
        *,
        expected_sha256: str | None = None,
    ) -> ObjectInfo: ...

    def list(self, prefix: str = "") -> list[ObjectInfo]: ...