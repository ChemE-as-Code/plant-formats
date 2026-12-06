"""Equipment, line and instrument lists (``pac/equipment-list/0.1``, ``pac/line-list/0.1``,
``pac/instrument-list/0.1``), and the checks across a plant's lists, datasheets and pipe classes.

In the target state these lists are views of the DEXPI P&ID: every tag, class, line number,
connection and design condition is written once, in the P&ID, and a list is generated from it
(Gate D: no derived field written in a source file). Until a plant's P&ID is DEXPI YAML, its lists
are where those facts are written. The formats model both states honestly:

- Fields the P&ID owns carry DEXPI 2.0.1's attribute names as the DEXPI YAML writes them
  (``TagName``, ``type``, ``UpperLimitDesignPressure``, ``LineNumber``, ``FluidCode``,
  ``PipingClassCode``), so deriving them is a copy. They are ``value_or_ref``: a value while the
  list is their source, a ``{ref}`` into the P&ID once it is.
- A list names its P&ID with ``pid: <alias>``. From then on the P&ID owns those fields, and a
  value written in one is an error; only the list's own fields (``note``, an instrument's set
  points) stay values. A list without ``pid`` is the source of its P&ID fields.

The cross-file checks (tags against the plant's ``tagging.yaml``, ids a list or datasheet names,
pipe classes and insulation a line names, the dimension of a referenced quantity) are in
``plant_findings``, which the plant validator runs (``PLANT_CHECKS``).
"""

from __future__ import annotations

import types
from collections.abc import Iterator, Mapping
from typing import Annotated, Any, ClassVar, Literal, Union, get_args, get_origin

from pydantic import BaseModel, Field, StringConstraints, ValidationError, model_validator

from .core import Id, Quantity, Ref, Strict, _Dimension, meta, quantity
from .datasheets import Datasheet, value_or_ref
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

#: Where a line may start or end besides an equipment item or another line.
BOUNDARIES = ("battery_limit", "atmosphere", "drain", "road_tanker")

DexpiClass = Annotated[str, StringConstraints(pattern=DEXPI_CLASS)]


def pid_field(standard: str, description: str = "", **kwargs: Any) -> Any:
    """A field the P&ID owns: ``value_or_ref`` and marked so in the schema."""
    kwargs.setdefault("default", None)
    return meta(standard=standard, mode="value_or_ref", description=(description + _FROM_PID).strip(), **kwargs)


class Item(Strict):
    """An entry of a list. ``PID_FIELDS`` names the fields the P&ID owns; ``TAG`` the tag field."""

    PID_FIELDS: ClassVar[tuple[str, ...]] = ()
    TAG: ClassVar[str] = ""
    KIND: ClassVar[TagKind]

    id: Id = meta(description="Stable across tag changes; the DEXPI object's id once the P&ID is DEXPI YAML.")
    note: str | None = None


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
    from_: value_or_ref(Id) | None = pid_field(  # type: ignore[valid-type]
        "pac (DEXPI connectivity)", "An equipment or line id, or battery_limit, atmosphere, drain, road_tanker.",
        alias="from", of=["equipment_list#equipment[*]", "line_list#lines[*]"],
    )
    to: value_or_ref(Id) | None = pid_field(  # type: ignore[valid-type]
        "pac (DEXPI connectivity)", "As from.", of=["equipment_list#equipment[*]", "line_list#lines[*]"]
    )
    sheet: value_or_ref(str) | None = pid_field("pac", "The P&ID sheet the line starts on.")  # type: ignore[valid-type]
    UpperLimitDesignPressure: value_or_ref(quantity("pressure")) | None = pid_field(_DEXPI)  # type: ignore[valid-type]
    UpperLimitDesignTemperature: value_or_ref(quantity("temperature")) | None = pid_field(_DEXPI)  # type: ignore[valid-type]
    LowerLimitDesignTemperature: value_or_ref(quantity("temperature")) | None = pid_field(_DEXPI)  # type: ignore[valid-type]
    service: str | None = meta(default=None, description="What the line carries, in words.")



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


