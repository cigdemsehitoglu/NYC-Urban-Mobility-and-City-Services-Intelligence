# Streamlit Question Catalogue

**Purpose:** This catalogue defines the questions the application should answer with an evidence-backed explanation, a relevant visualization or table, the method used, and the limitations. A question is publishable only when its supporting data/report is present and validated.

## A. Project overview and scope

1. What is NYC Urban Mobility & City Services Intelligence?
2. What real-world problem does the project investigate?
3. Which analytical and engineering capabilities does the project demonstrate?
4. What is the difference between the annual TLC pipeline and the Q2 integrated study?
5. What are the start and end dates of the integrated study?
6. Which deliverables are implemented, validated, partially implemented, or planned?
7. What are the main outputs a data engineer, analyst, or stakeholder can inspect?
8. Which results are current execution snapshots rather than permanent dataset properties?

## B. Sources, provenance, and data definitions

9. Which public datasets are included in the project?
10. Who publishes the TLC Yellow Taxi records?
11. Which NYC Open Data dataset supplies 311 service requests?
12. Which NOAA station supplies weather observations?
13. What does each source contribute to the analytical model?
14. What is the date coverage of each source?
15. What is the grain of each Bronze, Silver, Gold, and mart table?
16. Which fields define pickup time, drop-off time, pickup zone, and drop-off zone?
17. What do `fare_amount`, `tip_amount`, `tolls_amount`, and `total_amount` mean?
18. Which payment-type codes are represented and how are unknown/voided values handled?
19. Which geographic IDs represent special, unknown, or non-standard locations?
20. Where are the source URLs, retrieval timestamps, licenses, schemas, and checksums documented?

## C. Annual TLC ingestion and the 41-million-record pipeline

21. How many records entered the annual TLC processing pipeline?
22. How many records were accepted and rejected?
23. What percentage of input records was accepted?
24. What percentage of input records was rejected?
25. How many monthly source files were processed?
26. How were the twelve monthly Parquet files inventoried and validated?
27. Why were DuckDB and PyArrow selected for the active ETL implementation?
28. What does the Bronze layer preserve?
29. Which transformations are performed in Silver?
30. How are accepted and rejected records separated?
31. Which reject reasons exist and how many records fall into each reason?
32. How does checksum-based idempotency prevent unnecessary reprocessing?
33. What happens when a source file changes?
34. What happens when a processing run fails partway through?
35. Which recovery scenarios were tested and what was the result?
36. How are runtime paths, memory, and thread settings controlled?
37. How are ETL runs monitored and summarized?
38. What does `SKIPPED_UNCHANGED` mean?
39. How were Parquet output files checked for integrity?
40. Why is the Spark test not described as the active ETL engine?

## D. Gold, dbt, and analytical modeling

41. Which seven datasets form the Q2 Gold layer?
42. Why does the Q2 Gold inventory contain 22,285 rows while the annual TLC pipeline processes more than 41 million records?
43. What is the grain of each Gold fact table?
44. What dimensions are available for date, borough, and taxi zone?
45. What transformations occur in dbt staging models?
46. What enrichment occurs in intermediate models?
47. What are the three analytical marts and what does each represent?
48. How many dbt sources, staging models, intermediate models, marts, and tests exist?
49. What is the difference between a dbt test, dbt run, and dbt build?
50. Which dbt documentation and lineage artifacts are available?
51. How are model schemas routed for DuckDB, Snowflake, and BigQuery?

## E. Data quality, observability, and reconciliation

52. Which data-quality dimensions are checked in the project?
53. Which manifest, schema, Parquet, and checksum checks passed?
54. How many ETL Parquet outputs passed the recorded integrity check?
55. How many dbt data tests passed in each platform run, and when were they executed?
56. What did Deequ validate across the twelve annual TLC months?
57. Which Deequ contracts or reject-reason checks failed, passed, or required review?
58. How are duplicate records and duplicate business keys detected?
59. How is referential integrity between facts and dimensions checked?
60. How are unknown, N/A, EWR, and other special location labels preserved?
61. Why were 17 negative `AVG_FARE` values preserved for source review?
62. Why is there a 56-record difference between the Silver accepted count and a zone-day aggregate total?
63. Which filters, grains, date boundaries, null keys, or duplicate rules could explain the 56-record difference?
64. How can we distinguish a source anomaly from a transformation defect?
65. Which quality issues are closed, under investigation, or not yet checked?
66. What does the Snowflake source-reconciliation audit prove?
67. What does a row-count match fail to prove?
68. How does the app prevent an unresolved quality issue from being presented as a passed control?

## F. Geographic and mobility intelligence

69. Which pickup zones have the highest recorded trip volume?
70. Which boroughs account for the largest recorded Yellow Taxi demand?
71. Which zones have the most active dates?
72. How does taxi demand differ across boroughs and pickup zones?
73. Which zone-level concentrations are visible on a map?
74. How do unknown and external/special zones affect geographic rankings?
75. What is the difference between trip count, active days, and daily average trips?
76. How does demand vary by weekday and weekend?
77. Which hours show the highest average daily demand?
78. How do demand patterns differ by month and day of week?
79. Which time periods exhibit unusual spikes or drops?
80. How do average trip distance and average fare vary over time?

