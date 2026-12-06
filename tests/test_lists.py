"""Lists, datasheets and pipe classes beyond the conformance cases: the ASU example as a whole
plant, Gate D, references into a P&ID, the JSON Schemas and PaC's datasheet overlays."""

from __future__ import annotations

import shutil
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


def test_asu_with_lists_and_datasheets_is_clean(tmp_path: Path) -> None:
    plant = tmp_path / "asu-1"
    shutil.copytree(ASU, plant)
    manifest = yaml.safe_load((plant / "plant.yaml").read_text(encoding="utf-8"))
    manifest["documents"].update(ASU_DOCUMENTS)
    manifest["order"] += list(ASU_DOCUMENTS)
    (plant / "plant.yaml").write_text(yaml.safe_dump(manifest, sort_keys=False), encoding="utf-8")
    assert [str(f) for f in validate_file(plant)] == []


def test_asu_lists_follow_the_plants_tagging() -> None:
    """Every tag of the ASU lists matches tagging.yaml, and every class its code (no finding)."""
    loaded = {}
    for alias, rel in {"tagging": "tagging.yaml", **ASU_DOCUMENTS}.items():
        data, lines = load_with_lines((ASU / rel).read_text(encoding="utf-8"))
        loaded[alias] = (str(ASU / rel), data, lines)
    assert [str(f) for f in plant_findings(loaded)] == []
    equipment = loaded["equipment_list"][1]["equipment"]
    assert len({item["TagName"] for item in equipment}) == len(equipment) == 13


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
        {"pid": "pid.dexpi.yaml", "equipment_list": "equipment-list.yaml", "ds_p101": "ds.yaml"},
        {"pid.dexpi.yaml": PID, "equipment-list.yaml": LIST_WITH_PID, "ds.yaml": SHEET},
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


@pytest.mark.parametrize("name", ["equipment-list", "line-list", "instrument-list", "datasheet", "pipe-classes"])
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
