"""Verification and validation for simulation models.

Two capabilities and a shared region primitive:

- :mod:`pyssp_vv.measure` — how far apart two trajectories are. Series,
  alignment, metric families, normalisation, coverage, figures.
- :mod:`pyssp_vv.judge` — whether that is acceptable, and why. Roles,
  criterion, sufficiency, dispositions, verdicts.
- :mod:`pyssp_vv.region` — a primitive, not a third verdict path: convex
  operating envelopes and membership (hulls, containment, signed margin,
  intersection, union) used as reference-region input.

The contracts (:mod:`pyssp_vv.policy`, :mod:`pyssp_vv.judge`,
:mod:`pyssp_vv.evidence`) are standard-library only. Measurement and region
geometry need numpy, which is a base dependency of the distribution.
"""

__version__ = "0.4.0"
