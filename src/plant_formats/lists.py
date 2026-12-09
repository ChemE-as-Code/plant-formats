"""Equipment, line, instrument and special item lists (``pac/equipment-list/0.2``,
``pac/line-list/0.2``, ``pac/instrument-list/0.1``, ``pac/special-item-list/0.1``), and the checks
across a plant's lists, datasheets and pipe classes. The 0.2 lists read 0.1 files; 0.2 adds an
equipment item's ``dimensions``, a line's ``segments``, line ends that name a special item or a
described boundary, and ``pid`` naming several P&IDs (ADR 0003).

In the target state these lists are views of the DEXPI P&ID: every tag, class, line number,
connection and design condition is written once, in the P&ID, and a list is generated from it
(Gate D: no derived field written in a source file). Until a plant's P&ID is DEXPI YAML, its lists
are where those facts are written. The formats model both states honestly:

- Fields the P&ID owns carry DEXPI 2.0.1's attribute names (``TagName``, ``type``,
  ``UpperLimitDesignPressure``, ``LineNumber``, ``FluidCode``, ``PipingClassCode``); the DEXPI YAML
  writes them in camelCase, so deriving them is a copy with that change of spelling. They are
  ``value_or_ref``: a value while the list is their source, a ``{ref}`` into the P&ID once it is.
- A list names its P&ID with ``pid: <alias>`` (or a list of aliases, one per sheet). From then on
  the P&ID owns those fields, and a value written in one is an error; only the list's own fields
  (``note``, an instrument's set points, an item's dimensions) stay values. A list without ``pid``
  is the source of its P&ID fields. A list item's ``id`` is the list's own; a ``{ref}`` names the
  P&ID's object by the id the P&ID gives it.

The cross-file checks (tags against the plant's ``tagging.yaml``, ids a list or datasheet names,
pipe classes and insulation a line names, the dimension of a referenced quantity) are in
``plant_findings``, which the plant validator runs (``PLANT_CHECKS``).
"""

from __future__ import annotations

import types
from collections.abc import Iterator, Mapping
from typing import Annotated, Any, ClassVar, Literal, Union, get_args, get_origin

from pydantic import (
    BaseModel,
    Discriminator,
    Field,
    StringConstraints,
    Tag,
    ValidationError,
    field_validator,
    model_validator,
)

from . import units
from .core import (
    Id,
    Provenance,
    Quantity,
    Ref,
    Status,
    Strict,
    _Dimension,
    meta,
    quantity,
    unit_of,
)
from .datasheets import Datasheet, SupportType, value_or_ref
from .documents import Document, UnknownFormat, model_for
from .findings import Finding
from .pipe_classes import PipeClasses
from .refs import RefError, resolve
from .tagging import DEXPI_CLASS, TagError, Tagging, TagKind, match_tag
from .units import UnitError, check, legacy_replacement
from .yamlio import Path, line_of

_DEXPI = "DEXPI 2.0.1"
_CFIHOS = "CFIHOS 2.0 property name"
_FROM_PID = " The P&ID owns it: a value while the list is its source, a {ref} into the P&ID once the list names it (pid)."
ALIAS = r"^[a-z][a-z0-9_-]*$"

#: Where a line may start or end besides an equipment item, another line or a special item.
BOUNDARIES = ("battery_limit", "atmosphere", "drain", "road_tanker", "utility_header")
Boundary = Literal["battery_limit", "atmosphere", "drain", "road_tanker", "utility_header"]

DexpiClass = Annotated[str, StringConstraints(pattern=DEXPI_CLASS)]
#: A document alias of the plant manifest, as a list's ``pid`` names one.
Alias = Annotated[str, StringConstraints(pattern=ALIAS)]


def _one_or_several(value: Any) -> str:
    return "several" if isinstance(value, list) else "one"


#: ``pid``: one alias, or a list of them (one per sheet), told apart by their shape so that an
#: error names the one that was meant.
Pids = Annotated[
    Union[  # noqa: UP007
        Annotated[Alias, Tag("one")],
        Annotated[list[Alias], Field(min_length=1, json_schema_extra={"uniqueItems": True}), Tag("several")],
    ],
    Discriminator(_one_or_several),
]


def pid_field(standard: str, description: str = "", **kwargs: Any) -> Any:
    """A field the P&ID owns: ``value_or_ref`` and marked so in the schema."""
    kwargs.setdefault("default", None)
    return meta(standard=standard, mode="value_or_ref", description=(description + _FROM_PID).strip(), **kwargs)


class Item(Strict):
    """An entry of a list. ``PID_FIELDS`` names the fields the P&ID owns; ``TAG`` the tag field."""

    PID_FIELDS: ClassVar[tuple[str, ...]] = ()
    TAG: ClassVar[str] = ""
    KIND: ClassVar[TagKind]

    id: Id = meta(description="Stable across tag changes; the list's own. A {ref} names the P&ID's object by the P&ID's id.")
    note: str | None = None


