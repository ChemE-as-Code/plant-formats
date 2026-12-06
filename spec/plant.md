# Plant manifest: `pac/plant/0.1` (draft)

Licence: CC BY 4.0.

A plant repository has one manifest, `plant.yaml`, at its root. It declares the documents of the
plant under short aliases, which references use (`{ref: "<alias>#<path>"}`), and the order of the
documents from upstream to downstream.

```yaml
schema: pac/plant/0.1
name: ASU-1 (500 t/d GOX)
documents:
  design_basis: design-basis.yaml
  tagging: tagging.yaml
  equipment: equipment.yaml
order: [design_basis, tagging, equipment]
```

| Field | Required | Meaning |
| --- | --- | --- |
| `schema` | yes | `pac/plant/0.1` |
| `name` | no | The plant's name |
| `documents` | yes | Alias → path relative to the manifest. Aliases: lower-case letters, digits, `_` and `-`, starting with a letter. Paths stay inside the plant directory |
| `order` | no | Aliases from upstream to downstream, each at most once. The usual order is design basis → process → P&ID → datasheets → 3D → safety |

## Checks across the plant

Validating the manifest (or its directory) validates the whole plant:

- every declared document exists (`pac.document-missing`);
- every YAML document with a `schema: pac/...` header is validated as its format;
- every YAML document without a header (a tool's own file, during migration) is searched for
  quantity-shaped mappings (with `value` and `unit`), which are checked as quantities; these
  findings are **warnings**, because the file is not a shared format yet;
- every `{ref: "..."}` in any YAML document resolves against the declared documents
  (`pac.ref-unresolved`);
- a reference points to its own document or one earlier in `order` (`pac.ref-downstream`).
  Documents not named in `order` are not constrained.

A P&ID or process model in pyDEXPI's YAML notation (`*.dexpi.yaml`, decision 10) is checked by
pyDEXPI when it is installed (`pac.dexpi-invalid`), otherwise reported as `pac.dexpi-unchecked`
(info); its drawing file is read with it. A DEXPI YAML document is a target of references (the
lists refer into the P&ID), but its values are not checked as quantities here. Other documents that are not YAML can be declared. An IFCX file (`.ifcx`) is checked as IFCX (structure,
IFC 4.3 classes, the `pac::` namespace, clashes: spec/ifcx.md); others (DEXPI XML, IFC) for existence only.

## Rule ids

| Rule | Level | When |
| --- | --- | --- |
| `pac.document-missing` | error | A declared document does not exist |
| `pac.ref-unresolved` | error | A reference names an undeclared alias, a non-YAML document, or a path with nothing at it |
| `pac.dexpi-invalid` | error | A `*.dexpi.yaml` document does not load in pyDEXPI's YAML notation |
| `pac.dexpi-unchecked` | info | pyDEXPI is not installed, so a `*.dexpi.yaml` document was not checked |
| `pac.ref-downstream` | error | A reference points to a document later in `order` |
| `pac.component-unknown` | error (warning in a file without a header) | A composition or other component-keyed value names a component the plant's `pac/components` list does not declare |

Not yet checked: that a reference's target has the type the field declares (it needs the format of
the referring field), and that tags match the plant's `tagging.yaml` across documents.
