from __future__ import annotations

from sense_ai.extraction.geometry_sanity import analyze_page_geometry, bbox_is_sane, repair_bbox


def test_bbox_sanity_rejects_invalid_and_huge_geometry():
    assert bbox_is_sane((10, 10, 20, 20), 595, 842)
    assert not bbox_is_sane((174.75, -3831.8, 178.5, 2845.1), 595, 842)
    assert not bbox_is_sane((-1985.1, 482.3, 2347.4, 494.0), 595, 842)
    assert not bbox_is_sane((10, 10, 9, 20), 595, 842)


def test_repair_preserves_raw_and_returns_sane_candidate():
    raw = [174.75, -3831.8, 178.5, 2845.1]
    repaired, reason = repair_bbox(raw, 595, 842, before=[40, 100, 200, 112], after=[250, 100, 400, 112])
    assert raw == [174.75, -3831.8, 178.5, 2845.1]
    assert bbox_is_sane(repaired, 595, 842)
    assert reason == "interpolated_between_nearest_sane_neighbours"


def test_shadow_analysis_does_not_mutate_raw_page():
    page = {
        "blocks": [
            {"type": 0, "bbox": [40, 100, 200, 112], "lines": [{"bbox": [40, 100, 200, 112], "spans": [{"bbox": [40, 100, 200, 112], "chars": [{"bbox": [40, 100, 45, 112]}]}]}]},
            {"type": 0, "bbox": [174.75, -3831.8, 178.5, 2845.1], "lines": [{"bbox": [174.75, -3831.8, 178.5, 2845.1], "spans": [{"bbox": [174.75, -3831.8, 178.5, 2845.1], "chars": [{"bbox": [174.75, -3831.8, 178.5, 2845.1]}]}]}]},
        ]
    }
    before = repr(page)
    report = analyze_page_geometry(page, 595, 842, 1)
    assert repr(page) == before
    assert report["invalid_count"] > 0
    assert report["repairs"]
    for repair in report["repairs"]:
        assert repair["raw_geometry"] != repair["repaired_geometry"]
