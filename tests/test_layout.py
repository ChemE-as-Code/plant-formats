"""The layout family: layout-concept, layout-requirements and routing, the pac:: namespace, the
IFCX checker and writer, and the clash check."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from plant_formats import clash, ifcx, layout
from plant_formats.validate import validate_text
from plant_formats.yamlio import load_with_lines

ROOT = Path(__file__).parents[1]
ASU = ROOT / "examples" / "asu-1"
IFCX_CASES = ROOT / "conformance" / "ifcx"
#: The timestamp the committed example IFCX was written with.
TIMESTAMP = "2026-12-06"


def _concept(text: str) -> layout.LayoutConcept:
    return layout.LayoutConcept.model_validate(yaml.safe_load(text))


def _asu() -> layout.LayoutConcept:
    return _concept((ASU / "layout-concept.yaml").read_text(encoding="utf-8"))


SMALL = """
schema: pac/layout-concept/0.3
provenance: assumed
site:
  plot: {width: {value: 60, unit: m}, depth: {value: 40, unit: m}}
items:
  - {id: eq_a, tag: P-101, class: CentrifugalPump, position: {value: [10, 10, 0], unit: m}, size: {value: [2, 1, 1], unit: m}}
  - {id: eq_b, tag: P-102, class: CentrifugalPump, position: {value: [11.5, 10, 0], unit: m}, size: {value: [2, 1, 1], unit: m}}
