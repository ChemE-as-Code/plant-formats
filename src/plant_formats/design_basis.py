"""``pac/design-basis/0.8``: what the plant must do, the owner's brief.

The first shared version of Plant as Code's design basis (which reached 0.7 there): every section
names the standard it follows. Later documents refer to its values (``{ref: "design_basis#..."}``)
and never copy them. 0.8 also reads 0.7 files.

Sections 0.8 models in full: the plant and site identity (DEXPI, IFC), the climate (CFIHOS property
names), materials (ISA-95 MaterialDefinition), test specifications, utilities, operation, batch,
scope, standards, constraints and site requirements. The remaining sections of 0.7 (ProcessSteps,
which belongs to the DEXPI process model, and PaC's own storage, cleaning, guarantees, GMP,
emission limits, product families, liquid cooling and batch units) are accepted as written until a
later version models them.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import Field, model_validator

from . import units
from .core import Composition, Id, Provenance, Quantity, Status, Strict, meta, quantity
from .documents import Document


class Section(Strict):
    """A section; its provenance and status are the defaults for the quantities in it."""

    provenance: Provenance | None = None
    status: Status | None = None
    note: str | None = None


class Requirement(Strict):
    """One requirement, after ISO/IEC/IEEE 29148's concepts: an id and the text."""

    id: Id
    text: str
    provenance: Provenance | None = None
    source: str | None = None
    verified_by: str | None = meta(default=None, description="How the requirement is verified (a check, test or review).")
    note: str | None = None


class ProcessPlantData(Strict):
    ProcessPlantName: str = meta(standard="DEXPI 2.0 Plant/PlantStructure.ProcessPlant")
    ProcessPlantIdentificationCode: str | None = meta(default=None, standard="DEXPI 2.0 Plant/PlantStructure.ProcessPlant")


class SiteData(Strict):
    SiteName: str = meta(standard="DEXPI 2.0 Plant/PlantStructure.Site")


#: An IfcCompoundPlaneAngleMeasure [deg, min, sec, millionths], or decimal degrees.
Angle = list[int] | float


class IfcSiteData(Section):
    RefElevation: quantity("length") | None = meta(default=None, standard="IFC 4.3 IfcSite")  # type: ignore[valid-type]
    RefLatitude: Angle | None = meta(default=None, standard="IFC 4.3 IfcSite")
    RefLongitude: Angle | None = meta(default=None, standard="IFC 4.3 IfcSite")
    TrueNorth: list[float] | None = meta(
        default=None, standard="IFC 4.3 IfcGeometricRepresentationContext.TrueNorth", description="A direction [x, y] in the plant frame."
    )


_CFIHOS = "CFIHOS 2.0 property name"


class Climate(Section):
    """Site climate under CFIHOS 2.0 property names, copied onto each tag that has them in a
    CFIHOS handover."""

    upper_limit_site_ambient_temperature: quantity("temperature") | None = meta(  # type: ignore[valid-type]
        default=None, alias="upper limit site ambient temperature", standard=_CFIHOS
    )
    lower_limit_site_ambient_temperature: quantity("temperature") | None = meta(  # type: ignore[valid-type]
        default=None, alias="lower limit site ambient temperature", standard=_CFIHOS
    )
    upper_limit_daily_average_ambient_air_temperature: quantity("temperature") | None = meta(  # type: ignore[valid-type]
        default=None, alias="upper limit daily average ambient air temperature", standard=_CFIHOS
    )
    upper_limit_relative_humidity: quantity("dimensionless") | None = meta(  # type: ignore[valid-type]
        default=None, alias="upper limit relative humidity", standard=_CFIHOS
    )
    lower_limit_site_relative_humidity: quantity("dimensionless") | None = meta(  # type: ignore[valid-type]
        default=None, alias="lower limit site relative humidity", standard=_CFIHOS
    )
    average_relative_humidity: quantity("dimensionless") | None = meta(  # type: ignore[valid-type]
        default=None, alias="average relative humidity", standard=_CFIHOS
    )
    average_ambient_operating_pressure_at_equipment_location: quantity("pressure") | None = meta(  # type: ignore[valid-type]
        default=None, alias="average ambient operating pressure at equipment location", standard=_CFIHOS
    )
    prevailing_wind: str | None = None


