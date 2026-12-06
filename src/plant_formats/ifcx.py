"""3D as IFCX: the ``pac::`` namespace, a checker for IFCX documents and a writer from the layout.

IFCX is buildingSMART's JSON for IFC 5 (alpha): a document is a header, imports, attribute
schemas and a list of nodes; a node has a ``path``, ``children`` (name -> path), ``inherits`` and
``attributes``. An object's IFC class is the attribute ``bsi::ifc::class`` (``{code, uri}``); the
shared formats use the IFC 4.3 class wherever one exists, and their own ``pac::`` attributes only
for what IFC has no class or property for (decision: ADR 0001, "IFC 4.3 / IFCX").

Plant as Code writes ``pac::`` attributes without declaring them (it imports
``pac-ifcx/0.8``). Here the namespace is declared (``PAC_ATTRIBUTES``, version ``0.9``): each
attribute's name, type, meaning, and a model its value must satisfy. The declaration is
generated as JSON (``plant-formats``'s ``schemas/pac-ifcx-0.9.namespace.json``) and as an IFCX
schemas layer an IFCX file imports (``schemas/pac-ifcx-0.9.ifcx``). Unlike PaC 0.8, every length
in a ``pac::`` value is a quantity (``{value, unit}``); the geometry (``usd::``) is in metres, as
USD and IFC write it.

``check_ifcx`` checks a document: structure (nodes, paths, children), that every
``bsi::ifc::class`` is an IFC 4.3 class plant layouts use (``IFC_CLASSES``, names only), and that
every ``pac::`` attribute is declared and its value valid. ``write_ifcx`` turns a
``pac/layout-concept`` into an IFCX document with simple box geometry, which IFC viewers open and
``plant_formats.clash`` checks.

Run ``python -m plant_formats.ifcx check FILE...`` or ``... write LAYOUT.yaml -o OUT.ifcx``.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path as FsPath
from typing import Any, Literal

import yaml
from pydantic import BaseModel, Field, TypeAdapter, ValidationError

from .core import Id, Quantity, Strict, _Dimension, meta, quantity
from .findings import Finding
from .layout import (
    KEEP_CLEAR,
    Bracing,
    Building,
    ClearanceSide,
    Item,
    LayoutConcept,
    Length,
    Lengths,
    Opening,
    Path3,
    Point3,
    Polyline,
    Rack,
    Road,
    Shape,
    Size3,
    Structure,
    Zone,
    ZoneKind,
    lengths,
    points_m,
    to_deg,
    to_m,
    to_m_list,
    wall_sides,
)
from .yamlio import Path, line_of, load_with_lines

NAMESPACE_VERSION = "0.9"
BASE_URL = "https://raw.githubusercontent.com/ChemE-as-Code/plant-formats/main/schemas/"
NAMESPACE_IFCX = f"pac-ifcx-{NAMESPACE_VERSION}.ifcx"
NAMESPACE_JSON = f"pac-ifcx-{NAMESPACE_VERSION}.namespace.json"
IFC_URI = "https://identifier.buildingsmart.org/uri/buildingsmart/ifc/4.3/class/"

#: The IFCX layers every written document imports: IFC core classes and properties, USD
#: geometry, and the pac:: namespace.
IMPORTS = [
    "https://ifcx.dev/@standards.buildingsmart.org/ifc/core/ifc@v5a.ifcx",
    "https://ifcx.dev/@standards.buildingsmart.org/ifc/core/prop@v5a.ifcx",
    "https://ifcx.dev/@openusd.org/usd@v1.ifcx",
    BASE_URL + NAMESPACE_IFCX,
]

# ---------------------------------------------------------------------------------------------
# IFC 4.3 classes

#: IFC 4.3 classes a plant layout uses (names only; instantiable classes). A class code may
#: carry its predefined type in capitals, as bSDD writes it: ``IfcSlabFLOOR``, ``IfcTankSTORAGE``.
IFC_CLASSES: frozenset[str] = frozenset(
    """
    IfcProject IfcSite IfcBuilding IfcBuildingStorey IfcSpace IfcSpatialZone IfcZone IfcExternalSpatialElement
    IfcFacility IfcFacilityPart IfcRoad IfcRoadPart IfcGrid IfcGridAxis IfcAnnotation IfcVirtualElement
    IfcBeam IfcColumn IfcMember IfcPlate IfcSlab IfcWall IfcRailing IfcStair IfcStairFlight IfcRamp
    IfcRampFlight IfcDoor IfcWindow IfcRoof IfcCovering IfcChimney IfcFooting IfcPile IfcCaissonFoundation
    IfcBearing IfcOpeningElement IfcElementAssembly IfcBuildingElementProxy IfcDiscreteAccessory
    IfcMechanicalFastener IfcTransportElement IfcPavement IfcKerb IfcCourse IfcEarthworksCut
    IfcEarthworksFill IfcGeographicElement IfcSign IfcShadingDevice
    IfcDistributionSystem IfcDistributionCircuit IfcDistributionPort IfcPipeSegment IfcPipeFitting IfcValve
    IfcPump IfcCompressor IfcFan IfcTank IfcHeatExchanger IfcBoiler IfcChiller IfcCoolingTower IfcCondenser
    IfcEvaporator IfcEvaporativeCooler IfcBurner IfcEngine IfcFilter IfcInterceptor IfcDuctSegment
    IfcDuctFitting IfcDuctSilencer IfcAirTerminal IfcAirTerminalBox IfcAirToAirHeatRecovery IfcCoil
    IfcHumidifier IfcUnitaryEquipment IfcDamper IfcFlowMeter IfcSensor IfcActuator IfcController IfcAlarm
    IfcFlowInstrument IfcUnitaryControlElement IfcProtectiveDevice IfcSwitchingDevice IfcElectricMotor
    IfcElectricGenerator IfcMotorConnection IfcTransformer IfcElectricDistributionBoard
    IfcElectricFlowStorageDevice IfcCableCarrierSegment IfcCableCarrierFitting IfcCableSegment
    IfcCableFitting IfcJunctionBox IfcOutlet IfcLightFixture IfcFireSuppressionTerminal IfcSpaceHeater
    IfcStackTerminal IfcWasteTerminal IfcSanitaryTerminal IfcLiquidTerminal IfcDistributionChamberElement
    IfcCommunicationsAppliance IfcSolarDevice
    """.split()
)

#: Spatial classes: they contain elements and are not obstacles in a clash check.
SPATIAL_CLASSES = frozenset(
    {"IfcProject", "IfcSite", "IfcBuilding", "IfcBuildingStorey", "IfcSpace", "IfcSpatialZone", "IfcZone",
     "IfcExternalSpatialElement", "IfcFacility", "IfcFacilityPart", "IfcRoad", "IfcRoadPart", "IfcGrid",
     "IfcGridAxis", "IfcAnnotation", "IfcVirtualElement", "IfcOpeningElement", "IfcDistributionSystem",
     "IfcDistributionCircuit", "IfcDistributionPort"}
)

_CODE = re.compile(r"^(Ifc(?:[A-Z][a-z0-9]+)+)([A-Z][A-Z0-9_]*)?$")


def ifc_class(code: str) -> tuple[str, str | None]:
    """The IFC class and predefined type of a class code (``IfcSlabFLOOR`` -> IfcSlab, FLOOR);
    ``ValueError`` when the code is not an IFC 4.3 class of ``IFC_CLASSES``."""
    match = _CODE.match(code)
    if not match or match[1] not in IFC_CLASSES:
        raise ValueError(f"{code!r} is not an IFC 4.3 class a plant layout uses")
    return match[1], match[2]


def class_attribute(code: str) -> dict[str, str]:
    ifc_class(code)
    return {"code": code, "uri": IFC_URI + code}


#: DEXPI 2.0.1 equipment classes and the IFC 4.3 class (with predefined type) they are written
#: as. A class not listed is an IfcBuildingElementProxy.
DEXPI_TO_IFC: dict[str, str] = {
    "Pump": "IfcPump", "CentrifugalPump": "IfcPump", "ReciprocatingPump": "IfcPump", "RotaryPump": "IfcPump",
    "Compressor": "IfcCompressor", "CentrifugalCompressor": "IfcCompressor", "AxialCompressor": "IfcCompressor",
    "ReciprocatingCompressor": "IfcCompressor", "RotaryCompressor": "IfcCompressor",
    "Fan": "IfcFan", "Blower": "IfcFan", "AxialFan": "IfcFan", "CentrifugalFan": "IfcFan",
    "Tank": "IfcTankSTORAGE", "PressureVessel": "IfcTankPRESSUREVESSEL", "Vessel": "IfcTankVESSEL",
    "ProcessColumn": "IfcTankVESSEL",
    "HeatExchanger": "IfcHeatExchanger", "TubularHeatExchanger": "IfcHeatExchangerSHELLANDTUBE",
    "PlateHeatExchanger": "IfcHeatExchangerPLATE", "SpiralHeatExchanger": "IfcHeatExchanger",
    "AirCoolingSystem": "IfcHeatExchanger", "CoolingTower": "IfcCoolingTower", "Boiler": "IfcBoiler",
    "Filter": "IfcFilter", "GasFilter": "IfcFilter", "LiquidFilter": "IfcFilter",
    "ElectricGenerator": "IfcElectricGenerator", "Transformer": "IfcTransformer", "ElectricMotor": "IfcElectricMotor",
}


def item_class(item: Item) -> str:
    return item.IfcClass or DEXPI_TO_IFC.get(item.class_ or "", "IfcBuildingElementProxy")


# ---------------------------------------------------------------------------------------------
# The pac:: namespace (0.9)


class PacPlacement(Strict):
    building: Id | None = None
    structure: Id | None = None
    level: Id | None = None
    room: str | None = meta(default=None, description="PaC 0.8: the room or plot the item stands in.")
    block: Id | None = None
    note: str | None = None


class PacEquipment(Strict):
    id: Id = meta(description="The item's id in the equipment list.")
    tag: str = meta(standard="DEXPI 2.0.1 TagName")
    class_: str | None = meta(default=None, alias="class", standard="DEXPI 2.0.1 equipment class name")
    service: str | None = None


class PacShape(Strict):
    kind: Shape | None = None
    size: Size3 | None = meta(default=None, description="A box's [length, width, height].")
    diameter: Length | None = None
    height: Length | None = None
    length: Length | None = None
    shell: dict[str, Any] | None = meta(default=None, description="PaC 0.8's shell details, as written.")
    support: dict[str, Any] | None = meta(default=None, description="PaC 0.8's support details, as written.")


class PacClearance(Strict):
    kind: str
    side: ClearanceSide | None = None
    min: Point3 = meta(description="A box corner [x, y, z] in the element's own frame.")
    max: Point3 = meta(description="The opposite corner.")


class PacLevel(Strict):
    elevation: Length
    kind: str | None = None


class PacCrane(Strict):
    capacity: quantity("mass")  # type: ignore[valid-type]
    note: str | None = None


class PacBuilding(Strict):
    use: str | None = None
    wall_material: str | None = None
    crane: PacCrane | None = None
    grid_x: lengths() | None = None  # type: ignore[valid-type]
    grid_y: lengths() | None = None  # type: ignore[valid-type]


class PacFrame(Strict):
    x: lengths() = meta(description="Column lines along x, plant frame.")  # type: ignore[valid-type]
    y: lengths() = meta(description="Column lines along y, plant frame.")  # type: ignore[valid-type]
    levels: lengths() | None = None  # type: ignore[valid-type]
    bracing: Bracing | dict[str, Bracing] | None = None
    serves: list[str] = Field(default_factory=list)


class PacRack(Strict):
    axis: Path3
    width: Length
    tiers: lengths()  # type: ignore[valid-type]
    bent_spacing: Length | None = None


class PacRoad(Strict):
    axis: Path3 | None = None
    polygon: Path3 | None = None
    width: Length | None = None
    headroom: Length | None = None


class PacOpening(Strict):
    kind: str
    side: str | None = None
    min: Point3 | None = None
    max: Point3 | None = None


class PacZone(Strict):
    kind: ZoneKind
    shape: Literal["box", "sphere", "cylinder"] | None = None
    radius: Length | None = None
    serves: list[Id] = Field(default_factory=list)
    sources: list[Id] = Field(default_factory=list)
    reach: Length | None = None
    basis: str | None = None


class PacBlock(Strict):
    kind: str


class PacRoom(Strict):
    kind: str | None = None
    polygon: Path3 | None = None


class PacPlatform(Strict):
    occupied: bool | None = None
    use: str | None = None
    outline: Path3 | None = None


@dataclass(frozen=True)
class Attribute:
    """A declared ``pac::`` attribute: its value's type (a model or ``list[model]``) and meaning."""

    name: str
    type: Any
    meaning: str

    @property
    def adapter(self) -> TypeAdapter[Any]:
        return TypeAdapter(self.type)


