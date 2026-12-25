# Tableau calculated-field recipes

Create only when the named source fields are present. Verify field types first.

| Name | Formula | Meaning / caution |
|---|---|---|
| Annual Trips | `SUM([trip_count])` | Valid on zone-day or zone summary; do not combine duplicates across different grains. |
| Active Zone Count | `COUNTD([pickup_location_id])` | Null ID excluded; report the documented 263 non-null IDs. |
| Active Days | `COUNTD([calendar_date])` | On zone-day source, reflects days with a row; compare with zero-fill audit. |
| Month | `DATETRUNC('month', [calendar_date])` | Use for date-grain facts. |
| Annual Trip Share | `SUM([trip_count]) / TOTAL(SUM([trip_count]))` | Table calculation; set compute using pickup zone and verify totals sum to 100%. |
| Zone Daily Average | `SUM([trip_count]) / 366` | Calendar-day average, not active-day average. Use 366 for 2024 only. |

Do not create an average amount by dividing `total_amount_sum` by trip_count unless the denominator/null treatment is verified. Keep payment code raw until an official dictionary is joined. Use a separate data source/relationship for each fact grain.
