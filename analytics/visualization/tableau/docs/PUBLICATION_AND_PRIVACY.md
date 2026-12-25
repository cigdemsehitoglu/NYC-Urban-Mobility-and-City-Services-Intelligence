# Tableau Public publication and privacy checklist

- Tableau Public is public. Published vizzes and underlying workbook data are accessible online and can be downloaded/explored.
- Public workbooks use extracts rather than live connections. Published data refresh is limited.
- Tableau Public's documented workbook size limit is 15 million rows; this project’s 84,922-row zone-day fact is below it.
- Publish only derived aggregates and public-source data. Never publish raw accepted trip-level Silver Parquet, credential files, DPAPI blobs, private keys, Snowflake profiles, or internal account details.
- Review tooltips, hidden sheets, data source tabs and workbook download settings before publishing.
- Add source, scope, refresh timestamp and interpretation notes to the workbook.
- A public map requires the official Taxi Zone shapefile; record source and join key `LocationID`.
