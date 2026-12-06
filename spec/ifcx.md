# 3D: IFCX, the `pac::` namespace 0.9, and the clash check (draft)

Licence: CC BY 4.0.

A plant's 3D model is IFCX (buildingSMART's IFC 5 alpha JSON): nodes with a `path`, `children`
(name → path), `inherits` and `attributes`. Every object carries its IFC 4.3 class as
`bsi::ifc::class: {code, uri}`; the shared formats add their own `pac::` attributes only for what
IFC has no class or property for, and declare them in a namespace. Plant as Code writes the same
notation as YAML (`*.ifcx.yaml`); both are read.

The model is generated from the layout concept ([layout-concept.md](layout-concept.md)); it opens
in an IFC 5 viewer, and the clash check runs on it.

## IFC classes

`bsi::ifc::class.code` is an IFC 4.3 class name from the list plant layouts use
(`plant_formats.ifcx.IFC_CLASSES`: spatial elements, building and structural elements,
distribution elements), optionally followed by its predefined type in capitals as bSDD writes it
(`IfcSlabFLOOR`, `IfcTankSTORAGE`, `IfcRoadPartCARRIAGEWAY`). The `uri` is
`https://identifier.buildingsmart.org/uri/buildingsmart/ifc/4.3/class/<code>`.

What the layout writes:

| Layout | IFC 4.3 |
| --- | --- |
| site | `IfcSite` |
| building, level, room | `IfcBuilding`, `IfcBuildingStorey`, `IfcSpace`; walls `IfcWall`, roof `IfcSlabROOF` |
| structure | `IfcElementAssembly` of `IfcColumn`, `IfcSlabFLOOR` (levels) and `IfcWall` (enclosure) |
| rack | `IfcElementAssembly` of `IfcColumn` and `IfcBeam` |
| road | `IfcRoad` of `IfcRoadPartCARRIAGEWAY` |
| block, zone | `IfcSpatialZone` (keep-clear kinds `IfcSpatialZoneRESERVATION`) |
| item | by its DEXPI class: pumps `IfcPump`, compressors `IfcCompressor`, fans `IfcFan`, tanks `IfcTankSTORAGE`, pressure vessels `IfcTankPRESSUREVESSEL`, vessels and columns `IfcTankVESSEL`, heat exchangers `IfcHeatExchanger` (`SHELLANDTUBE`, `PLATE`), filters `IfcFilter`, ...; a class IFC has none for (an expander, a silencer) `IfcBuildingElementProxy` |

An item's tag is its `bsi::ifc::prop::Name`. Geometry is a box per object
(`usd::usdgeom::mesh`, metres) placed by `usd::xformop` (a row-vector 4 x 4 transform; a child's
transform is relative to its parent).

## The `pac::` namespace 0.9

Plant as Code imports `pac-ifcx/0.8` but does not publish it; 0.9 is declared here, generated from
the models (`plant_formats.ifcx.PAC_ATTRIBUTES`) as
[`schemas/pac-ifcx-0.9.namespace.json`](../schemas/pac-ifcx-0.9.namespace.json) (each attribute's
name, type, meaning and fields with their dimensions) and as an IFCX schemas layer a file imports,
[`schemas/pac-ifcx-0.9.ifcx`](../schemas/pac-ifcx-0.9.ifcx). Unlike PaC 0.8, every length in a
`pac::` value is a quantity `{value, unit}`.

| Attribute | Meaning |
| --- | --- |
| `pac::placement` | Where an element stands: building or structure, level, room, block |
| `pac::equipment` | The equipment item: id, tag, DEXPI class, service |
| `pac::shape` | The parametric shape: kind, size, diameter, height, length (PaC 0.8's shell and support as written) |
| `pac::clearance` | A list of boxes `{kind, side, min, max}` in the element's own frame |
| `pac::level` | A level's elevation and kind (a deck that is no `IfcBuildingStorey`) |
| `pac::building` | Use, wall material, crane capacity, column grid |
| `pac::frame` | A frame's column lines, levels, bracing, what it serves |
| `pac::rack` | Axis, width, tiers, bent spacing |
| `pac::road` | Axis or outline, width, headroom |
| `pac::opening` | Kind, side, box |
| `pac::zone` | Kind, shape, radius, serves, sources, reach, basis |
| `pac::block` | A plot area's kind |
| `pac::room` | Kind, outline |
| `pac::platform` | Occupied, use, outline |

PaC 0.8's other attributes (`pac::nozzle`, `pac::run`, `pac::item`, `pac::access`, `pac::door`,
`pac::bund`, `pac::crane`, `pac::beam`, `pac::grid_axis`, `pac::rail`, `pac::pit`, `pac::routes`,
`pac::layout`) are not declared yet: they belong to the piping and the building's detail, and
join the namespace with their formats.

## Checks

`python -m plant_formats.ifcx check FILE...` (JSON or YAML):

| Rule | Level | When |
| --- | --- | --- |
| `pac.ifcx-structure` | error | Not a document of `header {id, ifcxVersion, dataVersion, author, timestamp}`, `imports [{uri}]`, `schemas`, `data`; a node is not `{path, children, inherits, attributes}`; a path is empty or has spaces |
| `pac.ifcx-path-unresolved` | error (warning when the file imports another layer) | A child or inherited path is no node |
| `pac.ifcx-cycle` | error | A node is its own ancestor |
| `pac.ifc-class-unknown` | error | `bsi::ifc::class` is not an IFC 4.3 class of the list, or its `uri` is not the class's |
| `pac.ifcx-pac-undeclared` | error | A `pac::` attribute the namespace does not declare |
| `pac.ifcx-pac-invalid` | error | A `pac::` value that does not satisfy its declaration |
| `pac.ifcx-geometry-invalid` | error | A `usd::xformop` without a 4 x 4 transform, a mesh whose points, indices or counts do not fit |
| `pac.ifcx-attribute-undeclared` | warning | An attribute outside `bsi::`, `usd::`, `pac::` that the document's `schemas` do not declare; a `bsi::ifc::prop::` name that is not PascalCase |

When none of these is an error, the clash check runs on the file's boxes.

## Clash check

Each meshed node is bounded in the plant frame (an axis-aligned box); each `pac::clearance` too.
Two boxes clash when they overlap by more than 1 µm on all three axes; touching is no clash. A
node's group is its highest ancestor that is not a spatial element: the parts of one structure or
rack do not clash with each other, and one finding is reported per pair of objects.

| Rule | When |
| --- | --- |
| `pac.layout-clash` | Two elements overlap |
| `pac.layout-clearance` | An element stands in another element's clearance |
| `pac.layout-keep-clear` | An element stands in a keep-clear zone (`pac::zone` kind `keep_clear`, `laydown`, `crane_pad`, `maintenance`, `escape`, `access`) that does not serve it |

The check is deliberately simple: it finds every overlap of the simple geometry and reports a
near miss of turned items as a clash. A detailed clash check (pipes, steel sections, insulation)
runs in a tool on the detailed model.

Example: [`examples/asu-1/layout.ifcx`](../examples/asu-1/layout.ifcx), generated with
`python -m plant_formats.ifcx write examples/asu-1/layout-concept.yaml -o examples/asu-1/layout.ifcx`.
