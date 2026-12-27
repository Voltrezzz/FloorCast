import json
from pathlib import Path

import pytest
from jsonschema import Draft7Validator

contracts = Path(__file__).resolve().parents[1] / "contracts"
schema = json.loads((contracts / "hall-call.schema.json").read_text())
fixtures = json.loads((contracts / "cases.json").read_text())
Draft7Validator.check_schema(schema)
validator = Draft7Validator(schema)


@pytest.mark.parametrize("case", fixtures["cases"], ids=lambda case: case["name"])
def test_hall_call(case):
    assert validator.is_valid(fixtures["base"] | case["patch"]) is case["valid"]


def test_required_fields():
    for key in fixtures["base"]:
        event = fixtures["base"].copy()
        del event[key]
        assert not validator.is_valid(event), key
