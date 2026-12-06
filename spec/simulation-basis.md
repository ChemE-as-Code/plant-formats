# Simulation basis: `pac/simulation-basis/0.2` (draft), profile `pac-process`

Licence: CC BY 4.0.

Decision 9: the DEXPI Process model is the shared process structure (its YAML notation is owned
by pyDEXPI, decision 10): process steps, streams, ports, material templates and states. What a
process simulation needs beyond that structure is the joint profile `pac-process`, written in this
file and keyed by the process model's ids, never copying them: the thermodynamic method (with an
optional CAPE-OPEN property package), the operating and design cases, the specifications per
process step, the tear streams with their guesses, and the convergence settings, from ChemE-as-Code;
the conditions per material state and the reactions per reacting step, from Plant as Code's
simulation basis 0.1. DEXPI's asset-lifecycle practice keeps the simulation model apart from the
process model; this file is that part.

```yaml
schema: pac/simulation-basis/0.2
profiles: [pac-process/0.3]
provenance: assumed
property_method:
  model: Peng-Robinson
  interaction_parameters:
    - {components: [argon, oxygen], kij: {value: 0.0143, unit: "1"}}
  cape_open: {package: Peng-Robinson, prog_id: Example.PropertyPackageManager}   # optional
cases:
  - {id: design, default: true, capacity: {ref: "design_basis#MaterialDefinition[prd_gox].flow"}}
tear_streams: [S5, S5B]
convergence: {method: wegstein, max_iterations: 100, tolerance: {abs: {value: 1, unit: kg/h}, rel: 0.005}}
specs:
  K1101:
    outlet_pressure: {value: 6.02, unit: "bar{a}"}
    efficiency: {value: 0.82, unit: "1"}
```

0.2 is the first shared version. PaC 0.1 files are not read: they wrote the DEXPI notation
(`{Value, Unit, Scope, Range}`) and `PaC.`-prefixed keys, and kept per-component constants here.
Migration: quantities to the core notation (`Scope: Operating` → `scope: operating`, `Provenance:
Estimated` → `provenance: assumed, origin: estimate`, `bar` → `bar{a}` or `bar{g}`), the `PaC.`
prefix dropped, `components` moved to [`pac/components/0.1`](components.md). Profile
`pac-process/0.3` is PaC's 0.2 plus ChemE-as-Code's method, cases, specs, tears and convergence;
`profiles:` may name either.

Ids of the process model (steps, streams, ports, material states) are not shared `Id`s: DEXPI
writes `K1101`, `S5B`, `uo_reactors`; they match `^[A-Za-z_][A-Za-z0-9_.-]*$`. Component ids are
the plant's component list's. The document's (and each section's) `provenance` and `status` are the
defaults for the quantities below them.

| Section | Standard | Content |
| --- | --- | --- |
| `simulator` | pac | The simulator the basis was written for (`dwsim`, `aspen-plus`, `idaes`, ...). Informative: the basis is the same for any simulator |
| `property_method` | `pac-process`; CAPE-OPEN Thermo 1.1 | `model` (required: the thermodynamic model), `package` (the simulator's package name), `phase_models` (property → model), `compounds` (component id → the simulator's compound name), `interaction_parameters` (`{components: [a, b], kij}`, one per pair), `selection` (`facts`, `substitution`: why this method), `cape_open` |
| `property_method.cape_open` | CAPE-OPEN Thermo 1.0 / 1.1 | Optional: `package` (required), `manager`, `prog_id`, `clsid` (a GUID), `thermo_version` (`1.1` default). The method stays the source; the reference says which CAPE-OPEN package provides it |
| `cases` | `pac-process` | `{id, description?, kind? (design, operating, turndown, start-up, upset, other), default?, capacity? (quantity or ref), provenance?, source?}`; a quantity anywhere in the file names its case in `case` |
| `specs` | `pac-process`, by ProcessSteps ids | Per step: `unit` (the simulator's unit model where the DEXPI class does not say it), `outlet_pressure`, `outlet_temperature`, `pressure_drop` (a pressure difference), `duty`, `efficiency`, `drive_efficiency`, `stages`, `min_approach`; per port `outlet_temperatures`, `pressure_drops`, `pairs` (inlet → outlet), `split`; `recoveries` (component id → share) with `recovery_outlet`; columns `feed_stage`, `feed_stages`, `condenser` (`total`, `partial`, `none`), `reboiler`, `condenser_pressure`, `reboiler_pressure`, `reflux_ratio`, `vapor_flow`, `condenser_spec`, `reboiler_spec` (`{flow}`), `side_draws` (`{stage, phase, flow}`), `heat_integration.condenser_of`; text `basis_source`, `operating_basis` |
| `exclude` | `pac-process` | Steps left out of the simulation; streams from them are feeds, into them products |
| `tear_streams` | `pac-process`, by stream ids | One stream per recycle loop |
| `guesses` | `pac-process` | Tear stream → first guess `{temperature, pressure, flow, composition}`; a guess, never a stream value |
| `convergence` | `pac-process` | `method` (`substitution`, `wegstein` (default), `broyden`, `newton`), `max_iterations` (100), `damping` (substitution), `tolerance {abs (a flow), rel}` |
| `min_approach` | `pac-process` | The least temperature difference every simulated exchanger is checked against |
| `material_states` | `pac-process` (PaC 0.1), by MaterialStates ids | `Temperature`, `Pressure` (a quantity, a ref, or a list of them, one per `scope`), `MeanHeatCapacity` |
| `reactions` | `pac-process` (PaC 0.1), by ReactingChemicals step ids | Lists of `{id, Description, Stoichiometry {basis, coefficients}, key_component, Conversion, ReactedAmount, HeatOfReaction, Catalyst {MaterialReference, Amount}}` |

Shares (`split`, `recoveries`, `efficiency`) are dimensionless quantities, so they carry provenance;
stage counts are integers.

## Rules

| Rule | Level | When |
| --- | --- | --- |
| `pac.value-invalid` | error | A process model id or port id that is not one; a component key that is not an `Id`; a case id twice or more than one default case; a quantity naming a case that `cases` lacks (when `cases` is given); a stream twice in `tear_streams`; a guess for a stream that is not torn; a step both excluded and specified; an interaction pair twice or a component paired with itself; a share outside 0..1; `recoveries` without `recovery_outlet`; a port both inlet and outlet in `pairs`; a flow that is not a mass, molar or volume flow; `Conversion` without `key_component`, or a key component not in the stoichiometry; a reaction id twice in a step; a `pac-process` profile version other than 0.2 or 0.3; a CLSID that is not a GUID |
| `pac.component-unknown` | error | Across the plant: a component key or composition names a component the component list lacks (see [components](components.md)) |

Not yet checked (it needs the DEXPI YAML notation of pyDEXPI): that `specs`, `exclude`,
`tear_streams`, `guesses`, `material_states` and `reactions` name objects of the process model, and
port keys ports of their step.

Example: [`examples/asu-1/simulation-basis.yaml`](../examples/asu-1/simulation-basis.yaml).
