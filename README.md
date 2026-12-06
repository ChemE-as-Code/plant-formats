# plant-formats

Shared, standards-based file formats for chemical plants written as code: one data model that
[ChemE-as-Code](https://github.com/ChemE-as-Code) and [Plant as Code](https://github.com/acceleer/plant-as-code)
both read and write, so a plant described in git is not tied to one tool.

The formats follow the standards wherever one exists: DEXPI 2.0.1 for P&IDs and process models,
CFIHOS 2.0 for datasheet properties, IFC 4.3 / IFCX for 3D, ISA-88 / BatchML for recipes,
BCF 3.0 for reviews and UCUM for units. Where no standard has a word, the format says so.

> Status: **0.1, alpha.** The core types are drafted for review by both projects. Nothing is
> frozen until 1.0.

## What is in it

| Part | Where | Licence |
| --- | --- | --- |
| The specification (the formats in words) | [`spec/`](spec/) | CC BY 4.0 |
| Pydantic v2 models, the source of truth | [`src/plant_formats/`](src/plant_formats/) | Apache-2.0 |
| JSON Schema 2020-12, generated from the models | [`schemas/`](schemas/) | Apache-2.0 |
| Plant as Code's format overlays (`pac/format-overlay/0.1`), generated from the models: `plant-formats overlay` | [`overlays/`](overlays/) | Apache-2.0 |
| Conformance suite: valid and invalid files with the expected findings | [`conformance/`](conformance/) | CC BY 4.0 |
| A validator, `plant-formats validate` | [`src/plant_formats/cli.py`](src/plant_formats/cli.py) | Apache-2.0 |
| A worked example: an air separation unit from the ChemE-as-Code library | [`examples/asu-1/`](examples/asu-1/) | CC BY 4.0 |

Formats in 0.1: `pac/plant` (the [plant manifest](spec/plant.md): document aliases and their
order, so references can be checked across files) and `pac/tagging` (a plant's tag convention).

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
plant-formats schema --out schemas   # regenerate the JSON Schemas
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

## Licence

Code and generated schemas: [Apache-2.0](LICENSE). Specification text and conformance files:
[CC BY 4.0](LICENSE-SPEC). Both allow commercial use. See [NOTICE](NOTICE) for attribution.
