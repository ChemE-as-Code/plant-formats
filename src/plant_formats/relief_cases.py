"""``pac/relief-cases/0.2``: the relief cases of a plant, per relief device.

For every pressure relief device: what it protects, the relieving scenarios it was checked against
(API 521's causes of overpressure), each with its required relieving rate, the governing one, and
the device's sizing results (API 520-1: accumulation, back pressure, required effective area;
API 526 orifice letter). Low-pressure tanks' breathing vents follow API 2000 / ISO 28300's
pressure and vacuum cases. Names only; no text or data of the standards.

The structure is Plant as Code's ``relief-cases`` 0.1 (formats/relief-cases.overlay.yaml, CC BY
4.0): devices, thermal_relief, emergency_vents, vents, header and stack. 0.2 gives every device and
scenario an ``id`` (so the hazard study and the governing case can name them), names a scenario's
``kind``, makes ``set`` a pressure and adds the protected item's ``mawp`` (often a reference to
its design pressure). Devices and protected items are tags.
"""

from __future__ import annotations

from typing import Literal

from pydantic import Field, model_validator

from . import units
from .core import TBD, Id, Quantity, Ref, Status, Strict, meta, quantity
from .documents import Document
from .safety import Tag, known, unique

_API521 = "API 521 causes of overpressure (concepts)"
_API520 = "API 520-1 sizing concepts"

#: Causes of overpressure after API 521's list, by concept; ``other`` for the rest.
ScenarioKind = Literal[
    "blocked_outlet", "fire", "control_valve_failure", "check_valve_failure", "inadvertent_valve_opening",
    "cooling_failure", "reflux_failure", "power_failure", "instrument_air_failure", "utility_failure",
    "abnormal_heat_input", "heat_exchanger_tube_rupture", "thermal_expansion", "chemical_reaction",
    "gas_blowby", "heat_leak", "vacuum", "other",
]


class ReliefScenario(Strict):
    id: Id
    kind: ScenarioKind = meta(standard=_API521)
    description: str | None = None
    required_relieving_rate: quantity("mass_flow") | None = meta(default=None, standard=_API520)  # type: ignore[valid-type]
    relieving_pressure: quantity("pressure") | None = meta(default=None, standard=_API520)  # type: ignore[valid-type]
    relieving_temperature: quantity("temperature") | None = meta(default=None, standard=_API520)  # type: ignore[valid-type]
    credible: bool = meta(default=True, description="false: considered and not credible; say why in notes.")
    side: Literal["pressure", "vacuum"] | None = meta(default=None, description="A tank vent's case (API 2000 / ISO 28300 concepts).")
    notes: str | None = None


class ProfilePoint(Strict):
    """A point of the inlet or outlet pressure profile."""

    at: str
    dp: quantity("pressure_difference") = meta(description="Pressure drop to this point.")  # type: ignore[valid-type]


Orifice = Literal["D", "E", "F", "G", "H", "J", "K", "L", "M", "N", "P", "Q", "R", "T"]


def _same(a: Quantity, b: Quantity) -> bool:
    if a.value == TBD or b.value == TBD:
        return a.value == b.value
    ua, ub = (units.parse(units.legacy_replacement(q.unit) or q.unit) for q in (a, b))
    return abs(ua.to_si(float(a.value)) - ub.to_si(float(b.value))) <= 1e-9 * max(abs(ua.to_si(float(a.value))), 1e-30)


