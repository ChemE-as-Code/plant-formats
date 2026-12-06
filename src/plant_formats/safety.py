"""What the safety formats share: plant tags, owner's codes, unique ids, and the cross-file checks.

The safety family is ``pac/hazop`` (the linked scenario model with its HAZOP, LOPA and bow-tie
views), ``pac/cause-effect``, ``pac/relief-cases`` and ``pac/hazardous-areas``. They refer to
plant objects by **tag**, as the P&IDs print them and as PHA tools exchange them; a ``Tag`` field
is marked in its type, so :func:`tags` finds every tag of a document. The cross-document checks
(:func:`safety_findings`: tags against the plant's tagging.yaml and lists, SIFs against the cause
and effect, substances against the component list) are declared in ``PLANT_CHECKS``, which the
plant validator runs.
"""

from __future__ import annotations

import re
import types
from collections.abc import Iterable, Iterator, Mapping
from typing import Annotated, Any, Union, get_args, get_origin

from pydantic import AfterValidator, BaseModel, BeforeValidator, StringConstraints, ValidationError

from .core import ID_PATTERN
from .documents import UnknownFormat, model_for
from .findings import Finding
from .tagging import TagError, Tagging, match_tag
from .yamlio import Path, line_of


class _TagMarker:
    """Marks a field as a plant tag (``tags`` walks the models for it)."""


#: An engineering tag of a plant object (``K-3101``, ``PSV-3119``, ``AIR-3002``), as the P&ID
#: prints it; checked against the plant's tagging.yaml across files.
Tag = Annotated[str, StringConstraints(pattern=r"^\S+$"), _TagMarker()]


def _code(value: Any) -> Any:
    return str(value) if isinstance(value, int) and not isinstance(value, bool) else value


#: A code of the owner's own scale (a severity ``4``, a likelihood ``C``, a band ``very-high``, a
#: C&E number ``I-11``): letters, digits, ``_``, ``.`` and ``-``. A number is read as its text, so
#: ``severity: 4`` and ``severity: "4"`` are the same code.
Code = Annotated[str, BeforeValidator(_code), StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.\-]*$")]


def _id_key(value: str) -> str:
    if not re.fullmatch(ID_PATTERN, value):
        raise ValueError(f"{value!r} is not an id (lower case letters, digits and _, starting with a letter)")
    return value


#: An id used as a mapping key (``conditional_modifiers: {ignition: ...}``). Checked like ``Id``;
#: in the JSON Schema it stays a plain key, as overlays and the schema walkers expect.
IdKey = Annotated[str, AfterValidator(_id_key)]


def unique(items: Iterable[Any], key: str, where: str) -> set[str]:
    """The values of ``key`` in ``items``; ``ValueError`` if one appears twice."""
    seen: set[str] = set()
    for item in items:
        value = getattr(item, key)
        if value in seen:
            raise ValueError(f"{where}: {key} {value!r} appears twice")
        seen.add(value)
    return seen


def known(values: Iterable[str], names: set[str], what: str, where: str) -> None:
    """``ValueError`` naming the first of ``values`` that is not in ``names``."""
    for value in values:
        if value not in names:
            raise ValueError(f"{where}: no {what} {value!r}")


def _is_tag(annotation: Any) -> bool:
    return get_origin(annotation) is Annotated and any(isinstance(a, _TagMarker) for a in get_args(annotation)[1:])


def _walk_tags(node: Any, annotation: Any, path: Path) -> Iterator[tuple[Path, str]]:
    """Every tag under ``node``, whose declared type is ``annotation``."""
    if node is None:
        return
    if _is_tag(annotation):
        if isinstance(node, str):
            yield path, node
        return
    origin = get_origin(annotation)
    if origin is Annotated:
        yield from _walk_tags(node, get_args(annotation)[0], path)
    elif origin in (Union, types.UnionType):
        for arg in get_args(annotation):
            base = get_args(arg)[0] if get_origin(arg) is Annotated else arg
            if (
                (isinstance(node, str) and _is_tag(arg))
                or (isinstance(node, list) and get_origin(base) is list)
                or (isinstance(node, dict) and get_origin(base) is dict)
                or (isinstance(node, BaseModel) and isinstance(base, type) and isinstance(node, base))
            ):
                yield from _walk_tags(node, arg, path)
                return
    elif isinstance(node, BaseModel):
        for name, info in type(node).model_fields.items():
            if name in node.model_fields_set:
                hint = Annotated.__class_getitem__((info.annotation, *info.metadata)) if info.metadata else info.annotation  # type: ignore[attr-defined]
                yield from _walk_tags(getattr(node, name), hint, (*path, info.alias or name))
    elif origin is list and isinstance(node, list):
        (item,) = get_args(annotation) or (Any,)
        for i, value in enumerate(node):
            yield from _walk_tags(value, item, (*path, i))
    elif origin is dict and isinstance(node, dict):
        _, item = get_args(annotation) or (Any, Any)
        for key, value in node.items():
            yield from _walk_tags(value, item, (*path, key))