"""


# ---- the example


def _loaded(*names: str) -> dict[str, tuple[str, object, dict]]:
    out = {}
    for alias, name in [("tagging", "tagging.yaml"), ("equipment_list", "equipment-list.yaml"), *[(n.replace("-", "_").removesuffix(".yaml"), n) for n in names]]:
        data, lines = load_with_lines((ASU / name).read_text(encoding="utf-8"))
        out[alias] = (name, data, lines)
    return out


@pytest.mark.parametrize("name", ["layout-concept.yaml", "layout-requirements.yaml", "routing.yaml"])
def test_example_files_are_clean(name: str) -> None:
    assert validate_text((ASU / name).read_text(encoding="utf-8"), name) == []


def test_example_items_agree_with_the_equipment_list() -> None:
    loaded = _loaded("layout-concept.yaml")
    listed = {e["id"]: e["TagName"] for e in loaded["equipment_list"][1]["equipment"]}
    placed = {i.id: i.tag for i in _asu().items}
    assert len(set(listed) & set(placed)) >= 10
    assert all(listed[i] == tag for i, tag in placed.items() if i in listed)
    data = yaml.safe_load((ASU / "layout-concept.yaml").read_text(encoding="utf-8"))
    data["items"][0]["tag"] = "F-1102"
    loaded["layout_concept"] = ("layout-concept.yaml", data, {})
    assert {f.rule for f in layout.cross_file_findings(loaded)} == {"pac.layout-equipment"}


def test_example_meets_its_cross_file_rules() -> None:
    """No clash, clearance or keep-clear finding, every separation met, every tag and id known."""
    assert layout.cross_file_findings(_loaded("layout-concept.yaml", "layout-requirements.yaml", "routing.yaml")) == []


def test_committed_example_ifcx_is_current_and_clean() -> None:
    written = ifcx.render(ifcx.write_ifcx(_asu(), id="layout", timestamp=TIMESTAMP))
    assert (ASU / "layout.ifcx").read_text(encoding="utf-8") == written, (
        "run: python -m plant_formats.ifcx write examples/asu-1/layout-concept.yaml -o examples/asu-1/layout.ifcx --timestamp 2026-12-06"
    )
    assert ifcx.check_ifcx_file(ASU / "layout.ifcx") == []


def test_example_separations_are_measured() -> None:
    objects = clash.object_boxes(ifcx.write_ifcx(_asu(), timestamp=""))
    assert clash.plan_distance(objects["cb_1"], objects["b1"]) == pytest.approx(53.8)  # casing outside the frame, walls inside B1
    assert clash.plan_distance(objects["b2"], objects["b1"]) == pytest.approx(2.0)
    assert clash.plan_distance(objects["eq_f1101"], objects["r4"]) == pytest.approx(10.0)


def test_a_moved_item_clashes_in_the_example() -> None:
    data = yaml.safe_load((ASU / "layout-concept.yaml").read_text(encoding="utf-8"))
    k4101 = next(i for i in data["items"] if i["id"] == "eq_k4101")
    k4101["position"]["value"] = [166.5, 33, 0]  # into the fire wall's north side
    found = clash.ifcx_clashes(ifcx.write_ifcx(layout.LayoutConcept.model_validate(data), timestamp=""))
    assert {(c.rule, c.a.group, c.b.group) for c in found} == {
        ("pac.layout-clash", "eq_k4101", "fw_4101"),
        ("pac.layout-clearance", "eq_k4101", "fw_4101"),  # the lift lane east runs through the wall's end
    }


# ---- the pac:: namespace


def test_committed_namespace_files_match_the_models() -> None:
    assert ifcx.stale_namespace(ROOT / "schemas") == [], "run: python -m plant_formats.ifcx namespace --out schemas"


def test_namespace_lists_every_attribute_with_dimensions() -> None:
    ns = ifcx.namespace()
    assert [a.name for a in ns.attributes] == list(ifcx.PAC_ATTRIBUTES)
    rack = {f["path"]: f for f in next(a for a in ns.attributes if a.name == "pac::rack").fields}
    assert rack["tiers"] == {"path": "tiers", "type": "quantity", "dimension": "length", "value": "list"}
    assert rack["width"]["dimension"] == "length"
    layer = json.loads((ROOT / "schemas" / ifcx.NAMESPACE_IFCX).read_text(encoding="utf-8"))
    assert sorted(layer["schemas"]) == sorted(ifcx.PAC_ATTRIBUTES)
    assert layer["schemas"]["pac::clearance"]["value"]["dataType"] == "Array"


# ---- the IFCX checker


def _ifcx_cases():
    expected = yaml.safe_load((IFCX_CASES / "expected.yaml").read_text(encoding="utf-8"))
    for name, findings in expected.items():
        yield pytest.param(name, findings or [], id=name)


def test_every_ifcx_case_has_expectations() -> None:
    expected = yaml.safe_load((IFCX_CASES / "expected.yaml").read_text(encoding="utf-8"))
    assert {p.name for p in IFCX_CASES.glob("*.ifcx")} == set(expected)


@pytest.mark.parametrize(("name", "expected"), list(_ifcx_cases()))
def test_ifcx_case(name: str, expected: list[dict]) -> None:
    found = sorted((f.rule, f.line) for f in ifcx.check_ifcx_file(IFCX_CASES / name))
    assert found == sorted((e["rule"], e["line"]) for e in expected)


def test_ifc_class_codes() -> None:
    assert ifcx.ifc_class("IfcSlabFLOOR") == ("IfcSlab", "FLOOR")
    assert ifcx.ifc_class("IfcRoadPartCARRIAGEWAY") == ("IfcRoadPart", "CARRIAGEWAY")
    assert ifcx.ifc_class("IfcAirToAirHeatRecovery") == ("IfcAirToAirHeatRecovery", None)
    for bad in ("IfcPumpe", "ifcPump", "IfcSlabfloor", "Pump"):
        with pytest.raises(ValueError):
            ifcx.ifc_class(bad)


def test_plant_as_code_08_attributes_are_reported() -> None:
    """PaC 0.8 writes millimetres as bare numbers and undeclared attributes; YAML is read too."""
    text = """
header: {id: equipment/100, ifcxVersion: ifcx_alpha, dataVersion: 0.1.0, author: acc, timestamp: "2026-10-31"}
imports: [{uri: "../plant.ifcx"}]
schemas: {}
data:
- path: eq_tk101
  children: {n_in: eq_tk101__n_in}
  attributes:
    pac::placement: {room: plot, level: grade}
    pac::rack: {axis: [[75000, 47500], [88900, 47500]], width: 2000, tiers: [7000, 7850]}
    pac::nozzle: {dn: 50}
