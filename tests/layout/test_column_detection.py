from sense_ai.layout.column_detection import (
    ColumnSplitCandidate,
    find_split_candidates,
)


def test_detects_clear_split():
    intervals = [
        (10.0, 100.0),
        (20.0, 110.0),
        (300.0, 390.0),
        (310.0, 400.0),
    ]

    candidates = find_split_candidates(
        intervals,
        min_gap=50.0,
        min_side_count=2,
    )

    assert candidates

    best = candidates[0]

    assert best.left_count == 2
    assert best.right_count == 2
    assert best.gap == 190.0
    assert best.coverage == 1.0


def test_overlapping_intervals_are_merged():
    intervals = [
        (10.0, 100.0),
        (20.0, 110.0),
        (300.0, 390.0),
        (310.0, 400.0),
    ]

    candidates = find_split_candidates(
        intervals,
        min_gap=50.0,
        min_side_count=2,
    )

    assert len(candidates) == 1


def test_no_split_when_gap_is_too_small():
    intervals = [
        (10.0, 100.0),
        (20.0, 110.0),
        (120.0, 200.0),
        (130.0, 210.0),
    ]

    candidates = find_split_candidates(
        intervals,
        min_gap=20.0,
        min_side_count=2,
    )

    assert candidates == ()


def test_requires_regions_on_both_sides():
    intervals = [
        (10.0, 100.0),
        (20.0, 110.0),
        (300.0, 390.0),
    ]

    candidates = find_split_candidates(
        intervals,
        min_gap=50.0,
        min_side_count=2,
    )

    assert candidates == ()


def test_ignores_invalid_intervals():
    intervals = [
        (10.0, 100.0),
        (100.0, 100.0),
        (50.0, 40.0),
        (20.0, 110.0),
        (300.0, 390.0),
        (310.0, 400.0),
    ]

    candidates = find_split_candidates(
        intervals,
        min_gap=50.0,
        min_side_count=2,
    )

    assert candidates

    best = candidates[0]

    assert best.left_count == 2
    assert best.right_count == 2


def test_empty_input():
    assert find_split_candidates([]) == ()


def test_insufficient_regions():
    intervals = [
        (10.0, 100.0),
        (300.0, 400.0),
    ]

    candidates = find_split_candidates(
        intervals,
        min_gap=20.0,
        min_side_count=2,
    )

    assert candidates == ()


def test_invalid_min_gap():
    try:
        find_split_candidates(
            [(10.0, 20.0)],
            min_gap=-1.0,
        )
    except ValueError as exc:
        assert "min_gap" in str(exc)
    else:
        raise AssertionError("Expected ValueError")


def test_invalid_min_side_count():
    try:
        find_split_candidates(
            [(10.0, 20.0)],
            min_side_count=0,
        )
    except ValueError as exc:
        assert "min_side_count" in str(exc)
    else:
        raise AssertionError("Expected ValueError")


def test_to_dict():
    candidate = ColumnSplitCandidate(
        x=250.0,
        left_count=10,
        right_count=11,
        gap=40.0,
        coverage=0.95,
    )

    assert candidate.to_dict() == {
        "x": 250.0,
        "left_count": 10,
        "right_count": 11,
        "gap": 40.0,
        "coverage": 0.95,
    }