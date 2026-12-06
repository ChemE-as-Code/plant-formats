"""Typed bare ids across a plant: an id a field declares with ``meta(of=[...])`` (ADR 0001,
decision 7) names an entry of its target list, e.g. a recipe's ``MaterialID`` one of
``design_basis#MaterialDefinition[*]`` (``pac.id-unresolved``).

The walk is generic (any model, any ``of``), but ``PLANT_CHECKS`` runs it on the lifecycle formats
only (``FORMATS_CHECKED``): the process family checks its component ids itself
(``components.component_findings``), and two checks of one id would report it twice. A target
whose document the plant does not declare is not checked.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from pydantic import BaseModel, ValidationError

from .documents import Document, UnknownFormat, model_for
from .findings import Finding
from .yamlio import Path, line_of

#: The formats whose typed ids ``typed_id_findings`` checks.
FORMATS_CHECKED = ("batchml-recipe", "bcf-review", "review-actions", "issues", "holds", "deviations")

Loaded = dict[str, tuple[str, Any, dict[Path, int]]]


def model_of(data: Any) -> Document | None:
    """The document's model when it is a valid shared format, else None."""
    if not (isinstance(data, dict) and str(data.get("schema", "")).startswith("pac/")):
        return None
    try:
        return model_for(data["schema"]).model_validate(data)
    except (UnknownFormat, ValidationError):
        return None


def format_name(data: Any) -> str | None:
    schema = data.get("schema") if isinstance(data, dict) else None
    return schema.split("/")[1] if isinstance(schema, str) and schema.count("/") == 2 and schema.startswith("pac/") else None


def _x_pac(info: Any) -> dict[str, Any]:
    extra = info.json_schema_extra if isinstance(info.json_schema_extra, dict) else {}
    data = extra.get("x-pac", {})
    return data if isinstance(data, dict) else {}


def typed_ids(node: Any, path: Path = ()) -> Iterator[tuple[Path, str, list[str]]]:
    """Every typed bare id in a model: (data path, id, the targets it may name). A list's items
    and a mapping's keys are ids when the field declares ``of``."""
    if isinstance(node, BaseModel):
        for name, info in type(node).model_fields.items():
            if name not in node.model_fields_set:
                continue
            value, child = getattr(node, name), (*path, info.alias or name)
            targets = _x_pac(info).get("of")
            if targets and isinstance(value, str):
                yield child, value, list(targets)
            elif targets and isinstance(value, (list, dict)):
                items = enumerate(value) if isinstance(value, list) else ((k, k) for k in value)
                yield from (((*child, i), v, list(targets)) for i, v in items if isinstance(v, str))
            else:
                yield from typed_ids(value, child)
    elif isinstance(node, dict):
        for key, value in node.items():
            yield from typed_ids(value, (*path, key))
    elif isinstance(node, (list, tuple)):
        for i, value in enumerate(node):
            yield from typed_ids(value, (*path, i))


def ids_at(data: Any, path: str) -> set[str]:
    """The ids (``id`` or ``ID``) of the entries at ``path``, e.g. ``MaterialDefinition[*]`` or
    ``units[*].items[*]``; a mapping's keys count as its entries' ids."""
    nodes = [data]
    for part in path.split("[*]")[:-1]:
        keys = [k.strip("'\"") for k in part.strip(".").split(".") if k]
        nxt: list[Any] = []
        for node in nodes:
            for key in keys:
                node = node.get(key) if isinstance(node, dict) else None
            if isinstance(node, list):
                nxt.extend(node)
            elif isinstance(node, dict):
                nxt.extend({"id": k} for k in node)
        nodes = nxt
    return {str(node[k]) for node in nodes if isinstance(node, dict) for k in ("id", "ID") if k in node}


def typed_id_findings(loaded: Loaded) -> list[Finding]:
    """``pac.id-unresolved`` for each typed id of a lifecycle document that names no entry."""
    findings: list[Finding] = []
    for file, data, lines in loaded.values():
        if format_name(data) not in FORMATS_CHECKED or (model := model_of(data)) is None:
            continue
        for path, value, targets in typed_ids(model):
            declared = [t for t in targets if t.partition("#")[0] in loaded]
            if not declared:
                continue
            known = set().union(*(ids_at(loaded[t.partition("#")[0]][1], t.partition("#")[2]) for t in declared))
            if value not in known:
                where = ".".join(map(str, path))
                findings.append(Finding(file, line_of(path, lines), "error", "pac.id-unresolved",
                                        f"{where}: {value!r} is not an id of {' or '.join(declared)}",
                                        "use the id of an entry there, or add the entry", (value,), path))
    return findings


PLANT_CHECKS = [typed_id_findings]
