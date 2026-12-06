# Reviews: `pac/bcf-review/0.2` and `pac/review-actions/0.2` (draft)

Licence: CC BY 4.0.

## Review: `pac/bcf-review/0.2`

A review record is a set of BCF 3.0 topics (buildingSMART's BIM Collaboration Format): one topic
per finding. The review's header is every topic's default (its stage, author and date). The topics'
own fields keep BCF's names; Plant as Code's additions are lower case. 0.2 continues Plant as Code's
`pac/bcf-review/0.1` and reads 0.1 files; it adds `scope`, `reviewer_kind`, `approved_by` and
`Extensions`, and makes `ServerAssignedId` required (the topic's identity: actions, deviations and
later reviews refer to it).

```yaml
schema: pac/bcf-review/0.2
Stage: basic
CreationAuthor: Claude (independent review agent)
CreationDate: 2026-10-24
kind: delta
follows: 2026-10-24-layout-review13
basis: e1ff49f50439bce98be62ef42aa05b1e1ebdbf51
Extensions: {Priorities: [critical, high, medium, low]}
Topics:
  - ServerAssignedId: 2026-10-24-layout-review14#2
    TopicType: Issue
    TopicStatus: Open
    Priority: low
    Title: Front-end budget S3 -> S4 short, D-080 (1) unanswered, K-1101 on hold
    Labels: [wp_front_end_budget]
    Viewpoints:
      - Components: {Selection: [{AuthoringToolId: K-1101}]}
```

| Field | Standard | Content |
| --- | --- | --- |
| `Stage`, `CreationAuthor` | BCF 3.0 | Required: the gate the review is for, and the reviewer |
| `CreationDate` | BCF 3.0 | The review's date |
| `kind` | pac | `full`, `delta` (needs `follows`, the review it follows) or `deviations` |
| `aspect`, `piping_scope`, `basis`, `summary`, `sealed {sha256, date}` | pac | What was reviewed (`basis`: the commit) and the verdict; `piping_scope` an id of `routing#scopes[*]` |
| `scope`, `reviewer_kind`, `approved_by` | pac (ChemE-as-Code's review front matter) | The files reviewed; `human`, `agent` (independent) or `self`; who approved a self review |
| `Extensions` | BCF 3.0 extensions.xml | `TopicTypes`, `TopicStatuses`, `Priorities`, `Users`, `Stages`: a list given here is what the topics may use |
| `Topics[*].ServerAssignedId` | BCF 3.0 | Required: the finding's id, unique across the plant (`<review>#<n>`) |
| `Topics[*].Guid` | BCF 3.0 | Derived, never written: a UUID 5 of the review's name and `ServerAssignedId` (`review.topic_guid`) |
| `Topics[*].TopicType`, `.TopicStatus` | BCF 3.0 | Without `Extensions`: `Issue` or `Deviation`; `Open`, `Accepted`, `Accepted simplified`, `Deferred`, `Rejected` or `Closed` |
| `Topics[*].Title` | BCF 3.0 | Required |
| `Topics[*].Priority`, `.AssignedTo`, `.Stage`, `.DueDate`, `.Description` | BCF 3.0 | Checked against `Extensions` when it lists them |
| `Topics[*].CreationDate`, `.CreationAuthor`, `.ModifiedDate`, `.ModifiedAuthor` | BCF 3.0 | Default: the review's |
| `Topics[*].Labels` | BCF 3.0 | The work packages that resolve it: ids of `review_actions#work_packages[*]` |
| `Topics[*].DocumentReferences` | BCF 3.0 | `{Url or DocumentGuid, Description?}` |
| `Topics[*].RelatedTopics`, `.ReferenceLinks` | BCF 3.0 | `ServerAssignedId`s of related topics; links |
| `Topics[*].Viewpoints` | BCF 3.0 (markup ViewPoint, with the visualization's Components inline) | `{Guid?, Viewpoint?, Snapshot?, Index?, Components: {Selection: [{IfcGuid?, OriginatingSystem?, AuthoringToolId?}]}}`. `AuthoringToolId` is the plant object's id or tag: the way a topic names what it is about |
| `Topics[*].Comments` | BCF 3.0 Comment | `{Author, Comment, Date?}` and Plant as Code's disposition: `disposition` (`accept`, `accept-simplified`, `defer`, `reject`), `action`, `duplicates`, `closed_by`, `work_package` (`none` or `later:<phase>`), `phase`, `approved_by` |
| `Topics[*].evidence`, `.recommendation` | pac | |
| `Topics[*].deviation` | pac | On a deviation review: `{rule, target?, verdict: accept | reject}`, the finding the topic grades (see [deviations](deviations.md)) |

A review converts to a BCF 3.0 file and back: each topic a `markup.bcf` with its derived Guid, each
viewpoint a `.bcfv` with its selection; the review's header and `Extensions` go to the project's
`extensions.xml`.

## Review actions: `pac/review-actions/0.2`

What answers a review: the topics' actions grouped into work packages, in order. 0.2 continues
Plant as Code's `pac/review-actions/0.1` (and reads it); it adds a package `id` (the topics'
`Labels` name it), and an action tracker's `status`, `gate` and `closed_by` (ChemE-as-Code's action
items).

| Field | Content |
| --- | --- |
| `date`, `lead` | When, and the author of the disposition comments |
| `work_packages[*]` | `{id, order?, title, change?, depends_on: [ids], size?: S | M | L, closes: [ServerAssignedIds], also_touches: [..], status?, gate?, closed_by?}`; `status` `open`, `in-progress`, `for-verification` or `closed`; `gate` the stage gate it must be closed before |
| `not_in_a_package` | Topics no package closes, by `none` or `later:<phase>` |
| `deferred_to_later_phases[*]` | `{phase?, items}` |

## Rules

| Rule | Level | When |
| --- | --- | --- |
| `pac.value-invalid` | error | A review: `ServerAssignedId` twice; a `delta` without `follows`; a type, status, priority, user or stage not in `Extensions` (or, without them, a type or status not in the defaults); a selection component with neither `AuthoringToolId` nor `IfcGuid`; a document reference with both or neither of `Url` and `DocumentGuid`; a written `Guid`. Actions: ids or orders twice; `depends_on` naming no package, itself, or in a cycle; a topic closed by two packages, or closed and also in `not_in_a_package`; a `not_in_a_package` key other than `none` or `later:<phase>`; a `closed` package without `closed_by` |
| `pac.id-unresolved` | error | Across the plant: a topic's `Labels`, a package's `depends_on`, or a `piping_scope` that names no entry of its target document (checked when the plant declares it) |
| `pac.object-unresolved` | warning | Across the plant: a topic selects an object by an id (`AuthoringToolId` in id form) that is no `id` or `ID` in the plant's YAML documents. Tags are not checked here: the object may be in a DEXPI or IFC file |
| `pac.topic-unresolved` | error | Across the plant: a package closes a topic no review of the plant has (checked when the plant declares a review) |

Examples: [`examples/asu-1/review-layout14.yaml`](../examples/asu-1/review-layout14.yaml),
[`examples/asu-1/review-actions.yaml`](../examples/asu-1/review-actions.yaml).
