"""Validate shared files: syntax, schema header, model, then the rules that need context.

Layer 1 of the four validation layers (syntactic, per file). Cross-file layers (references,
semantic consistency) build on ``plant_formats.refs`` and run in the tools that know a plant's
documents; physical and safety rules stay in each tool.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path as FsPath
from typing import Any

import yaml
from pydantic import BaseModel, ValidationError

from .core import (
    LEGACY_PROVENANCE,
    TBD,
    Composition,
    LegacyPoint,
    Quantity,
    VectorQuantity,
    without_extensions,
)
from .documents import UnknownFormat, model_for
from .findings import Finding, Level
from .units import legacy_replacement
from .yamlio import Path, line_of, load_with_lines

_RULES = {
    "extra_forbidden": ("pac.field-unknown", "remove it, or check its spelling against the format"),
    "missing": ("pac.field-missing", "add it"),
}


def _data_path(loc: tuple[Any, ...], data: Any) -> Path:
    """The part of a pydantic error location that walks the data (internal steps dropped)."""
    path: list[object] = []
    node = data
    for step in loc:
        if isinstance(node, dict) and step in node:
            path.append(step)
            node = node[step]
        elif isinstance(node, list) and isinstance(step, int) and 0 <= step < len(node):
            path.append(step)
            node = node[step]
    return tuple(path)


def _ids(path: Path, data: Any) -> tuple[str, ...]:
    """The id of the innermost object on ``path`` that has one."""
    found: str | None = None
    node = data
    for step in path:
        if isinstance(node, dict) and isinstance(node.get("id"), str):
            found = node["id"]
        try:
            node = node[step]  # type: ignore[index]
        except (KeyError, IndexError, TypeError):
            break
    if isinstance(node, dict) and isinstance(node.get("id"), str):
        found = node["id"]
    return (found,) if found else ()


def _model_findings(exc: ValidationError, file: str, data: Any, lines: dict[Path, int]) -> list[Finding]:
    grouped: dict[tuple[Path, str], list[str]] = {}
    hints: dict[tuple[Path, str], str] = {}
    for error in exc.errors(include_url=False):
        path = _data_path(error["loc"], data)
        rule, hint = _RULES.get(error["type"], ("pac.value-invalid", ""))
        if error["type"] == "missing":
            name = error["loc"][-1]
            message = f"{name} is required"
        else:
            message = error["msg"].removeprefix("Value error, ")
        key = (path, rule)
        grouped.setdefault(key, [])
        if message not in grouped[key]:
            grouped[key].append(message)
        hints[key] = hint
    findings = []
    for (path, rule), messages in grouped.items():
        where = ".".join(map(str, path)) or "document"
        message = messages[0] if len(messages) == 1 else "; or ".join(messages)
        if rule == "pac.field-unknown":
            message = f"unknown field {where}"
        findings.append(Finding(file, line_of(path, lines), "error", rule, f"{where}: {message}" if rule != "pac.field-unknown" else message, hints[(path, rule)], _ids(path, data), path))
    return findings


def _walk(node: Any, path: Path, provenance: str | None, status: str | None) -> Iterator[tuple[Path, Any, str | None, str | None]]:
    """Every Quantity and Composition under ``node``, with the provenance and status in force."""
    if isinstance(node, (Quantity, Composition)):
        yield path, node, node.provenance or provenance, node.status or status
        return
    if isinstance(node, BaseModel):
        provenance = getattr(node, "provenance", None) or provenance
        status = getattr(node, "status", None) or status
        for name, info in type(node).model_fields.items():
            if name not in node.model_fields_set:
                continue
            yield from _walk(getattr(node, name), (*path, info.alias or name), provenance, status)
    elif isinstance(node, dict):
        for key, value in node.items():
            yield from _walk(value, (*path, key), provenance, status)
    elif isinstance(node, (list, tuple)):
        for i, value in enumerate(node):
            yield from _walk(value, (*path, i), provenance, status)


def _quantity_rules(
    value: Quantity | Composition,
    provenance: str | None,
    status: str | None,
    file: str,
    path: Path,
    line: int,
    ids: tuple[str, ...],
    level: Level,
    ask_provenance: bool = True,
) -> list[Finding]:
    """The rules that need a quantity's context: inherited provenance and status, legacy units."""
    where = ".".join(map(str, path))
    findings = []
    if provenance is None and ask_provenance:
        findings.append(Finding(file, line, level, "pac.provenance-missing", f"{where}: no provenance, here or in an enclosing object", "state specified, given, assumed or calculated", ids, path))
    if isinstance(value, Quantity):
        if value.value == TBD and status not in (None, "draft"):
            findings.append(Finding(file, line, level, "pac.tbd-not-draft", f"{where}: TBD in a {status} value", "give the value, or set status: draft", ids, path))
        if replacement := legacy_replacement(value.unit):
            findings.append(Finding(file, line, "warning", "pac.unit-legacy", f"{where}: unit {value.unit!r} is not UCUM", f"write {replacement!r}", ids, path))
    return findings


def _legacy_provenance(data: Any, path: Path = ()) -> Iterator[Path]:
    """Every place a legacy provenance word is written."""
    if isinstance(data, dict):
        if data.get("provenance") in LEGACY_PROVENANCE:
            yield (*path, "provenance")
        for key, value in data.items():
            yield from _legacy_provenance(value, (*path, key))
    elif isinstance(data, list):
        for i, value in enumerate(data):
            yield from _legacy_provenance(value, (*path, i))


