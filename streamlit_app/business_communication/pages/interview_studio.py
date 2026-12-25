from __future__ import annotations

import streamlit as st

from streamlit_app.business_communication.core import load_json_content, page_header, evidence_note


def render() -> None:
    page_header(
        "BUSINESS COMMUNICATION · INTERVIEW PREPARATION",
        "Interview Studio",
        "Project-specific interview questions and answer examples for Data Engineer, Data Analyst and Business Analyst roles.",
    )
    bank = load_json_content("interview_questions.json") or {}
    role = st.radio("Select interview track", list(bank), horizontal=True)
    st.markdown(f"### {role}")
    st.caption("Use the sample response as a speaking structure, then open the linked evidence file to support the statement.")
    for i, item in enumerate(bank.get(role, []), start=1):
        with st.expander(f"{i:02d} · {item['question']}", expanded=(i == 1)):
            st.markdown("**Suggested answer**")
            st.write(item["answer"])
            st.markdown("**Project evidence to open**")
            st.code(item["evidence"], language=None)
    st.subheader("A reliable answer structure")
    answer_steps = [
        "Set the context: what problem or decision needed to be addressed?",
        "Explain your own role and the analytical or engineering method you selected.",
        "Show the evidence: metric, report, chart, validation or reproducible artifact.",
        "Explain the outcome and why the solution was appropriate.",
        "State the limitation and the next improvement honestly."
    ]
    st.markdown("\n".join(f"{idx}. {text}" for idx, text in enumerate(answer_steps, start=1)))
    evidence_note("These answers are grounded in the supplied project. They are not claims of external employment, internship participation or production deployment.")
