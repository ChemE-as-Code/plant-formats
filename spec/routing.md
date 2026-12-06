# Routing: `pac/routing/0.2` (draft)

Licence: CC BY 4.0.

Pipe-routing rules and intent: the router's settings, the rack tiers each service runs on, where
lines leave the plot, how far vents rise, and per line a pinned route or why it has none. 0.2 is
the first shared version of Plant as Code's routing (0.1 there, `formats/routing.overlay.yaml`,
CC BY 4.0).

0.2 writes every length as a quantity and so drops the unit from PaC 0.1's key names:

| PaC 0.1 | 0.2 |
| --- | --- |
| `grid_mm`, `bend_penalty_mm`, `drop_radius_mm`, `floor_clearance_mm`, `vent_length_mm`, `stub_min_mm`, `stub_max_mm`, `stub_step_mm`, `inflate_mm` | `grid`, `bend_penalty`, `drop_radius`, `floor_clearance`, `vent_length`, `stub_min`, `stub_max`, `stub_step`, `inflate` (lengths) |
| `search_seconds` | `search_time` (a time) |
| `supports.near_elbow_mm`, `near_item_kg`, `near_item_mm`, `near_nozzle_mm`, `riser_guide_m` | `near_elbow`, `near_item_mass`, `near_item`, `near_nozzle`, `riser_guide` |
| `areas[*].box`, `tie_ins[*].position`, `walkways[*].polygon` (site mm) | vector quantities ([layout-concept.md](layout-concept.md)) |

| Section | Standard | Content |
| --- | --- | --- |
| router settings | pac | `grid`, `bend_penalty`, `walkway_penalty` (a factor), `drop_radius`, `floor_clearance`, `vent_length`, `stub_min`, `stub_max`, `stub_step`, `inflate`, `iterations`, `search_time`, `face_lines` |
| `areas` | pac | `{id, name, box [x0, y0, x1, y1]}` |
| `planes` | pac | `{id, z_min, z_max}` |
| `walkways` | pac | `{id, polygon, z}` |
| `tie_ins` | PaC (keyed by the P&ID's off-page connector id) | `{id, lines, position, direction [x, y, z], rack, rack_end}`: battery limits, tanker couplings, drain hubs |
| `terminals_from` | pac | A package's repository whose contract's terminals are the tie-ins |
| `supports` | pac | `near_elbow`, `near_item_mass`, `near_item`, `near_nozzle`, `riser_guide`, `reach` (lengths by kind), `steel`, `stress` (accepted as written) |
| `corridors` | PaC (a rack's tiers by the layout's rack id) | `{id, rack, levels, services}`: which fluids or line prefixes run on which tier |
| `corridor_links`, `corridor_settings`, `design_rules` | pac | Accepted as written |
| `scopes` | pac | `{lines (line-number prefixes), reviews [routing, supports]}` |
| `local_racks` | pac (PaC level-plan 0.2) | `{id, kind (local_rack, sleepers), dir (x, y), across, from, to, width, tiers}` |
| `vents` (new) | pac | `{lines, rise, max_rise, radius}`: how far a vent or relief outlet rises, e.g. until its zone clears the walkways |
| `lines` (new) | DEXPI 2.0.1 LineNumber, PipingNetworkSegment | `{line, segment, route, rack, tier, via, skip}`: a pinned route (a polyline), a rack and tier, or why the line has no route |
| `keep_out` | pac | Derived from the 3D model; never written in a source file |

Rules: ids are unique in `areas`, `planes`, `walkways` and `tie_ins`; a plane's `z_min` is below
its `z_max`; a route has at least two points (`pac.value-invalid`). Across the plant, a rack a
corridor, tie-in or line names is a rack of the layout concept (`pac.id-unresolved`).

Example: [`examples/asu-1/routing.yaml`](../examples/asu-1/routing.yaml).
