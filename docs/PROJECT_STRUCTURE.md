# Planned Repository Structure

```text
nyc-urban-mobility-service-intelligence/
├── README.md
├── README_DETAILED.md
├── AGENTS.md
├── requirements.txt
├── .gitignore
├── .env.example
├── config/
│   └── project.yaml
├── data/
│   ├── bronze/
│   ├── silver/
│   ├── gold/
│   └── samples/
├── src/
│   ├── ingestion/
│   │   ├── extract_tlc.py
│   │   ├── extract_311.py
│   │   ├── extract_noaa.py
│   │   └── extract_zone_lookup.py
│   ├── etl/
│   │   ├── bronze_to_silver.py
│   │   ├── silver_to_gold.py
│   │   └── run_pipeline.py
│   ├── validation/
│   │   ├── validate_bronze.py
│   │   ├── validate_silver.py
│   │   ├── validate_gold.py
│   │   └── validate_integrations.py
│   ├── quality/
│   │   ├── aggregate_profile.py
│   │   └── anomaly_detection.py
│   └── bigquery/
│       └── load_gold_tables.py
├── notebooks/
│   ├── 01_source_validation.ipynb
│   ├── 02_advanced_data_quality.ipynb
│   ├── 03_mobility_eda.ipynb
│   ├── 04_city_services_weather_eda.ipynb
│   ├── 05_intelligence_research.ipynb
│   └── 06_demand_model_comparison.ipynb
├── sql/
│   ├── 01_create_views.sql
│   └── 02_business_analysis.sql
├── R/
│   └── 01_mobility_weather_statistics.R
├── tests/
│   ├── test_schema_contracts.py
│   ├── test_quality_rules.py
│   ├── test_integrity_and_joins.py
│   └── test_model_features.py
├── docs/
│   ├── etl/README.md
│   ├── validation/README.md
│   ├── advanced_data_quality/README.md
│   ├── eda/README.md
│   ├── intelligence_research/README.md
│   ├── technical/README.md
│   ├── ARCHITECTURE.md
│   ├── DATA_SOURCES.md
│   ├── DATA_DICTIONARY.md
│   └── LIMITATIONS.md
└── reports/
    ├── figures/
    ├── validation/
    ├── quality/
    ├── model/
    └── final_findings.md
```

The repository starts as a documentation and directory blueprint. The listed `.py`, `.ipynb`, `.sql`, and `.R` implementation files are planned deliverables and should be added stage by stage; they are not falsely represented as implemented in this starter pack.
