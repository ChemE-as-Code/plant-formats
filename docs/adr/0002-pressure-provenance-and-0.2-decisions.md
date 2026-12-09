# ADR 0002: Pressure spelling, provenance words, and the modelling decisions of 0.2

Status: accepted by ChemE-as-Code (2026-12-09). Plant as Code (Acceleer) may revisit any of it
before 1.0, which is a joint decision (ADR 0001).

## Context

ADR 0001 left three points open: how a pressure says gauge or absolute (decision 6, #2), the shared
provenance words (#3), and the modelling decisions taken while 0.2 drafted every format family
(#17). The formats are used now: ChemE-as-Code's `cheme migrate --to plant-formats` writes them,
and the process library's ASU-1 is converted. Leaving the points open would let each tool write its
own spelling in the meantime.

## Decisions

### 1. Pressure: UCUM annotations (#2)

- The canonical spelling stays the UCUM annotation: `bar{g}` (gauge), `bar{a}` (absolute), on any
  pressure unit (`kPa{a}`, `[psi]{g}`). It is valid UCUM, so a UCUM library reads it without
  extensions, and it keeps gauge or absolute explicit, as decision 6 requires. `barg`, the shorter
  form Plant as Code uses, is not UCUM, so every consumer would need a special case for it.
- The legacy spellings (`barg`, `bara`, `bar(g)`, `bar(a)`, `kPa(a)`, `psig`, ...) stay readable
  with the `pac.unit-legacy` warning naming the replacement, through every 1.x version. They are
  never written; a tool's migration rewrites them. Reading them costs one table, while refusing
  them would break files that are otherwise valid.

### 2. Provenance: four words, refined by `origin` (#3)

| Provenance | Means |
| --- | --- |
| `specified` | Set by a requirement or a design decision: a target, not a fact. |
| `given` | A fact from outside the design: measured, from a vendor, from the literature. |
| `assumed` | The author's estimate or rule of thumb, to be confirmed. |
| `calculated` | Computed by a tool from other values. |

`origin` refines them as spec/core-types.md lists. Plant as Code's `estimated` stays readable as
`assumed` with origin `estimate`, with a warning, through every 1.x version; it is never written.

### 3. The modelling decisions of 0.2 (#17)

Every decision #17 lists is confirmed for 0.x as 0.2 implements it. Three of them leave work, each
tracked in its own issue:

- Vector quantities (`{value: [x, y, z], unit: m}`) move from the layout module into the core
  types in 0.3, and hazardous areas' `Position` uses them.
- Lists use DEXPI attribute names and datasheets CFIHOS property names. Each follows its own
  standard, so one concept keeps two spellings; the specification gains a crosswalk table between
  them.
- The `pac::` IFCX namespace declares Plant as Code 0.8's piping and building-detail attributes
  (`pac::nozzle`, `pac::run`, `pac::item`, ...) once Plant as Code confirms their definitions.

## Consequences

- #2, #3 and #17 are closed. Their decisions are in force for every 0.x release, and Plant as Code
  can reopen any of them before 1.0.
- Nothing in the models or the validator changes: 0.2 already reads and writes as decided here.
  The specification says so instead of naming open points.
