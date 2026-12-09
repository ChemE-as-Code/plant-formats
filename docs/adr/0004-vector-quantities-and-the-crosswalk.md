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
   `pac/hazardous-areas/0.3`. 0.2's `{x, y, z, unit}` stays readable in a file of either version.
   - **In a 0.2 file** it is the file's own spelling, read as it was: no warning, no provenance
     asked (0.2 had no place to write one), a coordinate need not be finite, `x-<tool>` keys stay,
     and a dump writes it back as `{x, y, z, unit}`, so a 0.2 file survives a load and a dump.
   - **In a 0.3 file** it is read with a `pac.value-legacy` warning naming the new spelling, and
     every point inherits and needs a provenance like any quantity, so the old spelling is no way
     round it.
   - **A 0.3 spelling in a 0.2 file** is read, with a `pac.schema-version` warning, because a
     reader of 0.2 refuses it.
   - **The published 0.2 JSON Schema is unchanged**, generated from a frozen copy of the 0.2
     models: it does not accept 0.3's spelling. The 0.3 schema accepts both; the overlay
     describes both.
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
   - **Tolerance.** It hides rounding, never an under-rating. Quantities are compared in a common
     unit, a gauge pressure against an absolute one over the standard atmosphere (101.325 kPa):
     within 1e-4 of the larger magnitude, which for a pressure is its gauge value (so 10 bar{g}
     agrees with 11.013 bar{a}, and 15 mbar{g} does not with 20 mbar{g}); a temperature within
     0.05 K (`Cel` against `K` to two decimals). -1 bar{g}, the usual spelling of full vacuum,
     agrees with a lower limit of 0 bar{a}. Quantities of different dimensions are not compared:
     `pac.ref-type` reports such a reference. A `TBD` agrees.
   - **References** are resolved as references are (any selector or quoting that names the same
     list item is the same item), through references to references, also through another
     datasheet; a cycle is not compared. A reference that leads to another item's value is
     reported on the datasheet, at the reference.
   - **Material** texts are compared without regard to case and whitespace (`SS316L` is
     `SS 316L`), and a difference is reported as info: material codes are spelled in many
     ways.

## Consequences

- Every file of 0.3.x reads as before, with no new error, and a 0.2 hazardous-areas file with no
  new finding. New warnings appear only where the data has them: a plant whose equipment list
  (0.1 or 0.2) and datasheets disagree on a crosswalked value, or whose datasheet refers to
  another item's value (`pac.value-conflict`).
- Another format can use vector quantities without depending on the layout.
- A datasheet that copies a design value from the list instead of referring to it is checked
  against it, and its gauge/absolute choice no longer hides a difference.
- The layout and routing schemas are unchanged; the hazardous-areas schemas and the core schema
  (now with `VectorQuantity`) change.
- JSON Schema does not state how many numbers a point takes (it is checked by the validator):
  the vector type is one shared definition, and per-field `minItems` would need it inlined.
