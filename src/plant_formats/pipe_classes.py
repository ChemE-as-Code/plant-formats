"""``pac/pipe-classes/0.3``: a plant's pipe classes and insulation, the codes a line list names.

The first shared version of Plant as Code's pipe classes (0.1 and 0.2 there, formats/pipe-classes):
DEXPI 2.0.1's names for a class's code, design limits, material and insulation, CFIHOS 2.0's for
a size and a rating. No standard has the file itself. A line names its class by
``PipingClassCode`` and its insulation by ``InsulationType``; that both exist here is a cross-file
check (``plant_formats.lists``).

Changes from PaC 0.2: values are quantities, so the file-wide ``units:`` map is gone; an
``insulation`` section gives each insulation type its thickness by size. PaC's routing geometry
(joints, spans, gaps, bend factors, face-to-face lengths, dry weights, catalogues) and its
fluid defaults are accepted as written until a later version models them.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import Field, model_validator

from .core import Id, Provenance, Status, Strict, meta, quantity
from .documents import Document

_CFIHOS = "CFIHOS 2.0 property name"
_DEXPI = "DEXPI 2.0.1"
_OPEN = "PaC routing geometry; not modelled in 0.3, accepted as written."
_FLUID = "PaC: per fluid code, the defaults of its lines; accepted as written."


class Size(Strict):
    nominal_diameter: int = meta(alias="nominal diameter", standard=_CFIHOS, gt=0, description="The DN number (EN ISO 6708): a size code, not a length.")
    outside_diameter: quantity("length") = meta(alias="outside diameter", standard=_CFIHOS)  # type: ignore[valid-type]
    wall_thickness: quantity("length") = meta(alias="wall thickness", standard=_CFIHOS)  # type: ignore[valid-type]


class PipeClass(Strict):
    PipingClassCode: str = meta(standard=_DEXPI)
    name: str | None = None
    pressure_rating: str | None = meta(default=None, alias="pressure rating", standard=_CFIHOS, description="e.g. PN16 (EN 1092-1), Class 300 (ASME B16.5).")
    MaterialOfConstructionCode: str | None = meta(default=None, standard=_DEXPI)
    standard: str | None = meta(default=None, description="The standards of the pipe, fittings, flanges and gaskets.")
    services: list[str] = meta(default_factory=list, description="The fluid codes (tagging.yaml fluid_codes) the class serves.")
    provenance: Provenance | None = None
    status: Status | None = None
    UpperLimitDesignPressure: quantity("pressure") | None = meta(default=None, standard=_DEXPI)  # type: ignore[valid-type]
    UpperLimitDesignTemperature: quantity("temperature") | None = meta(default=None, standard=_DEXPI)  # type: ignore[valid-type]
    LowerLimitDesignTemperature: quantity("temperature") | None = meta(default=None, standard=_DEXPI)  # type: ignore[valid-type]
    InsulationThickness: dict[str, quantity("length")] | None = meta(  # type: ignore[valid-type]
        default=None, standard=_DEXPI, description="By fluid code: the thickness the class's lines of that fluid get."
    )
    sizes: list[Size] = Field(default_factory=list)
    vacuum: Any = meta(default=None, description=_OPEN)
    joints: Any = meta(default=None, description=_OPEN)
    bend_radius_factor: Any = meta(default=None, description=_OPEN)
    tee_ce_factor: Any = meta(default=None, description=_OPEN)
    min_gap_mm: Any = meta(default=None, description=_OPEN + " A unit in the key: to become a quantity.")
    min_straight_mm: Any = meta(default=None, description=_OPEN + " A unit in the key: to become a quantity.")
    end_fitting_mm: Any = meta(default=None, description=_OPEN + " A unit in the key: to become a quantity.")
    max_span_m: Any = meta(default=None, description=_OPEN + " A unit in the key: to become a quantity.")
    face_to_face: Any = meta(default=None, alias="face-to-face", standard="EN 558", description=_OPEN)
    dry_weight: Any = meta(default=None, alias="dry weight", standard=_CFIHOS, description=_OPEN)
    catalogues: Any = meta(default=None, description=_OPEN)

    @model_validator(mode="after")
    def _unique_sizes(self) -> PipeClass:
        seen: set[int] = set()
        for size in self.sizes:
            if size.nominal_diameter in seen:
                raise ValueError(f"sizes: nominal diameter {size.nominal_diameter} appears twice")
            seen.add(size.nominal_diameter)
        return self


class Thickness(Strict):
    max_nominal_diameter: int | None = meta(default=None, gt=0, description="Up to and including this DN; the last rule has none.")
    InsulationThickness: quantity("length") = meta(standard=_DEXPI)  # type: ignore[valid-type]


class Insulation(Strict):
    """An insulation type and its thickness by line size (added in 0.3)."""

    id: Id
    InsulationType: str = meta(standard=_DEXPI, description="The name lines write in their InsulationType.")
    purpose: Literal["heat conservation", "cold conservation", "personnel protection", "freeze protection", "acoustic", "other"] | None = None
    thickness: list[Thickness] = Field(default_factory=list)
    provenance: Provenance | None = None
    status: Status | None = None
    note: str | None = None

    @model_validator(mode="after")
    def _rules_ordered(self) -> Insulation:
        limits = [t.max_nominal_diameter for t in self.thickness]
        if None in limits[:-1]:
            raise ValueError("thickness: only the last rule may leave out max_nominal_diameter")
        bounded = [x for x in limits if x is not None]
        if bounded != sorted(set(bounded)):
            raise ValueError("thickness: max_nominal_diameter must rise from rule to rule")
        return self


class PipeClasses(Document):
    """A plant's pipe classes (``pipe-classes.yaml``)."""

    schema_: Literal["pac/pipe-classes/0.3"] = Field(alias="schema")
    description: str | None = None
    classes: list[PipeClass] = meta(default_factory=list, standard="DEXPI 2.0.1 class attributes; CFIHOS 2.0 sizes")
    insulation: list[Insulation] = meta(default_factory=list, standard="DEXPI 2.0.1 InsulationType, InsulationThickness")
    InsulationType: dict[str, str] | None = meta(default=None, standard=_DEXPI, description="By fluid code: the lines' default insulation type.")
    HeatTracingType: dict[str, str] | None = meta(default=None, standard=_DEXPI, description="By fluid code: the lines' default heat tracing.")
    dead_leg_ratio: Any = meta(default=None, description="PaC (ASME BPE's L/D); accepted as written.")
    insulation_density: Any = meta(default=None, description="PaC; accepted as written.")
    water_filled: Any = meta(default=None, description="PaC; accepted as written.")
    fluid_density: Any = meta(default=None, description=_FLUID)
    fluid_temperature: Any = meta(default=None, description=_FLUID)
    fluid_min_temperature: Any = meta(default=None, description=_FLUID)
    fluid_upset_temperature: Any = meta(default=None, description=_FLUID)
    fluid_upset_min_temperature: Any = meta(default=None, description=_FLUID)
    fluid_operating_density: Any = meta(default=None, description=_FLUID)
    fluid_velocity_limit: Any = meta(default=None, description=_FLUID)
    fluid_normal_volume_factor: Any = meta(default=None, description=_FLUID)
    fluid_design_pressure: Any = meta(default=None, description=_FLUID)
    fluid_design_temperature: Any = meta(default=None, description=_FLUID)
    fluid_utility: Any = meta(default=None, description=_FLUID)
    note: str | None = None

    @model_validator(mode="after")
    def _unique(self) -> PipeClasses:
        for name, items, key in [("classes", self.classes, "PipingClassCode"), ("insulation", self.insulation, "id"), ("insulation", self.insulation, "InsulationType")]:
            seen: set[str] = set()
            for item in items:
                value = getattr(item, key)
                if value in seen:
                    raise ValueError(f"{name}: {key} {value!r} appears twice")
                seen.add(value)
        return self

    def insulation_types(self) -> set[str]:
        """Every insulation type this file names."""
        return {i.InsulationType for i in self.insulation} | set((self.InsulationType or {}).values())


FORMATS = {"pipe-classes": {"0.3": PipeClasses}}
