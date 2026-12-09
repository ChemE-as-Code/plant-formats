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
   `Box2`, `Box3`, `Size3` and the `Polyline`/`Path3` of the layout move with it. The layout keeps
   its names (`Lengths` is `VectorQuantity`).
2. **Hazardous areas spell a position as a vector quantity**, `{value: [x, y, z], unit}`, in
   `pac/hazardous-areas/0.3`. 0.2's `{x, y, z, unit}` stays readable, in a file of either version,
   with a new warning, `pac.value-legacy`, that names the new spelling. Such a point is not asked
   for a provenance: 0.2 had no place to write one, and asking would turn a valid 0.2 file
   invalid. The JSON Schema accepts both spellings.
3. **A crosswalk** maps each concept both families hold, the design pressures and temperatures,
   the material and the screening dimensions, from the equipment list's DEXPI name to the
   datasheet's CFIHOS name (spec/lists.md; `lists.CROSSWALK`). Neither file renames anything.
   `pac.value-conflict` (warning) compares every crosswalked pair where both files write a value:
   quantities in a common unit, a gauge pressure against an absolute one over the standard
   atmosphere (101.325 kPa), texts as written. A reference on either side is not compared; the
   datasheet normally refers to the list's value.

## Consequences

- Every 0.3.x file reads with the same findings as before, except a 0.2 hazardous-areas point,
  which now carries a `pac.value-legacy` warning.
- Another format can use vector quantities without depending on the layout.
- A datasheet that copies a design value from the list instead of referring to it is checked
  against it, and its gauge/absolute choice no longer hides a difference.
- The overlays describe the 0.3 spelling of a point; a tool driven by them meets the 0.2 spelling
  only in old files.
