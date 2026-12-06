# Layout requirements: `pac/layout-requirements/0.3` (draft)

Licence: CC BY 4.0.

What the layout must satisfy: separations, proximities, drops, and what is kept together or apart.
0.3 is the first shared version of Plant as Code's layout requirements (0.1, 0.2 there,
`formats/layout-requirements.overlay.yaml`, CC BY 4.0); its field names are kept. New in 0.3:
every requirement has an `id`; `text`, `source`, `basis` and its own provenance and status.

| Section | Standard | Content |
| --- | --- | --- |
| `requirements` | PaC (requirement entries around a relation; closeness codes after Muther's Systematic Layout Planning) | Entries below |
| `none` | pac | What was considered and needs no requirement, with the reason (text) |

A requirement:

| Field | Meaning |
| --- | --- |
| `id` (required) | Unique in the file |
| `relation` (required) | `apart`, `near`, `same_block`, `above`, `below`, `gravity`, `on_rack`, `closeness`, ...; the shared checks evaluate `apart` and `near` |
| `kind` | What it serves: `safety`, `process`, `maintenance`, `operation`, ... |
| `items` | Layout ids (items, buildings, structures, zones, roads, racks); a distance applies to every pair of them |
| `pairs` | `[[a, b], ...]`: a distance applies to each pair |
| `line`, `from`, `nozzles` | A line (DEXPI LineNumber), the item it starts at, nozzles |
| `areas`, `not_across` | Layout blocks; what a line or item may not cross |
| `min_distance`, `max_distance`, `max_length`, `min_drop` | Lengths |
| `min_share` | A dimensionless share |
| `closeness` | Muther's code `A`, `E`, `I`, `O`, `U` or `X` |
| `text`, `source`, `basis`, `provenance`, `status`, `note` | |

## Rules

In the file (`pac.value-invalid`): ids unique; a pair has two ids; a distance needs items or pairs;
`min_distance` is not above `max_distance`; `apart` needs `min_distance`, `near` needs
`max_distance`.

Across the plant:

| Rule | Level | When |
| --- | --- | --- |
| `pac.id-unresolved` | error | A requirement names an id that is neither in the layout concept nor in the equipment list |
| `pac.layout-requirement-unmet` | error | Two objects of an `apart` requirement are closer than `min_distance`, or of a `near` requirement farther than `max_distance`, measured in plan between their boxes |

Objects without geometry (a zone sized from its sources) are not measured.

Example: [`examples/asu-1/layout-requirements.yaml`](../examples/asu-1/layout-requirements.yaml).
