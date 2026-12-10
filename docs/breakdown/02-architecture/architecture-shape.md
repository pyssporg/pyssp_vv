---
id: INFO-002
type: info
title: Module Shape And Import Rules
summary: Module shape, the public library border, and which import each layer may take.
date: 2026-10-23
status: current
---

# Module Shape And Import Rules

## Shape

```text
measure/            region/                  judge/
series, alignment,  hull, area,             policy, criterion,
metrics, coverage,  containment, margin,    sufficiency, dispositions,
normalisation,      intersection, union      verdict, reasons
figures
      │                                        │
      └────────────► policy ◄──────────────────┘
                        │
                    evidence
```

`measure`'s module-level imports are numpy only. `matplotlib` is imported inside
`render_figure`; importing `measure` never loads it.
`region` is artifact-agnostic and numpy-only: no scipy, no shapely, no `pylsuq`.
`policy`, `judge`, and `evidence` are standard-library only. Nothing here imports
another pyssp project.

## Library boundary rule

This package sits at the bottom of the dependency graph. Its border is its
documented public surface, not its module tree: `Trajectory`, `Comparison`,
`SignalMetrics`, `Policy`, `Judgment`, `Verdict`, `EvidenceBundle`, and `Hull`
may cross to a consumer. Internal codecs, helpers, and private fields do not.
Standard artifacts remain the preferred interchange whenever a file contract
exists.

## The LS-UQ binding points inward

The LS-UQ document binding (`to_pylsuq`) lives in the standalone `pyls_vvuq` /
`pylsuq` package, not here. It consumes `pyssp_vv.region`; the arrow is
`pylsuq -> pyssp_vv`, never the reverse. `region` must not import `pylsuq` or
`pyls_vvuq`.

## Layers and import rules

| Layer | May import | Must not import |
| --- | --- | --- |
| `policy`, `judge`, `evidence` | stdlib, `pyssp_vv` | numpy, matplotlib, any `pyssp_*` |
| `measure` | stdlib, numpy, `pyssp_vv` | matplotlib at module level (allowed inside `render_figure`), any `pyssp_*` |
| `region` | stdlib, numpy, `pyssp_vv` | scipy, shapely, `pylsuq`, `pyls_vvuq`, any `pyssp_*` |
| `judge` | `policy`, `evidence` | `measure` |

The last rule is the important one: judgment consumes a **metric table** (a
structural protocol), not a trajectory. That is what makes the whole judgment
layer testable with fabricated numbers, without a simulation or a numeric
library.

`tests/test_layering.py` enforces the contract, `measure`, and
judge-independence rules. The shared no-other-pyssp-project walk also covers
`region`; the `region` numpy-only and `pylsuq` boundary is architectural and has
no dedicated test yet.
