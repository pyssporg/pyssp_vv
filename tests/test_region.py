from __future__ import annotations

import pytest

from pyssp_vv.region import Hull


def _signed_area(vertices):
    pairs = zip(vertices, [*vertices[1:], vertices[0]], strict=True)
    return 0.5 * sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in pairs)


def test_square_from_points_orientation_and_area():
    square = Hull.from_points([(0, 0), (0, 1), (1, 1), (1, 0)])

    assert len(square.vertices) == 4
    assert square.area == pytest.approx(1.0)
    assert _signed_area(square.vertices) > 0
    assert set(square.vertices) == {(0.0, 0.0), (0.0, 1.0), (1.0, 1.0), (1.0, 0.0)}


def test_from_box():
    box = Hull.from_box([0, 0], [2, 3])

    assert box.area == pytest.approx(6.0)
    assert set(box.vertices) == {(0.0, 0.0), (2.0, 0.0), (2.0, 3.0), (0.0, 3.0)}
    assert _signed_area(box.vertices) > 0

    with pytest.raises(ValueError):
        Hull.from_box([1, 0], [0, 1])


def test_contains_inside_outside_and_boundary():
    square = Hull.from_box([0, 0], [1, 1])

    assert square.contains((0.5, 0.5))
    assert not square.contains((1.5, 0.5))
    assert square.contains((0.0, 0.5))
    assert square.contains((0.0, 0.0))


def test_margin_sign():
    square = Hull.from_box([0, 0], [1, 1])

    assert square.signed_margin((0.5, 0.5)) == pytest.approx(0.5)
    assert square.signed_margin((0.0, 0.5)) == pytest.approx(0.0, abs=1e-12)
    assert square.signed_margin((-1.0, 0.5)) == pytest.approx(-1.0)


def test_intersection_area():
    left = Hull.from_box([0, 0], [1, 1])
    right = Hull.from_box([0.5, 0], [1.5, 1])

    overlap = left.intersection(right)

    assert overlap.area == pytest.approx(0.5)
    assert overlap.contains((0.75, 0.5))


def test_union_area():
    left = Hull.from_box([0, 0], [1, 1])
    right = Hull.from_box([0.5, 0], [1.5, 1])

    merged = left.union(right)

    assert merged.area == pytest.approx(1.5)
    assert merged.contains((1.2, 0.5))


def test_degenerate_collinear_points():
    line = Hull.from_points([(0, 0), (1, 0), (2, 0)])

    assert line.area == pytest.approx(0.0)
    assert len(line.vertices) == 2
    assert line.contains((1.0, 0.0))
    assert line.signed_margin((1.0, 0.0)) == pytest.approx(0.0)
    assert line.signed_margin((1.0, 1.0)) == pytest.approx(-1.0)


def test_from_json_points_round_trip():
    hull = Hull.from_json({"points": [[0, 0], [0, 2], [2, 2], [2, 0]]})

    assert hull.area == pytest.approx(4.0)

    again = Hull.from_json({"points": [list(vertex) for vertex in hull.vertices]})

    assert again.vertices == hull.vertices
    assert again.area == pytest.approx(hull.area)


def test_from_json_box():
    hull = Hull.from_json({"box": [[0, 0], [2, 3]]})

    assert hull.area == pytest.approx(6.0)
    assert set(hull.vertices) == {(0.0, 0.0), (2.0, 0.0), (2.0, 3.0), (0.0, 3.0)}
