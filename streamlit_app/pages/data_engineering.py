from __future__ import annotations

import streamlit as st

from streamlit_app.pages import cloud_delivery, engineering


def render() -> None:
    engineering.render()

    with st.expander(
        "Cloud warehousing and delivery readiness",
        expanded=False,
    ):
        cloud_delivery.render()
