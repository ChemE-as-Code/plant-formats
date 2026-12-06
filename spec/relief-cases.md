# Relief cases: `pac/relief-cases/0.2` (draft)

Licence: CC BY 4.0.

A plant's relief cases, per relief device: what it protects, the relieving scenarios it was
checked against, the governing one and its required relieving rate, and the sizing results. 0.2
continues Plant as Code's `relief-cases` 0.1; it gives every device and scenario an `id`, names a
scenario's `kind`, writes `set` as a pressure and adds `mawp`. Devices and protected items are
tags.

| Section | Standard (concepts) | Content |
| --- | --- | --- |
| `devices` | API 520-1 sizing, API 521 relieving scenarios, API 526 orifice letters | `{id, device (tag), protects [tags], type?, phase?, set?, mawp?, relieving_scenarios [scenario], governing_scenario?, required_relieving_rate?, accumulation?, back_pressure?, required_effective_area?, orifice?, profile [{at, dp}], discharge?, status?, notes?}` |
| — a scenario | API 521 | `{id, kind, description?, required_relieving_rate?, relieving_pressure?, relieving_temperature?, credible, side?, notes?}`; `kind` is `blocked_outlet`, `fire`, `control_valve_failure`, `check_valve_failure`, `inadvertent_valve_opening`, `cooling_failure`, `reflux_failure`, `power_failure`, `instrument_air_failure`, `utility_failure`, `abnormal_heat_input`, `heat_exchanger_tube_rupture`, `thermal_expansion`, `chemical_reaction`, `gas_blowby`, `heat_leak`, `vacuum` or `other` |
| `thermal_relief` | — | `{id, device?, protects, relieving_scenario, discharge?, notes?}` |
| `emergency_vents` | — | `{id, device?, protects, side?, required_relieving_rate?, notes?}` |
| `vents` | API 2000 / ISO 28300 (low-pressure tanks' breathing) | `{id, device?, protects, relieving_scenarios (each with side pressure or vacuum), notes?}` |
| `header` | — | `{line?, required_relieving_rate?}` |
| `stack` | — | `{height?, diameter?}` |

Units: rates are mass flows; `set`, `mawp`, `back_pressure`, `relieving_pressure` pressures (gauge
or absolute); `profile[*].dp` a pressure difference; `accumulation` a fraction (`%`);
`required_effective_area` an area. `mawp` is a value or a reference, usually to the protected
item's design pressure (`{ref: "equipment#equipment[eq_t4101].design_pressure"}`). `type` is
`conventional`, `balanced_bellows`, `pilot`, `rupture_disc`, `open_vent` or `breather`; `phase`
`vapour`, `liquid` or `two-phase`; `orifice` an API 526 letter (D to T).

Rules: ids are unique across devices, thermal reliefs, emergency vents and vents, and a device tag
appears once; a device's scenario ids are unique, its `governing_scenario` is one of them and
credible, and its `required_relieving_rate`, where both are given, is the governing scenario's; a
vent's scenarios say their side. Rates not sized yet are `TBD` while the document is a draft.

Example: [`examples/asu-1/relief-cases.yaml`](../examples/asu-1/relief-cases.yaml).
