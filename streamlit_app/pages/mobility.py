from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from streamlit_app.charts import monthly_concentration, rank_stability
from streamlit_app.config import (
    ADVANCED_R_RUN,
    ANNUAL_HOURLY_FACT,
    ANNUAL_ZONE_LOOKUP,
    Q2_TLC_ZONE_DAILY_FACT,
    STANDARD_R_RUN,
)
from streamlit_app.data_access import load_csv
from streamlit_app.ui import empty_state, interpretation, page_header, source_caption


def _parse_date_key(values: pd.Series) -> pd.Series:
    clean = values.astype("string").str.replace(r"\.0$", "", regex=True)
    return pd.to_datetime(clean, format="%Y%m%d", errors="coerce")


def render() -> None:
    page_header(
        "YELLOW TAXI MOBILITY | 2024",
        "Mobility Intelligence",
        "Explore annual demand patterns and the integrated Q2 pickup-zone distribution using separate, scope-aware datasets.",
    )

    daily = load_csv(f"{STANDARD_R_RUN.as_posix()}/daily_time_series.csv")
    monthly = load_csv(f"{ADVANCED_R_RUN.as_posix()}/zone_concentration_monthly.csv")
    stability = load_csv(f"{ADVANCED_R_RUN.as_posix()}/zone_monthly_rank_stability.csv")

    hourly = load_csv(ANNUAL_HOURLY_FACT.as_posix())
    q2_zone = load_csv(Q2_TLC_ZONE_DAILY_FACT.as_posix())
    zone_lookup = load_csv(ANNUAL_ZONE_LOOKUP.as_posix())

    annual_tab, q2_tab, concentration_tab = st.tabs(
        [
            "Annual demand | 2024",
            "Q2 pickup zones | 2024",
            "Annual concentration and stability",
        ]
    )

    # --------------------------------------------------------
    # Annual daily and hourly demand
    # --------------------------------------------------------

    with annual_tab:
        st.subheader("Annual daily and hourly demand")

        if daily.empty or hourly.empty:
            empty_state(
                "Annual daily or hourly demand data is unavailable at the reviewed source paths."
            )
        else:
            daily = daily.copy()
            hourly = hourly.copy()

            daily["calendar_date"] = pd.to_datetime(
                daily["calendar_date"], errors="coerce"
            )
            daily["trip_count"] = pd.to_numeric(
                daily["trip_count"], errors="coerce"
            )
            daily["weekday"] = daily["weekday"].astype("string")

            hourly["calendar_date"] = pd.to_datetime(
                hourly["calendar_date"], errors="coerce"
            )
            hourly["pickup_hour"] = pd.to_numeric(
                hourly["pickup_hour"], errors="coerce"
            )
            hourly["trip_count"] = pd.to_numeric(
                hourly["trip_count"], errors="coerce"
            )

            daily = daily.dropna(
                subset=["calendar_date", "trip_count", "weekday"]
            )
            hourly = hourly.dropna(
                subset=["calendar_date", "pickup_hour", "trip_count"]
            )

            if daily.empty or hourly.empty:
                empty_state("No valid annual date-hour observations were found.")
            else:
                minimum_date = daily["calendar_date"].min().date()
                maximum_date = daily["calendar_date"].max().date()

                date_col_a, date_col_b = st.columns(2)

                start_date = date_col_a.date_input(
                    "Start date",
                    value=minimum_date,
                    min_value=minimum_date,
                    max_value=maximum_date,
                    key="mobility_annual_start",
                )

                end_date = date_col_b.date_input(
                    "End date",
                    value=maximum_date,
                    min_value=minimum_date,
                    max_value=maximum_date,
                    key="mobility_annual_end",
                )

                weekday_order = [
                    "Monday", "Tuesday", "Wednesday", "Thursday",
                    "Friday", "Saturday", "Sunday",
                ]

                available_weekdays = [
                    day
                    for day in weekday_order
                    if day in set(daily["weekday"].dropna().astype(str))
                ]

                selected_weekdays = st.multiselect(
                    "Weekdays",
                    options=available_weekdays,
                    default=available_weekdays,
                    key="mobility_annual_weekdays",
                )

                hour_start, hour_end = st.slider(
                    "Hour of day",
                    min_value=0,
                    max_value=23,
                    value=(0, 23),
                    key="mobility_hour_range",
                )

                if start_date > end_date:
                    st.warning("Start date must not be later than end date.")
                elif not selected_weekdays:
                    st.warning("Select at least one weekday.")
                else:
                    daily_mask = (
                        daily["calendar_date"].dt.date.ge(start_date)
                        & daily["calendar_date"].dt.date.le(end_date)
                        & daily["weekday"].astype(str).isin(selected_weekdays)
                    )

                    daily_filtered = daily.loc[daily_mask].copy()

                    hourly["weekday"] = hourly["calendar_date"].dt.day_name()

                    hourly_mask = (
                        hourly["calendar_date"].dt.date.ge(start_date)
                        & hourly["calendar_date"].dt.date.le(end_date)
                        & hourly["weekday"].isin(selected_weekdays)
                        & hourly["pickup_hour"].between(hour_start, hour_end)
                    )

                    hourly_filtered = hourly.loc[hourly_mask].copy()

                    total_trips = int(daily_filtered["trip_count"].sum())
                    observed_days = int(daily_filtered["calendar_date"].nunique())
                    hourly_trips = int(hourly_filtered["trip_count"].sum())

                    metric_a, metric_b, metric_c = st.columns(3)

                    metric_a.metric("Trips in selected daily scope", f"{total_trips:,}")
                    metric_b.metric("Observed dates", f"{observed_days:,}")
                    metric_c.metric("Trips in selected hourly scope", f"{hourly_trips:,}")

                    if not daily_filtered.empty:
                        daily_chart = daily_filtered.sort_values("calendar_date")

                        fig = px.line(
                            daily_chart,
                            x="calendar_date",
                            y="trip_count",
                            template="plotly_white",
                            labels={
                                "calendar_date": "Pickup date",
                                "trip_count": "Trips",
                            },
                            title="Daily trip volume",
                        )

                        fig.update_layout(
                            height=370,
                            margin=dict(l=20, r=20, t=55, b=20),
                        )

                        st.plotly_chart(fig, width="stretch")

                    if not hourly_filtered.empty:
                        hourly_profile = (
                            hourly_filtered.groupby(
                                "pickup_hour",
                                as_index=False,
                            )["trip_count"]
                            .sum()
                            .sort_values("pickup_hour")
                        )

                        fig = px.bar(
                            hourly_profile,
                            x="pickup_hour",
                            y="trip_count",
                            template="plotly_white",
                            labels={
                                "pickup_hour": "Hour of day",
                                "trip_count": "Trips",
                            },
                            title="Trips by hour in the selected date and weekday scope",
                        )

                        fig.update_layout(
                            height=370,
                            margin=dict(l=20, r=20, t=55, b=20),
                        )

                        st.plotly_chart(fig, width="stretch")

                    st.caption(
                        "Source: annual 2024 TLC daily R Analytics output and "
                        "reviewed annual date-hour fact. The hourly fact has no "
                        "borough or pickup-zone dimension."
                    )

    # --------------------------------------------------------
    # Q2 pickup-zone and borough filtering
    # --------------------------------------------------------

    with q2_tab:
        st.subheader("Q2 2024 pickup-zone activity")

        if q2_zone.empty or zone_lookup.empty:
            empty_state(
                "Q2 zone-day fact or the reviewed pickup-zone lookup is unavailable."
            )
        else:
            required_fact = {"date_key", "zone_id", "trip_count"}
            required_lookup = {
                "pickup_location_id",
                "zone_name",
                "borough",
            }

            if not required_fact.issubset(q2_zone.columns):
                st.error("The Q2 zone-day fact does not match its reviewed schema.")
            elif not required_lookup.issubset(zone_lookup.columns):
                st.error("The pickup-zone lookup does not match its reviewed schema.")
            else:
                fact = q2_zone.copy()
                lookup = zone_lookup.copy()

                fact["date"] = _parse_date_key(fact["date_key"])
                fact["zone_id"] = pd.to_numeric(
                    fact["zone_id"], errors="coerce"
                )
                fact["trip_count"] = pd.to_numeric(
                    fact["trip_count"], errors="coerce"
                )

                lookup["pickup_location_id"] = pd.to_numeric(
                    lookup["pickup_location_id"], errors="coerce"
                )

                if lookup["pickup_location_id"].duplicated().any():
                    st.error(
                        "The zone lookup contains duplicate pickup-location IDs. "
                        "The borough join was stopped to prevent row multiplication."
                    )
                else:
                    fact = fact.dropna(
                        subset=["date", "zone_id", "trip_count"]
                    )
                    lookup = lookup.dropna(
                        subset=["pickup_location_id"]
                    )

                    fact["zone_id"] = fact["zone_id"].astype(int)
                    lookup["pickup_location_id"] = (
                        lookup["pickup_location_id"].astype(int)
                    )

                    enriched = fact.merge(
                        lookup[
                            [
                                "pickup_location_id",
                                "zone_name",
                                "borough",
                            ]
                        ],
                        left_on="zone_id",
                        right_on="pickup_location_id",
                        how="left",
                        validate="many_to_one",
                    )

                    unmatched = enriched["pickup_location_id"].isna()

                    if unmatched.any():
                        missing_ids = sorted(
                            enriched.loc[unmatched, "zone_id"]
                            .dropna()
                            .unique()
                            .tolist()
                        )
                        st.error(
                            "Some Q2 zone IDs do not have a reviewed lookup match. "
                            f"Unmatched IDs: {missing_ids[:20]}"
                        )
                    else:
                        enriched["zone_name"] = enriched["zone_name"].fillna(
                            "Unnamed zone (ID "
                            + enriched["zone_id"].astype(str)
                            + ")"
                        )
                        minimum_date = enriched["date"].min().date()
                        maximum_date = enriched["date"].max().date()

                        date_a, date_b = st.columns(2)

                        q2_start = date_a.date_input(
                            "Q2 start date",
                            value=minimum_date,
                            min_value=minimum_date,
                            max_value=maximum_date,
                            key="mobility_q2_start",
                        )

                        q2_end = date_b.date_input(
                            "Q2 end date",
                            value=maximum_date,
                            min_value=minimum_date,
                            max_value=maximum_date,
                            key="mobility_q2_end",
                        )

                        enriched["service_area"] = enriched["borough"].fillna(
                            enriched["zone_name"].where(
                                enriched["zone_name"].eq("Outside of NYC"),
                                "Unclassified",
                            )
                        )

                        borough_options = sorted(
                            enriched["service_area"].astype(str).unique()
                        )

                        selected_boroughs = st.multiselect(
                            "Borough / service area",
                            options=borough_options,
                            default=borough_options,
                            key="mobility_q2_boroughs",
                        )

                        zone_options_frame = (
                            enriched[
                                ["zone_id", "zone_name"]
                            ]
                            .drop_duplicates()
                            .sort_values("zone_id")
                        )

                        zone_label_to_id = {
                            f"{int(row.zone_id)} | {row.zone_name}": int(row.zone_id)
                            for row in zone_options_frame.itertuples(index=False)
                        }

                        selected_zone_labels = st.multiselect(
                            "Optional pickup-zone filter",
                            options=list(zone_label_to_id.keys()),
                            default=[],
                            key="mobility_q2_zones",
                            help="Leave empty to include all matched pickup zones.",
                        )

                        if q2_start > q2_end:
                            st.warning("Q2 start date must not be later than end date.")
                        elif not selected_boroughs:
                            st.warning("Select at least one borough or service area.")
                        else:
                            q2_mask = (
                                enriched["date"].dt.date.ge(q2_start)
                                & enriched["date"].dt.date.le(q2_end)
                                & enriched["service_area"].astype(str).isin(
                                    selected_boroughs
                                )
                            )

                            if selected_zone_labels:
                                selected_ids = [
                                    zone_label_to_id[label]
                                    for label in selected_zone_labels
                                ]
                                q2_mask &= enriched["zone_id"].isin(selected_ids)

                            filtered = enriched.loc[q2_mask].copy()

                            if filtered.empty:
                                st.warning("No Q2 zone-day records match the selected filters.")
                            else:
                                q2_trips = int(filtered["trip_count"].sum())
                                q2_zones = int(filtered["zone_id"].nunique())
                                q2_days = int(filtered["date"].nunique())

                                a, b, c = st.columns(3)
                                a.metric("Q2 trips in filtered scope", f"{q2_trips:,}")
                                b.metric("Pickup zones represented", f"{q2_zones:,}")
                                c.metric("Observed dates", f"{q2_days:,}")

                                by_zone = (
                                    filtered.groupby(
                                        ["zone_id", "zone_name"],
                                        as_index=False,
                                    )["trip_count"]
                                    .sum()
                                    .sort_values("trip_count", ascending=False)
                                    .head(15)
                                )

                                fig = px.bar(
                                    by_zone.sort_values("trip_count"),
                                    x="trip_count",
                                    y="zone_name",
                                    orientation="h",
                                    template="plotly_white",
                                    labels={
                                        "zone_name": "Pickup zone",
                                        "trip_count": "Trips",
                                    },
                                    title="Top pickup zones in the selected Q2 scope",
                                )

                                fig.update_layout(
                                    height=500,
                                    margin=dict(l=20, r=20, t=55, b=20),
                                )

                                st.plotly_chart(fig, width="stretch")

                                st.dataframe(
                                    filtered[
                                        [
                                            "date",
                                            "zone_id",
                                            "zone_name",
                                            "borough",
                                            "trip_count",
                                            "avg_trip_distance",
                                            "avg_fare",
                                        ]
                                    ].head(100),
                                    width="stretch",
                                    hide_index=True,
                                )

                                st.caption(
                                    "Source: Q2 2024 zone-day fact joined many-to-one "
                                    "to the reviewed annual zone lookup. EWR and Unknown "
                                    "are retained separately from NYC boroughs. "
                                    "The unfiltered Q2 zone-day total reconciles to "
                                    "the daily TLC fact with a difference of zero."
                                )

    # --------------------------------------------------------
    # Annual concentration and stability reports
    # --------------------------------------------------------

    with concentration_tab:
        st.subheader("Annual pickup-location concentration")

        st.caption(
            "These are full-year 2024 report summaries. They are not recalculated "
            "by the daily, hourly, or Q2 filters in the other tabs."
        )

        if not monthly.empty:
            st.plotly_chart(
                monthly_concentration(monthly),
                width="stretch",
            )
            st.dataframe(
                monthly,
                width="stretch",
                hide_index=True,
            )
            source_caption(
                f"{ADVANCED_R_RUN.as_posix()}/zone_concentration_monthly.csv",
                "20261223T180224389Z",
            )
            interpretation(
                "How to interpret concentration",
                "HHI is displayed on the 0-10,000 scale. Top-10 share is the "
                "combined trip share of the ten highest-volume known pickup IDs "
                "for each month. These are pickup-ID concentration measures, "
                "not population-normalized neighborhood rates.",
            )
        else:
            empty_state("Annual monthly concentration evidence is unavailable.")

        st.divider()
        st.subheader("Adjacent-month pickup-zone rank stability")

        if not stability.empty:
            st.plotly_chart(
                rank_stability(stability),
                width="stretch",
            )
            st.dataframe(
                stability,
                width="stretch",
                hide_index=True,
            )
            source_caption(
                f"{ADVANCED_R_RUN.as_posix()}/zone_monthly_rank_stability.csv",
                "20261223T180224389Z",
            )
            interpretation(
                "Interpretation and limitation",
                "The report contains 11 adjacent-month Spearman correlations. "
                "The calculation assigns zero to missing zone-month cells. "
                "High correlation indicates similar relative rankings, not "
                "unchanged trip volume in every zone.",
            )
        else:
            empty_state("Annual rank-stability evidence is unavailable.")
