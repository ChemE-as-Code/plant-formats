"""``pac/simulation-basis/0.2``: the ``pac-process`` profile, what a process simulator takes beside
the process model.

Decision 9: the DEXPI Process model (its YAML notation owned by pyDEXPI, decision 10) is the shared
process structure: steps, streams, material templates and states. What a simulation needs beyond
it sits here, keyed by the process model's ids and never copying them: the thermodynamic method
(with an optional CAPE-OPEN property package reference), the operating and design cases, the
specifications per process step, the tear streams and their guesses, the convergence settings,
and, from Plant as Code's simulation basis 0.1 (CC BY 4.0), the conditions per material state and
the reactions per reacting step. DEXPI's asset-lifecycle practice keeps the simulation model apart
from the process model; this file is that part.

0.2 is the first shared version (PaC's 0.1 wrote DEXPI-style ``{Value, Unit}`` and ``PaC.``
prefixed names, and kept per-component constants here; those moved to ``pac/components/0.1``).
"""

from __future__ import annotations

import re
from typing import Annotated, Any, Literal

from pydantic import AfterValidator, Field, field_validator, model_validator

from . import units
from .core import ID_PATTERN, Composition, Id, Provenance, Quantity, Ref, Status, Strict, meta, quantity
from .documents import Document

#: An object id of the DEXPI process model (a step, stream, port or material state). DEXPI ids
#: are not restricted to the shared ``Id`` pattern: CaC writes ``K1101``, PaC ``uo_reactors``.
MODEL_ID = r"^[A-Za-z_][A-Za-z0-9_.\-]*$"

_STEPS = ["process#ProcessSteps[*]"]
_STREAMS = ["process#ProcessConnections[*]"]
_STATES = ["process#MaterialStates[*]"]
_COMPONENTS = ["components#components[*]"]

#: The profile this format follows; PaC's 0.2 is still read.
PROFILES = ("pac-process/0.2", "pac-process/0.3")


_FLOWS = [units.DIMENSIONS[d] for d in ("mass_flow", "molar_flow", "volume_flow")]


def _flow(q: Quantity) -> Quantity:
    if units.parse(units.legacy_replacement(q.unit) or q.unit).vector not in _FLOWS:
        raise ValueError(f"{q.unit!r} is not a mass, molar or volume flow")
    return q


#: A quantity that is a mass, molar or volume flow.
Flow = Annotated[Quantity, AfterValidator(_flow)]


def _component_ids(values: Any, what: str) -> None:
    for value in values:
        if not re.fullmatch(ID_PATTERN, value):
            raise ValueError(f"{what}: {value!r} is not a component id ({ID_PATTERN})")


def _model_ids(values: Any, what: str) -> None:
    for value in values:
        if not re.fullmatch(MODEL_ID, value):
            raise ValueError(f"{what} {value!r} is not a process model id")


class Section(Strict):
    """A section; its provenance and status are the defaults for the quantities in it."""

    provenance: Provenance | None = None
    status: Status | None = None
    source: str | None = None
    note: str | None = None


# --- Thermodynamic method --------------------------------------------------------------------


class CapeOpenPackage(Strict):
    """A CAPE-OPEN Thermo property package that provides the method, where a simulator loads it
    through CAPE-OPEN instead of its own package. Optional: the method stays the source."""

    package: str = meta(standard="CAPE-OPEN Thermo 1.1", description="The property package's name, as its manager lists it.")
    manager: str | None = meta(default=None, standard="CAPE-OPEN Thermo 1.1", description="The property package manager (its name).")
    prog_id: str | None = meta(default=None, standard="CAPE-OPEN (COM ProgID)", description="ProgID of the manager or the package.")
    clsid: str | None = meta(
        default=None, standard="CAPE-OPEN (COM CLSID)", pattern=r"^\{?[0-9A-Fa-f]{8}-([0-9A-Fa-f]{4}-){3}[0-9A-Fa-f]{12}\}?$"
    )
    thermo_version: Literal["1.0", "1.1"] = meta(default="1.1", standard="CAPE-OPEN Thermo")


