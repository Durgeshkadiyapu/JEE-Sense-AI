from sense_ai.extraction.options import Option
from sense_ai.extraction.pipeline import _assign_visual_option_assets


def test_visual_only_options_receive_last_four_pdf_assets():
    options = tuple(Option(label=str(i), text="", pages=(), line_indices=(), visual_only=True) for i in range(1, 5))
    images = [
        {"page": 1, "xref": 10, "bbox": [1, 1, 10, 10], "width": 10, "height": 10},
        {"page": 1, "xref": 11, "bbox": [1, 11, 10, 20], "width": 10, "height": 10},
        {"page": 1, "xref": 12, "bbox": [1, 21, 10, 30], "width": 10, "height": 10},
        {"page": 1, "xref": 13, "bbox": [1, 31, 10, 40], "width": 10, "height": 10},
        {"page": 1, "xref": 14, "bbox": [1, 41, 10, 50], "width": 10, "height": 10},
    ]
    out = _assign_visual_option_assets(options, images)
    assert [o.visual_assets[0]["xref"] for o in out] == [11, 12, 13, 14]
    assert all(o.visual_assets[0]["ownership"] == "visual_option_layout" for o in out)
