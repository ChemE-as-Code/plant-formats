"""Batch recipes: the lactic-acid-1 example, the ISA-88 hierarchy, and typed ids across a plant."""

from __future__ import annotations

import shutil
from pathlib import Path

import jsonschema
import pytest
import yaml
from pydantic import ValidationError

from plant_formats.recipe import BatchmlRecipe
from plant_formats.typed_ids import ids_at, typed_ids
from plant_formats.validate import validate_file

ROOT = Path(__file__).parents[1]
LACTIC = ROOT / "examples" / "lactic-acid-1"
RECIPE = LACTIC / "fermentation.batchml.yaml"


def _recipe() -> dict:
    return yaml.safe_load(RECIPE.read_text(encoding="utf-8"))


def test_lactic_example_is_clean() -> None:
    assert [str(f) for f in validate_file(LACTIC)] == []


def test_lactic_recipe_follows_the_library_recipe() -> None:
    recipe = BatchmlRecipe.model_validate(_recipe()).MasterRecipe
    assert recipe is not None
    unit = recipe.RecipeElement[0].RecipeElement[0]
    assert unit.RecipeElementType == "UnitProcedure"
    assert len(unit.EquipmentRequirement[0].EquipmentID) == 16
    durations = {op.ID: op.Parameter[0].Value.value for op in unit.RecipeElement}  # type: ignore[union-attr]
    assert durations == {"fill": 4, "ferment": 146.07, "harvest": 4, "cip": 1.25, "sip": 2.75}
    assert sum(v for k, v in durations.items() if k != "ferment") == 12  # SRC-1's turnaround


def test_lactic_recipe_matches_its_json_schema() -> None:
    schema = yaml.safe_load((ROOT / "schemas" / "batchml-recipe-0.2.schema.json").read_text(encoding="utf-8"))
    jsonschema.validate(_recipe(), schema)


def test_typed_ids_of_a_recipe() -> None:
    found = {(".".join(map(str, path)), value) for path, value, _ in typed_ids(BatchmlRecipe.model_validate(_recipe()))}
    assert ("MasterRecipe.Header.ProductID", "int_broth") in found
    assert ("MasterRecipe.Formula.Parameter.0.MaterialID", "int_sterile_medium") in found
    assert ("MasterRecipe.RecipeElement.0.RecipeElement.0.EquipmentRequirement.0.EquipmentID.15", "eq_r201p") in found


def test_ids_at_walks_lists_and_mappings() -> None:
    data = {"units": [{"items": [{"id": "a"}, {"ID": "B"}]}, {"items": [{"id": "c"}]}], "cases": {"x": 1}}
    assert ids_at(data, "units[*].items[*]") == {"a", "B", "c"}
    assert ids_at(data, "cases[*]") == {"x"}
    assert ids_at(data, "missing[*]") == set()


def test_a_wrong_material_id_is_found_across_the_plant(tmp_path: Path) -> None:
    plant = tmp_path / "lactic"
    shutil.copytree(LACTIC, plant)
    text = (plant / RECIPE.name).read_text(encoding="utf-8")
    (plant / RECIPE.name).write_text(text.replace("MaterialID: int_inoculum", "MaterialID: int_inoculm"), encoding="utf-8")
    found = [(f.rule, f.ids) for f in validate_file(plant)]
    assert found == [("pac.id-unresolved", ("int_inoculm",))]


@pytest.mark.parametrize(
    ("parent", "child", "valid"),
    [
        ("Procedure", "UnitProcedure", True),
        ("Procedure", "Operation", True),
        ("UnitProcedure", "Procedure", False),
        ("Operation", "Operation", False),
        ("Operation", "Other", True),
    ],
)
def test_procedural_hierarchy(parent: str, child: str, valid: bool) -> None:
    element = {"ID": "b", "RecipeElementType": parent, "RecipeElement": [{"ID": "c", "RecipeElementType": child}]}
    data = {"schema": "pac/batchml-recipe/0.2", "MasterRecipe": {"ID": "r", "RecipeElement": [
        {"ID": "a", "RecipeElementType": "Procedure", "RecipeElement": [element]} if parent != "Procedure" else element
    ]}}
    if valid:
        BatchmlRecipe.model_validate(data)
    else:
        with pytest.raises(ValidationError, match="below its parent"):
            BatchmlRecipe.model_validate(data)
