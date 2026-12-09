"""Vector quantities in the core types, hazardous areas' points, and the list/datasheet crosswalk
(ADR 0004)."""

from __future__ import annotations

import pytest
from pydantic import BaseModel, ValidationError

from plant_formats import core, layout
from plant_formats.core import Quantity, VectorQuantity, vector
from plant_formats.lists import CROSSWALK, Datasheet, EquipmentList, _same
from plant_formats.validate import validate_text

HA = """\
schema: pac/hazardous-areas/{version}
provenance: assumed
classification_basis: {{method: test, standards: [IEC 60079-10-1]}}
substances:
  - {{id: n2, component: nitrogen, kind: asphyxiant}}
sources_of_release:
  - {{id: vent, substance: n2, grade_of_release: primary, type: vent, point: {point}, extent: [{{shape: sphere, radius: {{value: 5, unit: m}}}}]}}
"""


def _rules(text: str) -> list[tuple[str, str]]:
    return [(f.level, f.rule) for f in validate_text(text)]


def test_the_layout_vector_types_are_the_core_ones() -> None:
    assert layout.Lengths is core.VectorQuantity
    assert layout.Point3 is core.Point3 and layout.Path3 is core.Path3


def test_a_vector_quantity_checks_its_dimension_and_count() -> None:
    class M(BaseModel):
        p: vector("length", 3, what="a point")  # type: ignore[valid-type]
        f: vector("mass_flow")  # type: ignore[valid-type]

    m = M.model_validate({"p": {"value": [1, 2, 3], "unit": "m"}, "f": {"value": [1.0, 2.0], "unit": "kg/h"}})
    assert isinstance(m.p, VectorQuantity) and isinstance(m.p, Quantity)
    with pytest.raises(ValidationError, match="a point has 3 numbers"):
        M.model_validate({"p": {"value": [1, 2], "unit": "m"}, "f": {"value": [1.0], "unit": "kg/h"}})
    with pytest.raises(ValidationError):
        M.model_validate({"p": {"value": [1, 2, 3], "unit": "s"}, "f": {"value": [1.0], "unit": "kg/h"}})
    with pytest.raises(ValueError, match="unknown dimension"):
        vector("colour")


def test_a_point_is_a_vector_quantity_and_the_old_spelling_reads_with_a_warning() -> None:
    assert _rules(HA.format(version="0.3", point="{value: [3, 2, 12], unit: m}")) == []
    old = _rules(HA.format(version="0.2", point="{x: 3, y: 2, z: 12, unit: m}"))
    assert old == [("warning", "pac.value-legacy")]
    # the old spelling is read in a 0.3 file too, and still checked for a length unit
    assert _rules(HA.format(version="0.3", point="{x: 3, y: 2, z: 12, unit: m}")) == [("warning", "pac.value-legacy")]
    assert ("error", "pac.value-invalid") in _rules(HA.format(version="0.3", point="{x: 3, y: 2, z: 12, unit: s}"))


def _without_provenance(version: str, point: str) -> str:
    """The file without its document provenance; the radius states its own."""
    text = HA.format(version=version, point=point).replace("provenance: assumed\n", "")
    return text.replace("radius: {value: 5, unit: m}", "radius: {value: 5, unit: m, provenance: given}")


def test_a_point_in_the_new_spelling_needs_a_provenance_like_any_quantity() -> None:
    assert _rules(_without_provenance("0.3", "{value: [3, 2, 12], unit: m}")) == [("error", "pac.provenance-missing")]
    assert _rules(_without_provenance("0.3", "{value: [3, 2, 12], unit: m, provenance: given}")) == []
    # 0.2 could not write one: no provenance is asked of a point in its spelling
    assert _rules(_without_provenance("0.2", "{x: 3, y: 2, z: 12, unit: m}")) == [("warning", "pac.value-legacy")]


@pytest.mark.parametrize(
    ("a", "b", "same"),
    [
        ({"value": 10.0, "unit": "bar{g}"}, {"value": 11.01325, "unit": "bar{a}"}, True),
        ({"value": 10.0, "unit": "bar{g}"}, {"value": 10.0, "unit": "bar{a}"}, False),
        ({"value": 200.0, "unit": "Cel"}, {"value": 473.15, "unit": "K"}, True),
        ({"value": 1.2, "unit": "m"}, {"value": 1200.0, "unit": "mm"}, True),
        ({"value": "TBD", "unit": "m", "status": "draft"}, {"value": 1.0, "unit": "m"}, True),
    ],
)
def test_values_are_compared_in_a_common_unit(a: dict, b: dict, same: bool) -> None:
    assert _same(Quantity.model_validate(a), Quantity.model_validate(b)) is same


def test_every_crosswalk_path_is_a_field_of_both_models() -> None:
    item = EquipmentList.model_fields["equipment"].annotation.__args__[0]  # type: ignore[union-attr]
    mechanical = Datasheet.model_fields["mechanical"].annotation.__args__[0]  # type: ignore[union-attr]
    for list_steps, sheet_steps in CROSSWALK:
        for model, steps in ((item, list_steps), (mechanical, sheet_steps)):
            for step in steps:
                field = model.model_fields[step]
                model = next((a for a in getattr(field.annotation, "__args__", (field.annotation,)) if isinstance(a, type) and issubclass(a, BaseModel)), None)
