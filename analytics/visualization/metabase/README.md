# NYC Mobility Intelligence — Metabase Open Source

**Purpose:** provide a local, self-hosted, interactive BI workspace with query builder, dashboards, drill-through and Metabot AI, without Docker or a new cloud warehouse.

## Why Metabase for this project

Metabase is useful for self-service analytics: a user can explore data with the graphical query builder or SQL, add filters to dashboards, drill into charts, and ask Metabot natural-language questions. Metabase 66 introduced dashboard-building/editing assistance in Metabot; Metabot is documented as available on every plan. AI still needs a supported provider/model. This pack uses a local SQLite analytics snapshot so the application can query the existing local Gold-derived outputs without copying the data into BigQuery.

## Data connection design

- The preparation script reads local annual Gold Parquet through DuckDB.
- It creates a **separate versioned SQLite serving snapshot** named `nyc_mobility_analytics.db`.
- Metabase connects to that SQLite file using its built-in SQLite driver. This avoids the third-party DuckDB community driver and avoids service-account credentials or BigQuery query charges.
- The original Gold/Silver Parquet files are read-only; only a derived export folder is created.
- Local Q2 311/NOAA fact tables are included only if present; their scope remains Q2 2024.

## Version and runtime

This pack targets **Metabase OSS 0.66.1**. The current JAR guide recommends Java Runtime Environment 25 and says earlier Java versions are unsupported. The project currently has Java 17, so this pack does not modify the system Java installation. `scripts/Start-Metabase.ps1 -DownloadRuntime` downloads a portable JRE 25 into the project tools folder if no suitable runtime is available, and downloads the pinned Metabase JAR. No Docker/WSL is used.

## Prepare data

```powershell
Set-Location "E:\Projects\NYC Urban Mobility & City Services Intelligence"
& "<EXTRACTED_PACK>\scripts\Prepare-Data.ps1" -ProjectRoot (Get-Location).Path
```

The output path appears in the console:
`data\exports\visualization\metabase\<UTC_RUN_ID>\`

It contains `nyc_mobility_analytics.db`, CSV review extracts and `export_manifest.json`. Validate:

```powershell
& "<EXTRACTED_PACK>\scripts\Test-Exports.ps1" -ExportDirectory "<PRINTED_OUTPUT_PATH>" -PythonExe ".venv\Scripts\python.exe"
```

## Start Metabase

```powershell
& "<EXTRACTED_PACK>\scripts\Start-Metabase.ps1" -ProjectRoot (Get-Location).Path -DownloadRuntime
```

This downloads a local Java 25 JRE and Metabase 0.66.1 JAR into `tools\metabase\` if absent, then starts the local server. It does not install system-wide software. Browser opens at `http://localhost:3000/setup`.

## Initial setup (one-time UI step)

1. Create the local Metabase admin account.
2. Add a database → **SQLite**.
3. Set the database file path to the `nyc_mobility_analytics.db` path printed by the exporter.
4. Name it `NYC Mobility Analytics — Local Gold Snapshot`.
5. Let Metabase scan tables. Use the table names described in `docs/DATA_MODEL.md`.
6. Create a collection named `NYC Mobility` and follow `docs/DASHBOARD_BLUEPRINT.md`.

The first database connection and admin setup are interactive by design; this package will not invent credentials or automate an account creation.

## AI-assisted dashboard creation (Metabot)

Metabase 66 Metabot can create/edit dashboard content from prompts. To use AI, configure a supported model provider. Recommended zero-API-bill option: run Ollama locally and set Metabase's Ollama provider URL to `http://localhost:11434/v1`. Metabase documentation requires at least a 16,384-token context window for Metabot. Model performance depends on RAM/VRAM. If Ollama is not installed, dashboards can still be built with the query builder; AI is optional.

Use `ai_prompts/METABOT_BUILD_DASHBOARDS.md` after connecting the SQLite database. Ask Metabot to create pages using existing fields and require it to show SQL for review. AI must not be allowed to write or alter source data.

## Dashboards and business questions

- Executive Overview: total trips, trend, scale and top zones.
- Demand Rhythm: daily/monthly/hourly patterns.
- Zone Concentration: top pickup zones, zone-month mix.
- City Services Context: Q2 311 and NOAA descriptive analysis.
- Experimentation Lab: synthetic A/B simulation, baseline-adjusted result, p-value, MDE and power diagnostics.
- Data Quality & Provenance: Gold/Silver reconciliation and data caveats.

## Costs, privacy and limitations

- Metabase Open Source is self-hosted; no Metabase Cloud subscription is required for local use. Your computer and runtime consume electricity/storage.
- Local Ollama avoids provider-token billing but consumes local compute and memory. Hosted AI providers may charge.
- No BigQuery service account is created or used by this pack.
- Do not expose port 3000 to the public internet. Keep local-only access unless you intentionally configure secure hosting.
- SQLite is a serving snapshot. Re-run the export to create a new version; do not overwrite the old DB while Metabase is connected. Point Metabase to the new version after reviewing QA.
- CSV uploads in Metabase require a supported writable database configured for uploads; this pack does not enable uploads. It uses a prebuilt SQLite source snapshot instead.

## Acceptance criteria

- SQLite export passes `PRAGMA integrity_check`.
- Export manifest hashes verify.
- Gold totals and scope match the validated source.
- Metabase connects to the intended SQLite snapshot.
- Each dashboard uses documented metrics/grain.
- Metabot-generated SQL is reviewed before saving.
- A/B page is marked simulation only.
