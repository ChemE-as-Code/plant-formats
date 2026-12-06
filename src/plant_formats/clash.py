"""A simple clash check on axis-aligned boxes: elements that overlap, clearances an element
stands in, keep-clear zones an element stands in, and separations a requirement asks for.

It runs on IFCX (``ifcx_boxes``: every node with a ``usd::usdgeom::mesh``, bounded in the plant
frame through its ``usd::xformop`` chain), so the layout's check (``layout_findings``, through
``ifcx.write_ifcx``) and the 3D model's are one check. Boxes are the meshes' axis-aligned bounds:
a turned item is checked by the box round it, so the check finds every real clash of the
simple geometry and may report a near miss of turned items as a clash.

Two boxes clash when they overlap by more than ``TOLERANCE`` on all three axes; touching is no
clash (an item standing on a slab, a wall against a wall). Parts of one assembly (a structure's
columns, slabs and casing; a rack's columns and beams) are one *group* and do not clash with each
other.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal

from .findings import Finding
from .yamlio import Path, line_of

#: Overlap (m) below which two boxes only touch.
TOLERANCE = 1e-6

Kind = Literal["element", "clearance", "keep_clear", "zone", "spatial"]
Vec = tuple[float, float, float]


@dataclass(frozen=True)
class Box:
    """An axis-aligned box in metres: ``path`` the IFCX node (or layout id) it comes from,
    ``group`` the assembly it belongs to, ``serves`` what a keep-clear zone allows in it."""

    path: str
    lo: Vec
    hi: Vec
    kind: Kind = "element"
    group: str = ""
    serves: frozenset[str] = field(default_factory=frozenset)
    label: str = ""

    def overlap(self, other: Box) -> Vec | None:
        """The overlap on each axis, or None when the boxes do not overlap."""
        out = tuple(min(a1, b1) - max(a0, b0) for a0, a1, b0, b1 in zip(self.lo, self.hi, other.lo, other.hi))
        return out if all(d > TOLERANCE for d in out) else None  # type: ignore[return-value]


@dataclass(frozen=True)
class Clash:
    rule: str
    a: Box
    b: Box
    overlap: Vec

    def message(self) -> str:
        size = " x ".join(f"{d:.2f}" for d in self.overlap)
        what = {"pac.layout-clash": "overlaps", "pac.layout-clearance": "stands in the", "pac.layout-keep-clear": "stands in the zone"}[self.rule]
        return f"{self.b.label or self.b.path} {what} {self.a.label or self.a.path} ({size} m)"


def clashes(boxes: Sequence[Box]) -> list[Clash]:
    """Every clash among ``boxes``: element with element (``pac.layout-clash``), an element in
    another's clearance (``pac.layout-clearance``), an element in a keep-clear zone that does
    not serve it (``pac.layout-keep-clear``). Sweeps along x, so large layouts stay quick."""
    order = sorted(range(len(boxes)), key=lambda i: boxes[i].lo[0])
    active: list[int] = []
    found: list[Clash] = []
    for i in order:
        a = boxes[i]
        active = [j for j in active if boxes[j].hi[0] > a.lo[0] + TOLERANCE]
        for j in active:
            pair = _rule(boxes[j], a)
            if pair is None:
                continue
            rule, first, second = pair
            overlap = first.overlap(second)
            if overlap:
                found.append(Clash(rule, first, second, overlap))
        active.append(i)
    merged: dict[tuple[str, str, str], Clash] = {}
    for c in sorted(found, key=lambda c: (c.rule, c.a.path, c.b.path)):
        key = (c.rule, c.a.group or c.a.path, c.b.group or c.b.path)
        if key in merged:  # one finding per pair of objects, with the largest overlap
            m = merged[key]
            merged[key] = Clash(c.rule, m.a, m.b, tuple(max(x, y) for x, y in zip(m.overlap, c.overlap)))  # type: ignore[arg-type]
        else:
            merged[key] = c
    return list(merged.values())


def _rule(x: Box, y: Box) -> tuple[str, Box, Box] | None:
    """The rule a pair falls under, with the obstacle first; None when the pair is not checked."""
    if x.group and x.group == y.group:
        return None
    kinds = {x.kind, y.kind}
    if kinds == {"element"}:
        a, b = sorted((x, y), key=lambda bx: bx.path)
        return "pac.layout-clash", a, b
    if kinds == {"element", "clearance"}:
        a, b = (x, y) if x.kind == "clearance" else (y, x)
        return "pac.layout-clearance", a, b
    if kinds == {"element", "keep_clear"}:
        a, b = (x, y) if x.kind == "keep_clear" else (y, x)
        return None if b.group in a.serves or b.path in a.serves else ("pac.layout-keep-clear", a, b)
    return None


# ---------------------------------------------------------------------------------------------
# Boxes from IFCX


def _matmul(a: list[list[float]], b: list[list[float]]) -> list[list[float]]:
    return [[sum(a[i][k] * b[k][j] for k in range(4)) for j in range(4)] for i in range(4)]


_IDENTITY = [[1.0, 0, 0, 0], [0, 1.0, 0, 0], [0, 0, 1.0, 0], [0, 0, 0, 1.0]]


def _apply(m: list[list[float]], p: Sequence[float]) -> Vec:
    x, y, z = p
    return tuple(x * m[0][j] + y * m[1][j] + z * m[2][j] + m[3][j] for j in range(3))  # type: ignore[return-value]


def _bounds(points: Iterable[Vec]) -> tuple[Vec, Vec]:
    pts = list(points)
    return tuple(min(p[i] for p in pts) for i in range(3)), tuple(max(p[i] for p in pts) for i in range(3))  # type: ignore[return-value]


def compose(doc: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """The document's nodes by path, entries with the same path merged in order (IFCX layers)."""
    nodes: dict[str, dict[str, Any]] = {}
    for node in doc.get("data") or []:
        if not isinstance(node, dict) or not isinstance(node.get("path"), str):
            continue
        merged = nodes.setdefault(node["path"], {"children": {}, "attributes": {}})
        merged["children"].update(node.get("children") or {})
        merged["attributes"].update(node.get("attributes") or {})
    return nodes


