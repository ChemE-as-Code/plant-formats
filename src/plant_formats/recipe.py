"""``pac/batchml-recipe/0.2``: a batch recipe in ISA-88's terms, under BatchML's names.

One file holds one recipe: either a general recipe (``GRecipe``, BatchML-GeneralRecipe: a
formula of materials and an equipment-independent procedure of process stages, operations and
actions), or a master recipe (``MasterRecipe``, BatchML-BatchInformation: a formula of
parameters and a procedure of unit procedures, operations and phases with the equipment each
needs). Plant as Code's ``pac/batchml-recipe/0.1`` holds the general recipe; 0.2 adds the master
recipe and writes every value as a core ``Quantity`` instead of BatchML's
``{ValueString, DataType, UnitOfMeasure}`` (a 0.1 file migrates by renaming those three keys to
``value`` and ``unit`` and the unit to its UCUM code).

The notation is lighter than BatchML's XML, as in Plant as Code: an element's children are a list
under it (``ProcessElement``, ``RecipeElement``) and the list order is the sequence; BatchML's
``ProcedureLogic`` (steps, transitions, links) for parallel branches is not modelled in 0.2.
Materials are the design basis's ``MaterialDefinition`` ids, equipment the equipment list's ids
(typed bare ids, checked across the plant).
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from datetime import date
from typing import Literal

from pydantic import Field, model_validator

from . import units
from .core import Id, Quantity, Ref, Strict, meta
from .documents import Document

_GR = "BatchML V0700 BatchML-GeneralRecipe"
_BI = "BatchML V0700 BatchML-BatchInformation"
_MATERIALS = ["design_basis#MaterialDefinition[*]"]
_EQUIPMENT = ["equipment#equipment[*]"]

#: What a batch, or a material's amount in it, may be measured in.
_AMOUNTS = ("mass", "volume", "amount")

LifeCycle = Literal["Draft", "Approved", "Released", "Effective", "Withdrawn", "Other"]


def _check_amount(q: Quantity | None, where: str) -> None:
    if q is None:
        return
    unit = units.parse(units.legacy_replacement(q.unit) or q.unit)
    if unit.vector not in [units.DIMENSIONS[d] for d in _AMOUNTS]:
        raise ValueError(f"{where}: {q.unit!r} is not a mass, volume or amount of substance")


def _unique(items: Iterable[object], key: str, where: str) -> None:
    seen: set[str] = set()
    for item in items:
        value = getattr(item, key)
        if value in seen:
            raise ValueError(f"{where}: {key} {value!r} appears twice")
        seen.add(value)


# --- shared parts ------------------------------------------------------------------------------


class ParameterData(Strict):
    """A formula or element parameter: a set point, a duration, an amount (BatchML Parameter,
    ProcessElementParameter). ``Value`` is a core quantity, or a reference to one upstream."""

    ID: Id = meta(standard=_BI)
    Description: str | None = meta(default=None, standard=_BI)
    ParameterType: Literal["ProcessInput", "ProcessOutput", "ProcessParameter", "Other"] | None = meta(
        default=None, standard=_BI, description="Master recipe formula: what the parameter is."
    )
    MaterialID: Id | None = meta(
        default=None, of=_MATERIALS, description="pac: the material of a ProcessInput or ProcessOutput parameter."
    )
    Value: Quantity | Ref | None = meta(default=None, standard=_BI, mode="value_or_ref")

    @model_validator(mode="after")
    def _material(self) -> ParameterData:
        if self.MaterialID and self.ParameterType not in ("ProcessInput", "ProcessOutput"):
            raise ValueError(f"parameter {self.ID}: MaterialID needs ParameterType ProcessInput or ProcessOutput")
        if self.ParameterType in ("ProcessInput", "ProcessOutput") and isinstance(self.Value, Quantity):
            _check_amount(self.Value, f"parameter {self.ID}")
        return self


class HeaderData(Strict):
    """What the recipe makes and in what batch (BatchML Header; Plant as Code adds ProductID and
    BatchSize to the general recipe's header). ``BatchSize`` is the nominal size, with BatchML's
    Min and Max as the quantity's ``range``."""

    Description: str | None = meta(default=None, standard=_GR)
    DerivedFromID: str | None = meta(default=None, standard=_GR, description="The recipe this one is derived from.")
    ProductID: Id | None = meta(default=None, standard=_BI, of=_MATERIALS)
    ProductName: str | None = meta(default=None, standard=_BI)
    BatchSize: Quantity | Ref | None = meta(
        default=None, standard=_BI, description="A mass, volume or amount, or a reference to the design basis's; Min and Max as range."
    )
    EffectiveDate: date | None = meta(default=None, standard=_BI)
    ExpirationDate: date | None = meta(default=None, standard=_BI)

    @model_validator(mode="after")
    def _size(self) -> HeaderData:
        if isinstance(self.BatchSize, Quantity):
            _check_amount(self.BatchSize, "BatchSize")
        return self


# --- general recipe ----------------------------------------------------------------------------


class RecipeMaterialData(Strict):
    ID: Id = meta(standard=_GR)
    Description: str | None = meta(default=None, standard=_GR)
    MaterialID: Id = meta(standard=_GR, of=_MATERIALS)
    Order: int | None = meta(default=None, standard=_GR)
    Amount: Quantity | Ref | None = meta(default=None, standard=_GR, description="Per batch; a mass, volume or amount.")

    @model_validator(mode="after")
    def _amount(self) -> RecipeMaterialData:
        if isinstance(self.Amount, Quantity):
            _check_amount(self.Amount, f"material {self.ID}")
        return self


class MaterialsData(Strict):
    ID: Id | None = meta(default=None, standard=_GR)
    Description: str | None = meta(default=None, standard=_GR)
    MaterialsType: Literal["Input", "Output", "Intermediate", "Other"] | None = meta(default=None, standard=_GR)
    Material: list[RecipeMaterialData] = meta(default_factory=list, standard=_GR)


class GRecipeFormulaData(Strict):
    Description: str | None = meta(default=None, standard=_GR)
    ProcessInputs: MaterialsData | None = meta(default=None, standard=_GR)
    ProcessOutputs: MaterialsData | None = meta(default=None, standard=_GR)
    ProcessIntermediates: MaterialsData | None = meta(default=None, standard=_GR)
    ProcessElementParameter: list[ParameterData] = meta(default_factory=list, standard=_GR)

    @model_validator(mode="after")
    def _kinds(self) -> GRecipeFormulaData:
        for name, kind in (("ProcessInputs", "Input"), ("ProcessOutputs", "Output"), ("ProcessIntermediates", "Intermediate")):
            materials = getattr(self, name)
            if materials and materials.MaterialsType not in (None, kind):
                raise ValueError(f"{name}: MaterialsType is {kind}, not {materials.MaterialsType}")
        _unique(self.materials(), "ID", "Formula materials")
        _unique(self.ProcessElementParameter, "ID", "Formula.ProcessElementParameter")
        return self

    def materials(self) -> list[RecipeMaterialData]:
        return [m for group in (self.ProcessInputs, self.ProcessOutputs, self.ProcessIntermediates) if group for m in group.Material]


class ResourceConstraintData(Strict):
    """A constraint on the resources a general recipe needs (BatchML ResourceConstraint):
    ``Range`` holds the values it allows."""

    ConstraintID: Id = meta(standard=_GR)
    Description: str | None = meta(default=None, standard=_GR)
    ConstraintType: list[str] = meta(default_factory=list, standard=_GR, description="e.g. Required")
    LifeCycleState: LifeCycle | None = meta(default=None, standard=_GR)
    Range: list[Quantity | Ref] = meta(default_factory=list, standard=_GR)


ProcessElementKind = Literal["Process", "Process Stage", "Process Operation", "Process Action", "Other"]

#: ISA-88's process model, top down; a child sits below its parent ("Other" anywhere).
PROCESS_LEVELS = {"Process": 0, "Process Stage": 1, "Process Operation": 2, "Process Action": 3}


class ProcessElementData(Strict):
    """A step of the general recipe's procedure, equipment independent (ISA-88 process model)."""

    ID: Id = meta(standard=_GR)
    Description: str | None = meta(default=None, standard=_GR)
    ProcessElementType: ProcessElementKind = meta(standard=_GR)
    LifeCycleState: LifeCycle | None = meta(default=None, standard=_GR)
    ProcessElementParameter: list[ParameterData] = meta(default_factory=list, standard=_GR)
    ResourceConstraint: list[ResourceConstraintData] = meta(default_factory=list, standard=_GR)
    ProcessElement: list[ProcessElementData] = meta(default_factory=list, standard=_GR, description="The children, in sequence.")

    @model_validator(mode="after")
    def _parts(self) -> ProcessElementData:
        _unique(self.ProcessElementParameter, "ID", f"{self.ID}.ProcessElementParameter")
        _check_levels(self.ID, self.ProcessElementType, [(c.ID, c.ProcessElementType) for c in self.ProcessElement], PROCESS_LEVELS)
        return self

    def walk(self) -> Iterator[ProcessElementData]:
        yield self
        for child in self.ProcessElement:
            yield from child.walk()


class GRecipeData(Strict):
    """A general recipe (BatchML GRecipe)."""

    ID: Id = meta(standard=_GR)
    Description: str | None = meta(default=None, standard=_GR)
    GRecipeType: Literal["General", "Site", "Other"] | None = meta(default=None, standard=_GR)
    LifeCycleState: LifeCycle | None = meta(default=None, standard=_GR)
    Header: HeaderData | None = meta(default=None, standard=_GR)
    Formula: GRecipeFormulaData | None = meta(default=None, standard=_GR)
    ProcessProcedure: ProcessElementData | None = meta(default=None, standard=_GR, description="The procedure, ProcessElementType Process.")
    ResourceConstraint: list[ResourceConstraintData] = meta(default_factory=list, standard=_GR)

    @model_validator(mode="after")
    def _procedure(self) -> GRecipeData:
        if self.ProcessProcedure is not None:
            if self.ProcessProcedure.ProcessElementType != "Process":
                raise ValueError("ProcessProcedure: ProcessElementType is Process")
            _unique(self.ProcessProcedure.walk(), "ID", "ProcessProcedure")
        _unique(self.ResourceConstraint, "ConstraintID", "ResourceConstraint")
        return self


# --- master recipe -----------------------------------------------------------------------------


class ConstraintData(Strict):
    ID: Id = meta(standard=_BI)
    Condition: str = meta(standard=_BI, description="What the equipment must meet, as text or an expression.")


class EquipmentRequirementData(Strict):
    """The equipment a recipe element needs (BatchML EquipmentRequirement). ``EquipmentClassID``
    and ``EquipmentID`` (names from B2MML's equipment specification) say which: a class, and the
    items of the plant's equipment list that meet it (any one of them, unless the constraint says
    otherwise)."""

    ID: Id = meta(standard=_BI)
    Description: str | None = meta(default=None, standard=_BI)
    Constraint: list[ConstraintData] = meta(default_factory=list, standard=_BI)
    EquipmentClassID: str | None = meta(default=None, standard="B2MML EquipmentSpecification", description="e.g. a DEXPI class.")
    EquipmentID: list[Id] = meta(default_factory=list, standard="B2MML EquipmentSpecification", of=_EQUIPMENT)


RecipeElementKind = Literal[
    "Procedure", "UnitProcedure", "Operation", "Phase", "UnitRecipe", "Allocation", "Begin", "End", "RecipeSegment", "Other"
]

#: ISA-88's procedural control model, top down; a child sits below its parent.
PROCEDURAL_LEVELS = {"Procedure": 0, "UnitProcedure": 1, "Operation": 2, "Phase": 3}


class RecipeElementData(Strict):
    """A procedural element of the master recipe: procedure, unit procedure, operation or phase."""

    ID: Id = meta(standard=_BI)
    Version: str | None = meta(default=None, standard=_BI)
    Description: str | None = meta(default=None, standard=_BI)
    RecipeElementType: RecipeElementKind = meta(standard=_BI)
    EquipmentRequirement: list[EquipmentRequirementData] = meta(default_factory=list, standard=_BI)
    Parameter: list[ParameterData] = meta(default_factory=list, standard=_BI)
    RecipeElement: list[RecipeElementData] = meta(default_factory=list, standard=_BI, description="The children, in sequence.")

    @model_validator(mode="after")
    def _parts(self) -> RecipeElementData:
        _unique(self.Parameter, "ID", f"{self.ID}.Parameter")
        _check_levels(self.ID, self.RecipeElementType, [(c.ID, c.RecipeElementType) for c in self.RecipeElement], PROCEDURAL_LEVELS)
        return self

    def walk(self) -> Iterator[RecipeElementData]:
        yield self
        for child in self.RecipeElement:
            yield from child.walk()


class FormulaData(Strict):
    """A master recipe's formula (BatchML Formula): inputs, outputs and process parameters."""

    Parameter: list[ParameterData] = meta(default_factory=list, standard=_BI)

    @model_validator(mode="after")
    def _ids(self) -> FormulaData:
        _unique(self.Parameter, "ID", "Formula.Parameter")
        return self


class MasterRecipeData(Strict):
    """A master recipe (BatchML MasterRecipe): the procedure for the plant's own equipment."""

    ID: Id = meta(standard=_BI)
    Version: str | None = meta(default=None, standard=_BI)
    VersionDate: date | None = meta(default=None, standard=_BI)
    Description: str | None = meta(default=None, standard=_BI)
    LifeCycleState: LifeCycle | None = meta(default=None, standard=_GR, description="As the general recipe's.")
    Header: HeaderData | None = meta(default=None, standard=_BI)
    EquipmentRequirement: list[EquipmentRequirementData] = meta(default_factory=list, standard=_BI)
    Formula: FormulaData | None = meta(default=None, standard=_BI)
    RecipeElement: list[RecipeElementData] = meta(default_factory=list, standard=_BI, description="The procedure (RecipeElementType Procedure).")

    @model_validator(mode="after")
    def _procedure(self) -> MasterRecipeData:
        for element in self.RecipeElement:
            if element.RecipeElementType not in ("Procedure", "Other"):
                raise ValueError(f"RecipeElement {element.ID}: the master recipe's elements are procedures, not {element.RecipeElementType}")
        elements = [e for top in self.RecipeElement for e in top.walk()]
        _unique(elements, "ID", "RecipeElement")
        _unique([*self.EquipmentRequirement, *(r for e in elements for r in e.EquipmentRequirement)], "ID", "EquipmentRequirement")
        return self


def _check_levels(parent: str, kind: str, children: list[tuple[str, str]], levels: dict[str, int]) -> None:
    if kind not in levels:
        return
    for child, child_kind in children:
        if child_kind in levels and levels[child_kind] <= levels[kind]:
            raise ValueError(f"{parent} ({kind}) cannot hold {child} ({child_kind}); a child sits below its parent")


class BatchmlRecipe(Document):
    """One recipe (``<recipe>.batchml.yaml``): a general recipe or a master recipe."""

    schema_: Literal["pac/batchml-recipe/0.2"] = Field(alias="schema")
    GRecipe: GRecipeData | None = meta(default=None, standard=_GR)
    MasterRecipe: MasterRecipeData | None = meta(default=None, standard=_BI)

    @model_validator(mode="after")
    def _one_recipe(self) -> BatchmlRecipe:
        if (self.GRecipe is None) == (self.MasterRecipe is None):
            raise ValueError("a recipe file holds one recipe: GRecipe or MasterRecipe")
        return self


FORMATS = {"batchml-recipe": {"0.2": BatchmlRecipe}}
