from __future__ import annotations

import streamlit as st

from streamlit_app.charts import negative_fares
from streamlit_app.config import ADVANCED_R_RUN, OUT_OF_YEAR_EXCEPTIONS, NEGATIVE_FARE_TRIPS, PROJECT_ROOT
from streamlit_app.data_access import load_csv, load_export_csv, load_json
from streamlit_app.ui import empty_state, interpretation, page_header, source_caption


def render() -> None:
    page_header(
        "QUALITY ENGINEERING · RECONCILIATION",
        "Data Quality & Observability",
        "Separate source anomalies, processing exceptions, model validation, and unresolved reconciliation questions.",
    )
    advanced = ADVANCED_R_RUN.as_posix()
    negative = load_csv(f"{advanced}/negative_fare_monthly.csv")
    mapping = load_csv(f"{advanced}/zone_reference_mapping_coverage.csv")
    payment = load_csv(f"{advanced}/payment_code_concentration.csv")
    selected = st.selectbox("Visualization export package", ["Metabase", "Tableau", "Looker Studio"], index=0)
    input_quality = None
    quality_file = None
    from streamlit_app.data_access import locate_export_file
    quality_file = locate_export_file("input_quality.json", selected)
    if quality_file:
        input_quality = load_json(quality_file.relative_to(PROJECT_ROOT).as_posix(), quality_file.stat().st_mtime_ns)

    a, b, c = st.columns(3)
    a.metric("Negative-fare source rows", f"{NEGATIVE_FARE_TRIPS:,}")
    b.metric("Out-of-year Silver exceptions", f"{OUT_OF_YEAR_EXCEPTIONS:,}")
    c.metric("Known pickup IDs mapped", "263 / 263")

    st.subheader("Negative-fare source anomaly by month")
    if not negative.empty:
        st.plotly_chart(negative_fares(negative), width="stretch")
        st.dataframe(negative, width="stretch", hide_index=True)
        source_caption(f"{advanced}/negative_fare_monthly.csv", "20261223T180224389Z")
        interpretation(
            "Important: retained source anomaly",
            "The 730,965 negative-fare rows are retained in the annual Gold analysis snapshot. Their presence is not automatically interpreted as an invalid trip count. The chart counts source rows, not unique incidents or monetary losses.",
        )
    else:
        empty_state("Monthly negative-fare evidence is not available.")

    st.divider()
    st.subheader("Reference mapping coverage")
    if not mapping.empty:
        st.dataframe(mapping, width="stretch", hide_index=True)
        source_caption(f"{advanced}/zone_reference_mapping_coverage.csv", "20261223T180224389Z")
    else:
        empty_state("Pickup-location reference mapping evidence is unavailable.")

    if not payment.empty:
        st.subheader("Payment code diagnostic")
        st.dataframe(payment, width="stretch", hide_index=True)
        st.warning("Raw payment code 0 has a 9.94% share in the annual report. Do not assign a semantic label until the authoritative source dictionary is checked.")

    st.divider()
    st.subheader("Export input-quality evidence")
    if isinstance(input_quality, dict):
        st.json(input_quality, expanded=False)
        st.caption(f"Package: {selected} · {quality_file.parent.name}")
    elif quality_file:
        st.info("The selected input-quality file exists but has an unexpected JSON structure.")
    else:
        empty_state("No input_quality.json was found in the selected export package.")

    st.subheader("Reconciliation: Annual Silver versus annual Gold analysis")
    st.markdown(
        """
        | Measure | Rows |
        |---|---:|
        | Annual Silver accepted | 41,155,980 |
        | Annual Gold analysis population | 41,155,924 |
        | Out-of-year exception Parquet | 56 |

        The supplied R analysis report states that the 56 out-of-year accepted Silver rows remain in a separate exception Parquet and are excluded from annual 2024 Gold analysis. The app shows this as a documented scope reconciliation; a release-grade quality panel should additionally link the exception manifest and file-level validation evidence.
        """
    )

    st.info("Q2 Snowflake's 17 negative AVG_FARE zone-day aggregates and annual R's 730,965 negative-fare source rows are different grains and populations. They must remain separate quality findings.")