class Dimensions(Strict):
    """An item's screening dimensions, for layout, estimates and lifting (added in 0.2). A datasheet
    holds the engineered values; where both give one, they must agree (``pac.value-conflict``).
    The names are the datasheet's CFIHOS 2.0 property names where CFIHOS has one."""

    provenance: Provenance | None = None
    status: Status | None = None
    source: str | None = meta(default=None, description="Where the dimensions come from, e.g. the sizing rule or tool.")
    outside_diameter: quantity("length") | None = meta(default=None, alias="outside diameter", standard=_CFIHOS)  # type: ignore[valid-type]
    height: quantity("length") | None = meta(default=None, standard=_CFIHOS, description="The overall height (envelope).")  # type: ignore[valid-type]
    length: quantity("length") | None = meta(default=None, standard=_CFIHOS, description="The overall length (envelope); a column or vessel's tangent length is the datasheet's 'length tan tan'.")  # type: ignore[valid-type]
    width: quantity("length") | None = meta(default=None, standard=_CFIHOS, description="The overall width (envelope).")  # type: ignore[valid-type]
    dry_weight: quantity("mass") | None = meta(default=None, alias="dry weight", standard=_CFIHOS)  # type: ignore[valid-type]
    lift_weight: quantity("mass") | None = meta(default=None, alias="lift weight", standard="pac", description="The heaviest single lift at erection.")  # type: ignore[valid-type]
    head_type: str | None = meta(default=None, alias="head type", standard="pac", description="e.g. ellipsoidal_2_1, torispherical, hemispherical, flat, cone_roof (as the datasheet's heads).")
    support_type: SupportType | None = meta(default=None, alias="support type", standard="pac", description="As the datasheet's support type.")
    orientation: Literal["vertical", "horizontal"] | None = meta(default=None, standard=_CFIHOS)


class Equipment(Item):
    PID_FIELDS = ("TagName", "dexpi_class", "EquipmentDescription", "sheet", "UpperLimitDesignPressure", "LowerLimitDesignPressure",
                  "UpperLimitDesignTemperature", "LowerLimitDesignTemperature", "MaterialOfConstructionCode")
    TAG = "TagName"
    KIND = "equipment"

    TagName: value_or_ref(str) | None = pid_field(f"{_DEXPI} TagName", "Checked against tagging.yaml.")  # type: ignore[valid-type]
    dexpi_class: value_or_ref(DexpiClass) | None = pid_field(f"{_DEXPI} class", "One of the classes the tag's code stands for.", alias="type")  # type: ignore[valid-type]
    EquipmentDescription: value_or_ref(str) | None = pid_field(_DEXPI)  # type: ignore[valid-type]
    sheet: value_or_ref(str) | None = pid_field("pac", "The P&ID sheet the item is on.")  # type: ignore[valid-type]
    UpperLimitDesignPressure: value_or_ref(quantity("pressure")) | None = pid_field(f"{_DEXPI} (Chamber)")  # type: ignore[valid-type]
    LowerLimitDesignPressure: value_or_ref(quantity("pressure")) | None = pid_field(f"{_DEXPI} (Chamber)")  # type: ignore[valid-type]
    UpperLimitDesignTemperature: value_or_ref(quantity("temperature")) | None = pid_field(f"{_DEXPI} (Chamber)")  # type: ignore[valid-type]
    LowerLimitDesignTemperature: value_or_ref(quantity("temperature")) | None = pid_field(f"{_DEXPI} (Chamber)")  # type: ignore[valid-type]
    MaterialOfConstructionCode: value_or_ref(str) | None = pid_field(f"{_DEXPI} (Chamber)")  # type: ignore[valid-type]
    dimensions: Dimensions | None = meta(default=None, description="Screening dimensions (added in 0.2); the list's own, not the P&ID's.")


class Segment(Strict):
    """A part of a line with its own segment number or size (DEXPI 2.0.1 PipingNetworkSegment, added
    in 0.2)."""

    PID_FIELDS: ClassVar[tuple[str, ...]] = ("SegmentNumber", "NominalDiameterRepresentation")

    SegmentNumber: value_or_ref(str) | None = pid_field(f"{_DEXPI} PipingNetworkSegment.SegmentNumber")  # type: ignore[valid-type]
    NominalDiameterRepresentation: value_or_ref(str) | None = pid_field(_DEXPI, "e.g. DN80.")  # type: ignore[valid-type]
    note: str | None = None


class BoundaryEnd(Strict):
    """A line end at a boundary, described: ``{boundary: utility_header, description: CW supply}``
    (added in 0.2). A bare boundary name is also an end."""

    boundary: Boundary
    description: str | None = None


def _end_kind(value: Any) -> str:
    return "described" if isinstance(value, (dict, BoundaryEnd)) else "id"


#: A line end: an id or a bare boundary name, or a described boundary, told apart by their shape
#: so that an error names the one that was meant.
End = Annotated[Union[Annotated[Id, Tag("id")], Annotated[BoundaryEnd, Tag("described")]], Discriminator(_end_kind)]  # noqa: UP007

_ENDS = ["equipment_list#equipment[*]", "line_list#lines[*]", "special_item_list#special_items[*]"]
_END = "An equipment, line or special item id; a boundary (battery_limit, atmosphere, drain, road_tanker, utility_header); or {boundary, description}."


