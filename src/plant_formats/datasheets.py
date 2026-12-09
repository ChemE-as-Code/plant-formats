"""``pac/datasheet/0.3``: one equipment item's datasheet, keyed by CFIHOS 2.0 property names.

The first shared version of Plant as Code's datasheet (0.1 and 0.2 there, formats/datasheets,
datasheets-process and datasheets-hazardous-area): one file per item, named by the item's id,
with PaC's three parts, ``process``, ``mechanical`` and ``hazardous_area``. Properties that CFIHOS
2.0 names are written under the CFIHOS property name (``'normal operating pressure'``,
``'dry weight'``); PaC's own keys stay where CFIHOS has no name. Only names are used: no CFIHOS
ids, definitions or picklists (the CFIHOS reference data is free to use but all rights reserved;
see spec/datasheet.md).

A datasheet holds the item's own data. A value that belongs to another document (the design
conditions, which the P&ID owns; an ambient temperature from the design basis) is a reference to
it (``{ref: "equipment_list#equipment[eq_k1101].UpperLimitDesignPressure"}``), and the item's tag
and DEXPI class are derived, never written. PaC sections 0.3 does not model yet are accepted as
written; PaC 0.2 keys with a unit in their name (``inside_diameter_mm``) are not read.
"""

from __future__ import annotations

from typing import Annotated, Any, Literal, Union

from pydantic import Discriminator, Field, Tag

from .core import Id, Provenance, Ref, Status, Strict, meta, quantity
from .documents import Document

_CFIHOS = "CFIHOS 2.0 property name"
_OPEN = "Not modelled in 0.3; accepted as written."


def _is_ref(value: Any) -> str:
    return "referred" if isinstance(value, Ref) or (isinstance(value, dict) and "ref" in value) else "written"


def value_or_ref(annotation: Any) -> Any:
    """``annotation`` or a ``Ref``, told apart by the ``ref`` key, so an error names the one that
    was meant (not both). The overlay lists such a field with mode ``value_or_ref``."""
    return Annotated[
        Union[Annotated[annotation, Tag("written")], Annotated[Ref, Tag("referred")]],  # noqa: UP007
        Discriminator(_is_ref),
    ]


def cfihos(*, ref: bool = False, **kwargs: Any) -> Any:
    """An optional field named after a CFIHOS 2.0 property (pass the name as the alias); ``ref``:
    it also takes a reference (its type is ``value_or_ref``)."""
    kwargs.setdefault("default", None)
    return meta(standard=_CFIHOS, mode="value_or_ref" if ref else "value", **kwargs)


class Section(Strict):
    """A part of the datasheet; its provenance and status are the defaults for its quantities."""

    provenance: Provenance | None = None
    status: Status | None = None
    note: str | None = None


# ---- process (PaC datasheets-process) ---------------------------------------------------------


class Heads(Strict):
    top: str | None = meta(default=None, description="e.g. ellipsoidal_2_1, torispherical, flat, cone_roof")
    bottom: str | None = None


class Level(Strict):
    name: str
    height: quantity("length") = meta(description="Above the item's datum (the bottom tangent line or the floor).")  # type: ignore[valid-type]
    function: Literal["operating", "alarm", "trip"]
    instrument: Id | None = meta(
        default=None, of=["instrument_list#instruments[*]"], description="The id of the alarm's or trip's instrument (PaC 0.2: its tag)."
    )


class ProcessNozzle(Strict):
    nozzle: str = meta(description="The nozzle's id in the P&ID.")
    purpose: str | None = None
    zone: Literal["top_head", "bottom_head", "shell", "head_left", "head_right"] | None = None
    height: quantity("length") | None = None  # type: ignore[valid-type]
    reason: str | None = None
    lock: Any = None


