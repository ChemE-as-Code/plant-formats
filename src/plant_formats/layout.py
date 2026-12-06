"""The layout source formats: ``pac/layout-concept/0.3``, ``pac/layout-requirements/0.3`` and
``pac/routing/0.2``.

The plant's arrangement as YAML, written by people and agents; the 3D model is generated from it
as IFCX (``plant_formats.ifcx``), where every object has its IFC 4.3 class. The section and field
names are Plant as Code's (formats/layout-concept, layout-requirements and routing overlays,
CC BY 4.0) and the versions continue theirs. What the shared versions change:

- every length is a ``Quantity`` (PaC wrote millimetres as bare numbers and in key names,
  ``grid_mm``, ``origin_mm``); a point, a size or a box is a *vector* quantity, one unit for all
  its numbers: ``position: {value: [45, 30, 0], unit: m}``;
- the layout names the design basis's ``IfcSite`` by ``{ref}`` and equipment by id and tag;
- layout-concept gains ``structures`` (steel frames, enclosures), item shapes and clearances.

Coordinates are the plant frame: x east, y north, z up, origin at the site's south-west corner.
Rotations are counter-clockwise seen from above. Single-file rules are model validators here; the
rules that need the tagging, the equipment list or several layout files are in
``cross_file_findings``; the geometric checks (clashes, separations) in ``plant_formats.clash``.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Iterator
from typing import Annotated, Any, Literal

from pydantic import AfterValidator, Field, model_validator

from . import units
from .core import (
    Id,
    Provenance,
    Quantity,
    Ref,
    Status,
    Strict,
    _Dimension,
    _dimension_check,
    meta,
    quantity,
)
from .documents import Document
from .findings import Finding
from .yamlio import Path, line_of

# ---------------------------------------------------------------------------------------------
# Geometry types


class Lengths(Quantity):
    """A vector quantity: several numbers in one length unit, e.g. a point ``[x, y, z]``, a size
    ``[length, width, height]`` or a box ``[x0, y0, x1, y1]``. Provenance and status work as for
    any quantity."""

    value: list[float] | Literal["TBD"]  # type: ignore[assignment]

    @model_validator(mode="after")
    def _finite(self) -> Lengths:
        if isinstance(self.value, list) and not all(math.isfinite(v) for v in self.value):
            raise ValueError("every number of a vector must be finite")
        return self


class Polyline(Quantity):
    """Points ``[[x, y], ...]`` or ``[[x, y, z], ...]`` in one length unit: a road's or rack's
    axis, a route."""

    value: list[list[float]] | Literal["TBD"]  # type: ignore[assignment]

    @model_validator(mode="after")
    def _points(self) -> Polyline:
        if isinstance(self.value, list):
            if len(self.value) < 2:
                raise ValueError("a polyline needs at least two points")
            sizes = {len(p) for p in self.value}
            if not sizes <= {2, 3} or len(sizes) != 1:
                raise ValueError("every point has two numbers [x, y] or every point three [x, y, z]")
            if not all(math.isfinite(v) for p in self.value for v in p):
                raise ValueError("every number of a polyline must be finite")
        return self


def _count_check(counts: tuple[int, ...], what: str):
    def check(q: Lengths) -> Lengths:
        if isinstance(q.value, list) and counts and len(q.value) not in counts:
            raise ValueError(f"{what} has {' or '.join(map(str, counts))} numbers, not {len(q.value)}")
        return q

    return check


def lengths(*counts: int, what: str = "the vector") -> Any:
    """A ``Lengths`` type with ``counts`` numbers (any number when empty), in a length unit."""
    return Annotated[Lengths, AfterValidator(_dimension_check("length")), AfterValidator(_count_check(counts, what)), _Dimension("length")]


def _polyline_check(q: Polyline) -> Polyline:
    return _dimension_check("length")(q)  # type: ignore[return-value]


#: A polyline in a length unit.
Path3 = Annotated[Polyline, AfterValidator(_polyline_check), _Dimension("length")]

ANGLE_UNITS = ("deg", "rad")


def _angle_check(q: Quantity) -> Quantity:
    if q.unit not in ANGLE_UNITS:
        raise ValueError(f"an angle is in deg or rad, not {q.unit!r}")
    return q


#: A plane angle (UCUM ``deg`` or ``rad``); counter-clockwise seen from above.
Angle = Annotated[Quantity, AfterValidator(_angle_check), _Dimension("dimensionless")]

Length = quantity("length")
Point = lengths(2, 3, what="a point")
Point3 = lengths(3, what="a point [x, y, z]")
Box2 = lengths(4, what="a plan box [x0, y0, x1, y1]")
Box3 = lengths(6, what="a box [x0, y0, z0, x1, y1, z1]")
Size3 = lengths(3, what="a size [length, width, height]")


def to_m(q: Quantity) -> float:
    """A length quantity in metres (``TBD`` raises ``ValueError``)."""
    if not isinstance(q.value, (int, float)):
        raise ValueError("the value is TBD")
    return float(q.value) * units.parse(q.unit).factor


def to_m_list(q: Lengths) -> list[float]:
    if not isinstance(q.value, list):
        raise ValueError("the value is TBD")
    factor = units.parse(q.unit).factor
    return [v * factor for v in q.value]


def points_m(q: Polyline) -> list[list[float]]:
    if not isinstance(q.value, list):
        raise ValueError("the value is TBD")
    factor = units.parse(q.unit).factor
    return [[v * factor for v in p] for p in q.value]


def to_deg(q: Quantity | None) -> float:
    if q is None:
        return 0.0
    if not isinstance(q.value, (int, float)):
        raise ValueError("the value is TBD")
    return float(q.value) if q.unit == "deg" else math.degrees(float(q.value))


def _known(*values: Any) -> bool:
    """None of the values is TBD."""
    return all(getattr(v, "value", None) != "TBD" for v in values if v is not None)


class Entry(Strict):
    """A list entry with its own provenance and status (the defaults for its quantities)."""

    provenance: Provenance | None = None
    status: Status | None = None
    note: str | None = None


_IFC = "IFC 4.3"
Side = Literal["north", "south", "east", "west"]

# ---------------------------------------------------------------------------------------------
# pac/layout-concept/0.3


class Plot(Strict):
    width: Length = meta(description="Extent along x (east).")
    depth: Length = meta(description="Extent along y (north).")
    outline: Path3 | None = meta(default=None, description="The boundary, when not the width x depth rectangle.")


class DesignVehicle(Strict):
    name: str
    length: Length | None = None
    width: Length | None = None
    turning_radius: Length | None = None


class Site(Strict):
    IfcSite: Ref | None = meta(default=None, mode="ref", standard=f"{_IFC} IfcSite", description="The design basis's site: {ref: \"design_basis#IfcSite\"}.")
    north: Angle | Ref | None = meta(default=None, mode="value_or_ref", description="Plant north from the y axis, counter-clockwise (PaC 0.2: north_deg).")
    wind_from: str | None = meta(default=None, description="Where the prevailing wind comes from, e.g. south-west.")
    plot: Plot
    design_vehicle: DesignVehicle | None = None


class Block(Entry):
    """A plot area (PaC: block), e.g. a process area or the storage area."""

    id: Id
    name: str | None = None
    box: Box2
    kind: Literal["process", "utilities", "storage", "buildings", "road", "reserved", "other"] = "process"


class Level(Entry):
    """A floor of a building (an ``IfcBuildingStorey``) or a deck or platform of a structure."""

    id: Id
    name: str | None = None
    elevation: Length = meta(description="Top of the floor above the plant's zero.")
    height: Length | None = meta(default=None, description="Clear height to the level above.")
    kind: Literal["floor", "roof", "mezzanine", "deck", "platform"] = "floor"
    extent: Box2 | None = meta(default=None, description="A structure level's outline in the frame's coordinates, from its origin; the whole frame when left out.")
    use: str | None = meta(default=None, description="e.g. occasional, operation, maintenance")


class Opening(Entry):
    """An opening in a wall: a door, a louvre, a pipe band. ``offset`` is from the left end of
    the side seen from outside (west side: from its north end; south: from the west end; east:
    from the south end; north: from the east end)."""

    id: Id
    side: Side
    offset: Length
    width: Length
    height: Length
    sill: Length | None = None
    kind: Literal["door", "roller_door", "opening", "louvre", "hatch", "window"] = "opening"


Walls = Literal["all", "none"] | list[Side]


def wall_sides(walls: Walls) -> list[str]:
    if walls == "all":
        return ["south", "east", "north", "west"]
    if walls == "none":
        return []
    return list(walls)


class Grid(Strict):
    x: lengths() = meta(description="Column lines along x, as offsets from the origin.")  # type: ignore[valid-type]
    y: lengths() = meta(description="Column lines along y, as offsets from the origin.")  # type: ignore[valid-type]


class Crane(Strict):
    capacity: quantity("mass")  # type: ignore[valid-type]
    note: str | None = None


class Building(Entry):
    """A building (``IfcBuilding``): a rectangle from its south-west corner. Its width and depth
    are outside dimensions; the walls stand inside them."""

    id: Id
    name: str | None = None
    use: str | None = None
    origin: lengths(2, what="an origin [x, y]")  # type: ignore[valid-type]
    rotation: Angle | None = meta(default=None, description="About the origin.")
    width: Length = meta(description="Along the building's x.")
    depth: Length = meta(description="Along the building's y.")
    levels: list[Level] = meta(default_factory=list, standard=f"{_IFC} IfcBuildingStorey")
    grid: Grid | None = meta(default=None, standard=f"{_IFC} IfcGrid")
    walls: Walls = "all"
    wall_material: str | None = None
    wall_thickness: Length | None = meta(default=None, description="0.2 m when left out.")
    openings: list[Opening] = meta(default_factory=list, standard=f"{_IFC} IfcOpeningElement")
    crane: Crane | None = None

    @model_validator(mode="after")
    def _levels(self) -> Building:
        _unique("levels", self.levels)
        _unique("openings", self.openings)
        return self


class Stair(Entry):
    id: Id
    from_: Literal["grade"] | Id = meta(alias="from", description="A level id, or grade.")
    to: Id
    side: Side | None = None
    offset: Length | None = None
    width: Length | None = None


class Ladder(Entry):
    id: Id
    from_: Literal["grade"] | Id = meta(alias="from", description="A level id, or grade.")
    to: Id
    at: Point | None = meta(default=None, description="Its foot, in the frame's coordinates.")
    facing: Side | None = None


class Enclosure(Strict):
    """Walls round a frame (a cold box casing, a fire wall); they stand outside the frame."""

    walls: Walls = "all"
    height: Length
    material: str | None = None
    thickness: Length | None = meta(default=None, description="0.2 m when left out.")
    openings: list[Opening] = Field(default_factory=list)


Bracing = Literal["none", "x", "k"]


class Structure(Entry):
    """A steel frame from ``origin`` with bays ``spans_x`` x ``spans_y`` (``IfcElementAssembly``
    of ``IfcColumn``, ``IfcBeam`` and ``IfcSlab``), or a free-standing wall (no levels, an
    enclosure). Added in 0.3."""

    id: Id
    name: str | None = None
    origin: lengths(2, what="an origin [x, y]")  # type: ignore[valid-type]
    spans_x: lengths(what="spans_x")  # type: ignore[valid-type]
    spans_y: lengths(what="spans_y")  # type: ignore[valid-type]
    levels: list[Level] = Field(default_factory=list)
    bracing: Bracing | dict[Side, Bracing] | None = None
    stairs: list[Stair] = meta(default_factory=list, standard=f"{_IFC} IfcStair")
    ladders: list[Ladder] = meta(default_factory=list, standard=f"{_IFC} IfcStair (LADDER)")
    enclosure: Enclosure | None = None
    serves: list[str] = meta(default_factory=list, description="What it gives access to (valves, items).")

    @model_validator(mode="after")
    def _check(self) -> Structure:
        _unique("levels", self.levels)
        level_ids = {lv.id for lv in self.levels}
        for way in [*self.stairs, *self.ladders]:
            for end in (way.from_, way.to):
                if end != "grade" and end not in level_ids:
                    raise ValueError(f"{way.id}: no level {end!r} in structure {self.id}")
        if not self.levels and self.enclosure is None:
            raise ValueError(f"structure {self.id} has neither levels nor an enclosure")
        return self


class Room(Entry):
    """A room (``IfcSpace``) on a building level."""

    id: Id
    name: str | None = None
    building: Id
    level: Id | None = None
    box: Box2 | None = None
    kind: str | None = None


class Road(Entry):
    id: Id
    name: str | None = None
    axis: Path3 = meta(description="The centreline (PaC: points).")
    width: Length
    headroom: Length | None = None


class Rack(Entry):
    """A pipe rack: a centreline, a width and its tiers (top of steel)."""

    id: Id
    name: str | None = None
    axis: Path3 = meta(description="The centreline (PaC: points).")
    width: Length
    tiers: lengths(what="tiers") = meta(description="Top of steel of each tier.")  # type: ignore[valid-type]
    bent_spacing: Length | None = meta(default=None, description="6 m when left out.")


class Mount(Strict):
    """What an item stands on: a building level or a structure level."""

    building: Id | None = None
    structure: Id | None = None
    level: Id

    @model_validator(mode="after")
    def _one(self) -> Mount:
        if (self.building is None) == (self.structure is None):
            raise ValueError("a mount names a building or a structure, not both")
        return self


ClearanceSide = Literal["front", "back", "left", "right", "top", "all"]


class Clearance(Entry):
    """Space kept free next to an item, in its own frame: ``front`` is its -x end (a horizontal
    item's head, a pump's suction), ``back`` +x, ``left`` +y, ``right`` -y, ``all`` round the
    footprint. The box is the face's size unless ``width`` and ``height`` say otherwise."""

    kind: Literal["access", "maintenance", "operation", "bundle_pull", "lift", "escape"]
    side: ClearanceSide
    distance: Length
    width: Length | None = None
    height: Length | None = None


