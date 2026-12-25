"""Unit tests for the TLC source schema contract."""

from __future__ import annotations

import unittest

from scripts.spark.schema_contract import (
    EXPECTED_SCHEMA,
    OPTIONAL_COLUMNS,
    REQUIRED_COLUMNS,
    SchemaContractError,
    assert_valid_schema,
    validate_schema,
)


class TestTlcSchemaContract(unittest.TestCase):

    def setUp(self) -> None:
        self.valid_schema = EXPECTED_SCHEMA.copy()

    def test_complete_observed_schema_is_valid(self) -> None:
        result = validate_schema(self.valid_schema)

        self.assertTrue(result.valid)
        self.assertEqual(result.observed_column_count, 19)
        self.assertEqual(result.missing_required, ())
        self.assertEqual(result.missing_optional, ())
        self.assertEqual(result.type_mismatches, {})

    def test_required_ratecode_column_is_enforced(self) -> None:
        schema = self.valid_schema.copy()
        del schema["RatecodeID"]

        result = validate_schema(schema)

        self.assertFalse(result.valid)
        self.assertIn("RatecodeID", result.missing_required)

    def test_missing_optional_column_is_reported(self) -> None:
        schema = self.valid_schema.copy()
        optional_column = OPTIONAL_COLUMNS[0]
        del schema[optional_column]

        result = validate_schema(schema)

        self.assertTrue(result.valid)
        self.assertIn(optional_column, result.missing_optional)

    def test_type_mismatch_is_rejected(self) -> None:
        schema = self.valid_schema.copy()
        schema["trip_distance"] = "string"

        result = validate_schema(schema)

        self.assertFalse(result.valid)
        self.assertEqual(
            result.type_mismatches["trip_distance"]["expected"],
            "double",
        )
        self.assertEqual(
            result.type_mismatches["trip_distance"]["actual"],
            "string",
        )

    def test_unexpected_columns_are_rejected_by_default(self) -> None:
        schema = self.valid_schema.copy()
        schema["unexpected_field"] = "string"

        result = validate_schema(schema)

        self.assertFalse(result.valid)
        self.assertIn("unexpected_field", result.unexpected_columns)

    def test_unexpected_columns_can_be_allowed_explicitly(self) -> None:
        schema = self.valid_schema.copy()
        schema["unexpected_field"] = "string"

        result = validate_schema(
            schema,
            allow_extra_columns=True,
        )

        self.assertTrue(result.valid)
        self.assertIn("unexpected_field", result.unexpected_columns)

    def test_column_order_does_not_change_contract_result(self) -> None:
        reversed_schema = dict(reversed(list(self.valid_schema.items())))

        result = validate_schema(reversed_schema)

        self.assertTrue(result.valid)

    def test_assert_valid_schema_raises_detailed_error(self) -> None:
        schema = self.valid_schema.copy()
        del schema["RatecodeID"]

        with self.assertRaises(SchemaContractError):
            assert_valid_schema(schema)

    def test_all_required_columns_are_in_expected_schema(self) -> None:
        for column in REQUIRED_COLUMNS:
            self.assertIn(column, EXPECTED_SCHEMA)


if __name__ == "__main__":
    unittest.main()