def _class(node: dict[str, Any]) -> str:
    from .ifcx import ifc_class

    code = (node["attributes"].get("bsi::ifc::class") or {}).get("code", "")
    try:
        return ifc_class(code)[0]
    except ValueError:
        return ""


def ifcx_boxes(doc: dict[str, Any]) -> list[Box]:
    """Boxes of every meshed node (an element, a zone or a spatial element) and of every
    ``pac::clearance``, in the plant frame."""
    from .ifcx import SPATIAL_CLASSES
    from .layout import KEEP_CLEAR

    nodes = compose(doc)
    parent: dict[str, str] = {}
    for path, node in nodes.items():
        for child in node["children"].values():
            if child in nodes and child not in parent and child != path:
                parent[child] = path
    world: dict[str, list[list[float]]] = {}
    group: dict[str, str] = {}

    def resolve(path: str, stack: frozenset[str] = frozenset()) -> list[list[float]]:
        """The node's transform to the plant frame (USD row vectors: local, then the parent's),
        and its group: its highest non-spatial ancestor, or itself."""
        if path in world:
            return world[path]
        node = nodes[path]
        local = (node["attributes"].get("usd::xformop") or {}).get("transform") or _IDENTITY
        up = parent.get(path)
        if up and up not in stack:
            world[path] = _matmul(local, resolve(up, stack | {path}))
            above = group.get(up, "")
        else:
            world[path], above = local, ""
        group[path] = above or ("" if _class(node) in SPATIAL_CLASSES else path)
        return world[path]

    def label_of(path: str) -> str:
        name = nodes[path]["attributes"].get("bsi::ifc::prop::Name")
        return f"{name} ({path})" if isinstance(name, str) and name != path else path

    boxes: list[Box] = []
    for path, node in nodes.items():
        attrs = node["attributes"]
        m = resolve(path)
        label = label_of(group[path] or path)
        mesh = attrs.get("usd::usdgeom::mesh")
        if isinstance(mesh, dict) and mesh.get("points"):
            lo, hi = _bounds(_apply(m, p) for p in mesh["points"])
            zone = attrs.get("pac::zone") or {}
            if zone:
                kind: Kind = "keep_clear" if zone.get("kind") in KEEP_CLEAR else "zone"
            else:
                kind = "spatial" if _class(node) in SPATIAL_CLASSES else "element"
            boxes.append(Box(path, lo, hi, kind, group[path] or path, frozenset(zone.get("serves") or ()), label))
        for k, clearance in enumerate(attrs.get("pac::clearance") or []):
            try:
                a, b = clearance["min"]["value"], clearance["max"]["value"]
            except (KeyError, TypeError):
                continue
            corners = [(x, y, z) for x in (a[0], b[0]) for y in (a[1], b[1]) for z in (a[2], b[2])]
            lo, hi = _bounds(_apply(m, p) for p in corners)
            boxes.append(Box(f"{path}#clearance[{k}]", lo, hi, "clearance", group[path] or path, label=f"{clearance.get('kind', 'clearance')} clearance of {label}"))
    return boxes


