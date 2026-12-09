# Core types (0.1, draft)

Every shared format builds on the types below. This text is the specification; the pydantic
models in `src/plant_formats/core.py` implement it, and the JSON Schema in
`schemas/core.schema.json` is generated from them. Where the three disagree, report it as a bug.

Licence: CC BY 4.0.

## Schema header

Every file starts with `schema: pac/<name>/<major.minor>`, optionally followed by `profiles:`
(a list of profile names the file also follows, e.g. `pac-process`).

- A tool refuses a format or version it does not know, with a hint (`pac.schema-unknown`); it
  never reads a file as the nearest version it knows.
- A minor version adds optional fields or rules; a major version may break and ships with a
  migration.
- A file without the header is refused (`pac.schema-missing`).

The document may also state `provenance:` and `status:`; they apply to every quantity in the file
that does not state its own (see Inheritance).

## Id

A readable identifier, unique in its document: lower case letters, digits and `_`, starting with a
letter (`^[a-z][a-z0-9_]*$`), e.g. `eq_p101`, `str_01`. An id never changes when the object's tag
changes; references use ids, never tags.

## Tag

The engineering tag (`10-P-101A`) is separate from the id and follows the plant's convention,
declared in its `tagging.yaml` (format `pac/tagging/0.1`). Tag patterns are project data: each
plant repository ships its own convention, written from scratch or from a published preset
(ISA-5.1, KKS). The equipment code in a tag names the DEXPI classes the item may be.

When parties tag one object differently (owner, EPC, vendor), the object keeps its main tag and
lists the others by scheme, e.g. `tags: {owner: 10-P-101A, epc: P-1101A}`; each tag is checked
against its own scheme's tagging file. (A tagging file with several schemes is planned for
`pac/tagging/0.2`.)

## Quantity

```yaml
design_pressure: {value: 6, unit: "bar{g}", provenance: assumed, origin: design-rule, status: draft}
```

| Field | Required | Meaning |
| --- | --- | --- |
| `value` | yes | A finite number, or `TBD` while the value is a draft |
| `unit` | yes | A UCUM code (below); `"1"` for a pure number |
| `provenance` | yes, or inherited | `specified`, `given`, `assumed` or `calculated` |
| `status` | no, or inherited | `draft`, `checked` or `released` |
| `origin` | no | Refines the provenance (table below) |
| `source` | no | Citation, document or reference the value comes from |
| `description` | no | Free text |
| `uncertainty` | no | A distribution (below) |
| `scope` | no | What the value applies to, e.g. `per batch`, `per train` |
| `range` | no | `{min, max}` in the value's unit: an operating window or envelope |
| `case` | no | The id of the operating or design case the value belongs to |

Unknown keys are refused. A field that holds a quantity may declare a **dimension** (e.g.
`pressure`); the unit must then belong to it.

### Provenance and origin

| Provenance | Means | Origin may be |
| --- | --- | --- |
| `specified` | A requirement or a design decision | — |
| `given` | A fact from outside the design | `measured`, `vendor`, `literature` |
| `assumed` | The author's estimate or rule of thumb | `design-rule`, `estimate`, `literature` |
| `calculated` | Computed by a tool from other values | `simulated`, `correlation` |

Plant as Code 0.x writes `estimated`; it is read as `assumed` with origin `estimate`, with a
warning, through every 1.x version, and never written (ADR 0002).

### Status

`draft` → `checked` → `released`, after the DEXPI approval life cycle. A released value changes
only with a new issue of its document. `TBD` is allowed only while a value is a draft
(`pac.tbd-not-draft`).

### Units

