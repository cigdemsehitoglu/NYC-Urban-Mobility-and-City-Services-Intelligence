from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

from streamlit_app.config import latest_export_dir, safe_project_path


@st.cache_data(show_spinner=False, ttl=300)
def load_csv(relative_path: str, modified_ns: int | None = None) -> pd.DataFrame:
    """Load a project-relative CSV; cache is refreshed by file modification time."""
    del modified_ns
    path = safe_project_path(relative_path)
    if not path.is_file():
        return pd.DataFrame()
    return pd.read_csv(path, low_memory=False)


@st.cache_data(show_spinner=False, ttl=300)
def load_json(relative_path: str, modified_ns: int | None = None) -> Any:
    del modified_ns
    path = safe_project_path(relative_path)
    if not path.is_file():
        return None
    with path.open("r", encoding="utf-8-sig") as handle:
        return json.load(handle)


@st.cache_data(show_spinner=False, ttl=300)
def load_text(relative_path: str, modified_ns: int | None = None) -> str:
    del modified_ns
    path = safe_project_path(relative_path)
    if not path.is_file():
        return ""
    return path.read_text(encoding="utf-8-sig", errors="replace")


def file_mtime_ns(relative_path: str | Path) -> int | None:
    path = safe_project_path(relative_path)
    return path.stat().st_mtime_ns if path.is_file() else None


def load_export_csv(filename: str, platform: str = "Metabase") -> pd.DataFrame:
    export_dir = latest_export_dir(platform)
    if export_dir is None:
        return pd.DataFrame()
    path = export_dir / filename
    if not path.is_file():
        return pd.DataFrame()
    relative = path.relative_to(safe_project_path("."))
    return load_csv(relative.as_posix(), path.stat().st_mtime_ns)


def locate_export_file(filename: str, platform: str = "Metabase") -> Path | None:
    export_dir = latest_export_dir(platform)
    if export_dir is None:
        return None
    path = export_dir / filename
    return path if path.is_file() else None


def locate_file(relative_path: str) -> Path | None:
    path = safe_project_path(relative_path)
    return path if path.is_file() else None


def first_existing(relative_paths: list[str]) -> str | None:
    for value in relative_paths:
        if safe_project_path(value).is_file():
            return value
    return None


def detect_column(frame: pd.DataFrame, candidates: list[str]) -> str | None:
    if frame.empty:
        return None
    normalized = {str(col).strip().lower().replace(" ", "_"): str(col) for col in frame.columns}
    for candidate in candidates:
        key = candidate.strip().lower().replace(" ", "_")
        if key in normalized:
            return normalized[key]
    return None


def to_numeric(frame: pd.DataFrame, column: str | None) -> pd.Series | None:
    if frame.empty or column is None:
        return None
    return pd.to_numeric(frame[column], errors="coerce")


def format_count(value: Any) -> str:
    try:
        return f"{int(float(value)):,}"
    except (TypeError, ValueError):
        return "—"


def format_number(value: Any, digits: int = 2) -> str:
    try:
        return f"{float(value):,.{digits}f}"
    except (TypeError, ValueError):
        return "—"
