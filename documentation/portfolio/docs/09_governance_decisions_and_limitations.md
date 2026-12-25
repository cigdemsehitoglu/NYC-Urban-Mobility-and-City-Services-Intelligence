# Governance, Architecture Decisions, and Limitations

## Decision log

| ID | Decision | Rationale | Consequence |
|---|---|---|---|
| ADR-001 | Keep annual TLC Gold separate from Q2 integrated Gold | Avoid mixing full-year TLC with Q2-only 311/NOAA | Different subject areas and declared date scopes |
| ADR-002 | Retain DuckDB and Spark Silver implementations | Independent parity and implementation evidence | More validation evidence without duplicating downstream analytics |
| ADR-003 | Use Deequ for annual Spark constraints | Spark-specific quality contracts were completed and passed | 12 monthly reports; 384 constraint applications |
| ADR-004 | Do not add Pandera/GX/Soda without a concrete unmet boundary | Existing validation coverage is already broad | Avoid redundant tools and false complexity |
| ADR-005 | Do not add scikit-learn without a defined ML decision | Current deliverables are descriptive/statistical and quality-focused | Avoid an artificial model solely for technology count |
| ADR-006 | Snowflake is intended primary; BigQuery is comparative | Demonstrate warehouse portability while preserving accurate evidence | Record each target's actual execution status separately |
| ADR-007 | Keep Power BI as final presentation layer | Separate analytical engineering from BI consumption | Dashboard build remains pending |
| ADR-008 | Avoid automatic removal of negative fare anomalies | Source and business context need review | Retain, profile, and explain rather than indiscriminately filter |
| ADR-009 | 311 closure analysis follows creation cohort | Same-day closure is not a complete measure of resolution | Metric definitions must state cohort and observation window |

## Data limitations

- TLC source records are trip-level observational records and may contain source-origin anomalies.
- Raw payment codes should not be given semantic labels without a validated code dictionary.
- Zone identifiers represent spatial lookup codes; they are not themselves a causal explanation of demand.
- 311 records describe reported requests and service workflows, not a complete census of all city problems.
- NOAA station observations are a spatially limited weather proxy and should not be generalized to every NYC neighborhood.
- Q2-only 311 and weather inputs constrain the integrated analysis to Q2.

## Statistical limitations

- Observational associations do not establish causation.
- Time-series residual autocorrelation remains after the current OLS specification.
- Heteroskedasticity diagnostics indicate that constant variance assumptions are questionable.
- HAC standard errors address a specified covariance issue but do not cure model misspecification.
- No A/B test or randomized experiment has been run. Future experiments would need a defined intervention, unit of assignment, treatment/control, outcome, guardrails, and power calculation.

## Reproducibility and security

- Retain timestamped input snapshots, report folders, validation JSON/CSV files, and SHA-256 manifests.
- Keep credentials outside the repository and out of README files, CSV exports, screenshots, and Confluence pages.
- No `.p8`, `.dpapi`, access token, password, or private credential should enter Git.
- Keep validation logs separate by target and run ID.