class ItemPlatform(Entry):
    """A platform round a vertical item, at an elevation above the plant's zero, over the arc
    from ``arc_from`` to ``arc_to`` (counter-clockwise from the item's x)."""

    elevation: Length
    arc_from: Angle | None = None
    arc_to: Angle | None = None


class ItemAccess(Strict):
    platforms: list[ItemPlatform] = Field(default_factory=list)
    ladder_side: Angle | None = None
    note: str | None = None


Shape = Literal["box", "vertical_cylinder", "horizontal_cylinder"]


class Item(Entry):
    """An equipment item's placement: its footprint centre at the bottom (``position``), its
    turn about the vertical, its shape and size. ``id`` is the item's id in the equipment list,
    ``tag`` its tag (checked against the plant's tagging)."""

    id: Id
    tag: str = meta(standard="DEXPI 2.0.1 TagName")
    class_: str | None = meta(default=None, alias="class", standard="DEXPI 2.0.1 equipment class name")
    IfcClass: str | None = meta(default=None, standard=_IFC, description="The IFC class, when not the one the DEXPI class maps to.")
    service: str | None = None
    block: Id | None = None
    position: Point3
    rotation: Angle | None = None
    mount: Mount | None = None
    shape: Shape = "box"
    size: Size3 | None = meta(default=None, description="A box's [length, width, height], length along the item's x.")
    diameter: Length | None = None
    height: Length | None = meta(default=None, description="A vertical cylinder's height; a horizontal one's overall height (the diameter when left out).")
    length: Length | None = meta(default=None, description="A horizontal cylinder's length, along its x.")
    clearances: list[Clearance] = Field(default_factory=list)
    access: ItemAccess | None = None

    @model_validator(mode="after")
    def _shape(self) -> Item:
        needs = {"box": ("size",), "vertical_cylinder": ("diameter", "height"), "horizontal_cylinder": ("diameter", "length")}[self.shape]
        missing = [n for n in needs if getattr(self, n) is None]
        if missing:
            raise ValueError(f"a {self.shape} needs {' and '.join(missing)}")
        return self

    def extent(self) -> tuple[float, float, float]:
        """Length (own x), width (own y) and height in metres."""
        if self.shape == "box":
            return tuple(to_m_list(self.size))  # type: ignore[arg-type, return-value]
        d = to_m(self.diameter)  # type: ignore[arg-type]
        if self.shape == "vertical_cylinder":
            return d, d, to_m(self.height)  # type: ignore[arg-type]
        return to_m(self.length), d, to_m(self.height) if self.height else d  # type: ignore[arg-type]


