"""``pac/hazop/0.3``: one linked scenario model, and the HAZOP, LOPA and bow-tie views of it.

The joint plan's decision for safety: a study is stored once, as linked records (node, deviation,
scenario with its cause and consequence, safeguard or independent protection layer, SIF,
recommendation), and the HAZOP worksheet, the LOPA table and the bow-tie are generated from it,
never kept as separate files. The worksheet rows are the form commercial PHA tools exchange (node,
deviation, cause, consequence, safeguard, recommendation); :func:`worksheet_csv` writes them.

Names follow Plant as Code's ``hazop`` 0.2 (nodes, deviations with node, parameter, guide_word,
not_credible) and its ``lopa`` 0.2, which 0.3 absorbs (tolerable_frequency, scenarios with
initiating_event, conditional_modifiers, independent_protection_layers, sif and the derived
result; sifs with their SIL); PaC's hazop and lopa overlays, CC BY 4.0. The concepts are IEC
61882's (node, design intent, guide word, parameter, deviation), CCPS LOPA's (initiating event
frequency, conditional modifier, IPL with its PFD, tolerable frequency) and IEC 61511's
(safety instrumented function, SIL); names only.

The mitigated frequency and every risk band are derived (:func:`lopa_result`,
:meth:`RiskMatrix.band`) and refused in a source file.
"""

from __future__ import annotations

import csv
import io
import math
from dataclasses import dataclass, field
from typing import Annotated, Any, Literal

from pydantic import BeforeValidator, Field, model_validator

from . import units
from .core import TBD, Id, Quantity, Ref, Status, Strict, meta, quantity
from .documents import Document
from .safety import Code, IdKey, Tag, known, unique

_IEC61882 = "IEC 61882 concepts"
_LOPA = "CCPS LOPA concepts; IEC 61511-3 annex"
_IEC61511 = "IEC 61511-1 concepts"


def _guide_word(value: Any) -> Any:
    return "no" if value is False else value  # YAML 1.1 reads an unquoted no as false


#: IEC 61882's guide words, in their usual spelling.
GuideWord = Annotated[
    Literal["no", "more", "less", "as-well-as", "part-of", "reverse", "other-than", "early", "late", "before", "after"],
    BeforeValidator(_guide_word),
]


def _listed(value: Any) -> Any:
    return [value] if isinstance(value, str) else value


#: One tag, or a list of them.
Tags = Annotated[list[Tag], BeforeValidator(_listed)]


# ---------------------------------------------------------------------------- the risk matrix


class Category(Strict):
    id: Id
    title: str


class FrequencyBand(Strict):
    """A likelihood level's band of frequencies: from ``min`` up to ``max``; one may be open."""

    min: quantity("frequency") | None = None  # type: ignore[valid-type]
    max: quantity("frequency") | None = None  # type: ignore[valid-type]

    @model_validator(mode="after")
    def _edges(self) -> FrequencyBand:
        if self.min is None and self.max is None:
            raise ValueError("a frequency band needs min, max or both")
        low, high = (per_year(q) if q is not None else None for q in (self.min, self.max))
        if low is not None and high is not None and low > high:
            raise ValueError("min is above max")
        return self


class Level(Strict):
    """A severity or likelihood level of the owner's matrix."""

    code: Code
    title: str
    description: str | None = None
    descriptions: dict[IdKey, str] = meta(default_factory=dict, description="Per category id, what the level means.")
    frequency: FrequencyBand | None = meta(default=None, description="A likelihood level's frequencies.")


class Band(Strict):
    code: Code
    title: str
    description: str | None = None
    requires_action: bool = meta(default=False, description="The owner's policy asks for a recommendation in this band.")


