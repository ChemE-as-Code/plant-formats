# Hazardous areas: `pac/hazardous-areas/0.3` (draft)

Licence: CC BY 4.0.

A plant's area classification after IEC 60079-10-1 (gas and vapour: sources of release, grade of
release, ventilation, zones 0, 1, 2 and their extent) and IEC 60079-10-2 (dust: zones 20, 21,
22). The same structure records areas that are hazardous without being explosive (an oxidant's
enriched or an asphyxiant's deficient atmosphere, a toxic release): sources and extents without
a zone. 0.2 continued Plant as Code's `hazardous-areas` 0.1; 0.3 spells a position as a vector
quantity, and reads 0.2 files.

| Section | Standard (concepts) | Content |
| --- | --- | --- |
| `classification_basis` | IEC 60079-10-1 / -10-2, NEC 505/506, ATEX 1999/92/EC | `{method, standards [text], notes?}` |
| `substances` | IEC 60079-10-1 substance | `{id, component, kind?, temperature_class?, vapour_density?, layer?, note?}`; `component` is the component list's id; `kind` (where it is not the component's) is `flammable_gas`, `flammable_liquid`, `combustible_dust`, `oxidant`, `asphyxiant` or `toxic`. Derived from the component, never written: `name`, `gas_group`, `auto_ignition_temperature`, `flash_point`, `lower_explosion_limit`, `dust_group` |
| `sources_of_release` | IEC 60079-10-1 source, grade of release, ventilation | `{id, substance, grade_of_release, item?, nozzle?, point?, room?, type?, ventilation {type, degree?, availability?}?, zone?, extent [extent], status?, note?}`; `grade_of_release` is `continuous`, `primary` or `secondary`; `item` an equipment or line tag; `zone` 0, 1, 2, 20, 21 or 22 |
| — an extent | IEC 60079-10-1 extent | `{shape, radius?, height?, above?, below?, to_floor?, distance?, centre?, min?, max?, basis?}`; `shape` `sphere` and `hemisphere` (radius), `cylinder` (radius, and height or above / below / to_floor), `box` (min, max), `margin` (distance), `inside` or `room`. Lengths are quantities; `centre`, `min`, `max` (and a source's `point`) are positions: vector quantities `{value: [x, y, z], unit}` in the plant frame; `centre` defaults to the source |
| `zones` | IEC 60079-10-1 zones | `{id, zone, substance, bund?, box?, sources [ids], note?}`; `bund` a reference to the layout's bund |
| `rooms` | — | `{id, room, zone?, substance?, pressurised?, electrical?, note?}` |
| `ex` | IEC 60079-0 marking | `{id, item?, designation?, ex}` for what has no datasheet |
| `ex_by_kind` | IEC 60079-0 marking | field device kind → marking |

Renamed from 0.1 (no unit in a key name): `layer_mm` → `layer` (a length); the derived
`auto_ignition_c`, `flash_point_c`, `lel_vol_pct` → `auto_ignition_temperature`, `flash_point`,
`lower_explosion_limit`. Extents and positions are quantities, not site millimetres.

Changed in 0.3 (ADR 0004): a position is a vector quantity, `{value: [190, 114, 8], unit: m}`, as
in the layout, where 0.2 wrote `{x: 190, y: 114, z: 8, unit: m}`. A 0.2 file is read as it was,
in its own spelling, without a finding, and written back in it. In a 0.3 file the old spelling is
read with a `pac.value-legacy` warning naming the new one, and every point takes its provenance
from the document or states its own, whatever its spelling. A point in 0.3's spelling in a 0.2
file is read with a `pac.schema-version` warning: a 0.2 reader refuses it, and so does the
published 0.2 schema.

Rules: ids are unique in each list; a source's and a zone's substance, and a zone's sources, are
entries of the document; zones 0, 1, 2 are for flammable gases and liquids, 20, 21, 22 for
combustible dust; a flammable or dust source gives its zone, an oxidant, asphyxiant or toxic one
none; a source names its item, point or room; an extent has the fields its shape needs and no
others. Across documents: the substance's component is in the component list
(`pac.component-unknown`) and every tag follows the plant's convention (`pac.tag-invalid`, see
[spec/hazop.md](hazop.md#checks-across-the-plant)).

Example: [`examples/asu-1/hazardous-areas.yaml`](../examples/asu-1/hazardous-areas.yaml), an air
separation unit: no Ex zone, oxygen-enriched and oxygen-deficient sources.
