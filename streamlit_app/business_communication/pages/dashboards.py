from __future__ import annotations

import streamlit as st
import pandas as pd

from streamlit_app.business_communication.core import page_header, evidence_note, show_download
from streamlit_app.config import safe_project_path

LOOKER_URL = "https://datastudio.google.com/s/udTVowoxys8"
TABLEAU_URL = "https://public.tableau.com/views/NYC_Urban_Mobility_2024_twbx/02-TripEconomicsPaymentIntelligence?:language=en-US&:sid=&:redirect=auth&:display_count=n&:origin=viz_share_link"


def render() -> None:
    page_header(
        "BUSINESS COMMUNICATION · BI PRODUCTS",
        "Dashboards & BI Products",
        "Open the existing reporting products and inspect the exported evidence, data packages and review notes without duplicating their dashboard functionality in Streamlit.",
    )
    left, right = st.columns(2)
    with left:
        with st.container(border=True):
            st.markdown("### Looker Studio")
            st.markdown("**Seven-page report set**")
            st.write("Executive overview, geographic/zone intelligence, temporal demand, trip economics, hourly performance, 311 city services and Q2 weather-mobility context.")
            st.link_button("Open Looker Studio report", LOOKER_URL, width="stretch")
            st.caption("Evidence package: page screenshots, individual page PDFs, combined PDFs, data exports and export metadata.")
            st.code("docs/visualization_review/current/01_Looker_Studio/", language=None)
    with right:
        with st.container(border=True):
            st.markdown("### Tableau Public")
            st.markdown("**Two dashboards · eight worksheets**")
            st.write("Demand & Spatial Intelligence, plus Trip Economics & Payment Intelligence. The project package includes SVG dashboard exports and PNG previews.")
            st.link_button("Open Tableau Public", TABLEAU_URL, width="stretch")
            st.caption("An editable packaged TWBX backup is not established by the supplied evidence archive.")
            st.code("docs/visualization_review/current/02_Tableau/", language=None)

    st.subheader("Metabase — local analytics package")
    db_path = safe_project_path("data/exports/visualization/metabase/20261224T083605Z/nyc_mobility_analytics.db")
    if db_path.is_file():
        st.success("Local SQLite analytics database found in the expected project export path.")
        st.caption("The app can offer the local database file for download; this does not mean a public Metabase server is running.")
        st.download_button("Download local Metabase analytics database", data=db_path.read_bytes(), file_name=db_path.name, mime="application/vnd.sqlite3", width="stretch")
    else:
        st.info("The local Metabase database was not found in this installation. The prepared data-export pack is documented under analytics/visualization/metabase/.")
    st.code("analytics/visualization/metabase/ · data/exports/visualization/metabase/", language=None)

    st.subheader("BI quality review — what was checked")
    review_rows = [
        ("KPI aggregation", "SUM used where AVG was expected in an initial export", "Check aggregation against measure definition and grain"),
        ("Hourly filter", "Only hours 0–9 visible in one screenshot", "Expose and validate the full 0–23 domain"),
        ("311 controls / grain", "Category title and controls did not match the date-by-borough fact", "Use only fields supported by the current Gold model"),
        ("Precipitation label", "Q2 total was labelled as average daily precipitation", "Use 236.1 mm total or recompute mean 2.59 mm/day"),
        ("Q2 trip total", "Screenshot KPI differed from exported daily total", "Reconcile against 10,777,308 Q2 daily trips"),
    ]
    review_frame = pd.DataFrame(review_rows, columns=["Review area", "Observed issue", "Correct handling"])
    st.dataframe(review_frame, width="stretch", hide_index=True)
    evidence_note("The visual review package documents initial-export findings and recommended corrections. The existence of a correction note does not prove the live BI report has been updated; recheck the current report before publishing a fixed-status claim.")
