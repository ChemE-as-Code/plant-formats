"""``pac/plant/0.1``: the plant manifest, and the checks that need all of a plant's documents.

The manifest declares the aliases references use (decision 7: in the manifest, not in a README)
and the document order that makes "references point upstream only" a check::

    schema: pac/plant/0.1
    name: Air separation unit
    documents:
      design_basis: design-basis.yaml
      tagging: tagging.yaml
      process: process/process.dexpi.yaml
    order: [design_basis, process, pid, datasheets, layout, safety]

Every YAML document is loaded; one with a ``schema: pac/...`` header is also validated as its
format. Checks that need several documents (a component a composition names, a tag in a list)
live with their format: a module declares them in ``PLANT_CHECKS``, a list of functions taking
the loaded documents (alias -> (file, data, line map)) and returning findings. A document without a header (a tool's own file, during migration) is still searched for
references, so a plant can adopt the manifest before its files move to the shared formats.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from pathlib import Path as FsPath
from typing import Any, Literal

import yaml
from pydantic import Field, field_validator, model_validator

from .core import without_extensions
from .documents import Document
from .findings import Finding
from .refs import RefError, check_upstream, resolve
from .yamlio import Path, line_of, load_with_lines

ALIAS = r"^[a-z][a-z0-9_-]*$"
YAML_SUFFIXES = (".yaml", ".yml")


class Plant(Document):
    """A plant's manifest (``plant.yaml``)."""

    schema_: Literal["pac/plant/0.1"] = Field(alias="schema")
    name: str | None = None
    documents: dict[str, str] = Field(description="Alias -> path of the document, relative to the manifest.")
    order: list[str] = Field(
        default_factory=list,
        description="Aliases from upstream to downstream; a reference may only point to its own or an earlier document.",
    )

    @field_validator("documents")
    @classmethod
    def _aliases(cls, value: dict[str, str]) -> dict[str, str]:
        for alias, path in value.items():
            if not re.fullmatch(ALIAS, alias):
                raise ValueError(f"alias {alias!r}: lower-case letters, digits, '_' and '-', starting with a letter")
            if FsPath(path).is_absolute() or ".." in FsPath(path).parts:
                raise ValueError(f"{alias}: {path!r} must be a path inside the plant directory")
        return value

    @model_validator(mode="after")
    def _order(self) -> Plant:
        unknown = [a for a in self.order if a not in self.documents]
        if unknown:
            raise ValueError(f"order names undeclared documents: {', '.join(unknown)}")
        if len(set(self.order)) != len(self.order):
            raise ValueError("order names a document twice")
        return self


def _refs(node: Any, path: Path = ()) -> Iterator[tuple[Path, str]]:
    """Every ``{ref: "..."}`` value in loaded YAML data, with its path."""
    if isinstance(node, dict):
        if set(node) == {"ref"} and isinstance(node["ref"], str):
            yield path, node["ref"]
            return
        for key, value in node.items():
            yield from _refs(value, (*path, key))
    elif isinstance(node, list):
        for i, value in enumerate(node):
            yield from _refs(value, (*path, i))


