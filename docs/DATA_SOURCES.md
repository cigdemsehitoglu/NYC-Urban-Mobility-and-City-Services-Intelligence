# Data Sources and Provenance

## Study window

2024-04-01 through 2024-06-30 inclusive. Timestamp filters use an exclusive upper bound of 2024-07-01. Time zone: `America/New_York` for NYC event timestamps.

## 1. NYC TLC — 2024 Yellow Taxi Trip Data

- Dataset page: https://data.cityofnewyork.us/Transportation/2024-Yellow-Taxi-Trip-Data/rwwi-khbc
- Socrata resource endpoint: https://data.cityofnewyork.us/resource/rwwi-khbc.json
- Dataset ID: `rwwi-khbc`
- Row meaning: one Yellow Taxi trip record.
- Selected fields: `tpep_pickup_datetime`, `pulocationid`, and only those numeric trip measures needed for aggregation (for example `trip_distance`, `fare_amount`).
- Grouped outputs: date × hour counts; date × pickup-zone counts.
- Source data dictionary / TLC information: https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page
- Taxi Zone Lookup: https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv

The NYC Open Data catalog snapshot currently describes this resource as approximately 41.2 million rows and 19 columns. Catalog metadata can change. TLC notes that trip records are submitted by authorized technology providers and that TLC does not represent that every source record is accurate.

## 2. NYC 311 — Service Requests from 2020 to Present

- Dataset page: https://data.cityofnewyork.us/Social-Services/311-Service-Requests-from-2020-to-Present/erm2-nwe9
- Socrata resource endpoint: https://data.cityofnewyork.us/resource/erm2-nwe9.json
- Dataset ID: `erm2-nwe9`
- Row meaning: one 311 service request.
- Selected fields: `created_date`, `closed_date`, `borough`, `complaint_type`.
- Grouped outputs: created date × borough counts with closed counts; top ten complaint/problem types across the study window.

NYC Open Data describes the dataset as updated daily and notes that expected values may change over time. Preserve unknown borough/category values rather than forcing them into known categories.

## 3. NOAA NCEI — Daily Summaries

- API documentation: https://www.ncei.noaa.gov/cdo-web/webservices/v2
- API base: https://www.ncei.noaa.gov/cdo-web/api/v2
- Dataset ID: `GHCND`
- Station: `GHCND:USW00094728` — NY CITY CENTRAL PARK, NY US
- Data types: `TMAX`, `TMIN`, `PRCP`
- Date window: 2024-04-01 through 2024-06-30
- Request header: `token: <NOAA_TOKEN>`
- Data endpoint: `https://www.ncei.noaa.gov/cdo-web/api/v2/data`

NOAA requires a token for CDO API access. The official documentation currently states a limit of five requests per second and 10,000 requests per day per token. This project should need only a small number of requests for one station and one 91-day window. Use the API's metric-unit option where supported and record the units in the output metadata.

## 4. Socrata query approach

The Socrata SODA / SoQL API supports selecting fields and aggregation with `GROUP BY`. Official documentation:

- SELECT: https://dev.socrata.com/docs/queries/select.html
- GROUP BY: https://dev.socrata.com/docs/queries/group.html

Use `$where` for the date window, `$select` for the aggregate expressions, `$group` for the requested grain, `$order` where needed, and a safe `$limit` only after establishing the group cardinality. Handle pagination where results can exceed the response page size.

## Provenance captured for each extraction

- Source name and public landing-page URL.
- Dataset identifier and endpoint.
- Non-secret query parameters and date window.
- Extraction timestamp and time zone.
- HTTP response status and pagination details.
- Returned row count and persisted file size.
- Hash/checksum where enabled.
- Software version / Git commit when available.
- Any changed source schema or metadata noticed during extraction.

## Licensing and attribution

Check the source-specific terms and attribution guidance at the time of publication. The 2024 Yellow Taxi catalog currently shows its license as unspecified; do not assign a license to it by assumption. Link back to the original data providers in the public README.
