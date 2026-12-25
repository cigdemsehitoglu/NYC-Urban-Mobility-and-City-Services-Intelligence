from __future__ import annotations

import streamlit as st


def page_header(eyebrow: str, title: str, subtitle: str) -> None:
    st.markdown(f'<div class="nyc-eyebrow">{eyebrow}</div>', unsafe_allow_html=True)
    st.title(title)
    st.markdown(f'<div class="nyc-subtitle">{subtitle}</div>', unsafe_allow_html=True)
    st.write("")


def source_caption(path: str, run_id: str | None = None) -> None:
    suffix = f" · Run: `{run_id}`" if run_id else ""
    st.caption(f"Evidence source: `{path}`{suffix}")


def empty_state(message: str) -> None:
    st.info(message)


def interpretation(title: str, body: str) -> None:
    with st.expander(title, expanded=False):
        st.markdown(body)
