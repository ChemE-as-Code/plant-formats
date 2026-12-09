"""``pac/hazardous-areas/0.3``: a plant's hazardous area classification (it reads 0.2).

After IEC 60079-10-1 (gas and vapour: sources of release, grade of release, ventilation, zones 0,
1, 2 and their extent) and IEC 60079-10-2 (combustible dust: zones 20, 21, 22); names only. The
same structure records areas that are hazardous without being explosive (an oxidant's enriched
or an asphyxiant's deficient atmosphere, a toxic release): their sources and extents, but no
zone. Sources of release refer to the plant by tag (the item and its nozzle), places and extents
are quantities, and a zone may refer to the layout (a bund, a room).

The structure is Plant as Code's ``hazardous-areas`` 0.1 (formats/hazardous-areas.overlay.yaml,
CC BY 4.0): classification_basis, substances, sources_of_release, zones, rooms, ex and ex_by_kind.
0.2 writes extents and positions as quantities instead of site millimetres (``Position``), names a
substance's ``kind`` (adding oxidant, asphyxiant and toxic) and renames the fields that had a unit
in their name (``layer_mm`` is ``layer``; the derived ``auto_ignition_c``, ``flash_point_c`` and
``lel_vol_pct`` are ``auto_ignition_temperature``, ``flash_point`` and ``lower_explosion_limit``).
0.3 spells a position as a vector quantity, ``{value: [x, y, z], unit: m}``, as the layout does
(ADR 0004); 0.2's ``{x, y, z, unit}`` is read with a warning.
"""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import Field, WrapSerializer, WrapValidator, model_validator

from . import units
from .core import Id, LegacyPoint, Point3, Ref, Status, Strict, meta, quantity
from .documents import Document
from .safety import Tag, known, unique

_IEC60079_10_1 = "IEC 60079-10-1 concepts"


class LegacyPosition(Strict):
    """0.2's spelling of a point, ``{x: 190, y: 114, z: 8, unit: m}``: still read, with a
    ``pac.value-legacy`` warning (ADR 0004)."""

    x: float
    y: float
    z: float
    unit: str = Field(description="A UCUM length unit.")


def _dump_position(value: Any, handler: Any) -> Any:
    """A point read in 0.2's spelling is written in it: a 0.2 file survives a load and a dump."""
    return value.model_dump(by_alias=True) if isinstance(value, LegacyPoint) else handler(value)


def _position(value: Any, handler: Any) -> Any:
    if isinstance(value, dict) and "value" not in value and {"x", "y", "z"} & set(value):
        old = LegacyPosition.model_validate(value)  # its errors: "z" is required, an unknown key
        try:
            units.check(old.unit, "length")
        except units.UnitError as exc:
            raise ValueError(str(exc)) from None
        # x-<tool> keys stay on the point, as they did on 0.2's Position.
        return LegacyPoint.model_validate({"value": [old.x, old.y, old.z], "unit": old.unit, **old.extensions})
    return handler(value)


#: A point in the plant frame (x east, y north, z up): ``{value: [190, 114, 8], unit: m}``, a vector
#: quantity as in the layout (ADR 0004). 0.2's ``{x, y, z, unit}`` is still read. Until 0.3 this
#: was a class with fields ``x``, ``y``, ``z``, ``unit``; a point now has ``x``, ``y``, ``z`` as
#: properties and ``value`` and ``unit`` as fields.
Position = Annotated[
    Point3,
    WrapValidator(_position, json_schema_input_type=Point3 | LegacyPosition),
    WrapSerializer(_dump_position),
]


_POSITION = "A point [x, y, z] in the plant frame, {value: [x, y, z], unit}; a 0.2 file writes {x, y, z, unit}."

_SHAPE_FIELDS: dict[str, tuple[set[str], set[str]]] = {
    # required, allowed
    "sphere": ({"radius"}, {"radius", "centre"}),
    "hemisphere": ({"radius"}, {"radius", "centre"}),
    "cylinder": ({"radius"}, {"radius", "centre", "height", "above", "below", "to_floor"}),
    "box": ({"min", "max"}, {"min", "max"}),
    "margin": ({"distance"}, {"distance"}),
    "inside": (set(), set()),
    "room": (set(), set()),
}


