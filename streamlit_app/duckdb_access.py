from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

from streamlit_app.config import safe_project_path


def parquet_inventory(relative_dir: str) -> pd.DataFrame:
    """Return a lightweight file inventory; does not scan Parquet row groups."""
    directory = safe_project_path(relative_dir)
    if not directory.is_dir():
        return pd.DataFrame(columns=["file", "size_mb", "modified"])
    records = []
    for path in sorted(directory.glob("*.parquet")):
        stat = path.stat()
        records.append(
            {
                "file": path.name,
                "size_mb": round(stat.st_size / (1024 * 1024), 2),
                "modified": pd.Timestamp(stat.st_mtime, unit="s"),
            }
        )
    return pd.DataFrame(records)


@st.cache_data(show_spinner=False, ttl=300)
def parquet_schema(relative_glob: str, modified_ns: int | None = None) -> pd.DataFrame:
    """Read the Parquet schema through DuckDB without loading the dataset."""
    del modified_ns
    import duckdb

    source = str(safe_project_path(relative_glob))
    with duckdb.connect(database=":memory:") as connection:
        return connection.execute(
            "DESCRIBE SELECT * FROM read_parquet(?)",
            [source],
        ).fetchdf()


@st.cache_data(show_spinner=False, ttl=300)
def parquet_preview(relative_glob: str, limit: int = 25, modified_ns: int | None = None) -> pd.DataFrame:
    """Read a bounded sample through DuckDB; never collect the full Parquet data."""
    del modified_ns
    import duckdb

    source = str(safe_project_path(relative_glob))
    bounded_limit = max(1, min(int(limit), 100))
    with duckdb.connect(database=":memory:") as connection:
        return connection.execute(
            f"SELECT * FROM read_parquet(?) LIMIT {bounded_limit}",
            [source],
        ).fetchdf()