PAC_ATTRIBUTES: dict[str, Attribute] = {
    a.name: a
    for a in [
        Attribute("pac::placement", PacPlacement, "Where an element stands: the building or structure and its level, the block (PaC 0.8)."),
        Attribute("pac::equipment", PacEquipment, "The equipment item an element is: id, tag and DEXPI class (IFC has no slot for a DEXPI class)."),
        Attribute("pac::shape", PacShape, "The parametric shape the geometry was made from (PaC 0.8)."),
        Attribute("pac::clearance", list[PacClearance], "Spaces kept free next to an element, as boxes in its own frame: access, maintenance, lift, bundle pull."),
        Attribute("pac::level", PacLevel, "A level's elevation (PaC 0.8: a level that is no IfcBuildingStorey, e.g. a structure's deck)."),
        Attribute("pac::building", PacBuilding, "What IfcBuilding has no attribute for: its use, wall material, crane, column grid (PaC 0.8)."),
        Attribute("pac::frame", PacFrame, "A steel frame's column lines, levels and bracing (PaC 0.8)."),
        Attribute("pac::rack", PacRack, "A pipe rack's axis, width, tiers and bent spacing (PaC 0.8)."),
        Attribute("pac::road", PacRoad, "A road's axis or outline, width and headroom (PaC 0.8)."),
        Attribute("pac::opening", PacOpening, "What an opening is for and where (PaC 0.8)."),
        Attribute("pac::zone", PacZone, "A layout zone's kind (keep clear, laydown, crane pad, escape, oxygen-enriched, ...), shape and what it serves."),
        Attribute("pac::block", PacBlock, "A plot area's kind (process, storage, utilities)."),
        Attribute("pac::room", PacRoom, "A room's kind and outline (PaC 0.8)."),
        Attribute("pac::platform", PacPlatform, "An access platform: occupied, its use, outline (PaC 0.8)."),
    ]
}