def validate_plant(manifest: FsPath, plant: Plant) -> list[Finding]:
    """Findings across the plant's documents: missing files, per-file findings of shared
    formats, and references that do not resolve or point downstream."""
    from .validate import raw_quantity_findings, validate_text

    root = manifest.parent
    findings: list[Finding] = []
    loaded: dict[str, tuple[str, Any, dict[Path, int]]] = {}
    _, manifest_lines = load_with_lines(manifest.read_text(encoding="utf-8"))
    for alias, rel in plant.documents.items():
        path = root / rel
        if not path.is_file():
            findings.append(
                Finding(str(manifest), line_of(("documents", alias), manifest_lines), "error", "pac.document-missing",
                        f"documents.{alias}: {rel} does not exist", "fix the path, or remove the entry", (), ("documents", alias))
            )
            continue
        dexpi = path.name.endswith(".dexpi.yaml")
        if dexpi:
            # pyDEXPI owns the notation (decision 10): it checks the file; here it is only a
            # target of references (lists derive from the P&ID), never checked as quantities
            findings.extend(_dexpi_findings(manifest, alias, path, manifest_lines))
        if path.suffix == ".ifcx":
            from .ifcx import check_ifcx_file

            findings.extend(check_ifcx_file(path))
            continue
        if path.suffix not in YAML_SUFFIXES:
            continue  # an XML, IFC or other file: listed, not searched for references
        text = path.read_text(encoding="utf-8")
        try:
            data, lines = load_with_lines(text)
        except yaml.YAMLError:
            findings.extend(validate_text(text, str(path)))
            continue
        if isinstance(data, dict) and isinstance(data.get("schema"), str) and data["schema"].startswith("pac/"):
            findings.extend(validate_text(text, str(path)))
            data = _shared_data(data)
        elif not dexpi:
            findings.extend(raw_quantity_findings(data, lines, str(path)))
        loaded[alias] = (str(path), data, lines)

    documents = {alias: data for alias, (_, data, _) in loaded.items()}
    for alias, (file, data, lines) in loaded.items():
        for path, text in _refs(data):
            where, line = ".".join(map(str, path)), line_of(path, lines)
            try:
                resolve(text, documents)
            except RefError as exc:
                target = text.partition("#")[0]
                hint = (
                    f"declare {target} in plant.yaml documents" if target not in plant.documents
                    else f"{target} is not a YAML document" if target not in documents
                    else "check the path against the target document"
                )
                findings.append(Finding(file, line, "error", "pac.ref-unresolved", f"{where}: {exc}", hint, (), path))
                continue
            try:
                check_upstream(alias, text, plant.order)
            except RefError as exc:
                findings.append(
                    Finding(file, line, "error", "pac.ref-downstream", f"{where}: {exc}",
                            "move the value upstream, or derive it instead of referring to it", (), path)
                )
    for check in plant_checks():
        findings.extend(check(loaded))
    return findings


def _shared_data(data: dict[str, Any]) -> Any:
    """A shared document's data without its tools' extensions (``x-<tool>``), which the checks
    across the plant, the references and every ``PLANT_CHECKS`` function never read. A document
    that is not valid is left as it is: its own validation reports it."""
    from pydantic import ValidationError

    from .documents import UnknownFormat, model_for

    try:
        model = model_for(data["schema"]).model_validate(data)
    except (UnknownFormat, ValidationError):
        return data
    return without_extensions(data, model)


def _dexpi_findings(manifest: FsPath, alias: str, path: FsPath, manifest_lines: dict[Path, int]) -> list[Finding]:
    """A P&ID or process model in pyDEXPI's YAML notation, checked by pyDEXPI when it is installed
    (``pip install pydexpi[yaml]``); otherwise an ``info`` that it was not checked."""
    if path.name.endswith(".drawing.dexpi.yaml"):
        return []  # read with its model file
    try:
        from pydexpi.loaders.yaml_notation import YamlNotationError, load_yaml_file
    except ImportError:
        return [Finding(str(manifest), line_of(("documents", alias), manifest_lines), "info", "pac.dexpi-unchecked",
                        f"documents.{alias}: {path.name} is DEXPI YAML, not checked here", "install pydexpi with its yaml extra")]
    try:
        load_yaml_file(path)
    except YamlNotationError as exc:
        match = re.match(r"^(?P<file>.+?):(?P<line>\d+): (?P<message>.*)$", str(exc), re.S)
        file, line, message = (match["file"], int(match["line"]), match["message"]) if match else (str(path), 1, str(exc))
        return [Finding(file, line, "error", "pac.dexpi-invalid", message, "see pyDEXPI's YAML notation")]
    return []


def plant_checks() -> list[Any]:
    """Every cross-document check the format modules declare in ``PLANT_CHECKS``."""
    import importlib
    import pkgutil

    import plant_formats

    checks: list[Any] = []
    for module_info in pkgutil.iter_modules(plant_formats.__path__):
        module = importlib.import_module(f"plant_formats.{module_info.name}")
        checks.extend(getattr(module, "PLANT_CHECKS", []))
    return checks


FORMATS = {"plant": {"0.1": Plant}}