ZoneKind = Literal[
    "keep_clear", "laydown", "crane_pad", "maintenance", "escape", "access", "reserved",
    "hazardous", "oxygen_enriched", "oxygen_deficient", "noise", "other",
]

#: Zone kinds nothing may stand in (a clash check obstacle), unless the zone serves it.
KEEP_CLEAR = frozenset({"keep_clear", "laydown", "crane_pad", "maintenance", "escape", "access"})


class Zone(Entry):
    """A volume: a box, a sphere or a vertical cylinder, or (``sources``) one a tool sizes from
    its release sources. Hazardous-area classification itself is the safety family's format."""

    id: Id
    name: str | None = None
    kind: ZoneKind
    shape: Literal["box", "sphere", "cylinder"] | None = None
    box: Box3 | None = None
    centre: Point3 | None = None
    radius: Length | None = None
    height: Length | None = meta(default=None, description="A cylinder's height, up from its centre.")
    sources: list[Id] = meta(default_factory=list, description="Items whose releases set the zone (no shape: a tool sizes it).")
    serves: list[Id] = meta(default_factory=list, description="Items the zone is for; they may stand in it.")
    reach: Length | None = meta(default=None, description="A crane pad's working radius.")
    basis: str | None = None

    @model_validator(mode="after")
    def _shape(self) -> Zone:
        need = {None: (), "box": ("box",), "sphere": ("centre", "radius"), "cylinder": ("centre", "radius", "height")}[self.shape]
        missing = [n for n in need if getattr(self, n) is None]
        if missing:
            raise ValueError(f"a {self.shape} zone needs {' and '.join(missing)}")
        if self.shape is None and not self.sources:
            raise ValueError("a zone needs a shape or sources")
        if self.box is not None and isinstance(self.box.value, list):
            v = self.box.value
            if not (v[0] < v[3] and v[1] < v[4] and v[2] < v[5]):
                raise ValueError("box: [x0, y0, z0, x1, y1, z1] with x0 < x1, y0 < y1, z0 < z1")
        return self