class Line(Item):
    PID_FIELDS = ("LineNumber", "FluidCode", "NominalDiameterRepresentation", "PipingClassCode", "InsulationType", "HeatTracingType",
                  "from_", "to", "sheet", "UpperLimitDesignPressure", "UpperLimitDesignTemperature", "LowerLimitDesignTemperature")
    TAG = "LineNumber"
    KIND = "line"

    LineNumber: value_or_ref(str) | None = pid_field(f"{_DEXPI} PipingNetworkSystem.LineNumber", "Checked against tagging.yaml.")  # type: ignore[valid-type]
    FluidCode: value_or_ref(str) | None = pid_field(f"{_DEXPI} FluidCode", "One of tagging.yaml's fluid_codes, the one the line number names.")  # type: ignore[valid-type]
    NominalDiameterRepresentation: value_or_ref(str) | None = pid_field(_DEXPI, "e.g. DN150.")  # type: ignore[valid-type]
    PipingClassCode: value_or_ref(str) | None = pid_field(_DEXPI, "A class of the plant's pipe classes.")  # type: ignore[valid-type]
    InsulationType: value_or_ref(str) | None = pid_field(_DEXPI, "A type of the plant's pipe classes; none: bare.")  # type: ignore[valid-type]
    HeatTracingType: value_or_ref(str) | None = pid_field(_DEXPI)  # type: ignore[valid-type]
    from_: value_or_ref(End) | None = pid_field("pac (DEXPI connectivity)", _END, alias="from", of=_ENDS)  # type: ignore[valid-type]
    to: value_or_ref(End) | None = pid_field("pac (DEXPI connectivity)", "As from.", of=_ENDS)  # type: ignore[valid-type]
    sheet: value_or_ref(str) | None = pid_field("pac", "The P&ID sheet the line starts on.")  # type: ignore[valid-type]
    UpperLimitDesignPressure: value_or_ref(quantity("pressure")) | None = pid_field(_DEXPI)  # type: ignore[valid-type]
    UpperLimitDesignTemperature: value_or_ref(quantity("temperature")) | None = pid_field(_DEXPI)  # type: ignore[valid-type]
    LowerLimitDesignTemperature: value_or_ref(quantity("temperature")) | None = pid_field(_DEXPI)  # type: ignore[valid-type]
    service: str | None = meta(default=None, description="What the line carries, in words.")
    segments: list[Segment] = meta(default_factory=list, standard=f"{_DEXPI} PipingNetworkSegment", description="Segments that differ from the line (added in 0.2).")


class Instrument(Item):
    PID_FIELDS = ("tag", "sheet", "SensingLocation")
    TAG = "tag"
    KIND = "instrument"

    tag: value_or_ref(str) | None = pid_field(  # type: ignore[valid-type]
        "ISA-5.1; DEXPI 2.0.1 ProcessInstrumentationFunctionCategory + ProcessInstrumentationFunctions + ProcessInstrumentationFunctionNumber",
        "Checked against tagging.yaml.",
    )
    service: str | None = meta(default=None, description="What it measures or does, in words.")
    sheet: value_or_ref(str) | None = pid_field("pac", "The P&ID sheet it is on.")  # type: ignore[valid-type]
    SensingLocation: value_or_ref(Id) | None = pid_field(  # type: ignore[valid-type]
        f"{_DEXPI} ProcessSignalGeneratingFunction.SensingLocation", "Here the equipment or line it measures on.",
        of=["equipment_list#equipment[*]", "line_list#lines[*]"],
    )
    set_point: value_or_ref(Quantity) | None = meta(default=None, alias="set point", standard=_CFIHOS, mode="value_or_ref")  # type: ignore[valid-type]
    set_point_high: value_or_ref(Quantity) | None = meta(default=None, alias="set point high", standard=_CFIHOS, mode="value_or_ref")  # type: ignore[valid-type]
    set_point_low: value_or_ref(Quantity) | None = meta(default=None, alias="set point low", standard=_CFIHOS, mode="value_or_ref")  # type: ignore[valid-type]
    signal_type: str | None = meta(default=None, alias="signal type", standard=_CFIHOS, description="e.g. 4-20 mA HART, Foundation Fieldbus, discrete")


class SpecialItem(Item):
    """A piping special item a line carries that is no equipment: a relief valve, a silencer, a
    strainer (``pac/special-item-list/0.1``)."""

    PID_FIELDS = ("TagName", "dexpi_class", "line", "sheet")
    TAG = "TagName"
    #: Unused: tagging.yaml (pac/tagging/0.1) has no kind for special items, so their tags are
    #: checked for duplicates only; ``_check_tags`` skips the convention for them.
    KIND = "instrument"

    TagName: value_or_ref(str) | None = pid_field(f"{_DEXPI} TagName")  # type: ignore[valid-type]
    dexpi_class: value_or_ref(DexpiClass) | None = pid_field(f"{_DEXPI} class", "e.g. SpringLoadedGlobeSafetyValve, Silencer.", alias="type")  # type: ignore[valid-type]
    line: value_or_ref(Id) | None = pid_field("pac (DEXPI connectivity)", "The id of the line it sits in.", of=["line_list#lines[*]"])  # type: ignore[valid-type]
    sheet: value_or_ref(str) | None = pid_field("pac", "The P&ID sheet it is on.")  # type: ignore[valid-type]
    set_pressure: value_or_ref(quantity("pressure")) | None = meta(default=None, alias="set pressure", standard=_CFIHOS, mode="value_or_ref")  # type: ignore[valid-type]


