from __future__ import annotations

from pathlib import Path
import streamlit as st

from streamlit_app.business_communication.core import asset_path, load_json_content, page_header, show_download


def render() -> None:
    page_header(
        "BUSINESS COMMUNICATION · VISUAL EVIDENCE",
        "Visual Evidence Library",
        "A searchable gallery of dashboard pages, analytical charts, statistical diagnostics and model-comparison visuals from the supplied project archive.",
    )
    catalog = load_json_content("visual_catalog.json") or []
    if not catalog:
        st.warning("No visual catalog entries are available.")
        return
    p_opts = ["All platforms"] + sorted({x["platform"] for x in catalog})
    c_opts = ["All categories"] + sorted({x["category"] for x in catalog})
    a, b, c = st.columns([1, 1, 1.5])
    platform = a.selectbox("Platform", p_opts)
    category = b.selectbox("Visual type", c_opts)
    search = c.text_input("Search visual catalogue", placeholder="e.g. hourly, payment, residual, geographic")
    filtered = [x for x in catalog if (platform == "All platforms" or x["platform"] == platform) and (category == "All categories" or x["category"] == category) and (not search or search.lower() in (x["title"] + x["scope"] + x["platform"]).lower())]
    st.caption(f"{len(filtered)} matching visual artifacts · {len(catalog)} total catalogued visuals")
    cols_per_row = 2
    for start in range(0, len(filtered), cols_per_row):
        cols = st.columns(cols_per_row)
        for col, item in zip(cols, filtered[start:start + cols_per_row]):
            with col:
                rel = item["file"].split("streamlit_app/assets/visual_library/", 1)[-1]
                path = asset_path("visual_library/" + rel)
                with st.container(border=True):
                    st.markdown(f"**{item['title']}**")
                    if path.suffix.lower() == ".svg":
                        st.caption("Vector SVG export; download to inspect at full resolution.")
                    elif path.is_file():
                        st.image(str(path), width="stretch")
                    st.caption(f"{item['platform']} · {item['category']} · {item['scope']}")
                    st.caption(f"Source: `{item['source_artifact']}`")
                    if path.is_file():
                        mime = "image/svg+xml" if path.suffix.lower() == ".svg" else "image/png"
                        st.download_button("Download original visual", data=path.read_bytes(), file_name=path.name, mime=mime, key=f"visual_{rel.replace('/', '_')}", width="stretch")
