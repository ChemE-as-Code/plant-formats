"""Lists, datasheets and pipe classes beyond the conformance cases: the ASU example as a whole
plant, Gate D, references into a P&ID, the JSON Schemas and PaC's datasheet overlays."""

from __future__ import annotations

from pathlib import Path

import jsonschema
import pytest
import yaml

from plant_formats import overlay, schema
from plant_formats.lists import plant_findings
from plant_formats.validate import validate_file, validate_text
from plant_formats.yamlio import load_with_lines

ROOT = Path(__file__).parents[1]
ASU = ROOT / "examples" / "asu-1"
FILES = ROOT / "conformance" / "files"

#: The documents this family adds to the ASU example, in their order after the existing ones.
ASU_DOCUMENTS = {
    "pipe_classes": "pipe-classes.yaml",
    "equipment_list": "equipment-list.yaml",
    "line_list": "line-list.yaml",
    "special_item_list": "special-item-list.yaml",
    "instrument_list": "instrument-list.yaml",
    "ds_k1101": "datasheets/eq_k1101.yaml",
    "ds_c3101": "datasheets/eq_c3101.yaml",
    "ds_p4101a": "datasheets/eq_p4101a.yaml",
    "ds_t4101": "datasheets/eq_t4101.yaml",
}


def _plant(tmp_path: Path, documents: dict[str, str], files: dict[str, str]) -> Path:
    for name, text in files.items():
        (tmp_path / name).write_text(text, encoding="utf-8")
    manifest = {"schema": "pac/plant/0.1", "documents": documents, "order": list(documents)}
    (tmp_path / "plant.yaml").write_text(yaml.safe_dump(manifest, sort_keys=False), encoding="utf-8")
    return tmp_path


def test_asu_declares_lists_and_datasheets_and_is_clean() -> None:
    manifest = yaml.safe_load((ASU / "plant.yaml").read_text(encoding="utf-8"))
    assert ASU_DOCUMENTS.items() <= manifest["documents"].items()
    assert [str(f) for f in validate_file(ASU)] == []


def test_asu_lists_follow_the_plants_tagging() -> None:
    """Every tag of the ASU lists matches tagging.yaml, and every class its code (no finding)."""
    loaded = {}
    for alias, rel in {"tagging": "tagging.yaml", **ASU_DOCUMENTS}.items():
        data, lines = load_with_lines((ASU / rel).read_text(encoding="utf-8"))
        loaded[alias] = (str(ASU / rel), data, lines)
    assert [str(f) for f in plant_findings(loaded)] == []
    equipment = loaded["equipment_list"][1]["equipment"]
    assert len({item["TagName"] for item in equipment}) == len(equipment) == 40  # the library's full list


LIST_WITH_PID = """\
schema: pac/equipment-list/0.1
pid: pid
equipment:
  - id: eq_p101
    TagName: {ref: "pid#Equipment[eq_p101].TagName"}
    UpperLimitDesignPressure: {ref: "pid#Equipment[eq_p101].Chambers[design].UpperLimitDesignPressure"}
"""

PID = """\
Equipment:
  - id: eq_p101
    type: CentrifugalPump
    TagName: P-101
    Chambers:
      - {id: design, UpperLimitDesignPressure: {value: 10, unit: "bar{g}", provenance: assumed}}
"""

SHEET = """\
schema: pac/datasheet/0.3
equipment: eq_p101
mechanical:
  design:
    'upper limit design pressure': {ref: "equipment_list#equipment[eq_p101].UpperLimitDesignPressure"}
    'upper limit design temperature': {ref: "equipment_list#equipment[eq_p101].UpperLimitDesignPressure"}
"""


def test_datasheet_refers_through_the_list_to_the_pid(tmp_path: Path) -> None:
    """The target state: the list refers into the DEXPI P&ID, the datasheet to the list; the
    dimension check follows the chain to the P&ID's quantity."""
    plant = _plant(
        tmp_path,
        {"pid": "pid.yaml", "equipment_list": "equipment-list.yaml", "ds_p101": "ds.yaml"},
        {"pid.yaml": PID, "equipment-list.yaml": LIST_WITH_PID, "ds.yaml": SHEET},
    )
    found = [(f.rule, f.line, f.path[-1]) for f in validate_file(plant)]
    assert found == [("pac.ref-type", 6, "upper limit design temperature")]