class NamespaceAttribute(Strict):
    """One declared attribute, as the namespace file lists it."""

    name: str
    type: Literal["object", "array"]
    meaning: str
    fields: list[dict[str, Any]] = meta(description="The value's fields, as PaC's overlays list them (path, type, dimension, mode).")


class Namespace(Strict):
    """The ``pac::`` namespace: every attribute a shared IFCX file may carry."""

    namespace: Literal["pac"] = "pac"
    version: str
    attributes: list[NamespaceAttribute]


def namespace() -> Namespace:
    """The declared namespace, from ``PAC_ATTRIBUTES``."""
    from .overlay import _Walker

    out = []
    for attribute in PAC_ATTRIBUTES.values():
        is_list = getattr(attribute.type, "__origin__", None) is list
        model = attribute.type.__args__[0] if is_list else attribute.type
        walker = _Walker()
        walker.model(model, "[*]" if is_list else "", False, "value", ())
        prefix = "[*]" if is_list else ""
        fields = _collapse_quantities([{k: v for k, v in f.items() if k not in ("mode",)} for f in walker.fields],
                                      _dimensions(model, prefix), _vector_paths(model, prefix))
        out.append(NamespaceAttribute(name=attribute.name, type="array" if is_list else "object", meaning=attribute.meaning, fields=fields))
    return Namespace(version=NAMESPACE_VERSION, attributes=out)


def _dimensions(model: type[BaseModel], prefix: str) -> dict[str, str]:
    """The dimension of each vector-quantity field of ``model`` (from ``lengths()``), by path."""
    out = {}
    for name, info in model.model_fields.items():
        for extra in info.metadata:
            if isinstance(extra, _Dimension):
                out[f"{prefix}.{info.alias or name}" if prefix else info.alias or name] = extra.name
        for arg in getattr(info.annotation, "__args__", ()):
            for extra in getattr(arg, "__metadata__", ()):
                if isinstance(extra, _Dimension):
                    out[f"{prefix}.{info.alias or name}" if prefix else info.alias or name] = extra.name
    return out


def _vector_paths(model: type[BaseModel], prefix: str) -> set[str]:
    """The fields of ``model`` that hold a vector quantity (a ``Quantity`` subclass such as
    ``Lengths`` or ``Polyline``), by path."""
    out = set()
    for name, info in model.model_fields.items():
        for arg in (info.annotation, *getattr(info.annotation, "__args__", ())):
            base = getattr(arg, "__origin__", arg)
            if isinstance(base, type) and issubclass(base, Quantity) and base is not Quantity:
                out.add(f"{prefix}.{info.alias or name}" if prefix else info.alias or name)
    return out


def _collapse_quantities(fields: list[dict[str, Any]], dimensions: dict[str, str], vectors: set[str] = frozenset()) -> list[dict[str, Any]]:
    """List a vector quantity (``Lengths``, ``Polyline``) as one ``quantity`` entry with
    ``value: list``, whether the walker gave it as one entry or as a mapping of its own fields."""
    paths = {f["path"] for f in fields}
    vectors = set(vectors) | {p for p in paths if f"{p}.value" in paths and f"{p}.unit" in paths}
    out = []
    for f in fields:
        if any(f["path"].startswith(f"{v}.") for v in vectors):
            continue
        if f["path"] in vectors:
            f = {**f, "type": "quantity", **({"dimension": dimensions[f["path"]]} if f["path"] in dimensions else {}), "value": "list"}
        out.append(f)
    return out


def namespace_files() -> dict[str, str]:
    """The generated files: the namespace listing (JSON) and the IFCX schemas layer."""
    ns = namespace()
    listing = {"$id": BASE_URL + NAMESPACE_JSON, "title": f"pac:: IFCX namespace {NAMESPACE_VERSION}", **ns.model_dump()}
    layer = {
        "header": {"id": f"pac-ifcx/{NAMESPACE_VERSION}", "ifcxVersion": "ifcx_alpha", "dataVersion": NAMESPACE_VERSION,
                   "author": "plant-formats", "timestamp": ""},
        "imports": [],
        "schemas": {
            a.name: {"uri": f"{BASE_URL}{NAMESPACE_JSON}#{a.name}",
                     "value": {"dataType": "Array", "arrayRestrictions": {"value": {"dataType": "Object"}}} if a.type == "array"
                     else {"dataType": "Object"}}
            for a in ns.attributes
        },
        "data": [],
    }
    return {NAMESPACE_JSON: _dump(listing), NAMESPACE_IFCX: _dump(layer)}


def _dump(data: Any) -> str:
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def write_namespace(directory: FsPath) -> list[FsPath]:
    directory.mkdir(parents=True, exist_ok=True)
    written = []
    for name, text in namespace_files().items():
        (directory / name).write_text(text, encoding="utf-8")
        written.append(directory / name)
    return written


def stale_namespace(directory: FsPath) -> list[str]:
    return [n for n, t in namespace_files().items() if not (directory / n).exists() or (directory / n).read_text(encoding="utf-8") != t]


