"""The core types every shared format uses: Id, Status, provenance, Quantity, Composition, Ref.

The shapes follow the shared data model agreed between ChemE-as-Code and Plant as Code
(spec/core-types.md). Single-file invariants live in the models; rules that need more than one
value in context (an inherited provenance, a reference target) run in ``plant_formats.validate``.
"""

from __future__ import annotations

import copy
import math
import re
from typing import Annotated, Any, ClassVar, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    PrivateAttr,
    StringConstraints,
    model_serializer,
    model_validator,
)

from . import units

#: A readable, document-unique identifier, as in Plant as Code: ``eq_p101``, ``str_01``.
ID_PATTERN = r"^[a-z][a-z0-9_]*$"
Id = Annotated[str, StringConstraints(pattern=ID_PATTERN)]

#: How far a value is trusted, after DEXPI's approval life cycle (DEXPI 2.0, ALC section 4.7).
#: A released value changes only with a new issue of its document.
Status = Literal["draft", "checked", "released"]

#: Where a value came from. ``specified``: a requirement or a design decision; ``given``: a fact
#: from outside the design (measured, vendor, literature); ``assumed``: the author's estimate or
#: rule of thumb; ``calculated``: computed by a tool from other values. ``estimated`` (Plant as
#: Code 0.x) is read as a legacy spelling of ``assumed`` with origin ``estimate``, with a warning.
Provenance = Literal["specified", "given", "assumed", "calculated", "estimated"]

LEGACY_PROVENANCE = {"estimated": "assumed (origin: estimate)"}

#: What kind of figure it is, refining the provenance (the pairs are in ``ORIGINS``).
Origin = Literal["measured", "vendor", "literature", "design-rule", "estimate", "simulated", "correlation"]

ORIGINS: dict[str, frozenset[str]] = {
    "specified": frozenset(),
    "given": frozenset({"measured", "vendor", "literature"}),
    "assumed": frozenset({"design-rule", "estimate", "literature"}),
    "calculated": frozenset({"simulated", "correlation"}),
    "estimated": frozenset({"estimate"}),
}

#: How a format field is filled (schema metadata, see ``meta``). A derived field is computed
#: from other files and never written in a source file.
Mode = Literal["value", "ref", "value_or_ref", "derived"]

TBD = "TBD"


#: A tool's extension key (ADR 0003): ``x-cheme``, ``x-pac``. Its value is the tool's own: never
#: validated, kept on a round trip. Shared data never goes in one.
EXTENSION_KEY = r"^x-[a-z][a-z0-9-]*$"
_EXTENSION = re.compile(EXTENSION_KEY)


def is_extension_key(key: object) -> bool:
    """Whether ``key`` names a tool's extension (``x-<tool>``)."""
    return isinstance(key, str) and _EXTENSION.match(key) is not None


def _extension_schema(schema: dict[str, Any], cls: type[BaseModel]) -> None:
    if getattr(cls, "EXTENSIONS", False):
        schema["patternProperties"] = {
            EXTENSION_KEY: {"description": "A tool's extension (x-<tool>): the tool's own data, never validated."}
        }


class Strict(BaseModel):
    """Base of every shared model: unknown keys are refused, so a typo is never ignored.

    An object may carry a tool's extension keys (``x-<tool>``, ADR 0003): they are set aside before
    validation, kept in ``extensions`` and written back on a dump, after the object's fields (a
    dump does not keep their place among them). A value type (Quantity, Composition, Ref, Range,
    Uncertainty) sets ``EXTENSIONS = False``: a value carries no tool data. Only an object a model
    reads has extension keys: the keys of a free-keyed mapping (``facts``, a code-keyed table) are
    data, whatever they look like.
    """

    model_config = ConfigDict(extra="forbid", populate_by_name=True, json_schema_extra=_extension_schema)

    EXTENSIONS: ClassVar[bool] = True
    _extensions: dict[str, Any] = PrivateAttr(default_factory=dict)

    @model_validator(mode="wrap")
    @classmethod
    def _set_extensions_aside(cls, data: Any, handler: Any) -> Any:
        if not (cls.EXTENSIONS and isinstance(data, dict)):
            return handler(data)
        extensions = {key: value for key, value in data.items() if is_extension_key(key)}
        if not extensions:
            return handler(data)
        model = handler({key: value for key, value in data.items() if key not in extensions})
        model._extensions = extensions
        return model

    @model_serializer(mode="wrap")
    def _write_extensions_back(self, handler: Any) -> Any:
        data = handler(self)
        if self._extensions and isinstance(data, dict):
            data.update(copy.deepcopy(self._extensions))
        return data

    @property
    def extensions(self) -> dict[str, Any]:
        """The tools' extension keys written on this object (``x-<tool>`` -> value), a copy."""
        return copy.deepcopy(self._extensions)


    @model_validator(mode="after")
    def _no_derived_fields(self) -> Strict:
        for name in self.model_fields_set:
            info = type(self).model_fields[name]
            extra = info.json_schema_extra if isinstance(info.json_schema_extra, dict) else {}
            meta = extra.get("x-pac", {})
            if isinstance(meta, dict) and meta.get("mode") == "derived":
                raise ValueError(f"{info.alias or name} is derived from other files; do not write it")
        return self