class RiskMatrix(Strict):
    """The plant's risk matrix, as the owner writes it (IEC 61882 leaves the criteria to the
    organisation). Levels and bands are listed from the least to the most: severity least severe
    first, likelihood least likely first, bands lowest risk first."""

    title: str | None = None
    source: str | None = None
    categories: list[Category] = Field(min_length=1)
    severity: list[Level] = Field(min_length=1)
    likelihood: list[Level] = Field(min_length=1)
    bands: list[Band] = Field(min_length=1)
    cells: dict[Code, dict[Code, Code]] = meta(description="severity code -> likelihood code -> band code, for every pair.")
    notes: str | None = None

    @model_validator(mode="after")
    def _complete(self) -> RiskMatrix:
        unique(self.categories, "id", "categories")
        severity = unique(self.severity, "code", "severity")
        likelihood = unique(self.likelihood, "code", "likelihood")
        bands = unique(self.bands, "code", "bands")
        if set(self.cells) != severity:
            raise ValueError(f"cells: rows {sorted(self.cells)} are not the severity codes {sorted(severity)}")
        for code, row in self.cells.items():
            if set(row) != likelihood:
                raise ValueError(f"cells.{code}: columns {sorted(row)} are not the likelihood codes {sorted(likelihood)}")
            known(row.values(), bands, "band", f"cells.{code}")
        return self

    def band(self, severity: str, likelihood: str) -> str:
        """The band of a severity and a likelihood code."""
        return self.cells[severity][likelihood]


class Rating(Strict):
    """One rating of a scenario in one category of the matrix."""

    category: Id = meta(of=["hazop#risk_matrix.categories[*]"])
    severity: Code
    likelihood: Code
    basis: str | None = meta(default=None, description="Why: the evidence and the safeguards credited.")
    band: Code | None = meta(mode="derived", description="Looked up in the matrix; never written.")


class Risk(Strict):
    initial: list[Rating] = meta(default_factory=list, description="Before any safeguard is credited: the cause's likelihood.")
    residual: list[Rating] = meta(default_factory=list, description="With the safeguards the scenario names.")


# ---------------------------------------------------------------------------- the study


class Mode(Strict):
    id: Id
    title: str
    description: str | None = None


class Node(Strict):
    id: Id
    title: str
    design_intent: str = meta(standard=_IEC61882)
    equipment: Tags = meta(default_factory=list, description="The tags of the node's equipment and instruments.")
    lines: Tags = meta(default_factory=list, description="The line numbers of the node.")
    modes: list[Id] = meta(default_factory=list, of=["hazop#modes[*]"])
    status: Status | None = None
    notes: str | None = None


class Deviation(Strict):
    id: Id
    node: Id = meta(of=["hazop#nodes[*]"])
    guide_word: GuideWord = meta(standard=_IEC61882)
    parameter: str = meta(standard=_IEC61882, description="flow, pressure, temperature, level, composition, speed, ...")
    description: str | None = None
    not_credible: str | None = meta(default=None, description="Why the deviation has no credible cause (then no scenarios).")
    status: Status | None = None
    notes: str | None = None


class InitiatingEvent(Strict):
    cause: str | None = meta(default=None, description="Only where it differs from the scenario's cause.")
    frequency: quantity("frequency") = meta(standard=_LOPA)  # type: ignore[valid-type]


class ProtectionLayer(Strict):
    """A safeguard credited as an independent protection layer, with its probability of failure
    on demand in this scenario."""

    safeguard: Id = meta(of=["hazop#safeguards[*]"])
    pfd: quantity("dimensionless") = meta(standard=_LOPA)  # type: ignore[valid-type]
    basis: str | None = None

    @model_validator(mode="after")
    def _probability(self) -> ProtectionLayer:
        if self.pfd.value != TBD and not 0 < fraction(self.pfd) <= 1:  # type: ignore[operator]
            raise ValueError(f"pfd {self.pfd.value} is not a probability in (0, 1]")
        return self


