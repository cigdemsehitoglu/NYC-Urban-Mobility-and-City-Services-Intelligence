from __future__ import annotations

import streamlit as st

from streamlit_app.config import PROJECT_ROOT
from streamlit_app.data_access import load_json, locate_file
from streamlit_app.duckdb_access import parquet_inventory, parquet_preview, parquet_schema
from streamlit_app.ui import empty_state, page_header, source_caption


def render() -> None:
    page_header(
        "DATA PLATFORM · BRONZE / SILVER / GOLD",
        "Data Engineering & Pipeline",
        "Explain how annual TLC source files move through incremental processing and how the separate Q2 analytical products are modeled.",
    )
    st.subheader("Annual TLC 2024 — incremental processing snapshot")
    a, b, c = st.columns(3)
    a.metric("Input rows", "41,169,720")
    b.metric("Accepted rows", "41,155,980")
    c.metric("Rejected rows", "13,740")
    st.caption("Historical pipeline-monitoring snapshot. The Gold annual analysis population is 41,155,924 after keeping 56 out-of-year accepted rows in a separate exception Parquet.")

    report_path = "reports/monitoring/monitoring_20261220T172955Z_d36b48b2/pipeline_metrics.json"
    report = locate_file(report_path)

    if report:
        payload = load_json(
            report.relative_to(PROJECT_ROOT).as_posix(),
            report.stat().st_mtime_ns,
        )

        st.subheader("Historical pipeline monitoring snapshot")
        st.caption(
            "Historical evidence dated 20 December 2026. "
            "This is not a live monitoring feed."
        )

        if isinstance(payload, dict):
            record_totals = payload.get("record_totals", {})
            manifest = payload.get("manifest", {})
            parquet = payload.get("parquet", {})
            runs = payload.get("runs", {})

            if not isinstance(record_totals, dict):
                record_totals = {}
            if not isinstance(manifest, dict):
                manifest = {}
            if not isinstance(parquet, dict):
                parquet = {}
            if not isinstance(runs, dict):
                runs = {}

            metric_columns = st.columns(3)
            metric_columns[0].metric(
                "Input records",
                f"{int(record_totals.get('input', 0) or 0):,}",
            )
            metric_columns[1].metric(
                "Accepted records",
                f"{int(record_totals.get('accepted', 0) or 0):,}",
            )
            metric_columns[2].metric(
                "Rejected records",
                f"{int(record_totals.get('rejected', 0) or 0):,}",
            )

            monitoring_rows = [
                {
                    "Validation": "Monthly manifest entries",
                    "Checked": manifest.get("monthly_entries", 0),
                    "Passed": manifest.get("months_passed", 0),
                    "Failed": manifest.get("months_failed", 0),
                },
                {
                    "Validation": "Manifest validation flags",
                    "Checked": (
                        int(manifest.get("validation_flags_passed", 0) or 0)
                        + int(manifest.get("validation_flags_failed", 0) or 0)
                    ),
                    "Passed": manifest.get("validation_flags_passed", 0),
                    "Failed": manifest.get("validation_flags_failed", 0),
                },
                {
                    "Validation": "Parquet file checks",
                    "Checked": parquet.get("files_checked", 0),
                    "Passed": parquet.get("files_passed", 0),
                    "Failed": parquet.get("files_failed", 0),
                },
                {
                    "Validation": "Pipeline runs",
                    "Checked": runs.get("run_count", 0),
                    "Passed": runs.get("run_count", 0) - runs.get("failed_runs", 0),
                    "Failed": runs.get("failed_runs", 0),
                },
            ]

            st.dataframe(
                monitoring_rows,
                width="stretch",
                hide_index=True,
            )
            st.caption(
                "Unchanged-source skips are treated as successful incremental "
                "behavior, not as failed processing."
            )
        else:
            empty_state("The historical monitoring artifact is not a JSON object.")

        source_caption(report_path)
    else:
        empty_state(
            "The historical monitoring snapshot was not found at its documented path."
        )

    st.divider()
    st.subheader("Processing design")
    steps = [
        ("Bronze", "Preserve source-oriented monthly TLC Parquet files and ingestion metadata."),
        ("Silver", "DuckDB + PyArrow incremental processing; accepted and rejected outputs; manifest and run-log tracking."),
        ("Monitoring", "Input/accepted/rejected counts, unchanged-source skip tracking, Parquet integrity, and manifest validation."),
        ("Gold", "Separate Q2 2024 analytical products for TLC, 311, and NOAA; 7 files and 22,285 rows in the documented snapshot."),
        ("dbt", "7 sources → 7 staging → 4 intermediate → 3 marts; 14 models. BigQuery test-only validation on 2026-12-23 recorded 35/35 tests; platform-specific build evidence is reported separately."),
    ]
    for name, detail in steps:
        with st.expander(name, expanded=(name == "Silver")):
            st.write(detail)

    st.subheader("Q2 Gold inventory")
    gold = [
        {"Dataset": "dim_borough", "Rows": 6},
        {"Dataset": "dim_date", "Rows": 91},
        {"Dataset": "dim_zone", "Rows": 265},
        {"Dataset": "fact_311_daily_borough", "Rows": 545},
        {"Dataset": "fact_tlc_daily", "Rows": 91},
        {"Dataset": "fact_tlc_zone_daily", "Rows": 21_196},
        {"Dataset": "fact_weather_daily", "Rows": 91},
    ]
    st.dataframe(gold, width="stretch", hide_index=True)
    st.caption("Q2 Gold is a compact aggregate layer; it is not the annual 41M-row Silver or trip-level source population.")
