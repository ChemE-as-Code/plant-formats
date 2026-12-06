# Example: lactic-acid-1, lactic acid by batch fermentation

A slice of the lactic-acid-1 plant from the [ChemE-as-Code process library](https://github.com/ChemE-as-Code/process-library)
(`processes/lactic-acid-1`), written in the shared formats: 100 000 t/a lactic acid (88 wt%) by batch
fermentation of glucose with lime, with a continuous downstream. It is the library's one plant with
a batch recipe: 16 fermenters take batches in turn on a dedicated train.

| File | What it shows |
| --- | --- |
| `plant.yaml` | `pac/plant/0.1`: the document aliases and their order |
| `design-basis.yaml` | `pac/design-basis/0.8`: the materials the recipe names (ISA-95 MaterialDefinition), the operating time and the nominal batch size |
| `equipment.yaml` | The 16 production fermenters R-201A to P with ids, tags, DEXPI classes and quantities (no shared equipment format yet, so no header) |
| `fermentation.batchml.yaml` | `pac/batchml-recipe/0.2`: the fermentation as an ISA-88 master recipe under BatchML's names: formula parameters as quantities, a procedure with one unit procedure on any of the 16 fermenters (by equipment id) and its five operations with their durations, the batch size a reference to the design basis |

```sh
plant-formats validate examples/lactic-acid-1      # 0 errors, 0 warnings
```

Converted from the library's `process/recipe.yaml` (`cheme/recipe/v1`): `unit_procedures` became
the procedure's `UnitProcedure` elements, `unit: R201` with `parallel: 16` an equipment requirement
naming the 16 fermenters, each operation's `duration` (hours, no unit in the library file) a
`duration` parameter in `h`. The operations' `kind` (charge, react, transfer, clean) has no BatchML
field and is left to the descriptions; the titer, productivity and temperature in the library's
titles and comments are formula parameters here.

**Source and licence.** The data comes from the ChemE-as-Code process library (Process
Intelligence Research, Delft University of Technology), library commit `8696f6d6`. It is licensed
under CC BY 4.0 (the library's LICENSE-DATA). The values are research results at concept or basic
engineering maturity, produced by AI agents under human direction and not independently reviewed;
not approved for construction.
