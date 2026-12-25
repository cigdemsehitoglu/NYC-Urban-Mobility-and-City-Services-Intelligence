# Power BI — Final Phase Handoff (Not Yet Implemented)

## Status

Power BI is the planned final project phase. No dashboard implementation is claimed as complete in this documentation snapshot.

## Recommended semantic model boundary

Use the annual TLC Gold subject area and the Q2 integrated subject area as separately labeled analytical domains. Do not create relationships that make Q2-only 311/weather facts appear annual.

### Candidate report pages

1. **Executive Overview** — annual trips, daily trend, monthly distribution, clear date scope.
2. **Temporal Mobility** — daily, weekday, hour, and month patterns; include definitions and filters.
3. **Zone Activity & Concentration** — pickup-zone ranking and concentration; show unknown/unmapped coverage.
4. **Payment Mix** — raw payment-code distributions with a clear “code not decoded” label until dictionary validation is complete.
5. **Q2 City Services & Weather** — Q2-only view aligning taxi aggregates, 311 borough/day metrics, and NOAA station observations; explicitly state descriptive, non-causal interpretation.
6. **Data Quality & Lineage** — raw/accepted/rejected/out-of-scope counts, monthly coverage, source dates, quality status.
7. **Technical Validation** — dbt model counts, BigQuery test results, Snowflake connection/parse status with execution boundaries.

## Suggested measures to implement only after model validation

- Total Trips = sum of trip-count measure in the selected fact grain.
- Daily Average Trips = average daily trip count within the selected date filter.
- Weekend / Weekday Trips = filtered aggregates with clearly defined weekday logic.
- Top-N Zone Share = selected top-N zone trips divided by all trips in the same selected scope.
- Q2 311 Requests = sum of Q2 borough/day request count.
- Q2 Precipitation / Temperature = station-level daily measures, with the NOAA station scope visible.
- Accepted / Rejected / Out-of-scope rows = quality measures sourced from the validation inventory, not inferred from dashboard facts.

Measure names and DAX should be finalized against actual model column names during the BI phase; do not copy placeholder measures into a production model without that check.

## Acceptance criteria

- Each page states its date window and fact grain.
- Q2-only visuals cannot be filtered as if they have full-year 311/weather coverage.
- Tooltips expose metric definitions and units.
- Payment codes remain raw unless the mapping is validated.
- Data-quality counts reconcile with the documented pipeline populations.
- Dashboard totals reconcile with Gold table totals for equivalent filters.
- Screenshots and PBIX metadata are added to the evidence register after implementation.
