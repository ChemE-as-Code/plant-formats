"""Plant as Code's format overlays, generated from the models (ADR 0001, decision 3).

Plant as Code's tools (Acceleer's ``acc``) read a format through its overlay
(``schema: pac/format-overlay/0.1``, after PaC's formats/*.overlay.yaml, CC BY 4.0): the format's
top-level sections with the standard each follows, and every field path with its type, mode and
dimension. The overlay is derived here from the same models as the JSON Schema, so the two never
disagree::

    sections:
      - {path: equipment_tag, standard: DEXPI 2.0.1 TagName}
    fields:
      - {path: equipment_tag.pattern, type: text, mode: value, required: true, note: ...}
      - {path: "equipment_codes[*]", type: list, mode: value}

A path walks keys with ``.`` and list items or mapping values with ``[*]``; a key that is not a
plain name is quoted (``climate.'upper limit site ambient temperature'``), as in references.
``required: true`` means every file has the field: it and every field above it are required,
and no list or mapping lies between. Field metadata comes from ``meta()`` (``x-pac``); the
description is the note. A field that takes more than one shape (a line end: an id or a
``{boundary, description}`` mapping) has ``type`` for the first and ``also`` for the others; a
mapping's fields are listed below its path either way.

Every object of a format may carry a tool's extension keys (``x-<tool>``, ADR 0003): the overlay's
``extensions`` names their pattern, and a tool ignores keys that match it.
"""

from __future__ import annotations

import re
import types
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, time
from enum import Enum
from pathlib import Path
from typing import Annotated, Any, Literal, Union, get_args, get_origin

import yaml
from pydantic import BaseModel
from pydantic.fields import FieldInfo

from .core import EXTENSION_KEY, Composition, Quantity, Ref, _Dimension
from .documents import Document, formats

OVERLAY_SCHEMA = "pac/format-overlay/0.1"
HEADER = "# Generated from the plant-formats models by `plant-formats overlay`; do not edit.\n"

_PLAIN_KEY = re.compile(r"^[A-Za-z0-9_\-]+$")


@dataclass(frozen=True)
class _Shape:
    """What a field holds, as far as an overlay tells it."""

    type: str | None  # None: anything (no type in the overlay)
    dimension: str | None = None
    ref: bool = False  # a Ref is also accepted
    model: type[BaseModel] | None = None  # fields below, joined with "."
    item: Any = None  # the annotation of list items or mapping values, joined with "[*]"
    also: tuple[_Shape, ...] = ()  # the other shapes a union takes


def _dimension(extras: Sequence[Any]) -> str | None:
    """The dimension ``quantity()`` attached to a type, if any."""
    for extra in extras:
        if isinstance(extra, _Dimension):
            return extra.name
    return None


def _shape(annotation: Any, extras: Sequence[Any] = ()) -> _Shape:
    """The overlay shape of a type annotation; ``extras`` is metadata pydantic split off it."""
    origin = get_origin(annotation)
    if origin is Annotated:
        base, *more = get_args(annotation)
        return _shape(base, (*extras, *more))
    if origin in (Union, types.UnionType):
        shapes = [_shape(a, extras) for a in get_args(annotation) if a is not type(None)]
        values = [s for s in shapes if s.type != "ref"]
        if not values:
            return shapes[0]
        first, *others = values
        also = [*first.also]
        for other in others:
            for shape in (other, *other.also):
                if shape.type != first.type and all(shape.type != s.type for s in also):
                    also.append(shape)
        return _Shape(first.type, first.dimension, any(s.ref or s.type == "ref" for s in shapes), first.model, first.item, tuple(also))
    if origin is Literal:
        kinds = {type(v) for v in get_args(annotation)}
        return _Shape("bool" if kinds == {bool} else "number" if kinds <= {int, float} else "text")
    if origin is not None and isinstance(origin, type):
        args = get_args(annotation)
        if issubclass(origin, Mapping):
            return _Shape("mapping", item=args[1] if len(args) == 2 else Any)
        if issubclass(origin, Sequence | set | frozenset) and not issubclass(origin, str):
            homogeneous = len(args) == 1 or (len(args) == 2 and args[1] is Ellipsis)
            return _Shape("list", item=args[0] if args and homogeneous else Any)
    if isinstance(annotation, type) and issubclass(annotation, Quantity):
        return _Shape("quantity", _dimension(extras))
    if annotation is Ref:
        return _Shape("ref", ref=True)
    if annotation is Composition:
        return _Shape("composition")
    if isinstance(annotation, type):
        if issubclass(annotation, bool):
            return _Shape("bool")
        if issubclass(annotation, int | float):
            return _Shape("number")
        if issubclass(annotation, str | Enum | date | datetime | time):
            return _Shape("text")
        if issubclass(annotation, BaseModel):
            return _Shape("mapping", model=annotation)
        if issubclass(annotation, Mapping):
            return _Shape("mapping", item=Any)
        if issubclass(annotation, list | tuple | set | frozenset):
            return _Shape("list", item=Any)
    return _Shape(None)


def _key(name: str) -> str:
    return name if _PLAIN_KEY.match(name) else f"'{name}'"


def _x_pac(info: FieldInfo) -> dict[str, Any]:
    extra = info.json_schema_extra if isinstance(info.json_schema_extra, dict) else {}
    data = extra.get("x-pac", {})
    return data if isinstance(data, dict) else {}


def _own_fields(model: type[BaseModel]) -> dict[str, FieldInfo]:
    """A model's fields, without a document's header fields (schema, profiles, defaults)."""
    skip = Document.model_fields if issubclass(model, Document) else {}
    return {name: info for name, info in model.model_fields.items() if name not in skip}


