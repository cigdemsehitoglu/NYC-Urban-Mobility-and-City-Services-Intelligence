from __future__ import annotations

import streamlit as st

from streamlit_app.config import APP_TITLE
from streamlit_app.pages import (
    cloud_delivery,
    data_engineering,
    data_quality,
    engineering,
    environment,
    geographic_explorer,
    mobility,
    overview,
    project_overview,
    question_explorer,
    research,
    city_services,
    sources,
    weather_patterns,
)

from streamlit_app.business_communication.pages import (
    casebook,
    dashboards,
    executive_brief,
    interview_studio,
    presentations_docs,
    questions_answers,
    visual_library,
)

st.set_page_config(
    page_title=APP_TITLE,
    page_icon="🚕",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
      .block-container {padding-top: 1.45rem; padding-bottom: 3rem; max-width: 1500px;}
      [data-testid="stMetric"] {background: rgba(128,128,128,.055); border: 1px solid rgba(128,128,128,.16); padding: 14px 16px; border-radius: 12px;}
      [data-testid="stMetricLabel"] p {font-size: .82rem;}
      .nyc-eyebrow {letter-spacing: .13em; text-transform: uppercase; font-size: .72rem; font-weight: 700; opacity: .70;}
      .nyc-subtitle {font-size: 1rem; opacity: .76; margin-top: -.35rem;}
      .nyc-note {padding: 12px 14px; border: 1px solid rgba(128,128,128,.22); border-radius: 10px; background: rgba(128,128,128,.045);}
      .nyc-small {font-size: .82rem; opacity: .72;}
      div[data-testid="stDataFrame"] {border-radius: 10px;}
    </style>
    """,
    unsafe_allow_html=True,
)

with st.sidebar:
    st.markdown("### NYC URBAN INTELLIGENCE")
    st.caption("Mobility | City Services | Data Engineering")
    st.divider()
    st.markdown("**An evidence-led view of New York City**")
    st.caption(
        "Explore taxi mobility, 311 service demand, environmental context, "
        "and the data products behind the analysis."
    )
    st.divider()
    st.caption("Annual TLC analysis: January-December 2024")
    st.caption("Integrated mobility and city-services study: Q2 2024 (91 days)")


# ------------------------------------------------------------
# Seven primary navigation sections.
# All existing page modules and URL paths are preserved.
# ------------------------------------------------------------
# ------------------------------------------------------------
# Seven primary application pages.
# Secondary analytical and portfolio pages remain available
# through hidden routes and the sidebar resource sections.
# ------------------------------------------------------------

overview_page = st.Page(
    overview.render,
    title="Overview",
    icon=":material/dashboard:",
    url_path="overview",
    default=True,
)

mobility_page = st.Page(
    mobility.render,
    title="Mobility Intelligence",
    icon=":material/local_taxi:",
    url_path="annual-mobility",
)

city_services_page = st.Page(
    city_services.render,
    title="City Services",
    icon=":material/support_agent:",
    url_path="city-services",
)

geographic_page = st.Page(
    geographic_explorer.render,
    title="Geographic Explorer",
    icon=":material/map:",
    url_path="geographic-explorer",
)

weather_page = st.Page(
    weather_patterns.render,
    title="Weather & Patterns",
    icon=":material/cloud:",
    url_path="weather-patterns",
)

data_quality_page = st.Page(
    data_quality.render,
    title="Data Quality",
    icon=":material/fact_check:",
    url_path="data-quality",
)

data_engineering_page = st.Page(
    data_engineering.render,
    title="Data Engineering",
    icon=":material/engineering:",
    url_path="data-engineering",
)

# Preserve the previous secondary analytical routes.
questions_page = st.Page(
    question_explorer.render,
    title="Question Explorer",
    icon=":material/search:",
    url_path="questions",
    visibility="hidden",
)

sources_page = st.Page(
    sources.render,
    title="Data Sources & Dictionary",
    icon=":material/database:",
    url_path="data-sources",
    visibility="hidden",
)

environment_page = st.Page(
    environment.render,
    title="Weather & Environment",
    icon=":material/cloud:",
    url_path="environment",
    visibility="hidden",
)

research_page = st.Page(
    research.render,
    title="Statistical Research",
    icon=":material/analytics:",
    url_path="statistical-research",
    visibility="hidden",
)

cloud_delivery_page = st.Page(
    cloud_delivery.render,
    title="Cloud & Delivery",
    icon=":material/cloud_sync:",
    url_path="cloud-delivery",
    visibility="hidden",
)

# Portfolio resources are retained as hidden, directly linkable pages.
executive_brief_page = st.Page(
    executive_brief.render,
    title="Executive Portfolio Brief",
    icon=":material/business_center:",
    url_path="business-executive-brief",
    visibility="hidden",
)

casebook_page = st.Page(
    casebook.render,
    title="Business Casebook",
    icon=":material/menu_book:",
    url_path="business-casebook",
    visibility="hidden",
)

questions_answers_page = st.Page(
    questions_answers.render,
    title="Questions & Answers",
    icon=":material/forum:",
    url_path="business-questions-answers",
    visibility="hidden",
)

visual_library_page = st.Page(
    visual_library.render,
    title="Visual Evidence Library",
    icon=":material/photo_library:",
    url_path="business-visual-library",
    visibility="hidden",
)

dashboards_page = st.Page(
    dashboards.render,
    title="Dashboards & BI Products",
    icon=":material/monitoring:",
    url_path="business-dashboards",
    visibility="hidden",
)

presentations_docs_page = st.Page(
    presentations_docs.render,
    title="Presentations & Documentation",
    icon=":material/description:",
    url_path="business-presentations",
    visibility="hidden",
)

interview_studio_page = st.Page(
    interview_studio.render,
    title="Interview Studio",
    icon=":material/record_voice_over:",
    url_path="business-interview-studio",
    visibility="hidden",
)

navigation = st.navigation(
    [
        overview_page,
        mobility_page,
        city_services_page,
        geographic_page,
        weather_page,
        data_quality_page,
        data_engineering_page,
        questions_page,
        sources_page,
        environment_page,
        research_page,
        cloud_delivery_page,
        executive_brief_page,
        casebook_page,
        questions_answers_page,
        visual_library_page,
        dashboards_page,
        presentations_docs_page,
        interview_studio_page,
    ],
    position="sidebar",
)

with st.sidebar.expander("PORTFOLIO RESOURCES", expanded=False):
    st.caption(
        "Business case studies, interview preparation, dashboards, "
        "presentations, and reviewed visual evidence."
    )
    st.page_link(executive_brief_page, label="Executive Portfolio Brief")
    st.page_link(casebook_page, label="Business Casebook")
    st.page_link(questions_answers_page, label="Questions & Answers")
    st.page_link(visual_library_page, label="Visual Evidence Library")
    st.page_link(dashboards_page, label="Dashboards & BI Products")
    st.page_link(presentations_docs_page, label="Presentations & Documentation")
    st.page_link(interview_studio_page, label="Interview Studio")

with st.sidebar.expander("ADDITIONAL PROJECT RESOURCES", expanded=False):
    st.caption(
        "Secondary analytical pages retained for direct access. "
        "Their content is also incorporated into the seven main sections."
    )
    st.page_link(questions_page, label="Question Explorer")
    st.page_link(sources_page, label="Data Sources & Dictionary")
    st.page_link(environment_page, label="Weather & Environment")
    st.page_link(research_page, label="Statistical Research")
    st.page_link(cloud_delivery_page, label="Cloud & Delivery")

navigation.run()
