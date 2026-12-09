# Datasheet: `pac/datasheet/0.3` (draft)

Licence: CC BY 4.0.

One equipment item's datasheet, one file per item (`datasheets/<id>.yaml`). 0.3 is the first shared
version of Plant as Code's datasheet (0.1 and 0.2 there; its overlays `datasheets`,
`datasheets-process` and `datasheets-hazardous-area`) and keeps PaC's three parts: `process`
(what the item does), `mechanical` (how it is built) and `hazardous_area` (its Ex marking).

## CFIHOS property names as keys

Where CFIHOS 2.0 names a property, the datasheet key is the CFIHOS property name, written as CFIHOS
writes it, in quotes in YAML paths: `'normal operating pressure'`, `'dry weight'`,
`'net positive suction head required'`. A CFIHOS handover then needs no mapping. Where CFIHOS has
no name, PaC's own key stays (`levels`, `nozzles`, `support.type`). Every CFIHOS-named quantity has
a dimension, which the validator checks (CFIHOS's `PRESS` is a gauge or absolute pressure here, so
a pressure drop is a `pressure_difference`). A misspelt name is an unknown field, never ignored.

**Licensing of CFIHOS.** CFIHOS is maintained by IOGP as JIP36. Its 2.0 documents and reference
data library are published free of charge for download and use
([jip36-cfihos.org](https://www.jip36-cfihos.org/templates-documents/)), but under "All Rights
Reserved", with no open licence for redistributing the reference data (checked December 2026).
The shared formats therefore use **property names only**, as field keys, and copy no CFIHOS
identifiers (`CFIHOS-40000512`), definitions, units-of-measure codes or picklists; the overlays'
`cfihos` attribute stays empty. The names were checked against the CFIHOS 2.0 core reference data.
Implementers who want the ids look them up in the CFIHOS library themselves.

## Own data, and references

A datasheet holds the item's own data. A value another document owns is a reference to it:

- the **design conditions and material** are the P&ID's (DEXPI chamber attributes). While the P&ID
  is not DEXPI YAML the equipment list holds them, and the datasheet refers to the list
  (`{ref: "equipment_list#equipment[eq_k1101].UpperLimitDesignPressure"}`); once the list refers to
  the P&ID, the dimension check follows the chain. PaC 0.2 merged them in as a derived `design`
  section; 0.3 makes the references explicit;
- an **ambient condition** is the design basis's (`{ref: "design_basis#climate.'upper limit site ambient temperature'"}`);
- the item's **tag** and **DEXPI class** are derived (`tag`, `type`: never written), and so are the
  P&ID's chamber sizes (`mechanical.shell.inside_diameter`, ...) and a nozzle's `dn`.

Operating values from a process model are written with their `source` until the process model is a
shared document, and then referred to.

The document's `provenance` and `status` are the defaults for every quantity; every part and
section may override them.

## Fields

| Section | Standard | Content |
| --- | --- | --- |
| `equipment` | pac (a typed id) | Required. The item's id in the equipment list (the P&ID's, once it is DEXPI YAML) |
| `tag`, `type` | DEXPI 2.0.1 | Derived: never written |
| `description` | — | |
| `process` | CFIHOS 2.0 names; PaC datasheets-process | `description`, `'fluid name'`; `'normal operating pressure'`, `'normal operating temperature'`, `'normal operating inlet pressure'`, `'normal operating outlet pressure'`, `'normal operating suction pressure'`, `'normal operating inlet temperature'`, `'normal operating outlet temperature'`, `'top section normal operating pressure'`, `'top section normal operating temperature'`, `'bottom section normal operating pressure'`, `'bottom section normal operating temperature'`, `'normal operating mass flow rate'`, `'normal operating volume flow rate'`, `'rated volume flow rate'`, `'normal operating differential pressure'`, `'normal operating liquid density'`, `'net positive suction head available'` (each a value or a reference); PaC's `heads {top, bottom}`, `levels [{name, height, function, instrument}]` (`instrument` an instrument-list id; PaC 0.2: a tag), `nozzles [{nozzle, purpose, zone, height, reason, lock}]`, `saturated` |
| `mechanical` | CFIHOS 2.0 names; PaC datasheets | `description`, `service`, `source` (`design`, `vendor_placeholder`, `vendor`), `orientation` (`vertical`, `horizontal`), `'nominal tank capacity'`, `'net tank capacity'` |
| `mechanical.design` | CFIHOS 2.0 names | `'upper limit design pressure'`, `'lower limit design pressure'`, `'upper limit design temperature'`, `'lower limit design temperature'`, `material`: references to the design conditions (a value only for the datasheet's own, e.g. a vendor's rating) |
| `mechanical.weights` | CFIHOS 2.0 names | `'dry weight'`, `'operating weight'`, `'shell operating weight'` (water-filled) |
| `mechanical.hydraulic` | CFIHOS 2.0 names; PaC | `efficiency`, `'net positive suction head required'`, `'normal operating pressure drop'`; PaC's `type`, `self_priming`, `speed`, `pressure_drop_cip`; derived: `min_level`, `operating_pressure`, `saturated` |
| `mechanical.machine` | CFIHOS 2.0 names (added in 0.3) | `'number of stages'`, `'driven unit normal operating shaft power'`, `'rated output power'` (the driver's rating), `'normal operating rotational speed'` |
| `mechanical.envelope` | CFIHOS 2.0 names (PaC's keys) | `length`, `width`, `height` |
| `mechanical.shell` | CFIHOS 2.0 names; PaC | `'outside diameter'`, `'length tan tan'` (added in 0.3), `wall_thickness`; derived: `inside_diameter`, `cylinder_length`, `material` |
| `mechanical.support` | PaC | `type` (`legs`, `skirt`, `ring_foundation`, `saddles`, `baseplate`, `buried`, `lugs`, `plinth`), `bottom_clearance`, `spacing`, `width`, `plinth_height`, `first_lug` (an angle; PaC 0.2: `first_lug_deg`) |
| `mechanical.nozzles` | PaC | `[{nozzle, radius, angle, elevation, along, projection, direction, spray_pressure}]`; derived: `dn` |
| `hazardous_area` | CFIHOS 2.0 names; IEC 60079-0 designations | `'explosion protection concept'`, `'explosion protection gas group'` (`IIA`, `IIB`, `IIC`), `'explosion protection dust group'` (`IIIA`..`IIIC`), `'explosion protection temperature class'` (`T1`..`T6`, `T135°C`), `'equipment protection level'` (`Ga`..`Dc`), `'hazardous area certification standard'`, `converter_rated`; derived: `'explosion protection zone'` |

Not modelled in 0.3 and accepted as written: `process.jacket`, `process.explosion_protection`,
`mechanical.hydraulic.curve` and `level_datum`, and PaC's mechanical sections `internals`,
`side_entry_agitators`, `structural`, `maintenance`, `tubes`, `motors`, `ex_converter`,
`electrical`, `sides`, `head_top`, `head_bottom`, `heads`, `agitator`, `roof`, `floating_roof`,
`appearance`, `parts`, `cells`, `fired`, `stack`. PaC 0.2's keys with a unit in their name
(`process.inside_diameter_mm`, `shell_height_mm`) and its superseded `mechanical.ex` are not read:
the shell's sizes are the P&ID's or `mechanical.shell`'s, the Ex marking is `hazardous_area`.

## Rules

| Rule | Level | When |
| --- | --- | --- |
| `pac.value-invalid` | error | A quantity of the wrong dimension; a derived field written; a gas group, dust group, protection level or temperature class not in IEC 60079-0's designations |
| `pac.field-unknown`, `pac.field-missing`, `pac.provenance-missing` | error | As in the core types (a misspelt CFIHOS name is unknown) |
| `pac.id-unresolved`, `pac.id-duplicate`, `pac.ref-type` | error | Across the plant: see [lists.md](lists.md) (the item is not in the equipment list; two datasheets for one item; a reference that does not lead to a quantity of the field's dimension) |
| `pac.value-conflict` | warning | Across the plant: the datasheet and the equipment list write different values for one concept of the [crosswalk](lists.md#the-crosswalk-to-the-datasheet-04) (reported on the list) |

Examples: [`examples/asu-1/datasheets/`](../examples/asu-1/datasheets/).