def ifcx_clashes(doc: dict[str, Any]) -> list[Clash]:
    return clashes(ifcx_boxes(doc))


def _node_index(doc: dict[str, Any]) -> dict[str, int]:
    return {node["path"]: i for i, node in enumerate(doc.get("data") or []) if isinstance(node, dict) and "path" in node}


def ifcx_clash_findings(doc: dict[str, Any], file: str, lines: dict[Path, int]) -> list[Finding]:
    """Clashes in an IFCX file, as findings at the second object's node."""
    index = _node_index(doc)
    out = []
    for c in ifcx_clashes(doc):
        node = c.b.path.split("#")[0]
        path: Path = ("data", index.get(node, 0))
        out.append(Finding(file, line_of(path, lines), "error", c.rule, c.message(), "move one of them", (c.a.group, c.b.group), path))
    return out


# ---------------------------------------------------------------------------------------------
# The layout's checks


def _entry_paths(concept: Any) -> dict[str, Path]:
    from .layout import iter_entries

    return {entry.id: (section, i) for section, i, entry in iter_entries(concept)}


def layout_findings(concept: Any, file: str, lines: dict[Path, int]) -> list[Finding]:
    """Clashes in a ``pac/layout-concept`` document, reported at the layout entry they concern."""
    from .ifcx import write_ifcx

    entries = _entry_paths(concept)
    out = []
    for c in ifcx_clashes(write_ifcx(concept, timestamp="")):
        owner = c.a.group if c.rule == "pac.layout-clearance" else c.b.group  # the clearance's item, or the element in the way
        owner = owner if owner in entries else c.a.group if c.a.group in entries else c.b.group
        path = entries.get(owner, ())
        out.append(Finding(file, line_of(path, lines), "error", c.rule, c.message(), "move one of them, or change the clearance or zone", (c.a.group, c.b.group), path))
    return out


def plan_distance(a: Sequence[Box], b: Sequence[Box]) -> float:
    """The least distance in plan (x, y) between two sets of boxes; 0 when they overlap."""
    best = float("inf")
    for p in a:
        for q in b:
            dx = max(q.lo[0] - p.hi[0], p.lo[0] - q.hi[0], 0.0)
            dy = max(q.lo[1] - p.hi[1], p.lo[1] - q.hi[1], 0.0)
            best = min(best, (dx * dx + dy * dy) ** 0.5)
    return best


def object_boxes(doc: dict[str, Any]) -> dict[str, list[Box]]:
    """The boxes of each layout object (its node and its parts ``<id>__...``), clearances left out."""
    out: dict[str, list[Box]] = {}
    for box in ifcx_boxes(doc):
        if box.kind == "clearance":
            continue
        out.setdefault(box.path.split("__")[0], []).append(box)
    return out


def requirement_findings(concept: Any, requirements: Any, file: str, lines: dict[Path, int]) -> list[Finding]:
    """Separations (``apart``, ``min_distance``) and proximities (``near``, ``max_distance``)
    the layout does not meet, measured in plan between the objects' boxes
    (``pac.layout-requirement-unmet``). Objects without geometry (a zone sized from its sources,
    an item not in the layout) are not measured."""
    from .ifcx import write_ifcx
    from .layout import to_m

    objects = object_boxes(write_ifcx(concept, timestamp=""))
    out = []
    for i, req in enumerate(requirements.requirements):
        if req.relation not in ("apart", "near"):
            continue
        bound = req.min_distance if req.relation == "apart" else req.max_distance
        if bound is None or bound.value == "TBD":
            continue
        limit = to_m(bound)
        for a, b in req.pairs_of():
            if a not in objects or b not in objects:
                continue
            d = plan_distance(objects[a], objects[b])
            if (req.relation == "apart" and d < limit - 1e-6) or (req.relation == "near" and d > limit + 1e-6):
                word = "at least" if req.relation == "apart" else "at most"
                out.append(Finding(file, line_of(("requirements", i), lines), "error", "pac.layout-requirement-unmet",
                                   f"{req.id}: {a} and {b} are {d:.2f} m apart, {word} {limit:g} m required", "move one of them, or revise the requirement",
                                   (req.id, a, b), ("requirements", i)))
    return out
