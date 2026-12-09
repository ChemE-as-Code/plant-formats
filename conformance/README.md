# Conformance suite

Cases every implementation of the shared formats must agree on, whatever its language. Licence:
CC BY 4.0.

## Core types: `core/*.yaml`

```yaml
type: Quantity            # Quantity, VectorQuantity, Composition, Ref, Uncertainty or Unit
cases:
  - name: gauge pressure
    dimension: pressure   # optional: the dimension the field declares
    data: {value: 6, unit: "bar{g}", provenance: assumed}
    valid: true
```

For `type: Unit`, `data` is the unit code. For `type: VectorQuantity`, `count` (optional) lists
how many numbers the field takes, e.g. `[3]` for a point `[x, y, z]`. An implementation passes when it accepts exactly the
cases marked `valid: true`. Messages are not compared; they are each implementation's own.

## Files: `files/<format>/*.yaml` and `files/<format>/expected.yaml`

Whole files, validated as a tool would, one folder per format (`generic/` for rules every format
shares). Each folder's `expected.yaml` lists, per file, the findings (rule id and line) the file must
produce, in any order, and no others; `[]` means the file is clean. Warnings count.

## Plants: `plants/<name>/` and `plants/expected.yaml`

Whole plant directories with a `plant.yaml`, validated together. `expected.yaml` lists, per plant,
the findings (file relative to the plant directory, rule id and line), in any order, and no others.

## Running

```sh
pytest tests/test_conformance.py
```

Another implementation reads the same YAML files and compares its results.
