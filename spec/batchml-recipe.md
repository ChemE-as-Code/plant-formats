# Batch recipe: `pac/batchml-recipe/0.2` (draft)

Licence: CC BY 4.0.

One batch recipe in ISA-88's terms, under the names of BatchML (MESA's B2MML/BatchML V0700,
`BatchML-GeneralRecipe.xsd` and `BatchML-BatchInformation.xsd`). A file holds one recipe, either

- a **general recipe** (`GRecipe`): the formula as materials in and out, and an equipment-independent
  procedure of process stages, process operations and process actions (ISA-88's process model), or
- a **master recipe** (`MasterRecipe`): the formula as parameters, and a procedure of unit
  procedures, operations and phases (ISA-88's procedural control model) with the equipment each
  needs.

0.2 continues Plant as Code's `pac/batchml-recipe/0.1` (a general recipe) and adds the master
recipe. Every value is a core `Quantity` (or a `{ref}` to one upstream), not BatchML's
`{ValueString, DataType, UnitOfMeasure}`: a 0.1 file migrates by renaming `ValueString` or
`QuantityString` to `value` and `UnitOfMeasure` to `unit` (as a UCUM code), dropping `DataType`, and
writing a `ProcessElementParameter`'s one-item `Value` list as the item.

The notation is lighter than BatchML's XML, as in Plant as Code: an element's children are a list
under it (`ProcessElement`, `RecipeElement`), and the list order is the sequence. BatchML's
`ProcedureLogic` (steps, transitions and links, for parallel branches) is not in 0.2.

```yaml
schema: pac/batchml-recipe/0.2
provenance: assumed
MasterRecipe:
  ID: rcp_lactic_fermentation
  Header: {ProductID: int_broth, BatchSize: {ref: "design_basis#batch.size_nominal"}}
  Formula:
    Parameter:
      - {ID: milk_of_lime, ParameterType: ProcessInput, MaterialID: int_milk_of_lime}
      - {ID: titer, ParameterType: ProcessParameter, Value: {value: 130, unit: g/L}}
  RecipeElement:
    - ID: fermentation
      RecipeElementType: Procedure
      RecipeElement:
        - ID: fermenter_cycle
          RecipeElementType: UnitProcedure
          EquipmentRequirement:
            - {ID: er_fermenter, EquipmentClassID: Vessel, EquipmentID: [eq_r201a, eq_r201b]}
          RecipeElement:
            - {ID: fill, RecipeElementType: Operation, Parameter: [{ID: duration, Value: {value: 4, unit: h}}]}
```

The document's `provenance` and `status` are the defaults for every quantity in it.

## General recipe (`GRecipe`)

| Field | Standard | Content |
| --- | --- | --- |
| `ID`, `Description` | BatchML GRecipe | `ID` required |
| `GRecipeType` | BatchML | `General`, `Site` or `Other` |
| `LifeCycleState` | BatchML | `Draft`, `Approved`, `Released`, `Effective`, `Withdrawn`, `Other` |
| `Header` | BatchML (`ProductID`, `ProductName`, `BatchSize` as in Plant as Code) | `ProductID` a design-basis material; `BatchSize` a mass, volume or amount (BatchML's Nominal as `value`, Min and Max as `range`) or a `{ref}`; `Description`, `DerivedFromID`, `EffectiveDate`, `ExpirationDate` |
| `Formula.ProcessInputs`, `.ProcessOutputs`, `.ProcessIntermediates` | BatchML | `{ID?, Description?, MaterialsType?, Material: [{ID, MaterialID, Description?, Order?, Amount?}]}`; `MaterialID` a design-basis material, `Amount` per batch (mass, volume or amount, or a `{ref}`) |
| `Formula.ProcessElementParameter` | BatchML | Formula parameters `{ID, Description?, Value}` |
| `ProcessProcedure` | BatchML ProcessElement | The procedure, `ProcessElementType: Process`, with its `ProcessElement` children |
| `ProcessElement` | BatchML | `{ID, Description?, ProcessElementType, LifeCycleState?, ProcessElementParameter, ResourceConstraint, ProcessElement}`; types `Process`, `Process Stage`, `Process Operation`, `Process Action`, `Other` |
| `ResourceConstraint` | BatchML | `{ConstraintID, Description?, ConstraintType: [..], LifeCycleState?, Range: [quantities]}` |

## Master recipe (`MasterRecipe`)

| Field | Standard | Content |
| --- | --- | --- |
| `ID`, `Version`, `VersionDate`, `Description` | BatchML MasterRecipe | `ID` required |
| `LifeCycleState` | BatchML (the general recipe's) | As above |
| `Header` | BatchML Header | As above |
| `Formula.Parameter` | BatchML Formula | `{ID, Description?, ParameterType?, MaterialID?, Value?}`; `ParameterType` `ProcessInput`, `ProcessOutput`, `ProcessParameter` or `Other`; `MaterialID` (pac) names the material of an input or output; `Value` a quantity or `{ref}` |
| `EquipmentRequirement` | BatchML | On the recipe or an element: `{ID, Description?, Constraint: [{ID, Condition}], EquipmentClassID?, EquipmentID: [ids]}`. `EquipmentClassID` and `EquipmentID` are B2MML's equipment specification names: the class, and the equipment-list items that meet it (any one, unless a constraint says otherwise) |
| `RecipeElement` | BatchML | `{ID, Version?, Description?, RecipeElementType, EquipmentRequirement, Parameter, RecipeElement}`; types `Procedure`, `UnitProcedure`, `Operation`, `Phase` (and BatchML's `UnitRecipe`, `Allocation`, `Begin`, `End`, `RecipeSegment`, `Other`) |

## Rules

| Rule | Level | When |
| --- | --- | --- |
| `pac.value-invalid` | error | Both or neither of `GRecipe` and `MasterRecipe`; an element holding one of its own level or above (Procedure > UnitProcedure > Operation > Phase; Process > Process Stage > Process Operation > Process Action; `Other` anywhere); a master recipe's top element that is no `Procedure`, or a general recipe's `ProcessProcedure` that is no `Process`; element ids twice in a recipe, parameter ids twice in an element or formula, material ids twice in a formula, equipment requirement ids twice; a `MaterialsType` that is not its slot's; a `MaterialID` on a parameter that is no input or output; a batch size or amount that is no mass, volume or amount of substance |
| `pac.id-unresolved` | error | Across the plant: a `ProductID` or `MaterialID` that is no `design_basis#MaterialDefinition[*]` id, an `EquipmentID` that is no `equipment#equipment[*]` id. Checked when the plant declares those documents |

Example: [`examples/lactic-acid-1/fermentation.batchml.yaml`](../examples/lactic-acid-1/fermentation.batchml.yaml).
