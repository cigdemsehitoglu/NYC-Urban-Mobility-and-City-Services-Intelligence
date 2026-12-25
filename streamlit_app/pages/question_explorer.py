from __future__ import annotations

import re

import streamlit as st

from streamlit_app.data_access import load_text
from streamlit_app.ui import empty_state, page_header


def render() -> None:
    page_header(
        "PROJECT KNOWLEDGE · QUESTION CATALOGUE",
        "Question Explorer",
        "Search the documented project questions and navigate to the relevant analytical area.",
    )
    relative = "docs/streamlit/QUESTION_CATALOG.md"
    content = load_text(relative)
    if not content:
        empty_state("The question catalogue was not found. Check docs/streamlit/QUESTION_CATALOG.md.")
        return

    query = st.text_input("Search project questions", placeholder="e.g. rejected records, payment codes, Snowflake parity")
    lines = content.splitlines()
    sections: list[tuple[str, list[str]]] = []
    current = "General"
    for line in lines:
        if line.startswith("## "):
            current = line[3:].strip()
            sections.append((current, []))
        elif re.match(r"^\s*\d+[.)]\s+", line):
            if not sections:
                sections.append((current, []))
            sections[-1][1].append(line.strip())

    shown = 0
    for heading, questions in sections:
        matches = [q for q in questions if not query or query.lower() in q.lower() or query.lower() in heading.lower()]
        if matches:
            with st.expander(f"{heading} · {len(matches)} question(s)", expanded=bool(query)):
                for item in matches:
                    st.markdown(f"- {item}")
                    shown += 1
    st.caption(f"Showing {shown} matching catalogue questions. This is a documented question search, not an LLM-powered chat interface.")