class PlantList(Document):
    """Base of the lists: the P&ID they come from, unique ids and tags, Gate D."""

    ITEMS: ClassVar[str] = ""

    pid: Pids | None = meta(
        default=None,
        description="The alias of the plant's DEXPI P&ID, or a list of them, one per sheet. "
        "Set: the P&ID owns the list's P&ID fields, which are then written only as {ref}.",
    )
    description: str | None = None

    @field_validator("pid")
    @classmethod
    def _each_alias_once(cls, value: str | list[str] | None) -> str | list[str] | None:
        if isinstance(value, list) and len(set(value)) != len(value):
            raise ValueError(f"pid names {', '.join(sorted({a for a in value if value.count(a) > 1}))} twice")
        return value

    def pids(self) -> list[str]:
        """The aliases of the P&IDs the list names."""
        return [self.pid] if isinstance(self.pid, str) else list(self.pid or [])

    def items(self) -> list[Item]:
        return getattr(self, self.ITEMS)

    @model_validator(mode="after")
    def _list_rules(self) -> PlantList:
        ids: set[str] = set()
        tags: set[str] = set()
        for item in self.items():
            if item.id in ids:
                raise ValueError(f"{self.ITEMS}: id {item.id!r} appears twice")
            ids.add(item.id)
            tag = getattr(item, item.TAG)
            if isinstance(tag, str):
                if tag in tags:
                    raise ValueError(f"{self.ITEMS}: {item.TAG} {tag!r} appears twice")
                tags.add(tag)
            if self.pid:
                owned = [(item, "", name) for name in item.PID_FIELDS]
                owned += [(segment, f".segments[{j}]", name) for j, segment in enumerate(getattr(item, "segments", [])) for name in segment.PID_FIELDS]
                for owner, where, name in owned:
                    value = getattr(owner, name)
                    if value is not None and not isinstance(value, Ref):
                        alias = type(owner).model_fields[name].alias or name
                        raise ValueError(
                            f"{self.ITEMS}[{item.id}]{where}.{alias} is written as a value, but the P&ID ({', '.join(self.pids())}) owns it: "
                            "refer to it with {ref}, or leave it out"
                        )
        return self


class EquipmentList(PlantList):
    """A plant's equipment list (``equipment-list.yaml``); 0.2 reads 0.1 files."""

    ITEMS = "equipment"
    schema_: Literal["pac/equipment-list/0.2", "pac/equipment-list/0.1"] = Field(alias="schema")
    equipment: list[Equipment] = meta(default_factory=list, standard="DEXPI 2.0.1 Equipment")


class LineList(PlantList):
    """A plant's line list (``line-list.yaml``); 0.2 reads 0.1 files."""

    ITEMS = "lines"
    schema_: Literal["pac/line-list/0.2", "pac/line-list/0.1"] = Field(alias="schema")
    lines: list[Line] = meta(default_factory=list, standard="DEXPI 2.0.1 PipingNetworkSystem")


class InstrumentList(PlantList):
    """A plant's instrument list (``instrument-list.yaml``). 0.1 gains only the extension keys: its
    ``pid`` names one P&ID, as it did."""

    ITEMS = "instruments"
    schema_: Literal["pac/instrument-list/0.1"] = Field(alias="schema")
    pid: Alias | None = meta(  # type: ignore[assignment]
        default=None,
        description="The alias of the plant's DEXPI P&ID. Set: the P&ID owns the list's P&ID fields, which are then written only as {ref}.",
    )
    instruments: list[Instrument] = meta(default_factory=list, standard="DEXPI 2.0.1 ProcessInstrumentationFunction")


class SpecialItemList(PlantList):
    """A plant's piping special items (``special-item-list.yaml``)."""

    ITEMS = "special_items"
    schema_: Literal["pac/special-item-list/0.1"] = Field(alias="schema")
    special_items: list[SpecialItem] = meta(default_factory=list, standard="DEXPI 2.0.1 PipingComponent")


FORMATS = {
    "equipment-list": {"0.1": EquipmentList, "0.2": EquipmentList},
    "line-list": {"0.1": LineList, "0.2": LineList},
    "instrument-list": {"0.1": InstrumentList},
    "special-item-list": {"0.1": SpecialItemList},
}


# ---- checks across the plant -----------------------------------------------------------------

Loaded = Mapping[str, tuple[str, Any, dict[Path, int]]]  # alias -> (file, data, lines)


def _dimension_of(annotation: Any) -> str | None:
    """The dimension ``quantity()`` put anywhere in a field's annotation, if any."""
    origin = get_origin(annotation)
    if origin is Annotated:
        base, *extras = get_args(annotation)
        for extra in extras:
            if isinstance(extra, _Dimension):
                return extra.name
        return _dimension_of(base)
    if origin in (Union, types.UnionType) or (origin is not None and isinstance(origin, type)):
        for arg in get_args(annotation):
            if found := _dimension_of(arg):
                return found
    return None


def _refs_with_dimension(node: Any, dimension: str | None, path: Path) -> Iterator[tuple[Path, str, str]]:
    """Every ``Ref`` in a validated model whose field declares a dimension."""
    if isinstance(node, Ref):
        if dimension:
            yield path, node.ref, dimension
    elif isinstance(node, BaseModel):
        for name in node.model_fields_set:
            info = type(node).model_fields.get(name)
            if info is None:
                continue
            dim = next((m.name for m in info.metadata if isinstance(m, _Dimension)), None) or _dimension_of(info.annotation)
            yield from _refs_with_dimension(getattr(node, name), dim, (*path, info.alias or name))
    elif isinstance(node, list):
        for i, value in enumerate(node):
            yield from _refs_with_dimension(value, dimension, (*path, i))
    elif isinstance(node, dict):
        for key, value in node.items():
            yield from _refs_with_dimension(value, dimension, (*path, key))


