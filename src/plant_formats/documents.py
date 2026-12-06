"""Documents: the ``schema:`` header every shared file starts with, and the format registry.

A shared file names its format and version in its first key: ``schema: pac/<name>/<major.minor>``.
A minor version adds; a major version may break and comes with a migration. A tool refuses a
version it does not know, with a hint, rather than reading it as the nearest one.
"""

from __future__ import annotations

import re

from pydantic import Field

from .core import Provenance, Status, Strict

FORMAT_ID = re.compile(r"^pac/(?P<name>[a-z][a-z0-9-]*)/(?P<version>(0|[1-9][0-9]*)\.(0|[1-9][0-9]*))$")


class Document(Strict):
    """Base of every shared file format. ``provenance`` and ``status`` here are the defaults for
    every quantity in the file that does not state its own."""

    schema_: str = Field(alias="schema", description="pac/<name>/<major.minor>")
    profiles: list[str] = Field(default_factory=list, description="Profiles the file also follows, e.g. pac-process.")
    provenance: Provenance | None = None
    status: Status | None = None


class UnknownFormat(ValueError):
    def __init__(self, message: str, hint: str) -> None:
        super().__init__(message)
        self.hint = hint


def formats() -> dict[str, dict[str, type[Document]]]:
    """Every format this package reads: name -> version -> model.

    Each format lives in its own module of this package and declares what it reads in a
    module-level ``FORMATS = {"<name>": {"<version>": Model}}``; adding a format adds a module.
    """
    import importlib
    import pkgutil

    import plant_formats

    found: dict[str, dict[str, type[Document]]] = {}
    for module_info in pkgutil.iter_modules(plant_formats.__path__):
        module = importlib.import_module(f"plant_formats.{module_info.name}")
        for name, versions in getattr(module, "FORMATS", {}).items():
            if name in found:
                raise RuntimeError(f"format {name!r} declared by two modules")
            found[name] = dict(versions)
    return dict(sorted(found.items()))


def model_for(schema_id: object) -> type[Document]:
    """The model for a ``schema:`` header, or ``UnknownFormat`` with a hint."""
    if not isinstance(schema_id, str):
        raise UnknownFormat("the file has no schema: header", "start the file with schema: pac/<name>/<major.minor>")
    match = FORMAT_ID.match(schema_id)
    if not match:
        raise UnknownFormat(f"{schema_id!r} is not a format id", "write pac/<name>/<major.minor>, e.g. pac/tagging/0.1")
    known = formats()
    name, version = match["name"], match["version"]
    if name not in known:
        raise UnknownFormat(f"unknown format {name!r}", f"known formats: {', '.join(sorted(known))}")
    if version not in known[name]:
        versions = ", ".join(sorted(known[name]))
        return_hint = (
            f"this version of plant-formats reads {name} {versions}; "
            "upgrade plant-formats for a newer version, or migrate an older file"
        )
        raise UnknownFormat(f"unknown version {version} of {name}", return_hint)
    return known[name][version]
