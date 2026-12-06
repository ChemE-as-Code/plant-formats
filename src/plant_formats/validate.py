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

from .core import TBD, Composition, Quantity
from .documents import UnknownFormat, model_for
from .findings import Finding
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


def _context_findings(model: BaseModel, file: str, data: Any, lines: dict[Path, int]) -> list[Finding]:
    findings = []
    for path, value, provenance, status in _walk(model, (), None, None):
        where = ".".join(map(str, path))
        line, ids = line_of(path, lines), _ids(path, data)
        if provenance is None:
            findings.append(Finding(file, line, "error", "pac.provenance-missing", f"{where}: no provenance, here or in an enclosing object", "state specified, given, assumed or calculated", ids, path))
        if isinstance(value, Quantity):
            if value.value == TBD and status not in (None, "draft"):
                findings.append(Finding(file, line, "error", "pac.tbd-not-draft", f"{where}: TBD in a {status} value", "give the value, or set status: draft", ids, path))
            if replacement := legacy_replacement(value.unit):
                findings.append(Finding(file, line, "warning", "pac.unit-legacy", f"{where}: unit {value.unit!r} is not UCUM", f"write {replacement!r}", ids, path))
    return findings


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
    path = FsPath(path)
    return validate_text(path.read_text(encoding="utf-8"), str(path))
