from __future__ import annotations

import streamlit as st

from streamlit_app.pages import environment, research


def render() -> None:
    environment.render()

    with st.expander(
        "Statistical research and model diagnostics",
        expanded=False,
    ):
        research.render()
