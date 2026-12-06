"""``pac/tagging/0.1``: a plant's tag conventions, and checking tags against them.

Tag patterns are project data, not part of the shared schema: every plant repository ships its
own ``tagging.yaml`` (an owner's convention, or a published preset). The shared format only
fixes how a convention is written. Patterns are ECMA-262 regular expressions, as JSON Schema
uses, with named groups (``(?<unit>...)``); a pattern is anchored by its own ``^`` and ``$``.

The structure follows Plant as Code's tagging format (formats/tagging.overlay.yaml, CC BY 4.0).
"""

from __future__ import annotations

import re
from functools import lru_cache
from typing import ClassVar, Literal

from pydantic import Field, field_validator, model_validator

from .core import Strict, meta
from .documents import Document

#: A DEXPI 2.0.1 class name, or ``PaC.<Class>`` for a class of Plant as Code's profile.
DEXPI_CLASS = r"^(PaC\.)?[A-Z][A-Za-z0-9]*$"


def to_python_regex(pattern: str) -> str:
    """An ECMA-262 pattern in Python's ``re`` syntax: ``(?<name>`` becomes ``(?P<name>``."""
    return re.sub(r"\(\?<(?![=!])", "(?P<", pattern)


@lru_cache(maxsize=256)
def compile_pattern(pattern: str) -> re.Pattern[str]:
    try:
        return re.compile(to_python_regex(pattern))
    except re.error as exc:
        raise ValueError(f"not a valid regular expression: {exc}") from None


class TagPattern(Strict):
    pattern: str = meta(description="ECMA-262 regular expression with named groups, anchored with ^ and $.")

    #: Named groups the pattern must have, per kind of tag (set by subclasses).
    REQUIRED_GROUPS: ClassVar[tuple[str, ...]] = ()

    @field_validator("pattern")
    @classmethod
    def _compiles(cls, value: str) -> str:
        compiled = compile_pattern(value)
        if not (value.startswith("^") and value.endswith("$")):
            raise ValueError("anchor the pattern with ^ and $")
        missing = [g for g in cls.REQUIRED_GROUPS if g not in compiled.groupindex]
        if missing:
            raise ValueError(f"the pattern needs the named group(s) {', '.join(missing)}")
        return value


class EquipmentTag(TagPattern):
    REQUIRED_GROUPS = ("code",)


class LoopPrefix(Strict):
    group: str = meta(description="The equipment-tag group a loop number starts with, e.g. unit.")
    digits: int = Field(ge=1, description="How many of that group's characters the loop number starts with.")


class InstrumentTag(TagPattern):
    REQUIRED_GROUPS = ("letters",)
    loop_prefix: LoopPrefix | None = None


class Structure(Strict):
    unit: str = meta(standard="DEXPI 2.0.1 PlantStructure", description="The DEXPI class a tag's unit group names, e.g. PlantSection.")


class Tagging(Document):
    """A plant's tag conventions (``tagging.yaml``)."""

    schema_: Literal["pac/tagging/0.1"] = Field(alias="schema")
    structure: Structure | None = None
    equipment_tag: EquipmentTag = meta(standard="DEXPI 2.0.1 TagName")
    equipment_codes: dict[str, list[str]] | None = meta(
        default=None, description="An equipment code and the DEXPI classes it may stand for."
    )
    instrument_tag: InstrumentTag = meta(standard="ISA-5.1 letters; DEXPI ProcessInstrumentationFunctionNumber")
    line_number: TagPattern = meta(standard="DEXPI 2.0.1 LineNumber, FluidCode")
    line_designation: TagPattern | None = None
    fluid_codes: dict[str, str] | None = None

    @field_validator("equipment_codes")
    @classmethod
    def _classes(cls, value: dict[str, list[str]] | None) -> dict[str, list[str]] | None:
        for code, classes in (value or {}).items():
            if not classes:
                raise ValueError(f"equipment code {code!r} names no DEXPI class")
            for name in classes:
                if not re.fullmatch(DEXPI_CLASS, name):
                    raise ValueError(f"{name!r} (code {code!r}) is not a DEXPI class name")
        return value

    @model_validator(mode="after")
    def _loop_prefix_group(self) -> Tagging:
        prefix = self.instrument_tag.loop_prefix
        if prefix and prefix.group not in compile_pattern(self.equipment_tag.pattern).groupindex:
            raise ValueError(f"loop_prefix.group {prefix.group!r} is not a group of equipment_tag.pattern")
        return self


TagKind = Literal["equipment", "instrument", "line"]


class TagError(ValueError):
    pass


def match_tag(tag: str, tagging: Tagging, kind: TagKind) -> dict[str, str]:
    """The named groups of ``tag`` under ``tagging``'s convention for ``kind``; ``TagError`` if
    it does not match, or (equipment) its code is not declared."""
    pattern = {"equipment": tagging.equipment_tag, "instrument": tagging.instrument_tag, "line": tagging.line_number}[kind]
    match = compile_pattern(pattern.pattern).fullmatch(tag)
    if not match:
        raise TagError(f"{tag!r} does not match the {kind} tag pattern {pattern.pattern}")
    groups = {k: v for k, v in match.groupdict().items() if v is not None}
    if kind == "equipment" and tagging.equipment_codes is not None and groups.get("code") not in tagging.equipment_codes:
        raise TagError(f"{tag!r}: equipment code {groups.get('code')!r} is not declared in equipment_codes")
    return groups


def dexpi_classes(tag: str, tagging: Tagging) -> list[str]:
    """The DEXPI classes an equipment tag may stand for, from its code."""
    code = match_tag(tag, tagging, "equipment").get("code")
    return list((tagging.equipment_codes or {}).get(code or "", []))


#: Tags of one object under several conventions (owner, EPC, vendor), keyed by scheme name.
#: Each is checked against its own scheme's tagging file.
AlternateTags = dict[str, str]


FORMATS = {"tagging": {"0.1": Tagging}}
