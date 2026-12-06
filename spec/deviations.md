# Deviations: `pac/deviations/0.4` (draft)

Licence: CC BY 4.0.

A deviation is an accepted finding with a reason (ADR 0001; [core types](core-types.md),
Findings). An entry names one or more findings of a validator (plant-formats or a tool's rule
package) and says why they are accepted and by whom. Once `accepted`, its findings are reported as
`info` with the reason, so they no longer fail a gate or `--strict`; `proposed` and `rejected`
entries are a record only. `deferred` lists known defects put off: they stay findings.

0.4 continues Plant as Code's `deviations` (0.1 to 0.3) and reads 0.3 files; it adds `id`, `file`,
`key` and `date`.

```yaml
schema: pac/deviations/0.4
deviations:
  - id: dev_p04_gox4004_lox3001
    rule: cheme.line-crossing
    file: pid/P-04.xml
    target: Line_GOX4004_S4_P2+Line_LOX3001_S1_P1
    reason: the off-page connector is kept on the sheet edge, which costs this crossing
    status: accepted
    accepted_by: plant owner
    date: 2026-11-05
deferred:
  - {rule: cheme.process-sim-deviation, target: "S1[01]", covers: 4, reason: the simulation owner's streams, until: the next simulation update}
```

## How an entry names its findings

A finding (`file:line: level rule [ids]: message`) is named by:

| Field | Content |
| --- | --- |
| `rule` | Required: the finding's rule id (`pac.unit-legacy`, `cheme.line-crossing`); `*` and `?` match any characters |
| `target` | An id or tag among the finding's `[ids]`, or its data path (`climate.p`, `equipment.3.design_pressure`); `*` and `?` match |
| `file` | The finding's file, relative to the plant directory (added in 0.4) |
| `key` | The finding's stable key, which hashes rule, file (relative to the plant) and data path (added in 0.4) |
| `covers` | How many findings the entry accepts; a different number is reported |
| `aspect` | Free: the aspect the rule belongs to |

An entry names `target` or `key` (a rule alone would accept every finding of it, plant-wide). A
finding matches an entry when every field the entry gives matches. Findings that mean a file could
not be read as its format (`pac.yaml-syntax`, `pac.schema-missing`, `pac.schema-unknown`,
`pac.field-unknown`, `pac.field-missing`, `pac.value-invalid`) cannot be accepted.

## Fields

| Field | Content |
| --- | --- |
| `deviations[*].id` | Optional (added in 0.4), unique |
| `deviations[*].reason` | Required |
| `deviations[*].status` | Required: `proposed`, `accepted` or `rejected` |
| `deviations[*].reason_kind` | `not_applicable`, `other_means` or `deferred` |
| `deviations[*].accepted_by` | Required once `accepted` |
| `deviations[*].date` | When it was accepted (added in 0.4) |
| `deviations[*].review` | `<gate>/<ServerAssignedId>` of the deviation review topic that grades it |
| `deviations[*].approved_by`, `.scope` | |
| `deferred[*]` | `{rule, target?, file?, key?, aspect?, covers?, reason, until?, recorded_by?, review?}` |

## Applying them

`deviations.apply_deviations(findings, deviations, root=<plant directory>)` sorts a validator's
findings: open, accepted (reported as `info` with `accepted by <who>: <reason>` as the hint),
deferred (open, recorded). Validating a plant (`plant-formats validate <plant>`) applies every
`pac/deviations` document the plant declares, so an accepted finding no longer fails `--strict`.

## Rules

| Rule | Level | When |
| --- | --- | --- |
| `pac.value-invalid` | error | An entry named by its rule alone; an accepted entry without `accepted_by`; ids twice; a `key` that is not 12 hex digits |
| `pac.deviation-refused` | error | An accepted entry names a finding that cannot be accepted |
| `pac.deviation-unused` | warning | An accepted entry names no finding. Reported only for the rules the validator ran (plant-formats: `pac.*`); an entry for another tool's rule is that tool's to report |
| `pac.deviation-covers` | warning | An accepted entry accepts more or fewer findings than its `covers` |

Example: [`examples/asu-1/deviations.yaml`](../examples/asu-1/deviations.yaml).
