"""Validation in context: inheritance, legacy units, lines, findings, derived fields."""

from __future__ import annotations

from typing import Literal

import pytest
from pydantic import Field, ValidationError

from plant_formats import documents
from plant_formats.core import Composition, Id, Provenance, Quantity, Strict, meta, quantity
from plant_formats.documents import Document
from plant_formats.findings import Finding
from plant_formats.validate import validate_text


class Section(Strict):
    id: Id
    provenance: Provenance | None = None
    pressure: quantity("pressure") | None = None  # type: ignore[valid-type]
    flow: Quantity | None = None
    feed: Composition | None = None


class Sample(Document):
    """A test-only format with quantities in nested objects."""

    schema_: Literal["pac/sample/0.1"] = Field(alias="schema")
    sections: list[Section] = []
    total: Quantity | None = meta(default=None, mode="derived")


@pytest.fixture(autouse=True)
def _register_sample(monkeypatch: pytest.MonkeyPatch) -> None:
    real = documents.formats
    monkeypatch.setattr(documents, "formats", lambda: {**real(), "sample": {"0.1": Sample}})


def rules(text: str) -> list[tuple[str, int]]:
    return [(f.rule, f.line) for f in validate_text(text, "plant.yaml")]


def test_provenance_inherited_from_section_and_document() -> None:
    text = """\
schema: pac/sample/0.1
provenance: specified
sections:
  - id: s1
    flow: {value: 10, unit: kg/h}
  - id: s2
    provenance: assumed
    flow: {value: 12, unit: kg/h}
"""
    assert rules(text) == []


def test_missing_provenance_is_reported_at_its_line_with_the_object_id() -> None:
    text = """\
schema: pac/sample/0.1
sections:
  - id: s1
    flow: {value: 10, unit: kg/h}
"""
    (finding,) = validate_text(text, "plant.yaml")
    assert (finding.rule, finding.line, finding.ids) == ("pac.provenance-missing", 4, ("s1",))
    assert str(finding).startswith("plant.yaml:4: error pac.provenance-missing [s1]: sections.0.flow")


def test_tbd_with_inherited_released_status() -> None:
    text = """\
schema: pac/sample/0.1
provenance: assumed
status: released
sections:
  - id: s1
    flow: {value: TBD, unit: kg/h}
"""
    assert rules(text) == [("pac.tbd-not-draft", 6)]


def test_legacy_unit_is_a_warning_with_the_ucum_code() -> None:
    text = """\
schema: pac/sample/0.1
provenance: given
sections:
  - id: s1
    pressure: {value: 6, unit: barg}
"""
    (finding,) = validate_text(text, "plant.yaml")
    assert (finding.rule, finding.level, finding.hint) == ("pac.unit-legacy", "warning", "write 'bar{g}'")


def test_dimension_error_points_at_the_field() -> None:
    text = """\
schema: pac/sample/0.1
provenance: given
sections:
  - id: s1
    pressure:
      value: 6
      unit: bar
"""
    (finding,) = validate_text(text, "plant.yaml")
    assert (finding.rule, finding.line, finding.ids) == ("pac.value-invalid", 5, ("s1",))
    assert "gauge or absolute" in finding.message


def test_union_errors_are_one_finding() -> None:
    text = """\
schema: pac/sample/0.1
provenance: given
sections:
  - id: s1
    flow: {value: lots, unit: kg/h}
"""
    assert rules(text) == [("pac.value-invalid", 5)]


def test_composition_sum_error() -> None:
    text = """\
schema: pac/sample/0.1
provenance: given
sections:
  - id: s1
    feed: {basis: mass, values: {water: 0.5, ethanol: 0.4}}
"""
    assert rules(text) == [("pac.value-invalid", 5)]


def test_derived_field_is_refused_in_a_source_file() -> None:
    with pytest.raises(ValidationError, match="derived"):
        Sample.model_validate({"schema": "pac/sample/0.1", "total": {"value": 1, "unit": "kg/h", "provenance": "calculated"}})


def test_finding_key_survives_a_line_change() -> None:
    a = Finding("f.yaml", 3, "error", "pac.x", "m", path=("a", 0))
    b = Finding("f.yaml", 9, "error", "pac.x", "m", path=("a", 0))
    assert a.key == b.key
    assert a.key != Finding("f.yaml", 3, "error", "pac.x", "m", path=("a", 1)).key


def test_empty_and_non_mapping_files() -> None:
    assert rules("") == [("pac.schema-missing", 1)]
    assert rules("- a\n- b\n") == [("pac.schema-missing", 1)]