class AccessWay(Entry):
    """A walkway or escape route at grade or on a level (PaC: access)."""

    id: Id
    kind: Literal["walkway", "escape_route", "stair", "ladder", "vehicle"]
    axis: Path3
    width: Length
    height: Length | None = meta(default=None, description="Clear headroom.")
    serves: list[Id] = Field(default_factory=list)


class CriticalLine(Entry):
    """A line whose route the layout fixes (a gravity line, a relief tailpipe)."""

    line: str = meta(standard="DEXPI 2.0.1 LineNumber")
    from_: Id | None = meta(default=None, alias="from")
    to: Id | None = None
    points: Path3


_OPEN_REPEATS = "Repeated trains; not modelled in 0.3, accepted as written."


class LayoutConcept(Document):
    """A plant's layout (``layout/layout-concept.yaml``)."""

    schema_: Literal["pac/layout-concept/0.3"] = Field(alias="schema")
    plant: dict[str, str] | None = meta(default=None, description="name: the plant's name.")
    site: Site
    blocks: list[Block] = Field(default_factory=list)
    buildings: list[Building] = meta(default_factory=list, standard=f"{_IFC} IfcBuilding")
    structures: list[Structure] = meta(default_factory=list, standard=f"{_IFC} IfcElementAssembly")
    rooms: list[Room] = meta(default_factory=list, standard=f"{_IFC} IfcSpace")
    roads: list[Road] = meta(default_factory=list, standard=f"{_IFC} IfcRoad")
    racks: list[Rack] = meta(default_factory=list, standard=f"{_IFC} IfcElementAssembly (PaC: pac::rack)")
    items: list[Item] = meta(default_factory=list, standard="DEXPI 2.0.1 Equipment; IFC 4.3 distribution elements")
    lines: list[CriticalLine] = Field(default_factory=list)
    access: list[AccessWay] = Field(default_factory=list)
    zones: list[Zone] = meta(default_factory=list, standard=f"{_IFC} IfcSpatialZone")
    notes: list[str] = Field(default_factory=list)
    repeats: Any = meta(default=None, description=_OPEN_REPEATS)

    @model_validator(mode="after")
    def _check(self) -> LayoutConcept:
        seen: dict[str, str] = {}
        for section in ("blocks", "buildings", "structures", "rooms", "roads", "racks", "items", "zones", "access"):
            for entry in getattr(self, section):
                if entry.id in seen:
                    raise ValueError(f"id {entry.id!r} is used in {seen[entry.id]} and {section}; ids are unique in the layout")
                seen[entry.id] = section
        buildings = {b.id: b for b in self.buildings}
        structures = {s.id: s for s in self.structures}
        items = {i.id for i in self.items}
        tags: dict[str, str] = {}
        for item in self.items:
            if item.tag in tags:
                raise ValueError(f"items {tags[item.tag]} and {item.id} have the same tag {item.tag!r}")
            tags[item.tag] = item.id
            if item.block and seen.get(item.block) != "blocks":
                raise ValueError(f"item {item.id}: no block {item.block!r}")
            if item.mount:
                _check_mount(item, buildings, structures)
        for room in self.rooms:
            if room.building not in buildings:
                raise ValueError(f"room {room.id}: no building {room.building!r}")
            if room.level and room.level not in {lv.id for lv in buildings[room.building].levels}:
                raise ValueError(f"room {room.id}: building {room.building} has no level {room.level!r}")
        for zone in self.zones:
            for name in ("serves", "sources"):
                unknown = [i for i in getattr(zone, name) if i not in items]
                if unknown:
                    raise ValueError(f"zone {zone.id}: {name} names no item {', '.join(unknown)}")
        for line in self.lines:
            for end in (line.from_, line.to):
                if end and end not in items:
                    raise ValueError(f"line {line.line}: no item {end!r}")
        return self


