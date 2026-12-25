from __future__ import annotations

import streamlit as st

from streamlit_app.config import APP_TITLE, APP_VERSION, PROJECT_ROOT
from streamlit_app.pages import (
    cloud_delivery,
    data_quality,
    engineering,
    environment,
    mobility,
    project_overview,
    question_explorer,
    research,
    city_services,
    sources,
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
    st.caption("Mobility · City Services · Data Engineering")
    st.divider()
    st.markdown("**Evidence context**")
    st.caption("Annual TLC: 2024 · 366 daily observations")
    st.caption("Integrated study: Q2 2024 · 91 days")
    st.divider()
    st.caption(f"App scaffold {APP_VERSION}")
    st.caption(f"Project root: {PROJECT_ROOT.name}")
    st.caption("Local analytical application")

navigation = st.navigation(
    {
        "PROJECT": [
            st.Page(
                project_overview.render,
                title="Project Overview",
                icon="🏙️",
                url_path="overview",
                default=True,
            ),
            st.Page(
                question_explorer.render,
                title="Question Explorer",
                icon="🔎",
                url_path="questions",
            ),
            st.Page(
                sources.render,
                title="Data Sources & Dictionary",
                icon="📚",
                url_path="data-sources",
            ),
        ],
        "INTELLIGENCE": [
            st.Page(
                mobility.render,
                title="Annual Mobility",
                icon="🚕",
                url_path="annual-mobility",
            ),
            st.Page(
                city_services.render,
                title="311 City Services",
                icon="🏛️",
                url_path="city-services",
            ),
            st.Page(
                environment.render,
                title="Weather & Environment",
                icon="🌦️",
                url_path="environment",
            ),
            st.Page(
                research.render,
                title="Statistical Research",
                icon="📈",
                url_path="statistical-research",
            ),
        ],
        "ENGINEERING": [
            st.Page(
                engineering.render,
                title="Data Engineering",
                icon="⚙️",
                url_path="data-engineering",
            ),
            st.Page(
                data_quality.render,
                title="Data Quality",
                icon="🧪",
                url_path="data-quality",
            ),
            st.Page(
                cloud_delivery.render,
                title="Cloud & Delivery",
                icon="☁️",
                url_path="cloud-delivery",
            ),
        ],
        "BUSINESS COMMUNICATION": [
            st.Page(
                executive_brief.render,
                title="Executive Portfolio Brief",
                icon="💼",
                url_path="business-executive-brief",
            ),
            st.Page(
                casebook.render,
                title="Business Casebook",
                icon="🧩",
                url_path="business-casebook",
            ),
            st.Page(
                questions_answers.render,
                title="Questions & Answers",
                icon="💬",
                url_path="business-questions-answers",
            ),
            st.Page(
                visual_library.render,
                title="Visual Evidence Library",
                icon="🖼️",
                url_path="business-visual-library",
            ),
            st.Page(
                dashboards.render,
                title="Dashboards & BI Products",
                icon="📊",
                url_path="business-dashboards",
            ),
            st.Page(
                presentations_docs.render,
                title="Presentations & Documentation",
                icon="📂",
                url_path="business-presentations",
            ),
            st.Page(
                interview_studio.render,
                title="Interview Studio",
                icon="🎓",
                url_path="business-interview-studio",
            ),
        ],
    },
    position="sidebar",
)

navigation.run()
