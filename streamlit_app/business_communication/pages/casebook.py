from __future__ import annotations

import streamlit as st

from streamlit_app.business_communication.core import load_json_content, page_header, evidence_note


def render() -> None:
    page_header(
        "BUSINESS COMMUNICATION · PROBLEM SOLVING",
        "Business Casebook",
        "A set of real project cases showing the context, problem, investigation, solution, validation and outcome.",
    )
    cases = load_json_content("casebook.json") or []
    if not cases:
        st.warning("The casebook content file was not found.")
        return
    roles = ["All roles"] + sorted({item["role"] for item in cases})
    role_filter = st.selectbox("Filter by role", roles)
    scope_filter = st.selectbox("Filter by scope", ["All scopes"] + sorted({item["scope"] for item in cases}))
    filtered = [c for c in cases if (role_filter == "All roles" or role_filter in c["role"]) and (scope_filter == "All scopes" or scope_filter == c["scope"])]
    st.caption(f"Showing {len(filtered)} of {len(cases)} documented cases.")
    for case in filtered:
        with st.expander(f"{case['id']} · {case['title']}", expanded=False):
            st.markdown(f"**Role relevance:** {case['role']}  ")
            st.markdown(f"**Scope:** {case['scope']}  ")
            st.markdown(f"**Evidence status:** `{case['status']}`")
            st.markdown("#### Business context")
            st.write(case["context"])
            st.markdown("#### Problem")
            st.write(case["problem"])
            st.markdown("#### Investigation and approach")
            st.markdown("\n".join(f"{idx}. {step}" for idx, step in enumerate(case["approach"], start=1)))
            st.markdown("#### Solution")
            st.write(case["solution"])
            st.markdown("#### Validation")
            st.write(case["validation"])
            st.markdown("#### Outcome")
            st.write(case["outcome"])
            st.warning(f"Interpretation boundary: {case['limitations']}")
            st.markdown("**Evidence paths**")
            for path in case["evidence"]:
                st.code(path, language=None)
    evidence_note("These cases are drawn from the supplied project artifacts. A status such as statically validated or import-ready is not presented as a live service deployment or external publication.")
