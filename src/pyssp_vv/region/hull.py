"""Convex operating envelopes.

A :class:`Hull` is a convex 2D region in operational-variable space, used as a
reference region for membership and margin evidence. Geometry is implemented
with numpy only; point and line hulls are first-class degeneracies.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from math import hypot
from typing import Any

import numpy as np

_EPS = 1e-12


def _coerce_point(point: Any) -> tuple[float, float]:
    """Accept a ``(x, y)`` pair, a 2-item sequence, or an object with coordinates."""
    coords = getattr(point, "coordinates", point)
    try:
        x, y = coords
    except (TypeError, ValueError) as exc:
        raise ValueError(f"expected a 2D point, got {point!r}") from exc
    return float(x), float(y)


def _coerce_points(points: Iterable[Any]) -> list[tuple[float, float]]:
    return [_coerce_point(point) for point in points]


def _signed_area(vertices: Sequence[tuple[float, float]]) -> float:
    if len(vertices) < 3:
        return 0.0
    array = np.asarray(vertices, dtype=float)
    x = array[:, 0]
    y = array[:, 1]
    return 0.5 * float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))


def _cross(a: tuple[float, float], b: tuple[float, float], p: tuple[float, float]) -> float:
    return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])


def _convex_hull(points: Sequence[tuple[float, float]]) -> list[tuple[float, float]]:
    """Monotone-chain hull in counter-clockwise order, collinear points dropped."""
    ordered = sorted(set(points))
    if len(ordered) <= 1:
        return ordered

    def build(sequence: Iterable[tuple[float, float]]) -> list[tuple[float, float]]:
        chain: list[tuple[float, float]] = []
        for point in sequence:
            while len(chain) >= 2 and _cross(chain[-2], chain[-1], point) <= 0:
                chain.pop()
            chain.append(point)
        return chain

    lower = build(ordered)
    upper = build(reversed(ordered))
    return lower[:-1] + upper[:-1]


def _point_segment_distance(
    point: tuple[float, float],
    start: tuple[float, float],
    end: tuple[float, float],
) -> float:
    px, py = point
    ax, ay = start
    bx, by = end
    dx = bx - ax
    dy = by - ay
    length_squared = dx * dx + dy * dy
    if length_squared == 0.0:
        return hypot(px - ax, py - ay)
    t = ((px - ax) * dx + (py - ay) * dy) / length_squared
    t = min(1.0, max(0.0, t))
    return hypot(px - (ax + t * dx), py - (ay + t * dy))


def _segment_endpoints(
    vertices: Sequence[tuple[float, float]],
) -> tuple[tuple[float, float], tuple[float, float]]:
    """The farthest pair of a degenerate hull, i.e. its extent as a segment."""
    if len(vertices) == 1:
        return vertices[0], vertices[0]
    best = (vertices[0], vertices[1])
    best_distance = -1.0
    for first_index, first in enumerate(vertices):
        for second in vertices[first_index + 1 :]:
            distance = (first[0] - second[0]) ** 2 + (first[1] - second[1]) ** 2
            if distance > best_distance:
                best_distance = distance
                best = (first, second)
    return best


def _line_intersection(
    first: tuple[float, float],
    second: tuple[float, float],
    edge_start: tuple[float, float],
    edge_end: tuple[float, float],
) -> tuple[float, float]:
    x1, y1 = first
    x2, y2 = second
    x3, y3 = edge_start
    x4, y4 = edge_end
    denominator = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
    if denominator == 0.0:
        return second
    t = ((x1 - x3) * (y3 - y4) - (y1 - y3) * (x3 - x4)) / denominator
    return (x1 + t * (x2 - x1), y1 + t * (y2 - y1))


def _clip_polygon(
    subject: Sequence[tuple[float, float]],
    clip: Sequence[tuple[float, float]],
) -> list[tuple[float, float]]:
    """Sutherland–Hodgman: clip a subject polygon against a convex CCW polygon."""
    output = [tuple(point) for point in subject]
    for index in range(len(clip)):
        if not output:
            break
        edge_start = clip[index]
        edge_end = clip[(index + 1) % len(clip)]
        clipped: list[tuple[float, float]] = []
        previous = output[-1]
        previous_inside = _cross(edge_start, edge_end, previous) >= -_EPS
        for current in output:
            current_inside = _cross(edge_start, edge_end, current) >= -_EPS
            if current_inside:
                if not previous_inside:
                    clipped.append(_line_intersection(previous, current, edge_start, edge_end))
                clipped.append(current)
            elif previous_inside:
                clipped.append(_line_intersection(previous, current, edge_start, edge_end))
            previous = current
            previous_inside = current_inside
        output = clipped
    return output


def _clip_segment_to_polygon(
    segment: tuple[tuple[float, float], tuple[float, float]],
    polygon: Sequence[tuple[float, float]],
) -> list[tuple[float, float]]:
    """Clip a segment against a convex CCW polygon by parameter interval."""
    p0, p1 = segment
    dx = p1[0] - p0[0]
    dy = p1[1] - p0[1]
    lower = 0.0
    upper = 1.0
    for index in range(len(polygon)):
        a = polygon[index]
        b = polygon[(index + 1) % len(polygon)]
        ex = b[0] - a[0]
        ey = b[1] - a[1]
        offset = ex * (p0[1] - a[1]) - ey * (p0[0] - a[0])
        slope = ex * dy - ey * dx
        if abs(slope) <= _EPS:
            if offset < -_EPS:
                return []
            continue
        boundary = -offset / slope
        if slope > 0:
            lower = max(lower, boundary)
        else:
            upper = min(upper, boundary)
        if lower > upper:
            return []
    return [
        (p0[0] + lower * dx, p0[1] + lower * dy),
        (p0[0] + upper * dx, p0[1] + upper * dy),
    ]


def _segment_intersection(
    p0: tuple[float, float],
    p1: tuple[float, float],
    q0: tuple[float, float],
    q1: tuple[float, float],
) -> list[tuple[float, float]]:
    rx = p1[0] - p0[0]
    ry = p1[1] - p0[1]
    sx = q1[0] - q0[0]
    sy = q1[1] - q0[1]
    denominator = rx * sy - ry * sx
    qpx = q0[0] - p0[0]
    qpy = q0[1] - p0[1]
    if abs(denominator) <= _EPS:
        if abs(qpx * ry - qpy * rx) > _EPS:
            return []
        length_squared = rx * rx + ry * ry
        if length_squared == 0.0:
            if abs(qpx) <= _EPS and abs(qpy) <= _EPS:
                return [p0]
            return []
        t0 = (qpx * rx + qpy * ry) / length_squared
        t1 = ((q1[0] - p0[0]) * rx + (q1[1] - p0[1]) * ry) / length_squared
        lower = max(0.0, min(t0, t1))
        upper = min(1.0, max(t0, t1))
        if lower > upper + _EPS:
            return []
        start = (p0[0] + lower * rx, p0[1] + lower * ry)
        end = (p0[0] + upper * rx, p0[1] + upper * ry)
        return [start] if abs(lower - upper) <= _EPS else [start, end]
    t = (qpx * sy - qpy * sx) / denominator
    u = (qpx * ry - qpy * rx) / denominator
    if -_EPS <= t <= 1.0 + _EPS and -_EPS <= u <= 1.0 + _EPS:
        return [(p0[0] + t * rx, p0[1] + t * ry)]
    return []


def _polygon_degenerate_intersection(
    polygon: Hull,
    other: Hull,
    variables: tuple[str, ...] | None,
) -> Hull:
    if len(other.vertices) == 1:
        point = other.vertices[0]
        if polygon.contains(point):
            return Hull(vertices=(point,), variables=variables)
        return Hull.empty(variables=variables)
    start, end = _segment_endpoints(other.vertices)
    clipped = _clip_segment_to_polygon((start, end), polygon.vertices)
    return Hull(vertices=tuple(clipped), variables=variables)


def _degenerate_intersection(
    left: Hull,
    right: Hull,
    variables: tuple[str, ...] | None,
) -> Hull:
    if len(left.vertices) == 1 and len(right.vertices) == 1:
        point = left.vertices[0]
        same = _point_segment_distance(point, right.vertices[0], right.vertices[0]) <= _EPS
        return Hull(vertices=(point,), variables=variables) if same else Hull.empty(
            variables=variables
        )
    if len(left.vertices) == 1:
        point = left.vertices[0]
        start, end = _segment_endpoints(right.vertices)
        on_segment = _point_segment_distance(point, start, end) <= _EPS
        return (
            Hull(vertices=(point,), variables=variables)
            if on_segment
            else Hull.empty(variables=variables)
        )
    if len(right.vertices) == 1:
        point = right.vertices[0]
        start, end = _segment_endpoints(left.vertices)
        on_segment = _point_segment_distance(point, start, end) <= _EPS
        return (
            Hull(vertices=(point,), variables=variables)
            if on_segment
            else Hull.empty(variables=variables)
        )
    left_start, left_end = _segment_endpoints(left.vertices)
    right_start, right_end = _segment_endpoints(right.vertices)
    points = _segment_intersection(left_start, left_end, right_start, right_end)
    return Hull(vertices=tuple(points), variables=variables)


@dataclass(frozen=True)
class Hull:
    """A convex 2D region in operational-variable space.

    ``vertices`` are ordered counter-clockwise (orientation-normalised). A hull
    with fewer than three non-collinear vertices is degenerate: it is a point or
    a line segment, and its ``area`` is zero.
    """

    vertices: tuple[tuple[float, float], ...] = ()
    variables: tuple[str, ...] | None = None

    def __post_init__(self) -> None:
        vertices = tuple((float(x), float(y)) for x, y in self.vertices)

        deduped: list[tuple[float, float]] = []
        for vertex in vertices:
            if not deduped or vertex != deduped[-1]:
                deduped.append(vertex)
        if len(deduped) > 1 and deduped[0] == deduped[-1]:
            deduped.pop()
        vertices = tuple(deduped)

        if _signed_area(vertices) < 0:
            vertices = tuple(reversed(vertices))

        object.__setattr__(self, "vertices", vertices)
        if self.variables is not None:
            object.__setattr__(self, "variables", tuple(self.variables))

    @classmethod
    def empty(cls, variables: Sequence[str] | None = None) -> Hull:
        return cls(vertices=(), variables=variables)

    @classmethod
    def from_points(
        cls, points: Iterable[Any], variables: Sequence[str] | None = None
    ) -> Hull:
        coords = _coerce_points(points)
        if not coords:
            return cls.empty(variables=variables)
        return cls(vertices=tuple(_convex_hull(coords)), variables=variables)

    @classmethod
    def from_box(
        cls, low: Any, high: Any, variables: Sequence[str] | None = None
    ) -> Hull:
        low_point = _coerce_point(low)
        high_point = _coerce_point(high)
        if low_point[0] > high_point[0] or low_point[1] > high_point[1]:
            raise ValueError("box low corner must not exceed high corner")

        corners = [
            (low_point[0], low_point[1]),
            (high_point[0], low_point[1]),
            (high_point[0], high_point[1]),
            (low_point[0], high_point[1]),
        ]
        return cls.from_points(corners, variables=variables)

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> Hull:
        variables = data.get("variables")
        if "points" in data:
            return cls.from_points(data["points"], variables=variables)
        if "box" in data:
            low, high = data["box"]
            return cls.from_box(low, high, variables=variables)
        raise ValueError('hull JSON must contain "points" or "box"')

    @staticmethod
    def _require_hull(other: Any) -> None:
        if not isinstance(other, Hull):
            raise TypeError(f"expected Hull, got {type(other).__name__}")

    def _merge_variables(self, other: Hull) -> tuple[str, ...] | None:
        if self.variables is None:
            return other.variables
        if other.variables is None:
            return self.variables
        return self.variables if self.variables == other.variables else None

    def _is_polygon(self) -> bool:
        return len(self.vertices) >= 3 and abs(_signed_area(self.vertices)) > _EPS

    @property
    def area(self) -> float:
        return abs(_signed_area(self.vertices))

    def contains(self, point: Any) -> bool:
        coords = _coerce_point(point)
        if not self.vertices:
            return False
        if len(self.vertices) == 1:
            vertex = self.vertices[0]
            return _point_segment_distance(coords, vertex, vertex) <= _EPS
        if not self._is_polygon():
            start, end = _segment_endpoints(self.vertices)
            return _point_segment_distance(coords, start, end) <= _EPS
        count = len(self.vertices)
        return all(
            _cross(self.vertices[index], self.vertices[(index + 1) % count], coords) >= -_EPS
            for index in range(count)
        )

    def signed_margin(self, point: Any) -> float:
        """Distance to the boundary, positive inside and negative outside."""
        coords = _coerce_point(point)
        if not self.vertices:
            return float("-inf")
        if not self._is_polygon():
            if len(self.vertices) == 1:
                vertex = self.vertices[0]
                distance = _point_segment_distance(coords, vertex, vertex)
            else:
                start, end = _segment_endpoints(self.vertices)
                distance = _point_segment_distance(coords, start, end)
            return 0.0 if distance <= _EPS else -distance
        count = len(self.vertices)
        distance = min(
            _point_segment_distance(
                coords, self.vertices[index], self.vertices[(index + 1) % count]
            )
            for index in range(count)
        )
        if distance <= _EPS:
            return 0.0
        return float(distance) if self.contains(coords) else -float(distance)

    def intersection(self, other: Hull) -> Hull:
        self._require_hull(other)
        variables = self._merge_variables(other)
        if not self.vertices or not other.vertices:
            return Hull.empty(variables=variables)
        if self._is_polygon() and other._is_polygon():
            clipped = _clip_polygon(self.vertices, other.vertices)
            return Hull(vertices=tuple(clipped), variables=variables)
        if self._is_polygon():
            return _polygon_degenerate_intersection(self, other, variables)
        if other._is_polygon():
            return _polygon_degenerate_intersection(other, self, variables)
        return _degenerate_intersection(self, other, variables)

    def union(self, other: Hull) -> Hull:
        """Convex hull of the union of both regions."""
        self._require_hull(other)
        variables = self._merge_variables(other)
        return Hull.from_points([*self.vertices, *other.vertices], variables=variables)
