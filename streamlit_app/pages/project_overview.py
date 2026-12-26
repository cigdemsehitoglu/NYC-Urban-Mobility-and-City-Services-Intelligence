from __future__ import annotations

import streamlit as st

from streamlit_app.config import (
    ANNUAL_DAILY_OBSERVATIONS,
    ANNUAL_HOURLY_CELLS,
    ANNUAL_TRIPS,
    GOLD_VALIDATION_PASSES,
    OUT_OF_YEAR_EXCEPTIONS,
    SILVER_ACCEPTED,
    SILVER_REJECTED,
)
from streamlit_app.data_access import load_text
from streamlit_app.ui import page_header, source_caption


def render() -> None:
    page_header(
        "PROJECT INTELLIGENCE · EXECUTIVE VIEW",
        "NYC Urban Mobility & City Services Intelligence",
        "A reproducible data engineering and urban analytics project built around public transportation, city-service, and environmental data.",
    )

    st.markdown(
        """
        <div class="nyc-note">
        <strong>Two analytical scopes are intentionally separated.</strong><br>
        Annual TLC 2024 supports the 12-month engineering and mobility analysis.
        Integrated Q2 2024 aligns TLC, NYC 311, and NOAA across 91 calendar days.
        Annual trip counts are not Q2 Gold row counts.
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.write("")

    a, b, c, d = st.columns(4)
    a.metric("Annual TLC trips", f"{ANNUAL_TRIPS:,}")
    b.metric("Daily observations", f"{ANNUAL_DAILY_OBSERVATIONS:,}")
    c.metric("Hourly date-hour cells", f"{ANNUAL_HOURLY_CELLS:,}")
    d.metric("Independent Gold checks", f"{GOLD_VALIDATION_PASSES}/{GOLD_VALIDATION_PASSES}")

    st.subheader("Annual TLC processing reconciliation")
    x, y, z = st.columns(3)
    x.metric("Silver accepted", f"{SILVER_ACCEPTED:,}")
    y.metric("Silver rejected", f"{SILVER_REJECTED:,}")
    z.metric("Out-of-year exceptions", f"{OUT_OF_YEAR_EXCEPTIONS:,}")
    st.caption(
        "The 56 accepted Silver rows outside the 2024 calendar-year analytical scope are kept in a separate exception Parquet and excluded from the 41,155,924-trip annual Gold analysis population."
    )

    left, right = st.columns([1.15, 1])
    with left:
        st.subheader("What the project demonstrates")
        st.markdown(
            """
            - Source acquisition, Bronze/Silver/Gold organization, incremental ETL, and recovery.
            - Parquet-based analytical processing with DuckDB and PyArrow.
            - Data-quality controls, reconciliation, dbt models, and test evidence.
            - R-based descriptive, statistical, diagnostic, and time-series analysis.
            - Snowflake as the primary implemented cloud warehouse and BigQuery as a limited comparative implementation.
            - Separate reporting work in Looker Studio and Tableau; Streamlit provides the explanatory research interface.
            """
        )
    with right:
        st.subheader("Evidence-first status")
        st.markdown(
            """
            | Workstream | Evidence status |
            |---|---|
            | Annual TLC ETL | Implemented and validated to documented scope |
            | Q2 Gold + dbt | Implemented and validated |
            | R analytics | Executed; result files available |
            | Snowflake | Historical implementation evidence available |
            | BigQuery | Historical Sandbox validation evidence available |
            | Airflow runtime | Pending; DAGs statically validated |
            | Docker / kind runtime | Pending; definitions and local checks exist |
            | Streamlit app | Implemented; public deployment URL is documented in the root README |
            | BI export packs | Looker Studio, Tableau and Metabase packages prepared; publication is assessed separately |
            """
        )

    st.subheader("Research highlights")
    p, q = st.columns(2)
    p.metric("Top 20 pickup IDs share", "62.35%")
    q.metric("Pickup ID rank stability", "0.9926–0.9978", help="Spearman correlations for 11 adjacent-month comparisons.")
    st.caption(
        "These are annual 2024 R Analytics snapshot results, not causal findings. "
        "Negative-fare source-row counts and handling are documented on the Data Quality page."
    )

    st.subheader("Project documentation")
    docs = [
        ("Application architecture", "docs/streamlit/README.md"),
        ("Question catalogue", "docs/streamlit/QUESTION_CATALOG.md"),
        ("Metric catalogue", "docs/streamlit/METRIC_CATALOG.md"),
        ("Implementation status", "docs/streamlit/IMPLEMENTATION_STATUS.md"),
        ("Detailed technical README", "README_DETAILED.md"),
    ]
    for label, path in docs:
        if load_text(path):
            st.markdown(f"- **{label}** — `{path}`")

    source_caption("reports/r_analytics/2024/20261223T175147064Z/analysis_summary.md")
