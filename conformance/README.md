# Conformance suite

Cases every implementation of the shared formats must agree on, whatever its language. Licence:
CC BY 4.0.

## Core types: `core/*.yaml`

```yaml
type: Quantity            # Quantity, Composition, Ref, Uncertainty or Unit
cases:
  - name: gauge pressure
    dimension: pressure   # optional: the dimension the field declares
    data: {value: 6, unit: "bar{g}", provenance: assumed}
    valid: true
```

For `type: Unit`, `data` is the unit code. An implementation passes when it accepts exactly the
cases marked `valid: true`. Messages are not compared; they are each implementation's own.

## Files: `files/*.yaml` and `files/expected.yaml`

Whole files, validated as a tool would. `expected.yaml` lists, per file, the findings (rule id and
line) the file must produce, and no others; `[]` means the file is clean. Warnings count.

## Running

```sh
pytest tests/test_conformance.py
```

Another implementation reads the same YAML files and compares its results.
