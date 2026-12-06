# Pipe classes: `pac/pipe-classes/0.3` (draft)

Licence: CC BY 4.0.

A plant's pipe classes and insulation types: the codes a line list names in `PipingClassCode` and
`InsulationType`. 0.3 is the first shared version of Plant as Code's pipe classes (0.1 and 0.2
there). No standard has the file; its names are DEXPI 2.0.1's for a class's code, design limits,
material and insulation, and CFIHOS 2.0's for a size and a rating.

Changes from PaC 0.2: every value is a quantity, so the file-wide `units:` map is gone; an
`insulation` section gives each insulation type its thickness by line size (ChemE-as-Code's pipe
specs had it). PaC's routing geometry and fluid defaults are accepted as written.

```yaml
schema: pac/pipe-classes/0.3
provenance: assumed
classes:
  - PipingClassCode: A1
    'pressure rating': PN16
    MaterialOfConstructionCode: "1.4404"
    services: [PW]
    UpperLimitDesignPressure: {value: 10, unit: "bar{g}"}
    sizes:
      - {nominal diameter: 50, outside diameter: {value: 60.3, unit: mm}, wall thickness: {value: 2.0, unit: mm}}
insulation:
  - id: ins_cold
    InsulationType: cold (PUR)
    thickness:
      - {max_nominal_diameter: 50, InsulationThickness: {value: 80, unit: mm}}
      - InsulationThickness: {value: 100, unit: mm}
```

| Section | Standard | Content |
| --- | --- | --- |
| `classes[*]` | DEXPI 2.0.1; CFIHOS 2.0 names | `PipingClassCode` (required, unique), `name`, `'pressure rating'` (e.g. `PN16`, `Class 300`), `MaterialOfConstructionCode`, `standard` (the pipe, fitting, flange and gasket standards), `services` (fluid codes), `UpperLimitDesignPressure`, `UpperLimitDesignTemperature`, `LowerLimitDesignTemperature`, `InsulationThickness` (by fluid code), `provenance`, `status` |
| `classes[*].sizes[*]` | CFIHOS 2.0 names | `'nominal diameter'` (the DN number, EN ISO 6708: a size code, not a length), `'outside diameter'`, `'wall thickness'` (lengths); each DN once |
| `classes[*]` routing | PaC | `vacuum`, `joints`, `bend_radius_factor`, `tee_ce_factor`, `min_gap_mm`, `min_straight_mm`, `end_fitting_mm`, `max_span_m`, `'face-to-face'` (EN 558), `'dry weight'`, `catalogues`: accepted as written (the `_mm`/`_m` keys are to become quantities) |
| `insulation[*]` | DEXPI 2.0.1 names (added in 0.3) | `id`, `InsulationType` (the name lines write; unique), `purpose`, `thickness [{max_nominal_diameter, InsulationThickness}]` (rising DN limits, the last rule without one), `note` |
| `InsulationType`, `HeatTracingType` | DEXPI 2.0.1 | By fluid code: the lines' default |
| `dead_leg_ratio`, `insulation_density`, `water_filled`, `fluid_*` | PaC | Accepted as written |

## Rules

| Rule | Level | When |
| --- | --- | --- |
| `pac.value-invalid` | error | A class code, insulation id or insulation type twice; a DN twice in a class; thickness rules out of order; a quantity of the wrong dimension |
| `pac.field-unknown` | error | E.g. PaC 0.2's `units:` |
| `pac.fluid-code` | error | Across the plant: a class's `services` or `InsulationThickness`, or the `InsulationType` / `HeatTracingType` defaults, name a fluid code `tagging.yaml` does not declare |
| `pac.id-unresolved` | error | Across the plant: a line names a class or insulation type this file does not have (see [lists.md](lists.md)) |

Example: [`examples/asu-1/pipe-classes.yaml`](../examples/asu-1/pipe-classes.yaml).
