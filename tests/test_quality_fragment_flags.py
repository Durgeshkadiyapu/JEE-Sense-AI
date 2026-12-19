from sense_ai.extraction.models import QuestionAnchor, QuestionSpan, SourceLine
from sense_ai.extraction.options import Option
from sense_ai.extraction.pipeline import _quality_flags, _has_unbalanced_delimiters


def line(text, i):
    return SourceLine(1, 1, i, 0, i * 10, 100, i * 10 + 10, text, i)


def question(texts):
    ls = tuple(line(t, i) for i, t in enumerate(texts))
    anchor = QuestionAnchor(1, 1, 0, 0, 0, 10, 10, "Q1.")
    return QuestionSpan(1, 1, 1, ls, anchor)


def test_delimiter_balance_across_lines_is_not_a_fragment():
    assert _has_unbalanced_delimiters("Given ( a = 1 ")
    assert not _has_unbalanced_delimiters("Given ( a = 1 )")
    assert _quality_flags(question(["Given ( a = 1", ")"]), []) == []


def test_interval_option_is_not_an_option_fragment():
    q = question(["Choose the interval"])
    opts = [Option("1", "[0, ∞)", (1,), (1,))]
    assert "OPTION_TEXT_FRAGMENT" not in _quality_flags(q, opts)


def test_unmatched_option_parenthesis_is_flagged():
    q = question(["Choose the correct option"])
    opts = [Option("1", "~p) ∨ r", (1,), (1,))]
    assert "OPTION_TEXT_FRAGMENT" in _quality_flags(q, opts)


def test_unmatched_source_delimiter_is_flagged():
    q = question(["Given :", "R = 1)"])
    assert "SOURCE_TEXT_FRAGMENT" in _quality_flags(q, [])