def _legacy_provenance_findings(data: Any, file: str, lines: dict[Path, int]) -> list[Finding]:
    findings = []
    for path in _legacy_provenance(data):
        word = data
        for step in path:
            word = word[step]
        findings.append(Finding(file, line_of(path, lines), "warning", "pac.provenance-legacy", f"{'.'.join(map(str, path))}: {word!r} is a legacy provenance word", f"write {LEGACY_PROVENANCE[word]}", _ids(path, data), path))
    return findings


def _context_findings(model: BaseModel, file: str, data: Any, lines: dict[Path, int]) -> list[Finding]:
    # A tool's extension is its own business: no legacy word in one is reported.
    findings = _legacy_provenance_findings(without_extensions(data, model), file, lines)
    # A point in the spelling before ADR 0004 is a 0.2 file's own: no warning, and no provenance,
    # which 0.2 could not write. A 0.3 file is told to write its own spelling, and asked a
    # provenance of every point; a 0.2 file in 0.3's spelling, which a 0.2 reader refuses.
    old_points = data.get("schema") in _OLD_POINT_SCHEMAS
    for path, value, provenance, status in _walk(model, (), None, None):
        line, ids = line_of(path, lines), _ids(path, data)
        where = ".".join(map(str, path))
        legacy = isinstance(value, LegacyPoint)
        if legacy and not old_points:
            findings.append(Finding(file, line, "warning", "pac.value-legacy", f"{where}: a point spelled {{x, y, z, unit}}, as before ADR 0004", f"write {{value: {list(value.value)}, unit: {value.unit!r}}}", ids, path))
        elif old_points and not legacy and isinstance(value, VectorQuantity):
            findings.append(Finding(file, line, "warning", "pac.schema-version", f"{where}: a point in 0.3's spelling in a {data['schema']} file, which a 0.2 reader refuses", f"write schema: {_OLD_POINT_SCHEMAS[data['schema']]}, or the point as {{x, y, z, unit}}", ids, path))
        findings += _quantity_rules(value, provenance, status, file, path, line, ids, "error", ask_provenance=not (legacy and old_points))
    return findings


#: The formats that spelled a point ``{x, y, z, unit}``, and the version that spells it as a vector
#: quantity (ADR 0004).
_OLD_POINT_SCHEMAS = {"pac/hazardous-areas/0.2": "pac/hazardous-areas/0.3"}


def raw_quantity_findings(data: Any, lines: dict[Path, int], file: str) -> list[Finding]:
    """Check every quantity-shaped mapping (one with ``value`` and ``unit``) in a file that has
    no shared format yet, as a migration aid. Every finding is a warning: the file is not a
    shared format, so nothing in it is wrong yet."""
    findings: list[Finding] = []

    def walk(node: Any, path: Path, provenance: str | None, status: str | None) -> None:
        if isinstance(node, dict):
            if "value" in node and "unit" in node:
                ids, line = _ids(path, data), line_of(path, lines)
                try:
                    quantity = Quantity.model_validate(node)
                except ValidationError as exc:
                    for f in _model_findings(exc, file, node, {(): line}):
                        full = ".".join(map(str, (*path, *f.path)))
                        message = f"unknown field {full}" if f.rule == "pac.field-unknown" else f"{full}: {f.message.split(': ', 1)[-1]}"
                        findings.append(Finding(file, line, "warning", f.rule, message, f.hint, ids, (*path, *f.path)))
                    return
                findings.extend(_quantity_rules(quantity, quantity.provenance or provenance, quantity.status or status, file, path, line, ids, "warning"))
                return
            if isinstance(node.get("provenance"), str):
                provenance = node["provenance"]
            if isinstance(node.get("status"), str):
                status = node["status"]
            for key, value in node.items():
                walk(value, (*path, key), provenance, status)
        elif isinstance(node, list):
            for i, value in enumerate(node):
                walk(value, (*path, i), provenance, status)

    walk(data, (), None, None)
    return _legacy_provenance_findings(data, file, lines) + findings


def validate_text(text: str, file: str = "<text>") -> list[Finding]:
    """Every finding for one shared file's text."""
    try:
        data, lines = load_with_lines(text)
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        line = mark.line + 1 if mark else 1
        return [Finding(file, line, "error", "pac.yaml-syntax", str(getattr(exc, "problem", exc)), "fix the YAML syntax")]
    if not isinstance(data, dict):
        return [Finding(file, 1, "error", "pac.schema-missing", "the file is not a mapping with a schema: header", "start the file with schema: pac/<name>/<major.minor>")]
    try:
        model_cls = model_for(data.get("schema"))
    except UnknownFormat as exc:
        rule = "pac.schema-missing" if "schema" not in data else "pac.schema-unknown"
        return [Finding(file, line_of(("schema",), lines), "error", rule, str(exc), exc.hint, (), ("schema",))]
    try:
        model = model_cls.model_validate(data)
    except ValidationError as exc:
        return _model_findings(exc, file, data, lines)
    return _context_findings(model, file, data, lines)


def validate_file(path: str | FsPath) -> list[Finding]:
    """Findings for one file; for a plant manifest (or a directory holding ``plant.yaml``),
    also for every document it declares and the references between them."""
    path = FsPath(path)
    if path.is_dir():
        path = path / "plant.yaml"
    text = path.read_text(encoding="utf-8")
    findings = validate_text(text, str(path))
    if not any(f.level == "error" for f in findings):
        data = yaml.safe_load(text)
        if isinstance(data, dict) and str(data.get("schema", "")).startswith("pac/plant/"):
            from .deviations import apply_plant_deviations
            from .plant import Plant, validate_plant

            plant = Plant.model_validate(data)
            findings = apply_plant_deviations(path, plant, findings + validate_plant(path, plant))
    return findings