class _Plant:
    """The parsed shared documents of a plant, and the findings about them."""

    def __init__(self, loaded: Loaded) -> None:
        self.loaded = loaded
        self.data = {alias: data for alias, (_, data, _) in loaded.items()}
        self.models: dict[str, BaseModel] = {}
        for alias, (_, data, _) in loaded.items():
            if not (isinstance(data, dict) and isinstance(data.get("schema"), str) and data["schema"].startswith("pac/")):
                continue
            try:
                self.models[alias] = model_for(data["schema"]).model_validate(data)
            except (UnknownFormat, ValidationError):
                continue  # reported by the file's own validation
        self.findings: list[Finding] = []

    def of(self, kind: type[Document]) -> list[tuple[str, Any]]:
        return [(alias, model) for alias, model in self.models.items() if isinstance(model, kind)]

    def add(self, alias: str, path: Path, rule: str, message: str, hint: str, ids: tuple[str, ...] = (), level: str = "error") -> None:
        file, _, lines = self.loaded[alias]
        where = ".".join(map(str, path))
        self.findings.append(Finding(file, line_of(path, lines), level, rule, f"{where}: {message}", hint, ids, path))  # type: ignore[arg-type]


def _item_path(plant_list: PlantList, index: int, item: Item, name: str) -> Path:
    return (plant_list.ITEMS, index, type(item).model_fields[name].alias or name)


def _check_tags(plant: _Plant, tagging: Tagging | None) -> None:
    """Tags against the plant's convention; each tag in one place only."""
    seen: dict[str, tuple[str, int]] = {}
    for alias, plant_list in plant.of(PlantList):
        file, _, lines = plant.loaded[alias]
        for i, item in enumerate(plant_list.items()):
            tag = getattr(item, item.TAG)
            if not isinstance(tag, str):
                continue
            path = _item_path(plant_list, i, item, item.TAG)
            if tag in seen and seen[tag][0] != file:
                plant.add(alias, path, "pac.tag-duplicate", f"{tag} is also listed in {seen[tag][0]}:{seen[tag][1]}",
                          "keep each tag in one file; the others refer to it by id", (item.id,))
            seen.setdefault(tag, (file, line_of(path, lines)))
            if tagging is None or isinstance(item, SpecialItem):
                continue  # tagging.yaml has no kind for special items yet
            try:
                groups = match_tag(tag, tagging, item.KIND)
            except TagError as exc:
                plant.add(alias, path, "pac.tag-invalid", str(exc), "follow the plant's tagging.yaml, or extend it", (item.id,))
                continue
            if isinstance(item, Equipment) and isinstance(item.dexpi_class, str) and tagging.equipment_codes:
                classes = tagging.equipment_codes.get(groups.get("code", ""), [])
                if item.dexpi_class not in classes:
                    plant.add(alias, _item_path(plant_list, i, item, "dexpi_class"), "pac.tag-class",
                              f"{item.dexpi_class} is not a class code {groups.get('code')} stands for ({', '.join(classes)})",
                              "fix the class or the tag, or add the class to equipment_codes", (item.id,))
            if isinstance(item, Line) and isinstance(item.FluidCode, str):
                fluid_path = _item_path(plant_list, i, item, "FluidCode")
                if tagging.fluid_codes is not None and item.FluidCode not in tagging.fluid_codes:
                    plant.add(alias, fluid_path, "pac.fluid-code", f"{item.FluidCode} is not in tagging.yaml's fluid_codes",
                              "use a declared fluid code, or declare it", (item.id,))
                elif "fluid" in groups and groups["fluid"] != item.FluidCode:
                    plant.add(alias, fluid_path, "pac.fluid-code", f"{item.FluidCode} differs from the fluid code {groups['fluid']} in {tag}",
                              "make the line number and FluidCode agree", (item.id,))


