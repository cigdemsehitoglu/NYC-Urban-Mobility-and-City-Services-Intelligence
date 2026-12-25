from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from streamlit_app.data_access import detect_column, load_export_csv
from streamlit_app.ui import empty_state, interpretation, page_header


def render() -> None:
    page_header(
        "NOAA NCEI · ENVIRONMENTAL CONTEXT",
        "Weather & Environment Intelligence",
        "Inspect Q2 2024 weather observations and keep measured weather variables separate from air-quality indicators.",
    )
    platform = st.selectbox("Visualization export package", ["Metabase", "Tableau", "Looker Studio"], index=0)
    weather = load_export_csv("q2_fact_weather_daily.csv", platform)
    if weather.empty:
        empty_state("Q2 daily weather export was not found for the selected package.")
        return

    date_col = detect_column(weather, ["calendar_date", "date", "observation_date"])
    prcp_col = detect_column(weather, ["prcp", "precipitation", "precipitation_mm"])
    tmax_col = detect_column(weather, ["tmax", "tmax_c", "maximum_temperature"])
    tmin_col = detect_column(weather, ["tmin", "tmin_c", "minimum_temperature"])
    if date_col:
        weather[date_col] = pd.to_datetime(weather[date_col], errors="coerce")
    for col in [prcp_col, tmax_col, tmin_col]:
        if col:
            weather[col] = pd.to_numeric(weather[col], errors="coerce")

    if date_col and (tmax_col or tmin_col):
        value_cols = [c for c in [tmax_col, tmin_col] if c]
        long = weather[[date_col] + value_cols].melt(id_vars=date_col, var_name="Measure", value_name="Temperature")
        fig = px.line(long, x=date_col, y="Temperature", color="Measure", template="plotly_white", title="Daily temperature observations")
        fig.update_layout(height=350, margin=dict(l=20, r=20, t=55, b=20))
        st.plotly_chart(fig, width="stretch")
    if date_col and prcp_col:
        fig = px.bar(weather, x=date_col, y=prcp_col, template="plotly_white", title="Daily precipitation")
        fig.update_layout(height=320, margin=dict(l=20, r=20, t=55, b=20))
        st.plotly_chart(fig, width="stretch")

    st.caption(f"Selected package: {platform} · {len(weather):,} rows")
    st.dataframe(weather, width="stretch", hide_index=True)
    interpretation(
        "Environmental data limitation",
        "The Q2 dataset is based on one NOAA station (GHCND:USW00094728). It is not a citywide microclimate surface. Weather/taxi or weather/311 co-movement is observational and does not establish causation.",
    )
    st.warning("Air-quality/AQI data are not connected in this application scaffold. Do not interpret NOAA precipitation or temperature as PM2.5, ozone, or NO₂ measurements.")