# ---------------------------------------------------------------------------------------------
# Checking IFCX documents

_TOP = {"header", "imports", "schemas", "data"}
_HEADER = ("id", "ifcxVersion", "dataVersion", "author", "timestamp")
_NODE = {"path", "children", "inherits", "attributes"}
_STANDARD_NAMESPACES = ("bsi::", "usd::", "pac::")
_PROP = re.compile(r"^bsi::ifc::prop::[A-Z][A-Za-z0-9]*$")


def _f(file: str, lines: dict[Path, int], path: Path, rule: str, message: str, hint: str = "", level: str = "error", ids: tuple[str, ...] = ()) -> Finding:
    return Finding(file, line_of(path, lines), level, rule, message, hint, ids, path)  # type: ignore[arg-type]


def _nodes(doc: dict[str, Any]) -> Iterator[tuple[int, dict[str, Any]]]:
    for i, node in enumerate(doc.get("data") or []):
        if isinstance(node, dict) and isinstance(node.get("path"), str):
            yield i, node


def _is_matrix(value: Any) -> bool:
    return (isinstance(value, list) and len(value) == 4
            and all(isinstance(r, list) and len(r) == 4 and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in r) for r in value))


def _check_usd(name: str, value: Any) -> str | None:
    """The problem with a USD attribute's value, if any (the ones the writer and the clash check use)."""
    if name == "usd::xformop":
        if not (isinstance(value, dict) and _is_matrix(value.get("transform"))):
            return "usd::xformop needs transform: a 4 x 4 matrix of numbers"
    elif name == "usd::usdgeom::mesh":
        if not isinstance(value, dict):
            return "usd::usdgeom::mesh is a mapping"
        points, indices, counts = value.get("points"), value.get("faceVertexIndices"), value.get("faceVertexCounts")
        if not (isinstance(points, list) and all(isinstance(p, list) and len(p) == 3 and all(isinstance(x, (int, float)) for x in p) for p in points)):
            return "mesh points are [x, y, z] numbers"
        if not (isinstance(indices, list) and all(isinstance(i, int) and 0 <= i < len(points) for i in indices)):
            return "mesh faceVertexIndices are indices of its points"
        if not (isinstance(counts, list) and all(isinstance(c, int) and c >= 3 for c in counts) and sum(counts) == len(indices)):
            return "mesh faceVertexCounts (each at least 3) sum to the number of faceVertexIndices"
    return None


def check_ifcx(doc: Any, file: str = "<ifcx>", lines: dict[Path, int] | None = None, layers: Sequence[dict[str, Any]] = ()) -> list[Finding]:
    """Every finding for one IFCX document. ``layers`` are documents it imports (their paths
    resolve its children); without them, a child path the document does not define is an error,
    or a warning when the document imports a layer that may define it."""
    lines = lines or {}
    if not isinstance(doc, dict):
        return [_f(file, lines, (), "pac.ifcx-structure", "an IFCX document is a mapping", "write header, imports, schemas and data")]
    findings: list[Finding] = []
    for key in doc:
        if key not in _TOP:
            findings.append(_f(file, lines, (key,), "pac.ifcx-structure", f"unknown top-level key {key!r}", "IFCX has header, imports, schemas, data"))
    header = doc.get("header")
    if not isinstance(header, dict):
        findings.append(_f(file, lines, ("header",), "pac.ifcx-structure", "header is missing", f"write header: {{{', '.join(_HEADER)}}}"))
    else:
        missing = [k for k in _HEADER if k not in header]
        if missing:
            findings.append(_f(file, lines, ("header",), "pac.ifcx-structure", f"header lacks {', '.join(missing)}", "add them"))
    imports = doc.get("imports", [])
    if not (isinstance(imports, list) and all(isinstance(i, dict) and isinstance(i.get("uri"), str) for i in imports)):
        findings.append(_f(file, lines, ("imports",), "pac.ifcx-structure", "imports is a list of {uri}", ""))
        imports = []
    schemas = doc.get("schemas", {})
    if not isinstance(schemas, dict):
        findings.append(_f(file, lines, ("schemas",), "pac.ifcx-structure", "schemas is a mapping of attribute name to schema", ""))
        schemas = {}
    data = doc.get("data")
    if not isinstance(data, list):
        findings.append(_f(file, lines, ("data",), "pac.ifcx-structure", "data is missing or not a list of nodes", "write data: [{path, children, attributes}]"))
        return findings

    defined = {node["path"] for _, node in _nodes(doc)} | {n["path"] for layer in layers for _, n in _nodes(layer)}
    imports_layer = any(not i["uri"].startswith(("https://ifcx.dev/@standards.buildingsmart.org/", "https://ifcx.dev/@openusd.org/")) and i["uri"] != BASE_URL + NAMESPACE_IFCX for i in imports)
    edges: dict[str, set[str]] = {}
    for i, node in enumerate(data):
        where: Path = ("data", i)
        if not isinstance(node, dict):
            findings.append(_f(file, lines, where, "pac.ifcx-structure", f"data[{i}] is not a node", "a node is {path, children?, inherits?, attributes?}"))
            continue
        for key in node:
            if key not in _NODE:
                findings.append(_f(file, lines, (*where, key), "pac.ifcx-structure", f"data[{i}]: unknown node key {key!r}", "a node has path, children, inherits, attributes"))
        path = node.get("path")
        if not isinstance(path, str) or not path or re.search(r"\s", path):
            findings.append(_f(file, lines, (*where, "path"), "pac.ifcx-structure", f"data[{i}]: path is a non-empty string without spaces", ""))
            continue
        for key in ("children", "inherits"):
            links = node.get(key, {})
            if not isinstance(links, dict) or not all(isinstance(k, str) and (v is None or isinstance(v, str)) for k, v in links.items()):
                findings.append(_f(file, lines, (*where, key), "pac.ifcx-structure", f"{path}: {key} maps names to paths (or null)", "", ids=(path,)))
                continue
            for name, target in links.items():
                if target is None:
                    continue
                if target not in defined:
                    level = "warning" if imports_layer else "error"
                    findings.append(_f(file, lines, (*where, key, name), "pac.ifcx-path-unresolved", f"{path}: {key} {name} -> {target!r} is no node",
                                       "define the node, or check the document with the layers it imports", level, (path,)))
                if key == "children":
                    edges.setdefault(path, set()).add(target)
        attributes = node.get("attributes", {})
        if not isinstance(attributes, dict):
            findings.append(_f(file, lines, (*where, "attributes"), "pac.ifcx-structure", f"{path}: attributes is a mapping", "", ids=(path,)))
            continue
        for name, value in attributes.items():
            findings += _attribute_findings(file, lines, (*where, "attributes", name), path, str(name), value, schemas)
    findings += _cycle_findings(file, lines, edges, doc)
    return findings


