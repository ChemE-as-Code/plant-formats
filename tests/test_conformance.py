"""The conformance suite, run against this implementation."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from pydantic import TypeAdapter, ValidationError

from plant_formats import units
from plant_formats.core import (
    Composition,
    Quantity,
    Ref,
    Uncertainty,
    VectorQuantity,
    quantity,
    vector,
)
from plant_formats.validate import validate_file

ROOT = Path(__file__).parents[1] / "conformance"
TYPES = {"Quantity": Quantity, "VectorQuantity": VectorQuantity, "Composition": Composition, "Ref": Ref, "Uncertainty": Uncertainty}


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
    if type_name == "VectorQuantity":
        model = vector(dimension or "length", *case.get("count", [])) if dimension else VectorQuantity
    else:
        model = quantity(dimension) if dimension else TYPES[type_name]
    try:
        TypeAdapter(model).validate_python(case["data"])
    except ValidationError:
        return False
    return True


@pytest.mark.parametrize(("type_name", "case"), list(_cases()))
def test_core_case(type_name: str, case: dict) -> None:
    assert _accepts(type_name, case) is case["valid"]


FILE_DIRS = sorted(p for p in (ROOT / "files").iterdir() if p.is_dir())


def _expected(directory: Path) -> dict:
    return yaml.safe_load((directory / "expected.yaml").read_text(encoding="utf-8")) or {}


@pytest.mark.parametrize("directory", FILE_DIRS, ids=lambda p: p.name)
def test_every_file_has_expectations(directory: Path) -> None:
    files = {p.name for p in directory.glob("*.yaml")} - {"expected.yaml"}
    assert files == set(_expected(directory))


@pytest.mark.parametrize(
    ("directory", "name"), [(d, n) for d in FILE_DIRS for n in sorted(_expected(d))], ids=lambda x: getattr(x, "name", x)
)
def test_file_case(directory: Path, name: str) -> None:
    found = sorted((f.rule, f.line) for f in validate_file(directory / name))
    assert found == sorted((e["rule"], e["line"]) for e in (_expected(directory)[name] or []))
