from __future__ import annotations

from pathlib import Path

APP_TITLE = "NYC Urban Mobility & City Services Intelligence"
APP_VERSION = "0.1.0"
PROJECT_ROOT = Path(__file__).resolve().parents[1]

STANDARD_R_RUN = Path("reports/r_analytics/2024/20261223T175147064Z")
ADVANCED_R_RUN = Path("reports/r_analytics/advanced/2024/20261223T180224389Z")

# Canonical reviewed exports used by the Streamlit analytical pages.
REVIEWED_EXPORT_ROOT = Path("docs/visualization_review/current/01_Looker_Studio/04_Data_Exports")

ANNUAL_TLC_EXPORTS = REVIEWED_EXPORT_ROOT / "Annual_TLC_2024"
Q2_INTEGRATED_EXPORTS = REVIEWED_EXPORT_ROOT / "Integrated_Q2_2024"

ANNUAL_HOURLY_FACT = ANNUAL_TLC_EXPORTS / "tlc_hourly_fact_2024.csv"
ANNUAL_ZONE_LOOKUP = ANNUAL_TLC_EXPORTS / "tlc_zone_summary_enriched_2024.csv"

Q2_311_DAILY_BOROUGH_FACT = Q2_INTEGRATED_EXPORTS / "q2_fact_311_daily_borough.csv"
Q2_TLC_ZONE_DAILY_FACT = Q2_INTEGRATED_EXPORTS / "q2_fact_tlc_zone_daily.csv"
Q2_WEATHER_DAILY_FACT = Q2_INTEGRATED_EXPORTS / "q2_fact_weather_daily.csv"
VISUALIZATION_ROOT = Path("data/exports/visualization")

EXPORT_PLATFORMS = {
    "Metabase": VISUALIZATION_ROOT / "metabase",
    "Tableau": VISUALIZATION_ROOT / "tableau",
    "Looker Studio": VISUALIZATION_ROOT / "lookerstudio",
}

ANNUAL_TRIPS = 41_155_924
ANNUAL_DAILY_OBSERVATIONS = 366
ANNUAL_HOURLY_CELLS = 8_784
GOLD_VALIDATION_PASSES = 44
SILVER_ACCEPTED = 41_155_980
SILVER_REJECTED = 13_740
OUT_OF_YEAR_EXCEPTIONS = 56


def safe_project_path(relative_path: str | Path) -> Path:
    """Resolve a project-relative path and reject paths outside the repository."""
    candidate = (PROJECT_ROOT / relative_path).resolve()
    root = PROJECT_ROOT.resolve()
    try:
        candidate.relative_to(root)
    except ValueError as exc:
        raise ValueError(f"Path is outside the project root: {relative_path}") from exc
    return candidate


def latest_export_dir(platform: str = "Metabase") -> Path | None:
    base = safe_project_path(EXPORT_PLATFORMS.get(platform, EXPORT_PLATFORMS["Metabase"]))
    if not base.is_dir():
        return None
    runs = sorted((p for p in base.iterdir() if p.is_dir()), key=lambda p: p.name, reverse=True)
    return runs[0] if runs else None


def latest_matching_file(relative_root: str | Path, pattern: str) -> Path | None:
    root = safe_project_path(relative_root)
    if not root.is_dir():
        return None
    matches = sorted(root.rglob(pattern), key=lambda p: p.stat().st_mtime, reverse=True)
    return matches[0] if matches else None
