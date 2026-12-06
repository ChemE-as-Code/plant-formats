"""The conformance suite, run against this implementation."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from pydantic import TypeAdapter, ValidationError

from plant_formats import units
from plant_formats.core import Composition, Quantity, Ref, Uncertainty, quantity
from plant_formats.validate import validate_file

ROOT = Path(__file__).parents[1] / "conformance"
TYPES = {"Quantity": Quantity, "Composition": Composition, "Ref": Ref, "Uncertainty": Uncertainty}


def _cases():
    for path in sorted((ROOT / "core").glob("*.yaml")):
        suite = yaml.safe_load(path.read_text(encoding="utf-8"))
        for case in suite["cases"]:
            yield pytest.param(suite["type"], case, id=f"{path.stem}: {case['name']}")


def _accepts(type_name: str, case: dict) -> bool:
    dimension = case.get("dimension")
    if type_name == "Unit":
        try:
            units.check(case["data"], dimension) if dimension else units.parse(case["data"])
        except units.UnitError:
            return False
        return True
    model = quantity(dimension) if dimension else TYPES[type_name]
    try:
        TypeAdapter(model).validate_python(case["data"])
    except ValidationError:
        return False
    return True


@pytest.mark.parametrize(("type_name", "case"), list(_cases()))
def test_core_case(type_name: str, case: dict) -> None:
    assert _accepts(type_name, case) is case["valid"]


EXPECTED = yaml.safe_load((ROOT / "files" / "expected.yaml").read_text(encoding="utf-8"))


def test_every_file_has_expectations() -> None:
    files = {p.name for p in (ROOT / "files").glob("*.yaml")} - {"expected.yaml"}
    assert files == set(EXPECTED)


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_file_case(name: str) -> None:
    found = [{"rule": f.rule, "line": f.line} for f in validate_file(ROOT / "files" / name)]
    assert found == (EXPECTED[name] or [])
