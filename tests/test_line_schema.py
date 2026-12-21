"""JSON Schema validation tests for line-input.schema.json.

Issue #371: Offline test coverage for JSON schema validation.
"""
import json
import unittest
from pathlib import Path

import jsonschema

SCRIPT_DIR = Path(__file__).resolve().parent.parent
SCHEMA_PATH = SCRIPT_DIR / "schemas" / "line-input.schema.json"
EXAMPLES_DIR = SCRIPT_DIR / "schemas" / "examples"
VALID_PO_PATH = EXAMPLES_DIR / "valid-po.json"
PO_SAMPLE_3LINES_PATH = SCRIPT_DIR / "examples" / "po-sample-3lines.json"


class TestLineSchema(unittest.TestCase):
    """JSON Schema validation tests for PO line inputs."""

    @classmethod
    def setUpClass(cls) -> None:
        with open(SCHEMA_PATH, "r") as f:
            cls.schema = json.load(f)
        with open(VALID_PO_PATH, "r") as f:
            cls.valid_po = json.load(f)
        with open(PO_SAMPLE_3LINES_PATH, "r") as f:
            po_sample = json.load(f)
        cls.lines_data = po_sample["lines"]

    # -- Acceptance criteria #371 --

    def test_schema_draft(self) -> None:
        """Confirm $schema identifies JSON Schema Draft 2020-12."""
        self.assertEqual(
            self.schema["$schema"],
            "https://json-schema.org/draft/2020-12/schema",
        )

    def test_defs_line_input_resolves(self) -> None:
        """Confirm $defs/lineInput resolves correctly."""
        self.assertIn("lineInput", self.schema["$defs"])
        line_def = self.schema["$defs"]["lineInput"]
        self.assertIn("line_id", line_def["properties"])
        self.assertIn("ordered_quantity", line_def["properties"])
        self.assertIn("unit_price", line_def["properties"])
        self.assertEqual(line_def["required"], ["line_id", "ordered_quantity", "unit_price"])

    def test_valid_po_passes_validation(self) -> None:
        """Confirm schemas/examples/valid-po.json passes validation."""
        jsonschema.validate(instance=self.valid_po, schema=self.schema)

    def test_po_sample_3lines_lines_passes_validation(self) -> None:
        """Confirm the lines data in examples/po-sample-3lines.json passes validation."""
        jsonschema.validate(instance=self.lines_data, schema=self.schema)

    def test_empty_array_rejected(self) -> None:
        """Confirm empty arrays are rejected."""
        with self.assertRaises(jsonschema.ValidationError):
            jsonschema.validate(instance=[], schema=self.schema)

    def test_nine_items_rejected_exceeds_max_lines(self) -> None:
        """Confirm arrays containing nine items are rejected because they exceed MAX_LINES."""
        nine_item_array = [
            {
                "line_id": i,
                "ordered_quantity": 1,
                "unit_price": 1,
            }
            for i in range(1, 10)
        ]
        with self.assertRaises(jsonschema.ValidationError):
            jsonschema.validate(instance=nine_item_array, schema=self.schema)

    def test_zero_line_id_rejected(self) -> None:
        """Confirm zero value for line_id is rejected (minimum: 1)."""
        with self.assertRaises(jsonschema.ValidationError):
            jsonschema.validate(instance={"line_id": 0, "ordered_quantity": 1, "unit_price": 1}, schema=self.schema)

    def test_zero_ordered_quantity_rejected(self) -> None:
        """Confirm zero value for ordered_quantity is rejected (minimum: 1)."""
        with self.assertRaises(jsonschema.ValidationError):
            jsonschema.validate(instance={"line_id": 1, "ordered_quantity": 0, "unit_price": 1}, schema=self.schema)

    def test_zero_unit_price_rejected(self) -> None:
        """Confirm zero value for unit_price is rejected (minimum: 1)."""
        with self.assertRaises(jsonschema.ValidationError):
            jsonschema.validate(instance={"line_id": 1, "ordered_quantity": 1, "unit_price": 0}, schema=self.schema)

    def test_missing_required_fields_rejected(self) -> None:
        """Confirm missing required fields are rejected."""
        with self.assertRaises(jsonschema.ValidationError):
            jsonschema.validate(instance={"line_id": 1}, schema=self.schema)
        with self.assertRaises(jsonschema.ValidationError):
            jsonschema.validate(instance={"ordered_quantity": 1, "unit_price": 1}, schema=self.schema)
        with self.assertRaises(jsonschema.ValidationError):
            jsonschema.validate(instance={"line_id": 1, "ordered_quantity": 1}, schema=self.schema)

    def test_unexpected_properties_rejected(self) -> None:
        """Confirm unexpected properties are rejected (additionalProperties: false)."""
        with self.assertRaises(jsonschema.ValidationError):
            jsonschema.validate(instance={"line_id": 1, "ordered_quantity": 1, "unit_price": 1, "extra_field": "bad"}, schema=self.schema)


if __name__ == "__main__":
    unittest.main()
