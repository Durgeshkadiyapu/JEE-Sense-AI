from sense_ai.evidence.models import BBox
from sense_ai.layout.geometry import (
    area,
    contains,
    intersection,
    overlap_ratio,
    relation,
    touches,
)
from sense_ai.layout.models import SpatialRelation


def test_area():
    box = BBox(0.0, 0.0, 10.0, 20.0)

    assert area(box) == 200.0


def test_intersection():
    a = BBox(0.0, 0.0, 10.0, 10.0)
    b = BBox(5.0, 5.0, 15.0, 15.0)

    result = intersection(a, b)

    assert result is not None
    assert result.bbox == BBox(5.0, 5.0, 10.0, 10.0)
    assert result.area == 25.0


def test_no_intersection():
    a = BBox(0.0, 0.0, 10.0, 10.0)
    b = BBox(20.0, 20.0, 30.0, 30.0)

    assert intersection(a, b) is None


def test_overlap_ratio():
    a = BBox(0.0, 0.0, 10.0, 10.0)
    b = BBox(5.0, 5.0, 15.0, 15.0)

    assert overlap_ratio(a, b) == 0.25


def test_contains():
    outer = BBox(0.0, 0.0, 20.0, 20.0)
    inner = BBox(5.0, 5.0, 10.0, 10.0)

    assert contains(outer, inner)
    assert not contains(inner, outer)


def test_touches():
    a = BBox(0.0, 0.0, 10.0, 10.0)
    b = BBox(10.0, 0.0, 20.0, 10.0)

    assert touches(a, b)


def test_spatial_relations():
    assert relation(
        BBox(0.0, 0.0, 10.0, 10.0),
        BBox(0.0, 20.0, 10.0, 30.0),
    ) == SpatialRelation.ABOVE

    assert relation(
        BBox(0.0, 20.0, 10.0, 30.0),
        BBox(0.0, 0.0, 10.0, 10.0),
    ) == SpatialRelation.BELOW

    assert relation(
        BBox(0.0, 0.0, 10.0, 10.0),
        BBox(20.0, 0.0, 30.0, 10.0),
    ) == SpatialRelation.LEFT_OF

    assert relation(
        BBox(20.0, 0.0, 30.0, 10.0),
        BBox(0.0, 0.0, 10.0, 10.0),
    ) == SpatialRelation.RIGHT_OF


def test_overlap_relation():
    assert relation(
        BBox(0.0, 0.0, 10.0, 10.0),
        BBox(5.0, 5.0, 15.0, 15.0),
    ) == SpatialRelation.OVERLAPS


def test_containment_relation():
    assert relation(
        BBox(0.0, 0.0, 20.0, 20.0),
        BBox(5.0, 5.0, 10.0, 10.0),
    ) == SpatialRelation.CONTAINS

    assert relation(
        BBox(5.0, 5.0, 10.0, 10.0),
        BBox(0.0, 0.0, 20.0, 20.0),
    ) == SpatialRelation.INSIDE