class Scenario(Strict):
    """One cause and one consequence of a deviation: a worksheet row, a LOPA row, a path of the
    bow-tie."""

    id: Id
    deviation: Id = meta(of=["hazop#deviations[*]"])
    cause: str = meta(standard=_IEC61882)
    consequence: str = meta(standard=_IEC61882)
    plant: Tags = meta(default_factory=list, description="Tags of the plant objects the scenario involves.")
    modes: list[Id] = meta(default_factory=list, of=["hazop#modes[*]"])
    safeguards: list[Id] = meta(default_factory=list, of=["hazop#safeguards[*]"])
    recommendations: list[Id] = meta(default_factory=list, of=["hazop#recommendations[*]"])
    risk: Risk | None = None
    category: Id | None = meta(default=None, of=["hazop#risk_matrix.categories[*]"], description="The LOPA's category, for its target.")
    severity: Code | None = meta(default=None, standard=_LOPA, description="The LOPA's severity code, for its target.")
    initiating_event: InitiatingEvent | None = meta(default=None, standard=_LOPA)
    conditional_modifiers: dict[IdKey, quantity("dimensionless")] = meta(  # type: ignore[valid-type]
        default_factory=dict, standard=_LOPA, description="Probability of ignition, of presence, ..., each a fraction."
    )
    independent_protection_layers: list[ProtectionLayer] = meta(default_factory=list, standard=_LOPA)
    sif: Id | None = meta(default=None, of=["hazop#sifs[*]"], description="The SIF whose SIL this scenario sets.")
    target_frequency: quantity("frequency") | None = meta(  # type: ignore[valid-type]
        default=None, standard=_LOPA, description="Only where it is not tolerable_frequency[category][severity]."
    )
    result: Any = meta(mode="derived", description="The mitigated frequency, the gap and the required SIL (lopa_result).")
    status: Status | None = None
    notes: str | None = None

    @model_validator(mode="after")
    def _lopa(self) -> Scenario:
        for name, p in self.conditional_modifiers.items():
            if p.value != TBD and not 0 < fraction(p) <= 1:  # type: ignore[operator]
                raise ValueError(f"conditional_modifiers.{name}: {p.value} is not a probability in (0, 1]")
        if (self.conditional_modifiers or self.independent_protection_layers or self.sif) and self.initiating_event is None:
            raise ValueError("a LOPA scenario (modifiers, protection layers or sif) needs its initiating_event")
        return self


class Safeguard(Strict):
    id: Id
    title: str
    kind: Literal["control", "alarm", "interlock", "sif", "relief", "check_valve", "mechanical", "procedure", "other"]
    plant: Tags = meta(default_factory=list, description="Tags of the instruments, valves and equipment it consists of.")
    sif: Id | None = meta(default=None, of=["hazop#sifs[*]"], description="A kind sif safeguard's function.")
    barrier: Literal["prevention", "mitigation"] = meta(
        default="mitigation", description="Bow-tie side: prevention stops the cause becoming the deviation; mitigation acts once it exists."
    )
    status: Status | None = None
    notes: str | None = None

    @model_validator(mode="after")
    def _sif(self) -> Safeguard:
        if (self.kind == "sif") != (self.sif is not None):
            raise ValueError("a safeguard of kind sif names its sif, and only it does")
        return self


#: Lowest PFD a SIL allows to be credited (IEC 61511-1 low demand bands).
SIL_PFD_MIN = {1: 1e-2, 2: 1e-3, 3: 1e-4, 4: 1e-5}


class Sif(Strict):
    """A safety instrumented function and its SIL (IEC 61511). Its sensors, logic and final
    elements are the cause and effect's function it names."""

    id: Id
    title: str
    number: Code | None = meta(default=None, description="The C&E number on the drawings, e.g. I-11.")
    function: Ref | None = meta(default=None, mode="ref", description="The cause and effect function, cause_effect#functions[<key>].")
    sil: Literal[1, 2, 3, 4] = meta(standard=_IEC61511, description="The SIL allocated.")
    demand_mode: Literal["low", "high", "continuous"] | None = meta(default=None, standard=_IEC61511)
    pfd_avg: quantity("dimensionless") | None = meta(default=None, standard=_IEC61511, description="From the SIL verification.")  # type: ignore[valid-type]
    notes: str | None = None


