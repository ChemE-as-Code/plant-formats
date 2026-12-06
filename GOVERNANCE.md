# Governance

plant-formats is a joint project. It is hosted in the ChemE-as-Code GitHub organization, but it
belongs to no single tool: ChemE-as-Code's `cheme`, Acceleer's Plant as Code tooling and any other
tool are equal users of it.

## Maintainers

| Seat | Maintainer |
| --- | --- |
| ChemE-as-Code | Artur Schweidtmann ([@ArturSchweidtmann](https://github.com/ArturSchweidtmann)) |
| Plant as Code | reserved for Acceleer |

Each seat has equal rights: admin on the repository and merge rights. Further seats can be added
for other implementers by agreement of the existing maintainers.

## How a change is made

1. **Every change goes through a pull request.** No direct pushes to `main`.
2. **A change to a format** (a field, a rule, a version) comes with a short ADR in `docs/adr/`:
   the problem, the options, the decision. It needs approval from every maintainer seat that is
   filled. A maintainer who does not respond within 14 days is taken to agree, unless they asked
   for more time.
3. **Other changes** (validator code, docs, CI, conformance cases for existing rules) need one
   maintainer's approval other than the author's.
4. **Versions.** A format's minor version adds; a major version may break and ships with a
   migration. Formats are 0.x until both projects have migrated their own files to them; 1.0 is a
   joint decision.

## Neutrality

- No format is named after a product. Format ids are `pac/<name>/<major.minor>`.
- The licences stay permissive: Apache-2.0 for code and schemas, CC BY 4.0 for the specification.
  They are not changed without every maintainer's agreement.
- If the maintainers or a significant group of implementers ask for it, the repository moves to a
  neutral organization (a joint GitHub organization, or a standards body such as DEXPI e.V.).
  GitHub keeps redirects after a transfer.

## Disagreement

Maintainers first try to reach consensus in the pull request or an issue. If they cannot, the
change is not made; the formats then keep their current behaviour, and each tool may carry its own
extension under its own name until the question is settled.