def without_extensions(data: Any, model: Any) -> Any:
    """``data`` as loaded, without the extension keys of the objects ``model`` read from it.

    The cross-file checks walk loaded YAML; this gives them the data the format defines, so that
    nothing in a tool's extension is taken for shared data (a tag, an id, a reference). A free-keyed
    mapping's keys are kept, as its model reads them as data.
    """
    if isinstance(model, BaseModel) and isinstance(data, dict):
        extensions = model._extensions if isinstance(model, Strict) else {}
        names: dict[str, str] = {}
        for name, info in type(model).model_fields.items():
            names[info.alias or name] = name
            names.setdefault(name, name)
        return {
            key: without_extensions(value, getattr(model, names[key])) if key in names else value
            for key, value in data.items()
            if key not in extensions
        }
    if isinstance(model, list) and isinstance(data, list) and len(model) == len(data):
        return [without_extensions(item, read) for item, read in zip(data, model)]
    if isinstance(model, dict) and isinstance(data, dict):
        return {key: without_extensions(value, model[key]) if key in model else value for key, value in data.items()}
    return data


def meta(
    *,
    standard: str | None = None,
    cfihos: str | None = None,
    mode: Mode = "value",
    dimension: str | None = None,
    of: list[str] | None = None,
    description: str | None = None,
    **kwargs: Any,
) -> Any:
    """A pydantic ``Field`` carrying the shared field metadata (``x-pac`` in the JSON Schema).

    The overlay, the JSON Schema and the docs are generated from this, so a field's standard,
    CFIHOS id, mode and dimension are written once. ``of`` makes a text field a typed bare id:
    the paths of the entries it names, e.g. ``["design_basis#standards[*]"]`` (decision 7).
    """
    data = {k: v for k, v in {"standard": standard, "cfihos": cfihos, "mode": mode, "dimension": dimension, "of": of}.items() if v}
    if mode == "derived":
        kwargs.setdefault("default", None)
    return Field(description=description, json_schema_extra={"x-pac": data}, **kwargs)


class Range(Strict):
    """Limits that belong to the value (operating window, design envelope), in its unit."""

    EXTENSIONS = False

    min: float | None = None
    max: float | None = None

    @model_validator(mode="after")
    def _ordered(self) -> Range:
        if self.min is None and self.max is None:
            raise ValueError("a range needs min, max or both")
        if self.min is not None and self.max is not None and self.min > self.max:
            raise ValueError(f"min {self.min} is above max {self.max}")
        return self


Distribution = Literal["normal", "lognormal", "uniform", "triangular"]

_DISTRIBUTION_PARAMETERS: dict[str, tuple[set[str], set[str]]] = {
    # required, allowed
    "normal": ({"sd"}, {"sd"}),
    "lognormal": ({"gsd2"}, {"gsd2"}),
    "uniform": ({"low", "high"}, {"low", "high"}),
    "triangular": ({"low", "high"}, {"low", "high", "mode"}),
}


class Uncertainty(Strict):
    """A value's uncertainty as a distribution. ``relative`` (the default): parameters are
    factors on the value (``sd: 0.05`` is 5 %, ``low: 0.9`` is 90 % of it); otherwise they are
    in the value's unit. ``gsd2`` is the squared geometric standard deviation (ecoinvent's
    convention), always relative."""

    EXTENSIONS = False

    distribution: Distribution
    relative: bool = True
    sd: float | None = Field(default=None, gt=0)
    gsd2: float | None = Field(default=None, ge=1)
    low: float | None = None
    high: float | None = None
    mode: float | None = None
    basis: str | None = Field(default=None, description="Where the uncertainty comes from (evidence, pedigree, source).")

    @model_validator(mode="after")
    def _parameters(self) -> Uncertainty:
        required, allowed = _DISTRIBUTION_PARAMETERS[self.distribution]
        given = {p for p in ("sd", "gsd2", "low", "high", "mode") if getattr(self, p) is not None}
        if missing := required - given:
            raise ValueError(f"a {self.distribution} distribution needs {', '.join(sorted(missing))}")
        if extra := given - allowed:
            raise ValueError(f"a {self.distribution} distribution takes no {', '.join(sorted(extra))}")
        if self.low is not None and self.high is not None and self.low > self.high:
            raise ValueError(f"low {self.low} is above high {self.high}")
        if self.mode is not None and not (self.low if self.low is not None else -math.inf) <= self.mode <= (
            self.high if self.high is not None else math.inf
        ):
            raise ValueError("mode lies outside low..high")
        return self