## G. Trip economics and payment intelligence

81. What is the recorded total trip amount by month?
82. How do fare amount and tip amount contribute to the displayed monthly totals?
83. How does the payment mix change over time?
84. What proportion of trips use credit card, cash, or other recorded payment categories?
85. What is the formula for total trip amount per mile?
86. Why is total trip amount per mile not the same as fare per mile?
87. Why is total trip amount per mile not a measure of profit or driver net earnings?
88. Why does Zone 1/EWR show an unusually high recorded amount-per-mile ratio?
89. How do sample size and denominator size affect zone-level amount-per-mile values?
90. What happens to the ranking when low-volume zones are excluded or shown separately?
91. Which rate codes, distances, tolls, surcharges, or airport-related attributes should be inspected before interpreting outliers?

## H. 311 municipal service intelligence

92. How many 311 requests were recorded during the study period?
93. How do daily request volumes vary?
94. Which boroughs recorded the most requests?
95. Which complaint categories were most frequent?
96. How does the complaint-category mix change over time?
97. How many requests were closed versus unclosed in the available dataset?
98. What is the definition of the cohort closure rate?
99. Why is a cohort closure rate not the same as a same-day closure rate?
100. How do request creation date and closure date differ analytically?
101. Which categories or boroughs have unusual request or closure patterns?

## I. Weather and environmental context

102. Which weather station supplies the project's daily environmental observations?
103. How did daily precipitation, maximum temperature, and minimum temperature vary during Q2?
104. Do daily taxi volumes co-vary with precipitation or temperature?
105. Do 311 request volumes co-vary with weather observations?
106. How many aligned dates are available for each cross-source comparison?
107. What is the effect of using a single NOAA station?
108. Why do weather correlations not prove that weather caused a mobility or service change?
109. Has EPA AQI or pollutant data been ingested and validated?
110. What additional source, site, measurement-duration, and aggregation checks are needed before publishing AQI findings?

## J. Statistical and time-series research

111. Which statistical analyses were actually executed, rather than merely listed as candidate methods?
112. What research question and hypothesis does each test address?
113. What is the unit of observation and sample size for each analysis?
114. Why was a Welch test, rank test, ANOVA, Kruskal-Wallis, chi-square, or Fisher test selected?
115. Which correlation methods were used and what do they measure?
116. Which regression models were executed and which variables were included?
117. What were the test statistics, p-values, effect sizes, and confidence intervals?
118. Which assumption checks and diagnostics were performed?
119. Were multiple comparisons adjusted for?
120. Which time-series baselines or model families were evaluated?
121. Was chronological train/test separation used?
122. What limitations follow from the 91-day observation window?
123. Is there a valid randomized A/B assignment in the historical data?
124. What intervention and comparison evidence would be required for DiD or interrupted time-series research?
125. Which statements are descriptive, associational, predictive, or causal?

## K. Snowflake, BigQuery, and delivery engineering

126. How were the seven Q2 Gold Parquet files ingested into Snowflake?
127. How was SHA-256 round-trip verification used?
128. How many Landing rows were loaded and reconciled?
129. How were Snowflake dbt models and tests validated?
130. How were Streams, Tasks, and CDC tested with controlled update/insert/delete events?
131. What did the Dynamic Table refresh test demonstrate?
132. How were Time Travel, zero-copy clone, and recovery verified?
133. How do Snowflake row-access and masking policies behave for the analyst role?
134. What did Query Profile and warehouse-load observations show, and what do they not prove?
135. How is the warehouse Resource Monitor configured?
136. How were BigQuery Landing tables and dbt models deployed?
137. What did the latest BigQuery test-only run prove?
138. Which Snowflake–BigQuery parity checks remain outstanding?
139. Which Airflow DAGs exist and which runtime checks remain unexecuted?
140. Which Docker, Kubernetes, Kustomize, security, and CI contracts passed locally?
141. Has the GitHub-hosted workflow actually run?
142. Has a live kind cluster actually executed the ETL jobs?
143. Is the local object-store adapter a production cloud object-storage service?
144. Has the project been committed and pushed to a remote Git repository?
145. Which Looker Studio and Tableau reports have been completed?
146. Is Power BI implemented or still a planned final phase?
147. Is Streamlit installed and implemented?
148. Which project components are safe to describe as completed today?

## L. Interpretation and responsible reporting

149. What does this result prove?
150. What does this result not prove?
151. Which findings are sensitive to filters, date windows, or geographic aggregation?
152. Which metrics are weighted ratios rather than averages of row-level ratios?
153. Which outputs include special zones or missing geography?
154. Which conclusions rely on observational data?
155. How can a user trace a chart back to the source, model, script, and validation evidence?

## Answer contract

For every question the app supports, return:

- A direct answer.
- A metric/table/chart that supports the answer.
- The source and table grain.
- The date window and filters used.
- The calculation or processing method.
- A plain-language interpretation.
- Limitations and unresolved issues.
- A link/path to the evidence artifact.

If no current output supports the requested answer, return **Not yet evidenced** with the missing artifact or validation step. Never fabricate a number to make a question appear answerable.
