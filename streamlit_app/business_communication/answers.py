from __future__ import annotations

from typing import Any

# The answer library is deliberately evidence-bound. Unresolved questions are labelled rather
# than completed with invented numbers or assumed platform behaviour.

CATEGORY_GUIDES: dict[str, dict[str, Any]] = {
    "A. Project overview and scope": {
        "summary": (
            "The project combines an annual 2024 TLC Yellow Taxi engineering and mobility-analysis scope "
            "with a separate 91-day Q2 2024 integrated study that aligns TLC, NYC 311 and one NOAA station. "
            "It demonstrates end-to-end engineering, analytical reasoning, validation and stakeholder-facing reporting."
        ),
        "steps": [
            "State the business question and the analytical population before quoting a metric.",
            "Separate annual TLC facts from Q2 integrated facts; they use different dates and table grains.",
            "Identify the delivered artifact: data product, test report, analysis output, dashboard export or documentation pack.",
            "Use a dated execution report to distinguish implemented, executed and validated work from prepared or planned work.",
            "Close with the decision supported by the evidence and the limitations that remain."
        ],
        "evidence": ["README.md", "README_DETAILED.md", "docs/streamlit/IMPLEMENTATION_STATUS.md", "reports/"],
        "caveat": "A file, configuration or design is not proof of a live operational deployment.",
    },
    "B. Sources, provenance, and data definitions": {
        "summary": (
            "The core study uses TLC Yellow Taxi trip data, NYC Open Data 311 service requests and NOAA daily weather "
            "observations from station GHCND:USW00094728. Each source has its own publisher, period, grain and field semantics; "
            "the Q2 integration aligns these datasets on the 91 calendar dates from 1 April through 30 June 2024."
        ),
        "steps": [
            "Record the publisher, official dataset identifier or station ID and the retrieval/source manifest.",
            "Confirm the source time coverage and the date filter applied to the analytical output.",
            "Describe the grain and business key before joining or aggregating records.",
            "Define important fields using the source dictionary; retain raw codes when their meaning is not verified.",
            "Trace the displayed output back to its source manifest, schema, checksum or export manifest."
        ],
        "evidence": ["docs/DATA_SOURCES.md", "docs/DATA_DICTIONARY.md", "config/project.yaml", "data/exports/visualization/*/export_manifest.json"],
        "caveat": "The NOAA comparison uses one station and is not borough-level weather coverage. EPA AQI findings are not part of the validated core dataset.",
    },
    "C. Annual TLC ingestion and the 41-million-record pipeline": {
        "summary": (
            "The recorded annual workflow processed 12 monthly TLC files: 41,169,720 input rows, 41,155,980 accepted rows "
            "and 13,740 rejected rows. The active incremental Silver implementation uses DuckDB and PyArrow with Parquet outputs, "
            "separate accepted/rejected datasets, manifests and recovery-oriented checks."
        ),
        "steps": [
            "Inventory the twelve monthly inputs and record their paths, sizes, schemas and checksums.",
            "Apply the documented acceptance and transformation rules with explicit runtime configuration.",
            "Write accepted and rejected records separately so rejected rows remain inspectable.",
            "Use source fingerprints and run manifests to detect unchanged inputs and support controlled reprocessing.",
            "Reconcile counts and verify output integrity; attach the exact run report rather than relying on a README statement."
        ],
        "evidence": ["scripts/etl/tlc_incremental_pipeline.py", "data/silver/tlc/", "reports/spark/incremental_pipeline/", "reports/"],
        "caveat": "The 41,155,924 annual Gold analysis population is distinct from the Silver accepted count; 56 accepted rows fall outside the annual 2024 Gold date window.",
    },
    "D. Gold, dbt, and analytical modeling": {
        "summary": (
            "The integrated Q2 Gold layer contains seven datasets with 22,285 rows across 91 days. The dbt project contains "
            "seven sources and fourteen models: seven staging, four intermediate and three mart models. Annual TLC Gold is a "
            "separate 2024 analytical product and must not be conflated with the Q2 integrated inventory."
        ),
        "steps": [
            "Declare the grain of each dimension, fact and mart before interpreting row counts.",
            "Keep date, borough and taxi-zone dimensions conformed to the Q2 facts they serve.",
            "Use staging models for consistent source typing and naming, intermediate models for enrichment, and marts for stakeholder questions.",
            "Run the relevant dbt tests for the selected adapter and preserve compile/test/run artifacts separately.",
            "Compare platform results at the level actually checked: row counts are not full row-value parity."
        ],
        "evidence": ["dbt/models/", "dbt/target/manifest.json", "reports/warehouse_validation/", "data/gold/nyc_mobility_services_q2_2024/"],
        "caveat": "A dbt test is not a dbt run or build; state the target, command and execution date for every validation claim.",
    },
    "E. Data quality, observability, and reconciliation": {
        "summary": (
            "The project checks schema and type validity, completeness, duplicate/grain integrity, referential integrity, "
            "temporal coverage, geographic handling, business rules, source-to-target reconciliation and Parquet integrity. "
            "Annual Deequ evidence records 12/12 monthly runs and 384 constraints with zero failed constraints. Several source and scope questions remain explicitly under investigation."
        ),
        "steps": [
            "Name the quality dimension and the expected contract, including table grain and date scope.",
            "Show the observed value, affected population and status such as PASS, SOURCE_REVIEW or UNDER_INVESTIGATION.",
            "Distinguish source anomalies from transformation defects by comparing source, Bronze, Silver and Gold evidence.",
            "Use row counts, checksums, keys and value-level reconciliation for the claim each test can actually support.",
            "Keep unresolved exceptions visible with a next diagnostic step; never convert unknown causes into a passing result."
        ],
        "evidence": ["docs/advanced_data_quality/", "reports/spark/deequ/", "data/gold/nyc_mobility_services_q2_2024/gold_validation.json", "reports/warehouse_validation/"],
        "caveat": "The 56-row Silver-to-annual-Gold difference and source negative AVG_FARE values require scope/source interpretation; their presence alone does not prove a downstream defect.",
    },
    "F. Geographic and mobility intelligence": {
        "summary": (
            "Annual mobility analysis covers 41,155,924 in-scope trips across 366 days and 8,784 date-hour cells. "
            "The leading pickup ID is 132 with 1,989,261 trips; the top 20 known pickup IDs represent 62.35% of the annual "
            "analytical population. These are recorded pickup-ID concentration measures, not population-normalized neighborhood demand."
        ),
        "steps": [
            "Define whether a measure counts trips, distinct active dates, calendar-day averages or a share of total trips.",
            "Keep known pickup IDs separate from unknown, EWR and other special/external geography where appropriate.",
            "Use stable zone-to-borough reference mappings and display unmatched or special IDs explicitly.",
            "Compare weekday, weekend, month and hour patterns using the appropriate denominator and date grain.",
            "Flag small samples and avoid translating zone concentration into resident demand or causal explanations."
        ],
        "evidence": ["reports/r_analytics/2024/", "reports/r_analytics/advanced/2024/", "data/exports/visualization/*/tlc_zone_summary_enriched_2024.csv"],
        "caveat": "HHI, Gini and top-zone shares describe concentration across known pickup IDs; they are not population-adjusted demand rates.",
    },
    "G. Trip economics and payment intelligence": {
        "summary": (
            "The annual economics outputs summarize recorded trip amount, recorded distance, fare/tip components and raw payment-type codes. "
            "The zone metric labelled total recorded amount per mile is calculated as summed total amount divided by summed trip distance; "
            "it is neither fare per mile nor profit or driver net earnings."
        ),
        "steps": [
            "Identify the amount component and distance denominator used by the displayed metric.",
            "Aggregate numerator and denominator at the same zone/date or monthly grain before calculating a ratio.",
            "Keep raw payment codes when the source dictionary does not confirm a human-readable interpretation.",
            "Inspect airport/special zones, rate codes, tolls, surcharges and denominator size before explaining an outlier.",
            "Display sample size and low-volume warnings rather than ranking unstable ratios without context."
        ],
        "evidence": ["reports/r_analytics/2024/20261223T175147064Z/payment_type_mix.csv", "reports/r_analytics/advanced/2024/20261223T180224389Z/zone_annual_with_reference_names.csv", "analytics/visualization/tableau/docs/METRIC_DICTIONARY.md"],
        "caveat": "A recorded gross amount metric does not represent cost, net revenue, profit or driver earnings.",
    },
    "H. 311 municipal service intelligence": {
        "summary": (
            "The available Q2 Gold 311 fact is aggregated by date and borough and contains 545 rows. The export records 857,940 total "
            "requests and 839,866 closed requests, equivalent to a weighted closure share of about 97.89% for the exported Q2 cohort. "
            "The available aggregate does not contain complaint-category detail."
        ),
        "steps": [
            "State the Q2 window and whether the measure is grouped by request creation date or closure date.",
            "Aggregate total and closed requests over the same date-by-borough population.",
            "Calculate a weighted closure share as total closed requests divided by total requests, not as an unweighted average of borough rates.",
            "Use borough comparisons only with the same period and denominator definitions.",
            "Add complaint category, population denominators and time-to-close fields before making category or service-performance claims."
        ],
        "evidence": ["data/exports/visualization/lookerstudio/20261224T083558Z/q2_fact_311_daily_borough.csv", "data/gold/nyc_mobility_services_q2_2024/fact_311_daily_borough.parquet"],
        "caveat": "The current Gold aggregate does not support complaint-category ranking or time-to-close analysis; closure share is not a same-day closure rate.",
    },
    "I. Weather and environmental context": {
        "summary": (
            "The Q2 weather comparison uses NOAA station GHCND:USW00094728 and 91 daily observations. The supplied Q2 weather export "
            "contains 236.1 mm total precipitation, an average of about 2.59 mm/day and average daily maximum temperature of about 22.83°C. "
            "Aligned descriptive relationships are exploratory and do not establish weather causality."
        ),
        "steps": [
            "Identify the NOAA station and the exact 91-day Q2 date range.",
            "Join daily weather and mobility/service facts on the normalized calendar date and confirm all aligned observations.",
            "Label precipitation totals separately from mean daily precipitation and show units on every chart.",
            "Use correlation and adjusted models as descriptive/associational evidence with sample size and diagnostics.",
            "For citywide or AQI conclusions, add multiple weather stations or validated EPA sites, measurement duration and aggregation rules."
        ],
        "evidence": ["data/exports/visualization/lookerstudio/20261224T083558Z/q2_fact_weather_daily.csv", "data/exports/visualization/lookerstudio/20261224T083558Z/q2_fact_tlc_daily.csv", "docs/LIMITATIONS.md"],
        "caveat": "A single NOAA station is not a citywide microclimate network; EPA AQI/pollutant findings are not validated in this project scope.",
    },
    "J. Statistical and time-series research": {
        "summary": (
            "The evidence includes descriptive distribution analysis, weekday/weekend comparisons, month-adjusted HAC regression, "
            "residual diagnostics, weekly decomposition, autocorrelation diagnostics and rolling-origin time-series model comparison. "
            "The best recorded rolling-origin model by pooled MAE is Weekday_ARIMA_Errors at approximately 8,995 trips, evaluated over 42 validation days in six folds."
        ),
        "steps": [
            "Define the unit of observation, sample size, analysis window and outcome before selecting a test.",
            "Select a method for the question and data properties; do not imply that every candidate method was executed.",
            "Report effect size and uncertainty alongside the test statistic and p-value where available.",
            "Review dependence, heteroskedasticity, residual structure and chronological validation for time-series models.",
            "Separate descriptive, associational and predictive findings from causal claims; label the A/B work as simulation."
        ],
        "evidence": ["reports/r_analytics/2024/", "reports/r_analytics/advanced/2024/", "reports/statistical_analysis/", "reports/time_series/"],
        "caveat": "The annual daily series is observational. The A/B treatment was synthetic and is not a live randomized intervention.",
    },
    "K. Snowflake, BigQuery, and delivery engineering": {
        "summary": (
            "Cloud and delivery work is documented at different evidence levels. Snowflake has seven Q2 Landing tables with 22,285 rows "
            "and 7/7 SHA-256 round-trip checks. BigQuery has a limited Sandbox validation record, including a later test-only 35/35 pass; "
            "Airflow, Docker and Kubernetes definitions were statically validated, not shown as live production services."
        ),
        "steps": [
            "Separate Snowflake execution evidence from BigQuery Sandbox test-only evidence and from local static checks.",
            "Quote the exact run, command, target and date for every warehouse result.",
            "Describe checksum and reconciliation outcomes at the level tested; do not equate row-count parity with value parity.",
            "Label Airflow DAG, Dockerfile and Kubernetes manifest checks as static/preflight when no scheduler, image or live Job run exists.",
            "Keep GitHub-hosted CI, cloud object storage and remote publication as pending unless a remote run or service artifact is available."
        ],
        "evidence": ["reports/warehouse_validation/snowflake/", "reports/warehouse_validation/bigquery/", "orchestration/", "docker/", "kubernetes/"],
        "caveat": "Snowflake–BigQuery complete row-value parity, live Airflow runtime, Docker image release, live kind execution and GitHub-hosted workflow execution are not established by static artifacts alone.",
    },
    "L. Interpretation and responsible reporting": {
        "summary": (
            "A defensible project answer states what the metric represents, which population and period it covers, how it was calculated, "
            "and what inference is not supported. This project deliberately separates annual TLC from Q2 integrated results, "
            "keeps observational associations non-causal, and preserves source anomalies for review rather than silently removing them."
        ),
        "steps": [
            "Write the claim in a way that names the population, period, unit and metric definition.",
            "Show the source table, grain, denominator, filters and aggregation used to calculate it.",
            "Check sensitivity to geography, date window, unknown values, low sample sizes and special zones.",
            "State whether the result is descriptive, associational, predictive, experimental or causal.",
            "Link the chart to its export, model, script and validation artifact so another reviewer can reproduce the claim."
        ],
        "evidence": ["docs/streamlit/METRIC_CATALOG.md", "docs/streamlit/README.md", "docs/visualization_review/current/03_Review_Notes/INITIAL_REVIEW_FINDINGS.md"],
        "caveat": "If the current package does not include a validated supporting output, the answer must remain Not yet evidenced.",
    },
}

