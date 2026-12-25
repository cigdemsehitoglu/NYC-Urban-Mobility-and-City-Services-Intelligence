# NYC Mobility Intelligence — Google Data Studio (formerly Looker Studio)

**Purpose:** build a low-code, executive-friendly set of interactive dashboards from the project's validated local Gold data, with optional direct BigQuery pages for the existing Q2 marts.

## Why this tool belongs in this project

Google Data Studio (the current Google documentation branding; formerly Looker Studio) is a browser-based, drag-and-drop reporting tool. It supports scorecards, time-series charts, tables, geo charts, filters, date controls, text annotations and connectors for BigQuery, Google Sheets and CSV file uploads. CSV upload is documented as free. This makes it the quickest route to a shareable management dashboard without building a custom app.

## What questions the dashboard should answer

1. **How much Yellow Taxi activity did the accepted 2024 Gold dataset record?** Use annual trips, average daily trips, monthly trend and daily volatility.
2. **When is recorded activity concentrated?** Use daily, monthly, weekday and hourly views where the underlying fact supports those fields.
3. **Which pickup zones contribute most?** Rank zones and show concentration. A numeric `pickup_location_id` is an identifier, not a coordinate or polygon; do not put it on a geographic map as though it were latitude/longitude.
4. **How does activity differ across city services and weather?** Keep the 311 and NOAA page explicitly scoped to Q2 2024.
5. **What did the experimentation work establish?** Show the historical-data A/B simulation, power curve and limitations with a permanent “SIMULATION ONLY — NOT A LIVE FIELD EXPERIMENT” label.

## Why these visualizations are meaningful

- **Scorecards** establish scale before readers interpret changes.
- **Daily line + monthly columns** reveal short-term volatility and seasonality without implying a cause.
- **Zone ranking + zone-by-month heatmap** reveal demand concentration and changing zone mix; they are more honest than a map built from IDs.
- **Q2 311 and weather panels** provide descriptive city-context, but cannot prove weather caused demand or service changes.
- **A/B curve** communicates detectable-effect limits; it is not a policy impact chart.

## Folder contents

- `docs/`: dashboard blueprint, metric dictionary, data lineage, AI workflow, QA/privacy/cost notes, BigQuery optional connection.
- `ai_prompts/`: copy/paste prompts to generate chart plans, calculated fields, narrative and review checklists with an AI assistant.
- `sql/`: BigQuery mart inventory/preview queries; they do not create or modify warehouse objects.
- `src/prepare_visualization_data.py`: reads local annual Gold and optional local Q2 Gold using DuckDB; creates clean UTF-8 CSVs.
- `scripts/Prepare-Data.ps1`: PowerShell 5.1 launcher using the project's `.venv`.
- `scripts/Test-Exports.ps1`: verifies output hashes and input QA.

## Prepare data (one command)

Extract the ZIP anywhere. In PowerShell 5.1:

```powershell
Set-Location "E:\Projects\NYC Urban Mobility & City Services Intelligence"
& "<EXTRACTED_PACK>\scripts\Prepare-Data.ps1" -ProjectRoot (Get-Location).Path
```

Or from the extracted pack folder:

```powershell
.\scripts\Prepare-Data.ps1 -ProjectRoot "E:\Projects\NYC Urban Mobility & City Services Intelligence"
```

The default output is a unique run folder under:
`data\exports\visualization\lookerstudio\<UTC_RUN_ID>\`

After preparation, the Python script prints the exact path. Validate it:

```powershell
.\scripts\Test-Exports.ps1 -ExportDirectory "<PRINTED_OUTPUT_PATH>" -PythonExe "E:\Projects\NYC Urban Mobility & City Services Intelligence\.venv\Scripts\python.exe"
```

## Connect to Data Studio

1. Open [Google Data Studio](https://lookerstudio.google.com/) and create a blank report.
2. Add a data source → **File Upload** (if enabled for your account) → upload one curated CSV at a time. Use `tlc_daily_kpi_2024.csv`, `tlc_monthly_kpi_2024.csv`, `tlc_zone_summary_2024.csv`, `tlc_zone_monthly_2024.csv`, and `tlc_zone_day_2024.csv` as the main annual sources.
3. Name each source with the run ID and mark the data scope as `Annual TLC Gold — 2024`.
4. Build pages using `docs/DASHBOARD_BLUEPRINT.md` and the AI prompts. Keep a single date-range control only on daily-grain sources.
5. Add Q2 facts as separate sources only when the CSVs exist in the export manifest. Label all relevant charts `Q2 2024`.
6. Keep the A/B simulation on its own page and display the simulation-only banner.

**CSV refresh warning:** Data Studio's CSV dataset workflow appends new files/rows; it does not merge or de-duplicate them. Do not upload a full refreshed snapshot as an additional file to the same dataset. Create a new versioned dataset/data source or use the documented replacement/rebuild workflow. Data Studio CSV upload has a 100 MB per-dataset file limit and a 2 GB total storage quota in the current documentation; account UI availability may be gradual.

## Optional BigQuery connection (not required for the local TLC dashboard)

Existing BigQuery project: `nyc-mobility-intel-2026`; dataset: `dbt_marts`; existing marts: `mart_daily_mobility_weather` (91 rows), `mart_borough_311_service` (545 rows), `mart_zone_activity_quarterly` (261 rows). Use `sql/bigquery/` to inspect and preview. Connecting to BigQuery can incur query charges under the billing project; no zero-cost guarantee is made. No service-account key is required for the local CSV approach.

## Public sharing and privacy

A report shared with other people may expose the connected data source. Use only the already aggregated, public-source project outputs. Never upload credentials, private keys, DPAPI files, raw trip-level Parquet, or personal data. Review Data Studio sharing controls before publishing.

## AI-assisted workflow

Use the prompt files with ChatGPT or another approved assistant to generate a page layout, formulas and insight narrative. AI prompts speed up the design; they do not create or publish the report automatically. Verify every generated formula against `docs/METRIC_DICTIONARY.md` and the exported data.

## Acceptance criteria

- All required CSVs pass hash/row-count validation.
- Annual total is 41,155,924 and date coverage is 366 days.
- The zone report has 263 distinct non-null pickup IDs; null grouping is preserved if present.
- Q2 charts visibly say Q2 2024.
- No chart interprets ID as a coordinate or amount sum as profit.
- A/B charts say simulation only.
- Source and retrieval date are stated on each dashboard page.