class InteractionParameter(Strict):
    """A binary interaction parameter of the method's equation of state, where the package's own
    value is not the one to use."""

    components: list[Id] = meta(of=_COMPONENTS, min_length=2, max_length=2, description="The two component ids.")
    kij: quantity("dimensionless") = meta(description="The same in both orders.")  # type: ignore[valid-type]

    @field_validator("components")
    @classmethod
    def _two(cls, value: list[str]) -> list[str]:
        if value[0] == value[1]:
            raise ValueError("a binary parameter needs two different components")
        return value


class MethodSelection(Strict):
    """Why this method: the facts a selection rule takes (pressure, polarity, electrolytes, ...),
    and the reason a method the rule does not recommend is used anyway."""

    facts: dict[str, Quantity | bool | float | int | str] = meta(default_factory=dict, description="A value with a unit is a quantity, e.g. pressure_max: {value: 31, unit: bar{a}}.")
    substitution: str | None = meta(default=None, description="Why the method is used although the selection did not recommend it, and who accepted it.")


class PropertyMethod(Section):
    """The thermodynamic method the simulation uses."""

    model: str = meta(description="The thermodynamic model, e.g. Peng-Robinson, NRTL, IAPWS-95.")
    package: str | None = meta(default=None, description="The simulator's property package name, e.g. 'Peng-Robinson (PR)'.")
    phase_models: dict[str, str] = meta(default_factory=dict, description="Per property (vle, liquid_density, enthalpy, ...) the model used.")
    compounds: dict[str, str] = meta(
        default_factory=dict, description="Component id (of the plant's component list) -> the simulator's compound name, where the CAS number does not find it."
    )
    interaction_parameters: list[InteractionParameter] = Field(default_factory=list)
    selection: MethodSelection | None = None
    cape_open: CapeOpenPackage | None = meta(default=None, standard="CAPE-OPEN Thermo 1.1")

    @model_validator(mode="after")
    def _pairs(self) -> PropertyMethod:
        _component_ids(self.compounds, "compounds")
        seen: set[frozenset[str]] = set()
        for parameter in self.interaction_parameters:
            pair = frozenset(parameter.components)
            if pair in seen:
                raise ValueError(f"interaction_parameters: {' / '.join(sorted(pair))} appears twice")
            seen.add(pair)
        return self


# --- Cases -----------------------------------------------------------------------------------


class Case(Strict):
    """An operating or design case: the operating point a value or a simulation run belongs to
    (a quantity names it in ``case``)."""

    id: Id
    description: str | None = None
    kind: Literal["design", "operating", "turndown", "start-up", "upset", "other"] | None = None
    default: bool = meta(default=False, description="The case a value without `case` belongs to.")
    capacity: Quantity | Ref | None = meta(default=None, description="The case's rate, e.g. {value: 500, unit: t/d}, or a reference to the design basis.")
    provenance: Provenance | None = None
    source: str | None = None


# --- Specifications per process step -----------------------------------------------------------

_PORT = "A port id of the step in the process model."


class FlowSpec(Section):
    flow: Flow = meta(description="A mass, molar or volume flow.")


class SideDraw(Section):
    stage: int = Field(ge=1)
    phase: Literal["liquid", "vapor"]
    flow: Flow = meta(description="A mass, molar or volume flow.")


class HeatIntegration(Strict):
    condenser_of: str = meta(of=_STEPS, pattern=MODEL_ID, description="The column whose condenser is this column's reboiler.")