def unit_of(code: str) -> tuple[units.Unit, str | None]:
    """The parsed unit of ``code`` and, for a legacy spelling, the UCUM code to write instead."""
    replacement = units.legacy_replacement(code)
    return units.parse(replacement or code), replacement


class Quantity(Strict):
    """A value with its unit and where it came from.

    ``provenance`` and ``status`` may be left out when an enclosing object or the document
    states them; the validator then applies the nearest one, and reports a quantity that has
    none. ``TBD`` stands for a value not known yet, allowed only while the value is a draft.
    """

    EXTENSIONS = False

    value: float | Literal["TBD"]
    unit: str = Field(description="UCUM code; a pressure carries {g} (gauge) or {a} (absolute).")
    provenance: Provenance | None = None
    status: Status | None = None
    origin: Origin | None = None
    source: str | None = Field(default=None, description="Citation, document or ref the value comes from.")
    description: str | None = None
    uncertainty: Uncertainty | None = None
    scope: str | None = Field(default=None, description="What the value applies to, e.g. 'per batch', 'per train'.")
    range: Range | None = None
    case: Id | None = Field(default=None, description="The operating or design case the value belongs to.")

    @model_validator(mode="after")
    def _check(self) -> Quantity:
        if isinstance(self.value, float) and not math.isfinite(self.value):
            raise ValueError(f"value {self.value} is not a finite number")
        if self.value == TBD and self.status not in (None, "draft"):
            raise ValueError(f"TBD is only allowed while the value is a draft, not {self.status}")
        try:
            unit_of(self.unit)
        except units.UnitError as exc:
            raise ValueError(str(exc)) from None
        if self.origin and self.provenance and self.origin not in ORIGINS[self.provenance]:
            raise ValueError(f"origin {self.origin!r} does not refine provenance {self.provenance!r}")
        if self.uncertainty and self.uncertainty.distribution == "lognormal" and isinstance(self.value, float) and self.value <= 0:
            raise ValueError("a lognormal uncertainty needs a positive value")
        return self


def _dimension_check(dimension: str):
    def check(q: Quantity) -> Quantity:
        replacement = units.legacy_replacement(q.unit)
        try:
            units.check(replacement or q.unit, dimension)
        except units.UnitError as exc:
            raise ValueError(str(exc)) from None
        return q

    return check


class _Dimension:
    """Writes a quantity field's dimension into its JSON Schema as ``x-dimension``. It sits on the
    type, not the field, so a field's own ``meta()`` (its ``x-pac``) cannot overwrite it."""

    def __init__(self, name: str) -> None:
        self.name = name

    def __get_pydantic_json_schema__(self, core_schema: Any, handler: Any) -> dict[str, Any]:
        return {**handler(core_schema), "x-dimension": self.name}


def quantity(dimension: str) -> Any:
    """A ``Quantity`` type whose unit must belong to ``dimension`` (a key of ``units.DIMENSIONS``)."""
    if dimension not in units.DIMENSIONS:
        raise ValueError(f"unknown dimension {dimension!r}")
    return Annotated[Quantity, AfterValidator(_dimension_check(dimension)), _Dimension(dimension)]


class VectorQuantity(Quantity):
    """A vector quantity: several numbers in one unit, e.g. a point ``[x, y, z]``, a size
    ``[length, width, height]`` or a box ``[x0, y0, x1, y1]`` (ADR 0004). Provenance, status and
    the other fields work as for any quantity."""

    value: list[float] | Literal["TBD"]  # type: ignore[assignment]

    @model_validator(mode="after")
    def _finite(self) -> VectorQuantity:
        if isinstance(self.value, list) and not all(math.isfinite(v) for v in self.value):
            raise ValueError("every number of a vector must be finite")
        return self

    def _component(self, i: int, name: str) -> float:
        if not (isinstance(self.value, list) and len(self.value) == 3):
            raise ValueError(f"{name} is a coordinate of a point of three numbers, not of {self.value!r}")
        return self.value[i]

    @property
    def x(self) -> float:
        """A point's first coordinate (east), in ``unit``."""
        return self._component(0, "x")

    @property
    def y(self) -> float:
        """A point's second coordinate (north), in ``unit``."""
        return self._component(1, "y")

    @property
    def z(self) -> float:
        """A point's third coordinate (up), in ``unit``."""
        return self._component(2, "z")