class PlantList(Document):
    """Base of the three lists: the P&ID they come from, unique ids and tags, Gate D."""

    ITEMS: ClassVar[str] = ""

    pid: str | None = meta(
        default=None, pattern=ALIAS,
        description="The alias of the plant's DEXPI P&ID. Set: the P&ID owns the list's P&ID fields, which are then written only as {ref}.",
    )
    description: str | None = None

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
                for name in item.PID_FIELDS:
                    value = getattr(item, name)
                    if value is not None and not isinstance(value, Ref):
                        alias = type(item).model_fields[name].alias or name
                        raise ValueError(
                            f"{self.ITEMS}[{item.id}].{alias} is written as a value, but the P&ID ({self.pid}) owns it: "
                            "refer to it with {ref}, or leave it out"
                        )
        return self


class EquipmentList(PlantList):
    """A plant's equipment list (``equipment-list.yaml``)."""

    ITEMS = "equipment"
    schema_: Literal["pac/equipment-list/0.1"] = Field(alias="schema")
    equipment: list[Equipment] = meta(default_factory=list, standard="DEXPI 2.0.1 Equipment")


class LineList(PlantList):
    """A plant's line list (``line-list.yaml``)."""

    ITEMS = "lines"
    schema_: Literal["pac/line-list/0.1"] = Field(alias="schema")
    lines: list[Line] = meta(default_factory=list, standard="DEXPI 2.0.1 PipingNetworkSystem")


class InstrumentList(PlantList):
    """A plant's instrument list (``instrument-list.yaml``)."""

    ITEMS = "instruments"
    schema_: Literal["pac/instrument-list/0.1"] = Field(alias="schema")
    instruments: list[Instrument] = meta(default_factory=list, standard="DEXPI 2.0.1 ProcessInstrumentationFunction")


FORMATS = {
    "equipment-list": {"0.1": EquipmentList},
    "line-list": {"0.1": LineList},
    "instrument-list": {"0.1": InstrumentList},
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

    def add(self, alias: str, path: Path, rule: str, message: str, hint: str, ids: tuple[str, ...] = ()) -> None:
        file, _, lines = self.loaded[alias]
        where = ".".join(map(str, path))
        self.findings.append(Finding(file, line_of(path, lines), "error", rule, f"{where}: {message}", hint, ids, path))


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
            if tagging is None:
                continue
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

    equipment, lines, instruments = ids(EquipmentList), ids(LineList), ids(InstrumentList)
    have_lists = {kind: bool(plant.of(kind)) for kind in (EquipmentList, LineList, InstrumentList)}
    places = equipment.keys() | lines.keys()  # where a line ends or an instrument measures
    located = have_lists[EquipmentList] or have_lists[LineList]
    pipe_classes = plant.of(PipeClasses)
    class_codes = {c.PipingClassCode for _, pc in pipe_classes for c in pc.classes}
    insulation_types = set().union(*(pc.insulation_types() for _, pc in pipe_classes))

    def unresolved(alias: str, path: Path, value: str, what: str, hint: str, item_id: str) -> None:
        plant.add(alias, path, "pac.id-unresolved", f"{value!r} is not {what}", hint, (item_id,) if item_id else ())

    for alias, plant_list in plant.of(PlantList):
        if plant_list.pid and plant_list.pid not in plant.loaded:
            unresolved(alias, ("pid",), plant_list.pid, "a YAML document of plant.yaml", "declare the DEXPI YAML P&ID in plant.yaml documents", "")
        for i, item in enumerate(plant_list.items()):
            if isinstance(item, Line):
                for name in ("from_", "to"):
                    value = getattr(item, name)
                    if located and isinstance(value, str) and value not in places and value not in BOUNDARIES:
                        unresolved(alias, _item_path(plant_list, i, item, name), value, "an equipment or line id or a boundary",
                                   f"use an id from the lists, or one of {', '.join(BOUNDARIES)}", item.id)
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
    _check_ref_dimensions(plant)
    return plant.findings


PLANT_CHECKS = [plant_findings]