_FLOWS = ("mass_flow", "volume_flow", "molar_flow")


class Delivery(Strict):
    """Where and how a product leaves the plant, or a raw material arrives."""

    pressure: quantity("pressure") | None = None  # type: ignore[valid-type]
    temperature: quantity("temperature") | None = None  # type: ignore[valid-type]
    battery_limit: str | None = meta(default=None, description="e.g. pipeline, road tanker, storage")


class Material(Strict):
    """A raw material, product or by-product (ISA-95 / B2MML MaterialDefinition)."""

    ID: Id = meta(standard="B2MML MaterialDefinition")
    Description: str = meta(standard="B2MML MaterialDefinition")
    MaterialClassID: str = meta(standard="B2MML MaterialDefinition", description="e.g. raw_material, product, by_product, utility")
    TestSpecificationID: Id | None = meta(default=None, standard="B2MML MaterialDefinition")
    annual_demand: quantity("mass_flow") | None = None  # type: ignore[valid-type]
    annual: quantity("mass_flow") | None = meta(default=None, description="A co-product's annual amount.")
    packaging: list[str] | None = None
    supply: str | None = None
    flow: Quantity | None = meta(default=None, description="The design rate, as mass, volume or molar flow (added in 0.8).")
    composition: Composition | None = meta(default=None, description="Added in 0.8.")
    delivery: Delivery | None = meta(default=None, description="Added in 0.8.")

    @model_validator(mode="after")
    def _flow_dimension(self) -> Material:
        if self.flow is not None:
            unit = units.parse(units.legacy_replacement(self.flow.unit) or self.flow.unit)
            if unit.vector not in [units.DIMENSIONS[d] for d in _FLOWS]:
                raise ValueError(f"flow: {self.flow.unit!r} is not a mass, volume or molar flow")
        return self


class TestCriterion(Strict):
    Sequence: int = meta(standard="B2MML TestSpecificationCriteria")
    Expression: str = meta(standard="B2MML TestSpecificationCriteria")


class TestSpec(Strict):
    ID: Id = meta(standard="B2MML TestSpecification")
    Description: str | None = meta(default=None, standard="B2MML TestSpecification")
    TestSpecificationCriteria: list[TestCriterion] = meta(default_factory=list, standard="B2MML TestSpecification")


class Utility(Strict):
    """A utility the site provides."""

    id: Id | None = None
    name: str
    fluid_code: str | None = None
    pressure: quantity("pressure") | None = None  # type: ignore[valid-type]
    supply_temperature: quantity("temperature") | None = None  # type: ignore[valid-type]
    return_temperature: quantity("temperature") | None = None  # type: ignore[valid-type]
    capacity_required: quantity("mass_flow") | None = meta(default=None, description="What the site must deliver (a flow).")  # type: ignore[valid-type]
    duty_required: quantity("power") | None = meta(default=None, description="What the site must carry (a heat).")  # type: ignore[valid-type]
    NominalVoltage: quantity("voltage") | None = meta(default=None, standard="DEXPI 2.0")  # type: ignore[valid-type]
    AlternatingCurrentFrequency: quantity("frequency") | None = meta(default=None, standard="DEXPI 2.0")  # type: ignore[valid-type]
    source: str | None = None
    supply: str | None = meta(default=None, description="What the supply is beyond its values (TN-S, ...).")
    available: bool = True
    description: str | None = None


class Operation(Section):
    process_type: str = meta(description="continuous, batch, semi-batch or campaign")
    days_per_week: float | None = None
    shifts_per_day: float | None = None
    hours_per_shift: quantity("time") | None = None  # type: ignore[valid-type]
    weeks_per_year: float | None = None
    availability: quantity("dimensionless") | None = None  # type: ignore[valid-type]
    operating_time: quantity("dimensionless") | None = meta(default=None, description="Hours a year, e.g. {value: 8400, unit: h/a} (added in 0.8).")  # type: ignore[valid-type]
    turndown: quantity("dimensionless") | None = meta(default=None, description="The lowest rate as a fraction of design (added in 0.8).")  # type: ignore[valid-type]


