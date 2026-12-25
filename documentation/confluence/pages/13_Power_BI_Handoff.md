# Power BI Handoff — Planned Final Phase

Power BI has not yet been implemented. This page defines the intended semantic/report scope, not a completed dashboard.

## Recommended report pages

1. **Executive Overview:** annual TLC only; headline trip volumes and time coverage.
2. **Temporal Mobility:** daily, weekday, hourly, and monthly patterns.
3. **Zone Activity & Concentration:** pickup-zone counts, known zone coverage, top-N shares.
4. **Payment Mix:** raw payment codes clearly identified until a verified dictionary is applied.
5. **Q2 City Services & Weather:** Q2-only 311 and NOAA descriptive view; non-causal wording.
6. **Data Quality & Lineage:** raw/accepted/rejected/out-of-scope populations and quality results.
7. **Technical Validation:** dbt test evidence and per-target status.

## Questions answered

- What does annual 2024 taxi demand look like?
- When and where is activity concentrated?
- How do Q2 taxi, 311, and weather aggregates align descriptively?
- How much data passed/rejected validation?
- Which warehouse validation stages have actually passed?

## Acceptance criteria

- Every report page identifies data period and grain.
- Annual TLC and Q2 integrated subject areas remain separate.
- All main totals reconcile to Gold facts.
- Definitions, units, source, and data-quality caveats are available in tooltips or info pages.
- Payment codes are not semantically relabeled without a verified dictionary.
- Q2 weather/311 associations are not represented as causal effects.
- PBIX, screenshots, measure dictionary, and refresh/run instructions are added to the evidence register after review.
