"""The component list: its cross-file check, and the ASU example's components and simulation basis."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from plant_formats.components import RULE, Components, cas_check_digit, component_findings
from plant_formats.simulation_basis import SimulationBasis
from plant_formats.validate import validate_file
from plant_formats.yamlio import load_with_lines

ROOT = Path(__file__).parents[1]
ASU = ROOT / "examples" / "asu-1"

COMPONENTS = """\
schema: pac/components/0.1
provenance: given
components:
  - {id: water, Label: Water}
  - {id: ethanol, Label: Ethanol}
"""


def _loaded(texts: dict[str, str]) -> dict:
    """Documents as ``plant.validate_plant`` loads them: alias -> (file, data, lines)."""
    out = {}
    for alias, text in texts.items():
        data, lines = load_with_lines(text)
        out[alias] = (f"{alias}.yaml", data, lines)
    return out


def test_compositions_name_listed_components() -> None:
    feed = """\
schema: pac/design-basis/0.8
provenance: specified
MaterialDefinition:
  - ID: feed
    Description: Feed
    MaterialClassID: raw_material
    composition: {basis: mass, values: {water: 0.5, methanol: 0.5}}
"""
    findings = component_findings(_loaded({"components": COMPONENTS, "design_basis": feed}))
    assert [(f.file, f.line, f.level, f.rule, f.ids) for f in findings] == [("design_basis.yaml", 7, "error", RULE, ("methanol",))]


def test_simulation_basis_component_keys_are_checked() -> None:
    basis = """\
schema: pac/simulation-basis/0.2
provenance: assumed
property_method:
  model: NRTL
  compounds: {acetone: Acetone}
  interaction_parameters:
    - {components: [water, benzene], kij: {value: 0.1, unit: "1"}}
specs:
  M101:
    recoveries: {water: {value: 1, unit: "1"}, toluene: {value: 0, unit: "1"}}
    recovery_outlet: out
"""
    findings = component_findings(_loaded({"components": COMPONENTS, "simulation_basis": basis}))
    assert sorted((f.line, f.ids) for f in findings) == [(5, ("acetone",)), (7, ("benzene",)), (10, ("toluene",))]


def test_headerless_files_get_warnings_and_no_list_checks_nothing() -> None:
    raw = "streams:\n  - {id: s1, composition: {basis: mole, values: {water: 0.2, hexane: 0.8}}}\n"
    findings = component_findings(_loaded({"components": COMPONENTS, "flowsheet": raw}))
    assert [(f.level, f.ids) for f in findings] == [("warning", ("hexane",))]
    assert component_findings(_loaded({"flowsheet": raw})) == []


def test_asu_files_are_clean_and_their_components_resolve() -> None:
    for name in ("components.yaml", "simulation-basis.yaml"):
        assert [str(f) for f in validate_file(ASU / name)] == []
    texts = {p.stem: p.read_text(encoding="utf-8") for p in ASU.glob("*.yaml")}
    assert component_findings(_loaded(texts)) == []


def test_asu_simulation_basis_keys_by_the_component_list() -> None:
    components = Components.model_validate(yaml.safe_load((ASU / "components.yaml").read_text(encoding="utf-8")))
    basis = SimulationBasis.model_validate(yaml.safe_load((ASU / "simulation-basis.yaml").read_text(encoding="utf-8")))
    ids = {c.id for c in components.components}
    assert set(basis.specs["V2101"].recoveries) == ids
    assert basis.tear_streams == ["S5", "S5B", "S16"]
    assert [c.id for c in basis.cases if c.default] == ["design"]


@pytest.mark.parametrize(("cas", "valid"), [("7732-18-5", True), ("124-38-9", True), ("7440-37-1", True), ("7732-18-4", False), ("64-17-6", False)])
def test_cas_check_digit(cas: str, valid: bool) -> None:
    assert cas_check_digit(cas) is valid
