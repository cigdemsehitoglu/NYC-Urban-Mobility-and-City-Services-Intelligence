from __future__ import annotations

import pandas as pd
import streamlit as st

from streamlit_app.charts import negative_fares
from streamlit_app.config import ADVANCED_R_RUN, OUT_OF_YEAR_EXCEPTIONS, PROJECT_ROOT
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
    negative_total = None
    required_negative_columns = {"month_number", "negative_fare_trip_count"}

    if not negative.empty and required_negative_columns.issubset(negative.columns):
        month_numbers = pd.to_numeric(negative["month_number"], errors="coerce")
        counts = pd.to_numeric(negative["negative_fare_trip_count"], errors="coerce")

        valid_months = (
            len(negative) == 12
            and month_numbers.notna().all()
            and ((month_numbers % 1) == 0).all()
            and set(month_numbers.astype(int).tolist()) == set(range(1, 13))
        )

        valid_counts = (
            counts.notna().all()
            and (counts >= 0).all()
            and ((counts % 1) == 0).all()
        )

        if valid_months and valid_counts:
            negative_total = int(counts.sum())
    mapping = load_csv(f"{advanced}/zone_reference_mapping_coverage.csv")
    payment = load_csv(f"{advanced}/payment_code_concentration.csv")
    selected = st.selectbox("Visualization export package", ["Metabase", "Tableau", "Looker Studio"], index=0)
    input_quality = None
    quality_file = None
    from streamlit_app.data_access import locate_export_file
    quality_file = locate_export_file("input_quality.json", selected)
    if quality_file:
        input_quality = load_json(quality_file.relative_to(PROJECT_ROOT).as_posix(), quality_file.stat().st_mtime_ns)

    mapping_coverage = None
    mapping_status = "UNAVAILABLE"

    required_mapping_columns = {
        "reference_lookup_status",
        "known_zone_groups",
        "matched_zone_groups",
        "unmatched_zone_groups",
    }

    if (
        not mapping.empty
        and required_mapping_columns.issubset(mapping.columns)
        and len(mapping) == 1
    ):
        mapping_row = mapping.iloc[0]

        known = pd.to_numeric(
            mapping_row["known_zone_groups"], errors="coerce"
        )
        matched = pd.to_numeric(
            mapping_row["matched_zone_groups"], errors="coerce"
        )
        unmatched = pd.to_numeric(
            mapping_row["unmatched_zone_groups"], errors="coerce"
        )

        valid_values = all(
            pd.notna(value)
            and float(value).is_integer()
            and value >= 0
            for value in (known, matched, unmatched)
        )

        if (
            valid_values
            and matched + unmatched == known
        ):
            mapping_coverage = (int(matched), int(known), int(unmatched))
            mapping_status = str(
                mapping_row["reference_lookup_status"]
            ).strip().upper()

    a, b, c = st.columns(3)
    a.metric(
        "Negative-fare source rows",
        f"{negative_total:,}" if negative_total is not None else "Unavailable",
    )
    b.metric(
        "Out-of-year Silver exceptions",
        f"{OUT_OF_YEAR_EXCEPTIONS:,}",
    )
    c.metric(
        "Q2 Gold zone groups matched",
        (
            f"{mapping_coverage[0]:,} / {mapping_coverage[1]:,}"
            if mapping_coverage is not None
            else "Unavailable"
        ),
    )

    if mapping_coverage is not None:
        st.caption(
            "Mapping scope: existing Q2 Gold dim_zone reference only; "
            "this does not establish annual, service, or weather join coverage."
        )
        if mapping_status != "MATCHED" or mapping_coverage[2] != 0:
            st.warning(
                "The Q2 Gold zone reference contains unmatched groups "
                "or its recorded status is not MATCHED."
            )
    else:
        st.warning(
            "Q2 Gold zone mapping coverage is unavailable because its "
            "report is missing, incomplete, or inconsistent."
        )

    if negative_total is None:
        st.warning(
            "The annual negative-fare total is withheld because the "
            "monthly report is missing, incomplete, or invalid."
        )

    st.subheader("Negative-fare source anomaly by month")
    if not negative.empty:
        st.plotly_chart(negative_fares(negative), width="stretch")
        st.dataframe(negative, width="stretch", hide_index=True)
        source_caption(f"{advanced}/negative_fare_monthly.csv", "20261223T180224389Z")
        st.caption(
            "Lineage: accepted Silver -> accepted_2024 -> Annual Gold daily "
            "`negative_fare_trip_count` -> R Analytics monthly input -> this report. "
            "The annual total is the sum of the 12 calendar-month counts."
        )
        interpretation(
            "Important: retained source anomaly",
            "The annual Gold daily `negative_fare_trip_count` metric counts accepted 2024 trip records where TRY_CAST(fare_amount AS DOUBLE) < 0. The date scope is pickup_date from 2024-01-01 inclusive to 2025-01-01 exclusive, with pickup_date matching the pickup timestamp date. This is a source-record count, not a count of negative fare amounts, unique incidents, or monetary losses; a negative fare alone does not prove a trip is invalid.",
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

        The annual Gold model applies the 2024 pickup-date boundary and a pickup-date/timestamp-date consistency check. The 56 accepted Silver rows outside this scope are retained in a separate `exception_tlc_out_of_scope_2024.parquet` output and excluded from annual Gold facts. This is a documented scope reconciliation. The exception manifest and file-level validation evidence should remain linked for release-grade traceability.
        """
    )

    st.info("Q2 Snowflake's 17 negative AVG_FARE zone-day aggregates and annual R's 730,965 negative-fare source rows are different grains and populations. They must remain separate quality findings.")
