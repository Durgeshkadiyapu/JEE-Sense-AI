from sense_ai.extraction.pipeline import _span_from_anchors
from sense_ai.extraction.models import SourceLine, QuestionAnchor


def line(i, y, text):
    return SourceLine(1, 0, i, 10, y, 100, y + 10, text, i, (), 0)


def anchor(n, idx, y):
    return QuestionAnchor(n, 1, idx, 10, y, 100, y + 10, f'Q{n}.')


def test_q_boundary_is_immutable_and_does_not_backtrack():
    lines = [
        line(0, 100, 'detached math before Q2'),
        line(1, 105, 'Q2. question starts here'),
        line(2, 120, 'question body'),
        line(3, 140, 'Q3. next'),
    ]
    spans = _span_from_anchors(lines, [anchor(2, 1, 105), anchor(3, 3, 140)])
    assert [x.text for x in spans[0].lines] == ['Q2. question starts here', 'question body']
    assert spans[0].anchor.line_index == 1


def test_q_boundary_keeps_next_question_non_overlapping():
    lines = [line(0, 10, 'Q1. a'), line(1, 30, 'body'), line(2, 50, 'Q2. b'), line(3, 70, 'body')]
    spans = _span_from_anchors(lines, [anchor(1, 0, 10), anchor(2, 2, 50)])
    assert [x.text for x in spans[0].lines] == ['Q1. a', 'body']
    assert [x.text for x in spans[1].lines] == ['Q2. b', 'body']
