# NYC Mobility Intelligence — Tableau Public

**Purpose:** create a polished, portfolio-ready interactive Tableau story using the validated 2024 NYC Yellow Taxi Gold aggregates and separately scoped Q2 city-service/weather facts.

## Why Tableau Public

Tableau Public is a free platform for creating and publicly sharing visualizations. Its drag-and-drop authoring and large public gallery make it useful for a visual portfolio. Published vizzes and underlying workbook data are public; this is not a private BI workspace. Public workbooks are limited to 15 million rows, and published data uses extracts rather than live database connections. Our annual zone-day extract has 84,922 rows, comfortably below that workbook row limit.

## What the work should show

- Demand scale and month-to-month pattern in 2024 Yellow Taxi records.
- Hourly and daily activity rhythms.
- Zone concentration and zone/month mix.
- Q2 2024 city-service and weather context without causal statements.
- An experimentation story that clearly labels its 5% treatment as synthetic simulation.

The purpose is to demonstrate analytical storytelling: “what does this data show, what does it not show, and what would a decision-maker examine next?” It is not to imply every chart proves an operational intervention worked.

## Prepare the data

Use the same local Gold-to-CSV preparation pipeline as the project. PowerShell 5.1:

```powershell
Set-Location "E:\Projects\NYC Urban Mobility & City Services Intelligence"
& "<EXTRACTED_PACK>\scripts\Prepare-Data.ps1" -ProjectRoot (Get-Location).Path
```

Output:
`data\exports\visualization\tableau\<UTC_RUN_ID>\`

Validate the exported files:

```powershell
& "<EXTRACTED_PACK>\scripts\Test-Exports.ps1" -ExportDirectory "<PRINTED_OUTPUT_PATH>" -PythonExe ".venv\Scripts\python.exe"
```

## Build the workbook with minimum repetitive work

1. Install/open [Tableau Public](https://public.tableau.com/app/discover) or use its web authoring.
2. Connect to the prepared `tlc_zone_day_2024.csv` or the aggregate CSVs. Use one data source per grain; do not join daily and zone-day facts without a defined relationship.
3. Use `docs/WORKBOOK_BLUEPRINT.md` to create sheets and dashboards.
4. Use `docs/CALCULATED_FIELDS.md` for calculations. AI prompts in `ai_prompts/` can generate captions, check calculated fields and critique screenshots.
5. Save a local workbook copy first. Only publish after a data/privacy review.

## Public-data warning

Anything published to Tableau Public is viewable by anyone and can be downloaded/explored. Publish only curated, public-source aggregates. Do not publish raw trip-level records, credentials, key material, internal validation details that reveal security configuration, or private project files. The package exports aggregated zone-day facts, not the original row-level accepted Silver files.

## Why the map needs an official spatial join

`pickup_location_id` is a TLC identifier, not a latitude/longitude. For a true zone polygon map, download the official TLC taxi-zone shapefile/lookup and join its `LocationID` to the Gold `pickup_location_id`. The official TLC user guide describes taxi-zone lookup/shapefile resources; NYC Open Data lists zone, location ID and borough. Do not invent centroids or map numeric IDs as coordinates. The package includes an optional source link and join checklist.

## Dashboard story

1. **The scale:** 41.16M accepted 2024 trips; daily and monthly trend.
2. **The rhythm:** day/hour patterns and time-of-year changes.
3. **The geography:** where recorded pickups concentrate; show ID and name only after verified lookup.
4. **The context:** Q2 311 and weather, carefully scoped.
5. **The experiment:** simulated design, MDE and power; not a live trial.

## Acceptance criteria

- Main annual extracts pass SHA-256 and row-count QA.
- The annual `trip_count` total reconciles to 41,155,924.
- No Q2 chart is labeled as a full-year trend.
- Zone IDs are not used as coordinates.
- Payment codes stay raw until mapped to the official dictionary.
- Amount sum is not called profit/revenue.
- A/B story visibly states simulation only.
- Public publish checklist is completed.
