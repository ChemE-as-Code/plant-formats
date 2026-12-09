"""``pac/components/0.1``: the chemical components a plant uses, and the check that every
composition names one of them.

The component list is the one place a component's id is declared: compositions (decision 8),
recoveries, interaction parameters and every other value keyed by component are keyed by these
ids, and a DEXPI process model's ``MaterialComponents`` carry the same ids. Each entry is a DEXPI
2.0.1 ``PureMaterialComponent`` or ``CustomMaterialComponent`` (``Label``, ``ChEBI_identifier``,
``IUPAC_identifier``, ``ProjectReference``) with the pure-component constants of Plant as Code's
``pac-process`` profile (``CASRegistryNumber``, ``MolecularWeight``, ``HeatOfVaporization``,
``FlashPoint``, ..., the per-component properties of PaC's simulation basis 0.1, CC BY 4.0).

The cross-file check (``component_findings``) runs over a plant's loaded documents: every
composition in them names a component of the list.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from typing import Any, Literal

from pydantic import Field, field_validator, model_validator

from .core import Id, Provenance, Status, Strict, is_extension_key, meta, quantity
from .documents import Document
from .findings import Finding
from .yamlio import Path, line_of

_DEXPI = "DEXPI 2.0.1 Process"
_PAC = "pac-process profile (PaC.{})"

#: A CAS Registry Number: two to seven digits, two digits, a check digit.
CAS_PATTERN = r"^[1-9][0-9]{1,6}-[0-9]{2}-[0-9]$"


def cas_check_digit(cas: str) -> bool:
    """Whether a CAS Registry Number's last digit is its check digit (CAS's published rule:
    the other digits, from the right, weighted 1, 2, 3, ..., summed, modulo 10)."""
    digits = cas.replace("-", "")
    body, check = digits[:-1], int(digits[-1])
    return sum(i * int(d) for i, d in enumerate(reversed(body), start=1)) % 10 == check


class Component(Strict):
    """One chemical component (DEXPI 2.0.1 MaterialComponent), a pure compound or a custom
    (pseudo) component; its provenance and status are the defaults for its quantities."""

    id: Id = meta(standard=f"{_DEXPI} MaterialComponent.Identifier", description="The id compositions and every component-keyed value use.")
    class_: Literal["PureMaterialComponent", "CustomMaterialComponent"] = meta(
        default="PureMaterialComponent", alias="class", standard=_DEXPI
    )
    Label: str = meta(standard=f"{_DEXPI} MaterialComponent")
    Description: str | None = meta(default=None, standard=f"{_DEXPI} MaterialComponent")
    ChEBI_identifier: str | None = meta(default=None, standard=f"{_DEXPI} PureMaterialComponent", description="e.g. CHEBI:17997")
    IUPAC_identifier: str | None = meta(default=None, standard=f"{_DEXPI} PureMaterialComponent")
    ProjectReference: str | None = meta(
        default=None, standard=f"{_DEXPI} CustomMaterialComponent", description="Where a custom component (a pseudocomponent) is defined."
    )
    CASRegistryNumber: str | None = meta(default=None, standard=_PAC.format("CASRegistryNumber"), pattern=CAS_PATTERN)
    MolecularFormula: str | None = meta(default=None, standard="pac-process profile", description="Hill notation, e.g. CO2, Ar, H2O.")
    MolecularWeight: quantity("molar_mass") | None = meta(default=None, standard=_PAC.format("MolecularWeight"))  # type: ignore[valid-type]
    NormalBoilingPoint: quantity("temperature") | None = meta(default=None, standard="pac-process profile", description="At 101.325 kPa.")  # type: ignore[valid-type]
    HeatOfVaporization: quantity("specific_energy") | None = meta(default=None, standard=_PAC.format("HeatOfVaporization"))  # type: ignore[valid-type]
    FlashPoint: quantity("temperature") | None = meta(default=None, standard=_PAC.format("FlashPoint"))  # type: ignore[valid-type]
    Flammable: bool | None = meta(default=None, standard=_PAC.format("Flammable"))
    GasGroup: Literal["I", "IIA", "IIB", "IIC"] | None = meta(default=None, standard=_PAC.format("GasGroup"), description="Explosion group, IEC 60079-20-1 names.")
    AutoIgnitionTemperature: quantity("temperature") | None = meta(default=None, standard=_PAC.format("AutoIgnitionTemperature"))  # type: ignore[valid-type]
    LowerExplosionLimit: quantity("dimensionless") | None = meta(default=None, standard=_PAC.format("LowerExplosionLimit"), description="Volume fraction in air.")  # type: ignore[valid-type]
    UpperExplosionLimit: quantity("dimensionless") | None = meta(default=None, standard="pac-process profile", description="Volume fraction in air.")  # type: ignore[valid-type]
    provenance: Provenance | None = None
    status: Status | None = None
    source: str | None = meta(default=None, description="Where the identifiers and constants come from.")
    note: str | None = None

    @field_validator("CASRegistryNumber")
    @classmethod
    def _cas(cls, value: str | None) -> str | None:
        if value is not None and not cas_check_digit(value):
            raise ValueError(f"{value!r}: the check digit is wrong")
        return value

    @model_validator(mode="after")
    def _kind(self) -> Component:
        if self.class_ == "CustomMaterialComponent":
            pure = [n for n in ("ChEBI_identifier", "IUPAC_identifier", "CASRegistryNumber") if getattr(self, n) is not None]
            if pure:
                raise ValueError(f"a CustomMaterialComponent has no {', '.join(pure)}; make it a PureMaterialComponent")
        elif self.ProjectReference is not None:
            raise ValueError("ProjectReference belongs to a CustomMaterialComponent")
        return self


class Components(Document):
    """A plant's component list (``components.yaml``)."""

    schema_: Literal["pac/components/0.1"] = Field(alias="schema")
    description: str | None = None
    components: list[Component] = meta(standard=f"{_DEXPI} ProcessModel.MaterialComponents", min_length=1)

    @model_validator(mode="after")
    def _unique(self) -> Components:
        for key in ("id", "CASRegistryNumber"):
            seen: set[str] = set()
            for component in self.components:
                value = getattr(component, key)
                if value is None:
                    continue
                if value in seen:
                    raise ValueError(f"components: {key} {value!r} appears twice")
                seen.add(value)
        return self


