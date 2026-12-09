# Equipment, line, instrument and special item lists: `pac/equipment-list/0.2`, `pac/line-list/0.2`, `pac/instrument-list/0.1`, `pac/special-item-list/0.1` (draft)

Licence: CC BY 4.0.

A plant's registers: its equipment, its lines, its instruments and the piping special items its
lines carry, each item with an `id` and its tag. Plant as Code has no list formats (its lists are
generated from the DEXPI P&ID); these are new. The 0.2 lists read 0.1 files unchanged; 0.2 adds an
equipment item's `dimensions`, a line's `segments`, line ends at special items and described
boundaries, and `pid` naming several P&IDs (ADR 0003). Every list and item may carry a tool's
extension keys (`x-<tool>`, core types).

## Source today, derived tomorrow

In the target state a list is a view of the DEXPI P&ID: every tag, class, line number, connection
and design condition is written once, in the P&ID, and the list is generated from it (Gate D: no
derived field is written in a source file; no tag is kept in two files). Until a plant's P&ID is
DEXPI YAML, its lists are where those facts are written. Both states are valid files:

- Every field the P&ID owns has DEXPI 2.0.1's attribute name (`TagName`, `type`,
  `UpperLimitDesignPressure`, `LineNumber`, `FluidCode`, `PipingClassCode`). The DEXPI YAML writes
  the same attributes in camelCase (`tagName`), so deriving the list from the P&ID is a copy with
  that change of spelling, not a mapping. These fields are `value_or_ref` (column *P&ID* below).
- A list without `pid:` is the source of its P&ID fields: they are values.
- A list with `pid: <alias>` names the plant's DEXPI YAML P&ID; a plant with several sheets names
  them all, `pid: [pid_p_01, pid_p_02]`. From then on the P&ID owns those fields: each is a
  `{ref}` into the P&ID or left out, and a value written in one is an error. Only the list's own
  fields (`note`, `service`, an instrument's set points, an item's `dimensions`) stay values. When
  a tool generates the list, it writes the references (or the plant drops the list).