DIRECT_ANSWERS: dict[int, tuple[str, str]] = {
    1: ("The project is an end-to-end NYC mobility and city-services intelligence portfolio. It combines a full-year 2024 TLC engineering and mobility analysis with a separate Q2 2024 integrated study of taxi activity, 311 service requests and NOAA weather observations.", "SUPPORTED"),
    2: ("It investigates how Yellow Taxi demand varies over time and pickup geography, how recorded trip economics are distributed, and how selected city-service and weather observations can be aligned for descriptive analysis. It is an analytical study, not a citywide causal impact evaluation.", "SUPPORTED"),
    3: ("The project demonstrates source-to-model engineering, incremental processing, accepted/rejected data controls, validation, dbt modeling, cloud warehouse work, statistical analysis, BI reporting and evidence-oriented project documentation.", "SUPPORTED"),
    4: ("The annual scope covers TLC Yellow Taxi for January–December 2024. The integrated scope covers 1 April–30 June 2024 and aligns TLC, NYC 311 and one NOAA station. Their counts and grains must remain separate.", "SUPPORTED"),
    5: ("The integrated study starts on 1 April 2024 and ends on 30 June 2024, covering 91 calendar days.", "SUPPORTED"),
    6: ("The project contains implemented and validated data workflows, analytical outputs, warehouse validation snapshots and BI exports, alongside prepared-but-not-live orchestration and container assets. Status is assigned per artifact rather than by technology name.", "PARTIAL"),
    8: ("Metrics such as input/accepted/rejected row counts, test results and cloud validation counts are dated run snapshots. They describe the run and source population recorded in the manifest, not permanent properties of all future data.", "SUPPORTED"),
    9: ("The core sources are TLC Yellow Taxi trip records, NYC Open Data 311 Service Requests and NOAA daily weather observations from station GHCND:USW00094728.", "SUPPORTED"),
    10: ("The Yellow Taxi trip records are published by the New York City Taxi and Limousine Commission (TLC). The source manifest should be used for the exact file links and retrieval details.", "SUPPORTED"),
    11: ("The city-service source is the NYC Open Data 311 Service Requests dataset. The supplied Q2 Gold output is aggregated by date and borough.", "SUPPORTED"),
    12: ("The weather source is NOAA station GHCND:USW00094728, commonly identified in the project documentation as the Central Park station.", "SUPPORTED"),
    14: ("The annual TLC analytical scope covers calendar year 2024. The aligned 311/weather integrated scope covers 1 April through 30 June 2024, or 91 days.", "SUPPORTED"),
    21: ("The recorded annual TLC Silver workflow received 41,169,720 input records across twelve monthly source files.", "SUPPORTED"),
    22: ("The recorded annual Silver run accepted 41,155,980 rows and rejected 13,740 rows from 41,169,720 inputs.", "SUPPORTED"),
    23: ("The accepted share is approximately 99.9666%: 41,155,980 divided by 41,169,720, multiplied by 100. This is a run-specific rate.", "SUPPORTED"),
    24: ("The rejected share is approximately 0.0334%: 13,740 divided by 41,169,720, multiplied by 100. This is the recorded annual workflow snapshot.", "SUPPORTED"),
    25: ("Twelve monthly Yellow Taxi Parquet source files were processed for the 2024 annual workflow.", "SUPPORTED"),
    27: ("DuckDB and PyArrow were selected for the active annual ETL because they support columnar Parquet processing and bounded local execution on the Windows environment. Spark was retained for a separate processing/parity and Deequ quality workstream, not as the active Silver ETL engine.", "SUPPORTED"),
    35: ("The recorded ETL test suite includes six recovery scenarios. Their purpose is to verify restart and failure-handling behavior under controlled conditions; the exact scenario names and run evidence should be opened from the ETL test reports.", "SUPPORTED"),
    40: ("Spark is not described as the active annual Silver ETL engine because the production-style incremental Silver pipeline uses DuckDB and PyArrow. Spark was used for a separate annual processing comparison/parity workstream and Deequ data-quality validation.", "SUPPORTED"),
    41: ("The Q2 Gold layer contains dim_borough (6 rows), dim_date (91), dim_zone (265), fact_311_daily_borough (545), fact_tlc_daily (91), fact_tlc_zone_daily (21,196) and fact_weather_daily (91), totaling 22,285 rows.", "SUPPORTED"),
    42: ("The counts refer to different populations. The 41-million figure is annual 2024 TLC trip-level processing; 22,285 is the total number of rows across seven Q2 Gold tables, including dimensions and aggregated facts.", "SUPPORTED"),
    48: ("The dbt project contains seven sources and fourteen models: seven staging, four intermediate and three marts. Test counts differ by target and run; they must be quoted with their execution context.", "SUPPORTED"),
    49: ("A dbt test evaluates configured assertions; dbt run executes model SQL; dbt build combines model execution with associated tests and other selected resources. A test-only validation cannot be described as a fresh build.", "SUPPORTED"),
    54: ("The recorded annual Spark/Deequ quality run covered all twelve 2024 months, applied 384 constraints and recorded zero failed constraints. This is a specific execution snapshot.", "SUPPORTED"),
    55: ("The evidence contains different runs and targets: a BigQuery test-only run on 23 December 2026 recorded 35/35 PASS; earlier dbt snapshots record 34 tests for other targets/runs. These counts should not be merged into one universal total.", "SUPPORTED"),
    56: ("The annual Deequ run checked the twelve monthly TLC partitions with 384 constraints in total and no failed constraints in the recorded full-year run.", "SUPPORTED"),
    61: ("Seventeen negative AVG_FARE values were documented in the Bronze zone-level source aggregate and preserved for source review. They were not silently deleted or attributed to a downstream transformation without comparative evidence.", "SUPPORTED"),
    62: ("The 56-row difference is the arithmetic gap between 41,155,980 accepted Silver rows and 41,155,924 annual Gold analytical rows. The accepted Silver count includes 56 accepted rows outside the 2024 calendar-year Gold analysis window. The precise source/run reconciliation should remain documented rather than inventing an unexplained cause.", "INVESTIGATION_REQUIRED"),
    66: ("The Snowflake source-reconciliation evidence records seven of seven Q2 Gold file SHA-256 round trips, 22,285 Landing rows and zero row-count delta for the documented load. This supports file/row-count reconciliation for that run.", "SUPPORTED"),
    67: ("A row-count match proves only that the compared relations contain the same number of rows under the stated filters. It does not prove matching schemas, data types, null positions, business keys or row-level values.", "SUPPORTED"),
    69: ("Pickup location ID 132 is the highest-volume known pickup ID in the supplied annual zone summary, with 1,989,261 trips. Its reference name is JFK Airport; airport geography should be interpreted separately from neighborhood activity.", "SUPPORTED"),
    70: ("The annual enriched zone summary aggregates the largest recorded pickup volume to Manhattan (36,391,900 trips), followed by Queens (3,885,229) and Brooklyn (599,510). This is based on zone-to-borough mapping in the supplied annual export.", "SUPPORTED"),
    76: ("In the unadjusted annual daily comparison, weekend mean volume was 110,580 trips/day versus 113,189 on weekdays, a difference of about −2,609 trips/day. Welch p=0.2325 and Wilcoxon p=0.1633; neither is statistically significant at 5%.", "SUPPORTED"),
    77: ("The annual hourly profile records an 18:00 demand peak on both weekday and weekend profiles. This is a descriptive peak-hour result for the 2024 Yellow Taxi population.", "SUPPORTED"),
    78: ("Demand varies by month and weekday. October is the highest monthly total at 3,832,761 trips, while Thursday has the highest average weekday volume at approximately 123,578 trips per day.", "SUPPORTED"),
    81: ("Recorded total trip amount is available by month in the annual TLC KPI export. It is the sum of the recorded total_amount field and should not be described as profit or net earnings.", "SUPPORTED"),
    85: ("The zone-level total recorded amount per mile is calculated as SUM(total_amount_sum) divided by SUM(trip_distance_sum) at the selected grouping grain.", "SUPPORTED"),
    86: ("Total amount per mile includes the recorded total trip amount components in the numerator. Fare per mile uses fare_amount only. The metrics answer different questions and are not interchangeable.", "SUPPORTED"),
    87: ("Total recorded amount per mile is not a profitability measure because it does not subtract operating costs, taxes, expenses or driver-specific net earnings. It is a ratio of recorded trip amount to recorded distance.", "SUPPORTED"),
    92: ("The Q2 2024 daily-by-borough 311 export contains 857,940 total requests across the 91-day period. The figure is the sum of total_requests in the supplied Q2 aggregate.", "SUPPORTED"),
    94: ("In the Q2 311 export, Brooklyn has the largest total request count (263,330), followed by Queens (215,663), Manhattan (183,922), Bronx (162,974) and Staten Island (31,452). There are also 599 unspecified-borough requests.", "SUPPORTED"),
    95: ("Not yet evidenced in the current Q2 Gold aggregate. The available fact is grouped by date and borough and contains total and closed request counts; it does not include complaint-category fields.", "NOT_YET_EVIDENCED"),
    96: ("Not yet evidenced in the current Q2 Gold aggregate. A complaint-category time series requires category-level source records or a separately validated category aggregate.", "NOT_YET_EVIDENCED"),
    97: ("The Q2 aggregate records 839,866 closed requests out of 857,940 total requests. This is a weighted close share of approximately 97.89% across the supplied date-by-borough rows.", "SUPPORTED"),
    98: ("The cohort closure rate uses a cohort defined by request creation date, then measures how many requests in that cohort are closed in the observed snapshot. The denominator remains the created-request cohort.", "SUPPORTED"),
    99: ("A cohort closure rate does not mean a request was closed on the same day it was created. It measures closure status for a defined created-request cohort as observed at the extract time.", "SUPPORTED"),
    102: ("The weather series comes from NOAA station GHCND:USW00094728 and contains daily observations aligned to the Q2 2024 study period.", "SUPPORTED"),
    103: ("Across the 91 Q2 observations, total precipitation is 236.1 mm and average daily precipitation is approximately 2.59 mm/day. Mean daily maximum and minimum temperatures are approximately 22.83°C and 14.06°C, respectively.", "SUPPORTED"),
    106: ("The supplied Q2 daily taxi and weather exports each contain 91 date rows. The 311 fact contains 545 rows because it is grouped by date and borough; aggregation to date yields 91 aligned daily totals.", "SUPPORTED"),
    107: ("A single NOAA station provides a point observation and cannot represent borough-level weather differences across New York City. It is a proxy for descriptive date-aligned comparison.", "SUPPORTED"),
    108: ("Correlation and regression on observational daily aggregates can show association after specified controls, but they do not identify a causal effect. Unmeasured factors, seasonality, serial dependence and spatial coverage remain relevant.", "SUPPORTED"),
    109: ("EPA AQI or pollutant data are not part of the validated core project outputs in the supplied evidence package. AQI findings should remain planned until site, pollutant, measurement-duration and aggregation checks are completed.", "NOT_YET_EVIDENCED"),
    110: ("Before publishing AQI findings, the project needs documented EPA AQS provenance, validated site selection, pollutant and parameter codes, measurement duration, timezone/date handling, completeness checks and defensible site-to-borough aggregation.", "NOT_YET_EVIDENCED"),
    111: ("The project evidence includes executed descriptive summaries, weekday/weekend tests, month-adjusted HAC regression, diagnostic tests, STL/ACF work and rolling-origin time-series comparisons. The question catalogue's broader method list is not proof that every candidate test ran.", "SUPPORTED"),
    117: ("Exact statistics are stored by run in the versioned statistical and R reports. For example, the unadjusted weekend-versus-weekday comparison has a mean difference of about −2,609 trips/day, Welch p=0.2325 and Wilcoxon p=0.1633; the month-adjusted weekend coefficient is about −2,980 with HAC p=0.0223.", "SUPPORTED"),
    118: ("Diagnostics include residual autocorrelation checks, heteroskedasticity testing, QQ/distribution plots, residual-versus-fitted plots and chronological rolling-origin validation for selected time-series models.", "SUPPORTED"),
    120: ("The recorded rolling-origin comparison evaluated naive, seasonal-naive, weekday mean, ETS and ARIMA-family baselines. Weekday_ARIMA_Errors ranked first by pooled MAE at approximately 8,995 over 42 validation days and six folds.", "SUPPORTED"),
    121: ("Yes for the documented rolling-origin time-series comparison: the saved run uses chronological validation folds over 42 validation days. This should not be generalized to every statistical model in the project.", "SUPPORTED"),
    122: ("A 91-day Q2 series is too short for strong long-term seasonal conclusions. It is useful for date-aligned exploratory comparison, but seasonal inference and generalization require more years or independent seasonal cycles.", "SUPPORTED"),
    123: ("No valid live randomized A/B assignment is present in the historical TLC data. The project contains an experimental-design simulation with synthetic effect injection and calibration, not a field experiment.", "SUPPORTED"),
    124: ("A credible DiD or interrupted time-series analysis would require a real intervention date or assignment, an exposed unit/group, a comparison group or a justified counterfactual, pre/post observations, stable measurement and diagnostic evidence for the identifying assumptions.", "SUPPORTED"),
    125: ("Most historical findings are descriptive or associational. Rolling-origin model comparisons are predictive evaluation. The A/B package validates experimental design through simulation. No causal intervention effect is established by the current historical study.", "SUPPORTED"),
    128: ("The documented Snowflake ingestion loaded seven Q2 Gold tables into Landing, totaling 22,285 rows, with 7/7 SHA-256 round-trip checks and zero row-count delta in the recorded audit.", "SUPPORTED"),
    137: ("The latest recorded BigQuery test-only run on 23 December 2026 reported 35/35 tests passing. It validates the selected tests for that run; it does not prove a fresh dbt run/build or any warehouse writes because those were not executed in that test-only snapshot.", "SUPPORTED"),
    138: ("Full Snowflake–BigQuery value parity remains outstanding. The documented comparison covers mart row counts (91, 545 and 261) but not complete column/type/null/key/row-value parity.", "PARTIAL"),
    139: ("Two Airflow TaskFlow DAG source files are present and statically validated. A live scheduler, DagBag execution or TaskInstance run is not evidenced in the supplied package.", "SUPPORTED"),
    140: ("Dockerfile and Kubernetes manifests have local static validation and contract evidence, including security/resource/Kustomize checks. A production image build/release and live kind Job execution are not established by these checks.", "SUPPORTED"),
    141: ("A GitHub Actions workflow is prepared and local workflow contracts were checked, but a GitHub-hosted workflow run is not evidenced in the supplied local project archive.", "SUPPORTED"),
    143: ("No. The tested object-store adapter is local. Its contract tests do not demonstrate a production cloud object-storage provider integration.", "SUPPORTED"),
    145: ("The project contains a seven-page Looker Studio report set and two Tableau dashboard exports with eight worksheets. The evidence package includes page screenshots/PDFs, SVG exports and PNG previews.", "SUPPORTED"),
    146: ("Power BI is not an active deliverable in the current project direction. The completed reporting outputs are Looker Studio and Tableau; Metabase assets are prepared as a local export package.", "SUPPORTED"),
    147: ("The supplied Streamlit starter contains an initial ten-page multipage application scaffold. The Business Communication section is an additive module being integrated separately; it must be run and checked in the user's local environment before claiming a deployed public app.", "PARTIAL"),
    148: ("The annual DuckDB/PyArrow ETL, Gold/dbt model work, R analysis outputs, annual Deequ reports, Snowflake/BigQuery validation snapshots, Looker and Tableau exports, and local static CI/deployment checks have evidence. Live Airflow, Docker image release, live Kubernetes execution and remote GitHub Actions remain unverified.", "PARTIAL"),
    149: ("A result proves only the specific population, metric, date range and test it was built to measure. For example, the top-20 share proves concentration among known annual pickup IDs; it does not prove neighborhood population demand or why those zones are busy.", "SUPPORTED"),
    150: ("The project does not prove causal effects of weather or weekend status, live randomized experiment impact, driver profitability, citywide microclimates or outcomes for mobility modes absent from the Yellow Taxi source.", "SUPPORTED"),
    155: ("A chart is traceable when its caption identifies the source table/export, date window, grain, filters, calculation and corresponding model/script/validation report. The visual catalogue links each image to its source artifact path.", "SUPPORTED"),
}

