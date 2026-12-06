"""The plant manifest: cross-file references, the ASU example, and conformance plants."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from plant_formats.plant import Plant
from plant_formats.tagging import Tagging, dexpi_classes, match_tag
from plant_formats.validate import validate_file

ROOT = Path(__file__).parents[1]
ASU = ROOT / "examples" / "asu-1"
PLANTS = ROOT / "conformance" / "plants"
EXPECTED = yaml.safe_load((PLANTS / "expected.yaml").read_text(encoding="utf-8"))


def test_asu_example_is_clean() -> None:
    assert [str(f) for f in validate_file(ASU)] == []


def test_asu_tags_follow_its_tagging_and_classes() -> None:
    tagging = Tagging.model_validate(yaml.safe_load((ASU / "tagging.yaml").read_text(encoding="utf-8")))
    for item in yaml.safe_load((ASU / "equipment-list.yaml").read_text(encoding="utf-8"))["equipment"]:
        assert item["type"] in dexpi_classes(item["TagName"], tagging), item["TagName"]
    assert match_tag("LSHH-1106", tagging, "instrument")["loop"] == "1106"
    assert match_tag("CHWR-3001", tagging, "line")["fluid"] in (tagging.fluid_codes or {})


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_conformance_plant(name: str) -> None:
    plant_dir = PLANTS / name
    found = sorted(
        (str(Path(f.file).relative_to(plant_dir)), f.rule, f.line) for f in validate_file(plant_dir)
    )
    assert found == sorted((e["file"], e["rule"], e["line"]) for e in EXPECTED[name])


def test_every_plant_has_expectations() -> None:
    assert {p.name for p in PLANTS.iterdir() if p.is_dir()} == set(EXPECTED)


@pytest.mark.parametrize(
    ("documents", "order", "message"),
    [
        ({"Design": "a.yaml"}, [], "alias"),
        ({"a": "/etc/passwd"}, [], "inside the plant"),
        ({"a": "../other/a.yaml"}, [], "inside the plant"),
        ({"a": "a.yaml"}, ["a", "b"], "undeclared"),
        ({"a": "a.yaml"}, ["a", "a"], "twice"),
    ],
)
def test_manifest_rules(documents: dict, order: list, message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        Plant.model_validate({"schema": "pac/plant/0.1", "documents": documents, "order": order})


def test_dexpi_yaml_is_left_to_pydexpi(tmp_path: Path) -> None:
    """A *.dexpi.yaml document is pyDEXPI's (decision 10): checked by it when installed, otherwise
    reported as not checked, never searched for quantities or references here."""
    (tmp_path / "pid.dexpi.yaml").write_text("model: {class: EngineeringModel}\nnot_a_quantity: {value: 1, unit: Foo}\n", encoding="utf-8")
    (tmp_path / "plant.yaml").write_text("schema: pac/plant/0.1\ndocuments:\n  pid: pid.dexpi.yaml\n", encoding="utf-8")
    rules = {f.rule for f in validate_file(tmp_path)}
    try:
        import pydexpi.loaders.yaml_notation  # noqa: F401
    except ImportError:
        assert rules == {"pac.dexpi-unchecked"}
    else:
        assert "pac.unit-legacy" not in rules and "pac.value-invalid" not in rules