class StepSpec(Section):
    """What a process step's model fixes. The step is the key, an id of the process model; port
    keys name the step's ports. Every value is a quantity; counts (stages) are integers."""

    unit: str | None = meta(default=None, description="The simulator's unit model where the DEXPI class does not say it: heater, expander, component_separator, ...")
    outlet_pressure: quantity("pressure") | None = None  # type: ignore[valid-type]
    outlet_temperature: quantity("temperature") | None = None  # type: ignore[valid-type]
    pressure_drop: quantity("pressure_difference") | None = None  # type: ignore[valid-type]
    duty: quantity("power") | None = None  # type: ignore[valid-type]
    efficiency: quantity("dimensionless") | None = meta(default=None, description="Isentropic, of a compressor, pump or expander.")  # type: ignore[valid-type]
    drive_efficiency: quantity("dimensionless") | None = None  # type: ignore[valid-type]
    stages: int | None = meta(default=None, ge=1, description="Column stages, or compressor stages with intercooling.")
    min_approach: quantity("temperature_difference") | None = None  # type: ignore[valid-type]
    outlet_temperatures: dict[str, quantity("temperature")] = meta(default_factory=dict, description=f"Per side, keyed by its inlet port (or the outlet of a single-outlet step). {_PORT}")  # type: ignore[valid-type]
    pressure_drops: dict[str, quantity("pressure_difference")] = meta(default_factory=dict, description=f"Per inlet port. {_PORT}")  # type: ignore[valid-type]
    pairs: dict[str, str] = meta(default_factory=dict, description="Exchanger: inlet port -> its outlet port.")
    split: dict[str, quantity("dimensionless")] = meta(default_factory=dict, description="Splitter: outlet port -> its share of the inlet.")  # type: ignore[valid-type]
    recoveries: dict[str, quantity("dimensionless")] = meta(  # type: ignore[valid-type]
        default_factory=dict, of=_COMPONENTS, description="Component separator: component id -> the share leaving by recovery_outlet."
    )
    recovery_outlet: str | None = meta(default=None, description=_PORT)
    feed_stage: int | None = Field(default=None, ge=1)
    feed_stages: dict[str, int] = meta(default_factory=dict, description="Column: inlet port -> stage.")
    condenser: Literal["total", "partial", "none"] | None = None
    reboiler: bool | None = None
    condenser_pressure: quantity("pressure") | None = None  # type: ignore[valid-type]
    reboiler_pressure: quantity("pressure") | None = None  # type: ignore[valid-type]
    reflux_ratio: quantity("dimensionless") | None = meta(default=None, description="Actual, L/D.")  # type: ignore[valid-type]
    vapor_flow: Flow | None = meta(default=None, description="Partial condenser: the vapour product's flow.")
    condenser_spec: FlowSpec | None = None
    reboiler_spec: FlowSpec | None = None
    side_draws: dict[str, SideDraw] = meta(default_factory=dict, description="Column: outlet port -> its draw.")
    heat_integration: HeatIntegration | None = None
    basis_source: str | None = meta(default=None, description="Where a specified unit's figures (recoveries) come from.")
    operating_basis: str | None = meta(default=None, description="The conditions the figures hold for.")

    @model_validator(mode="after")
    def _shares(self) -> StepSpec:
        for name in ("split", "recoveries"):
            for key, q in getattr(self, name).items():
                if isinstance(q.value, float) and not 0 <= (q.value / 100 if q.unit == "%" else q.value) <= 1:
                    raise ValueError(f"{name}.{key}: a share lies between 0 and 1")
        _component_ids(self.recoveries, "recoveries")
        if self.recoveries and self.recovery_outlet is None:
            raise ValueError("recoveries need recovery_outlet, the port they leave by")
        unknown = set(self.pairs.values()) & set(self.pairs)
        if unknown:
            raise ValueError(f"pairs: {', '.join(sorted(unknown))} is both an inlet and an outlet")
        _model_ids([*self.outlet_temperatures, *self.pressure_drops, *self.pairs, *self.pairs.values(), *self.split,
                    *self.feed_stages, *self.side_draws, *([self.recovery_outlet] if self.recovery_outlet else [])], "port")
        return self


# --- Tears and convergence ---------------------------------------------------------------------


