from __future__ import annotations

import streamlit as st

from streamlit_app.pages import project_overview, question_explorer, sources


def render() -> None:
    project_overview.render()

    with st.expander("Explore analytical questions", expanded=False):
        question_explorer.render()

    with st.expander("Data sources and dictionary", expanded=False):
        sources.render()