def _check_ids(plant: _Plant, tagging: Tagging | None) -> None:
    """Ids a list, datasheet or pipe class names exist where the format says."""

    def ids(kind: type[PlantList]) -> dict[str, str]:
        found: dict[str, str] = {}
        for alias, plant_list in plant.of(kind):
            for i, item in enumerate(plant_list.items()):
                if item.id in found:
                    plant.add(alias, (plant_list.ITEMS, i, "id"), "pac.id-duplicate", f"{item.id} is also in {found[item.id]}",
                              "list each item in one list", (item.id,))
                found.setdefault(item.id, plant.loaded[alias][0])
        return found

    equipment, lines, instruments, special = ids(EquipmentList), ids(LineList), ids(InstrumentList), ids(SpecialItemList)
    have_lists = {kind: bool(plant.of(kind)) for kind in (EquipmentList, LineList, InstrumentList, SpecialItemList)}
    places = equipment.keys() | lines.keys()  # where an instrument measures
    ends = places | special.keys()  # where a line starts or ends, besides a boundary
    special_lines = {item.id: item.line if isinstance(item.line, str) else None
                     for _, special_list in plant.of(SpecialItemList) for item in special_list.special_items}
    located = have_lists[EquipmentList] or have_lists[LineList]
    pipe_classes = plant.of(PipeClasses)
    class_codes = {c.PipingClassCode for _, pc in pipe_classes for c in pc.classes}
    insulation_types = set().union(*(pc.insulation_types() for _, pc in pipe_classes))

    def unresolved(alias: str, path: Path, value: str, what: str, hint: str, item_id: str) -> None:
        plant.add(alias, path, "pac.id-unresolved", f"{value!r} is not {what}", hint, (item_id,) if item_id else ())

    for alias, plant_list in plant.of(PlantList):
        many = isinstance(plant_list.pid, list)
        for j, pid in enumerate(plant_list.pids()):
            if pid not in plant.loaded:
                unresolved(alias, ("pid", j) if many else ("pid",), pid, "a YAML document of plant.yaml", "declare the DEXPI YAML P&ID in plant.yaml documents", "")
        for i, item in enumerate(plant_list.items()):
            if isinstance(item, SpecialItem) and have_lists[LineList] and isinstance(item.line, str) and item.line not in lines:
                unresolved(alias, _item_path(plant_list, i, item, "line"), item.line, "a line id", "use the id of the line from the line list", item.id)
            if isinstance(item, Line):
                for name in ("from_", "to"):
                    value = getattr(item, name)
                    if located and isinstance(value, str) and value not in ends and value not in BOUNDARIES:
                        unresolved(alias, _item_path(plant_list, i, item, name), value, "an equipment, line or special item id or a boundary",
                                   f"use an id from the lists, or one of {', '.join(BOUNDARIES)}", item.id)
                    elif isinstance(value, str) and value in special_lines and special_lines[value] not in (None, item.id):
                        plant.add(alias, _item_path(plant_list, i, item, name), "pac.value-conflict",
                                  f"{value} sits on {special_lines[value]}, not on this line",
                                  "end the line at the special item on it, or fix the item's line", (item.id, value), level="warning")
                if isinstance(item.PipingClassCode, str) and pipe_classes and item.PipingClassCode not in class_codes:
                    unresolved(alias, _item_path(plant_list, i, item, "PipingClassCode"), item.PipingClassCode, "a class of the pipe classes",
                               "add the class to pipe-classes.yaml, or fix the code", item.id)
                if isinstance(item.InsulationType, str) and insulation_types and item.InsulationType not in insulation_types:
                    unresolved(alias, _item_path(plant_list, i, item, "InsulationType"), item.InsulationType, "an insulation type of the pipe classes",
                               "add it to pipe-classes.yaml insulation, or fix the name", item.id)
            if located and isinstance(item, Instrument) and isinstance(item.SensingLocation, str) and item.SensingLocation not in places:
                unresolved(alias, _item_path(plant_list, i, item, "SensingLocation"), item.SensingLocation, "an equipment or line id",
                           "use an id from the equipment or line list", item.id)

    sheets: dict[str, str] = {}
    for alias, sheet in plant.of(Datasheet):
        if have_lists[EquipmentList] and sheet.equipment not in equipment:
            unresolved(alias, ("equipment",), sheet.equipment, "an id of the equipment list", "use the item's id from the equipment list", sheet.equipment)
        if sheet.equipment in sheets:
            plant.add(alias, ("equipment",), "pac.id-duplicate", f"{sheet.equipment} also has the datasheet {sheets[sheet.equipment]}",
                      "keep one datasheet per item", (sheet.equipment,))
        sheets.setdefault(sheet.equipment, plant.loaded[alias][0])
        if sheet.process and have_lists[InstrumentList]:
            for i, level in enumerate(sheet.process.levels):
                if level.instrument and level.instrument not in instruments:
                    unresolved(alias, ("process", "levels", i, "instrument"), level.instrument, "an id of the instrument list",
                               "use the instrument's id from the instrument list", sheet.equipment)

    fluid_codes = tagging.fluid_codes if tagging else None
    if fluid_codes is not None:
        for alias, pc in pipe_classes:
            for i, cls in enumerate(pc.classes):
                used = [("services", j, code) for j, code in enumerate(cls.services)]
                used += [("InsulationThickness", code, code) for code in cls.InsulationThickness or {}]
                for key, sub, code in used:
                    if code not in fluid_codes:
                        plant.add(alias, ("classes", i, key, sub), "pac.fluid-code", f"{code} is not in tagging.yaml's fluid_codes",
                                  "use a declared fluid code, or declare it", ())
            for key in ("InsulationType", "HeatTracingType"):
                for code in getattr(pc, key) or {}:
                    if code not in fluid_codes:
                        plant.add(alias, (key, code), "pac.fluid-code", f"{code} is not in tagging.yaml's fluid_codes",
                                  "use a declared fluid code, or declare it", ())


#: An equipment list's dimension and the datasheet property it must agree with (``pac.value-conflict``).
#: The crosswalk between the equipment list (DEXPI 2.0.1 attribute names) and the datasheet
#: (CFIHOS 2.0 property names) (ADR 0004): the list field's path under an item, the datasheet
#: field's path under ``mechanical``, and how the two values must relate: ``equal``; ``upper``,
#: the datasheet's rating at or above the list's design value; ``lower``, at or below it.
#: spec/lists.md shows it as a table.
CROSSWALK: tuple[tuple[tuple[str, ...], tuple[str, ...], str], ...] = (
    (("UpperLimitDesignPressure",), ("design", "upper_limit_design_pressure"), "upper"),
    (("LowerLimitDesignPressure",), ("design", "lower_limit_design_pressure"), "lower"),
    (("UpperLimitDesignTemperature",), ("design", "upper_limit_design_temperature"), "upper"),
    (("LowerLimitDesignTemperature",), ("design", "lower_limit_design_temperature"), "lower"),
    (("MaterialOfConstructionCode",), ("design", "material"), "equal"),
    (("dimensions", "outside_diameter"), ("shell", "outside_diameter"), "equal"),
    (("dimensions", "length"), ("envelope", "length"), "equal"),
    (("dimensions", "width"), ("envelope", "width"), "equal"),
    (("dimensions", "height"), ("envelope", "height"), "equal"),
    (("dimensions", "dry_weight"), ("weights", "dry_weight"), "equal"),
    (("dimensions", "orientation"), ("orientation",), "equal"),
    (("dimensions", "support_type"), ("support", "type"), "equal"),
)

