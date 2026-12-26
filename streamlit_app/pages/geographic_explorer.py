from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd
import plotly.express as px
import streamlit as st

from streamlit_app.config import safe_project_path
from streamlit_app.ui import empty_state, page_header, source_caption


Q2_GOLD_DIR = Path("data/gold/nyc_mobility_services_q2_2024")
DIM_ZONE_PATH = Q2_GOLD_DIR / "dim_zone.parquet"
FACT_ZONE_PATH = Q2_GOLD_DIR / "fact_tlc_zone_daily.parquet"


@st.cache_data(show_spinner=False, ttl=300)
def load_q2_zone_metrics(
    dim_modified_ns: int,
    fact_modified_ns: int,
) -> pd.DataFrame:
    """Load one row per Q2 Gold zone using a bounded DuckDB aggregation."""
    del dim_modified_ns, fact_modified_ns

    dim_path = safe_project_path(DIM_ZONE_PATH)
    fact_path = safe_project_path(FACT_ZONE_PATH)

    if not dim_path.is_file() or not fact_path.is_file():
        return pd.DataFrame()

    query = """
        WITH zone_fact AS (
            SELECT
                zone_id,
                SUM(trip_count)::BIGINT AS trip_count,
                COUNT(DISTINCT date_key)::INTEGER AS active_days
            FROM read_parquet(?)
            WHERE date_key >= 20240401
              AND date_key <= 20240630
            GROUP BY zone_id
        )
        SELECT
            d.zone_id::INTEGER AS zone_id,
            d.borough,
            d.borough_key,
            d.zone_name,
            d.service_zone,
            d.geography_type,
            COALESCE(f.trip_count, 0)::BIGINT AS trip_count,
            COALESCE(f.active_days, 0)::INTEGER AS active_days,
            (f.zone_id IS NOT NULL) AS has_q2_fact
        FROM read_parquet(?) AS d
        LEFT JOIN zone_fact AS f
            ON d.zone_id = f.zone_id
        ORDER BY d.zone_id
    """

    with duckdb.connect(database=":memory:") as connection:
        result = connection.execute(
            query,
            [str(fact_path), str(dim_path)],
        ).fetchdf()

    if result.empty:
        return result

    if result["zone_id"].isna().any():
        raise ValueError("The Q2 zone dimension contains a null zone_id.")

    if result["zone_id"].duplicated().any():
        raise ValueError("The Q2 zone dimension contains duplicate zone_id values.")

    return result


def _label(value: object, fallback: str = "UNCLASSIFIED") -> str:
    if pd.isna(value):
        return fallback
    text = str(value).strip()
    return text if text else fallback


