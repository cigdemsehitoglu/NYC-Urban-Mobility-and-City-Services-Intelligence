# Data, Method, and Platform Limitations

1. **Yellow Taxi is not all traffic.** The TLC source represents Yellow Taxi trips, not private vehicles, buses, subways, Green Taxis, all for-hire vehicles, or all city mobility.
2. **Aggregated extraction limits record-level checks.** The project downloads grouped results, not every trip or 311 request. It cannot claim full row-level profiling of source archives.
3. **TLC source quality is not guaranteed.** TLC describes the trip records as provider-submitted data and does not warrant every record's accuracy.
4. **311 is a service-request dataset.** It reflects requests directed to specific agencies, not all resident needs, all incidents, or a direct measure of service quality.
5. **311 categories and values change.** Problem categories, borough values, and metadata can change; preserve unknowns and record source snapshots.
6. **Top-ten category output is not a time series.** A full-period top-ten aggregate cannot support daily trends by complaint type.
7. **One NOAA station is a proxy.** Central Park observations do not represent the weather at every borough or taxi zone.
8. **Weather and taxi associations are observational.** Correlation does not establish that weather caused demand changes.
9. **Historical window is short.** Ninety-one days is adequate for an MVP demonstration but not a full seasonal or annual model.
10. **Model target is narrow.** The model predicts an hourly Yellow Taxi count, not total transport demand or city traffic.
11. **Weather feature availability.** Observed weather is retrospective. Operational future predictions need forecasts available at prediction time.
12. **Source-side aggregation still scans remotely.** Small local files do not imply that the source platform performed only a small amount of computation.
13. **BigQuery Sandbox is temporary and constrained.** Recheck current official limits; tables/views may expire and DML is unavailable in the Sandbox.
14. **Source licensing requires review.** The current TLC 2024 Yellow Taxi catalog snapshot lists the license as unspecified. Do not state that every source has the same license.
15. **Spark is local.** The project uses single-machine PySpark, not a distributed cluster deployment.