UNSUPPORTED_IDS = {31, 57, 63, 71, 73, 79, 82, 83, 84, 88, 90, 91, 95, 96, 101, 109, 110, 119, 130, 131, 132, 133, 134, 135, 136, 142, 144}
INVESTIGATION_IDS = {58, 59, 60, 62, 64, 65, 74, 88, 89, 90, 91, 138, 144}
PARTIAL_IDS = {16, 18, 19, 20, 26, 29, 30, 33, 34, 36, 37, 43, 44, 45, 46, 47, 50, 51, 52, 53, 55, 57, 58, 59, 60, 63, 64, 65, 70, 71, 72, 73, 75, 79, 80, 82, 83, 84, 88, 89, 90, 91, 93, 95, 96, 100, 101, 104, 105, 112, 113, 114, 115, 116, 119, 126, 127, 129, 130, 131, 132, 133, 134, 135, 136, 138, 142, 144, 147, 148, 151, 152, 153, 154}


def answer_payload(item: dict[str, Any]) -> dict[str, Any]:
    qid = int(item["id"])
    category = item["category"]
    question = item["question"]
    guide = CATEGORY_GUIDES.get(category, CATEGORY_GUIDES["L. Interpretation and responsible reporting"])

    if qid in DIRECT_ANSWERS:
        paragraph, status = DIRECT_ANSWERS[qid]
    elif qid in UNSUPPORTED_IDS:
        status = "NOT_YET_EVIDENCED"
        paragraph = (
            f"Not yet evidenced at the level of detail requested: {question} The current project package supports the broader "
            f"{category.split('. ', 1)[-1].lower()} workstream, but does not contain a validated result that answers this exact question. "
            "The application therefore keeps this item open instead of inferring a number or outcome from a nearby metric."
        )
    elif qid in INVESTIGATION_IDS:
        status = "INVESTIGATION_REQUIRED"
        paragraph = (
            f"This question is linked to a documented review or reconciliation topic: {question} Available artifacts establish the "
            "observed condition, but the underlying cause or full interpretation is not closed in the supplied evidence. The result "
            "must remain under investigation until the source population, grain, filters and supporting run artifacts are reconciled."
        )
    else:
        status = "PARTIAL" if qid in PARTIAL_IDS else "SUPPORTED"
        paragraph = (
            f"The project evidence addresses this question within the stated scope: {question} {guide['summary']} "
            "The final interpretation should be tied to the specific source table, date window and versioned report used for the answer; "
            "where a field or run-level detail is not present, it should be labelled as a remaining evidence gap."
        )

    steps = list(guide["steps"])
    if status == "NOT_YET_EVIDENCED":
        steps = [
            "Confirm the exact field, dimension or outcome required by the question.",
            "Inspect whether the source-level data contains that field at the required grain and date coverage.",
            "Identify the transformation or analytical model needed to publish the measure without changing the existing validated products.",
            "Create a reproducible validation report and compare the result with the source population.",
            "Until that evidence exists, display Not yet evidenced and do not substitute a proxy metric."
        ]
    elif status == "INVESTIGATION_REQUIRED":
        steps = [
            "Record the observed discrepancy or anomaly and the exact source/run where it was detected.",
            "Reconcile source population, filters, date boundaries, special values and grouping keys.",
            "Compare source, Bronze, Silver, Gold and warehouse evidence at matching grains.",
            "Run a targeted validation or sensitivity check and save its execution artifact.",
            "Close the issue only when the cause and remediation are supported by reproducible evidence."
        ]
    return {
        "status": status,
        "paragraph": paragraph,
        "steps": steps,
        "evidence": guide["evidence"],
        "caveat": guide["caveat"],
        "interview": (
            "I would first define the population and metric, then show the exact evidence and method, explain what the result supports, "
            "and finish by stating the limitation or next validation step."
        ),
    }