- An item's `id` is the list's own. A `{ref}` names the P&ID's object by the id the P&ID gives it
  (pyDEXPI's notation mints ids such as `V101` or `Line_AIR1001`) and its attribute as the notation
  spells it (`tagName`, the camelCase of DEXPI's `TagName`). A list keeps DEXPI's attribute names.

```yaml
schema: pac/equipment-list/0.2
pid: pid                     # the P&ID is DEXPI YAML: P&ID fields are references
equipment:
  - id: eq_p101
    TagName: {ref: "pid#Equipment[P101].tagName"}
    UpperLimitDesignPressure: {ref: "pid#Equipment[P101].Chambers[design].UpperLimitDesignPressure"}
```

The document's `provenance` and `status` are the defaults for every quantity in it.

## Equipment list

| Field | Standard | P&ID | Content |
| --- | --- | --- | --- |
| `pid` | pac | | The alias of the DEXPI YAML P&ID, or a list of aliases, one per sheet (see above) |
| `description` | — | | |
| `equipment[*].id` | shared `Id` | | Required, unique; the list's own |
| `TagName` | DEXPI 2.0.1 | yes | The tag, unique; checked against `tagging.yaml` |
| `type` | DEXPI 2.0.1 class | yes | A DEXPI class name (`CentrifugalPump`, `PaC.<Class>`); one the tag's code stands for |
| `EquipmentDescription` | DEXPI 2.0.1 | yes | The service, in words |
| `sheet` | pac | yes | The P&ID sheet the item is on |
| `UpperLimitDesignPressure`, `LowerLimitDesignPressure` | DEXPI 2.0.1 (Chamber) | yes | Pressure, gauge or absolute |
| `UpperLimitDesignTemperature`, `LowerLimitDesignTemperature` | DEXPI 2.0.1 (Chamber) | yes | Temperature |
| `MaterialOfConstructionCode` | DEXPI 2.0.1 (Chamber) | yes | Text |
| `dimensions` | | | Screening dimensions (0.2, below) |
| `note` | — | | |

DEXPI writes design conditions per chamber; the list gives one set per item (the item's main
chamber). An exchanger's second chamber is in the P&ID until a later version lists chambers. A
cryogenic item states its minimum design temperature as `LowerLimitDesignTemperature`.

### Dimensions (0.2)

An item's screening dimensions, for layout, estimates and lifting, the list's own. A datasheet holds
the engineered values; where both give one, they must agree (`pac.value-conflict`, warning). The
names are the datasheet's CFIHOS 2.0 property names where CFIHOS has one.

| Field | Standard | Content |
| --- | --- | --- |
| `provenance`, `status` | | Defaults for the quantities below |
| `source` | | Where the dimensions come from (a sizing rule, a tool) |
| `'outside diameter'`, `height`, `length`, `width` | CFIHOS 2.0 | Lengths; `height`, `length`, `width` are the overall envelope |
| `'dry weight'` | CFIHOS 2.0 | Mass |
| `'lift weight'` | pac | Mass: the heaviest single lift at erection |
| `'head type'` | pac | Text, as the datasheet's heads (`ellipsoidal_2_1`, `torispherical`, ...) |
| `'support type'` | pac | As the datasheet's support type (`legs`, `skirt`, `saddles`, ...) |
| `orientation` | CFIHOS 2.0 | `vertical` or `horizontal` |

Compared with the datasheet through the crosswalk below.

### The crosswalk to the datasheet (0.4)

The equipment list spells the P&ID's attributes with DEXPI 2.0.1's names; the datasheet spells
its properties with CFIHOS 2.0's. Each follows its own standard (ADR 0002), so a concept both hold
has two names. This table is the crosswalk between them (ADR 0004); it is `CROSSWALK` in
`plant_formats.lists`, and the plant validator compares the two values wherever both files write
one (`pac.value-conflict`). A reference on either side is followed first; a datasheet that
refers to another item's value, or to another property of the same kind, is reported.

| Concept | Equipment list (DEXPI 2.0.1) | Datasheet `mechanical` (CFIHOS 2.0) | Agrees when the datasheet's value is |
| --- | --- | --- | --- |
| Design pressure, upper | `UpperLimitDesignPressure` | `design.'upper limit design pressure'` | at or above the list's |
| Design pressure, lower | `LowerLimitDesignPressure` | `design.'lower limit design pressure'` | at or below the list's |
| Design temperature, upper | `UpperLimitDesignTemperature` | `design.'upper limit design temperature'` | at or above the list's |
| Design temperature, lower | `LowerLimitDesignTemperature` | `design.'lower limit design temperature'` | at or below the list's |
| Material of construction | `MaterialOfConstructionCode` | `design.material` | the same text, regardless of case and spacing (info) |
| Outside diameter | `dimensions.'outside diameter'` | `shell.'outside diameter'` | equal |
| Overall length, width, height | `dimensions.length`, `.width`, `.height` | `envelope.length`, `.width`, `.height` | equal |
| Dry weight | `dimensions.'dry weight'` | `weights.'dry weight'` | equal |
| Orientation | `dimensions.orientation` | `orientation` | equal |
| Support type | `dimensions.'support type'` | `support.type` | equal |

A datasheet may hold its own design value, e.g. a vendor's rating (see the datasheet's
`mechanical.design`); a rating that covers the list's design envelope agrees with it. Quantities
are compared in a common unit, a gauge pressure against an absolute one over the standard
atmosphere (101.325 kPa): within 1e-4 of the larger magnitude, a pressure's gauge value
(rounding, not an under-rating: 10 bar{g} agrees with 11.013 bar{a}), a temperature within
0.05 K. -1 bar{g}, full vacuum, agrees with a lower limit of 0 bar{a}. Quantities of different
dimensions are not compared (`pac.ref-type`), and a `TBD` agrees. References are resolved
(whatever the selector's spelling) and followed, also through another datasheet; one that leads
to another item's value is reported on the datasheet, at the reference. The finding is a warning,
an info for the material.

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
| `from`, `to` | pac (DEXPI connectivity) | yes | An equipment, line or special item id; a boundary (`battery_limit`, `atmosphere`, `drain`, `road_tanker`, `utility_header`); or a described boundary `{boundary: utility_header, description: CW supply}` (0.2); ids, never tags |
| `sheet` | pac | yes | The P&ID sheet the line starts on |
| `UpperLimitDesignPressure`, `UpperLimitDesignTemperature`, `LowerLimitDesignTemperature` | DEXPI 2.0.1 | yes | Often a reference to the pipe class or an item |
| `service`, `note` | — | | What the line carries, in words |
| `segments` | DEXPI 2.0.1 `PipingNetworkSegment` | | Segments that differ from the line (0.2): `SegmentNumber` and `NominalDiameterRepresentation` (P&ID fields), `note` |

## Instrument list

| Field | Standard | P&ID | Content |
| --- | --- | --- | --- |
| `pid`, `description` | as above, but one alias only (0.1) | | |
| `instruments[*].id` | shared `Id` | | Required, unique |
| `tag` | ISA-5.1; DEXPI 2.0.1 `ProcessInstrumentationFunctionCategory` + `ProcessInstrumentationFunctions` + `ProcessInstrumentationFunctionNumber` | yes | Unique; checked against `tagging.yaml` |
| `sheet` | pac | yes | |
| `SensingLocation` | DEXPI 2.0.1 `ProcessSignalGeneratingFunction` | yes | The equipment or line id it measures on |
| `'set point'`, `'set point high'`, `'set point low'` | CFIHOS 2.0 property names | | Quantities (any dimension) or references |
| `'signal type'` | CFIHOS 2.0 property name | | Text |
| `service`, `note` | — | | |

## Special item list (`pac/special-item-list/0.1`)

The piping special items a line carries that are no equipment: relief valves, silencers, strainers.
A line may start or end at one.

| Field | Standard | P&ID | Content |
| --- | --- | --- | --- |
| `pid`, `description` | as above | | |
| `special_items[*].id` | shared `Id` | | Required, unique |
| `TagName` | DEXPI 2.0.1 | yes | Unique (not yet checked against `tagging.yaml`, which has no kind for special items) |
| `type` | DEXPI 2.0.1 class | yes | e.g. `SpringLoadedGlobeSafetyValve`, `Silencer` |
| `line` | pac (DEXPI connectivity) | yes | The id of the line it sits in; a line that ends at the item is that line (`pac.value-conflict`, warning) |
| `sheet` | pac | yes | |
| `'set pressure'` | CFIHOS 2.0 property name | | A pressure, or a reference |
| `note` | — | | |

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
| `pac.id-unresolved` | error | A line end, a special item's `line`, `SensingLocation`, `PipingClassCode`, `InsulationType`, a datasheet's `equipment` or a level's `instrument` names nothing the plant's lists or pipe classes declare; a `pid` alias that is not a YAML document of the plant |
| `pac.value-conflict` | warning (info for the material) | An item and its datasheet disagree on one concept of the crosswalk, or the datasheet refers to another item's value; a line ends at a special item that sits on another line |
| `pac.ref-type` | error | A `{ref}` in a field with a dimension does not lead (through references to references) to a quantity of that dimension |

Conventional aliases (the overlays' `of:`): `equipment_list`, `line_list`, `instrument_list`,
`special_item_list`, `pipe_classes`, `pid`.

Examples: [`examples/asu-1/equipment-list.yaml`](../examples/asu-1/equipment-list.yaml),
[`line-list.yaml`](../examples/asu-1/line-list.yaml),
[`instrument-list.yaml`](../examples/asu-1/instrument-list.yaml),
[`special-item-list.yaml`](../examples/asu-1/special-item-list.yaml).
