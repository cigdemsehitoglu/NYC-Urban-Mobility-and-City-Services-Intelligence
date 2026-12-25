from __future__ import annotations

import streamlit as st

from streamlit_app.business_communication.core import page_header, presentation_records, show_download, evidence_note


def render() -> None:
    page_header(
        "BUSINESS COMMUNICATION · PORTFOLIO OVERVIEW",
        "Insight Presentation",
        "A guided, evidence-backed view of the problems investigated, decisions made, analytical results and project outputs.",
    )
    st.markdown(
        """
        <div class="bc-hero">
          <div class="bc-hero-kicker">NYC URBAN MOBILITY & CITY SERVICES INTELLIGENCE</div>
          <div class="bc-hero-title">From real-world questions<br>to measurable evidence.</div>
          <div class="bc-hero-copy">Explore the work as a professional casebook: the business context, the investigation, the solution, its validation and the limits of each conclusion.</div>
          <div class="bc-hero-tags"><span>DATA ENGINEERING</span><span>ADVANCED ANALYTICS</span><span>BUSINESS ANALYSIS</span><span>DECISION SUPPORT</span></div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.write("")
    metrics = st.columns(4)
    metrics[0].metric("Annual TLC population", "41.16M", help="2024 annual Gold analytical population; not the Q2 integrated Gold row count.")
    metrics[1].metric("Integrated study", "91 days", help="1 April–30 June 2024; TLC + NYC 311 + NOAA station observations.")
    metrics[2].metric("Q2 Gold inventory", "22,285 rows", help="Seven dimension and fact tables combined.")
    metrics[3].metric("Project questions", "155", help="Canonical questions from docs/streamlit/QUESTION_CATALOG.md.")

    st.subheader("Choose an exploration route")
    a, b, c = st.columns(3)
    with a:
        st.markdown("<div class='bc-route'><div class='bc-route-no'>01</div><b>Engineering evidence</b><p>Architecture, incremental ETL, data quality, dbt, Snowflake, BigQuery and delivery readiness.</p></div>", unsafe_allow_html=True)
    with b:
        st.markdown("<div class='bc-route'><div class='bc-route-no'>02</div><b>Analytical findings</b><p>Demand, zone concentration, trip economics, 311 services, weather and statistical research.</p></div>", unsafe_allow_html=True)
    with c:
        st.markdown("<div class='bc-route'><div class='bc-route-no'>03</div><b>Interview readiness</b><p>Project-specific answers for Data Engineer, Data Analyst and Business Analyst interviews.</p></div>", unsafe_allow_html=True)

    st.subheader("Project evidence at a glance")
    left, right = st.columns([1.2, 1])
    with left:
        st.markdown("**Annual TLC 2024**")
        st.write("12 monthly inputs · 41,169,720 Silver inputs · 41,155,980 accepted · 13,740 rejected · 41,155,924 annual Gold analytical trips.")
        st.markdown("**Integrated Q2 2024**")
        st.write("91 calendar days · 7 Gold tables · 22,285 rows · date-level taxi and weather facts · date-by-borough 311 fact.")
    with right:
        st.markdown("**Analytics and reporting**")
        st.write("R-based EDA, statistical diagnostics, rolling-origin time-series evaluation, a prospective A/B design simulation, seven Looker Studio pages and two Tableau dashboards.")
        st.markdown("**Evidence discipline**")
        st.write("The app distinguishes executed and validated work from static checks, prepared assets, open investigations and planned work.")

    evidence_note("Annual TLC and integrated Q2 are separate analytical populations. The 41.16M annual trip population must not be compared directly with the 22,285-row inventory of Q2 Gold tables.")

    st.subheader("Three portfolio presentations")
    for record in presentation_records():
        with st.container(border=True):
            x, y = st.columns([3, 1])
            with x:
                st.markdown(f"**{record['number']} · {record['title']}**")
                st.caption(record["audience"])
                st.write(record["focus"])
            with y:
                show_download(f"{record['folder']}/{record['stem']}.pdf", "Download PDF")
                show_download(f"{record['folder']}/{record['stem']}.pptx", "Download PowerPoint")

    st.caption("Evidence snapshot: curated project archive and dated validation/report artifacts supplied for the portfolio. Operational status should be refreshed from the local repository before publication.")
