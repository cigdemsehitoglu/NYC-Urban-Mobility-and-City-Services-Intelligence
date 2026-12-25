from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import streamlit as st

from streamlit_app.config import PROJECT_ROOT, safe_project_path

BC_ROOT = Path(__file__).resolve().parent
CONTENT_ROOT = BC_ROOT / "content"
ASSET_ROOT_REL = Path("streamlit_app/assets")


def asset_path(relative_path: str) -> Path:
    """Resolve a path below the Streamlit asset root without allowing traversal."""
    candidate = (PROJECT_ROOT / ASSET_ROOT_REL / relative_path).resolve()
    allowed = (PROJECT_ROOT / ASSET_ROOT_REL).resolve()
    try:
        candidate.relative_to(allowed)
    except ValueError as exc:
        raise ValueError(f"Asset path escapes asset root: {relative_path}") from exc
    return candidate


def read_asset(relative_path: str) -> bytes | None:
    path = asset_path(relative_path)
    if not path.is_file():
        return None
    return path.read_bytes()


@st.cache_data(show_spinner=False, ttl=300)
def load_json_content(filename: str) -> Any:
    path = (CONTENT_ROOT / filename).resolve()
    try:
        path.relative_to(CONTENT_ROOT.resolve())
    except ValueError as exc:
        raise ValueError("Content path escapes the business communication directory") from exc
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def parse_question_catalog(text: str) -> list[dict[str, Any]]:
    """Parse the project's canonical numbered question catalogue."""
    items: list[dict[str, Any]] = []
    category = "General"
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("## "):
            category = line[3:].strip()
            continue
        match = re.match(r"^(\d+)[.)]\s+(.+)$", line)
        if match:
            items.append({
                "id": int(match.group(1)),
                "category": category,
                "question": match.group(2).strip(),
            })
    return items


def load_question_catalog() -> list[dict[str, Any]]:
    local = CONTENT_ROOT / "QUESTION_CATALOG.md"
    project_copy = safe_project_path("docs/streamlit/QUESTION_CATALOG.md")
    path = local if local.is_file() else project_copy
    if not path.is_file():
        return []
    return parse_question_catalog(path.read_text(encoding="utf-8-sig", errors="replace"))


def page_header(eyebrow: str, title: str, subtitle: str) -> None:
    st.markdown(
        """
        <style>
          .bc-eyebrow { color:#2764A5; letter-spacing:.14em; text-transform:uppercase; font-size:.70rem; font-weight:800; margin-bottom:.45rem; }
          .bc-subtitle { color:#60758D; font-size:1rem; line-height:1.55; margin-top:-.35rem; max-width:1050px; }
          .bc-hero { background:linear-gradient(125deg,#0D2B4F 0%,#174D83 55%,#2C75B9 100%); color:#fff; border-radius:20px; padding:2.1rem 2.2rem; margin:.5rem 0 1.4rem 0; box-shadow:0 12px 30px rgba(20,58,98,.13); }
          .bc-hero-kicker { color:#BBD8F4; letter-spacing:.16em; font-size:.68rem; font-weight:800; margin-bottom:.8rem; }
          .bc-hero-title { font-size:clamp(2rem,4vw,3.35rem); line-height:1.08; letter-spacing:-.035em; font-weight:800; }
          .bc-hero-copy { color:#E4F0FC; font-size:1.02rem; line-height:1.55; max-width:780px; margin-top:1rem; }
          .bc-hero-tags { display:flex; flex-wrap:wrap; gap:.55rem; margin-top:1.25rem; }
          .bc-hero-tags span { border:1px solid rgba(255,255,255,.26); background:rgba(255,255,255,.09); border-radius:999px; padding:.32rem .62rem; color:#E8F3FF; font-size:.64rem; font-weight:800; letter-spacing:.07em; }
          .bc-route { height:100%; min-height:140px; padding:1rem 1.05rem; border:1px solid #D8E5F2; border-radius:15px; background:linear-gradient(180deg,#fff 0%,#F6FAFE 100%); }
          .bc-route-no { color:#2F75B8; font-size:.72rem; letter-spacing:.12em; font-weight:800; margin-bottom:.55rem; }
          .bc-route p { color:#5E7084; font-size:.88rem; line-height:1.5; margin-top:.42rem; }
          .bc-evidence { border-left:4px solid #2D74B7; border-radius:8px; background:#EFF6FD; color:#294C70; padding:.85rem 1rem; margin:.8rem 0 1rem 0; font-size:.9rem; line-height:1.5; }
          div[data-testid="stMetric"] { border-color:#D8E5F2; }
          div.stButton > button, div.stDownloadButton > button, a[data-testid="stLinkButton"] { border-radius:10px; }
        </style>
        """,
        unsafe_allow_html=True,
    )
    st.markdown(f'<div class="bc-eyebrow">{eyebrow}</div>', unsafe_allow_html=True)
    st.title(title)
    st.markdown(f'<div class="bc-subtitle">{subtitle}</div>', unsafe_allow_html=True)
    st.write("")


def evidence_note(text: str) -> None:
    st.markdown(f'<div class="bc-evidence">{text}</div>', unsafe_allow_html=True)


def display_metric_row(metrics: list[tuple[str, str, str]]) -> None:
    cols = st.columns(len(metrics))
    for col, (label, value, help_text) in zip(cols, metrics):
        col.metric(label, value, help=help_text)


def show_download(relative_path: str, label: str, file_name: str | None = None, mime: str | None = None) -> bool:
    payload = read_asset(relative_path)
    if payload is None:
        st.caption(f"File not present in this installation: `{relative_path}`")
        return False
    if mime is None:
        suffix = Path(relative_path).suffix.lower()
        mime = {
            ".pdf": "application/pdf",
            ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
            ".png": "image/png",
            ".svg": "image/svg+xml",
        }.get(suffix, "application/octet-stream")
    st.download_button(
        label=label,
        data=payload,
        file_name=file_name or Path(relative_path).name,
        mime=mime,
        width="stretch",
        key=f"download_{relative_path.replace('/', '_')}",
    )
    return True


def presentation_records() -> list[dict[str, str]]:
    return [
        {
            "number": "01",
            "title": "End-to-End Data Engineering Case Study",
            "audience": "Data Engineer · Analytics Engineer",
            "focus": "Sources, Bronze/Silver/Gold, incremental ETL, data quality, Spark/Deequ, dbt, warehouses, orchestration and delivery evidence.",
            "folder": "presentations/ppt_01_technical_case_study",
            "stem": "NYC_Urban_Mobility_Technical_Case_Study_PPT_01",
        },
        {
            "number": "02",
            "title": "Business Questions, Analytical Findings & Decision Support",
            "audience": "Data Analyst · Business Analyst · Analytics Engineer",
            "focus": "Business questions, analytical methods, evidence, findings, limitations, operational implications and interview narratives.",
            "folder": "presentations/ppt_02_business_insights",
            "stem": "NYC_Urban_Mobility_Business_Insights_PPT_02",
        },
        {
            "number": "03",
            "title": "Visual Project Showcase & Executive Storytelling",
            "audience": "Portfolio reviewer · Hiring manager · Stakeholder",
            "focus": "Dashboard outputs, maps, analytics visuals, KPI summaries, validation artifacts and project delivery showcase.",
            "folder": "presentations/ppt_03_visual_showcase",
            "stem": "NYC_Urban_Mobility_Visual_Project_Showcase_PPT_03",
        },
    ]


def relative_asset_exists(relative_path: str) -> bool:
    return asset_path(relative_path).is_file()
