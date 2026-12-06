# Components: `pac/components/0.1` (draft)

Licence: CC BY 4.0.

The chemical components a plant uses. The list is the one place a component id is declared:
every composition (decision 8) and every other value keyed by component (recoveries, interaction
parameters, stoichiometry) uses these ids, and a DEXPI process model's `MaterialComponents` carry
the same ids. Each entry is a DEXPI 2.0.1 material component with the pure-component constants of
the `pac-process` profile; Plant as Code's simulation basis 0.1 kept those constants per component
(`PaC.CASRegistryNumber`, `PaC.MolecularWeight`, ...), and they move here under the same names.

```yaml
schema: pac/components/0.1
provenance: given
components:
  - id: nitrogen
    Label: Nitrogen
    ChEBI_identifier: "CHEBI:17997"
    CASRegistryNumber: 7727-37-9
    MolecularFormula: N2
    MolecularWeight: {value: 28.014, unit: g/mol}
    NormalBoilingPoint: {value: 77.36, unit: K}
```

The document's `provenance` and `status` are the defaults for every quantity in it; a component may
override them.

| Field | Standard | Content |
| --- | --- | --- |
| `id` | DEXPI 2.0.1 `MaterialComponent.Identifier` | Required. A shared `Id` (`water`, `carbon_dioxide`), unique in the list |
| `class` | DEXPI 2.0.1 Process | `PureMaterialComponent` (default) or `CustomMaterialComponent` (a pseudocomponent) |
| `Label`, `Description` | DEXPI 2.0.1 `MaterialComponent` | `Label` required |
| `ChEBI_identifier`, `IUPAC_identifier` | DEXPI 2.0.1 `PureMaterialComponent` | |
| `ProjectReference` | DEXPI 2.0.1 `CustomMaterialComponent` | Where a custom component is defined (an assay, a cut) |
| `CASRegistryNumber` | `pac-process` (`PaC.CASRegistryNumber`) | Checked: pattern and check digit; unique in the list |
| `MolecularFormula` | `pac-process` | Hill notation |
| `MolecularWeight` | `pac-process` (`PaC.MolecularWeight`) | Molar mass |
| `NormalBoilingPoint` | `pac-process` | Temperature, at 101.325 kPa |
| `HeatOfVaporization` | `pac-process` (`PaC.HeatOfVaporization`) | Specific energy |
| `FlashPoint`, `AutoIgnitionTemperature` | `pac-process` (`PaC.` same names) | Temperature |
| `Flammable` | `pac-process` (`PaC.Flammable`) | true / false |
| `GasGroup` | `pac-process` (`PaC.GasGroup`) | `I`, `IIA`, `IIB` or `IIC` (IEC 60079-20-1 group names) |
| `LowerExplosionLimit`, `UpperExplosionLimit` | `pac-process` (`PaC.LowerExplosionLimit`) | Volume fraction in air (`%` or `1`) |
| `provenance`, `status`, `source`, `note` | core | Defaults and citation for the component's values |

In a DEXPI export the profile properties are written as `PaC.<Name>` on the component.
Not in 0.1: Antoine coefficients (PaC 0.1 wrote them with unit `"1"`, an implied unit system); a
vapour-pressure correlation belongs to the property method or a later version with its equation and
units named. DEXPI `MaterialTemplate`s (which components a stream's composition vector lists, in
which order) belong to the process model.

## Rules

| Rule | Level | When |
| --- | --- | --- |
| `pac.value-invalid` | error | Ids or CAS numbers twice; a CAS number whose check digit is wrong; a custom component with a ChEBI, IUPAC or CAS identifier, or a pure one with a `ProjectReference`; a quantity of the wrong dimension |
| `pac.component-unknown` | error (warning in a file without a `schema:` header) | Across the plant: a composition, or a component-keyed value of the simulation basis (`property_method.compounds`, `interaction_parameters[*].components`, `specs.*.recoveries`), names a component the list does not declare. Checked when the plant has a `pac/components` document |

Example: [`examples/asu-1/components.yaml`](../examples/asu-1/components.yaml).