class Process(Section):
    """What the item does: operating conditions under CFIHOS names, and PaC's levels and nozzle
    purposes. Values from the process model are written with their ``source`` until the process
    model is a shared document, then referred to."""

    description: str | None = None
    fluid_name: str | None = meta(default=None, alias="fluid name", standard=_CFIHOS)
    normal_operating_pressure: value_or_ref(quantity("pressure")) | None = cfihos(alias="normal operating pressure", ref=True)  # type: ignore[valid-type]
    normal_operating_temperature: value_or_ref(quantity("temperature")) | None = cfihos(alias="normal operating temperature", ref=True)  # type: ignore[valid-type]
    normal_operating_inlet_pressure: value_or_ref(quantity("pressure")) | None = cfihos(ref=True, alias="normal operating inlet pressure")  # type: ignore[valid-type]
    normal_operating_outlet_pressure: value_or_ref(quantity("pressure")) | None = cfihos(ref=True, alias="normal operating outlet pressure")  # type: ignore[valid-type]
    normal_operating_suction_pressure: value_or_ref(quantity("pressure")) | None = cfihos(ref=True, alias="normal operating suction pressure")  # type: ignore[valid-type]
    normal_operating_inlet_temperature: value_or_ref(quantity("temperature")) | None = cfihos(ref=True, alias="normal operating inlet temperature")  # type: ignore[valid-type]
    normal_operating_outlet_temperature: value_or_ref(quantity("temperature")) | None = cfihos(ref=True, alias="normal operating outlet temperature")  # type: ignore[valid-type]
    top_section_normal_operating_pressure: value_or_ref(quantity("pressure")) | None = cfihos(ref=True, alias="top section normal operating pressure")  # type: ignore[valid-type]
    top_section_normal_operating_temperature: value_or_ref(quantity("temperature")) | None = cfihos(ref=True, alias="top section normal operating temperature")  # type: ignore[valid-type]
    bottom_section_normal_operating_pressure: value_or_ref(quantity("pressure")) | None = cfihos(ref=True, alias="bottom section normal operating pressure")  # type: ignore[valid-type]
    bottom_section_normal_operating_temperature: value_or_ref(quantity("temperature")) | None = cfihos(ref=True, alias="bottom section normal operating temperature")  # type: ignore[valid-type]
    normal_operating_mass_flow_rate: value_or_ref(quantity("mass_flow")) | None = cfihos(ref=True, alias="normal operating mass flow rate")  # type: ignore[valid-type]
    normal_operating_volume_flow_rate: value_or_ref(quantity("volume_flow")) | None = cfihos(ref=True, alias="normal operating volume flow rate")  # type: ignore[valid-type]
    rated_volume_flow_rate: value_or_ref(quantity("volume_flow")) | None = cfihos(ref=True, alias="rated volume flow rate")  # type: ignore[valid-type]
    normal_operating_differential_pressure: value_or_ref(quantity("pressure_difference")) | None = cfihos(ref=True, alias="normal operating differential pressure")  # type: ignore[valid-type]
    normal_operating_liquid_density: value_or_ref(quantity("density")) | None = cfihos(ref=True, alias="normal operating liquid density")  # type: ignore[valid-type]
    net_positive_suction_head_available: value_or_ref(quantity("length")) | None = cfihos(ref=True, alias="net positive suction head available")  # type: ignore[valid-type]
    heads: Heads | None = meta(default=None, description="The head types (no DEXPI or CFIHOS head-type property).")
    levels: list[Level] = Field(default_factory=list)
    nozzles: list[ProcessNozzle] = meta(default_factory=list, description="Every P&ID nozzle by its id: purpose, zone, height, reason.")
    saturated: bool | None = None
    jacket: Any = meta(default=None, description=_OPEN)
    explosion_protection: Any = meta(default=None, description=_OPEN)


# ---- mechanical (PaC datasheets) --------------------------------------------------------------


class Design(Section):
    """The design conditions. The P&ID owns them (DEXPI chamber attributes): while the P&ID is
    not DEXPI YAML, the equipment list holds them; either way the datasheet refers to them. A
    value written here is the datasheet's own (e.g. a vendor's rating above the design)."""

    upper_limit_design_pressure: value_or_ref(quantity("pressure")) | None = cfihos(alias="upper limit design pressure", ref=True)  # type: ignore[valid-type]
    lower_limit_design_pressure: value_or_ref(quantity("pressure")) | None = cfihos(alias="lower limit design pressure", ref=True)  # type: ignore[valid-type]
    upper_limit_design_temperature: value_or_ref(quantity("temperature")) | None = cfihos(alias="upper limit design temperature", ref=True)  # type: ignore[valid-type]
    lower_limit_design_temperature: value_or_ref(quantity("temperature")) | None = cfihos(alias="lower limit design temperature", ref=True)  # type: ignore[valid-type]
    material: value_or_ref(str) | None = meta(default=None, standard=_CFIHOS, mode="value_or_ref")  # type: ignore[valid-type]


class Weights(Section):
    dry_weight: quantity("mass") | None = cfihos(alias="dry weight")  # type: ignore[valid-type]
    operating_weight: quantity("mass") | None = cfihos(alias="operating weight")  # type: ignore[valid-type]
    shell_operating_weight: quantity("mass") | None = cfihos(alias="shell operating weight", description="The water-filled weight.")  # type: ignore[valid-type]