def tags(document: BaseModel) -> list[tuple[Path, str]]:
    """Every plant tag a document names, with its data path."""
    return list(_walk_tags(document, type(document), ()))


def tag_kinds(tag: str, tagging: Tagging) -> list[str]:
    """The kinds of tag (equipment, instrument, line) ``tag`` is under ``tagging``'s convention. A
    line number counts only with one of the plant's fluid codes, so ``PSV-4122`` is not read as a
    line of fluid ``PSV``."""
    kinds = []
    for kind in ("equipment", "instrument", "line"):
        try:
            groups = match_tag(tag, tagging, kind)  # type: ignore[arg-type]
        except TagError:
            continue
        if kind == "line" and tagging.fluid_codes and groups.get("fluid") not in tagging.fluid_codes:
            continue
        kinds.append(kind)
    return kinds


SAFETY_FORMATS = ("hazop", "cause-effect", "relief-cases", "hazardous-areas")

#: Loaded documents, as ``plant.validate_plant`` passes them: alias -> (file, data, line map).
Loaded = Mapping[str, tuple[str, Any, dict[Path, int]]]


def _format_name(data: Any) -> str | None:
    schema = data.get("schema") if isinstance(data, dict) else None
    match = re.match(r"^pac/([a-z][a-z0-9-]*)/", schema) if isinstance(schema, str) else None
    return match[1] if match else None


def _model(data: Any) -> BaseModel | None:
    """The validated model of a shared document, or None (its own findings say why)."""
    try:
        return model_for(data.get("schema")).model_validate(data)
    except (UnknownFormat, ValidationError):
        return None


#: The keys a list item names its tag by: the shared lists use DEXPI's names for equipment and lines.
TAG_KEYS = ("tag", "TagName", "LineNumber")

#: The kinds of tag the lists are the complete register of. Instrument tags also cover valves and
#: other final elements, which live only on the P&ID; they are checked once the P&ID is DEXPI YAML.
LISTED_KINDS = frozenset({"equipment", "line"})


def _tag_values(node: Any) -> Iterator[str]:
    if isinstance(node, dict):
        for key in TAG_KEYS:
            if isinstance(node.get(key), str):
                yield node[key]
        for value in node.values():
            yield from _tag_values(value)
    elif isinstance(node, list):
        for value in node:
            yield from _tag_values(value)


def _tag_findings(file: str, model: BaseModel, lines: dict[Path, int], tagging: Tagging | None,
                  register: set[str], covered: set[str] | None) -> list[Finding]:
    findings = []
    for path, tag in tags(model):
        where, line = ".".join(map(str, path)), line_of(path, lines)
        kinds = tag_kinds(tag, tagging) if tagging is not None else []
        if tagging is not None and not kinds:
            findings.append(Finding(file, line, "error", "pac.tag-invalid", f"{where}: {tag!r} follows none of the plant's tag patterns",
                                    "check the tag against tagging.yaml", (tag,), path))
        elif register and tag not in register and (covered is None or covered & set(kinds) & LISTED_KINDS):
            findings.append(Finding(file, line, "error", "pac.tag-unknown", f"{where}: {tag!r} is in none of the plant's lists",
                                    "add it to the list, or correct the tag", (tag,), path))
    return findings