class Extent(Strict):
    """The volume a source classifies. ``centre`` defaults to the source's point (or its item);
    ``inside``: the inside of the item; ``room``: the whole room; ``margin``: a distance round the
    item."""

    shape: Literal["sphere", "hemisphere", "cylinder", "box", "margin", "inside", "room"]
    radius: quantity("length") | None = None  # type: ignore[valid-type]
    height: quantity("length") | None = None  # type: ignore[valid-type]
    above: quantity("length") | None = None  # type: ignore[valid-type]
    below: quantity("length") | None = None  # type: ignore[valid-type]
    to_floor: bool | None = None
    distance: quantity("length") | None = None  # type: ignore[valid-type]
    centre: Position | None = meta(default=None, description=_POSITION)
    min: Position | None = meta(default=None, description=_POSITION)
    max: Position | None = meta(default=None, description=_POSITION)
    basis: str | None = meta(default=None, description="Where the extent comes from: a calculation, a table, a code's figure.")

    @model_validator(mode="after")
    def _fields(self) -> Extent:
        required, allowed = _SHAPE_FIELDS[self.shape]
        given = {k for k in ("radius", "height", "above", "below", "to_floor", "distance", "centre", "min", "max") if getattr(self, k) is not None}
        if missing := required - given:
            raise ValueError(f"a {self.shape} needs {', '.join(sorted(missing))}")
        if extra := given - allowed:
            raise ValueError(f"a {self.shape} takes no {', '.join(sorted(extra))}")
        if self.shape == "cylinder" and "height" in given and given & {"above", "below"}:
            raise ValueError("a cylinder has a height, or a reach above and below, not both")
        return self


class ClassificationBasis(Strict):
    method: str
    standards: list[str] = Field(default_factory=list)
    notes: str | None = None


SubstanceKind = Literal["flammable_gas", "flammable_liquid", "combustible_dust", "oxidant", "asphyxiant", "toxic"]
_GAS = {"flammable_gas", "flammable_liquid"}


class Substance(Strict):
    id: Id
    component: str = meta(description="The process model's component id (its data: the simulation basis's).")
    kind: SubstanceKind | None = meta(default=None, description="Only where it is not the component's (oxidant, asphyxiant, toxic added in 0.2).")
    temperature_class: Literal["T1", "T2", "T3", "T4", "T5", "T6"] | None = meta(default=None, standard="IEC 60079-0")
    vapour_density: quantity("dimensionless") | None = meta(default=None, description="Relative to air, where the component has no molar mass.")  # type: ignore[valid-type]
    layer: quantity("length") | None = meta(default=None, description="A dust layer's thickness (0.1's layer_mm).")  # type: ignore[valid-type]
    name: str | None = meta(mode="derived", description="The process model's label.")
    gas_group: str | None = meta(mode="derived", standard="IEC 60079-20-1", description="The component's.")
    auto_ignition_temperature: quantity("temperature") | None = meta(mode="derived", description="The component's (0.1's auto_ignition_c).")  # type: ignore[valid-type]
    flash_point: quantity("temperature") | None = meta(mode="derived", description="The component's (0.1's flash_point_c).")  # type: ignore[valid-type]
    lower_explosion_limit: quantity("dimensionless") | None = meta(mode="derived", description="The component's (0.1's lel_vol_pct).")  # type: ignore[valid-type]
    dust_group: str | None = meta(mode="derived", standard="IEC 60079-10-2")
    note: str | None = None


class Ventilation(Strict):
    type: str = meta(standard=_IEC60079_10_1, description="outdoor, indoor-natural, indoor-artificial, ...")
    degree: Literal["high", "medium", "low"] | None = meta(default=None, standard=_IEC60079_10_1, description="Degree of dilution.")
    availability: Literal["good", "fair", "poor"] | None = meta(default=None, standard=_IEC60079_10_1)


Zone = Literal[0, 1, 2, 20, 21, 22]

#: A source's typical extent, after Plant as Code's types (psv_outlet added in 0.2).
SourceType = Literal[
    "pump_seal", "compressor_seal", "flange", "vent", "psv_outlet", "tank_vent", "loading_arm", "sample_point",
    "interior", "dust_interior", "dust_filter", "dust_transfer", "dust_leak", "other",
]


def _zone_fits(zone: int, kind: str | None, where: str) -> None:
    if kind is None:
        return
    if zone in (0, 1, 2) and kind not in _GAS:
        raise ValueError(f"{where}: zone {zone} is for a flammable gas or vapour, not for a substance of kind {kind}")
    if zone in (20, 21, 22) and kind != "combustible_dust":
        raise ValueError(f"{where}: zone {zone} is for a combustible dust, not for a substance of kind {kind}")