class Hydraulic(Section):
    efficiency: quantity("dimensionless") | None = cfihos()  # type: ignore[valid-type]
    net_positive_suction_head_required: quantity("length") | None = cfihos(alias="net positive suction head required")  # type: ignore[valid-type]
    normal_operating_pressure_drop: quantity("pressure_difference") | None = cfihos(  # type: ignore[valid-type]
        alias="normal operating pressure drop", description="A difference: no {g} or {a} (PaC 0.2: dimension pressure)."
    )
    type: str | None = None
    self_priming: bool | None = None
    speed: quantity("frequency") | None = meta(default=None, description="Only for a pump class DEXPI gives no speed (rotary, reciprocating), e.g. /min.")  # type: ignore[valid-type]
    pressure_drop_cip: quantity("pressure_difference") | None = None  # type: ignore[valid-type]
    level_datum: Any = meta(default=None, description=_OPEN)
    curve: Any = meta(default=None, description=_OPEN + " The rated flow and head are the P&ID's (DesignVolumeFlowRate, DesignPressureHead).")
    min_level: Any = meta(mode="derived", description="The process part's low-low level.")
    operating_pressure: Any = meta(mode="derived", description="The process part's normal operating pressure.")
    saturated: Any = meta(mode="derived", description="The process part's.")


class Machine(Section):
    """A machine's rating under CFIHOS names (added in 0.3; PaC 0.2 has motors and electrical)."""

    number_of_stages: int | None = meta(default=None, alias="number of stages", standard=_CFIHOS)
    driven_unit_normal_operating_shaft_power: value_or_ref(quantity("power")) | None = cfihos(ref=True, alias="driven unit normal operating shaft power")  # type: ignore[valid-type]
    rated_output_power: value_or_ref(quantity("power")) | None = cfihos(ref=True, alias="rated output power", description="The driver's rating.")  # type: ignore[valid-type]
    normal_operating_rotational_speed: quantity("frequency") | None = cfihos(alias="normal operating rotational speed")  # type: ignore[valid-type]


class Envelope(Section):
    length: quantity("length") | None = cfihos()  # type: ignore[valid-type]
    width: quantity("length") | None = cfihos()  # type: ignore[valid-type]
    height: quantity("length") | None = cfihos()  # type: ignore[valid-type]


class Shell(Section):
    outside_diameter: quantity("length") | None = cfihos(alias="outside diameter", description="Added in 0.3.")  # type: ignore[valid-type]
    length_tan_tan: quantity("length") | None = cfihos(alias="length tan tan", description="Added in 0.3.")  # type: ignore[valid-type]
    wall_thickness: quantity("length") | None = None  # type: ignore[valid-type]
    inside_diameter: Any = meta(mode="derived", description="The P&ID's chamber.")
    cylinder_length: Any = meta(mode="derived", description="The P&ID's chamber.")
    material: Any = meta(mode="derived", description="The P&ID's chamber.")


#: How an item stands: the datasheet's support type, also an equipment list's ``'support type'``.
SupportType = Literal["legs", "skirt", "ring_foundation", "saddles", "baseplate", "buried", "lugs", "plinth"]


class Support(Section):
    type: SupportType | None = None
    bottom_clearance: quantity("length") | None = None  # type: ignore[valid-type]
    spacing: quantity("length") | None = None  # type: ignore[valid-type]
    width: quantity("length") | None = None  # type: ignore[valid-type]
    plinth_height: quantity("length") | None = None  # type: ignore[valid-type]
    first_lug: quantity("dimensionless") | None = meta(default=None, description="An angle, e.g. deg (PaC 0.2: first_lug_deg).")  # type: ignore[valid-type]


class MechanicalNozzle(Strict):
    """A nozzle's place on the item, by the P&ID's nozzle id; its size is the P&ID's."""

    nozzle: str = meta(description="The nozzle's id in the P&ID.")
    radius: quantity("length") | None = None  # type: ignore[valid-type]
    angle: quantity("dimensionless") | None = meta(default=None, description="An angle, e.g. deg.")  # type: ignore[valid-type]
    elevation: quantity("length") | None = None  # type: ignore[valid-type]
    along: quantity("length") | None = None  # type: ignore[valid-type]
    projection: quantity("length") | None = None  # type: ignore[valid-type]
    direction: list[float] | None = meta(default=None, description="[dx, dy, dz], local, outwards.", min_length=3, max_length=3)
    spray_pressure: quantity("pressure") | None = None  # type: ignore[valid-type]
    dn: Any = meta(mode="derived", description="The P&ID's NominalDiameterNumericalValueRepresentation.")


