"""JSON Schema 2020-12 generated from the models: the language-neutral contract.

Tools that do not run Python (Acceleer's ``acc``, editors through yaml-language-server) validate
against these files. Checks JSON Schema cannot express (a unit's dimension, an inherited
provenance) are named in each field's description and run in ``plant_formats.validate``.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pydantic import BaseModel, TypeAdapter

from .core import Composition, Quantity, Range, Ref, Uncertainty, VectorQuantity
from .documents import formats

BASE_URL = "https://raw.githubusercontent.com/ChemE-as-Code/plant-formats/main/schemas/"
DIALECT = "https://json-schema.org/draft/2020-12/schema"

CORE_TYPES: dict[str, type[BaseModel]] = {
    "Quantity": Quantity,
    "VectorQuantity": VectorQuantity,
    "Composition": Composition,
    "Ref": Ref,
    "Uncertainty": Uncertainty,
    "Range": Range,
}


def _header(schema: dict[str, Any], file: str, title: str) -> dict[str, Any]:
    return {"$schema": DIALECT, "$id": BASE_URL + file, "title": title, **schema}


def core_schema() -> dict[str, Any]:
    defs: dict[str, Any] = {}
    for name, model in CORE_TYPES.items():
        schema = TypeAdapter(model).json_schema(ref_template="#/$defs/{model}")
        defs.update(schema.pop("$defs", {}))
        defs[name] = schema
    return _header({"$defs": dict(sorted(defs.items()))}, "core.schema.json", "plant-formats core types")


def _frozen_models() -> dict[tuple[str, str], type[BaseModel]]:
    """Versions whose published schema is generated from frozen models, not the reading model:
    the reader of a later version reads the older files too, and must not widen their schema."""
    from ._hazardous_areas_0_2 import HazardousAreas as HazardousAreas02

    return {("hazardous-areas", "0.2"): HazardousAreas02}


def format_schemas() -> dict[str, dict[str, Any]]:
    """File name -> schema, one per format version."""
    out = {}
    frozen = _frozen_models()
    for name, versions in formats().items():
        for version, model in versions.items():
            model = frozen.get((name, version), model)
            file = f"{name}-{version}.schema.json"
            out[file] = _header(model.model_json_schema(by_alias=True), file, f"pac/{name}/{version}")
    return out


def all_schemas() -> dict[str, dict[str, Any]]:
    return {"core.schema.json": core_schema(), **format_schemas()}


def render(schema: dict[str, Any]) -> str:
    return json.dumps(schema, indent=2, ensure_ascii=False, sort_keys=False) + "\n"


def write(directory: Path) -> list[Path]:
    directory.mkdir(parents=True, exist_ok=True)
    written = []
    for file, schema in all_schemas().items():
        path = directory / file
        path.write_text(render(schema), encoding="utf-8")
        written.append(path)
    from .ifcx import write_namespace

    return written + write_namespace(directory)


def stale(directory: Path) -> list[str]:
    """Schema files in ``directory`` that differ from what the models generate."""
    out = []
    for file, schema in all_schemas().items():
        path = directory / file
        if not path.exists() or path.read_text(encoding="utf-8") != render(schema):
            out.append(file)
    from .ifcx import stale_namespace

    return out + stale_namespace(directory)
