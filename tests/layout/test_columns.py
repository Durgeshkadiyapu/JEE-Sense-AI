from sense_ai.layout.columns import (
    ColumnDetectionStatus,
    ColumnLayout,
    ColumnRegion,
)


def test_column_region_width():
    column = ColumnRegion(
        column_id="p01-c01",
        page_number=1,
        x0=10.0,
        x1=200.0,
        region_ids=("r1", "r2"),
    )

    assert column.width == 190.0


def test_column_region_center():
    column = ColumnRegion(
        column_id="p01-c01",
        page_number=1,
        x0=10.0,
        x1=200.0,
        region_ids=("r1",),
    )

    assert column.center_x == 105.0


def test_column_region_to_dict():
    column = ColumnRegion(
        column_id="p01-c01",
        page_number=1,
        x0=10.0,
        x1=200.0,
        region_ids=("r1", "r2"),
    )

    assert column.to_dict() == {
        "column_id": "p01-c01",
        "page_number": 1,
        "x0": 10.0,
        "x1": 200.0,
        "width": 190.0,
        "center_x": 105.0,
        "region_ids": ["r1", "r2"],
    }


def test_empty_column_layout():
    layout = ColumnLayout(
        page_number=1,
        status=ColumnDetectionStatus.NO_COLUMNS,
        columns=(),
        confidence=1.0,
        reason="No stable column separation detected.",
    )

    assert layout.page_number == 1
    assert layout.status == ColumnDetectionStatus.NO_COLUMNS
    assert layout.columns == ()


def test_detected_column_layout():
    columns = (
        ColumnRegion(
            column_id="p01-c01",
            page_number=1,
            x0=10.0,
            x1=280.0,
            region_ids=("r1", "r2"),
        ),
        ColumnRegion(
            column_id="p01-c02",
            page_number=1,
            x0=315.0,
            x1=585.0,
            region_ids=("r3", "r4"),
        ),
    )

    layout = ColumnLayout(
        page_number=1,
        status=ColumnDetectionStatus.DETECTED,
        columns=columns,
        confidence=0.95,
        reason="Two stable horizontal region groups detected.",
    )

    assert layout.status == ColumnDetectionStatus.DETECTED
    assert len(layout.columns) == 2
    assert layout.columns[0].column_id == "p01-c01"
    assert layout.columns[1].column_id == "p01-c02"


def test_ambiguous_column_layout():
    layout = ColumnLayout(
        page_number=1,
        status=ColumnDetectionStatus.AMBIGUOUS,
        columns=(),
        confidence=0.45,
        reason="Multiple plausible column partitions.",
    )

    assert layout.status == ColumnDetectionStatus.AMBIGUOUS
    assert layout.confidence == 0.45


def test_column_layout_to_dict():
    column = ColumnRegion(
        column_id="p01-c01",
        page_number=1,
        x0=10.0,
        x1=280.0,
        region_ids=("r1",),
    )

    layout = ColumnLayout(
        page_number=1,
        status=ColumnDetectionStatus.DETECTED,
        columns=(column,),
        confidence=0.9,
        reason="Single structural column.",
    )

    result = layout.to_dict()

    assert result["page_number"] == 1
    assert result["status"] == "detected"
    assert result["confidence"] == 0.9
    assert result["columns"][0]["column_id"] == "p01-c01"