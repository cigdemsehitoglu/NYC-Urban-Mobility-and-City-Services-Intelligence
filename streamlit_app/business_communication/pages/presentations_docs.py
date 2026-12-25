from __future__ import annotations

import streamlit as st

from streamlit_app.business_communication.core import page_header, presentation_records, show_download, evidence_note


def render() -> None:
    page_header(
        "BUSINESS COMMUNICATION · PORTFOLIO DELIVERABLES",
        "Presentations & Project Documentation",
        "The three presentation editions are stored as editable PowerPoint files and companion PDFs inside the Streamlit asset directory.",
    )
    st.markdown("### Presentation library")
    for record in presentation_records():
        with st.container(border=True):
            st.markdown(f"#### {record['number']} · {record['title']}")
            st.caption(record["audience"])
            st.write(record["focus"])
            c1, c2, c3 = st.columns([1, 1, 2])
            folder = record["folder"]
            stem = record["stem"]
            with c1:
                show_download(f"{folder}/{stem}.pptx", "PowerPoint (.pptx)")
            with c2:
                show_download(f"{folder}/{stem}.pdf", "PDF (.pdf)")
            with c3:
                st.caption(f"Asset path: `streamlit_app/assets/{folder}/`")
    st.divider()
    st.markdown("### Supporting project-management and knowledge artifacts")
    st.write("The project archive includes import-ready Jira work planning assets and a structured Confluence page draft pack.")
    x, y, z = st.columns(3)
    x.metric("Proposed Jira epics", "6")
    y.metric("Jira work items", "23")
    z.metric("Acceptance criteria", "74")
    x, y = st.columns(2)
    x.metric("Confluence page drafts", "16")
    y.metric("Q&A matrix entries", "15")
    st.warning("Jira and Confluence assets were prepared and locally validated; external Jira issue creation and Confluence publication were not performed in the supplied evidence. The page pack is draft/import-ready, not a published company workspace.")
    st.markdown("**Repository references**")
    for path in ["documentation/jira/", "documentation/confluence/", "docs/streamlit/", "README.md", "README_DETAILED.md"]:
        st.code(path, language=None)
    evidence_note("Files in the presentation library are stored inside streamlit_app/assets/presentations. They are application assets and do not change the original slide files or the source data products.")
