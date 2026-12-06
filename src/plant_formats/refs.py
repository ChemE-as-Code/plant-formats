"""References between documents: ``{ref: "<alias>#<path>"}``, parsed and resolved.

Path grammar (one value, never a set)::

    path     := step ("." step)*
    step     := key selector*
    key      := name | 'quoted key' | "quoted key"
    selector := "[" id "]"              the list item with that id (key `id`, or ISA-95's `ID`),
                                        or the mapping entry with that key
              | "[" Key "=" Value "]"   the one list item whose Key equals Value

Examples: ``design_basis#climate.'upper limit site ambient temperature'``,
``building#structures.bunds[bd_tanks]``, ``utilities#steam[Pressure=LP].temperature``.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any


class RefError(ValueError):
    """A reference that does not parse, does not resolve, or points the wrong way."""


@dataclass(frozen=True)
class Selector:
    key: str | None  # None: select by id
    value: str


@dataclass(frozen=True)
class Step:
    key: str
    selectors: tuple[Selector, ...] = ()


@dataclass(frozen=True)
class ParsedRef:
    alias: str
    steps: tuple[Step, ...]


_NAME = r"[A-Za-z0-9_\-]+"
_QUOTED = r"'[^']*'|\"[^\"]*\""


def _unquote(text: str) -> str:
    return text[1:-1] if text[:1] in "'\"" else text


def parse_ref(text: str) -> ParsedRef:
    alias, sep, path = text.partition("#")
    if not sep or not re.fullmatch(r"[a-z][a-z0-9_-]*", alias):
        raise RefError(f"{text!r}: a reference is <alias>#<path>, the alias in lower case")
    if not path:
        raise RefError(f"{text!r}: the path after # is empty")
    token = re.compile(rf"\s*(?:({_NAME}|{_QUOTED})|\[\s*(?:({_NAME})\s*=\s*({_NAME}|{_QUOTED})|({_NAME}|{_QUOTED}))\s*\]|(\.))")
    steps: list[Step] = []
    key: str | None = None
    selectors: list[Selector] = []
    pos = 0
    expect_key = True
    while pos < len(path):
        match = token.match(path, pos)
        if not match:
            raise RefError(f"{text!r}: cannot read the path at {path[pos:]!r}")
        name, filter_key, filter_value, selector_id, dot = match.groups()
        if name is not None:
            if not expect_key:
                raise RefError(f"{text!r}: a key must follow a dot, at {path[pos:]!r}")
            key, expect_key = _unquote(name), False
        elif dot:
            if key is None or expect_key:
                raise RefError(f"{text!r}: empty step before {path[pos:]!r}")
            steps.append(Step(key, tuple(selectors)))
            key, selectors, expect_key = None, [], True
        else:
            if key is None:
                raise RefError(f"{text!r}: a selector must follow a key, at {path[pos:]!r}")
            if filter_key is not None:
                selectors.append(Selector(filter_key, _unquote(filter_value)))
            else:
                selectors.append(Selector(None, _unquote(selector_id)))
        pos = match.end()
    if key is None:
        raise RefError(f"{text!r}: the path ends in a dot")
    steps.append(Step(key, tuple(selectors)))
    return ParsedRef(alias, tuple(steps))


def _select(node: Any, selector: Selector, where: str) -> Any:
    if selector.key is None and isinstance(node, Mapping):
        if selector.value not in node:
            raise RefError(f"{where}: no entry {selector.value!r}")
        return node[selector.value]
    if not isinstance(node, Sequence) or isinstance(node, str):
        raise RefError(f"{where}: [{selector.value}] needs a list")
    if selector.key:
        field = selector.key
        hits = [item for item in node if isinstance(item, Mapping) and str(item.get(field)) == selector.value]
    else:  # an id: `id`, or ISA-95's `ID`
        field = "id"
        hits = [item for item in node if isinstance(item, Mapping) and selector.value in (item.get("id"), item.get("ID"))]
    if not hits:
        raise RefError(f"{where}: no item with {field} = {selector.value!r}")
    if len(hits) > 1:
        raise RefError(f"{where}: {len(hits)} items with {field} = {selector.value!r}; a reference must name one")
    return hits[0]


def resolve(text: str, documents: Mapping[str, Any]) -> Any:
    """The value ``text`` points at in ``documents`` (alias -> loaded YAML data)."""
    parsed = parse_ref(text)
    if parsed.alias not in documents:
        known = ", ".join(sorted(documents)) or "none"
        raise RefError(f"{text!r}: unknown alias {parsed.alias!r} (declared: {known})")
    node = documents[parsed.alias]
    where = parsed.alias + "#"
    for i, step in enumerate(parsed.steps):
        where += ("." if i else "") + step.key
        if not isinstance(node, Mapping) or step.key not in node:
            raise RefError(f"{text!r}: nothing at {where}")
        node = node[step.key]
        for selector in step.selectors:
            node = _select(node, selector, f"{text!r} at {where}")
            where += f"[{selector.value if selector.key is None else selector.key + '=' + selector.value}]"
    return node


def check_upstream(from_alias: str, text: str, order: Sequence[str]) -> None:
    """Refuse a reference to a document that comes later in the declared document ``order``
    (design basis -> process -> P&ID -> datasheets -> 3D -> safety): data flows downstream."""
    target = parse_ref(text).alias
    if from_alias not in order or target not in order:
        return
    if order.index(target) > order.index(from_alias):
        raise RefError(f"{text!r}: {from_alias} may only refer upstream, but {target} comes after it")
