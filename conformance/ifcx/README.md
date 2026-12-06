# IFCX conformance cases

IFCX documents (JSON, one node per line) and the findings an IFCX check must produce for each, in
`expected.yaml` (rule and line, in any order, and no others; warnings count). The check is
`plant_formats.ifcx.check_ifcx_file`: the document's structure, its IFC 4.3 classes, its `pac::`
attributes against the namespace (`schemas/pac-ifcx-0.9.namespace.json`), and, when none of those
is an error, its clashes (`plant_formats.clash`). Licence: CC BY 4.0.

```sh
python -m plant_formats.ifcx check conformance/ifcx/*.ifcx
```
