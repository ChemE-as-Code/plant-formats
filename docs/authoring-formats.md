# Adding a format

How a format family is added to plant-formats, so every format reads and checks the same way.

## Files

| What | Where |
| --- | --- |
| Model | `src/plant_formats/<module>.py`, ending with `FORMATS = {"<name>": {"<x.y>": Model}}`. The registry (`documents.formats()`) finds it; no other file is edited to register it |
| Specification | `spec/<name>.md`: a table of sections and fields with the standard each follows, the rules, an example link |
| JSON Schema | generated: `plant-formats schema --out schemas` |
| Conformance cases | `conformance/files/<name>/*.yaml` plus `expected.yaml` (rule and line per file); at least one valid file and one invalid file per rule |
| Tests | `tests/test_<module>.py` for what conformance files cannot show |
| Example | a file in `examples/asu-1/`, from the ChemE-as-Code library's ASU-1 (CC BY 4.0), declared in `examples/asu-1/plant.yaml` |

## Modelling rules

- **Standards first.** Use the standard's own names where one exists (DEXPI 2.0.1 class and
  attribute names, CFIHOS 2.0 property names, ISA-95/B2MML, ISA-88/BatchML, BCF 3.0, IFC 4.3,
  IEC 61882, IEC 61511, API 520/521, IEC 60079-10-1), and say which in `meta(standard=...)`. Use the
  names only: never copy text, tables or reference data from a standard or another project.
- **Plant as Code first.** Where Plant as Code has the format (`formats/<name>.overlay.yaml` in
  acceleer/plant-as-code, CC BY 4.0), keep its section and field names and continue its version
  number; read its latest version too where the structure allows. Never copy from its `examples/`
  (CC BY-NC).
- **Core types.** Every value with a unit is a `Quantity` (use `quantity("<dimension>")` when the
  field has one dimension); fractions are a `Composition`; references to other documents are
  `Ref` (`{ref: "<alias>#<path>"}`); identifiers are `Id`; engineering tags are strings checked
  against the plant's `tagging.yaml`. No bare numbers with an implied unit, no units in key names.
- **Strict.** Models derive from `core.Strict` (unknown keys are errors); documents derive from
  `documents.Document`. Sections that carry `provenance` and `status` pass them down to their
  quantities.
- **Ids.** Every list item another document may refer to has an `id` (or the standard's `ID`).
  Ids are unique in their list; check it in a model validator.
- **Modes.** A field computed from other files is `meta(mode="derived")` and refused in source
  files. A field that is usually a reference is `mode="ref"` or `"value_or_ref"`.
- **Single-file rules in the model; cross-file rules** (a component a composition names, a tag
  in a list) as functions in the format's module, declared in `PLANT_CHECKS = [...]`; the plant
  validator runs them with the loaded documents (alias -> (file, data, line map)).
- **Rule ids** in findings are `pac.<what>`; reuse the core ones (`pac.value-invalid`,
  `pac.field-unknown`, ...) unless a rule needs its own id, then add it to the spec's rule table.

## Done when

`pytest`, `plant-formats schema --out schemas --check` and
`plant-formats validate examples/asu-1 --strict` pass.
