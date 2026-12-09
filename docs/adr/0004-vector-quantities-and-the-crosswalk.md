# ADR 0004: Vector quantities in the core types; the list/datasheet crosswalk

Status: proposed by ChemE-as-Code (2026-12-09). Plant as Code (Acceleer) to review.

## Context

ADR 0002 left two follow-ups of the 0.2 review. First, vector quantities
(`{value: [x, y, z], unit: m}`) were defined in the layout module, while hazardous areas spelled a
point `{x, y, z, unit}`: one concept, two spellings, and the vector type unavailable to other
formats (#19). Second, lists use DEXPI attribute names and datasheets CFIHOS property names, each
by its own standard, so the same concept (a design pressure) has two names, and nothing checked
that a list entry and its datasheet agree beyond the dimensions of ADR 0003 (#20).

## Decisions

1. **`VectorQuantity` is a core type.** It is a `Quantity` whose value is a list of numbers in one
   unit, with every field of a quantity (provenance, status, source, ...). `vector(dimension,
   *counts)` declares a field's dimension and how many numbers it takes; `Point`, `Point3`,
   `Box2`, `Box3`, `Size3`, `Polyline` and `Path3` are defined with it. A vector quantity of three
   numbers has `x`, `y` and `z` as properties. The layout keeps its own `Lengths`, a subclass, so
   that its published schemas keep their `$defs` and stay unchanged.
2. **Hazardous areas spell a position as a vector quantity**, `{value: [x, y, z], unit}`, in
   `pac/hazardous-areas/0.3`. 0.2's `{x, y, z, unit}` stays readable, in a file of either version,
   with a new warning, `pac.value-legacy`, that names the new spelling.
   - **Provenance.** In a `pac/hazardous-areas/0.2` file, a point in the old spelling is not asked
     for a provenance: 0.2 had no place to write one, and asking would turn a valid 0.2 file
     invalid. In a 0.3 file, every point inherits and needs a provenance like any quantity,
     whatever its spelling, so the old spelling is no way round it.
   - **A 0.3 spelling in a 0.2 file** is read, with a `pac.schema-version` warning, because a
     reader of 0.2 only refuses it.
   - The JSON Schema accepts both spellings, and the overlay describes both.
   - In Python, `hazardous_areas.Position` was a class with fields `x`, `y`, `z`, `unit`; it is
     now the type of a point, a vector quantity with `x`, `y`, `z` as properties.
     `LegacyPosition` is the old shape.
3. **A crosswalk** maps each concept both families hold, the design pressures and temperatures,
   the material and the screening dimensions, from the equipment list's DEXPI name to the
   datasheet's CFIHOS name (spec/lists.md; `lists.CROSSWALK`). Neither file renames anything.
   `pac.value-conflict` compares every crosswalked pair:
   - **References are followed** (through references to references) before comparing. A datasheet
     that refers to another item's value, or to another property of the same kind, is reported.
   - **The datasheet may hold its own value** (spec/datasheet.md), e.g. a vendor's rating. So an
     upper design limit agrees when the datasheet's is at or above the list's, and a lower limit
     when the datasheet's is at or below it. Only a rating inside the design envelope is flagged.
     Dimensions must be equal.
   - **Tolerance.** Quantities are compared in a common unit within 0.5 % (values are written
     rounded: 10 bar{g} is 11.013 bar{a}), a gauge pressure against an absolute one over the
     standard atmosphere (101.325 kPa). A `TBD` agrees.
   - **Material** texts are compared without regard to case and spacing, and a difference is
     reported as info: material codes are spelled in many ways.

## Consequences

- Every file of 0.3.x reads as before, with no new error. New warnings appear where the data has
  them: a 0.2 hazardous-areas point (`pac.value-legacy`), and a plant whose equipment list
  (0.1 or 0.2) and datasheets disagree on a crosswalked value or refer to another item
  (`pac.value-conflict`).
- Another format can use vector quantities without depending on the layout.
- A datasheet that copies a design value from the list instead of referring to it is checked
  against it, and its gauge/absolute choice no longer hides a difference.
- The layout and routing schemas are unchanged; the hazardous-areas schemas and the core schema
  (now with `VectorQuantity`) change.
- JSON Schema does not state how many numbers a point takes (it is checked by the validator):
  the vector type is one shared definition, and per-field `minItems` would need it inlined.