#: How far an item's bottom may be from its mount's elevation (m).
MOUNT_TOLERANCE = 1e-3


def _check_mount(item: Item, buildings: dict[str, Building], structures: dict[str, Structure]) -> None:
    mount = item.mount
    assert mount is not None
    if mount.building:
        if mount.building not in buildings:
            raise ValueError(f"item {item.id}: no building {mount.building!r}")
        levels = buildings[mount.building].levels
    else:
        if mount.structure not in structures:
            raise ValueError(f"item {item.id}: no structure {mount.structure!r}")
        levels = structures[mount.structure].levels  # type: ignore[index]
    level = next((lv for lv in levels if lv.id == mount.level), None)
    if level is None:
        raise ValueError(f"item {item.id}: {mount.building or mount.structure} has no level {mount.level!r}")
    if _known(item.position, level.elevation):
        z = to_m_list(item.position)[2]
        if abs(z - to_m(level.elevation)) > MOUNT_TOLERANCE:
            raise ValueError(f"item {item.id} stands at z = {z:g} m, its level {mount.level} at {to_m(level.elevation):g} m")


def _unique(name: str, entries: Iterable[Any], key: str = "id") -> None:
    seen: set[str] = set()
    for entry in entries:
        value = getattr(entry, key)
        if value in seen:
            raise ValueError(f"{name}: {key} {value!r} appears twice")
        seen.add(value)


# ---------------------------------------------------------------------------------------------
# pac/layout-requirements/0.3

#: Muther's closeness codes (Systematic Layout Planning): Absolutely necessary, Especially
#: important, Important, Ordinary, Unimportant, not desirable (X).
Closeness = Literal["A", "E", "I", "O", "U", "X"]

#: Relations the shared checks evaluate; other relations are kept and reported to people.
CHECKED_RELATIONS = ("apart", "near")