class _Walker:
    def __init__(self) -> None:
        self.fields: list[dict[str, Any]] = []

    def entry(self, path: str, shape: _Shape, *, mode: str, inherited: dict[str, Any], field: dict[str, Any]) -> None:
        """Append the entry for ``path``; ``field`` holds what only a model field has (standard,
        cfihos, required, note), ``inherited`` what a field passes to its items (dimension, of)."""
        kind = shape.type
        if kind == "text" and inherited.get("of"):
            kind = "id"
        if kind == "ref" and mode == "value":
            mode = "ref"
        elif shape.ref and mode == "value":
            mode = "value_or_ref"
        entry: dict[str, Any] = {"path": path}
        for key in ("standard", "cfihos"):
            if field.get(key):
                entry[key] = field[key]
        if kind:
            entry["type"] = kind
        if shape.also:
            entry["also"] = [s.type for s in shape.also if s.type]
        if kind == "quantity" and (shape.dimension or inherited.get("dimension")):
            entry["dimension"] = shape.dimension or inherited["dimension"]
        if kind == "id":
            entry["of"] = list(inherited["of"])
        entry["mode"] = mode
        if field.get("required"):
            entry["required"] = True
        if field.get("note"):
            entry["note"] = field["note"]
        self.fields.append(entry)

    def model(self, model: type[BaseModel], prefix: str, required: bool, mode: str, seen: tuple[type, ...]) -> None:
        if model in seen:
            return  # a recursive model: its fields are already listed above
        for name, info in _own_fields(model).items():
            x = _x_pac(info)
            path = f"{prefix}.{_key(info.alias or name)}" if prefix else _key(info.alias or name)
            shape = _shape(info.annotation, info.metadata)
            field_mode = "derived" if mode == "derived" else x.get("mode", "value")
            is_required = required and info.is_required()
            field = {
                "standard": x.get("standard") if prefix else None,  # a section's standard is in sections
                "cfihos": x.get("cfihos"),
                "required": is_required,
                "note": info.description,
            }
            inherited = {"dimension": x.get("dimension"), "of": x.get("of")}
            self.entry(path, shape, mode=field_mode, inherited=inherited, field=field)
            self.below(path, shape, is_required, field_mode, inherited, (*seen, model))

    def below(self, path: str, shape: _Shape, required: bool, mode: str, inherited: dict[str, Any], seen: tuple[type, ...]) -> None:
        """The entries under ``path``: a nested model's fields, or the items of a list or mapping."""
        item_mode = "derived" if mode == "derived" else "value"
        for one in (shape, *shape.also):
            if one.model is not None:
                self.model(one.model, path, required and one is shape, item_mode, seen)
            elif one.item is not None:
                item = _shape(one.item)
                self.entry(f"{path}[*]", item, mode=item_mode, inherited=inherited, field={})
                self.below(f"{path}[*]", item, False, item_mode, inherited, seen)


def _section(name: str, info: FieldInfo) -> dict[str, Any]:
    section: dict[str, Any] = {"path": _key(name), "standard": _x_pac(info).get("standard") or "pac"}
    shape = _shape(info.annotation, info.metadata)
    if shape.model is not None:
        children = {(i.alias or n): _x_pac(i).get("cfihos") for n, i in _own_fields(shape.model).items()}
        if any(children.values()):
            section["rdl"] = "cfihos"
            section["names"] = [n for n, cfihos in children.items() if cfihos]
            section["own"] = [n for n, cfihos in children.items() if not cfihos]
    return section


def _version_key(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))


def overlay(name: str, versions: Mapping[str, type[Document]]) -> dict[str, Any]:
    """The overlay of format ``name``: its fields from the newest version, every version listed."""
    ordered = sorted(versions, key=_version_key)
    model = versions[ordered[-1]]
    walker = _Walker()
    walker.model(model, "", True, "value", ())
    return {
        "schema": OVERLAY_SCHEMA,
        "format": name,
        "documents": [name.replace("-", "_")],
        "schemas": [f"pac/{name}/{v}" for v in ordered],
        "extensions": {"keys": EXTENSION_KEY, "note": "A tool's own data on any object (ADR 0003): ignore keys that match."},
        "sections": [_section(info.alias or n, info) for n, info in _own_fields(model).items()],
        "fields": walker.fields,
    }


def all_overlays() -> dict[str, dict[str, Any]]:
    """File name -> overlay, one per format."""
    return {f"{name}.overlay.yaml": overlay(name, versions) for name, versions in sorted(formats().items())}


class _Dumper(yaml.SafeDumper):
    def increase_indent(self, flow: bool = False, indentless: bool = False) -> None:
        super().increase_indent(flow, False)  # indent list items under their key, as PaC writes


def render(data: dict[str, Any]) -> str:
    """YAML with one flow mapping per section and field, as PaC writes its overlays."""
    text = yaml.dump(data, Dumper=_Dumper, sort_keys=False, default_flow_style=None, allow_unicode=True, width=10**6)
    return HEADER + re.sub(r"^(sections|fields):", r"\n\1:", text, flags=re.M)


def write(directory: Path) -> list[Path]:
    directory.mkdir(parents=True, exist_ok=True)
    written = []
    for file, data in all_overlays().items():
        path = directory / file
        path.write_text(render(data), encoding="utf-8")
        written.append(path)
    return written


def stale(directory: Path) -> list[str]:
    """Overlay files in ``directory`` that differ from what the models generate."""
    out = []
    for file, data in all_overlays().items():
        path = directory / file
        if not path.exists() or path.read_text(encoding="utf-8") != render(data):
            out.append(file)
    return out