#: The standard atmosphere, which a gauge pressure is above (Pa).
_ATMOSPHERE = 101325.0
#: The relative tolerance of a comparison: values are written rounded (``11.013 bar{a}`` for
#: ``10 bar{g}``, a difference of 2.5e-5). It is taken of a pressure's gauge value, so that a few
#: millibar on a tank are not lost in the atmosphere.
TOLERANCE = 1e-4
#: The absolute tolerance of a temperature (K): ``Cel`` and ``K`` written to two decimals agree.
TEMPERATURE_TOLERANCE = 0.05
_TEMPERATURE = units.DIMENSIONS["temperature"]
_PRESSURE = units.DIMENSIONS["pressure"]


def _absolute(q: Quantity) -> tuple[float, Any]:
    """``q`` in SI, a gauge pressure as absolute over the standard atmosphere; and its unit."""
    unit = unit_of(q.unit)[0]
    value = unit.to_si(float(q.value))  # type: ignore[arg-type]
    return value + (_ATMOSPHERE if unit.pressure_reference == "gauge" else 0.0), unit


def _full_vacuum(q: Quantity, unit: Any) -> bool:
    """-1 bar(g), the usual spelling of full vacuum (it is 0 bar(a) less 1.3 kPa)."""
    return unit.pressure_reference == "gauge" and abs(unit.to_si(float(q.value)) + 1e5) <= 1.0  # type: ignore[arg-type]


def _known(q: Any) -> bool:
    return isinstance(q, Quantity) and isinstance(q.value, float)


def _agrees(listed: Any, written: Any, relation: str = "equal") -> bool:
    """Whether the datasheet's value ``written`` stands in ``relation`` to the list's ``listed``.

    Quantities are compared in a common unit: within ``TOLERANCE`` of the larger magnitude (a
    pressure's gauge value), a temperature within ``TEMPERATURE_TOLERANCE``; a gauge pressure
    against an absolute one over the standard atmosphere, -1 bar(g) as full vacuum. Quantities of
    different dimensions are not compared (``pac.ref-type`` reports a reference to one). Texts are
    compared without regard to case and whitespace. A ``TBD`` agrees.
    """
    if isinstance(listed, Quantity) or isinstance(written, Quantity):
        if not (_known(listed) and _known(written)):
            return True
        a, unit_a = _absolute(listed)
        b, unit_b = _absolute(written)
        if unit_a.vector != unit_b.vector:
            return True
        if relation == "lower" and _full_vacuum(written, unit_b):
            b = 0.0
        if relation == "lower" and _full_vacuum(listed, unit_a):
            a = 0.0
        if unit_a.vector == _TEMPERATURE:
            slack = TEMPERATURE_TOLERANCE
        elif unit_a.vector == _PRESSURE:
            slack = TOLERANCE * max(abs(a - _ATMOSPHERE), abs(b - _ATMOSPHERE), 1.0)
        else:
            slack = TOLERANCE * max(abs(a), abs(b), 1e-12)
        if relation == "upper":
            return b >= a - slack
        if relation == "lower":
            return b <= a + slack
        return abs(a - b) <= slack
    if "TBD" in (listed, written):
        return True
    if isinstance(listed, str) and isinstance(written, str):
        return "".join(listed.split()).casefold() == "".join(written.split()).casefold()
    return listed == written


def _at(node: Any, steps: tuple[str, ...]) -> Any:
    for step in steps:
        node = getattr(node, step, None) if node is not None else None
    return node


def _field_path(model: Any, steps: tuple[str, ...]) -> tuple[str, ...]:
    """The YAML spelling (alias) of a field path under ``model``."""
    path = []
    for step in steps:
        info = type(model).model_fields[step]
        path.append(info.alias or step)
        model = getattr(model, step)
    return tuple(path)


def _followed(plant: _Plant, value: Any) -> tuple[Any, list[Any]]:
    """A value with its reference followed through references to references: the quantity or text
    it leads to, and every node passed on the way. ``(None, nodes)`` when it leads nowhere: an
    unresolved reference (``pac.ref-unresolved`` reports it), a cycle, or no quantity or text."""
    if not isinstance(value, Ref):
        return value, []
    passed: list[Any] = []
    target: Any = value.ref
    try:
        for _ in range(8):
            target = resolve(target, plant.data)
            passed.append(target)
            if not (isinstance(target, dict) and set(target) == {"ref"} and isinstance(target["ref"], str)):
                break
            target = target["ref"]
        else:
            return None, passed  # still a reference after 8 steps: a cycle
    except RefError:
        return None, passed
    if isinstance(target, dict) and "value" in target and isinstance(target.get("unit"), str):
        try:
            return Quantity.model_validate({k: v for k, v in target.items() if k in ("value", "unit")}), passed
        except ValueError:
            return None, passed
    return (target if isinstance(target, str) else None), passed


def _crosswalk_nodes(plant: _Plant) -> dict[int, tuple[str, str]]:
    """The raw node of every crosswalked design field of every equipment list item, by identity:
    ``id(node)`` -> (item id, DEXPI field)."""
    nodes: dict[int, tuple[str, str]] = {}
    for alias, _ in plant.of(EquipmentList):
        for raw in (plant.data.get(alias) or {}).get("equipment") or []:
            if not isinstance(raw, dict):
                continue
            for list_steps, _, _ in CROSSWALK:
                if list_steps[0] != "dimensions" and isinstance(raw.get(list_steps[-1]), (dict, str)):
                    nodes[id(raw[list_steps[-1]])] = (str(raw.get("id")), list_steps[-1])
    return nodes


