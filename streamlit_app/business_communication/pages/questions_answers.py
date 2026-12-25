from __future__ import annotations

import streamlit as st

from streamlit_app.business_communication.answers import answer_payload
from streamlit_app.business_communication.core import load_question_catalog, page_header, evidence_note

STATUS_LABELS = {
    "SUPPORTED": "Evidence available",
    "PARTIAL": "Partially evidenced",
    "INVESTIGATION_REQUIRED": "Investigation required",
    "NOT_YET_EVIDENCED": "Not yet evidenced",
}


def render() -> None:
    page_header(
        "BUSINESS COMMUNICATION · PROJECT KNOWLEDGE",
        "Questions & Answers Library",
        "A searchable catalogue of the project's 155 questions, with a direct explanation, five structured points, evidence paths and limitations.",
    )
    questions = load_question_catalog()
    if not questions:
        st.error("The canonical question catalogue could not be found. Expected content/QUESTION_CATALOG.md or docs/streamlit/QUESTION_CATALOG.md.")
        return

    c1, c2 = st.columns([2, 1])
    with c1:
        search = st.text_input("Search questions", placeholder="e.g. accepted records, 311 closure, Snowflake parity, weekend demand")
    with c2:
        category_options = ["All categories"] + list(dict.fromkeys(q["category"] for q in questions))
        category_filter = st.selectbox("Category", category_options)
    status_filter = st.selectbox("Evidence status", ["All statuses"] + list(STATUS_LABELS.values()))

    filtered = []
    for item in questions:
        if category_filter != "All categories" and item["category"] != category_filter:
            continue
        payload = answer_payload(item)
        label = STATUS_LABELS.get(payload["status"], payload["status"])
        if status_filter != "All statuses" and status_filter != label:
            continue
        haystack = f"{item['question']} {item['category']} {payload['paragraph']}".lower()
        if search and search.lower() not in haystack:
            continue
        filtered.append((item, payload))

    st.caption(f"{len(filtered)} matching questions · {len(questions)} in the complete catalogue")
    for item, payload in filtered:
        status = payload["status"]
        with st.expander(f"{item['id']:03d} · {item['question']}", expanded=bool(search)):
            st.markdown(f"**Category:** {item['category']}  ")
            st.markdown(f"**Evidence status:** `{STATUS_LABELS.get(status, status)}`")
            st.markdown("#### Direct answer")
            st.write(payload["paragraph"])
            st.markdown("#### How to explain and defend the answer")
            st.markdown("\n".join(f"{idx}. {point}" for idx, point in enumerate(payload["steps"], start=1)))
            st.markdown("#### Evidence paths")
            for path in payload["evidence"]:
                st.code(path, language=None)
            st.markdown("#### Limitations")
            st.warning(payload["caveat"])
            st.markdown("#### Interview-style takeaway")
            st.info(payload["interview"])
    evidence_note("This is a curated, deterministic Q&A library—not an unrestricted generative chatbot. Unsupported questions are explicitly marked Not yet evidenced and include the artifact or validation needed to close the gap.")