Units are [UCUM](https://ucum.org/ucum) case-sensitive codes: `kg/h`, `m3`, `kJ/kmol`,
`W/(m2.K)`, `mPa.s`, `Cel`, `K`, `%`, `[psi]`. The 0.1 validator reads the UCUM subset plant data
uses (metric prefixes, SI and common derived and customary units, products, quotients, integer
exponents, parentheses and annotations) and refuses anything else rather than guessing.

- **Pressure says gauge or absolute**, with a UCUM annotation: `bar{g}` (gauge), `bar{a}`
  (absolute), on any pressure unit (`kPa{a}`, `[psi]{g}`). A field of dimension
  `pressure_difference` takes no annotation.
- **Temperature**: `Cel` or `K` (or `[degF]`); a temperature difference is in `K`.
- **Normal volume**: `m3{normal}`, e.g. `m3{normal}/h`.
- **Legacy spellings** (`barg`, `bar(a)`, `°C`, `wt%`, `Nm3/h`, ...) are read with a warning
  (`pac.unit-legacy`) that names the UCUM code to write, through every 1.x version. They are never
  written (ADR 0002).

### Uncertainty

```yaml
uncertainty: {distribution: lognormal, gsd2: 1.2}
uncertainty: {distribution: triangular, low: 0.9, high: 1.2, mode: 1.0}
```

`distribution` is `normal` (`sd`), `lognormal` (`gsd2`, the squared geometric standard
deviation), `uniform` (`low`, `high`) or `triangular` (`low`, `high`, optional `mode`). With
`relative: true` (the default) the parameters are factors on the value; with `relative: false`
they are in the value's unit. `basis` says where the uncertainty comes from.

### Vector quantities

A vector quantity is several numbers in one unit: a point `[x, y, z]`, a size, a box, a list of
values. It has every field of a quantity, so provenance, status and inheritance work as above;
a format declares how many numbers a field takes and the dimension of its unit.

```yaml
position: {value: [45, 30, 0], unit: m}          # a point [x, y, z]
axis: {value: [[0, 8], [200, 8]], unit: m}        # a polyline: [[x, y], ...] or [[x, y, z], ...]
```

Positions are in the plant frame: x east, y north, z up, the origin at the site's south-west
corner (layout-concept). Vector quantities moved here from the layout in 0.4 (ADR 0004); the layout
and the hazardous areas use them.

### Inheritance

A quantity without `provenance` (or `status`) takes it from the nearest enclosing object that
states one, up to the document header. A quantity that ends up with no provenance is an error
(`pac.provenance-missing`).

## Composition

```yaml
feed: {basis: mass, values: {water: 0.7, ethanol: 0.3}}
```

`basis` is `mass` or `mole`; `unit` is `"1"` (fractions, the default) or `"%"`; `values` maps
component ids to non-negative fractions that sum to 1 (or 100) within a relative tolerance of
1e-4. That every key exists in the plant's component list is a cross-file check. A composition
also takes `provenance`, `status` and `source`.

## Ref

```yaml
ambient_max: {ref: "design_basis#climate.'upper limit site ambient temperature'"}
bund: {ref: "building#structures.bunds[bd_tanks]"}
```

`<alias>#<path>`. The alias names a document and is declared in the plant manifest. The path
walks keys (`climate.wind`), quoted keys (`'upper limit ...'`), id selectors (`[bd_tanks]`, the
list item with that `id` (or ISA-95's `ID`), or the mapping entry with that key) and filters (`[Fluid=steam]`, the
one list item whose `Fluid` is `steam`). A reference names exactly one value.

Rules (cross-file): the reference resolves; its target has the type the field declares; and it
points upstream in the plant's document order (design basis → process → P&ID → datasheets → 3D →
safety).

## Extension keys

An object a shared format models (a document, a list item, a section) may carry keys named
`x-<tool>`: `x-` followed by a lower-case letter, then lower-case letters, digits and `-`
(`^x-[a-z][a-z0-9-]*$`), e.g. `x-cheme`, `x-pac`. Such a key holds one tool's own data. A validator
neither checks it nor refuses it, no check across the plant reads it (no tag, id or reference in it
counts), and a tool that rewrites the file keeps it; it may move it after the object's fields.
Every other unknown key is still refused (`pac.field-unknown`). A free-keyed mapping (`facts`, a
code-keyed table) has no extension keys: its keys are data, whatever they look like. The value
types (Quantity, Composition, Ref, Range, Uncertainty) take no extension keys: a value carries no
tool data.

Shared data never goes in an extension key. A field that a second tool needs moves out of `x-` into
the format, by an ADR (ADR 0003). The JSON Schema declares the keys as `patternProperties`, the
overlays name their pattern as `extensions`. No format's version changed when they were allowed:
a validator older than plant-formats 0.3 refuses them as unknown fields.

```yaml
equipment:
  - id: eq_v101
    TagName: V-101
    x-cheme: {variant: standard}      # ChemE-as-Code's own; Plant as Code ignores it
```

## Field metadata

A format field states, once, in its model: the standard and clause it follows, its CFIHOS id where
one exists, its dimension, and its **mode**: `value` (written in the file), `ref` (a reference),
`value_or_ref`, or `derived` (computed from other files, never written in a source file; writing
one is an error). The metadata appears in the JSON Schema as `x-pac`, a quantity field's dimension as
`x-dimension`, and Plant as Code's overlays (`overlays/`) are generated from the same models.

## Findings

Every validator reports in one format:

```text
file:line: level rule [ids]: message -- hint
```

`level` is `error`, `warning` or `info`; `rule` is a stable rule id such as `pac.unit-legacy`;
`ids` are the ids of the objects concerned. A finding's key hashes the rule, the file and the data
path (not the line), so it survives edits elsewhere in the file. An accepted finding, with a
reason, is a deviation.

### Rule ids (0.1)

| Rule | Level | When |
| --- | --- | --- |
| `pac.yaml-syntax` | error | The file is not YAML |
| `pac.schema-missing` | error | No `schema:` header |
| `pac.schema-unknown` | error | Unknown format or version |
| `pac.field-unknown` | error | A key the format does not define |
| `pac.field-missing` | error | A required key is missing |
| `pac.value-invalid` | error | A value breaks a type or rule of its field |
| `pac.provenance-missing` | error | A quantity has no provenance, here or inherited |
| `pac.tbd-not-draft` | error | `TBD` in a value that is checked or released |
| `pac.unit-legacy` | warning | A pre-UCUM unit spelling |
| `pac.value-legacy` | warning | A value written in an older spelling the format still reads, e.g. a point `{x, y, z, unit}` (ADR 0004) |
| `pac.schema-version` | warning | A value written in a newer version's spelling than the file's `schema:` names, which a reader of that version refuses |
