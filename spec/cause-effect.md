# Cause and effect: `pac/cause-effect/0.4` (draft)

Licence: CC BY 4.0.

A plant's trips and interlocks as a cause and effect matrix: causes are the rows (initiators and
trip points), effects the columns (final elements and actions), and functions join them. 0.4
continues Plant as Code's `cause-effect` 0.3 and reads 0.3 files.

Causes, effects and functions are mappings keyed by their **C&E numbers** as the drawings print
them (`C-3108`, `E-XV3117`, `I-11`), as in PaC.

| Section | Standard (concepts) | Content |
| --- | --- | --- |
| `causes` | IEC 62881 rows; IEC 61511 trip point, voting, action on a detected fault | `{title, initiators [initiator], voting?, on_detected_fault?, delay?, logic?, notes?}`; an initiator is `{function?, tag?, condition?, trip_point?, healthy?}` with the P&ID model's function id or the instrument tag (or both); `trip_point` and `healthy` hold one of `above`, `at_or_above`, `below`, `at_or_below` (a quantity), `healthy` may be words; `voting` is MooN (`2oo3`), `on_detected_fault` `trip`, `alarm` or MooN; `delay` a time |
| `effects` | IEC 62881 columns; IEC 61511 final elements | `{final_elements [tags], action, dcs_operated?, notes?}`; `action` is e.g. `close`, `open`, `hold` (valve), `trip`, `stop`, `start` (equipment), or a package's command |
| `functions` | IEC 61511 SIF, BPCS protection layer | `{title, class, causes [keys], effects {key: {delayed?}}, logic?, reset {mode, from?}?, bypass {kind, max_duration?, description?}?, response_time?, proof_test_interval?, demand_mode?, sheet?, notes?}`; `class` is `sif`, `bpcs_protection_layer`, `equipment` or `process`; `reset.mode` `manual` or `auto`, `reset.from` `field`, `control_room` or `both`; `bypass.kind` `none`, `maintenance_bypass` or `startup_override`; `demand_mode` `low`, `high` or `continuous` |

**Derived, never written:** a function's `sil`, which is the hazard study's
(`pac/hazop` `sifs[*].sil`).

New in 0.4: an initiator's `tag` and `condition` (0.3 named the P&ID function only), `notes`,
`sheet`.

Rules: a function's causes and effects are keys of the document; a limit has exactly one
comparison; voting is MooN with M ≤ N; times are times. Across documents, the hazard study's SIFs
point at functions of class `sif` whose initiators and final elements are the tags of the
safeguards standing for them (`pac.sif-mismatch`, [spec/hazop.md](hazop.md#checks-across-the-plant)),
and every tag follows the plant's convention (`pac.tag-invalid`).

Example: [`examples/asu-1/cause-effect.yaml`](../examples/asu-1/cause-effect.yaml).