class LegacyPoint(VectorQuantity):
    """A point read from the spelling before ADR 0004, ``{x, y, z, unit}``: a vector quantity like
    any other, which keeps that spelling, and the ``x-<tool>`` keys it carried, on a dump. As
    before ADR 0004, its numbers need not be finite. The validator reports the spelling in a file
    that has a newer one (``pac.value-legacy``)."""

    EXTENSIONS: ClassVar[bool] = True

    @model_validator(mode="after")
    def _finite(self) -> LegacyPoint:  # type: ignore[override]
        return self

    @model_serializer(mode="wrap")
    def _write_extensions_back(self, handler: Any) -> Any:
        x, y, z = self.value if isinstance(self.value, list) else (None, None, None)
        data: dict[str, Any] = {"x": x, "y": y, "z": z, "unit": self.unit}
        data.update(copy.deepcopy(self._extensions))
        return data


class Polyline(Quantity):
    """Points ``[[x, y], ...]`` or ``[[x, y, z], ...]`` in one length unit: a road's or rack's
    axis, a route."""

    value: list[list[float]] | Literal["TBD"]  # type: ignore[assignment]

    @model_validator(mode="after")
    def _points(self) -> Polyline:
        if isinstance(self.value, list):
            if len(self.value) < 2:
                raise ValueError("a polyline needs at least two points")
            sizes = {len(p) for p in self.value}
            if not sizes <= {2, 3} or len(sizes) != 1:
                raise ValueError("every point has two numbers [x, y] or every point three [x, y, z]")
            if not all(math.isfinite(v) for p in self.value for v in p):
                raise ValueError("every number of a polyline must be finite")
        return self


def _count_check(counts: tuple[int, ...], what: str):
    def check(q: VectorQuantity) -> VectorQuantity:
        if isinstance(q.value, list) and counts and len(q.value) not in counts:
            raise ValueError(f"{what} has {' or '.join(map(str, counts))} numbers, not {len(q.value)}")
        return q

    return check


def vector(dimension: str | None, *counts: int, what: str = "the vector") -> Any:
    """A ``VectorQuantity`` type with ``counts`` numbers (any number when empty), its unit of
    ``dimension`` (any unit when None)."""
    if dimension is None:
        return Annotated[VectorQuantity, AfterValidator(_count_check(counts, what))]
    if dimension not in units.DIMENSIONS:
        raise ValueError(f"unknown dimension {dimension!r}")
    return Annotated[
        VectorQuantity,
        AfterValidator(_dimension_check(dimension)),
        AfterValidator(_count_check(counts, what)),
        _Dimension(dimension),
    ]


def _polyline_check(q: Polyline) -> Polyline:
    return _dimension_check("length")(q)  # type: ignore[return-value]


#: Points in the plant frame (x east, y north, z up), sizes and boxes, in a length unit.
Point = vector("length", 2, 3, what="a point")
Point3 = vector("length", 3, what="a point [x, y, z]")
Box2 = vector("length", 4, what="a plan box [x0, y0, x1, y1]")
Box3 = vector("length", 6, what="a box [x0, y0, z0, x1, y1, z1]")
Size3 = vector("length", 3, what="a size [length, width, height]")
#: A polyline in a length unit.
Path3 = Annotated[Polyline, AfterValidator(_polyline_check), _Dimension("length")]


#: Relative tolerance on a composition's sum.
COMPOSITION_TOLERANCE = 1e-4


class Composition(Strict):
    """Fractions keyed by component id. They sum to 1 (or 100 with unit ``%``) within
    ``COMPOSITION_TOLERANCE``; that the keys exist in the component list is a cross-file check."""

    EXTENSIONS = False

    basis: Literal["mass", "mole"]
    unit: Literal["1", "%"] = "1"
    values: dict[Id, Annotated[float, Field(ge=0)]]
    provenance: Provenance | None = None
    status: Status | None = None
    source: str | None = None

    @model_validator(mode="after")
    def _sums_to_one(self) -> Composition:
        if not self.values:
            raise ValueError("a composition needs at least one component")
        total = sum(self.values.values())
        full = 100.0 if self.unit == "%" else 1.0
        if abs(total - full) > COMPOSITION_TOLERANCE * full:
            raise ValueError(f"fractions sum to {total:g}, not {full:g}")
        return self


class Ref(Strict):
    """A reference to a value in another document: ``{ref: "<alias>#<path>"}``.

    The alias is declared in the plant manifest; the path walks keys (``climate.wind``), quoted
    keys (``'upper limit site ambient temperature'``), id selectors (``bunds[bd_tanks]``) and
    filters (``lines[Fluid=steam]``). See ``plant_formats.refs``.
    """

    EXTENSIONS = False

    ref: str = Field(pattern=r"^[a-z][a-z0-9_-]*#.+$")

    @model_validator(mode="after")
    def _parses(self) -> Ref:
        from .refs import parse_ref

        parse_ref(self.ref)
        return self
