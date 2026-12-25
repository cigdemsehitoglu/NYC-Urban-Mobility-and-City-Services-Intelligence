# Business Communication | Insight Presentation

## Navigation group

The Streamlit sidebar adds a new `BUSINESS COMMUNICATION` group with seven pages:

1. Executive Portfolio Brief
2. Business Casebook
3. Questions & Answers Library
4. Visual Evidence Library
5. Dashboards & BI Products
6. Presentations & Project Documentation
7. Interview Studio

## Presentation asset locations

- `streamlit_app/assets/presentations/ppt_01_technical_case_study/`
- `streamlit_app/assets/presentations/ppt_02_business_insights/`
- `streamlit_app/assets/presentations/ppt_03_visual_showcase/`

Each folder contains one PPTX and one PDF. The page offers both formats for download.

## Visual library

A 38-item visual catalogue is packaged under `streamlit_app/assets/visual_library/` and indexed by `content/visual_catalog.json`. It includes seven Looker Studio page screenshots, two Tableau PNG previews and two Tableau SVG exports, annual/advanced R analytics charts, statistical-analysis visuals and time-series diagnostics.

## Question & answer contract

The page reads the canonical 155-question catalogue and adds a structured answer for each question. Every response contains:

- One direct explanatory paragraph.
- Five numbered explanation / validation steps.
- Evidence paths.
- A limitation or open issue.
- An interview-style takeaway.

The answer library is deterministic and evidence-bound. It is not an LLM-powered chatbot. Unsupported points remain labelled `Not yet evidenced`; unresolved issues remain `Investigation required`.

## Current status boundaries

- Annual TLC 2024 (41,155,924 Gold analytical trips) is distinct from Q2 integrated Gold (22,285 rows across seven tables).
- A/B is an experimental-design simulation, not a live field experiment.
- Looker Studio and Tableau are existing reporting products; Streamlit provides the explanatory portfolio layer.
- Metabase is represented as a local export package; no public live Metabase server is asserted.
- Jira/Confluence artifacts are prepared/import-ready; external issue creation and page publication are not asserted.
- Airflow, Docker, Kubernetes and GitHub Actions status follows the latest local evidence and is not presented as live production execution.