def _kind(field: str) -> str:
    """What a design field is of: a pressure, a temperature, or itself."""
    return next((k for k in ("Pressure", "Temperature") if k in field), field)


def _list_path(item: Any, index: int, steps: tuple[str, ...]) -> Path:
    """Where an item's crosswalked field is written, or the item itself when it has none."""
    return ("equipment", index, *_field_path(item, steps)) if _at(item, steps) is not None else ("equipment", index)


def _check_against_datasheets(plant: _Plant) -> None:
    """An item's values in the equipment list and its datasheet agree, concept by concept of the
    ``CROSSWALK``, wherever both give one; references are followed first. A datasheet that refers
    to another item's value, or to another property of the same kind of its own item, is
    reported at its reference."""
    sheets: dict[str, tuple[str, Datasheet]] = {}
    for alias, sheet in plant.of(Datasheet):
        sheets.setdefault(sheet.equipment, (alias, sheet))  # a second datasheet is pac.id-duplicate
    owners = _crosswalk_nodes(plant)
    for alias, plant_list in plant.of(EquipmentList):
        for i, item in enumerate(plant_list.equipment):
            if item.id not in sheets or sheets[item.id][1].mechanical is None:
                continue
            sheet_alias, sheet = sheets[item.id]
            sheet_file = plant.loaded[sheet_alias][0]
            for list_steps, sheet_steps, relation in CROSSWALK:
                listed, _ = _followed(plant, _at(item, list_steps))
                written_value = _at(sheet.mechanical, sheet_steps)
                written, passed = _followed(plant, written_value)
                owner = next((owners[id(node)] for node in passed if id(node) in owners), None)
                if owner is not None and list_steps[0] != "dimensions":
                    other_item = owner[0] != item.id
                    other_property = owner[1] != list_steps[-1] and _kind(owner[1]) == _kind(list_steps[-1])
                    if other_item or other_property:
                        what = f"item {owner[0]}'s {owner[1]}" if other_item else f"this item's {owner[1]}"
                        plant.add(sheet_alias, ("mechanical", *_field_path(sheet.mechanical, sheet_steps)), "pac.value-conflict",
                                  f"refers to {what}, not to {item.id}'s {list_steps[-1]} in the equipment list",
                                  f"refer to {plant_list_ref(alias, item.id, list_steps[-1])}", (item.id,), level="warning")
                        continue
                if listed is None or written is None or _agrees(listed, written, relation):
                    continue
                shown = f"{written.value} {written.unit}" if isinstance(written, Quantity) else repr(written)
                if relation == "upper":
                    message, hint = f"the datasheet {sheet_file} rates it below this design value ({shown})", "raise the datasheet's rating to the design value, or refer to the list's value"
                elif relation == "lower":
                    message, hint = f"the datasheet {sheet_file} rates it above this design value ({shown})", "lower the datasheet's rating to the design value, or refer to the list's value"
                elif list_steps[0] == "dimensions":
                    message, hint = f"differs from the datasheet {sheet_file} ({shown})", "keep one value: the datasheet's is the engineered one"
                else:
                    message, hint = f"differs from the datasheet {sheet_file} ({shown})", "write it once: the datasheet refers to the list's value"
                level = "info" if list_steps == ("MaterialOfConstructionCode",) else "warning"
                plant.add(alias, _list_path(item, i, list_steps), "pac.value-conflict", message, hint, (item.id,), level=level)


def plant_list_ref(alias: str, item_id: str, field: str) -> str:
    """The reference text of an equipment list item's field."""
    return f'{{ref: "{alias}#equipment[{item_id}].{field}"}}'


def _check_ref_dimensions(plant: _Plant) -> None:
    """A reference in a field with a dimension points at a quantity of that dimension."""
    for alias, model in plant.models.items():
        for path, text, dimension in _refs_with_dimension(model, None, ()):
            target: Any = text
            try:
                for _ in range(8):  # follow a reference to a reference (a list that refers to its P&ID)
                    target = resolve(target, plant.data)
                    if not (isinstance(target, dict) and set(target) == {"ref"} and isinstance(target["ref"], str)):
                        break
                    target = target["ref"]
            except RefError:
                continue  # pac.ref-unresolved, reported by the plant's reference check
            if not (isinstance(target, dict) and "value" in target and isinstance(target.get("unit"), str)):
                plant.add(alias, path, "pac.ref-type", f"{text} is not a quantity", f"refer to a quantity of {dimension.replace('_', ' ')}")
                continue
            try:
                check(legacy_replacement(target["unit"]) or target["unit"], dimension)
            except UnitError as exc:
                plant.add(alias, path, "pac.ref-type", f"{text}: {exc}", f"refer to a quantity of {dimension.replace('_', ' ')}")


def plant_findings(loaded: Loaded) -> list[Finding]:
    """The cross-file findings for lists, datasheets and pipe classes. ``loaded`` maps each YAML
    document's alias to ``(file, data, line map)``, as ``plant.validate_plant`` loads them. A check
    whose documents the plant does not have (no tagging, no equipment list) is skipped."""
    plant = _Plant(loaded)
    taggings = plant.of(Tagging)
    tagging = taggings[0][1] if taggings else None
    _check_tags(plant, tagging)
    _check_ids(plant, tagging)
    _check_against_datasheets(plant)
    _check_ref_dimensions(plant)
    return plant.findings


PLANT_CHECKS = [plant_findings]
