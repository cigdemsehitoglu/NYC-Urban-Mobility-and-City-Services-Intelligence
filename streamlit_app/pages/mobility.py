from __future__ import annotations

import streamlit as st

from streamlit_app.charts import monthly_concentration, rank_stability
from streamlit_app.config import ADVANCED_R_RUN, STANDARD_R_RUN
from streamlit_app.data_access import load_csv, load_export_csv
from streamlit_app.ui import empty_state, interpretation, page_header, source_caption


def render() -> None:
    page_header(
        "ANNUAL YELLOW TAXI · 2024",
        "Annual Mobility Intelligence",
        "Explore demand patterns, pickup-location concentration, and month-to-month geographic stability.",
    )
    run = STANDARD_R_RUN.as_posix()
    advanced = ADVANCED_R_RUN.as_posix()
    platform = st.selectbox("Visualization export package", ["Metabase", "Tableau", "Looker Studio"], index=0)

    daily = load_csv(f"{run}/daily_time_series.csv")
    monthly = load_csv(f"{advanced}/zone_concentration_monthly.csv")
    stability = load_csv(f"{advanced}/zone_monthly_rank_stability.csv")
    hourly = load_export_csv("tlc_hourly_fact_2024.csv", platform)

    if not daily.empty:
        st.subheader("Daily taxi activity")
        date_col = next((c for c in daily.columns if c.lower() in {"calendar_date", "date", "pickup_date"}), None)
        value_col = next((c for c in daily.columns if c.lower() in {"trip_count", "trips", "total_trips", "observed"}), None)
        if date_col and value_col:
            import plotly.express as px
            data = daily.copy()
            data[date_col] = __import__("pandas").to_datetime(data[date_col], errors="coerce")
            data[value_col] = __import__("pandas").to_numeric(data[value_col], errors="coerce")
            data = data.dropna(subset=[date_col, value_col]).sort_values(date_col)
            fig = px.line(data, x=date_col, y=value_col, template="plotly_white", labels={date_col: "Date", value_col: "Trips"})
            fig.update_layout(height=370, margin=dict(l=20, r=20, t=25, b=20))
            st.plotly_chart(fig, width="stretch")
        else:
            st.warning(f"Daily series columns were not recognized: {', '.join(daily.columns)}")
            st.dataframe(daily.head(30), width="stretch")
        source_caption(f"{run}/daily_time_series.csv", "20261223T175147064Z")
    else:
        empty_state("The annual daily time-series result file was not found.")

    st.divider()
    st.subheader("Monthly pickup-location concentration")
    if not monthly.empty:
        st.plotly_chart(monthly_concentration(monthly), width="stretch")
        st.dataframe(monthly, width="stretch", hide_index=True)
        source_caption(f"{advanced}/zone_concentration_monthly.csv", "20261223T180224389Z")
        interpretation(
            "How to interpret this chart",
            "HHI is shown on the 0–10,000 scale. Top-10 share is the combined trip share of the ten highest-volume known pickup IDs for each month. These are pickup-ID concentration measures, not population-normalized demand or neighborhood-level rates.",
        )
    else:
        empty_state("Monthly concentration evidence is not available at the configured run path.")

    st.divider()
    st.subheader("Adjacent-month pickup-ID rank stability")
    if not stability.empty:
        st.plotly_chart(rank_stability(stability), width="stretch")
        st.dataframe(stability, width="stretch", hide_index=True)
        source_caption(f"{advanced}/zone_monthly_rank_stability.csv", "20261223T180224389Z")
        interpretation(
            "Interpretation and limitation",
            "The 11 adjacent-month Spearman correlations range from approximately 0.9926 to 0.9978. The report assigns zero to missing zone-month cells. High correlation indicates similar relative rankings across adjacent months; it does not mean every zone has unchanged volume.",
        )
    else:
        empty_state("Monthly rank-stability evidence is unavailable.")

    if not hourly.empty:
        st.divider()
        st.subheader("Hourly export preview")
        st.caption(f"Selected visualization export: {platform}")
        st.dataframe(hourly.head(20), width="stretch", hide_index=True)
        st.caption("This export is an aggregated date-hour fact, not trip-level passenger data.")
