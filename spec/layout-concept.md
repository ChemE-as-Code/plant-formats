# Layout concept: `pac/layout-concept/0.3` (draft)

Licence: CC BY 4.0.

The plant's arrangement, written by people and agents: the plot and its areas, roads, racks,
buildings and their levels, steel structures, where each equipment item stands and what space it
keeps free, and the zones nothing may stand in. The 3D model is generated from it as IFCX
([ifcx.md](ifcx.md)), with every object's IFC 4.3 class.

0.3 is the first shared version of Plant as Code's layout concept (0.2 there,
`formats/layout-concept.overlay.yaml`, CC BY 4.0): its sections and their names are kept. What
0.3 changes: every length is a quantity (PaC 0.2 wrote millimetres as bare numbers and in key
names: `north_deg` is now `north`, an angle); the site refers to the design basis's `IfcSite`;
items have a shape, a size and clearances; `structures` is new.

## Coordinates and vector quantities

The plant frame: x east, y north, z up, the origin at the site's south-west corner. Angles are
counter-clockwise seen from above, in `deg` or `rad`.

A point, a size or a box is a **vector quantity** ([core types](core-types.md#vector-quantities)):
one unit for all its numbers, with the provenance, status and source of any quantity
(`pac.provenance-missing` applies):

```yaml
position: {value: [45, 30, 0], unit: m}          # [x, y, z]
size: {value: [12000, 6000, 5000], unit: mm}      # [length, width, height]
box: {value: [106, 15, 0, 125, 34, 8], unit: m}  # [x0, y0, z0, x1, y1, z1]
axis: {value: [[0, 8], [200, 8]], unit: m}        # a polyline: [[x, y], ...] or [[x, y, z], ...]
```

## Sections

| Section | Standard | Content |
| --- | --- | --- |
| `plant` | pac | `name` |
| `site` (required) | IFC 4.3 IfcSite (by reference) | `IfcSite` (`{ref: "design_basis#IfcSite"}`), `north` (angle or ref), `wind_from`, `plot` (required: `width`, `depth`, optional `outline`), `design_vehicle {name, length, width, turning_radius}` |
| `blocks` | pac | Plot areas `{id, name, box [x0, y0, x1, y1], kind}`; kind `process`, `utilities`, `storage`, `buildings`, `road`, `reserved`, `other` |
| `buildings` | IFC 4.3 IfcBuilding, IfcBuildingStorey, IfcGrid, IfcOpeningElement | `{id, name, use, origin [x, y], rotation, width, depth, levels, grid {x, y}, walls, wall_material, wall_thickness, openings, crane {capacity}}`. Width and depth are outside dimensions; the walls stand inside them (0.2 m unless stated). `walls`: `all`, `none` or a list of sides |
| `structures` (new) | IFC 4.3 IfcElementAssembly of IfcColumn, IfcBeam, IfcSlab, IfcWall | A frame from `origin` with bays `spans_x` x `spans_y`; `levels` (decks, platforms, each with an `extent` in the frame's coordinates), `bracing` (`none`, `x`, `k`, or per side), `stairs`, `ladders`, `enclosure {walls, height, material, thickness, openings}` (a casing or fire wall; it stands outside the frame), `serves`. A structure without levels is a free-standing wall (its enclosure) |
| `rooms` | IFC 4.3 IfcSpace | `{id, name, building, level, box, kind}` |
| `roads` | IFC 4.3 IfcRoad | `{id, name, axis, width, headroom}` (PaC 0.2: points) |
| `racks` | IFC 4.3 IfcElementAssembly; PaC `pac::rack` | `{id, name, axis, width, tiers, bent_spacing}`; tiers are top of steel |
| `items` | DEXPI 2.0.1 TagName and class; IFC 4.3 distribution elements | See below |
| `lines` | DEXPI 2.0.1 LineNumber | Lines whose route the layout fixes: `{line, from, to, points}` |
| `access` | pac | Walkways and escape routes `{id, kind, axis, width, height, serves}` |
| `zones` | IFC 4.3 IfcSpatialZone | See below |
| `notes` | — | Text |
| `repeats` | pac | Repeated trains; not modelled in 0.3, accepted as written |

Openings (doors, louvres, pipe bands, hatches): `{id, side, offset, width, height, sill, kind}`;
`offset` is from the left end of the side seen from outside (west side: from its north end; south:
from the west end; east: from the south end; north: from the east end).

### Items

An item is an equipment item's placement. `id` is its id in the equipment list and `tag` its tag
(checked against the plant's tagging); `class` its DEXPI class, which picks its IFC class
(`IfcClass` overrides it).

| Field | Meaning |
| --- | --- |
| `position` | `[x, y, z]`: the footprint's centre at the item's bottom |
| `rotation` | About the vertical; the item's own x is its length (a horizontal drum's axis, a pump's shaft from suction to driver) |
| `mount` | `{building, level}` or `{structure, level}`: what it stands on; its z is then the level's elevation |
| `shape` | `box` (needs `size` [length, width, height]), `vertical_cylinder` (`diameter`, `height`) or `horizontal_cylinder` (`diameter`, `length`, optional overall `height`) |
| `clearances` | Space kept free: `{kind, side, distance, width?, height?}`; kind `access`, `maintenance`, `operation`, `bundle_pull`, `lift`, `escape`; side in the item's frame: `front` (-x end), `back` (+x), `left` (+y), `right` (-y), `top`, `all` |
| `access` | A vertical item's `platforms [{elevation, arc_from, arc_to}]` and `ladder_side` |
| `block`, `service`, `provenance`, `status`, `note` | |

### Zones

`{id, name, kind, shape, box | centre + radius (+ height), sources, serves, reach, basis}`. Shape
`box`, `sphere` or `cylinder`; a zone without a shape names its release `sources`, and a tool sizes
it. Kinds `keep_clear`, `laydown`, `crane_pad`, `maintenance`, `escape` and `access` are kept
clear: no item stands in them except those the zone `serves`. Kinds `hazardous`,
`oxygen_enriched`, `oxygen_deficient`, `noise`, `reserved`, `other` are recorded; the
classification of hazardous areas is the safety family's format.

## Rules

In the file (`pac.value-invalid` unless stated):

- ids are unique across the layout's sections (a reference names one object); level and opening
  ids are unique in their building or structure; tags are unique;
- a vector has the numbers its field needs (a point three, a plan box four), in a length unit;
  an angle is in `deg` or `rad`; a polyline has at least two points, all of two or all of three
  numbers;
- an item's shape has its sizes; a mount names a building or a structure, an existing level, and
  the item stands at that level's elevation (within 1 mm);
- a room's building and level, a zone's `serves` and `sources`, a line's ends exist;
- a zone has a shape (with its sizes, a box ordered) or sources; a structure has levels or an
  enclosure; its stairs and ladders run between its levels or grade.

Across the plant (`PLANT_CHECKS` in `plant_formats.layout`):

| Rule | Level | When |
| --- | --- | --- |
| `pac.tag-invalid` | error | An item's tag does not follow the plant's `pac/tagging` |
| `pac.layout-equipment` | error | An item's id is in the equipment list with another tag |
| `pac.layout-clash` | error | Two objects' boxes overlap (items, building walls and roofs, a structure's columns, slabs and casing, a rack's columns and beams). Touching is no clash; the parts of one structure or rack do not clash with each other |
| `pac.layout-clearance` | error | An object stands in another item's clearance |
| `pac.layout-keep-clear` | error | An object stands in a keep-clear zone that does not serve it |

The geometry is the IFCX the layout generates ([ifcx.md](ifcx.md)): boxes, the axis-aligned
bounds of each object, so a turned item is checked by the box round it.

Example: [`examples/asu-1/layout-concept.yaml`](../examples/asu-1/layout-concept.yaml).