"""
    found = {(f.rule, f.level) for f in ifcx.check_ifcx_text(text, "100.ifcx.yaml")}
    assert found == {
        ("pac.ifcx-path-unresolved", "warning"),  # the child may be in the imported layer
        ("pac.ifcx-pac-invalid", "error"),
        ("pac.ifcx-pac-undeclared", "error"),
    }


def test_layers_resolve_children() -> None:
    doc = {"header": dict.fromkeys(("id", "ifcxVersion", "dataVersion", "author", "timestamp"), ""), "imports": [], "schemas": {},
           "data": [{"path": "site", "children": {"b": "building"}}]}
    other = {"data": [{"path": "building"}]}
    assert [f.rule for f in ifcx.check_ifcx(doc)] == ["pac.ifcx-path-unresolved"]
    assert ifcx.check_ifcx(doc, layers=[other]) == []


# ---- the writer


def _node(doc: dict, path: str) -> dict:
    return next(n for n in doc["data"] if n["path"] == path)


def test_writer_classes_tree_and_placement() -> None:
    doc = ifcx.write_ifcx(_asu(), timestamp="")
    assert ifcx.check_ifcx(doc) == []
    assert _node(doc, "eq_p4101a")["attributes"]["bsi::ifc::class"]["code"] == "IfcPump"
    assert _node(doc, "eq_t4101")["attributes"]["bsi::ifc::class"]["code"] == "IfcTankSTORAGE"
    assert _node(doc, "eq_kt3101")["attributes"]["bsi::ifc::class"]["code"] == "IfcBuildingElementProxy"  # no IFC class for an expander
    assert _node(doc, "b1__l0")["children"] == {"eq_k1101": "eq_k1101", "eq_e1101": "eq_e1101", "mac_hall": "mac_hall"}
    assert _node(doc, "eq_e3102")["attributes"]["pac::placement"] == {"structure": "cb_1", "level": "e20", "block": "a3"}
    assert "eq_e3102" in _node(doc, "site")["children"]
    boxes = {b.path: b for b in clash.ifcx_boxes(doc)}
    e3101 = boxes["eq_e3101"]  # 4.8 x 2.4 m turned by 90 degrees
    assert e3101.lo == pytest.approx((133.3, 39.0, 0.0)) and e3101.hi == pytest.approx((135.7, 43.8, 8.0))
    assert boxes["eq_c3102"].lo[2] == pytest.approx(20.0)


def test_writer_cuts_openings_into_walls() -> None:
    doc = ifcx.write_ifcx(_asu(), timestamp="")
    boxes = [b for b in clash.ifcx_boxes(doc) if b.path.startswith("b1__wall_west")]
    # W1 (roller door, 4 m from the north end, 4 m wide, 5 m high) leaves y 40..44 open below 5 m
    at_door = [b for b in boxes if b.lo[1] < 42 < b.hi[1]]
    assert len(at_door) == 1 and at_door[0].lo[2] == pytest.approx(5.0)
    assert all(b.lo[0] == pytest.approx(36.0) and b.hi[0] == pytest.approx(36.2) for b in boxes)  # inside the outline


def test_writer_skips_tbd_geometry() -> None:
    data = yaml.safe_load(SMALL)
    data["items"][0]["size"] = {"value": "TBD", "unit": "m", "status": "draft"}
    doc = ifcx.write_ifcx(layout.LayoutConcept.model_validate(data), timestamp="")
    assert "eq_a" not in _node(doc, "site")["children"]
    assert ifcx.check_ifcx(doc) == []


@pytest.mark.parametrize(
    ("side", "lo", "hi"),
    [
        ("front", (-3, -0.5, 0), (-1, 0.5, 1)),
        ("back", (1, -0.5, 0), (3, 0.5, 1)),
        ("left", (-1, 0.5, 0), (1, 2.5, 1)),
        ("right", (-1, -2.5, 0), (1, -0.5, 1)),
        ("top", (-1, -0.5, 1), (1, 0.5, 3)),
        ("all", (-3, -2.5, 0), (3, 2.5, 1)),
    ],
)
def test_clearance_boxes(side: str, lo: tuple, hi: tuple) -> None:
    data = yaml.safe_load(SMALL)
    data["items"][0]["clearances"] = [{"kind": "maintenance", "side": side, "distance": {"value": 2, "unit": "m"}}]
    item = layout.LayoutConcept.model_validate(data).items[0]
    box = ifcx.clearance_boxes(item)[0]
    assert box["min"]["value"] == pytest.approx(list(lo)) and box["max"]["value"] == pytest.approx(list(hi))


# ---- the clash check


def test_touching_is_no_clash_and_parts_of_one_group_do_not_clash() -> None:
    a = clash.Box("a", (0, 0, 0), (1, 1, 1))
    b = clash.Box("b", (1, 0, 0), (2, 1, 1))
    c = clash.Box("c", (0.5, 0, 0), (1.5, 1, 1), group="g")
    d = clash.Box("d", (0.5, 0, 0), (1.5, 1, 1), group="g")
    found = clash.clashes([a, b, c, d])
    # not a-b (touching), not c-d (one group); a box clashing with several parts of a group is one clash
    assert {(x.a.path, x.b.path, x.b.group) for x in found} == {("a", "c", "g"), ("b", "c", "g")}


def test_keep_clear_zone_allows_what_it_serves() -> None:
    zone = clash.Box("z", (0, 0, 0), (10, 10, 1), "keep_clear", "z", frozenset({"eq_a"}))
    found = clash.clashes([zone, clash.Box("eq_a", (1, 1, 0), (2, 2, 1), group="eq_a"), clash.Box("eq_b", (3, 3, 0), (4, 4, 1), group="eq_b")])
    assert [(c.rule, c.b.path) for c in found] == [("pac.layout-keep-clear", "eq_b")]


def test_small_layout_clash_finding() -> None:
    text = SMALL.lstrip()
    data, lines = load_with_lines(text)
    found = clash.layout_findings(layout.LayoutConcept.model_validate(data), "lc.yaml", lines)
    assert [(f.rule, f.line, f.ids) for f in found] == [("pac.layout-clash", 7, ("eq_a", "eq_b"))]


def test_requirement_near_and_apart() -> None:
    concept = _concept(SMALL)
    reqs = layout.LayoutRequirements.model_validate({
        "schema": "pac/layout-requirements/0.3", "provenance": "assumed",
        "requirements": [
            {"id": "far", "relation": "apart", "items": ["eq_a", "eq_b"], "min_distance": {"value": 5, "unit": "m"}},
            {"id": "close", "relation": "near", "pairs": [["eq_a", "eq_b"]], "max_distance": {"value": 50, "unit": "mm"}},
            {"id": "ok", "relation": "near", "pairs": [["eq_a", "eq_b"]], "max_distance": {"value": 1, "unit": "m"}},
        ],
    })
    found = clash.requirement_findings(concept, reqs, "lr.yaml", {})
    assert [f.ids[0] for f in found] == ["far"]  # the boxes overlap: 0 m apart, which meets both "near"s


# ---- the formats


def test_vector_quantities_inherit_provenance_and_check_it() -> None:
    text = SMALL.replace("provenance: assumed\n", "")
    rules = {(f.rule, ".".join(map(str, f.path))) for f in validate_text(text)}
    assert ("pac.provenance-missing", "items.0.position") in rules
    assert ("pac.provenance-missing", "site.plot.width") in rules


def test_lengths_convert_units() -> None:
    item = _concept(SMALL.replace("size: {value: [2, 1, 1], unit: m}}\n  - {id: eq_b", "size: {value: [2000, 1000, 1000], unit: mm}}\n  - {id: eq_b")).items[0]
    assert item.extent() == pytest.approx((2, 1, 1))


def test_requirement_pairs() -> None:
    req = layout.LayoutRequirement.model_validate({"id": "r", "relation": "closeness", "items": ["a", "b", "c"]})
    assert req.pairs_of() == [("a", "b"), ("a", "c"), ("b", "c")]


def test_cli(tmp_path: Path) -> None:
    out = tmp_path / "layout.ifcx"
    assert ifcx.main(["write", str(ASU / "layout-concept.yaml"), "-o", str(out), "--timestamp", TIMESTAMP]) == 0
    assert ifcx.main(["check", str(out), "--strict"]) == 0
    assert ifcx.main(["check", str(IFCX_CASES / "clash.ifcx")]) == 1
    assert ifcx.main(["namespace", "--out", str(tmp_path / "ns"), "--check"]) == 1
    assert ifcx.main(["namespace", "--out", str(tmp_path / "ns")]) == 0
    assert ifcx.main(["namespace", "--out", str(tmp_path / "ns"), "--check"]) == 0