def test_a_list_names_a_pid_the_plant_does_not_declare(tmp_path: Path) -> None:
    plant = _plant(tmp_path, {"equipment_list": "equipment-list.yaml"}, {"equipment-list.yaml": LIST_WITH_PID})
    found = [(f.rule, f.line) for f in validate_file(plant)]
    assert ("pac.id-unresolved", 2) in found


def test_gate_d_names_the_field() -> None:
    text = LIST_WITH_PID.replace('TagName: {ref: "pid#Equipment[eq_p101].TagName"}', "TagName: P-101")
    (finding,) = validate_text(text, "equipment-list.yaml")
    assert finding.rule == "pac.value-invalid"
    assert "equipment[eq_p101].TagName is written as a value, but the P&ID (pid) owns it" in finding.message


def test_value_or_ref_reports_only_the_branch_written() -> None:
    """A wrong quantity reports the quantity's error, not also "or a ref"."""
    text = "schema: pac/equipment-list/0.1\nprovenance: assumed\nequipment:\n  - {id: eq_p101, UpperLimitDesignPressure: {value: 1, unit: K}}\n"
    (finding,) = validate_text(text)
    assert finding.message == "equipment.0.UpperLimitDesignPressure: 'K' is not a unit of pressure"


@pytest.mark.parametrize("name", ["equipment-list", "line-list", "instrument-list", "special-item-list", "datasheet", "pipe-classes"])
def test_valid_files_pass_their_json_schema(name: str) -> None:
    """A tool that only has the JSON Schema accepts every valid file of the family."""
    schemas = schema.format_schemas()
    file_schema = next(s for f, s in schemas.items() if f.startswith(f"{name}-"))
    expected = yaml.safe_load((FILES / name / "expected.yaml").read_text(encoding="utf-8"))
    valid = [f for f, findings in expected.items() if not findings]
    assert valid
    for file in valid:
        data = yaml.safe_load((FILES / name / file).read_text(encoding="utf-8"))
        jsonschema.Draft202012Validator(file_schema).validate(data)


def test_asu_examples_pass_their_json_schema() -> None:
    schemas = schema.format_schemas()
    for rel in ASU_DOCUMENTS.values():
        data = yaml.safe_load((ASU / rel).read_text(encoding="utf-8"))
        name, version = data["schema"].split("/")[1:]
        jsonschema.Draft202012Validator(schemas[f"{name}-{version}.schema.json"]).validate(data)


#: CFIHOS-named fields of Plant as Code's datasheet overlays (formats/datasheets,
#: datasheets-process, datasheets-hazardous-area; CC BY 4.0): PaC path -> path in pac/datasheet/0.3.
PAC_CFIHOS_FIELDS = {
    "weights.'dry weight'": "mechanical.weights.'dry weight'",
    "weights.'operating weight'": "mechanical.weights.'operating weight'",
    "weights.'shell operating weight'": "mechanical.weights.'shell operating weight'",
    "hydraulic.efficiency": "mechanical.hydraulic.efficiency",
    "hydraulic.'net positive suction head required'": "mechanical.hydraulic.'net positive suction head required'",
    "hydraulic.'normal operating pressure drop'": "mechanical.hydraulic.'normal operating pressure drop'",
    "orientation": "mechanical.orientation",
    "'normal operating pressure'": "process.'normal operating pressure'",
    "'explosion protection concept'": "hazardous_area.'explosion protection concept'",
    "'explosion protection gas group'": "hazardous_area.'explosion protection gas group'",
    "'explosion protection dust group'": "hazardous_area.'explosion protection dust group'",
    "'explosion protection temperature class'": "hazardous_area.'explosion protection temperature class'",
    "'equipment protection level'": "hazardous_area.'equipment protection level'",
    "'hazardous area certification standard'": "hazardous_area.'hazardous area certification standard'",
    "'explosion protection zone'": "hazardous_area.'explosion protection zone'",
}


