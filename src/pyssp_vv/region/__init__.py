"""Region geometry: convex operating envelopes and membership.

``Hull`` is a convex 2D reference region with containment, signed margin, and
convex set operations. It is the artifact-agnostic core; bindings to particular
tools live in their own packages.
"""

from pyssp_vv.region.hull import Hull

__all__ = ["Hull"]