class LayoutRequirement(Entry):
    """One requirement around a relation between items, areas or a line, e.g. a separation
    (``relation: apart, pairs: [[cb_1, b1]], min_distance: 53 m``)."""

    id: Id
    relation: str = meta(description="apart, near, same_block, above, below, gravity, on_rack, closeness, ...")
    text: str | None = None
    kind: str | None = meta(default=None, description="What the requirement serves: safety, process, maintenance, operation, ...")
    items: list[Id] = meta(default_factory=list, description="Layout ids (items, buildings, structures, zones, roads, racks).")
    pairs: list[Annotated[list[Id], Field(min_length=2, max_length=2)]] = Field(default_factory=list)
    line: str | None = meta(default=None, standard="DEXPI 2.0.1 LineNumber")
    from_: Id | None = meta(default=None, alias="from")
    nozzles: list[str] = Field(default_factory=list)
    areas: list[Id] = meta(default_factory=list, description="Layout blocks.")
    min_drop: Length | None = None
    max_distance: Length | None = None
    min_distance: Length | None = None
    max_length: Length | None = None
    min_share: quantity("dimensionless") | None = None  # type: ignore[valid-type]
    not_across: list[Id] = Field(default_factory=list)
    closeness: Closeness | None = meta(default=None, standard="Muther, Systematic Layout Planning (closeness codes)")
    source: str | None = None
    basis: str | None = None

    @model_validator(mode="after")
    def _check(self) -> LayoutRequirement:
        if (self.min_distance or self.max_distance) and not (self.items or self.pairs):
            raise ValueError(f"{self.id}: a distance needs items or pairs")
        if self.min_distance and self.max_distance and _known(self.min_distance, self.max_distance):
            if to_m(self.min_distance) > to_m(self.max_distance):
                raise ValueError(f"{self.id}: min_distance is above max_distance")
        if self.relation == "apart" and self.min_distance is None:
            raise ValueError(f"{self.id}: relation apart needs min_distance")
        if self.relation == "near" and self.max_distance is None:
            raise ValueError(f"{self.id}: relation near needs max_distance")
        return self

    def pairs_of(self) -> list[tuple[str, str]]:
        """The pairs the distance applies to: ``pairs``, or every pair of ``items``."""
        if self.pairs:
            return [(a, b) for a, b in self.pairs]
        return [(a, b) for i, a in enumerate(self.items) for b in self.items[i + 1 :]]


class LayoutRequirements(Document):
    """What the layout must satisfy (``layout/layout-requirements.yaml``)."""

    schema_: Literal["pac/layout-requirements/0.3"] = Field(alias="schema")
    requirements: list[LayoutRequirement] = meta(
        default_factory=list, standard="PaC (requirement entries around a relation; closeness codes after Muther's Systematic Layout Planning)"
    )
    none: list[str] = meta(default_factory=list, description="What was considered and needs no requirement, with the reason.")

    @model_validator(mode="after")
    def _ids(self) -> LayoutRequirements:
        _unique("requirements", self.requirements)
        return self


# ---------------------------------------------------------------------------------------------
# pac/routing/0.2


class RoutingArea(Entry):
    id: Id
    name: str | None = None
    box: Box2


class Plane(Entry):
    id: Id
    z_min: Length
    z_max: Length


class Walkway(Entry):
    id: Id
    polygon: Path3
    z: Length | None = None


class TieIn(Entry):
    """Where a line leaves the plot: a battery limit, a tanker coupling, a drain hub. Keyed by
    the P&ID's off-page connector id where there is one."""

    id: Id
    lines: list[str] = Field(default_factory=list)
    position: Point3 | None = None
    direction: list[float] | None = meta(default=None, description="A unit vector [x, y, z].")
    rack: Id | None = meta(default=None, of=["layout_concept#racks[*]"])
    rack_end: Literal["start", "end"] | None = None


class Supports(Strict):
    near_elbow: Length | None = None
    near_item_mass: quantity("mass") | None = meta(default=None, description="PaC 0.1: near_item_kg.")  # type: ignore[valid-type]
    near_item: Length | None = meta(default=None, description="PaC 0.1: near_item_mm.")
    near_nozzle: Length | None = None
    riser_guide: Length | None = None
    reach: dict[str, Length] | None = None
    steel: Any = meta(default=None, description="Steel rules, accepted as written.")
    stress: Any = meta(default=None, description="Stress rules, accepted as written.")


class Corridor(Entry):
    """A rack's tiers and the services each carries (CaC: rules.tiers)."""

    id: Id | None = None
    rack: Id = meta(of=["layout_concept#racks[*]"])
    levels: lengths(what="levels")  # type: ignore[valid-type]
    services: list[str] = meta(default_factory=list, description="Fluids or line-number prefixes.")


class Scope(Strict):
    lines: list[str] = meta(description="Line-number prefixes.")
    reviews: list[Literal["routing", "supports"]] = Field(default_factory=list)


