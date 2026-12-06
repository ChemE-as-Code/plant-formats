# ADR 0001: One shared, standards-based data model for ChemE-as-Code and Plant as Code

Status: accepted by ChemE-as-Code (2026-12-06); awaiting Plant as Code (Acceleer).

## Context

ChemE-as-Code (CaC: the `cheme` toolkit and the process library) and Plant as Code (PaC, by
Acceleer) both describe chemical plants as files in git. They grew separate notations for the same
things: quantities, references, tags, P&IDs, datasheets, safety studies and 3D. A detailed
comparison (November–December 2026) found that PaC's formats follow the engineering standards
more closely, while CaC has the stronger executable validation, and proposed one shared model.

## Decisions

| # | Decision |
| --- | --- |
| 1 | The shared formats live in one joint repository (this one), owned by neither tool; two maintainer seats; changes by pull request and a short ADR (GOVERNANCE.md). |
| 2 | Licence: specification text and conformance files CC BY 4.0; models, validator and generated JSON Schema Apache-2.0. Both allow commercial use and use from AGPL `cheme` and commercial tools. |
| 3 | Schema language: pydantic v2 models are the source; JSON Schema 2020-12 and PaC's overlays are generated from them. |
| 4 | Format ids `pac/<name>/<major.minor>` for shared formats; tool-only kinds keep their own ids (`cheme/<kind>/vN`) until a second party needs them, then move here. |
| 5 | Quantity notation: the standard's own spelling inside a standard's notation (DEXPI), one lowercase `Quantity` in the shared formats; both load into one type; no bare numbers, no units in key names. |
| 6 | Units: UCUM codes; gauge or absolute always explicit for pressure; a short list of agreed extensions (spelling to settle before 1.0). |
| 7 | References: `{ref: "<alias>#<path>"}` for values; typed bare ids where the schema names the target; aliases declared in the plant manifest. |
| 8 | Compositions keyed by component id. |
| 9 | Process model: DEXPI Process YAML as the shared structure; CaC's cases, tears, specs and thermo method as a joint profile `pac-process` (with an optional CAPE-OPEN property package reference). |
| 10 | The DEXPI YAML notation is owned by pyDEXPI: one specification agreed with the pyDEXPI maintainers, PaC's notation as the starting draft, round trip implemented in pyDEXPI. Agents edit it directly; every edit is validated. |
| 11 | A value carries both provenance (where it came from) and status (draft / checked / released, after DEXPI's approval life cycle). |
| 12 | Shared test plants come from the CaC process library (plant data CC BY 4.0). |

Standards the formats follow: DEXPI 2.0.1 (P&ID, process), CFIHOS 2.0 (datasheet property
names), IFC 4.3 / IFCX (3D, own `pac::` properties only for gaps, declared in a namespace schema),
ISA-88 / BatchML (recipes), BCF 3.0 (reviews), IEC 61882 / LOPA / IEC 61511 (safety: one linked
scenario model with HAZOP, LOPA and bow-tie views, exportable as worksheet rows), UCUM (units).

## Consequences

- Both projects migrate their files to the shared formats, one format family at a time, each phase
  closed by a gate both tools must pass (core types first).
- Validation has four layers: syntactic (the models here), referential (one resolver here),
  semantic consistency (a declarative rule registry), physical and safety (rule packages in each
  tool).
- The formats stay 0.x until both projects have migrated their own files; 1.0 is a joint decision.