def _attribute_findings(file: str, lines: dict[Path, int], where: Path, node: str, name: str, value: Any, schemas: dict[str, Any]) -> list[Finding]:
    if name == "bsi::ifc::class":
        code = value.get("code") if isinstance(value, dict) else None
        if not isinstance(code, str):
            return [_f(file, lines, where, "pac.ifc-class-unknown", f"{node}: bsi::ifc::class needs {{code, uri}}", "", ids=(node,))]
        try:
            ifc_class(code)
        except ValueError as exc:
            return [_f(file, lines, where, "pac.ifc-class-unknown", f"{node}: {exc}", "use an IFC 4.3 class name, e.g. IfcPump, IfcSlabFLOOR", ids=(node,))]
        uri = value.get("uri")
        if uri is not None and uri != IFC_URI + code:
            return [_f(file, lines, where, "pac.ifc-class-unknown", f"{node}: uri {uri!r} is not {code}'s", f"write {IFC_URI + code}", ids=(node,))]
        return []
    if name.startswith("pac::"):
        attribute = PAC_ATTRIBUTES.get(name)
        if attribute is None:
            return [_f(file, lines, where, "pac.ifcx-pac-undeclared", f"{node}: {name} is not declared in the pac:: namespace {NAMESPACE_VERSION}",
                       f"use a declared attribute ({', '.join(sorted(PAC_ATTRIBUTES))}) or an IFC class or property", ids=(node,))]
        try:
            attribute.adapter.validate_python(value)
        except ValidationError as exc:
            first = exc.errors(include_url=False)[0]
            at = ".".join(map(str, first["loc"]))
            message = first["msg"].removeprefix("Value error, ")
            return [_f(file, lines, where, "pac.ifcx-pac-invalid", f"{node}: {name}{'.' + at if at else ''}: {message}",
                       "see the namespace's declaration", ids=(node,))]
        return []
    if name.startswith("bsi::ifc::prop::") and not _PROP.match(name):
        return [_f(file, lines, where, "pac.ifcx-attribute-undeclared", f"{node}: {name} is not an IFC property name", "IFC property names are PascalCase", ids=(node,))]
    if name.startswith("usd::"):
        problem = _check_usd(name, value)
        return [_f(file, lines, where, "pac.ifcx-geometry-invalid", f"{node}: {problem}", "", ids=(node,))] if problem else []
    if not name.startswith(_STANDARD_NAMESPACES) and name not in schemas:
        return [_f(file, lines, where, "pac.ifcx-attribute-undeclared", f"{node}: {name} is declared neither in the document's schemas nor in an imported namespace",
                   "declare it under schemas, or use an IFC class or property", "warning", (node,))]
    return []


def _cycle_findings(file: str, lines: dict[Path, int], edges: dict[str, set[str]], doc: dict[str, Any]) -> list[Finding]:
    state: dict[str, int] = {}  # 1: on the stack, 2: done
    found: list[str] = []

    def visit(path: str) -> None:
        state[path] = 1
        for child in sorted(edges.get(path, ())):
            if state.get(child) == 1:
                found.append(child)
            elif child not in state:
                visit(child)
        state[path] = 2

    for path in sorted(edges):
        if path not in state:
            visit(path)
    index = {node["path"]: i for i, node in _nodes(doc)}
    return [_f(file, lines, ("data", index.get(p, 0)), "pac.ifcx-cycle", f"{p} is its own ancestor", "a node's children may not contain it", ids=(p,)) for p in sorted(set(found))]


def load_ifcx(text: str) -> tuple[Any, dict[Path, int]]:
    """An IFCX document from JSON (``.ifcx``) or YAML (PaC's ``.ifcx.yaml``), with lines."""
    return load_with_lines(text)


def check_ifcx_text(text: str, file: str = "<ifcx>") -> list[Finding]:
    try:
        doc, lines = load_ifcx(text)
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        return [Finding(file, mark.line + 1 if mark else 1, "error", "pac.ifcx-structure", f"not JSON or YAML: {getattr(exc, 'problem', exc)}", "fix the syntax")]
    return check_ifcx(doc, file, lines)


def check_ifcx_file(path: str | FsPath, clashes: bool = True) -> list[Finding]:
    """Findings for an IFCX file; when it has no error, also its clashes (``plant_formats.clash``)."""
    from .clash import ifcx_clash_findings

    path = FsPath(path)
    text = path.read_text(encoding="utf-8")
    found = check_ifcx_text(text, str(path))
    if clashes and not any(f.level == "error" for f in found):
        doc, lines = load_ifcx(text)
        found += ifcx_clash_findings(doc, str(path), lines)
    return found


# ---------------------------------------------------------------------------------------------
# Writing IFCX from the layout

#: A wall's thickness, a column's and beam's section, a slab's thickness, when the layout does
#: not say (m). Simple geometry: enough to see and clash-check the layout, not to build it.
WALL = 0.2
COLUMN = 0.3
SLAB = 0.2
BENT_SPACING = 6.0
ROAD = 0.2


def _q(value: float | list[float], unit: str = "m") -> dict[str, Any]:
    return {"value": _r(value), "unit": unit}


def _r(value: Any) -> Any:
    """Rounded to 0.1 mm, so the written file is stable and readable."""
    if isinstance(value, list):
        return [_r(v) for v in value]
    out = round(float(value), 4)
    return int(out) if out == int(out) else out


def transform(rotation_deg: float = 0.0, origin: Sequence[float] = (0.0, 0.0, 0.0)) -> list[list[float]]:
    """A USD row-vector transform: turn about z by ``rotation_deg`` (ccw), then move to ``origin``."""
    c, s = math.cos(math.radians(rotation_deg)), math.sin(math.radians(rotation_deg))
    c, s = _r(c), _r(s)
    x, y, z = (list(origin) + [0.0, 0.0, 0.0])[:3]
    return [[c, s, 0, 0], [-s if s else 0, c, 0, 0], [0, 0, 1, 0], [_r(x), _r(y), _r(z), 1]]


def box_mesh(lo: Sequence[float], hi: Sequence[float]) -> dict[str, Any]:
    """A box from corner ``lo`` to corner ``hi`` as a USD mesh: 8 points, 6 quads."""
    (x0, y0, z0), (x1, y1, z1) = lo, hi
    points = [[x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0], [x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]]
    faces = [0, 3, 2, 1, 4, 5, 6, 7, 0, 1, 5, 4, 1, 2, 6, 5, 2, 3, 7, 6, 3, 0, 4, 7]
    return {"points": _r(points), "faceVertexIndices": faces, "faceVertexCounts": [4] * 6}


