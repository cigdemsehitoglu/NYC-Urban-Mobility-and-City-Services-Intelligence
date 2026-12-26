from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from streamlit_app.config import Q2_311_DAILY_BOROUGH_FACT
from streamlit_app.data_access import load_csv
from streamlit_app.ui import empty_state, interpretation, page_header


def _parse_date_key(values: pd.Series) -> pd.Series:
    clean = values.astype("string").str.replace(r"\.0$", "", regex=True)
    return pd.to_datetime(clean, format="%Y%m%d", errors="coerce")


def render() -> None:
    page_header(
        "NYC OPEN DATA | 311 SERVICE REQUESTS",
        "City Services Intelligence",
        "Explore the Q2 2024 created-request cohort by date and borough, while keeping request creation and closure interpretations separate.",
    )

    source_path = Q2_311_DAILY_BOROUGH_FACT.as_posix()
    frame = load_csv(source_path)

    if frame.empty:
        empty_state(
            "The reviewed Q2 2024 311 daily-borough fact is not available."
        )
        return

    required = {
        "date_key",
        "borough_key",
        "total_requests",
        "closed_requests",
    }

    if not required.issubset(frame.columns):
        st.error(
            "The Q2 311 source does not match its reviewed schema. "
            f"Available columns: {', '.join(frame.columns)}"
        )
        return

    frame = frame.copy()

    frame["request_date"] = _parse_date_key(frame["date_key"])
    frame["borough_key"] = (
        frame["borough_key"]
        .astype("string")
        .str.strip()
        .str.upper()
    )

    frame["total_requests"] = pd.to_numeric(
        frame["total_requests"],
        errors="coerce",
    )

    frame["closed_requests"] = pd.to_numeric(
        frame["closed_requests"],
        errors="coerce",
    )

    invalid_rows = int(
        frame[
            ["request_date", "borough_key", "total_requests", "closed_requests"]
        ].isna().any(axis=1).sum()
    )

    frame = frame.dropna(
        subset=[
            "request_date",
            "borough_key",
            "total_requests",
            "closed_requests",
        ]
    )

    if frame.empty:
        empty_state("The Q2 311 fact contains no valid analytical rows.")
        return

    minimum_date = frame["request_date"].min().date()
    maximum_date = frame["request_date"].max().date()

    date_a, date_b = st.columns(2)

    start_date = date_a.date_input(
        "Request creation start date",
        value=minimum_date,
        min_value=minimum_date,
        max_value=maximum_date,
        key="city_services_start",
    )

    end_date = date_b.date_input(
        "Request creation end date",
        value=maximum_date,
        min_value=minimum_date,
        max_value=maximum_date,
        key="city_services_end",
    )

    borough_options = sorted(
        frame["borough_key"].dropna().astype(str).unique()
    )

    selected_boroughs = st.multiselect(
        "Borough",
        options=borough_options,
        default=borough_options,
        key="city_services_boroughs",
        help="UNSPECIFIED is retained as a separate source category.",
    )

    if start_date > end_date:
        st.warning("Start date must not be later than end date.")
        return

    if not selected_boroughs:
        st.warning("Select at least one borough.")
        return

    mask = (
        frame["request_date"].dt.date.ge(start_date)
        & frame["request_date"].dt.date.le(end_date)
        & frame["borough_key"].isin(selected_boroughs)
    )

    filtered = frame.loc[mask].copy()

    if filtered.empty:
        empty_state("No 311 observations match the selected date and borough filters.")
        return

    total_requests = int(filtered["total_requests"].sum())
    closed_requests = int(filtered["closed_requests"].sum())

    cohort_closure_ratio = (
        closed_requests / total_requests
        if total_requests > 0
        else None
    )

    metric_a, metric_b, metric_c = st.columns(3)

    metric_a.metric(
        "Requests in selected cohort",
        f"{total_requests:,}",
    )

    metric_b.metric(
        "Closed requests in cohort",
        f"{closed_requests:,}",
    )

    metric_c.metric(
        "Cohort closure ratio",
        f"{cohort_closure_ratio:.1%}"
        if cohort_closure_ratio is not None
        else "Unavailable",
        help=(
            "Closed requests divided by requests in the created-request cohort. "
            "This is not a same-day closure rate."
        ),
    )

    # Daily request volume for the selected boroughs.
    daily = (
        filtered.groupby("request_date", as_index=False)["total_requests"]
        .sum()
        .sort_values("request_date")
    )

    fig = px.line(
        daily,
        x="request_date",
        y="total_requests",
        template="plotly_white",
        labels={
            "request_date": "Request creation date",
            "total_requests": "Requests",
        },
        title="Daily 311 request volume",
    )

    fig.update_layout(
        height=360,
        margin=dict(l=20, r=20, t=55, b=20),
    )

    st.plotly_chart(fig, width="stretch")

    # Borough comparison within the selected date range.
    by_borough = (
        filtered.groupby("borough_key", as_index=False)[
            ["total_requests", "closed_requests"]
        ]
        .sum()
        .sort_values("total_requests", ascending=False)
    )

    fig = px.bar(
        by_borough,
        x="borough_key",
        y="total_requests",
        template="plotly_white",
        labels={
            "borough_key": "Borough",
            "total_requests": "Requests",
        },
        title="Requests by borough",
    )

    fig.update_layout(
        height=360,
        margin=dict(l=20, r=20, t=55, b=20),
    )

    st.plotly_chart(fig, width="stretch")

    st.caption(
        f"Source: `{source_path}` | Q2 2024 | Grain: request creation date x borough. "
        f"Rows excluded for invalid required fields: {invalid_rows:,}. "
        "The UNSPECIFIED borough category is retained."
    )

    interpretation(
        "Metric interpretation",
        "The Q2 mart groups requests by their creation-date cohort and borough. "
        "Closed requests are interpreted within that created-request cohort. "
        "The cohort closure ratio is not a same-day closure rate, and 311 records "
        "represent reported service requests rather than every underlying service need. "
        "The mart does not contain a request-status dimension, so no status filter is offered.",
    )

    with st.expander("Filtered Q2 source rows"):
        st.dataframe(
            filtered[
                [
                    "request_date",
                    "borough_key",
                    "total_requests",
                    "closed_requests",
                ]
            ],
            width="stretch",
            hide_index=True,
        )
