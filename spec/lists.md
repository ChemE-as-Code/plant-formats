# Equipment, line and instrument lists: `pac/equipment-list/0.1`, `pac/line-list/0.1`, `pac/instrument-list/0.1` (draft)

Licence: CC BY 4.0.

A plant's three registers: its equipment, its lines and its instruments, each item with an `id` and
its tag. Plant as Code has no list formats (its lists are generated from the DEXPI P&ID); these are
new.

## Source today, derived tomorrow

In the target state a list is a view of the DEXPI P&ID: every tag, class, line number, connection
and design condition is written once, in the P&ID, and the list is generated from it (Gate D: no
derived field is written in a source file; no tag is kept in two files). Until a plant's P&ID is
DEXPI YAML, its lists are where those facts are written. Both states are valid files:

- Every field the P&ID owns has DEXPI 2.0.1's attribute name, spelled as the DEXPI YAML writes it
  (`TagName`, `type`, `UpperLimitDesignPressure`, `LineNumber`, `FluidCode`, `PipingClassCode`).
  Deriving the list from the P&ID is then a copy, not a mapping. These fields are `value_or_ref`
  (column *P&ID* below).
- A list without `pid:` is the source of its P&ID fields: they are values.
- A list with `pid: <alias>` names the plant's DEXPI YAML P&ID. From then on the P&ID owns those
  fields: each is a `{ref}` into the P&ID or left out, and a value written in one is an error. Only
  the list's own fields (`note`, `service`, an instrument's set points) stay values. When a tool
  generates the list, it writes the references (or the plant drops the list).

```yaml
schema: pac/equipment-list/0.1
pid: pid                     # the P&ID is DEXPI YAML: P&ID fields are references
equipment:
  - id: eq_p101
    TagName: {ref: "pid#Equipment[eq_p101].TagName"}
    UpperLimitDesignPressure: {ref: "pid#Equipment[eq_p101].Chambers[design].UpperLimitDesignPressure"}
```

The document's `provenance` and `status` are the defaults for every quantity in it.

## Equipment list

| Field | Standard | P&ID | Content |
| --- | --- | --- | --- |
| `pid` | pac | | The alias of the DEXPI YAML P&ID (see above) |
| `description` | — | | |
| `equipment[*].id` | shared `Id` | | Required, unique; the DEXPI object's id once the P&ID is DEXPI YAML |
| `TagName` | DEXPI 2.0.1 | yes | The tag, unique; checked against `tagging.yaml` |
| `type` | DEXPI 2.0.1 class | yes | A DEXPI class name (`CentrifugalPump`, `PaC.<Class>`); one the tag's code stands for |
| `EquipmentDescription` | DEXPI 2.0.1 | yes | The service, in words |
| `sheet` | pac | yes | The P&ID sheet the item is on |
| `UpperLimitDesignPressure`, `LowerLimitDesignPressure` | DEXPI 2.0.1 (Chamber) | yes | Pressure, gauge or absolute |
| `UpperLimitDesignTemperature`, `LowerLimitDesignTemperature` | DEXPI 2.0.1 (Chamber) | yes | Temperature |
| `MaterialOfConstructionCode` | DEXPI 2.0.1 (Chamber) | yes | Text |
| `note` | — | | |

DEXPI writes design conditions per chamber; 0.1 lists one set per item (the item's main chamber).
An exchanger's second chamber is in the P&ID until a later version lists chambers.

## Line list

| Field | Standard | P&ID | Content |
| --- | --- | --- | --- |
| `pid`, `description` | as above | | |
| `lines[*].id` | shared `Id` | | Required, unique |
| `LineNumber` | DEXPI 2.0.1 `PipingNetworkSystem` | yes | Unique; checked against `tagging.yaml` |
| `FluidCode` | DEXPI 2.0.1 | yes | One of `tagging.yaml`'s `fluid_codes`, the one the line number names |
| `NominalDiameterRepresentation` | DEXPI 2.0.1 | yes | e.g. `DN150` |
| `PipingClassCode` | DEXPI 2.0.1 | yes | A class of the plant's `pac/pipe-classes` |
| `InsulationType`, `HeatTracingType` | DEXPI 2.0.1 | yes | An insulation type of the pipe classes; none: bare |
| `from`, `to` | pac (DEXPI connectivity) | yes | An equipment or line id, or `battery_limit`, `atmosphere`, `drain`, `road_tanker`; ids, never tags |
| `sheet` | pac | yes | The P&ID sheet the line starts on |
| `UpperLimitDesignPressure`, `UpperLimitDesignTemperature`, `LowerLimitDesignTemperature` | DEXPI 2.0.1 | yes | Often a reference to the pipe class or an item |
| `service`, `note` | — | | What the line carries, in words |

## Instrument list

| Field | Standard | P&ID | Content |
| --- | --- | --- | --- |
| `pid`, `description` | as above | | |
| `instruments[*].id` | shared `Id` | | Required, unique |
| `tag` | ISA-5.1; DEXPI 2.0.1 `ProcessInstrumentationFunctionCategory` + `ProcessInstrumentationFunctions` + `ProcessInstrumentationFunctionNumber` | yes | Unique; checked against `tagging.yaml` |
| `sheet` | pac | yes | |
| `SensingLocation` | DEXPI 2.0.1 `ProcessSignalGeneratingFunction` | yes | The equipment or line id it measures on |
| `'set point'`, `'set point high'`, `'set point low'` | CFIHOS 2.0 property names | | Quantities (any dimension) or references |
| `'signal type'` | CFIHOS 2.0 property name | | Text |
| `service`, `note` | — | | |

## Rules

Single file:

| Rule | Level | When |
| --- | --- | --- |
| `pac.value-invalid` | error | An id or a tag (`TagName`, `LineNumber`, `tag`) twice; a `type` that is not a DEXPI class name; an end (`from`, `to`) or `SensingLocation` that is not an id; a quantity of the wrong dimension; with `pid`, a P&ID field written as a value |
| `pac.field-unknown`, `pac.field-missing`, `pac.provenance-missing` | error | As in the core types |

Across the plant (run by the plant validator, `PLANT_CHECKS` in `plant_formats.lists`; each check
runs when the plant has the documents it needs):

| Rule | Level | When |
| --- | --- | --- |
| `pac.tag-invalid` | error | A tag does not match `tagging.yaml`'s pattern for its kind (equipment, line, instrument), or its equipment code is not declared |
| `pac.tag-class` | error | An item's `type` is not a class its tag's equipment code stands for |
| `pac.fluid-code` | error | A line's `FluidCode` is not in `fluid_codes`, or differs from the line number's fluid group; a pipe class names an undeclared fluid code |
| `pac.tag-duplicate` | error | A tag is listed in two documents |
| `pac.id-duplicate` | error | An id is in two lists of the same kind; two datasheets for one item |
| `pac.id-unresolved` | error | A line end, `SensingLocation`, `PipingClassCode`, `InsulationType`, a datasheet's `equipment` or a level's `instrument` names nothing the plant's lists or pipe classes declare; a `pid` alias that is not a YAML document of the plant |
| `pac.ref-type` | error | A `{ref}` in a field with a dimension does not lead (through references to references) to a quantity of that dimension |

Conventional aliases (the overlays' `of:`): `equipment_list`, `line_list`, `instrument_list`,
`pipe_classes`, `pid`.

Examples: [`examples/asu-1/equipment-list.yaml`](../examples/asu-1/equipment-list.yaml),
[`line-list.yaml`](../examples/asu-1/line-list.yaml),
[`instrument-list.yaml`](../examples/asu-1/instrument-list.yaml).