class _Writer:
    def __init__(self) -> None:
        self.data: list[dict[str, Any]] = []

    def node(self, path: str, code: str | None = None, name: str | None = None, children: dict[str, str] | None = None, **attributes: Any) -> dict[str, Any]:
        attrs: dict[str, Any] = {}
        if code:
            attrs["bsi::ifc::class"] = class_attribute(code)
        if name:
            attrs["bsi::ifc::prop::Name"] = name
        for key, value in attributes.items():
            if value is not None:
                attrs[key.replace("__", "::")] = value
        node: dict[str, Any] = {"path": path}
        if children:
            node["children"] = children
        if attrs:
            node["attributes"] = attrs
        self.data.append(node)
        return node

    def box(self, path: str, code: str, lo: Sequence[float], hi: Sequence[float], rotation: float = 0.0, origin: Sequence[float] = (0, 0, 0), name: str | None = None, **attributes: Any) -> str:
        self.node(path, code, name, usd__xformop={"transform": transform(rotation, origin)}, usd__usdgeom__mesh=box_mesh(lo, hi), **attributes)
        return path


def _opening_span(opening: Opening, side: str, width: float, depth: float) -> tuple[float, float]:
    """An opening's interval along its wall, from the wall's x = 0 (south, north) or y = 0
    (west, east) end; ``offset`` is from the left end seen from outside."""
    offset, w = to_m(opening.offset), to_m(opening.width)
    start = {"south": offset, "east": offset, "north": width - offset - w, "west": depth - offset - w}[side]
    return start, start + w


def _wall_pieces(lo: float, hi: float, height: float, openings: list[tuple[float, float, float, float]]) -> list[tuple[float, float, float, float]]:
    """A wall from ``lo`` to ``hi`` (along it), 0..height, cut by openings (start, end, sill,
    head): pieces (start, end, z0, z1)."""
    pieces = []
    at = lo
    for start, end, sill, head in sorted(openings):
        start, end = max(start, lo), min(end, hi)
        if end <= start:
            continue
        if start > at:
            pieces.append((at, start, 0.0, height))
        if sill > 0:
            pieces.append((start, end, 0.0, min(sill, height)))
        if head < height:
            pieces.append((start, end, head, height))
        at = max(at, end)
    if at < hi:
        pieces.append((at, hi, 0.0, height))
    return pieces


def _walls(w: _Writer, prefix: str, sides: list[str], openings: list[Opening], width: float, depth: float, height: float, t: float,
           outside: bool, rotation: float, origin: Sequence[float]) -> list[str]:
    """Wall boxes round a rectangle 0..width x 0..depth: inside it (a building's outline is its
    outer face) or outside it (a casing round a frame). North and south walls take the corners."""
    paths = []
    o = t if outside else 0.0
    for side in sides:
        cuts = [(*_opening_span(op, side, width, depth), to_m(op.sill) if op.sill else 0.0, (to_m(op.sill) if op.sill else 0.0) + to_m(op.height))
                for op in openings if op.side == side]
        if side in ("south", "north"):
            along = (-o, width + o)
            across = (-t, 0.0) if outside and side == "south" else (depth, depth + t) if outside else (0.0, t) if side == "south" else (depth - t, depth)
        else:
            along = (0.0, depth) if outside else (t, depth - t)
            across = (-t, 0.0) if outside and side == "west" else (width, width + t) if outside else (0.0, t) if side == "west" else (width - t, width)
        for k, (a, b, z0, z1) in enumerate(_wall_pieces(*along, height, cuts)):
            if side in ("south", "north"):
                lo, hi = (a, across[0], z0), (b, across[1], z1)
            else:
                lo, hi = (across[0], a, z0), (across[1], b, z1)
            paths.append(w.box(f"{prefix}__wall_{side}_{k}", "IfcWall", lo, hi, rotation, origin))
    return paths


def _building(w: _Writer, b: Building, storey_children: dict[str, dict[str, str]]) -> str:
    ox, oy = to_m_list(b.origin)
    width, depth, rot = to_m(b.width), to_m(b.depth), to_deg(b.rotation)
    height = max([to_m(lv.elevation) + (to_m(lv.height) if lv.height else 0.0) for lv in b.levels] or [0.0])
    t = to_m(b.wall_thickness) if b.wall_thickness else WALL
    children: dict[str, str] = {}
    for lv in sorted(b.levels, key=lambda lv: to_m(lv.elevation)):
        path = f"{b.id}__{lv.id}"
        children[lv.id] = path
        if lv.kind == "roof":
            elev = to_m(lv.elevation)
            children[f"{lv.id}_slab"] = w.box(f"{path}__slab", "IfcSlabROOF", (0, 0, elev), (width, depth, elev + SLAB), rot, (ox, oy, 0))
        w.node(path, "IfcBuildingStorey", lv.name or lv.id, children=storey_children.get(path),
               bsi__ifc__prop__Elevation=_r(to_m(lv.elevation)))
    if height > 0:
        for path in _walls(w, b.id, wall_sides(b.walls), b.openings, width, depth, height, t, False, rot, (ox, oy, 0)):
            children[path.removeprefix(f"{b.id}__")] = path
    building = {"use": b.use, "wall_material": b.wall_material,
                "crane": {"capacity": b.crane.capacity.model_dump(exclude_none=True), "note": b.crane.note} if b.crane else None,
                "grid_x": b.grid.x.model_dump(exclude_none=True) if b.grid else None, "grid_y": b.grid.y.model_dump(exclude_none=True) if b.grid else None}
    w.node(b.id, "IfcBuilding", b.name or b.id, children=children, pac__building={k: v for k, v in building.items() if v is not None} or None)
    return b.id


def _cumulative(spans: Lengths) -> list[float]:
    out = [0.0]
    for span in to_m_list(spans):
        out.append(out[-1] + span)
    return out