class Recommendation(Strict):
    id: Id
    text: str
    owner: str | None = None
    state: Literal["proposed", "open", "closed", "rejected"] = "proposed"
    response: str | None = None


_OPEN = "Not modelled in 0.3; accepted as written."


class Hazop(Document):
    """A hazard study (``hazop.yaml``): the linked scenario model."""

    schema_: Literal["pac/hazop/0.3"] = Field(alias="schema")
    title: str | None = None
    scope: str | None = None
    risk_matrix: RiskMatrix | None = meta(default=None, description="The owner's matrix (PaC 0.2's severity section).")
    tolerable_frequency: dict[IdKey, dict[Code, quantity("frequency")]] = meta(  # type: ignore[valid-type]
        default_factory=dict, standard=_LOPA, description="category -> severity code -> the owner's tolerable frequency."
    )
    modes: list[Mode] = meta(default_factory=list, description="Operating modes the study covers.")
    nodes: list[Node] = meta(default_factory=list, standard=_IEC61882)
    deviations: list[Deviation] = meta(default_factory=list, standard=_IEC61882)
    scenarios: list[Scenario] = meta(default_factory=list, standard=f"{_IEC61882}; {_LOPA}")
    safeguards: list[Safeguard] = meta(default_factory=list, standard=_IEC61882)
    sifs: list[Sif] = meta(default_factory=list, standard=_IEC61511)
    recommendations: list[Recommendation] = meta(default_factory=list, standard=_IEC61882)
    obsolete: Any = meta(default=None, description=_OPEN)

    @model_validator(mode="after")
    def _links(self) -> Hazop:
        modes = unique(self.modes, "id", "modes")
        nodes = unique(self.nodes, "id", "nodes")
        deviations = unique(self.deviations, "id", "deviations")
        unique(self.scenarios, "id", "scenarios")
        safeguards = {s.id: s for s in self.safeguards}
        unique(self.safeguards, "id", "safeguards")
        sifs = {s.id: s for s in self.sifs}
        unique(self.sifs, "id", "sifs")
        recommendations = unique(self.recommendations, "id", "recommendations")
        for node in self.nodes:
            known(node.modes, modes, "mode", f"nodes[{node.id}]")
        for deviation in self.deviations:
            known([deviation.node], nodes, "node", f"deviations[{deviation.id}]")
        for safeguard in self.safeguards:
            known([safeguard.sif] if safeguard.sif else [], set(sifs), "sif", f"safeguards[{safeguard.id}]")
        matrix = self.risk_matrix
        for category, row in self.tolerable_frequency.items():
            if matrix:
                known([category], {c.id for c in matrix.categories}, "category", "tolerable_frequency")
                known(row, {s.code for s in matrix.severity}, "severity", f"tolerable_frequency.{category}")
        for s in self.scenarios:
            where = f"scenarios[{s.id}]"
            known([s.deviation], deviations, "deviation", where)
            known(s.modes, modes, "mode", where)
            known(s.safeguards, set(safeguards), "safeguard", where)
            known(s.recommendations, recommendations, "recommendation", where)
            known([s.sif] if s.sif else [], set(sifs), "sif", where)
            for layer in s.independent_protection_layers:
                known([layer.safeguard], set(safeguards), "safeguard", f"{where}.independent_protection_layers")
                sif = sifs.get(safeguards[layer.safeguard].sif or "")
                if sif and layer.pfd.value != TBD and fraction(layer.pfd) < SIL_PFD_MIN[sif.sil] * (1 - 1e-9):  # type: ignore[operator]
                    raise ValueError(f"{where}: {layer.safeguard} credits PFD {layer.pfd.value}, below what SIL {sif.sil} allows ({SIL_PFD_MIN[sif.sil]:g})")
            ratings = [*s.risk.initial, *s.risk.residual] if s.risk else []
            if (ratings or s.severity) and matrix is None:
                raise ValueError(f"{where}: rated, but the study has no risk_matrix")
            if matrix:
                categories, severity, likelihood = {c.id for c in matrix.categories}, {x.code for x in matrix.severity}, {x.code for x in matrix.likelihood}
                for r in ratings:
                    known([r.category], categories, "category", where)
                    known([r.severity], severity, "severity", where)
                    known([r.likelihood], likelihood, "likelihood", where)
                known([s.category] if s.category else [], categories, "category", where)
                known([s.severity] if s.severity else [], severity, "severity", where)
            if s.initiating_event and s.target_frequency is None:
                target = self.tolerable_frequency.get(s.category or "", {}).get(s.severity or "")
                if target is None:
                    raise ValueError(f"{where}: no target: give target_frequency, or category and severity with a tolerable_frequency")
        return self