class LocalRack(Entry):
    id: Id | None = None
    kind: Literal["local_rack", "sleepers"]
    dir: Literal["x", "y"]
    across: Length
    from_: Length = meta(alias="from")
    to: Length
    width: Length | None = None
    tiers: lengths() | None = None  # type: ignore[valid-type]


class Vent(Entry):
    """How far a vent or relief outlet rises (CaC: rules.vents)."""

    lines: list[str]
    rise: Length | None = None
    max_rise: Length | None = None
    radius: Length | None = meta(default=None, description="The outlet's zone radius the rise must clear.")


class LineIntent(Entry):
    """A line's routing intent: a pinned route, a rack and tier, or why it is not routed. Added
    in 0.2 (CaC: lines)."""

    line: str = meta(standard="DEXPI 2.0.1 LineNumber")
    segment: str | None = meta(default=None, description="The PipingNetworkSegment id.")
    route: Path3 | None = None
    rack: Id | None = meta(default=None, of=["layout_concept#racks[*]"])
    tier: Length | None = None
    via: list[str] = Field(default_factory=list)
    skip: str | None = meta(default=None, description="Why the line has no route of its own.")


class Routing(Document):
    """Pipe-routing rules and intent (``piping/routing.yaml``)."""

    schema_: Literal["pac/routing/0.2"] = Field(alias="schema")
    grid: Length | None = meta(default=None, description="PaC 0.1: grid_mm.")
    bend_penalty: Length | None = meta(default=None, description="PaC 0.1: bend_penalty_mm.")
    walkway_penalty: float | None = None
    drop_radius: Length | None = meta(default=None, description="PaC 0.1: drop_radius_mm.")
    floor_clearance: Length | None = meta(default=None, description="PaC 0.1: floor_clearance_mm.")
    vent_length: Length | None = meta(default=None, description="PaC 0.1: vent_length_mm.")
    stub_min: Length | None = None
    stub_max: Length | None = None
    stub_step: Length | None = None
    inflate: Length | None = meta(default=None, description="PaC 0.1: inflate_mm.")
    iterations: int | None = None
    search_time: quantity("time") | None = meta(default=None, description="PaC 0.1: search_seconds.")  # type: ignore[valid-type]
    face_lines: bool | None = None
    areas: list[RoutingArea] = Field(default_factory=list)
    planes: list[Plane] = Field(default_factory=list)
    walkways: list[Walkway] = Field(default_factory=list)
    tie_ins: list[TieIn] = meta(default_factory=list, standard="PaC (keyed by the P&ID's off-page connector id)")
    terminals_from: str | None = meta(default=None, description="A package's repository whose contract's terminals are the tie-ins.")
    supports: Supports | None = None
    corridors: list[Corridor] = meta(default_factory=list, standard="PaC (a rack's tiers by the layout's rack id)")
    corridor_links: list[Any] = Field(default_factory=list)
    corridor_settings: Any = meta(default=None, description="Accepted as written.")
    design_rules: list[Any] = Field(default_factory=list)
    scopes: list[Scope] = Field(default_factory=list)
    local_racks: list[LocalRack] = Field(default_factory=list)
    vents: list[Vent] = Field(default_factory=list)
    lines: list[LineIntent] = Field(default_factory=list)
    keep_out: Any = meta(default=None, mode="derived", description="The 3D model's routing obstacles, generated.")

    @model_validator(mode="after")
    def _ids(self) -> Routing:
        for name in ("areas", "planes", "walkways", "tie_ins"):
            _unique(name, getattr(self, name))
        for plane in self.planes:
            if _known(plane.z_min, plane.z_max) and to_m(plane.z_min) >= to_m(plane.z_max):
                raise ValueError(f"plane {plane.id}: z_min is not below z_max")
        return self


# ---------------------------------------------------------------------------------------------
# Rules across the plant's documents


def _of_schema(data: Any, name: str) -> bool:
    return isinstance(data, dict) and isinstance(data.get("schema"), str) and data["schema"].startswith(f"pac/{name}/")


def _finding(file: str, lines: dict[Path, int], path: Path, level: str, rule: str, message: str, hint: str, ids: tuple[str, ...] = ()) -> Finding:
    return Finding(file, line_of(path, lines), level, rule, message, hint, ids, path)  # type: ignore[arg-type]


def _layout_ids(data: dict[str, Any]) -> set[str]:
    out: set[str] = set()
    for section in ("blocks", "buildings", "structures", "rooms", "roads", "racks", "items", "zones", "access"):
        for entry in data.get(section) or []:
            if isinstance(entry, dict) and isinstance(entry.get("id"), str):
                out.add(entry["id"])
    return out


