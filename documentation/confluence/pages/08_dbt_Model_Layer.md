# dbt Model Layer

## Model inventory

- 14 models total.
- 7 staging models.
- 4 intermediate models.
- 3 mart models.
- 7 declared sources.

## Mart grain and row contracts

| Mart | Expected/validated rows | Grain |
|---|---:|---|
| `mart_daily_mobility_weather` | 91 | Daily Q2 |
| `mart_borough_311_service` | 545 | Daily/borough service request aggregate |
| `mart_zone_activity_quarterly` | 261 | Quarterly zone activity |

## Questions answered

- How is the transformation graph organized?
- Which layers and sources feed the marts?
- What are the mart grains and expected row counts?
- How does dbt testing relate to physical Gold validation?

## Scope note

The three marts are Q2-oriented. Do not generalize their time coverage to the full annual TLC fact population. Use the project dbt directory and generated manifest/catalog artifacts for exact model dependencies and column details.
