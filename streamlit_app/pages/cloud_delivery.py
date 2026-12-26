from __future__ import annotations

import streamlit as st

from streamlit_app.data_access import load_json, locate_file
from streamlit_app.ui import empty_state, page_header


def render() -> None:
    page_header(
        "CLOUD WAREHOUSING · DELIVERY ENGINEERING",
        "Cloud & Engineering Delivery",
        "Review historical warehouse validation and distinguish implemented evidence from live infrastructure readiness.",
    )

    report_path = (
        "reports/warehouse_validation/bigquery/"
        "20261223T183736Z/bigquery_validation_summary.json"
    )
    report = locate_file(report_path)

    if report:
        payload = load_json(
            report_path,
            report.stat().st_mtime_ns,
        )

        st.subheader("Historical BigQuery validation")
        st.caption(
            "Test-only Sandbox validation evidence dated 23 December 2026. "
            "This does not represent a continuously active cloud connection."
        )

        if isinstance(payload, dict):
            models = int(payload.get("dbt_models", 0) or 0)
            tests = int(payload.get("dbt_tests", 0) or 0)
            store_failures = int(
                payload.get("store_failures_tests", 0) or 0
            )

            columns = st.columns(3)
            columns[0].metric("dbt models", f"{models:,}")
            columns[1].metric("dbt tests", f"{tests:,}")
            columns[2].metric("Store-failure tests", f"{store_failures:,}")

            contract_present = (
                payload.get("q2_mart_row_count_contract_present") is True
            )
            mutations = payload.get("warehouse_mutations")

            st.write(
                "Q2 mart row-count contract:",
                "Present" if contract_present else "Not established",
            )

            if mutations is False:
                st.success(
                    "No warehouse mutations were recorded during this validation."
                )
            else:
                st.info(
                    "The validation artifact does not establish a no-mutation run."
                )

            if tests == 35 and store_failures == 0:
                st.success(
                    "The recorded BigQuery test-only run passed all 35 tests."
                )
        else:
            empty_state("The BigQuery validation artifact is not a JSON object.")
    else:
        empty_state(
            "The historical BigQuery validation summary was not found."
        )

    st.subheader("Implementation evidence versus current readiness")
    st.markdown(
        """
        | Platform / component | Evidence-aware status |
        |---|---|
        | Snowflake | Historical seven-table Landing load and validation evidence; current authentication is not assumed. |
        | BigQuery | Historical Sandbox test-only validation: 14 dbt models and 35/35 tests. |
        | DuckDB | Implemented local analytical warehouse and dbt execution environment. |
        | Airflow | DAG definitions and static validation; scheduler/runtime not established. |
        | Docker | Dockerfiles and static contracts; image build/runtime not established. |
        | Kubernetes / kind | Manifests and CI contracts validated; live cluster Job execution not established. |
        | GitHub Actions | Workflow definition prepared; remote workflow success must be verified separately. |
        | Business Intelligence | Looker Studio report set, Tableau Public dashboards and a local Metabase analytics package. |
        | Streamlit | 19 registered local pages (7 primary and 12 secondary/portfolio); local regression passed 24/24 checks. Cloud logs confirm root `streamlit_app.py` and root `requirements.txt`; deployed revision/runtime verification remains separate. |
        """
    )

    st.info(
        "Historical validation results are not proof of a currently active "
        "warehouse connection. Credentials, local profile paths and "
        "authentication diagnostics are not published in this application."
    )