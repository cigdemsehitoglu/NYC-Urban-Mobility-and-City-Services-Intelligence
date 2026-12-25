# Data and Interpretation Limitations

1. **Mode coverage:** the annual Gold model covers TLC Yellow Taxi records only, not all NYC mobility modes.
2. **Unit of observation:** one trip record is not necessarily one unique passenger or one unique person.
3. **Temporal anomalies:** 56 accepted source rows have pickup dates outside 2024. They are retained separately and excluded from 2024 facts; their existence is documented in the Gold exception output.
4. **Spatial meaning:** Gold uses `pickup_location_id`. The R package does not infer zone names or boroughs without a validated dimension join.
5. **Payment meaning:** payment-type codes are treated as source categories. The package does not hardcode code descriptions.
6. **Physical date types:** Gold currently has TIMESTAMP calendar_date in the date/daily/hourly outputs and DATE in zone/payment outputs. The extraction explicitly casts dates to DATE before aggregation/export.
7. **NULL values:** NULL pickup-location and payment-type groups are preserved. They are not silently excluded from trip totals.
8. **Financial fields:** amount sums are descriptive source aggregates. A sum divided by trip_count is not asserted as an average fare because source amount nullability may affect the denominator.
9. **Time dependence:** daily trip counts can be autocorrelated and seasonally structured. Simple group-comparison p-values are exploratory.
10. **Causal inference:** no treatment assignment, intervention indicator, or control group exists. No A/B, DiD, ITS, or causal-effect estimate is produced.
11. **Cross-domain period:** current 311 and weather integrations are Q2-only. They are not joined to annual TLC analyses in this phase.
12. **External validity:** findings describe this 2024 source population and should not automatically be generalized to other years or all city travel.
