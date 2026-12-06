"""The safety family across documents: tags, SIFs against the C&E, and the ASU-1 example."""

from __future__ import annotations

import shutil
from pathlib import Path

import yaml

from plant_formats.cause_effect import CauseEffect
from plant_formats.hazop import Hazop
from plant_formats.safety import safety_findings, tags
from plant_formats.validate import validate_file
from plant_formats.yamlio import load_with_lines

ROOT = Path(__file__).parents[1]
ASU = ROOT / "examples" / "asu-1"
SAFETY = {"cause_effect": "cause-effect.yaml", "hazop": "hazop.yaml", "relief_cases": "relief-cases.yaml", "hazardous_areas": "hazardous-areas.yaml"}


def test_asu_safety_documents_are_clean(tmp_path: Path) -> None:
    """The plant, with the safety documents declared as reported in the PR, validates clean."""
    plant = tmp_path / "asu-1"
    shutil.copytree(ASU, plant)
    manifest = yaml.safe_load((plant / "plant.yaml").read_text(encoding="utf-8"))
    manifest["documents"].update(SAFETY)
    manifest["order"] += list(SAFETY)
    (plant / "plant.yaml").write_text(yaml.safe_dump(manifest, sort_keys=False), encoding="utf-8")
    assert [str(f) for f in validate_file(plant)] == []


def test_asu_tags_follow_its_tagging() -> None:
    # every tag the safety documents name is an equipment, instrument or line tag of ASU-1
    loaded = {}
    for alias, name in {"tagging": "tagging.yaml", **SAFETY}.items():
        data, lines = load_with_lines((ASU / name).read_text(encoding="utf-8"))
        loaded[alias] = (name, data, lines)
    assert safety_findings(loaded) == []
    hazop = Hazop.model_validate(loaded["hazop"][1])
    found = dict(tags(hazop))
    assert found[("safeguards", 4, "plant", 0)] == "SSHH-3108"
    assert found[("nodes", 0, "lines", 2)] == "AIR-3002"


def _loaded(**documents: object) -> dict:
    out = {}
    for alias, data in documents.items():
        text = yaml.safe_dump(data, sort_keys=False)
        parsed, lines = load_with_lines(text)
        out[alias] = (f"{alias}.yaml", parsed, lines)
    return out


TAGGING = {
    "schema": "pac/tagging/0.1",
    "equipment_tag": {"pattern": "^(?<code>[A-Z]{1,2})-(?<seq>[0-9]{3})$"},
    "instrument_tag": {"pattern": "^(?<letters>[A-Z]{2,6})-(?<loop>[0-9]{3})$"},
    "line_number": {"pattern": "^(?<fluid>[A-Z]{2,4})-(?<seq>[0-9]{4})$"},
}
RELIEF = {
    "schema": "pac/relief-cases/0.2",
    "devices": [{"id": "psv_101", "device": "PSV-101", "protects": ["V-101", "V-102"]}],
}


def test_tags_against_a_shared_list() -> None:
    # a shared list of equipment tags is the register for equipment tags, not for instruments
    equipment_list = {"schema": "pac/equipment-list/0.1", "items": [{"tag": "V-101"}]}
    findings = safety_findings(_loaded(tagging=TAGGING, equipment=equipment_list, relief_cases=RELIEF))
    assert [(f.rule, f.ids) for f in findings] == [("pac.tag-unknown", ("V-102",))]
    # without a list nothing is unknown; without tagging nothing is invalid
    assert safety_findings(_loaded(tagging=TAGGING, relief_cases=RELIEF)) == []
    assert safety_findings(_loaded(relief_cases={**RELIEF, "devices": [{**RELIEF["devices"][0], "device": "relief valve 1"}]})) == []


def test_unknown_or_invalid_safety_documents_are_skipped() -> None:
    # a document that does not validate gets its own findings, not cross-document ones
    broken = {**RELIEF, "devices": [{"id": "psv_101", "device": "bad tag", "protects": []}]}
    assert safety_findings(_loaded(tagging=TAGGING, relief_cases=broken)) == []


def test_cause_effect_reads_pac_0_3_and_0_4() -> None:
    for version in ("0.3", "0.4"):
        model = CauseEffect.model_validate({
            "schema": f"pac/cause-effect/{version}",
            "causes": {"C-1": {"title": "t", "initiators": [{"function": "pif_1"}]}},
            "effects": {"E-1": {"final_elements": ["xv_1"], "action": "close"}},
            "functions": {"F-1": {"title": "f", "class": "process", "causes": ["C-1"], "effects": {"E-1": None}}},
        })
        assert model.functions["F-1"].class_ == "process"
