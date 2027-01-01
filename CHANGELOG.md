# Changelog

## 0.4.1 (2027-01-01)

`CITATION.cff` names the authors, so a release can be archived on Zenodo and cited. No format or
API changed.

## 0.4.0 (2026-12-10)

Vector quantities are core types, and the lists and datasheets have a crosswalk (ADR 0004).
Every format still reads files written for 0.3.x.

- `VectorQuantity` (with `vector(dimension, *counts)`, `Point`, `Point3`, `Box2`, `Box3`,
  `Size3`, `Polyline`, `Path3`) is a core type (#19), in the core schema and with conformance
  cases (a `count` key for core cases). A vector of three numbers has `x`, `y`, `z` properties.
  The layout keeps its own `Lengths`, so the layout and routing schemas are unchanged.
- `pac/hazardous-areas/0.3`: a position is a vector quantity, `{value: [x, y, z], unit}`, as in
  the layout. A 0.2 file reads and dumps as it did, in its own spelling, without a finding. In a
  0.3 file the old spelling is read with the new warning `pac.value-legacy` and needs a
  provenance. A 0.3 spelling in a 0.2 file is read with the new warning `pac.schema-version`. The
  published 0.2 schema is unchanged; the 0.3 schema accepts both spellings, and the overlay
  describes both. **Python API:** `hazardous_areas.Position`
  is now the type of a point (a vector quantity), no longer a class with fields `x`, `y`, `z`,
  `unit`; `LegacyPosition` is the old shape.
- The crosswalk between the equipment list's DEXPI names and the datasheet's CFIHOS names
  (`spec/lists.md`, `lists.CROSSWALK`) (#20). `pac.value-conflict` now compares the design
  pressures, temperatures and material too, not only the dimensions; references are resolved and
  followed. A datasheet's rating may cover more than the design (an upper limit at or above the
  list's, a lower at or below). The tolerance hides rounding only: 1e-4 of a pressure's gauge
  value or of another magnitude, 0.05 K for a temperature; -1 bar{g} is full vacuum. A material
  differs only as info, compared without case and whitespace. **New warnings** on existing plants
  whose equipment list (0.1 or 0.2) and datasheets disagree, or whose datasheet refers to another
  item's value.

## 0.3.0 (2026-12-09)

The lists hold the data the tools read (ADR 0003). Every format still reads files written for
0.2.x.

- Extension keys: any object a format models (documents, list items, sections, the plant manifest)
  may carry `x-<tool>` keys holding one tool's own data. They are never validated, and no check
  across the plant reads them; a dump writes them back, after the object's fields. A free-keyed
  mapping's keys stay data, and the value types take none. The JSON Schemas declare them as
  `patternProperties`, and the overlays name their pattern (`extensions`). **No format's version
  changes for them:** a file carrying them is refused as an unknown field by an older validator
  (plant-formats 0.2, or Plant as Code's `acc` until it ignores them).
- `pac/equipment-list/0.2`: an item's `dimensions` (outside diameter, envelope, dry and lift
  weight, head and support type, orientation), checked against its datasheet
  (`pac.value-conflict`, warning).
- `pac/line-list/0.2`: `segments` (DEXPI `PipingNetworkSegment`); a line end may name a special
  item, the new boundary `utility_header`, or a described boundary `{boundary, description}`.
- `pac/special-item-list/0.1`, new: relief valves, silencers and other piping special items, each on
  its line.
- `pid` names one P&ID or a list of them in the 0.2 lists and the special item list; the instrument
  list (0.1) still names one. A list item's `id` is the list's own; a `{ref}` names the P&ID's
  object by the P&ID's id.
- A line that ends at a special item on another line is reported (`pac.value-conflict`, warning).
- Overlays: a field that takes more than one shape lists the others under `also` (a line end's
  `{boundary, description}`, a `pid` list).
- `plant_formats.__version__` is read from the installed package.
- The ASU-1 example: a special-item list, its line ends at relief valves and a silencer, and
  V-2101A's dimensions.

## 0.2.1 (2026-12-09)

No change to the formats, the models or the validator.

- ADR 0002 settles the open points of 0.2. Pressure is spelled with UCUM annotations (`bar{g}`,
  `bar{a}`), and the legacy spellings stay readable with a warning through 1.x (#2). The
  provenance words are `specified`, `given`, `assumed` and `calculated`, and `estimated` stays
  readable as `assumed` (#3). The modelling decisions of 0.2 are confirmed for 0.x (#17).
- The package is published on PyPI.

## 0.2.0 (2026-12-06)

Every format family of the joint plan, drafted for review by both projects.

- Plant: `pac/design-basis/0.8` (continues Plant as Code's 0.7, also reads it).
- Process: `pac/components/0.1`, `pac/simulation-basis/0.2` with the `pac-process` profile.
- P&ID: `*.dexpi.yaml` documents are checked by pyDEXPI's YAML notation when it is installed.
- Lists and datasheets: equipment, line and instrument lists, `pac/datasheet/0.3` (CFIHOS 2.0
  property names only; CFIHOS reference data has no open licence), `pac/pipe-classes/0.3`.
- Lifecycle: BatchML recipes, BCF reviews and review actions, issues, holds, deviations; a
  plant's accepted deviations are applied when it is validated.
- Safety: `pac/hazop/0.3`, one linked scenario model with HAZOP, LOPA and bow-tie views and a
  worksheet-row export; cause and effect, relief cases, hazardous areas.
- Layout and 3D: layout requirements, layout concept, routing; IFCX checker and writer with the
  declared `pac::` namespace 0.9; clash check.
- Plant as Code's format overlays are generated from the models (`plant-formats overlay`).
- Formats and cross-document checks register themselves (`FORMATS`, `PLANT_CHECKS`).
- Legacy spellings (`barg`, `bar(a)`, `°C`, provenance `estimated`) are read with a warning.
- Examples: ASU-1 in every family; lactic acid fermentation for the batch recipe.

## 0.1.0 (2026-12-06)

Core types (Quantity, Composition, Ref, Id, Status, field metadata), `pac/tagging/0.1`,
`pac/plant/0.1`, the validator, JSON Schema generation and the conformance suite.
