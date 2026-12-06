# Hazard study: `pac/hazop/0.3` (draft)

Licence: CC BY 4.0.

One linked scenario model per study. The joint plan's decision for safety: a study is stored
once, as linked records, and its **HAZOP worksheet, LOPA table and bow-ties are generated from
it**, never kept as separate files. The worksheet is the row form commercial PHA tools exchange
(node, deviation, cause, consequence, safeguard, recommendation), so a study can be exported to
them (and read back) as CSV.

0.3 continues Plant as Code's `hazop` 0.2 (nodes, deviations) and absorbs its `lopa` 0.2
(tolerable frequencies, scenarios with their initiating event, conditional modifiers, protection
layers and SIF, SIFs with their SIL). A plant has one `hazop` document per study; there is no
separate `lopa` document any more.

```text
node ─< deviation ─< scenario (cause, consequence, ratings, LOPA) >─ safeguard ── sif ── cause_effect#functions[...]
                          └─< recommendation
```

The document's `provenance` and `status` are the defaults for every quantity in it.

| Section | Standard (concepts, names only) | Content |
| --- | --- | --- |
| `title`, `scope` | — | What the study covers, and what it does not |
| `risk_matrix` | IEC 61882 leaves the criteria to the organisation | The owner's matrix: `categories [{id, title}]`; `severity` and `likelihood` levels `{code, title, description?, descriptions {category: text}?, frequency {min?, max?}?}` (least first); `bands [{code, title, description?, requires_action}]` (lowest risk first); `cells` severity → likelihood → band, for every pair. PaC 0.2's `severity` section |
| `tolerable_frequency` | CCPS LOPA | category → severity code → frequency (e.g. `{value: 1.0e-5, unit: /a}`) |
| `modes` | — | Operating modes `{id, title, description?}` |
| `nodes` | IEC 61882 node, design intent | `{id, title, design_intent, equipment [tags], lines [tags], modes [ids], status?, notes?}` |
| `deviations` | IEC 61882 guide word, parameter | `{id, node, guide_word, parameter, description?, not_credible?, status?, notes?}`; `guide_word` is one of `no`, `more`, `less`, `as-well-as`, `part-of`, `reverse`, `other-than`, `early`, `late`, `before`, `after` |
| `scenarios` | IEC 61882 cause, consequence; CCPS LOPA; IEC 61511-3 | `{id, deviation, cause, consequence, plant [tags], modes, safeguards [ids], recommendations [ids], risk {initial [rating], residual [rating]}}`; a rating is `{category, severity, likelihood, basis?}`. LOPA fields: `category`, `severity`, `initiating_event {frequency, cause?}`, `conditional_modifiers {name: fraction}`, `independent_protection_layers [{safeguard, pfd, basis?}]`, `sif` (the SIF this scenario sizes), `target_frequency?` |
| `safeguards` | IEC 61882 safeguard | `{id, title, kind, plant [tags], sif?, barrier?}`; `kind` is `control`, `alarm`, `interlock`, `sif`, `relief`, `check_valve`, `mechanical`, `procedure` or `other`; `barrier` (bow-tie side) is `prevention` or `mitigation` (default) |
| `sifs` | IEC 61511 SIF, SIL | `{id, title, number?, function (ref to the cause and effect), sil 1..4, demand_mode?, pfd_avg?}` |
| `recommendations` | IEC 61882 recommendation | `{id, text, owner?, state, response?}`; `state` is `proposed`, `open`, `closed` or `rejected` |
| `obsolete` | — | PaC 0.2's deviations no longer given; accepted as written |

**Derived, never written:** a rating's `band` (the matrix's cell) and a scenario's `result` (the
LOPA's mitigated frequency, gap and required SIL). Writing either is an error.

Plant objects are named by **tag**, as the P&IDs print them (`K-3101`, `PSV-3119`, `AIR-3002`);
the plant's tag convention checks them across files.

## Rules

In the document: ids are unique in each list; every link names an entry of its list (a
deviation's node, a scenario's deviation, safeguards, recommendations, modes and sif, a
safeguard's sif, a protection layer's safeguard); a safeguard of kind `sif` names its SIF and
only it does; a rating's and a LOPA scenario's category, severity and likelihood are codes of the
matrix, and the cells cover every severity and likelihood; a conditional modifier and a PFD are
probabilities in (0, 1]; a scenario with modifiers, protection layers or a sif has an initiating
event, and one with an initiating event has a target (`target_frequency`, or `category` and
`severity` with a `tolerable_frequency`); a protection layer that is a SIF credits no lower PFD
than its SIL allows (SIL 1: 0.01, SIL 2: 0.001, SIL 3: 1e-4, SIL 4: 1e-5).

Across documents (`PLANT_CHECKS`, see [the safety checks](#checks-across-the-plant)): a SIF's
`function` resolves to a cause and effect function of class `sif`, and the tags of the safeguards
that stand for it are that function's initiators and final elements.

## Views

The views are functions of `plant_formats.hazop`; their results are never stored.

| View | Function | What it gives |
| --- | --- | --- |
| HAZOP worksheet | `worksheet_rows`, `worksheet_csv` | One row per scenario in node and deviation order, and one per deviation without scenario (with its `not_credible`). Columns: `node`, `deviation`, `cause`, `consequence`, `safeguards`, `recommendations`, `risk_initial`, `risk_residual`, `node_id`, `deviation_id`, `scenario_id`; CSV after RFC 4180, list cells joined by line breaks |
| LOPA | `lopa_table`, `lopa_result`, `mitigated_frequency` | Per scenario with an initiating event: mitigated frequency = initiating frequency × every conditional modifier × every IPL's PFD; target; ratio (at most 1 meets the target); for the scenario's `sif`, the required risk reduction (its frequency without that SIF's layers over the target) and the SIL band it falls in (`none`, `a` below 10, `1`..`4`, `b` beyond SIL 4); the SIL allocated |
| Bow-tie | `bowtie`, `bowties` | Per deviation: the node is the hazard and the deviation the top event; the scenarios' causes are the threats with the `prevention` barriers, their consequences the outcomes with the `mitigation` barriers; a barrier credited as an IPL carries its PFD |
| Risk band | `rating_band`, `RiskMatrix.band` | A rating's band from the matrix |

## Checks across the plant

The safety formats (`hazop`, `cause-effect`, `relief-cases`, `hazardous-areas`) share one
cross-document check (`plant_formats.safety.safety_findings`):

| Rule | Level | When |
| --- | --- | --- |
| `pac.tag-invalid` | error | A tag in a safety document follows none of the plant's tag patterns (equipment, instrument, line number) |
| `pac.tag-unknown` | error | The plant has shared lists (`pac/` documents whose items carry a `tag`) holding tags of a kind, and a safety document names a tag of that kind that is in none of them |
| `pac.sif-mismatch` | error | A SIF's C&E function is not of class `sif`, or a tag of a safeguard standing for the SIF is not that function's initiator or final element |
| `pac.component-unknown` | error | A hazardous-area substance names a component that is not in the plant's component list |

Example: [`examples/asu-1/hazop.yaml`](../examples/asu-1/hazop.yaml), part of ASU-1's study H-03
with the screening LOPA of its three SIL 2 functions.
