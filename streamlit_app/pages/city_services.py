from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from streamlit_app.data_access import detect_column, load_export_csv, load_csv
from streamlit_app.ui import empty_state, interpretation, page_header


def render() -> None:
    page_header(
        "NYC OPEN DATA · 311 SERVICE REQUESTS",
        "City Services Intelligence",
        "Explore Q2 2024 request volumes and borough-level service activity without conflating request creation and closure events.",
    )
    platform = st.selectbox("Visualization export package", ["Metabase", "Tableau", "Looker Studio"], index=0)
    frame = load_export_csv("q2_fact_311_daily_borough.csv", platform)
    if frame.empty:
        empty_state("Q2 311 daily-borough export was not found for the selected package.")
        return

    st.caption(f"Selected export: {platform} · Q2 2024")
    date_col = detect_column(frame, ["calendar_date", "request_date", "date"])
    borough_col = detect_column(frame, ["borough", "borough_name"])
    count_col = detect_column(frame, ["total_requests", "request_count", "requests", "total_311_requests"])
    closed_col = detect_column(frame, ["closed_requests", "closed_count"])

    if count_col:
        frame[count_col] = pd.to_numeric(frame[count_col], errors="coerce")
        st.metric("Requests represented in export", f"{frame[count_col].sum(skipna=True):,.0f}")
    if date_col and count_col:
        frame[date_col] = pd.to_datetime(frame[date_col], errors="coerce")
        daily = frame.dropna(subset=[date_col, count_col]).groupby(date_col, as_index=False)[count_col].sum()
        fig = px.line(daily, x=date_col, y=count_col, template="plotly_white", labels={date_col: "Date", count_col: "Requests"})
        fig.update_layout(height=360, margin=dict(l=20, r=20, t=25, b=20))
        st.subheader("Daily 311 request volume")
        st.plotly_chart(fig, width="stretch")
    if borough_col and count_col:
        by_borough = frame.groupby(borough_col, as_index=False)[count_col].sum().sort_values(count_col, ascending=False)
        fig = px.bar(by_borough, x=borough_col, y=count_col, template="plotly_white", labels={borough_col: "Borough", count_col: "Requests"}, title="Requests by borough")
        fig.update_layout(height=360, margin=dict(l=20, r=20, t=55, b=20))
        st.plotly_chart(fig, width="stretch")
    if closed_col and count_col:
        frame[closed_col] = pd.to_numeric(frame[closed_col], errors="coerce")
        total = frame[count_col].sum(skipna=True)
        closed = frame[closed_col].sum(skipna=True)
        st.metric("Closed requests in export", f"{closed:,.0f}", help="Aggregated closed count; not necessarily same-day closures.")
        if total:
            st.metric("Cohort closure ratio", f"{closed / total:.1%}", help="Interpret according to the source mart's created-request cohort definition.")

    category = load_csv("data/bronze/city_services_311/311_top_complaints.csv")
    if not category.empty:
        st.divider()
        st.subheader("Most frequent complaint categories")
        complaint_col = detect_column(category, ["complaint_type", "complaint_category", "descriptor", "category", "problem"])
        complaint_count_col = detect_column(category, ["count", "request_count", "total_requests", "complaints", "number_of_requests"])
        if complaint_col and complaint_count_col:
            category[complaint_count_col] = pd.to_numeric(category[complaint_count_col], errors="coerce")
            category = category.dropna(subset=[complaint_count_col]).sort_values(complaint_count_col, ascending=True).tail(15)
            fig = px.bar(category, x=complaint_count_col, y=complaint_col, orientation="h", template="plotly_white", title="Top complaint categories")
            fig.update_layout(height=480, margin=dict(l=20, r=20, t=55, b=20), yaxis_title="Complaint category", xaxis_title="Requests")
            st.plotly_chart(fig, width="stretch")
            st.caption("Source: data/bronze/city_services_311/311_top_complaints.csv. Confirm this file's date scope before comparing it with the Q2 daily-borough mart.")
        else:
            st.warning(f"Complaint category columns were not recognized: {', '.join(category.columns)}")
            st.dataframe(category.head(20), width="stretch")

    interpretation(
        "Metric interpretation",
        "The source mart defines a cohort closure rate as closed requests divided by total requests in the created-request cohort. It is not a same-day closure rate. 311 records measure reported service requests, not every underlying service need.",
    )
    with st.expander("Source data preview"):
        st.dataframe(frame, width="stretch", hide_index=True)