def render() -> None:
    page_header(
        "GEOGRAPHIC INTELLIGENCE ? Q2 2024",
        "Geographic Explorer",
        "Compare pickup activity across TLC zones while keeping NYC borough, outside-NYC, and unknown geography classifications separate.",
    )

    dim_path = safe_project_path(DIM_ZONE_PATH)
    fact_path = safe_project_path(FACT_ZONE_PATH)

    if not dim_path.is_file() or not fact_path.is_file():
        empty_state(
            "The Q2 Gold zone dimension or zone-daily fact file is unavailable."
        )
        return

    try:
        frame = load_q2_zone_metrics(
            dim_path.stat().st_mtime_ns,
            fact_path.stat().st_mtime_ns,
        )
    except Exception as exc:
        st.error(
            f"Q2 geographic data could not be loaded: "
            f"{type(exc).__name__}: {exc}"
        )
        return

    if frame.empty:
        empty_state("The Q2 Gold geographic dataset contains no zone records.")
        return

    frame = frame.copy()
    frame["borough_label"] = frame["borough"].map(_label)
    frame["geography_label"] = frame["geography_type"].map(_label)
    frame["service_zone_label"] = frame["service_zone"].map(_label)
    frame["zone_name_label"] = frame["zone_name"].map(
        lambda value: _label(value, "Unnamed zone")
    )
    frame["zone_label"] = (
        frame["zone_id"].astype(int).astype(str)
        + " ? "
        + frame["zone_name_label"]
    )

    st.caption(
        "Scope: 1 April?30 June 2024 ? 91 days ? "
        "Q2 Gold grain: date ? pickup zone."
    )

    geography_options = sorted(frame["geography_label"].unique().tolist())
    borough_options = sorted(frame["borough_label"].unique().tolist())
    service_zone_options = sorted(
        frame["service_zone_label"].unique().tolist()
    )

    zone_pairs = (
        frame[["zone_id", "zone_label"]]
        .sort_values("zone_id")
        .drop_duplicates()
    )
    zone_labels = zone_pairs["zone_label"].tolist()
    zone_to_id = dict(
        zip(zone_pairs["zone_label"], zone_pairs["zone_id"].astype(int))
    )

    st.subheader("Geographic filters")

    col1, col2 = st.columns(2)

    with col1:
        selected_geographies = st.multiselect(
            "Geography type",
            options=geography_options,
            default=geography_options,
            key="geo_type_filter",
        )

        selected_boroughs = st.multiselect(
            "Borough / geographic label",
            options=borough_options,
            default=borough_options,
            key="geo_borough_filter",
        )

    with col2:
        selected_service_zones = st.multiselect(
            "Service zone",
            options=service_zone_options,
            default=service_zone_options,
            key="geo_service_zone_filter",
        )

        selected_zone_label = st.selectbox(
            "Pickup zone",
            options=["All zones"] + zone_labels,
            index=0,
            key="geo_pickup_zone_filter",
        )

    filtered = frame.loc[
        frame["geography_label"].isin(selected_geographies)
        & frame["borough_label"].isin(selected_boroughs)
        & frame["service_zone_label"].isin(selected_service_zones)
    ].copy()

    if selected_zone_label != "All zones":
        selected_zone_id = zone_to_id[selected_zone_label]
        filtered = filtered.loc[
            filtered["zone_id"] == selected_zone_id
        ].copy()

    total_trips = int(filtered["trip_count"].sum()) if not filtered.empty else 0
    dimension_zones = int(filtered["zone_id"].nunique()) if not filtered.empty else 0
    active_zones = (
        int((filtered["trip_count"] > 0).sum())
        if not filtered.empty else 0
    )
    zones_without_facts = (
        int((~filtered["has_q2_fact"]).sum())
        if not filtered.empty else 0
    )

    st.divider()
    st.subheader("Filtered geographic profile")

    metric_columns = st.columns(4)
    metric_columns[0].metric("Q2 trips", f"{total_trips:,}")
    metric_columns[1].metric("Dimension zones", f"{dimension_zones:,}")
    metric_columns[2].metric("Zones with trips", f"{active_zones:,}")
    metric_columns[3].metric("Zones without fact rows", f"{zones_without_facts:,}")

    if filtered.empty:
        empty_state("No zones match the selected geographic filters.")
        return

    st.divider()
    left, right = st.columns(2)

    with left:
        st.subheader("Top pickup zones")

        top_zones = (
            filtered.loc[filtered["trip_count"] > 0]
            .nlargest(15, "trip_count")
            .sort_values("trip_count", ascending=True)
        )

        if top_zones.empty:
            empty_state("No trip activity exists for the selected zones.")
        else:
            figure = px.bar(
                top_zones,
                x="trip_count",
                y="zone_label",
                orientation="h",
                color="borough_label",
                template="plotly_white",
                labels={
                    "trip_count": "Trips",
                    "zone_label": "Pickup zone",
                    "borough_label": "Borough / geography",
                },
            )
            figure.update_layout(
                height=520,
                margin=dict(l=10, r=10, t=25, b=25),
                legend_title_text="Borough / geography",
            )
            st.plotly_chart(figure, width="stretch")

    with right:
        st.subheader("Trips by borough and service zone")

        grouped = (
            filtered.groupby(
                ["borough_label", "service_zone_label"],
                as_index=False,
                dropna=False,
            )
            .agg(
                trips=("trip_count", "sum"),
                zones=("zone_id", "nunique"),
            )
        )

        if grouped.empty:
            empty_state("No geographic aggregates are available.")
        else:
            figure = px.bar(
                grouped,
                x="borough_label",
                y="trips",
                color="service_zone_label",
                barmode="stack",
                template="plotly_white",
                labels={
                    "borough_label": "Borough / geography",
                    "trips": "Trips",
                    "service_zone_label": "Service zone",
                },
            )
            figure.update_layout(
                height=520,
                margin=dict(l=10, r=10, t=25, b=90),
                xaxis_tickangle=-30,
                legend_title_text="Service zone",
            )
            st.plotly_chart(figure, width="stretch")

    st.divider()
    st.subheader("Zone-level detail")

    display = filtered[
        [
            "zone_id",
            "zone_name_label",
            "borough_label",
            "service_zone_label",
            "geography_label",
            "trip_count",
            "active_days",
            "has_q2_fact",
        ]
    ].rename(
        columns={
            "zone_id": "Zone ID",
            "zone_name_label": "Pickup zone",
            "borough_label": "Borough / geography label",
            "service_zone_label": "Service zone",
            "geography_label": "Geography type",
            "trip_count": "Q2 trips",
            "active_days": "Active days",
            "has_q2_fact": "Has Q2 fact rows",
        }
    )

    st.dataframe(
        display.sort_values(
            ["Q2 trips", "Zone ID"],
            ascending=[False, True],
        ),
        width="stretch",
        hide_index=True,
    )

    st.caption(
        "Zones without Q2 fact rows remain in the dimension and are shown "
        "with zero trips and zero active days. They are not removed from "
        "the reference geography."
    )

    st.info(
        "Geography classifications are kept separate. OUTSIDE_NYC and "
        "UNKNOWN are not included in NYC borough measures. This release "
        "uses zone-level tables and does not claim to render geographic "
        "boundary polygons."
    )

    source_caption(DIM_ZONE_PATH.as_posix())
    source_caption(FACT_ZONE_PATH.as_posix())