class Batch(Section):
    size_nominal: quantity("mass") | None = None  # type: ignore[valid-type]
    size_min: quantity("mass") | None = None  # type: ignore[valid-type]
    cycle_time_target: quantity("time") | None = None  # type: ignore[valid-type]


class ScopeEntry(Requirement):
    system: str
    by: str = meta(description="Who designs or supplies it: here, owner, vendor, ...")


class StandardRef(Strict):
    id: Id
    code: str = meta(standard="CFIHOS 2.0 source standard")
    title: str = meta(standard="CFIHOS 2.0 source standard")


class Constraints(Section):
    headroom_min: quantity("length") | None = None  # type: ignore[valid-type]
    general: list[Requirement] = Field(default_factory=list)


_OPEN = "Not modelled in 0.8; accepted as written."


class DesignBasis(Document):
    """A plant's design basis (``design-basis.yaml``)."""

    schema_: Literal["pac/design-basis/0.8", "pac/design-basis/0.7"] = Field(alias="schema")
    description: str | None = None
    ProcessPlant: ProcessPlantData | None = meta(default=None, standard="DEXPI 2.0 Plant/PlantStructure.ProcessPlant")
    Site: SiteData | None = meta(default=None, standard="DEXPI 2.0 Plant/PlantStructure.Site")
    IfcSite: IfcSiteData | None = meta(default=None, standard="IFC 4.3 IfcSite")
    climate: Climate | None = meta(default=None, standard="CFIHOS 2.0 property names")
    site_requirements: list[Requirement] = meta(default_factory=list, standard="ISO/IEC/IEEE 29148 concepts")
    MaterialDefinition: list[Material] = meta(default_factory=list, standard="B2MML (ISA-95) MaterialDefinition")
    TestSpecification: list[TestSpec] = meta(default_factory=list, standard="B2MML (ISA-95) TestSpecification")
    utilities_available: list[Utility] = meta(default_factory=list, standard="pac; electrical values DEXPI 2.0 names")
    operation: Operation | None = None
    batch: Batch | None = None
    scope: list[ScopeEntry] = Field(default_factory=list)
    standards: list[StandardRef] = meta(default_factory=list, standard="CFIHOS 2.0 source standard")
    constraints: Constraints | None = None
    ProcessSteps: Any = meta(default=None, standard="DEXPI 2.0.1 Process", description=_OPEN)
    storage_requirements: Any = meta(default=None, description=_OPEN)
    cleaning: Any = meta(default=None, description=_OPEN)
    product_families: Any = meta(default=None, description=_OPEN)
    guarantees: Any = meta(default=None, description=_OPEN)
    liquid_cooling: Any = meta(default=None, description=_OPEN)
    gmp: Any = meta(default=None, description=_OPEN)
    emission_limits: Any = meta(default=None, description=_OPEN)
    batch_units: Any = meta(default=None, description=_OPEN)

    @model_validator(mode="after")
    def _unique_ids(self) -> DesignBasis:
        for name, items, key in [
            ("MaterialDefinition", self.MaterialDefinition, "ID"),
            ("TestSpecification", self.TestSpecification, "ID"),
            ("standards", self.standards, "id"),
            ("site_requirements", self.site_requirements, "id"),
            ("scope", self.scope, "id"),
        ]:
            seen: set[str] = set()
            for item in items:
                value = getattr(item, key)
                if value in seen:
                    raise ValueError(f"{name}: {key} {value!r} appears twice")
                seen.add(value)
        specs = {t.ID for t in self.TestSpecification}
        for material in self.MaterialDefinition:
            if material.TestSpecificationID and material.TestSpecificationID not in specs:
                raise ValueError(f"MaterialDefinition {material.ID}: no TestSpecification {material.TestSpecificationID!r}")
        return self


FORMATS = {"design-basis": {"0.7": DesignBasis, "0.8": DesignBasis}}
