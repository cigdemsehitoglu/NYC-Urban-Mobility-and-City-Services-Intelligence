from __future__ import annotations

import streamlit as st

from streamlit_app.data_access import load_text
from streamlit_app.ui import empty_state, page_header


def render() -> None:
    page_header(
        "SOURCE PROVENANCE · DATA DICTIONARY",
        "Data Sources & Definitions",
        "Review source descriptions, grains, fields, provenance, and known limitations before interpreting metrics.",
    )
    documents = [
        ("Source register", "docs/DATA_SOURCES.md"),
        ("Data dictionary", "docs/DATA_DICTIONARY.md"),
        ("Data limitations", "docs/LIMITATIONS.md"),
        ("System architecture", "docs/ARCHITECTURE.md"),
    ]
    found = 0
    for label, path in documents:
        content = load_text(path)
        if content:
            found += 1
            with st.expander(label, expanded=(found == 1)):
                st.markdown(content)
                st.caption(f"Repository document: `{path}`")
    if found == 0:
        empty_state("The expected source-register, dictionary, limitations, and architecture documents were not found at their standard paths. Check the repository documentation index.")

    st.subheader("Source domains")
    st.markdown(
        """
        | Domain | Source | Analytical use | Scope |
        |---|---|---|---|
        | Urban mobility | NYC TLC Yellow Taxi | Trip activity, fare-related measures, distance, payment source codes | Annual 2024 and Q2 2024 products kept distinct |
        | City services | NYC Open Data 311 | Requests, boroughs, complaint categories, closure indicators | Q2 2024 integrated Gold; separate category exports may cover a different scope |
        | Weather | NOAA NCEI, station GHCND:USW00094728 | Daily precipitation and temperature | Q2 2024; one station |
        | Air quality | EPA AQS | Potential AQI and pollutant context | Not connected in this scaffold; requires acquisition and quality review |
        """
    )
    st.info("The application does not infer source licenses, retrieval dates, or field semantics when those details are absent from the repository source register.")
