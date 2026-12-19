from pathlib import Path
import fitz

from sense_ai.domain.math.detection import detect_line_formula_regions, detect_native_formula_regions, validate_crop


def test_formula_detector_uses_geometry_signal():
    evidence = [{
        "bbox": [10, 10, 50, 25],
        "text": "5.3×10−11m",
        "atoms": [
            {"char": "5", "role": "operand"},
            {"char": "×", "role": "symbol"},
            {"char": "10", "role": "operand"},
            {"char": "−", "role": "symbol"},
        ],
        "relations": [{"type": "superscript"}],
    }]
    regions = detect_native_formula_regions(evidence, 1)
    assert len(regions) == 1
    assert "math_symbol" in regions[0].reasons
    assert "superscript_geometry" in regions[0].reasons


def test_crop_validation_rejects_oversized_region():
    doc = fitz.open()
    page = doc.new_page(width=600, height=800)
    result = validate_crop(page, [0, 0, 600, 500])
    assert not result.valid
    assert "oversized_crop" in result.reasons
    doc.close()


def test_crop_validation_accepts_small_formula_region():
    doc = fitz.open()
    page = doc.new_page(width=600, height=800)
    result = validate_crop(page, [100, 100, 180, 125])
    assert result.valid
    assert "geometry_valid" in result.reasons
    doc.close()


def test_line_formula_detector_does_not_seed_question_anchor_token():
    class C:
        def __init__(self, char, x0, y0, x1, y1):
            self.char, self.x0, self.y0, self.x1, self.y1 = char, x0, y0, x1, y1
    class L:
        pass
    line = L()
    text = "Q54.FeO4"
    line.characters = []
    x = 10.0
    for ch in text:
        w = 5.0
        line.characters.append(C(ch, x, 10.0, x + w, 22.0))
        x += w
    regions = detect_line_formula_regions(line, 9, 0)
    assert regions == []