def test_datasheet_overlay_keeps_pacs_cfihos_names() -> None:
    fields = {entry["path"]: entry for entry in overlay.all_overlays()["datasheet.overlay.yaml"]["fields"]}
    missing = [pac for pac, ours in PAC_CFIHOS_FIELDS.items() if ours not in fields]
    assert missing == []
    assert fields["hazardous_area.'explosion protection zone'"]["mode"] == "derived"
    assert fields["mechanical.design.'upper limit design pressure'"]["mode"] == "value_or_ref"
    assert fields["mechanical.design.'upper limit design pressure'"]["dimension"] == "pressure"


# ---- ADR 0003: lists 0.2 and extension keys ---------------------------------------------------


def test_extension_keys_are_kept_and_written_back() -> None:
    """A tool's x- keys on a document, an item and a nested object survive a round trip and are
    never validated."""
    from plant_formats.lists import EquipmentList

    data = {
        "schema": "pac/equipment-list/0.2",
        "x-cheme": {"generated-by": "cheme", "anything": [1, {"provenance": "estimated"}]},
        "equipment": [{"id": "eq_v101", "x-cheme": {"variant": "standard"}, "dimensions": {"x-cheme": {"fingerprint": "abc"}}}],
    }
    model = EquipmentList.model_validate(data)
    assert model.extensions == {"x-cheme": data["x-cheme"]}
    assert model.equipment[0].extensions == {"x-cheme": {"variant": "standard"}}
    dumped = model.model_dump(by_alias=True, exclude_none=True, exclude_defaults=True)
    assert dumped["x-cheme"] == data["x-cheme"]
    assert dumped["equipment"][0]["x-cheme"] == {"variant": "standard"}
    assert dumped["equipment"][0]["dimensions"]["x-cheme"] == {"fingerprint": "abc"}
    # A legacy provenance word inside an extension is the tool's business: no warning.
    assert validate_text(yaml.safe_dump(data, sort_keys=False)) == []


def test_a_value_carries_no_extension_keys_and_other_keys_stay_refused() -> None:
    text = "schema: pac/equipment-list/0.2\nprovenance: assumed\nequipment:\n  - {id: eq_v101, UpperLimitDesignPressure: {value: 1, unit: 'bar{g}', x-cheme: 1}}\n"
    assert [f.rule for f in validate_text(text)] == ["pac.field-unknown"]
    assert [f.rule for f in validate_text(text.replace("x-cheme: 1}}", "}, x_cheme: 1}"))] == ["pac.field-unknown"]


def test_the_json_schema_allows_extension_keys_on_objects_only() -> None:
    schemas = schema.format_schemas()
    equipment = schemas["equipment-list-0.2.schema.json"]
    assert "^x-[a-z][a-z0-9-]*$" in equipment["patternProperties"]
    assert "^x-[a-z][a-z0-9-]*$" in equipment["$defs"]["Equipment"]["patternProperties"]
    assert "patternProperties" not in schema.core_schema()["$defs"]["Quantity"]
    validator = jsonschema.Draft202012Validator(equipment)
    assert validator.is_valid({"schema": "pac/equipment-list/0.2", "x-pac": {"a": 1}, "equipment": []})
    assert not validator.is_valid({"schema": "pac/equipment-list/0.2", "y-pac": 1, "equipment": []})


@pytest.mark.parametrize("name", ["equipment-list", "line-list"])
def test_version_0_2_reads_0_1_files(name: str) -> None:
    from plant_formats.documents import formats

    assert formats()[name]["0.1"] is formats()[name]["0.2"]
    for file in ("el-valid.yaml",) if name == "equipment-list" else ("ll-valid.yaml",):
        text = (FILES / name / file).read_text(encoding="utf-8")
        assert text.startswith(f"schema: pac/{name}/0.1")
        assert validate_text(text) == []