class SourceOfRelease(Strict):
    id: Id
    substance: Id = meta(of=["hazardous_areas#substances[*]"])
    grade_of_release: Literal["continuous", "primary", "secondary"] = meta(standard=_IEC60079_10_1)
    item: Tag | None = meta(default=None, description="The equipment or line tag the release comes from.")
    nozzle: str | None = meta(default=None, description="A nozzle of the item.")
    point: Position | None = meta(default=None, description=f"Where, where the item does not say. {_POSITION}")
    room: str | None = meta(default=None, description="The building's room id.")
    type: SourceType | None = None
    ventilation: Ventilation | None = meta(default=None, standard=_IEC60079_10_1)
    zone: Zone | None = meta(default=None, standard=_IEC60079_10_1, description="None for a source that is not explosive (oxidant, asphyxiant, toxic).")
    extent: list[Extent] = meta(default_factory=list, standard=_IEC60079_10_1)
    status: Status | None = None
    note: str | None = None

    @model_validator(mode="after")
    def _where(self) -> SourceOfRelease:
        if self.item is None and self.point is None and self.room is None:
            raise ValueError("a source of release names its item, point or room")
        return self


class ZoneArea(Strict):
    id: Id
    zone: Zone = meta(standard=_IEC60079_10_1)
    substance: Id = meta(of=["hazardous_areas#substances[*]"])
    bund: Ref | None = meta(default=None, mode="ref", description="The layout's bund, building#structures.bunds[<id>].")
    box: Extent | None = meta(default=None, description="A volume that is not a bund (shape box).")
    sources: list[Id] = meta(default_factory=list, of=["hazardous_areas#sources_of_release[*]"])
    note: str | None = None

    @model_validator(mode="after")
    def _volume(self) -> ZoneArea:
        if self.bund is None and self.box is None and not self.sources:
            raise ValueError("a zone names its bund, box or sources")
        if self.box is not None and self.box.shape != "box":
            raise ValueError("box: a zone's box has shape box")
        return self


class Room(Strict):
    id: Id
    room: str = meta(description="The building's room (IfcSpace) id.")
    zone: Zone | None = None
    substance: Id | None = meta(default=None, of=["hazardous_areas#substances[*]"])
    pressurised: bool | None = None
    electrical: bool | None = None
    note: str | None = None


class ExMarking(Strict):
    """A marking (IEC 60079-0) for what has no datasheet: a board, or a device by tag."""

    id: Id
    item: Tag | None = None
    designation: str | None = None
    ex: str = meta(standard="IEC 60079-0 marking", description="As on the nameplate, e.g. Ex db IIB T4 Gb.")


class HazardousAreas(Document):
    """A plant's area classification (``hazardous-areas.yaml``)."""

    schema_: Literal["pac/hazardous-areas/0.3", "pac/hazardous-areas/0.2"] = Field(alias="schema")
    classification_basis: ClassificationBasis | None = meta(default=None, standard="IEC 60079-10-1 / -10-2; NEC 505/506; ATEX 1999/92/EC")
    substances: list[Substance] = meta(default_factory=list, standard=_IEC60079_10_1)
    sources_of_release: list[SourceOfRelease] = meta(default_factory=list, standard=_IEC60079_10_1)
    zones: list[ZoneArea] = meta(default_factory=list, standard="IEC 60079-10-1 zones 0/1/2; IEC 60079-10-2 zones 20/21/22")
    rooms: list[Room] = meta(default_factory=list)
    ex: list[ExMarking] = meta(default_factory=list, standard="IEC 60079-0")
    ex_by_kind: dict[str, str] = meta(default_factory=dict, description="A marking per field device kind of the I/O list.")

    @model_validator(mode="after")
    def _links(self) -> HazardousAreas:
        kinds = {s.id: s.kind for s in self.substances}
        unique(self.substances, "id", "substances")
        sources = unique(self.sources_of_release, "id", "sources_of_release")
        unique(self.zones, "id", "zones")
        unique(self.rooms, "id", "rooms")
        unique(self.ex, "id", "ex")
        for s in self.sources_of_release:
            where = f"sources_of_release[{s.id}]"
            known([s.substance], set(kinds), "substance", where)
            if s.zone is not None:
                _zone_fits(s.zone, kinds[s.substance], where)
            elif kinds[s.substance] in (*_GAS, "combustible_dust"):
                raise ValueError(f"{where}: a {kinds[s.substance]} source gives a zone")
        for z in self.zones:
            known([z.substance], set(kinds), "substance", f"zones[{z.id}]")
            known(z.sources, sources, "source of release", f"zones[{z.id}]")
            _zone_fits(z.zone, kinds[z.substance], f"zones[{z.id}]")
        for r in self.rooms:
            known([r.substance] if r.substance else [], set(kinds), "substance", f"rooms[{r.id}]")
        return self


FORMATS = {"hazardous-areas": {"0.2": HazardousAreas, "0.3": HazardousAreas}}