FORMATS = {"components": {"0.1": Components}}


# ---------------------------------------------------------------------------------------------
# Across the plant: every composition names a component of the list.

#: The plant check's rule id.
RULE = "pac.component-unknown"


def _compositions(node: Any, path: Path = ()) -> Iterator[tuple[Path, dict[str, Any]]]:
    """Every composition-shaped mapping (``basis`` and a ``values`` mapping) with its path."""
    if isinstance(node, dict):
        if node.get("basis") in ("mass", "mole") and isinstance(node.get("values"), dict):
            yield path, node
            return
        for key, value in node.items():
            if not is_extension_key(key):
                yield from _compositions(value, (*path, key))
    elif isinstance(node, list):
        for i, value in enumerate(node):
            yield from _compositions(value, (*path, i))


#: Other values keyed by, or naming, component ids, per format: a path pattern (``*`` is any key
#: or list index) and whether the component ids are the keys of the mapping there.
KEYED: dict[str, list[tuple[tuple[str, ...], bool]]] = {
    "simulation-basis": [
        (("property_method", "compounds"), True),
        (("property_method", "interaction_parameters", "*", "components"), False),
        (("specs", "*", "recoveries"), True),
    ],
}


def _at(node: Any, pattern: tuple[str, ...], path: Path = ()) -> Iterator[tuple[Path, Any]]:
    if not pattern:
        yield path, node
        return
    head, rest = pattern[0], pattern[1:]
    if isinstance(node, dict):
        items = node.items() if head == "*" else ([(head, node[head])] if head in node else [])
    elif isinstance(node, list) and head == "*":
        items = enumerate(node)
    else:
        return
    for key, value in items:
        yield from _at(value, rest, (*path, key))


def _format_name(data: Any) -> str | None:
    schema = data.get("schema") if isinstance(data, dict) else None
    match = re.match(r"^pac/([a-z][a-z0-9-]*)/", schema) if isinstance(schema, str) else None
    return match[1] if match else None


def component_findings(loaded: dict[str, tuple[str, Any, dict[Path, int]]]) -> list[Finding]:
    """Findings for component ids the plant's component list does not declare.

    ``loaded`` maps each YAML document's alias to its file, data and line map, as
    ``plant.validate_plant`` loads them. Without a ``pac/components`` document nothing is checked.
    In a shared format an unknown component is an error; in a file without a header (a tool's
    own file, during migration) it is a warning.
    """
    lists = [(file, data) for file, data, _ in loaded.values() if _format_name(data) == "components"]
    if not lists:
        return []
    known: set[str] = set()
    for _, data in lists:
        for item in data.get("components") or []:
            if isinstance(item, dict) and isinstance(item.get("id"), str):
                known.add(item["id"])
    findings: list[Finding] = []
    for file, data, lines in loaded.values():
        name = _format_name(data)
        if name == "components":
            continue
        level = "error" if name else "warning"
        places: list[tuple[Path, list[str]]] = [(path, list(c["values"])) for path, c in _compositions(data)]
        places = [((*path, "values"), keys) for path, keys in places]
        for pattern, keyed in KEYED.get(name or "", []):
            for path, value in _at(data, pattern):
                if keyed and isinstance(value, dict):
                    places.append((path, list(value)))
                elif not keyed and isinstance(value, list):
                    places.append((path, [v for v in value if isinstance(v, str)]))
        for path, keys in places:
            unknown = [k for k in keys if k not in known]
            if unknown:
                where = ".".join(map(str, path))
                findings.append(
                    Finding(file, line_of(path, lines), level, RULE, f"{where}: {', '.join(map(str, unknown))} not in the component list",
                            "declare the component in components.yaml, or use its id", tuple(map(str, unknown)), path)
                )
    return findings

PLANT_CHECKS = [component_findings]
