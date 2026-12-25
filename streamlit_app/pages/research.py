from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from streamlit_app.config import ADVANCED_R_RUN, STANDARD_R_RUN
from streamlit_app.data_access import load_csv, load_text
from streamlit_app.ui import empty_state, interpretation, page_header, source_caption


def render() -> None:
    page_header(
        "R ANALYTICS · OBSERVATIONAL RESEARCH",
        "Statistical Research & Model Diagnostics",
        "Review executed statistical outputs with their model assumptions, uncertainty, and interpretation limits.",
    )
    run = ADVANCED_R_RUN.as_posix()
    standard = STANDARD_R_RUN.as_posix()

    diagnostics = load_csv(f"{run}/regression_diagnostic_summary.csv")
    hac = load_csv(f"{run}/hac_lag_sensitivity.csv")
    ljung = load_csv(f"{run}/ljung_box_residual_tests.csv")
    hetero = load_csv(f"{run}/heteroskedasticity_diagnostic.csv")
    regression = load_csv(f"{standard}/daily_volume_regression_hac.csv")
    summary = load_text(f"{standard}/analysis_summary.md")
    advanced_summary = load_text(f"{run}/advanced_analysis_summary.md")

    if not diagnostics.empty:
        row = diagnostics.iloc[0]
        a, b, c, d = st.columns(4)
        a.metric("OLS R-squared", f"{float(row['r_squared']):.4f}")
        b.metric("Adjusted R-squared", f"{float(row['adjusted_r_squared']):.4f}")
        c.metric("Large residual days", str(int(row["abs_standardized_residual_gt_3"])))
        d.metric("Zero-trip hours", str(int(row["zero_trip_hours"])))
        source_caption(f"{run}/regression_diagnostic_summary.csv", "20261223T180224389Z")

    st.subheader("HAC lag sensitivity")
    if not hac.empty:
        hac["hac_lag"] = pd.to_numeric(hac["hac_lag"], errors="coerce")
        hac["estimate"] = pd.to_numeric(hac["estimate"], errors="coerce")
        hac["conf_low_95"] = pd.to_numeric(hac["conf_low_95"], errors="coerce")
        hac["conf_high_95"] = pd.to_numeric(hac["conf_high_95"], errors="coerce")
        terms = sorted(hac["term"].dropna().unique().tolist())
        default_term = "weekdaySaturday" if "weekdaySaturday" in terms else terms[0]
        selected_term = st.selectbox("Regression term", terms, index=terms.index(default_term))
        subset = hac[hac["term"] == selected_term].sort_values("hac_lag")
        fig = px.line(
            subset, x="hac_lag", y="estimate", markers=True,
            error_y=subset["conf_high_95"] - subset["estimate"],
            error_y_minus=subset["estimate"] - subset["conf_low_95"],
            template="plotly_white",
            labels={"hac_lag": "HAC lag", "estimate": "Coefficient estimate"},
            title=f"Coefficient sensitivity: {selected_term}",
        )
        fig.update_layout(height=380, margin=dict(l=20, r=20, t=55, b=25))
        st.plotly_chart(fig, width="stretch")
        st.dataframe(subset, width="stretch", hide_index=True)
        source_caption(f"{run}/hac_lag_sensitivity.csv", "20261223T180224389Z")
    else:
        empty_state("HAC lag sensitivity results were not found.")

    st.divider()
    left, right = st.columns(2)
    with left:
        st.subheader("Residual serial-correlation diagnostics")
        if not ljung.empty:
            ljung["lag"] = pd.to_numeric(ljung["lag"], errors="coerce")
            ljung["statistic"] = pd.to_numeric(ljung["statistic"], errors="coerce")
            st.dataframe(ljung, width="stretch", hide_index=True)
        else:
            empty_state("Ljung–Box results unavailable.")
    with right:
        st.subheader("Heteroskedasticity diagnostic")
        if not hetero.empty:
            st.dataframe(hetero, width="stretch", hide_index=True)
        else:
            empty_state("Heteroskedasticity diagnostic unavailable.")

    interpretation(
        "Model diagnostics: what they mean",
        "The reported Ljung–Box p-values are below the report's display threshold (<2e-16), indicating residual serial dependence at the checked lags. The Breusch–Pagan-style auxiliary regression p-value is 0.01619. HAC standard errors are compared at lags 7, 14, 21, and 28, but HAC does not repair omitted-variable bias, an unsuitable functional form, or causal-identification problems.",
    )

    st.divider()
    st.subheader("Weekend comparison: do not merge distinct estimands")
    st.markdown(
        """
        The annual report records an unadjusted weekend-versus-weekday mean difference of **−2,609 trips/day** (Cohen's *d* = −0.138), with Welch *p* = 0.2325 and Wilcoxon *p* = 0.1633.

        A separate month-adjusted model reports a weekend coefficient of **−2,980 trips/day** with HAC lag-7 *p* = 0.02233. These results answer different questions and must not be presented as the same test.
        """
    )
    if not regression.empty:
        st.caption("The daily-volume HAC regression contains weekday and month indicator terms. The Saturday coefficient in this model is not the same as the separate month-adjusted weekend coefficient.")
        st.dataframe(regression, width="stretch", hide_index=True)
        source_caption(f"{standard}/daily_volume_regression_hac.csv", "20261223T175147064Z")

    with st.expander("Source analysis summaries"):
        if summary:
            st.markdown(summary)
        if advanced_summary:
            st.markdown(advanced_summary)
