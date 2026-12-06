# Contributing

Thank you for helping. Changes go through pull requests; a change to a format comes with a short
ADR in `docs/adr/` (the problem, the options, the decision).

## Set up

```sh
uv venv && uv pip install -e . --group dev     # or: pip install -e . pytest jsonschema
pytest
plant-formats schema --out schemas --check     # the committed schemas match the models
```

## Rules

- **Models are the source.** Change the pydantic model, then regenerate `schemas/` with
  `plant-formats schema --out schemas`. Never edit a generated schema by hand.
- **Every rule has conformance cases.** A new check comes with at least one valid and one invalid
  case in `conformance/`, with the finding it must produce. Other implementations run the same
  cases.
- **Standards first.** Name the standard and clause a field follows (`meta(standard=...)`). Do not
  copy text from a standard; use its names and cite it.
- **No third-party content without a licence that allows it.** Example plants and conformance
  files must be your own work or under CC BY 4.0 (or compatible), with attribution in `NOTICE`.

## Licence of contributions

By contributing, you agree that your contribution is licensed under the licence of the part you
change: Apache-2.0 for code and schemas (Apache-2.0 section 5), CC BY 4.0 for the specification
and the conformance suite. Sign off each commit (`git commit -s`) to certify the
[Developer Certificate of Origin](https://developercertificate.org/).