def test_pid_names_one_or_several_pids() -> None:
    from plant_formats.lists import EquipmentList

    one = EquipmentList.model_validate({"schema": "pac/equipment-list/0.2", "pid": "pid"})
    several = EquipmentList.model_validate({"schema": "pac/equipment-list/0.2", "pid": ["pid_p_01", "pid_p_02"]})
    assert (one.pids(), several.pids()) == (["pid"], ["pid_p_01", "pid_p_02"])
    for bad in ([], ["P-01"], "P-01"):
        assert [f.rule for f in validate_text(yaml.safe_dump({"schema": "pac/equipment-list/0.2", "pid": bad}))] == ["pac.value-invalid"]


def test_dimensions_agree_with_the_datasheet_in_any_unit(tmp_path: Path) -> None:
    """1200 mm and 1.2 m agree; 3.2 t and 3.5 t do not, nor do the support types (warnings)."""
    plant = ROOT / "conformance" / "plants" / "lists-0.2"
    found = [(f.level, f.path[-1]) for f in validate_file(plant) if f.rule == "pac.value-conflict" and "dimensions" in f.path]
    assert found == [("warning", "dry weight"), ("warning", "support type")]


def test_a_free_keyed_mapping_keeps_its_x_keys_as_data() -> None:
    """Only an object a model reads has extension keys: a ``facts`` entry named ``x-p`` is a fact,
    and its legacy provenance word is still reported."""
    text = (ASU / "simulation-basis.yaml").read_text(encoding="utf-8")
    text = text.replace("      is_polar: true\n", '      is_polar: true\n      x-p: {value: 1, unit: "1", provenance: estimated}\n')
    found = [(f.rule, f.path) for f in validate_text(text) if f.rule == "pac.provenance-legacy"]
    assert found == [("pac.provenance-legacy", ("property_method", "selection", "facts", "x-p", "provenance"))]


def test_dimensions_are_compared_with_the_first_datasheet_of_an_item(tmp_path: Path) -> None:
    """A second datasheet of an item is pac.id-duplicate; the dimensions are checked against the
    first, as the id check keeps it."""
    listed = "schema: pac/equipment-list/0.2\nprovenance: assumed\nequipment:\n  - {id: eq_v101, dimensions: {'dry weight': {value: 3, unit: t}}}\n"
    sheet = "schema: pac/datasheet/0.3\nprovenance: assumed\nequipment: eq_v101\nmechanical:\n  weights: {'dry weight': {value: %s, unit: t}}\n"
    plant = _plant(
        tmp_path,
        {"equipment_list": "el.yaml", "ds_a": "a.yaml", "ds_b": "b.yaml"},
        {"el.yaml": listed, "a.yaml": sheet % 3, "b.yaml": sheet % 4},
    )
    found = sorted((f.rule, f.file.rsplit("/", 1)[-1]) for f in validate_file(plant))
    assert found == [("pac.id-duplicate", "b.yaml")]


@pytest.mark.parametrize(("name", "pid", "valid"), [
    ("equipment-list-0.2", "pid_p_01", True),
    ("equipment-list-0.2", ["pid_p_01", "pid_p_02"], True),
    ("equipment-list-0.2", "P-01", False),
    ("equipment-list-0.2", [], False),
    ("equipment-list-0.2", ["P-01"], False),
    ("equipment-list-0.2", ["a", "a"], False),
    ("instrument-list-0.1", "pid_p_01", True),
    ("instrument-list-0.1", ["pid_p_01"], False),
])
def test_the_json_schema_and_the_models_agree_on_pid(name: str, pid: object, valid: bool) -> None:
    schema_id, version = name.rsplit("-", 1)
    data = {"schema": f"pac/{schema_id}/{version}", "pid": pid}
    assert jsonschema.Draft202012Validator(schema.format_schemas()[f"{name}.schema.json"]).is_valid(data) is valid
    assert (validate_text(yaml.safe_dump(data)) == []) is valid