class Guess(Section):
    """A tear stream's first guess: never a stream value."""

    temperature: quantity("temperature") | None = None  # type: ignore[valid-type]
    pressure: quantity("pressure") | None = None  # type: ignore[valid-type]
    flow: Flow | None = meta(default=None, description="A mass, molar or volume flow.")
    composition: Composition | None = None


class ConvergenceTolerance(Strict):
    """``|x_new - x| <= abs + rel * |x|`` per component flow of every tear stream."""

    abs: Flow | None = meta(default=None, description="A mass or molar flow.")
    rel: float | None = Field(default=None, ge=0)


class Convergence(Strict):
    """How the torn loops are converged."""

    method: Literal["substitution", "wegstein", "broyden", "newton"] = "wegstein"
    max_iterations: int = Field(default=100, ge=1)
    damping: float | None = meta(default=None, gt=0, le=1, description="Substitution: the share of the step to the new iterate taken.")
    tolerance: ConvergenceTolerance | None = None


# --- PaC 0.1 sections: material states and reactions ----------------------------------------------


_Temperature = quantity("temperature")
_Pressure = quantity("pressure")


class MaterialStateData(Section):
    """What a material state of the process model holds where no stream gives it (PaC 0.1). A
    list holds one value per scope, e.g. ``scope: operating`` and ``scope: design``."""

    Temperature: _Temperature | list[_Temperature | Ref] | Ref | None = meta(default=None, standard="pac-process profile (PaC.Temperature)")  # type: ignore[valid-type]
    Pressure: _Pressure | list[_Pressure | Ref] | Ref | None = meta(default=None, standard="pac-process profile (PaC.Pressure)")  # type: ignore[valid-type]
    MeanHeatCapacity: quantity("specific_heat_capacity") | None = meta(default=None, standard="pac-process profile (PaC.MeanHeatCapacity)")  # type: ignore[valid-type]


class CatalystData(Strict):
    MaterialReference: Id = meta(of=["design_basis#MaterialDefinition[*]"], standard="pac-process profile (PaC.MaterialReference)")
    Amount: quantity("mass") | None = meta(default=None, standard="pac-process profile (PaC.Amount)")  # type: ignore[valid-type]


class StoichiometryData(Strict):
    """Per component id its coefficient: negative consumed, positive formed."""

    basis: Literal["mole", "mass"] = "mole"
    coefficients: dict[str, float] = meta(of=_COMPONENTS, description="Component id -> coefficient.")


class Reaction(Section):
    """A reaction of a reacting step (DEXPI ReactingChemicals), after PaC 0.1."""

    id: Id
    Description: str | None = meta(default=None, standard="pac-process profile (PaC.Description)")
    Stoichiometry: StoichiometryData | None = meta(default=None, standard="pac-process profile (PaC.Stoichiometry)")
    key_component: Id | None = meta(default=None, of=_COMPONENTS, description="The component Conversion refers to.")
    Conversion: quantity("dimensionless") | None = meta(default=None, standard="pac-process profile (PaC.Conversion)")  # type: ignore[valid-type]
    ReactedAmount: Flow | None = meta(default=None, standard="pac-process profile (PaC.ReactedAmount)", description="A mass or molar flow.")
    HeatOfReaction: quantity("molar_energy") | None = meta(default=None, standard="pac-process profile (PaC.HeatOfReaction)")  # type: ignore[valid-type]
    Catalyst: CatalystData | None = meta(default=None, standard="pac-process profile (PaC.Catalyst)")

    @model_validator(mode="after")
    def _key(self) -> Reaction:
        if self.Stoichiometry:
            _component_ids(self.Stoichiometry.coefficients, "Stoichiometry")
        if self.Conversion is not None and self.key_component is None:
            raise ValueError("Conversion needs key_component, the component it refers to")
        if self.key_component and self.Stoichiometry and self.key_component not in self.Stoichiometry.coefficients:
            raise ValueError(f"key_component {self.key_component!r} is not in the stoichiometry")
        return self


# --- The document ------------------------------------------------------------------------------


