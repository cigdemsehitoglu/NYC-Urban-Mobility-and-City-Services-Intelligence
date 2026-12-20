# Notebook Index

There are **six planned notebooks**. Each notebook should load generated Parquet outputs instead of implementing its own source extraction or ETL logic.

| Order | Notebook | Input | Output |
|---:|---|---|---|
| 1 | `01_source_validation.ipynb` | Bronze/Silver/Gold + validation results | Schema/contract review |
| 2 | `02_advanced_data_quality.ipynb` | Silver/Gold + quality profiles | Quality scorecard and anomaly review |
| 3 | `03_mobility_eda.ipynb` | Gold taxi facts and zone dimension | Mobility charts |
| 4 | `04_city_services_weather_eda.ipynb` | Gold 311 and weather facts | Service/weather charts |
| 5 | `05_intelligence_research.ipynb` | Validated EDA outputs | Cross-source findings |
| 6 | `06_demand_model_comparison.ipynb` | Hourly taxi/weather feature table | Baseline / Linear / Decision Tree comparison |

## Notebook standards

- Include purpose, sources, date window, input tables, assumptions, and expected outputs at the top.
- Run all cells from a clean kernel before commit.
- Keep reusable data rules in `src/`, not duplicated in notebook cells.
- Clear large cell outputs and do not commit notebook checkpoints.
- Save final charts under `reports/figures/` and metrics under `reports/`.
- Do not write conclusions until the notebook has actually run.
