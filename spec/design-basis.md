# Design basis: `pac/design-basis/0.8` (draft)

Licence: CC BY 4.0.

What the plant must do: the owner's brief. Later documents refer to its values
(`{ref: "design_basis#..."}`) and never copy them. 0.8 is the first shared version of Plant as
Code's design basis (0.4–0.7 there) and also reads `pac/design-basis/0.7` files.

The document's `provenance` (usually `specified`: a requirement) and `status` are the defaults for
every quantity in it; every section may override them.

| Section | Standard | Content |
| --- | --- | --- |
| `description` | — | The plant in a paragraph |
| `ProcessPlant` | DEXPI 2.0 PlantStructure | `ProcessPlantName`, `ProcessPlantIdentificationCode` |
| `Site` | DEXPI 2.0 PlantStructure | `SiteName` |
| `IfcSite` | IFC 4.3 IfcSite | `RefElevation` (length), `RefLatitude`, `RefLongitude` (`[deg, min, sec, millionths]` or decimal degrees), `TrueNorth` (`[x, y]` in the plant frame) |
| `climate` | CFIHOS 2.0 property names | `'upper limit site ambient temperature'`, `'lower limit site ambient temperature'`, `'upper limit daily average ambient air temperature'`, `'upper limit relative humidity'`, `'lower limit site relative humidity'`, `'average relative humidity'`, `'average ambient operating pressure at equipment location'`; own: `prevailing_wind` |
| `site_requirements` | ISO/IEC/IEEE 29148 concepts | Requirement entries `{id, text, provenance?, source?, verified_by?, note?}` |
| `MaterialDefinition` | ISA-95 / B2MML | Entries `{ID, Description, MaterialClassID, TestSpecificationID?, annual_demand?, annual?, packaging?, supply?}`; added in 0.8: `flow` (mass, volume or molar flow), `composition`, `delivery {pressure, temperature, battery_limit}` |
| `TestSpecification` | ISA-95 / B2MML | `{ID, Description?, TestSpecificationCriteria: [{Sequence, Expression}]}` |
| `utilities_available` | pac; DEXPI 2.0 electrical names | `{id?, name, fluid_code?, pressure?, supply_temperature?, return_temperature?, capacity_required?, duty_required?, NominalVoltage?, AlternatingCurrentFrequency?, source?, supply?, available?, description?}` |
| `operation` | pac | `process_type` (required), `days_per_week`, `shifts_per_day`, `hours_per_shift`, `weeks_per_year`, `availability`; added in 0.8: `operating_time` (e.g. `8400 h/a`), `turndown` |
| `batch` | pac | `size_nominal`, `size_min` (mass), `cycle_time_target` (time) |
| `scope` | pac | Requirement entries with `system` and `by` |
| `standards` | CFIHOS 2.0 source standard | `{id, code, title}` |
| `constraints` | pac | `headroom_min` (length), `general` (requirement entries) |

Not modelled in 0.8 and accepted as written: `ProcessSteps` (the site's supply steps, which belong
to the DEXPI process model), `storage_requirements`, `cleaning`, `product_families`, `guarantees`,
`liquid_cooling`, `gmp`, `emission_limits`, `batch_units`.

Rules: ids are unique within each list; a material's `TestSpecificationID` names a test
specification of the document; a material's `flow` is a mass, volume or molar flow; quantities
follow the core rules (units of the field's dimension, gauge or absolute pressure).

Example: [`examples/asu-1/design-basis.yaml`](../examples/asu-1/design-basis.yaml).
