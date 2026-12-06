# Issues and holds: `pac/issues/0.1` and `pac/holds/0.1` (draft)

Licence: CC BY 4.0.

Plant as Code keeps a plant's document issues in `project-issues` (1.1) and its open values in
`project-holds` (1.0). Both move into the shared `pac/` space under the same field names. They
start at 0.1, as every shared format stays 0.x until both projects have migrated (ADR 0001); a
`project-issues/1.1` or `project-holds/1.0` file migrates by changing its `schema:` line.

## Holds: `pac/holds/0.1`

An engineering hold is a value or decision the design does not have yet (vendor data, a client's
decision, another discipline's answer), with what the design assumes meanwhile. It is an open item
that blocks a stage: the gate it names, and any approval issue that does not accept it.
ChemE-as-Code adds the id, what is assumed, the gate and the lifting of the hold.

```yaml
schema: pac/holds/0.1
holds:
  - id: hold_k1101_outlet_pressure
    target: equipment/datasheets/K-1101.yaml outlet_pressure
    reason: the simulation owner's answer to D-080 (1)
    assumed: K-1101 outlet 5.98 bara (D-079)
    since: 2026-10-24
    proposed_by: DESIGN.md D-088 (1)
    status: lifted
    lifted: 2026-10-24
    lifted_by: 98218e4 (DESIGN.md D-089, D-090)
```

| Field | Standard | Content |
| --- | --- | --- |
| `id` | pac (added) | Optional; issues may accept a hold by it |
| `target` | pac | Required: the value on hold, as `<file> <path>`, or a `{ref}` to it |
| `reason` | pac | Required: what is awaited |
| `since`, `proposed_by` | pac | Required: when it was raised (a date) and by whom |
| `assumed` | pac (added) | What the design assumes until the answer comes |
| `gate` | pac (added) | The stage gate it must be lifted before |
| `source` | pac (added) | Where it was raised: a review topic, a decision |
| `status` | pac (added) | `open` (the default) or `lifted` |
| `lifted`, `lifted_by` | pac (added) | When, and the decision or commit that lifts it; both required once lifted, neither while open |

## Issues: `pac/issues/0.1`

The plant's issue register, oldest issue first: each a release of documents under a revision and a
document status in the CFIHOS style.

| Field | Content |
| --- | --- |
| `issues[*].revision` | Required, unique: `A`, `B`, `0`, ... |
| `issues[*].date` | Required; not before the issue above |
| `issues[*].status` | Required: `IFR` (issued for review), `IFA` (for approval), `AFD` (approved for design), `AFC` (approved for construction), `ASB` (as built) |
| `issues[*].description`, `.documents` | What is issued: document aliases or plant-relative paths |
| `issues[*].approved_by` | Required for `AFD`, `AFC` and `ASB` |
| `issues[*].holds_accepted[*]` | `{value, accepted_by, date, proposed_by?}`: a hold the issue goes out with, still open; `value` is the hold's `id` or its `target` as written |

## Rules

| Rule | Level | When |
| --- | --- | --- |
| `pac.value-invalid` | error | Holds: ids twice; a lifted hold without `lifted` and `lifted_by`, or lifted before it was raised; an open hold with either. Issues: revisions twice; an issue dated before the one above; an approval issue without `approved_by` |
| `pac.hold-open` | error | Across the plant: an `AFD`, `AFC` or `ASB` issue goes out while a hold of the plant's holds documents is open (raised on or before the issue's date, not lifted by then) and the issue does not accept it |

Example: [`examples/asu-1/holds.yaml`](../examples/asu-1/holds.yaml) (the ASU-1 library has no
issue register yet; see the conformance files).
