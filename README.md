# plant-formats

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25868179.svg)](https://doi.org/10.5281/zenodo.25868179)

Shared, standards-based file formats for chemical plants written as code: one data model that
[ChemE-as-Code](https://github.com/ChemE-as-Code) and [Plant as Code](https://github.com/acceleer/plant-as-code)
both read and write, so a plant described in git is not tied to one tool.

The formats follow the standards wherever one exists: DEXPI 2.0.1 for P&IDs and process models,
CFIHOS 2.0 for datasheet properties, IFC 4.3 / IFCX for 3D, ISA-88 / BatchML for recipes,
BCF 3.0 for reviews and UCUM for units. Where no standard has a word, the format says so.

> Status: **0.2, alpha.** Every format family of the joint plan is drafted (23 formats and the
> IFCX `pac::` namespace) and awaits review by both projects. Nothing is frozen until 1.0.

## What is in it

| Part | Where | Licence |
| --- | --- | --- |
| The specification (the formats in words) | [`spec/`](spec/) | CC BY 4.0 |
| Pydantic v2 models, the source of truth | [`src/plant_formats/`](src/plant_formats/) | Apache-2.0 |
| JSON Schema 2020-12, generated from the models | [`schemas/`](schemas/) | Apache-2.0 |
| Plant as Code's format overlays (`pac/format-overlay/0.1`), generated from the models: `plant-formats overlay` | [`overlays/`](overlays/) | Apache-2.0 |
| Conformance suite: valid and invalid files with the expected findings | [`conformance/`](conformance/) | CC BY 4.0 |
| A validator, `plant-formats validate`, with an IFCX checker and writer and a clash check | [`src/plant_formats/`](src/plant_formats/) | Apache-2.0 |
| Worked examples from the ChemE-as-Code library: an air separation unit (every format family) and a lactic acid fermentation (batch recipe) | [`examples/`](examples/) | CC BY 4.0 |

## Formats

| Family | Format | Standard it follows | Spec |
| --- | --- | --- | --- |
| Plant | `pac/plant/0.1`: document aliases and their order | — | [plant](spec/plant.md) |
| | `pac/tagging/0.1`: the plant's tag convention | ISA-5.1, DEXPI tag names | [core types](spec/core-types.md) |
| | `pac/design-basis/0.8`: the owner's brief | DEXPI, IFC 4.3 IfcSite, CFIHOS, ISA-95 | [design basis](spec/design-basis.md) |
| Process | `pac/components/0.1`: the chemical components | DEXPI MaterialComponent | [components](spec/components.md) |
| | `pac/simulation-basis/0.2` (profile `pac-process`): thermo method, cases, specs, tears | DEXPI process model ids, CAPE-OPEN | [simulation basis](spec/simulation-basis.md) |
| P&ID | pyDEXPI's YAML notation (`*.dexpi.yaml`), owned and checked by pyDEXPI | DEXPI 2.0.1 | [plant](spec/plant.md) |
| Lists and datasheets | `pac/equipment-list/0.2`, `pac/line-list/0.2`, `pac/instrument-list/0.1`, `pac/special-item-list/0.1` | DEXPI 2.0.1 attribute names | [lists](spec/lists.md) |
| | `pac/datasheet/0.3` | CFIHOS 2.0 property names | [datasheet](spec/datasheet.md) |
| | `pac/pipe-classes/0.3` | — | [pipe classes](spec/pipe-classes.md) |
| Lifecycle | `pac/batchml-recipe/0.2` | ISA-88 / BatchML | [recipe](spec/batchml-recipe.md) |
| | `pac/bcf-review/0.2`, `pac/review-actions/0.2` | BCF 3.0 | [review](spec/bcf-review.md) |
| | `pac/issues/0.1`, `pac/holds/0.1` | DEXPI approval life cycle | [issues](spec/issues.md) |
| | `pac/deviations/0.4`: accepted findings | — | [deviations](spec/deviations.md) |
| Safety | `pac/hazop/0.3`: one linked scenario model; HAZOP, LOPA and bow-tie views generated | IEC 61882, LOPA, IEC 61511 | [hazop](spec/hazop.md) |
| | `pac/cause-effect/0.4` | IEC 61511 | [cause and effect](spec/cause-effect.md) |
| | `pac/relief-cases/0.2` | API 520 / 521 / 526 | [relief cases](spec/relief-cases.md) |
| | `pac/hazardous-areas/0.3` | IEC 60079-10-1 | [hazardous areas](spec/hazardous-areas.md) |
| Layout and 3D | `pac/layout-requirements/0.3`, `pac/layout-concept/0.3`, `pac/routing/0.2` | IFC 4.3 classes | [layout concept](spec/layout-concept.md) |
| | IFCX files with IFC 4.3 classes and the declared `pac::` namespace 0.9 | IFC 4.3, IFCX | [IFCX](spec/ifcx.md) |

Validating a plant (`plant-formats validate <plant dir>`) checks every document as its format,
every reference across documents, the cross-document rules of each family (components, tags,
lists, SIFs, layout clashes), applies the plant's accepted deviations, and leaves `*.dexpi.yaml`
to pyDEXPI.

What is **not** in it: tool-specific formats (they stay in each tool until a second party needs
them), and physical or safety rules (balances, hydraulics, relief), which stay in each tool as
rule packages.

## Core types (0.1)

Every format builds on these; the full rules are in [spec/core-types.md](spec/core-types.md).

```yaml
schema: pac/<name>/<major.minor>      # every file starts with its format and version
provenance: specified                  # default for every value below that does not say
design_pressure: {value: 6, unit: "bar{g}", provenance: assumed, origin: design-rule}
feed: {basis: mass, values: {water: 0.7, ethanol: 0.3}}
ambient_max: {ref: "design_basis#climate.'upper limit site ambient temperature'"}
```

- **Quantity** `{value, unit, provenance, status, origin?, source?, uncertainty?, scope?, range?, case?}`;
  units are UCUM codes, and a pressure says gauge (`bar{g}`) or absolute (`bar{a}`).
- **Composition** keyed by component id, summing to 1 (or 100 %).
- **Ref** `{ref: "<alias>#<path>"}` with `[id]` selectors and `[Key=Value]` filters.
- **Id** readable snake_case, separate from the **Tag**, which follows the plant's `tagging.yaml`.
- **Status** `draft | checked | released` (DEXPI approval life cycle).
- **Finding** `file:line: level rule [ids]: message -- hint`.

## Use

```sh
pip install plant-formats            # not yet on PyPI; for now: pip install git+https://github.com/ChemE-as-Code/plant-formats
plant-formats validate tagging.yaml
plant-formats validate examples/asu-1   # a whole plant: every document and every reference
plant-formats ifcx check examples/asu-1/layout.ifcx
plant-formats schema --out schemas   # regenerate the JSON Schemas (and the pac:: namespace)
plant-formats overlay --out overlays # regenerate Plant as Code's overlays
```

Editors get completion from the JSON Schema:

```yaml
# yaml-language-server: $schema=https://raw.githubusercontent.com/ChemE-as-Code/plant-formats/main/schemas/tagging-0.1.schema.json
schema: pac/tagging/0.1
```

## Background

The shared model and its migration plan were worked out in a comparison of ChemE-as-Code and
Plant as Code (November–December 2026); the decisions are recorded in
[docs/adr/0001-shared-formats.md](docs/adr/0001-shared-formats.md).

## Citation

Please cite plant-formats with its Zenodo DOI, which always resolves to the latest version:
[10.5281/zenodo.25868179](https://doi.org/10.5281/zenodo.25868179). The authors and version are in
[`CITATION.cff`](CITATION.cff).

## Licence

Code, generated schemas and overlays: [Apache-2.0](LICENSE). Specification text, conformance files
and examples:
[CC BY 4.0](LICENSE-SPEC). Both allow commercial use. See [NOTICE](NOTICE) for attribution.