class Device(Strict):
    id: Id
    device: Tag = meta(description="The relief device's tag.")
    protects: list[Tag] = Field(min_length=1, description="Tags of the equipment and lines it protects.")
    type: Literal["conventional", "balanced_bellows", "pilot", "rupture_disc", "open_vent", "breather"] | None = meta(
        default=None, standard=_API520
    )
    phase: Literal["vapour", "liquid", "two-phase"] | None = meta(default=None, standard=_API520)
    set: quantity("pressure") | None = meta(default=None, standard=_API520, description="Set pressure; the P&ID valve's where it has one.")  # type: ignore[valid-type]
    mawp: quantity("pressure") | Ref | None = meta(
        default=None, mode="value_or_ref", standard=_API520, description="The protected item's maximum allowable working pressure."
    )  # type: ignore[valid-type]
    relieving_scenarios: list[ReliefScenario] = Field(default_factory=list)
    governing_scenario: Id | None = meta(default=None, of=["relief_cases#devices[*].relieving_scenarios[*]"])
    required_relieving_rate: quantity("mass_flow") | None = meta(  # type: ignore[valid-type]
        default=None, standard=_API520, description="The governing scenario's rate."
    )
    accumulation: quantity("dimensionless") | None = meta(default=None, standard=_API520)  # type: ignore[valid-type]
    back_pressure: quantity("pressure") | None = meta(default=None, standard=_API520)  # type: ignore[valid-type]
    required_effective_area: quantity("area") | None = meta(default=None, standard=_API520)  # type: ignore[valid-type]
    orifice: Orifice | None = meta(default=None, standard="API 526 orifice letters")
    profile: list[ProfilePoint] = Field(default_factory=list)
    discharge: str | None = meta(default=None, description="Where it discharges: atmosphere (and where), a header, a vent line.")
    status: Status | None = None
    notes: str | None = None

    @model_validator(mode="after")
    def _governing(self) -> Device:
        scenarios = {s.id: s for s in self.relieving_scenarios}
        unique(self.relieving_scenarios, "id", "relieving_scenarios")
        if self.governing_scenario is not None:
            known([self.governing_scenario], set(scenarios), "relieving scenario", "governing_scenario")
            governing = scenarios[self.governing_scenario]
            if not governing.credible:
                raise ValueError(f"governing_scenario {governing.id!r} is marked not credible")
            rate = governing.required_relieving_rate
            if rate is not None and self.required_relieving_rate is not None and not _same(rate, self.required_relieving_rate):
                raise ValueError(f"required_relieving_rate differs from that of the governing scenario {governing.id!r}")
        return self


class ThermalRelief(Strict):
    id: Id
    device: Tag | None = meta(default=None, description="Its tag, where it has one yet.")
    protects: list[Tag] = Field(min_length=1)
    relieving_scenario: str = meta(default="thermal expansion of blocked-in liquid", standard=_API521)
    discharge: str | None = None
    notes: str | None = None


class EmergencyVent(Strict):
    id: Id
    device: Tag | None = None
    protects: list[Tag] = Field(min_length=1)
    side: str | None = None
    required_relieving_rate: quantity("mass_flow") | None = None  # type: ignore[valid-type]
    notes: str | None = None


class Vent(Strict):
    """A low-pressure tank's breathing (pressure and vacuum) vent."""

    id: Id
    device: Tag | None = None
    protects: list[Tag] = Field(min_length=1)
    relieving_scenarios: list[ReliefScenario] = Field(default_factory=list)
    notes: str | None = None

    @model_validator(mode="after")
    def _sides(self) -> Vent:
        unique(self.relieving_scenarios, "id", "relieving_scenarios")
        for s in self.relieving_scenarios:
            if s.side is None:
                raise ValueError(f"relieving_scenarios[{s.id}]: a vent's scenario says its side, pressure or vacuum")
        return self


class Header(Strict):
    line: Tag | None = None
    required_relieving_rate: quantity("mass_flow") | None = None  # type: ignore[valid-type]


class Stack(Strict):
    height: quantity("length") | None = None  # type: ignore[valid-type]
    diameter: quantity("length") | None = None  # type: ignore[valid-type]


class ReliefCases(Document):
    """A plant's relief cases (``relief-cases.yaml``)."""

    schema_: Literal["pac/relief-cases/0.2"] = Field(alias="schema")
    description: str | None = None
    devices: list[Device] = meta(default_factory=list, standard="API 520-1 / API 521 relieving scenarios; API 526 orifice letters")
    thermal_relief: list[ThermalRelief] = Field(default_factory=list)
    emergency_vents: list[EmergencyVent] = Field(default_factory=list)
    vents: list[Vent] = meta(default_factory=list, standard="API 2000 / ISO 28300 concepts (low-pressure tanks' breathing)")
    header: Header | None = None
    stack: Stack | None = None

    @model_validator(mode="after")
    def _unique(self) -> ReliefCases:
        ids: set[str] = set()
        for name, items in [("devices", self.devices), ("thermal_relief", self.thermal_relief),
                            ("emergency_vents", self.emergency_vents), ("vents", self.vents)]:
            for item_id in unique(items, "id", name):
                if item_id in ids:
                    raise ValueError(f"{name}: id {item_id!r} is used in another list too")
                ids.add(item_id)
        unique(self.devices, "device", "devices")
        return self


FORMATS = {"relief-cases": {"0.2": ReliefCases}}