def cross_file_findings(loaded: dict[str, tuple[str, Any, dict[Path, int]]]) -> list[Finding]:
    """Findings that need more than one layout document, the tagging or the equipment list.

    ``loaded`` maps a plant's aliases to ``(file, data, lines)`` as ``plant.validate_plant``
    loads them. Rules: an item's tag follows the tagging (``pac.tag-invalid``); an item whose id
    is in the equipment list has its tag there (``pac.layout-equipment``); a requirement's or a
    routing's ids name something in the layout (``pac.id-unresolved``); and the layout's
    geometry (``plant_formats.clash``: clashes, clearances, keep-clear zones, separations).
    """
    from . import clash
    from .tagging import TagError, Tagging, match_tag

    by_kind: dict[str, list[tuple[str, Any, dict[Path, int]]]] = {}
    for file, data, lines in loaded.values():
        for kind in ("layout-concept", "layout-requirements", "routing", "tagging"):
            if _of_schema(data, kind):
                by_kind.setdefault(kind, []).append((file, data, lines))
    equipment: dict[str, str] = {}  # id -> tag, from the equipment list (pac/equipment-list, or a file without a header)
    for _, data, _ in loaded.values():
        if (_of_schema(data, "equipment-list") or (isinstance(data, dict) and "schema" not in data)) and isinstance(data.get("equipment"), list):
            equipment.update({e["id"]: e.get("TagName", e.get("tag")) for e in data["equipment"] if isinstance(e, dict) and isinstance(e.get("id"), str)})

    findings: list[Finding] = []
    tagging = None
    for _, data, _ in by_kind.get("tagging", [])[:1]:
        try:
            tagging = Tagging.model_validate(data)
        except ValueError:
            tagging = None
    layout_ids: set[str] = set()
    concepts: list[LayoutConcept] = []
    for file, data, lines in by_kind.get("layout-concept", []):
        layout_ids |= _layout_ids(data)
        for i, item in enumerate(data.get("items") or []):
            if not isinstance(item, dict):
                continue
            path: Path = ("items", i, "tag")
            if tagging and isinstance(item.get("tag"), str):
                try:
                    match_tag(item["tag"], tagging, "equipment")
                except TagError as exc:
                    findings.append(_finding(file, lines, path, "error", "pac.tag-invalid", str(exc), "follow the plant's tagging.yaml", (item.get("id", ""),)))
            if item.get("id") in equipment and equipment[item["id"]] != item.get("tag"):
                findings.append(_finding(file, lines, path, "error", "pac.layout-equipment",
                                         f"{item['id']}: tag {item.get('tag')!r}, the equipment list has {equipment[item['id']]!r}",
                                         "use the equipment list's id and tag", (item["id"],)))
        try:
            concept = LayoutConcept.model_validate(data)
        except ValueError:
            continue  # the file's own findings report it
        concepts.append(concept)
        findings += clash.layout_findings(concept, file, lines)

    for file, data, lines in by_kind.get("layout-requirements", []):
        for i, req in enumerate(data.get("requirements") or []):
            if not isinstance(req, dict):
                continue
            named = [*(req.get("items") or []), *(x for p in req.get("pairs") or [] for x in p), *(req.get("areas") or []), *(req.get("not_across") or [])]
            if req.get("from"):
                named.append(req["from"])
            unknown = [n for n in named if isinstance(n, str) and n not in layout_ids and n not in equipment]
            if unknown and concepts:
                findings.append(_finding(file, lines, ("requirements", i), "error", "pac.id-unresolved",
                                         f"{req.get('id')}: {', '.join(unknown)} not in the layout", "use the layout's ids", (req.get("id", ""),)))
        if concepts:
            try:
                requirements = LayoutRequirements.model_validate(data)
            except ValueError:
                continue
            for concept in concepts:
                findings += clash.requirement_findings(concept, requirements, file, lines)

    racks = {r["id"] for _, data, _ in by_kind.get("layout-concept", []) for r in data.get("racks") or [] if isinstance(r, dict)}
    for file, data, lines in by_kind.get("routing", []):
        if not concepts:
            continue
        for section in ("corridors", "tie_ins", "lines"):
            for i, entry in enumerate(data.get(section) or []):
                if isinstance(entry, dict) and isinstance(entry.get("rack"), str) and entry["rack"] not in racks:
                    findings.append(_finding(file, lines, (section, i, "rack"), "error", "pac.id-unresolved",
                                             f"{section}[{i}]: no rack {entry['rack']!r} in the layout", "use a rack id of layout-concept"))
    return findings


def iter_entries(concept: LayoutConcept) -> Iterator[tuple[str, int, Any]]:
    """Every list entry of the layout with an id: (section, index, entry)."""
    for section in ("blocks", "buildings", "structures", "rooms", "roads", "racks", "items", "zones", "access"):
        for i, entry in enumerate(getattr(concept, section)):
            yield section, i, entry


#: Cross-document checks the plant validator runs (``plant.plant_checks``).
PLANT_CHECKS = [cross_file_findings]

FORMATS = {
    "layout-concept": {"0.3": LayoutConcept},
    "layout-requirements": {"0.3": LayoutRequirements},
    "routing": {"0.2": Routing},
}
