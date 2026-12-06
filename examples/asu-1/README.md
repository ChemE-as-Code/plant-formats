# Example: ASU-1, a cryogenic air separation unit

A slice of the ASU-1 plant from the [ChemE-as-Code process library](https://github.com/ChemE-as-Code/process-library)
(`processes/asu-1`), written in the shared formats: 500 t/d gaseous oxygen at 30 bar(g), a
double-column process without an argon column, with liquid backup storage.

| File | What it shows |
| --- | --- |
| `plant.yaml` | `pac/plant/0.1`: the document aliases references use, and their order |
| `tagging.yaml` | `pac/tagging/0.1`: the plant's tag convention (its decision D-007); every equipment, instrument and line tag of the full plant matches it |
| `design-basis.yaml` | Quantities with UCUM units (`bar{g}`, `m3{normal}/h`, `t/d`), provenance inherited from the file, a mole composition. No shared design-basis format exists yet, so the file has no header; its quantities are still checked |
| `components.yaml` | `pac/components/0.1`: the five components (DEXPI material components with CAS, ChEBI, formula, molar mass) that every composition is keyed by |
| `simulation-basis.yaml` | `pac/simulation-basis/0.2`, profile `pac-process`: the DWSIM simulation's method (Peng-Robinson, the fitted Ar/O2 kij), its case, tear streams, convergence and the specifications of 19 process steps, keyed by the process model's ids, every value with a UCUM unit |
| `equipment.yaml` | Five items with tags, DEXPI classes, quantities, and `{ref}` values that point upstream into the design basis |
| `review-layout14.yaml` | `pac/bcf-review/0.2`: the library's layout review 14 as BCF 3.0 topics (severity as priority, the items as selected objects, labels naming the work packages) |
| `review-actions.yaml` | `pac/review-actions/0.2`: the two work packages that closed the review's findings, with their closing commits |
| `holds.yaml` | `pac/holds/0.1`: the engineering hold on the main air compressor's discharge pressure, raised and lifted |
| `deviations.yaml` | `pac/deviations/0.4`: accepted P&ID findings of the library's checks (rule, file, target, reason, who accepted), and known simulation deviations deferred |

```sh
plant-formats validate examples/asu-1      # 0 errors, 0 warnings
```

The four lifecycle files are not declared in `plant.yaml` yet; validate them one by one
(`plant-formats validate examples/asu-1/holds.yaml`).

Compare the library's own files, which use units in key names (`gox_t_per_d`,
`delivery: {pressure_barg: 30}`): moving them to this notation is phase 1 of the migration.

**Source and licence.** The data comes from the ChemE-as-Code process library (Process
Intelligence Research, Delft University of Technology), library commit `8696f6d6`. It is licensed
under CC BY 4.0 (the library's LICENSE-DATA). The values are research results at concept or basic
engineering maturity, not approved for construction.