FORMATS = {"hazop": {"0.3": Hazop}}


# ---------------------------------------------------------------------------- views


def per_year(q: Quantity) -> float | None:
    """A frequency in 1/a, or None for TBD."""
    if q.value == TBD:
        return None
    unit = units.parse(units.legacy_replacement(q.unit) or q.unit)
    return unit.to_si(float(q.value)) * units.ATOMS["a"].factor


def fraction(q: Quantity) -> float | None:
    """A dimensionless quantity as a fraction (``%`` read as 1/100), or None for TBD."""
    if q.value == TBD:
        return None
    return units.parse(units.legacy_replacement(q.unit) or q.unit).to_si(float(q.value))


def _scenario(study: Hazop, scenario: str | Scenario) -> Scenario:
    if isinstance(scenario, Scenario):
        return scenario
    for s in study.scenarios:
        if s.id == scenario:
            return s
    raise KeyError(f"no scenario {scenario!r}")


@dataclass(frozen=True)
class LopaResult:
    """What a LOPA row derives; frequencies per year, None where an input is TBD."""

    mitigated_frequency: float | None
    target_frequency: float | None
    ratio: float | None  # mitigated / target: at most 1 meets the target
    required_rrf: float | None  # of the scenario's SIF: its frequency without the SIF / target
    required_sil: str | None  # "none", "a" (RRF up to 10), "1".."4", "b" (beyond SIL 4)

    @property
    def meets_target(self) -> bool | None:
        """Whether the mitigated frequency is at or below the target (to rounding)."""
        return None if self.ratio is None else self.ratio <= 1 + 1e-9


def required_sil(rrf: float) -> str:
    """The SIL band of a risk reduction factor (IEC 61511-1: SIL n for RRF 10^n up to 10^(n+1))."""
    if rrf <= 1 + 1e-9:
        return "none"
    band = math.floor(round(math.log10(rrf), 9))
    return "a" if band < 1 else "b" if band > 4 else str(band)


def target_frequency(study: Hazop, scenario: str | Scenario) -> float | None:
    s = _scenario(study, scenario)
    q = s.target_frequency or study.tolerable_frequency.get(s.category or "", {}).get(s.severity or "")
    return per_year(q) if q is not None else None