class SimulationBasis(Document):
    """A plant's simulation basis (``simulation-basis.yaml``), profile ``pac-process``."""

    schema_: Literal["pac/simulation-basis/0.2"] = Field(alias="schema")
    description: str | None = None
    simulator: str | None = meta(default=None, description="The simulator the basis was written for, e.g. dwsim, aspen-plus, idaes; any CAPE-OPEN simulator reads the same basis.")
    property_method: PropertyMethod | None = meta(default=None, standard="pac-process profile; CAPE-OPEN Thermo 1.1 for cape_open")
    cases: list[Case] = meta(default_factory=list, standard="pac-process profile")
    specs: dict[str, StepSpec] = meta(default_factory=dict, of=_STEPS, standard="pac-process profile (by the process model's ProcessSteps ids)")
    exclude: list[str] = meta(standard="pac-process profile", default_factory=list, of=_STEPS, description="Steps left out of the simulation: streams from them are feeds, streams into them products.")
    tear_streams: list[str] = meta(default_factory=list, of=_STREAMS, standard="pac-process profile (by the process model's stream ids)")
    guesses: dict[str, Guess] = meta(standard="pac-process profile", default_factory=dict, of=_STREAMS, description="Tear stream id -> its first guess.")
    convergence: Convergence | None = meta(default=None, standard="pac-process profile")
    min_approach: quantity("temperature_difference") | None = meta(standard="pac-process profile", default=None, description="The least temperature difference every simulated exchanger is checked against; a step's own overrides it.")  # type: ignore[valid-type]
    material_states: dict[str, MaterialStateData] = meta(default_factory=dict, of=_STATES, standard="pac-process profile (by the process model's MaterialStates ids)")
    reactions: dict[str, list[Reaction]] = meta(default_factory=dict, of=_STEPS, standard="pac-process profile (by the process model's ReactingChemicals step ids)")

    @field_validator("profiles")
    @classmethod
    def _profile(cls, value: list[str]) -> list[str]:
        for profile in value:
            if profile.startswith("pac-process") and profile not in PROFILES:
                raise ValueError(f"{profile!r}: this format follows {' or '.join(PROFILES)}")
        return value

    @model_validator(mode="after")
    def _consistent(self) -> SimulationBasis:
        _model_ids([*self.specs, *self.exclude, *self.material_states, *self.reactions], "step or state")
        _model_ids([*self.tear_streams, *self.guesses], "stream")
        ids = [c.id for c in self.cases]
        if len(set(ids)) != len(ids):
            raise ValueError("cases: a case id appears twice")
        if sum(c.default for c in self.cases) > 1:
            raise ValueError("cases: more than one default case")
        if len(set(self.tear_streams)) != len(self.tear_streams):
            raise ValueError("tear_streams: a stream appears twice")
        if stray := sorted(set(self.guesses) - set(self.tear_streams)):
            raise ValueError(f"guesses for {', '.join(stray)}, which is not a tear stream")
        if both := sorted(set(self.exclude) & set(self.specs)):
            raise ValueError(f"{', '.join(both)} is excluded and has specs")
        for step, reactions in self.reactions.items():
            if len({r.id for r in reactions}) != len(reactions):
                raise ValueError(f"reactions.{step}: a reaction id appears twice")
        if self.cases:
            known = set(ids)
            for case in sorted(_quantity_cases(self) - known):
                raise ValueError(f"a value names case {case!r}, which is not in cases")
        return self


def _quantity_cases(node: Any) -> set[str]:
    """The ``case`` of every quantity under ``node``."""
    from pydantic import BaseModel

    if isinstance(node, Quantity):
        return {node.case} if node.case else set()
    found: set[str] = set()
    if isinstance(node, BaseModel):
        for name in type(node).model_fields:
            found |= _quantity_cases(getattr(node, name))
    elif isinstance(node, dict):
        for value in node.values():
            found |= _quantity_cases(value)
    elif isinstance(node, list):
        for value in node:
            found |= _quantity_cases(value)
    return found


FORMATS = {"simulation-basis": {"0.2": SimulationBasis}}
