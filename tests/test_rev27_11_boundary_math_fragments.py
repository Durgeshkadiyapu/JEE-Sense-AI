from sense_ai.extraction.pipeline import _span_from_anchors
from sense_ai.extraction.models import SourceLine, QuestionAnchor


def L(i, page, x0, y0, x1, y1, text):
    return SourceLine(page, 0, i, x0, y0, x1, y1, text, i, (), 0)


def A(n, idx, page, x0, y0, x1, y1):
    return QuestionAnchor(n, page, idx, x0, y0, x1, y1, f"Q{n}.")


def test_superscript_before_next_anchor_moves_forward():
    lines = [
        L(0, 1, 10, 100, 80, 112, 'Q65. body'),
        L(1, 2, 450, 74, 455, 82, '2'),
        L(2, 2, 30, 76, 65, 92, 'Q66.If'),
        L(3, 2, 70, 80, 160, 92, 'body'),
    ]
    spans = _span_from_anchors(lines, [A(65,0,1,10,100,80,112), A(66,2,2,30,76,65,92)])
    assert [x.text for x in spans[0].lines] == ['Q65. body']
    assert [x.text for x in spans[1].lines] == ['Q66.If', '2', 'body']


def test_long_pre_anchor_text_is_not_reassigned():
    lines = [
        L(0, 1, 10, 100, 80, 112, 'Q65. body'),
        L(1, 2, 90, 70, 300, 82, 'continuation text'),
        L(2, 2, 30, 76, 65, 92, 'Q66.If'),
    ]
    spans = _span_from_anchors(lines, [A(65,0,1,10,100,80,112), A(66,2,2,30,76,65,92)])
    assert [x.text for x in spans[0].lines] == ['Q65. body', 'continuation text']
    assert [x.text for x in spans[1].lines] == ['Q66.If']
