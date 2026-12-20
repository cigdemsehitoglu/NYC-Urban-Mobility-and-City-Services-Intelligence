# Automated Tests

The first version contains **four pytest modules**:

1. `test_schema_contracts.py`
2. `test_quality_rules.py`
3. `test_integrity_and_joins.py`
4. `test_model_features.py`

Tests should use synthetic miniature fixtures or compact aggregate outputs. They must not require downloading the full NYC source archives or calling live APIs. Test pure transformation and validation functions independently. Live source connectivity belongs in a separate optional smoke check, not a default unit-test run.
