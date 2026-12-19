from sense_ai.domain.math.targeted_router import build_targeted_routes


def test_radical_vinculum_is_high_priority():
    routes = build_targeted_routes([{
        "page": 1, "bbox": [1, 2, 20, 15], "score": .5,
        "source": "native_character_geometry+pdf_radical_vinculum",
        "text": "√e", "normalized_hint": "sqrt(e)", "relations": [],
        "evidence_ids": ["r1"],
    }])
    assert len(routes) == 1
    assert "radical_vinculum" in routes[0].reasons


def test_plain_formula_is_not_routed():
    routes = build_targeted_routes([{
        "page": 1, "bbox": [1, 2, 20, 15], "score": .4,
        "source": "native_character_geometry_local_window",
        "text": "x+y", "normalized_hint": "x+y", "relations": [],
        "evidence_ids": ["r1"],
    }])
    assert routes == ()


def test_vertical_stack_is_routed():
    routes = build_targeted_routes([{
        "page": 1, "bbox": [1, 2, 20, 20], "score": .45,
        "source": "native_character_geometry_evidence",
        "text": "12", "normalized_hint": None,
        "relations": [{"type": "vertical_stack"}], "evidence_ids": ["r1"],
    }])
    assert len(routes) == 1


def test_invalid_bbox_is_rejected():
    routes = build_targeted_routes([{
        "page": 1, "bbox": [1, 2, 1, 20], "score": 1.0,
        "source": "native_character_geometry+pdf_fraction_bar",
        "text": "1/2", "relations": [], "evidence_ids": ["r1"],
    }])
    assert routes == ()


def test_routes_are_stable_and_deduplicated():
    item = {
        "page": 2, "bbox": [1, 2, 20, 15], "score": .5,
        "source": "native_character_geometry+pdf_fraction_bar",
        "text": "1/2", "relations": [], "evidence_ids": ["r1"],
    }
    routes = build_targeted_routes([item, item])
    assert len(routes) == 1