def _structure(w: _Writer, s: Structure) -> str:
    ox, oy = to_m_list(s.origin)
    xs, ys = _cumulative(s.spans_x), _cumulative(s.spans_y)
    width, depth = xs[-1], ys[-1]
    tops = [to_m(lv.elevation) for lv in s.levels] + ([to_m(s.enclosure.height)] if s.enclosure else [])
    top = max(tops or [0.0])
    children: dict[str, str] = {}
    h = COLUMN / 2
    if s.levels:
        for i, x in enumerate(xs):
            for j, y in enumerate(ys):
                path = w.box(f"{s.id}__col_{i}_{j}", "IfcColumn", (x - h, y - h, 0), (x + h, y + h, top), 0, (ox, oy, 0))
                children[path.removeprefix(f"{s.id}__")] = path
    for lv in s.levels:
        x0, y0, x1, y1 = to_m_list(lv.extent) if lv.extent else (0.0, 0.0, width, depth)
        elev = to_m(lv.elevation)
        path = w.box(f"{s.id}__{lv.id}", "IfcSlabFLOOR", (x0, y0, elev - SLAB), (x1, y1, elev), 0, (ox, oy, 0), lv.name or lv.id,
                     pac__level={"elevation": _q(elev), "kind": lv.kind}, pac__platform={"use": lv.use} if lv.use else None)
        children[lv.id] = path
    if s.enclosure:
        t = to_m(s.enclosure.thickness) if s.enclosure.thickness else WALL
        for path in _walls(w, s.id, wall_sides(s.enclosure.walls), s.enclosure.openings, width, depth, to_m(s.enclosure.height), t, True, 0, (ox, oy, 0)):
            children[path.removeprefix(f"{s.id}__")] = path
    frame = {"x": _q([ox + x for x in xs]), "y": _q([oy + y for y in ys]),
             "levels": _q([to_m(lv.elevation) for lv in s.levels]) if s.levels else None,
             "bracing": s.bracing, "serves": s.serves or None}
    w.node(s.id, "IfcElementAssembly", s.name or s.id, children=children, pac__frame={k: v for k, v in frame.items() if v is not None})
    return s.id


def _segments(axis: Polyline) -> Iterator[tuple[int, list[float], float, float]]:
    """Each segment of a plan polyline: index, start point, length (m), direction (deg)."""
    pts = points_m(axis)
    for k, (a, b) in enumerate(zip(pts, pts[1:])):
        dx, dy = b[0] - a[0], b[1] - a[1]
        yield k, a, math.hypot(dx, dy), math.degrees(math.atan2(dy, dx))