def lopa_result(study: Hazop, scenario: str | Scenario) -> LopaResult | None:
    """The derived LOPA values of a scenario, or None for a scenario without an initiating event:
    mitigated frequency = initiating frequency x every conditional modifier x every IPL's PFD."""
    s = _scenario(study, scenario)
    if s.initiating_event is None:
        return None
    sif_safeguards = {g.id for g in study.safeguards if s.sif and g.sif == s.sif}
    factors = [per_year(s.initiating_event.frequency), *(fraction(p) for p in s.conditional_modifiers.values())]
    layers = [(layer.safeguard in sif_safeguards, fraction(layer.pfd)) for layer in s.independent_protection_layers]
    target = target_frequency(study, s)
    if any(f is None for f in factors) or any(p is None for _, p in layers):
        return LopaResult(None, target, None, None, None)
    without_sif = math.prod(factors)  # type: ignore[arg-type]
    without_sif *= math.prod(p for is_sif, p in layers if not is_sif)  # type: ignore[misc]
    mitigated = without_sif * math.prod(p for is_sif, p in layers if is_sif)  # type: ignore[misc]
    ratio = mitigated / target if target else None
    rrf = without_sif / target if (target and s.sif) else None
    return LopaResult(mitigated, target, ratio, rrf, required_sil(rrf) if rrf is not None else None)


def mitigated_frequency(study: Hazop, scenario: str | Scenario) -> float | None:
    """A scenario's mitigated event frequency per year (derived, never written)."""
    result = lopa_result(study, scenario)
    return result.mitigated_frequency if result else None


def rating_band(study: Hazop, rating: Rating) -> str | None:
    """A rating's band, from the study's matrix."""
    return study.risk_matrix.band(rating.severity, rating.likelihood) if study.risk_matrix else None


#: The worksheet columns: the six PHA tools exchange, then the ranking and the ids.
WORKSHEET_COLUMNS = (
    "node", "deviation", "cause", "consequence", "safeguards", "recommendations",
    "risk_initial", "risk_residual", "node_id", "deviation_id", "scenario_id",
)


@dataclass(frozen=True)
class WorksheetRow:
    node: str
    deviation: str
    cause: str
    consequence: str
    safeguards: tuple[str, ...]
    recommendations: tuple[str, ...]
    risk_initial: tuple[str, ...]
    risk_residual: tuple[str, ...]
    node_id: str
    deviation_id: str
    scenario_id: str | None


def _deviation_text(d: Deviation) -> str:
    text = f"{d.guide_word.replace('-', ' ').capitalize()} {d.parameter}"
    return f"{text}: {d.description}" if d.description else text


def _ratings(study: Hazop, ratings: list[Rating]) -> tuple[str, ...]:
    return tuple(f"{r.category} {r.severity}/{r.likelihood} {rating_band(study, r) or ''}".rstrip() for r in ratings)


def worksheet_rows(study: Hazop) -> list[WorksheetRow]:
    """The HAZOP worksheet: one row per scenario, in node and deviation order; a deviation with
    no scenario gets one row that says why (not_credible)."""
    safeguards = {g.id: g for g in study.safeguards}
    recommendations = {r.id: r for r in study.recommendations}
    rows = []
    for node in study.nodes:
        for d in (d for d in study.deviations if d.node == node.id):
            scenarios = [s for s in study.scenarios if s.deviation == d.id]
            if not scenarios:
                rows.append(WorksheetRow(node.title, _deviation_text(d), "", f"Not credible: {d.not_credible}" if d.not_credible else "",
                                         (), (), (), (), node.id, d.id, None))
            for s in scenarios:
                credited = [layer.safeguard for layer in s.independent_protection_layers]
                ids = list(dict.fromkeys([*s.safeguards, *credited]))
                rows.append(WorksheetRow(
                    node.title, _deviation_text(d), s.cause, s.consequence,
                    tuple(safeguards[i].title for i in ids),
                    tuple(recommendations[i].text for i in s.recommendations),
                    _ratings(study, s.risk.initial) if s.risk else (),
                    _ratings(study, s.risk.residual) if s.risk else (),
                    node.id, d.id, s.id,
                ))
    return rows


