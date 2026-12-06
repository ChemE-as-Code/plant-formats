"""Generated PaC overlays: committed copies are current, they cover PaC's own tagging overlay,
and every path they name exists in the format."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Literal

import pytest

from plant_formats import overlay
from plant_formats.cli import main
from plant_formats.core import Composition, Id, Quantity, Ref, Strict, meta, quantity
from plant_formats.documents import Document, formats

ROOT = Path(__file__).parents[1]

#: Plant as Code's formats/tagging.overlay.yaml (CC BY 4.0): path -> (type, mode, required).
PAC_TAGGING = {
    "structure.unit": ("text", "value", False),
    "equipment_tag.pattern": ("text", "value", True),
    "equipment_codes": ("mapping", "value", False),
    "equipment_codes[*]": ("list", "value", False),
    "instrument_tag.pattern": ("text", "value", True),
    "instrument_tag.loop_prefix": ("mapping", "value", False),
    "instrument_tag.loop_prefix.group": ("text", "value", False),
    "instrument_tag.loop_prefix.digits": ("number", "value", False),
    "line_number.pattern": ("text", "value", True),
    "line_designation.pattern": ("text", "value", False),
    "fluid_codes": ("mapping", "value", False),
    "fluid_codes[*]": ("text", "value", False),
}

#: Differences from PaC's tagging overlay that cannot be avoided: path -> the reason. None at
#: present; the generated overlay names every PaC path with the same type, mode and required,
#: and adds the entries PaC leaves implicit (each nested section, ``equipment_codes[*][*]``).
ALLOWED_DIFFERENCES: dict[str, str] = {}


def _entries(data: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {entry["path"]: entry for entry in data["fields"]}


def test_committed_overlays_match_the_models() -> None:
    assert overlay.stale(ROOT / "overlays") == [], "run: plant-formats overlay --out overlays"


def test_every_format_has_an_overlay() -> None:
    assert sorted(overlay.all_overlays()) == sorted(f"{name}.overlay.yaml" for name in formats())


def test_generated_tagging_covers_pac_tagging_overlay() -> None:
    generated = _entries(overlay.all_overlays()["tagging.overlay.yaml"])
    differences = {}
    for path, expected in PAC_TAGGING.items():
        entry = generated.get(path)
        found = (entry["type"], entry["mode"], entry.get("required", False)) if entry else None
        if found != expected:
            differences[path] = f"PaC {expected}, generated {found}"
    assert {p: d for p, d in differences.items() if p not in ALLOWED_DIFFERENCES} == {}
    assert sorted(ALLOWED_DIFFERENCES) == sorted(differences), "remove allow-list entries that no longer differ"


def test_tagging_sections_follow_pac() -> None:
    sections = overlay.all_overlays()["tagging.overlay.yaml"]["sections"]
    assert [s["path"] for s in sections] == [
        "structure", "equipment_tag", "equipment_codes", "instrument_tag", "line_number", "line_designation", "fluid_codes",
    ]
    assert {s["path"]: s["standard"] for s in sections}["equipment_tag"] == "DEXPI 2.0.1 TagName"


# Every overlay path must exist in the format; checked against the JSON Schema, which is
# generated independently of the overlay walker.

_STEP = re.compile(r"\[\*\]|'[^']*'|[A-Za-z0-9_\-]+")


def _alternatives(node: dict[str, Any], defs: dict[str, Any]) -> list[dict[str, Any]]:
    if "$ref" in node:
        return _alternatives(defs[node["$ref"].rsplit("/", 1)[-1]], defs)
    if "anyOf" in node or "oneOf" in node:
        return [alt for sub in node.get("anyOf", node.get("oneOf")) for alt in _alternatives(sub, defs)]
    return [node]


def _exists(schema: dict[str, Any], path: str) -> bool:
    defs = schema.get("$defs", {})
    nodes = [schema]
    for step in _STEP.findall(path):
        nxt = []
        for node in (alt for n in nodes for alt in _alternatives(n, defs)):
            if step == "[*]":
                if node.get("type") == "array":
                    nxt.append(node.get("items", {}))
                elif node.get("type") == "object" and isinstance(node.get("additionalProperties"), dict):
                    nxt.append(node["additionalProperties"])
            elif step.strip("'") in node.get("properties", {}):
                nxt.append(node["properties"][step.strip("'")])
        if not nxt:
            return False
        nodes = nxt
    return True


@pytest.mark.parametrize("name", sorted(formats()))
def test_every_overlay_path_exists_in_its_model(name: str) -> None:
    versions = formats()[name]
    newest = versions[max(versions, key=lambda v: tuple(map(int, v.split("."))))]
    schema = newest.model_json_schema(by_alias=True)
    data = overlay.all_overlays()[f"{name}.overlay.yaml"]
    paths = [s["path"] for s in data["sections"]] + [f["path"] for f in data["fields"]]
    assert [p for p in paths if not _exists(schema, p)] == []


# A format added later is walked without changes to the generator; this one uses every kind of
# field the walker knows.


class _Item(Strict):
    id: Id
    pressure: quantity("pressure") = meta(standard="DEXPI 2.0.1 DesignPressure")
    feed: Quantity | Ref | None = None


class _Climate(Strict):
    upper: quantity("temperature") | None = meta(default=None, cfihos="CFIHOS-40000001", alias="upper limit site ambient temperature")
    wind: Any = None


class _Example(Document):
    schema_: Literal["pac/example/0.2"] = meta(alias="schema")
    climate: _Climate = meta(standard="CFIHOS 2.0")
    items: list[_Item] = meta(default_factory=list, description="The items.")
    cases: dict[Id, quantity("mass_flow")] | None = None
    standard_ids: list[Id] = meta(default_factory=list, of=["example#standards[*]"])
    feed: Composition | None = None
    at: Ref | None = None
    total: float | None = meta(default=None, mode="derived")
    released: bool = False
    kind: Literal["batch", "continuous"] = "batch"


def test_walker_on_every_kind_of_field() -> None:
    data = overlay.overlay("example", {"0.1": Document, "0.2": _Example})
    assert data["schemas"] == ["pac/example/0.1", "pac/example/0.2"]
    assert data["documents"] == ["example"]
    climate = data["sections"][0]
    assert climate == {
        "path": "climate", "standard": "CFIHOS 2.0", "rdl": "cfihos",
        "names": ["upper limit site ambient temperature"], "own": ["wind"],
    }
    found = {path: {k: v for k, v in e.items() if k != "path"} for path, e in _entries(data).items()}
    assert found["climate.'upper limit site ambient temperature'"] == {
        "cfihos": "CFIHOS-40000001", "type": "quantity", "dimension": "temperature", "mode": "value",
    }
    assert found["climate.wind"] == {"mode": "value"}
    assert found["items"] == {"type": "list", "mode": "value", "note": "The items."}
    assert found["items[*]"] == {"type": "mapping", "mode": "value"}
    assert found["items[*].id"] == {"type": "text", "mode": "value"}
    assert found["items[*].pressure"] == {
        "standard": "DEXPI 2.0.1 DesignPressure", "type": "quantity", "dimension": "pressure", "mode": "value",
    }
    assert found["items[*].feed"] == {"type": "quantity", "mode": "value_or_ref"}
    assert found["cases[*]"] == {"type": "quantity", "dimension": "mass_flow", "mode": "value"}
    assert found["standard_ids[*]"] == {"type": "id", "of": ["example#standards[*]"], "mode": "value"}
    assert found["feed"] == {"type": "composition", "mode": "value"}
    assert found["at"] == {"type": "ref", "mode": "ref"}
    assert found["total"] == {"type": "number", "mode": "derived"}
    assert found["released"] == {"type": "bool", "mode": "value"}
    assert found["kind"] == {"type": "text", "mode": "value"}
    assert found["climate"]["required"] is True
    assert "required" not in found["items[*].id"]  # required in an item, not in every file
    assert _exists(_Example.model_json_schema(by_alias=True), "climate.'upper limit site ambient temperature'")


def test_cli_overlay_check(tmp_path: Path) -> None:
    assert main(["overlay", "--out", str(tmp_path), "--check"]) == 1
    assert main(["overlay", "--out", str(tmp_path)]) == 0
    assert main(["overlay", "--out", str(tmp_path), "--check"]) == 0