def _rack(w: _Writer, r: Rack) -> str:
    half = to_m(r.width) / 2
    tiers = to_m_list(r.tiers)
    top = max(tiers)
    spacing = to_m(r.bent_spacing) if r.bent_spacing else BENT_SPACING
    children: dict[str, str] = {}
    for k, start, length, angle in _segments(r.axis):
        origin = (start[0], start[1], 0.0)
        stations = [i * spacing for i in range(int(length // spacing + 1e-9) + 1)]
        if length - stations[-1] > 1e-6:
            stations.append(length)
        for e, y in enumerate((-half, half - COLUMN)):
            for i, x in enumerate(stations):
                x0 = min(max(x - COLUMN / 2, 0.0), length - COLUMN)
                path = w.box(f"{r.id}__col_{k}_{i}_{e}", "IfcColumn", (x0, y, 0), (x0 + COLUMN, y + COLUMN, top), angle, origin)
                children[path.removeprefix(f"{r.id}__")] = path
            for t, z in enumerate(tiers):
                path = w.box(f"{r.id}__beam_{k}_{t}_{e}", "IfcBeam", (0, y, z - COLUMN), (length, y + COLUMN, z), angle, origin)
                children[path.removeprefix(f"{r.id}__")] = path
    rack = {"axis": r.axis.model_dump(exclude_none=True), "width": r.width.model_dump(exclude_none=True),
            "tiers": r.tiers.model_dump(exclude_none=True), "bent_spacing": r.bent_spacing.model_dump(exclude_none=True) if r.bent_spacing else None}
    w.node(r.id, "IfcElementAssembly", r.name or r.id, children=children, pac__rack={k: v for k, v in rack.items() if v is not None})
    return r.id


def _road(w: _Writer, road: Road) -> str:
    half = to_m(road.width) / 2
    children = {}
    for k, start, length, angle in _segments(road.axis):
        children[f"part_{k}"] = w.box(f"{road.id}__part_{k}", "IfcRoadPartCARRIAGEWAY", (-half if k == 0 else 0, -half, -ROAD), (length + half, half, 0), angle, (start[0], start[1], 0))
    road_attr = {"axis": road.axis.model_dump(exclude_none=True), "width": road.width.model_dump(exclude_none=True),
                 "headroom": road.headroom.model_dump(exclude_none=True) if road.headroom else None}
    w.node(road.id, "IfcRoad", road.name or road.id, children=children, pac__road={k: v for k, v in road_attr.items() if v is not None})
    return road.id


def clearance_boxes(item: Item) -> list[dict[str, Any]]:
    """An item's clearances as boxes in its own frame (``pac::clearance`` entries)."""
    length, width, height = item.extent()
    out = []
    for c in item.clearances:
        d = to_m(c.distance)
        h = to_m(c.height) if c.height else height
        if c.side in ("front", "back"):
            span = to_m(c.width) / 2 if c.width else width / 2
            x0, x1 = (-length / 2 - d, -length / 2) if c.side == "front" else (length / 2, length / 2 + d)
            lo, hi = (x0, -span, 0), (x1, span, h)
        elif c.side in ("left", "right"):
            span = to_m(c.width) / 2 if c.width else length / 2
            y0, y1 = (width / 2, width / 2 + d) if c.side == "left" else (-width / 2 - d, -width / 2)
            lo, hi = (-span, y0, 0), (span, y1, h)
        elif c.side == "top":
            lo, hi = (-length / 2, -width / 2, height), (length / 2, width / 2, height + d)
        else:
            lo, hi = (-length / 2 - d, -width / 2 - d, 0), (length / 2 + d, width / 2 + d, h)
        out.append({"kind": c.kind, "side": c.side, "min": _q(list(lo)), "max": _q(list(hi))})
    return out


def _item(w: _Writer, item: Item) -> str:
    length, width, height = item.extent()
    x, y, z = to_m_list(item.position)
    shape = {"kind": item.shape, "size": item.size.model_dump(exclude_none=True) if item.size else None,
             **{k: getattr(item, k).model_dump(exclude_none=True) for k in ("diameter", "height", "length") if getattr(item, k) is not None}}
    placement = {"building": item.mount.building, "structure": item.mount.structure, "level": item.mount.level} if item.mount else {}
    if item.block:
        placement["block"] = item.block
    equipment = {"id": item.id, "tag": item.tag, "class": item.class_, "service": item.service}
    return w.box(item.id, item_class(item), (-length / 2, -width / 2, 0), (length / 2, width / 2, height), to_deg(item.rotation), (x, y, z), item.tag,
                 pac__equipment={k: v for k, v in equipment.items() if v is not None},
                 pac__placement={k: v for k, v in placement.items() if v is not None} or None,
                 pac__shape={k: v for k, v in shape.items() if v is not None},
                 pac__clearance=clearance_boxes(item) or None)


def zone_bounds(zone: Zone) -> tuple[list[float], list[float]] | None:
    """A zone's bounding box in metres, or None for a zone sized from its sources."""
    if zone.shape == "box":
        v = to_m_list(zone.box)  # type: ignore[arg-type]
        return v[:3], v[3:]
    if zone.shape in ("sphere", "cylinder"):
        cx, cy, cz = to_m_list(zone.centre)  # type: ignore[arg-type]
        r = to_m(zone.radius)  # type: ignore[arg-type]
        top = cz + (to_m(zone.height) if zone.shape == "cylinder" else r)  # type: ignore[arg-type]
        return [cx - r, cy - r, cz - r if zone.shape == "sphere" else cz], [cx + r, cy + r, top]
    return None


def _zone(w: _Writer, zone: Zone) -> str:
    code = "IfcSpatialZoneRESERVATION" if zone.kind in KEEP_CLEAR else "IfcSpatialZone"
    attrs = {"kind": zone.kind, "shape": zone.shape, "radius": zone.radius.model_dump(exclude_none=True) if zone.radius else None,
             "serves": zone.serves or None, "sources": zone.sources or None, "reach": zone.reach.model_dump(exclude_none=True) if zone.reach else None,
             "basis": zone.basis}
    pac_zone = {k: v for k, v in attrs.items() if v is not None}
    bounds = zone_bounds(zone)
    if bounds is None:
        w.node(zone.id, code, zone.name or zone.id, pac__zone=pac_zone)
        return zone.id
    return w.box(zone.id, code, bounds[0], bounds[1], 0, (0, 0, 0), zone.name or zone.id, pac__zone=pac_zone)


def write_ifcx(concept: LayoutConcept, *, id: str = "layout", author: str = "plant-formats", timestamp: str | None = None) -> dict[str, Any]:
    """The layout as an IFCX document: the site, its buildings and storeys, structures, racks,
    roads, zones and items, each with its IFC 4.3 class, a box and its ``pac::`` attributes.
    Entries with a TBD length are left out."""
    from .layout import _known

    w = _Writer()
    storey_children: dict[str, dict[str, str]] = {}
    site_children: dict[str, str] = {}
    for item in concept.items:
        if not _known(item.position, item.size, item.diameter, item.height, item.length, item.rotation, *(c.distance for c in item.clearances)):
            continue
        path = _item(w, item)
        if item.mount and item.mount.building:
            storey_children.setdefault(f"{item.mount.building}__{item.mount.level}", {})[item.id] = path
        else:
            site_children[item.id] = path
    for room in concept.rooms:
        attrs = {"kind": room.kind, "polygon": None}
        w.node(room.id, "IfcSpace", room.name or room.id, pac__room={k: v for k, v in attrs.items() if v is not None} or None)
        if room.level:
            storey_children.setdefault(f"{room.building}__{room.level}", {})[room.id] = room.id
    for entry, write in [*((b, lambda b: _building(w, b, storey_children)) for b in concept.buildings),
                         *((s, lambda s: _structure(w, s)) for s in concept.structures),
                         *((r, lambda r: _rack(w, r)) for r in concept.racks),
                         *((road, lambda road: _road(w, road)) for road in concept.roads)]:
        mark = len(w.data)
        try:
            site_children[entry.id] = write(entry)
        except ValueError:  # a TBD length: the entry has no geometry yet
            del w.data[mark:]
    for block in concept.blocks:
        site_children[block.id] = w.node(block.id, "IfcSpatialZone", block.name or block.id, pac__block={"kind": block.kind})["path"]
    for zone in concept.zones:
        if _known(zone.box, zone.centre, zone.radius, zone.height):
            site_children[zone.id] = _zone(w, zone)
    name = (concept.plant or {}).get("name")
    w.node("site", "IfcSite", name, children=site_children)
    return {
        "header": {"id": id, "ifcxVersion": "ifcx_alpha", "dataVersion": "0.1.0", "author": author,
                   "timestamp": timestamp if timestamp is not None else date.today().isoformat()},
        "imports": [{"uri": u} for u in IMPORTS],
        "schemas": {},
        "data": w.data,
    }


def render(doc: dict[str, Any]) -> str:
    """An IFCX document as JSON, one node per line, so a diff shows which objects moved."""
    head = {k: v for k, v in doc.items() if k != "data"}
    lines = [json.dumps(n, ensure_ascii=False, separators=(",", ":")) for n in doc.get("data", [])]
    text = json.dumps(head, indent=1, ensure_ascii=False)[:-2] + ',\n "data": [\n' + ",\n".join(lines) + "\n ]\n}\n"
    return text


# ---------------------------------------------------------------------------------------------
# Command line


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m plant_formats.ifcx", description="Check IFCX files; write IFCX from a layout.")
    sub = parser.add_subparsers(dest="command", required=True)
    c = sub.add_parser("check", help="check IFCX files (JSON or YAML) and their clashes; exit 1 on an error")
    c.add_argument("files", nargs="+")
    c.add_argument("--strict", action="store_true", help="also exit 1 on a warning")
    wr = sub.add_parser("write", help="write the IFCX of a pac/layout-concept file")
    wr.add_argument("layout")
    wr.add_argument("-o", "--out", required=True)
    wr.add_argument("--timestamp", default=None)
    n = sub.add_parser("namespace", help="write the pac:: namespace files")
    n.add_argument("--out", default="schemas")
    n.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    if args.command == "check":
        findings = [f for file in args.files for f in check_ifcx_file(file)]
        for finding in findings:
            print(finding)
        errors = sum(f.level == "error" for f in findings)
        warnings = sum(f.level == "warning" for f in findings)
        print(f"{len(args.files)} file(s): {errors} error(s), {warnings} warning(s)", file=sys.stderr)
        return 1 if errors or (args.strict and warnings) else 0
    if args.command == "write":
        data = yaml.safe_load(FsPath(args.layout).read_text(encoding="utf-8"))
        concept = LayoutConcept.model_validate(data)
        FsPath(args.out).write_text(render(write_ifcx(concept, id=FsPath(args.out).stem, timestamp=args.timestamp)), encoding="utf-8")
        return 0
    directory = FsPath(args.out)
    if args.check:
        stale = stale_namespace(directory)
        for file in stale:
            print(f"{directory / file}: out of date; run python -m plant_formats.ifcx namespace --out {directory}")
        return 1 if stale else 0
    for path in write_namespace(directory):
        print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