def worksheet_csv(study: Hazop) -> str:
    """The worksheet rows as CSV (RFC 4180, a header row); list cells are joined by newlines."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\r\n")
    writer.writerow(WORKSHEET_COLUMNS)
    for row in worksheet_rows(study):
        writer.writerow(["\n".join(v) if isinstance(v, tuple) else ("" if v is None else v) for v in (getattr(row, c) for c in WORKSHEET_COLUMNS)])
    return out.getvalue()


@dataclass(frozen=True)
class LopaRow:
    scenario: str
    deviation: str
    consequence: str
    category: str | None
    severity: str | None
    initiating_event: str
    initiating_frequency: float | None
    conditional_modifiers: tuple[tuple[str, float | None], ...]
    protection_layers: tuple[tuple[str, str, float | None], ...]  # safeguard id, title, PFD
    result: LopaResult
    sif: str | None
    sil: int | None  # allocated


def lopa_table(study: Hazop) -> list[LopaRow]:
    """The LOPA: one row per scenario with an initiating event."""
    titles = {g.id: g.title for g in study.safeguards}
    sifs = {s.id: s for s in study.sifs}
    rows = []
    for s in study.scenarios:
        result = lopa_result(study, s)
        if result is None or s.initiating_event is None:
            continue
        rows.append(LopaRow(
            s.id, s.deviation, s.consequence, s.category, s.severity,
            s.initiating_event.cause or s.cause, per_year(s.initiating_event.frequency),
            tuple((name, fraction(p)) for name, p in s.conditional_modifiers.items()),
            tuple((layer.safeguard, titles[layer.safeguard], fraction(layer.pfd)) for layer in s.independent_protection_layers),
            result, s.sif, sifs[s.sif].sil if s.sif else None,
        ))
    return rows


@dataclass(frozen=True)
class Barrier:
    safeguard: str
    title: str
    kind: str
    pfd: float | None = None  # where a scenario credits it as an IPL


@dataclass(frozen=True)
class Branch:
    """A threat (a cause) or an outcome (a consequence), with its barriers and scenarios."""

    text: str
    scenarios: tuple[str, ...]
    barriers: tuple[Barrier, ...]


@dataclass(frozen=True)
class BowTie:
    deviation: str
    node: str
    hazard: str  # the node
    top_event: str  # the deviation
    threats: tuple[Branch, ...] = field(default=())
    consequences: tuple[Branch, ...] = field(default=())


def _branches(study: Hazop, scenarios: list[Scenario], text: str, side: str) -> tuple[Branch, ...]:
    safeguards = {g.id: g for g in study.safeguards}
    groups: dict[str, tuple[list[str], dict[str, Barrier]]] = {}
    for s in scenarios:
        ids, barriers = groups.setdefault(getattr(s, text), ([], {}))
        ids.append(s.id)
        pfds = {layer.safeguard: fraction(layer.pfd) for layer in s.independent_protection_layers}
        for i in dict.fromkeys([*s.safeguards, *pfds]):
            g = safeguards[i]
            if g.barrier == side and i not in barriers:
                barriers[i] = Barrier(i, g.title, g.kind, pfds.get(i))
    return tuple(Branch(t, tuple(ids), tuple(b.values())) for t, (ids, b) in groups.items())


def bowtie(study: Hazop, deviation: str) -> BowTie:
    """The bow-tie of one deviation: its node is the hazard and the deviation the top event; the
    scenarios' causes are the threats, with the prevention barriers, and their consequences the
    outcomes, with the mitigation barriers."""
    d = next((d for d in study.deviations if d.id == deviation), None)
    if d is None:
        raise KeyError(f"no deviation {deviation!r}")
    node = next(n for n in study.nodes if n.id == d.node)
    scenarios = [s for s in study.scenarios if s.deviation == d.id]
    return BowTie(d.id, node.id, node.title, _deviation_text(d),
                  _branches(study, scenarios, "cause", "prevention"), _branches(study, scenarios, "consequence", "mitigation"))


def bowties(study: Hazop) -> list[BowTie]:
    """A bow-tie for every deviation with scenarios."""
    return [bowtie(study, d.id) for d in study.deviations if any(s.deviation == d.id for s in study.scenarios)]
