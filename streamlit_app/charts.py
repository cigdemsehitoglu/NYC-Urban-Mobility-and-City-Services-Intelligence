from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go


CHART_TEMPLATE = "plotly_white"


def monthly_concentration(frame: pd.DataFrame) -> go.Figure:
    data = frame.copy()
    if "month_name" in data.columns:
        data["month_name"] = pd.Categorical(
            data["month_name"],
            categories=[
                "January", "February", "March", "April", "May", "June",
                "July", "August", "September", "October", "November", "December",
            ],
            ordered=True,
        )
        data = data.sort_values("month_name")
    fig = go.Figure()
    if "hhi_0_10000" in data.columns:
        fig.add_trace(go.Scatter(
            x=data.get("month_name", data.index), y=pd.to_numeric(data["hhi_0_10000"], errors="coerce"),
            name="HHI (0–10,000)", mode="lines+markers", yaxis="y",
        ))
    if "top_10_share" in data.columns:
        share = pd.to_numeric(data["top_10_share"], errors="coerce") * 100
        fig.add_trace(go.Scatter(
            x=data.get("month_name", data.index), y=share,
            name="Top 10 share (%)", mode="lines+markers", yaxis="y2",
        ))
    fig.update_layout(
        template=CHART_TEMPLATE, height=390, hovermode="x unified",
        xaxis_title="Month", yaxis=dict(title="HHI (0–10,000)"),
        yaxis2=dict(title="Top 10 share (%)", overlaying="y", side="right"),
        legend=dict(orientation="h", y=1.12), margin=dict(l=20, r=20, t=40, b=25),
    )
    return fig


def rank_stability(frame: pd.DataFrame) -> go.Figure:
    data = frame.copy()
    data["comparison"] = data["month_from"].astype(str) + " → " + data["month_to"].astype(str)
    data["correlation"] = pd.to_numeric(data["spearman_rank_correlation"], errors="coerce")
    fig = px.line(
        data, x="comparison", y="correlation", markers=True,
        labels={"comparison": "Adjacent months", "correlation": "Spearman rank correlation"},
        template=CHART_TEMPLATE,
    )
    fig.update_yaxes(range=[0.98, 1.0], tickformat=".3f")
    fig.update_layout(height=380, margin=dict(l=20, r=20, t=30, b=90), xaxis_tickangle=-35)
    return fig


def negative_fares(frame: pd.DataFrame) -> go.Figure:
    data = frame.copy()
    data["negative_fare_trip_count"] = pd.to_numeric(data["negative_fare_trip_count"], errors="coerce")
    fig = px.bar(
        data, x="month_name", y="negative_fare_trip_count", text_auto=".2s",
        labels={"month_name": "Month", "negative_fare_trip_count": "2024 accepted Gold negative-fare rows"},
        template=CHART_TEMPLATE,
    )
    fig.update_layout(height=380, margin=dict(l=20, r=20, t=25, b=25))
    return fig


def daily_series(frame: pd.DataFrame, date_col: str, value_col: str, title: str) -> go.Figure:
    data = frame.copy()
    data[date_col] = pd.to_datetime(data[date_col], errors="coerce")
    data[value_col] = pd.to_numeric(data[value_col], errors="coerce")
    data = data.dropna(subset=[date_col, value_col]).sort_values(date_col)
    fig = px.line(data, x=date_col, y=value_col, title=title, template=CHART_TEMPLATE)
    fig.update_layout(height=380, margin=dict(l=20, r=20, t=55, b=25), xaxis_title="Date")
    return fig


def bars(frame: pd.DataFrame, x: str, y: str, title: str, orientation: str = "v") -> go.Figure:
    fig = px.bar(frame, x=x, y=y, title=title, orientation=orientation, template=CHART_TEMPLATE)
    fig.update_layout(height=380, margin=dict(l=20, r=20, t=55, b=25))
    return fig
