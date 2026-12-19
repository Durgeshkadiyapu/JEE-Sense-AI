from sense_ai.domain.math import build_math_evidence
from sense_ai.extraction.models import SourceCharacter, SourceLine
from sense_ai.extraction.text import visual_order


def _line(page, idx, x0, y0, x1, y1, text, chars):
    return SourceLine(page, 0, idx, x0, y0, x1, y1, text, idx, tuple(chars))


def _char(ch, x0, y0, x1, y1):
    return SourceCharacter(ch, x0, y0, x1, y1)


def test_visual_order_uses_baseline_not_raw_y0():
    left = _line(1, 0, 30, 365.39, 228, 377.30, "Q4. A car", [_char("Q", 30, 365.39, 36, 377.30)])
    right = _line(1, 1, 228, 365.16, 268, 377.69, "20 m s−1", [_char("2", 228, 365.16, 234, 377.69)])
    ordered = visual_order([right, left])
    assert ordered[0].text.startswith("Q4.")
    assert ordered[1].text.startswith("20")


def test_structured_math_detects_superscript():
    line = _line(
        1, 0, 20, 100, 80, 115, "T 2",
        [_char("T", 20, 102, 27, 114), _char(" ", 27, 102, 30, 114), _char("2", 31, 100, 35, 108)],
    )
    evidence = build_math_evidence((line,))
    assert evidence
    assert any(r["normalized_hint"] == "T^2" for r in evidence)
    assert any(x["type"] == "superscript" for r in evidence for x in r["relations"])



def test_visual_order_keeps_tall_inline_math_with_same_baseline():
    left = _line(1, 0, 30, 365.0, 150, 377.0, "Q23. velocity", [_char("Q", 30, 365, 36, 377)])
    tall_math = _line(1, 1, 150, 342.0, 220, 377.2, "→b", [_char("b", 150, 342, 160, 377.2)])
    right = _line(1, 2, 220, 365.2, 300, 377.4, "is", [_char("i", 220, 365.2, 224, 377.4)])
    ordered = visual_order([right, tall_math, left])
    assert [x.text for x in ordered] == ["Q23. velocity", "→b", "is"]


def test_visual_order_does_not_merge_distinct_rows_over_six_points():
    top = _line(1, 0, 30, 100, 120, 112, "top", [_char("t", 30, 100, 35, 112)])
    bottom = _line(1, 1, 40, 119, 130, 131, "bottom", [_char("b", 40, 119, 45, 131)])
    ordered = visual_order([bottom, top])
    assert [x.text for x in ordered] == ["top", "bottom"]


def test_structured_math_distinguishes_radical_vinculum_from_fraction_bar():
    radical = _char("√", 20, 100, 28, 115)
    x = _char("x", 29, 101, 36, 113)
    line = _line(1, 0, 20, 100, 60, 115, "√x", [radical, x])
    # A separate thin bar directly above the radicand is a radical vinculum,
    # not a numerator/denominator separator.
    evidence = build_math_evidence(
        (line,),
        drawings_by_page={1: [[27.0, 99.0, 38.0, 99.6]]},
    )
    assert any(r["source"].endswith("pdf_radical_vinculum") for r in evidence)
    assert not any(r["source"].endswith("pdf_fraction_bar") for r in evidence)
    assert any(x["type"] == "radical_vinculum" for r in evidence for x in r["relations"])


def test_structured_math_keeps_real_fraction_when_no_radical_is_present():
    top = _line(1, 0, 20, 90, 28, 100, "1", [_char("1", 20, 90, 26, 100)])
    bottom = _line(1, 1, 20, 102, 28, 112, "2", [_char("2", 20, 102, 26, 112)])
    evidence = build_math_evidence(
        (top, bottom),
        drawings_by_page={1: [[19.0, 100.5, 28.0, 101.0]]},
    )
    assert any(r["source"].endswith("pdf_fraction_bar") for r in evidence)
    assert not any(r["source"].endswith("pdf_radical_vinculum") for r in evidence)


def test_structured_math_distinguishes_radical_vinculum_from_fraction_bar():
    radical = _char("√", 20, 100, 28, 115)
    x = _char("x", 29, 101, 36, 113)
    line = _line(1, 0, 20, 100, 60, 115, "√x", [radical, x])
    evidence = build_math_evidence((line,), drawings_by_page={1: [[27.0, 99.0, 38.0, 99.6]]}, detect_radical_vinculum=True)
    assert any(r["source"].endswith("pdf_radical_vinculum") for r in evidence)
    assert not any(r["source"].endswith("pdf_fraction_bar") for r in evidence)
    assert any(x["type"] == "radical_vinculum" for r in evidence for x in r["relations"])


def test_structured_math_keeps_real_fraction_when_no_radical_is_present():
    top = _line(1, 0, 20, 90, 28, 100, "1", [_char("1", 20, 90, 26, 100)])
    bottom = _line(1, 1, 20, 102, 28, 112, "2", [_char("2", 20, 102, 26, 112)])
    evidence = build_math_evidence((top, bottom), drawings_by_page={1: [[19.0, 100.5, 28.0, 101.0]]})
    assert any(r["source"].endswith("pdf_fraction_bar") for r in evidence)
    assert not any(r["source"].endswith("pdf_radical_vinculum") for r in evidence)