class Mechanical(Section):
    """How the item is built: PaC's mechanical datasheet, CFIHOS names where CFIHOS has them."""

    description: str | None = None
    service: str | None = None
    source: Literal["design", "vendor_placeholder", "vendor"] | None = None
    orientation: Literal["vertical", "horizontal"] | None = meta(default=None, standard=_CFIHOS)
    nominal_tank_capacity: quantity("volume") | None = cfihos(alias="nominal tank capacity", description="Added in 0.3.")  # type: ignore[valid-type]
    net_tank_capacity: quantity("volume") | None = cfihos(alias="net tank capacity", description="Added in 0.3.")  # type: ignore[valid-type]
    design: Design | None = meta(default=None, description="PaC 0.2: derived, merged from the P&ID; 0.3: references to the design conditions.")
    weights: Weights | None = None
    hydraulic: Hydraulic | None = None
    machine: Machine | None = None
    envelope: Envelope | None = None
    shell: Shell | None = None
    support: Support | None = None
    nozzles: list[MechanicalNozzle] = Field(default_factory=list)
    internals: Any = meta(default=None, description=_OPEN)
    side_entry_agitators: Any = meta(default=None, description=_OPEN)
    structural: Any = meta(default=None, description=_OPEN)
    maintenance: Any = meta(default=None, description=_OPEN)
    tubes: Any = meta(default=None, description=_OPEN)
    motors: Any = meta(default=None, description=_OPEN)
    ex_converter: Any = meta(default=None, description=_OPEN)
    electrical: Any = meta(default=None, description=_OPEN)
    sides: Any = meta(default=None, description=_OPEN)
    head_top: Any = meta(default=None, description=_OPEN)
    head_bottom: Any = meta(default=None, description=_OPEN)
    heads: Any = meta(default=None, description=_OPEN)
    agitator: Any = meta(default=None, description=_OPEN)
    roof: Any = meta(default=None, description=_OPEN)
    floating_roof: Any = meta(default=None, description=_OPEN)
    appearance: Any = meta(default=None, description=_OPEN)
    parts: Any = meta(default=None, description=_OPEN)
    cells: Any = meta(default=None, description=_OPEN)
    fired: Any = meta(default=None, description=_OPEN + " PaC 0.2 names its properties after CFIHOS.")
    stack: Any = meta(default=None, description=_OPEN + " PaC 0.2 names its properties after CFIHOS.")
    form: Any = meta(mode="derived", description="The DEXPI class.")
    kind: Any = meta(mode="derived", description="The CFIHOS orientation.")
    jacket: Any = meta(mode="derived", description="The P&ID's jacket chamber.")
    size_requirements: Any = meta(mode="derived", description="The P&ID model hints.")


# ---- hazardous area (PaC datasheets-hazardous-area) -------------------------------------------


class HazardousArea(Section):
    """The item's Ex marking under CFIHOS names; the designations are IEC 60079-0's."""

    explosion_protection_concept: str | None = meta(default=None, alias="explosion protection concept", standard=_CFIHOS, description="The type of protection, e.g. Ex db, Ex eb, Ex ia.")
    explosion_protection_gas_group: Literal["IIA", "IIB", "IIC"] | None = meta(default=None, alias="explosion protection gas group", standard=_CFIHOS)
    explosion_protection_dust_group: Literal["IIIA", "IIIB", "IIIC"] | None = meta(default=None, alias="explosion protection dust group", standard=_CFIHOS)
    explosion_protection_temperature_class: str | None = meta(
        default=None, alias="explosion protection temperature class", standard=_CFIHOS, pattern=r"^(T[1-6]|T[0-9]+ ?°C)$", description="T1..T6, or a dust's T135°C."
    )
    equipment_protection_level: Literal["Ga", "Gb", "Gc", "Da", "Db", "Dc"] | None = meta(default=None, alias="equipment protection level", standard=_CFIHOS)
    hazardous_area_certification_standard: str | None = meta(default=None, alias="hazardous area certification standard", standard=_CFIHOS, description="e.g. IECEx, ATEX")
    converter_rated: bool | None = meta(default=None, description="A converter-fed motor certified for converter supply.")
    explosion_protection_zone: Any = meta(alias="explosion protection zone", standard=_CFIHOS, mode="derived", description="From the hazardous areas.")


class Datasheet(Document):
    """One equipment item's datasheet (``datasheets/<id>.yaml``)."""

    schema_: Literal["pac/datasheet/0.3"] = Field(alias="schema")
    equipment: Id = meta(of=["equipment_list#equipment[*]"], description="The item's id in the equipment list (the P&ID's, once it is DEXPI YAML).")
    tag: Any = meta(mode="derived", standard="DEXPI 2.0.1 TagName", description="The item's tag, from the equipment list or the P&ID.")
    type: Any = meta(mode="derived", standard="DEXPI 2.0.1 class", description="The item's DEXPI class, from the equipment list or the P&ID.")
    description: str | None = None
    process: Process | None = meta(default=None, standard="CFIHOS 2.0 property names; PaC datasheets-process")
    mechanical: Mechanical | None = meta(default=None, standard="CFIHOS 2.0 property names; PaC datasheets")
    hazardous_area: HazardousArea | None = meta(default=None, standard="CFIHOS 2.0 property names; IEC 60079-0 designations")


FORMATS = {"datasheet": {"0.3": Datasheet}}