def _sif_findings(file: str, hazop: Any, lines: dict[Path, int], documents: Mapping[str, Any]) -> list[Finding]:
    """A SIF's C&E function is a sif, and the tags of the safeguards that stand for it are its
    initiators and final elements."""
    from .refs import RefError, resolve

    findings = []
    for i, sif in enumerate(hazop.sifs):
        if sif.function is None:
            continue
        try:
            function = resolve(sif.function.ref, documents)
            effects = resolve(sif.function.ref.partition("#")[0] + "#effects", documents)
            causes = resolve(sif.function.ref.partition("#")[0] + "#causes", documents)
        except RefError:
            continue  # reported as pac.ref-unresolved
        if not isinstance(function, dict):
            continue
        path: Path = ("sifs", i, "function")
        if function.get("class") != "sif":
            findings.append(Finding(file, line_of(path, lines), "error", "pac.sif-mismatch",
                                    f"sifs[{sif.id}]: {sif.function.ref} is of class {function.get('class')!r}, not sif",
                                    "make the C&E function class sif, or name the right function", (sif.id,), path))
            continue
        members: set[str] = set()
        for key in function.get("causes") or []:
            for initiator in (causes or {}).get(key, {}).get("initiators") or []:
                members.update(v for v in (initiator.get("tag"), initiator.get("function")) if isinstance(v, str))
        for key in function.get("effects") or {}:
            members.update(t for t in (effects or {}).get(key, {}).get("final_elements") or [] if isinstance(t, str))
        for j, safeguard in enumerate(hazop.safeguards):
            if safeguard.sif != sif.id:
                continue
            for k, tag in enumerate(safeguard.plant):
                if tag not in members:
                    path = ("safeguards", j, "plant", k)
                    findings.append(Finding(file, line_of(path, lines), "error", "pac.sif-mismatch",
                                            f"safeguards[{safeguard.id}]: {tag!r} is not an initiator or final element of {sif.function.ref}",
                                            "name the SIF's own instruments and final elements", (safeguard.id, tag), path))
    return findings


def _component_findings(file: str, areas: Any, lines: dict[Path, int], components: set[str]) -> list[Finding]:
    from .components import RULE

    return [
        Finding(file, line_of(("substances", i, "component"), lines), "error", RULE,
                f"substances[{s.id}].component: {s.component} not in the component list",
                "declare the component in components.yaml, or use its id", (s.component,), ("substances", i, "component"))
        for i, s in enumerate(areas.substances) if s.component not in components
    ]


def safety_findings(loaded: Loaded) -> list[Finding]:
    """The cross-document findings of a plant's safety documents (``PLANT_CHECKS``).

    - every tag a safety document names follows the plant's tagging.yaml (``pac.tag-invalid``);
    - where the plant has shared lists, an equipment or line tag is in them (``pac.tag-unknown``);
      instrument-kind tags (which include valves, drawn only on the P&ID) wait for the P&ID;
    - a hazard study's SIF names a C&E function of class sif, and its safeguards' tags are that
      function's initiators and final elements (``pac.sif-mismatch``);
    - a hazardous-area substance's component is in the plant's component list
      (``pac.component-unknown``).
    """
    names = {alias: _format_name(data) for alias, (_, data, _) in loaded.items()}
    if not any(n in SAFETY_FORMATS for n in names.values()):
        return []
    documents = {alias: data for alias, (_, data, _) in loaded.items()}
    tagging = next((m for a, (_, d, _) in loaded.items() if names[a] == "tagging" and isinstance(m := _model(d), Tagging)), None)
    register: set[str] = set()
    components: set[str] | None = None
    for alias, (_, data, _) in loaded.items():
        name = names[alias]
        if name == "components":
            components = (components or set()) | {c["id"] for c in data.get("components") or [] if isinstance(c, dict) and "id" in c}
        elif name and name not in (*SAFETY_FORMATS, "tagging", "plant"):
            register.update(_tag_values(data))
    covered = {k for t in register for k in tag_kinds(t, tagging)} if tagging is not None else None
    findings: list[Finding] = []
    for alias, (file, data, lines) in loaded.items():
        if names[alias] not in SAFETY_FORMATS or (model := _model(data)) is None:
            continue
        findings += _tag_findings(file, model, lines, tagging, register, covered)
        if names[alias] == "hazop":
            findings += _sif_findings(file, model, lines, documents)
        if names[alias] == "hazardous-areas" and components is not None:
            findings += _component_findings(file, model, lines, components)
    return findings


PLANT_CHECKS = [safety_findings]
