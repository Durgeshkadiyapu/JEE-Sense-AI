from sense_ai.extraction.models import SourceCharacter, SourceLine
from sense_ai.extraction.options import extract_options


def chars(text: str, x0: float, y0: float):
    out = []
    x = x0
    for c in text:
        w = 5.0
        out.append(SourceCharacter(c, x, y0, x + w, y0 + 12.0))
        x += w
    return tuple(out)


def line(text: str, x0: float, y0: float, idx: int) -> SourceLine:
    return SourceLine(1, 0, idx, x0, y0, x0 + max(10.0, len(text) * 5), y0 + 12, text, idx, chars(text, x0, y0))


def test_inline_function_arguments_are_not_options() -> None:
    lines = [
        line("Q86.Let", 37, 100, 0),
        line("f(0) = 0, f(1) = 1, f(2) = -1, f(3) = 2", 325, 120, 1),
        line("f(4) = -2", 61, 136, 2),
    ]
    assert extract_options(lines, (61.0, 300.0)) == ([], None)


def test_detached_option_marker_is_retained_by_column_geometry() -> None:
    lines = [
        line("(1) X = CoH2O6", 61, 100, 0),
        line("2 - , Z = Tetrahedral(2) X = CoH2O6", 208, 116, 1),
        line("(3) X = CoH2O6", 61, 132, 2),
        line("3 - , Z = Octahedral(4) X = CoH2O4Cl2", 208, 148, 3),
    ]
    options, _ = extract_options(lines, (61.0, 300.0))
    assert [o.label for o in options] == ["1", "2", "3", "4"]


def test_same_line_option_markers_are_split_by_character_geometry() -> None:
    # Simulate a two-column row: after the left option text the PDF jumps to
    # the right column before emitting the second marker.
    from sense_ai.extraction.models import SourceCharacter, SourceLine

    text = '(3) left three (4) right four'
    chars = []
    x = 61.0
    for idx, ch in enumerate(text):
        if idx == text.index('(4)'):
            x = 300.0
        chars.append(SourceCharacter(ch, x, 132.0, x + 5.0, 144.0))
        x += 5.0
    lines = [
        line('(1) left choice', 61, 100, 0),
        line('(2) right choice', 300, 100, 1),
        SourceLine(1, 0, 2, 61, 132, x, 144, text, 2, tuple(chars)),
    ]
    options, _ = extract_options(lines, (61.0, 300.0))
    assert [(o.label, o.text) for o in options] == [
        ('1', 'left choice'),
        ('2', 'right choice'),
        ('3', 'left three'),
        ('4', 'right four'),
    ]


def test_document_chrome_filter_removes_repeated_headers() -> None:
    from sense_ai.extraction.models import SourceLine
    from sense_ai.extraction.pipeline import _filter_document_chrome

    lines = []
    for page in range(1, 5):
        lines.append(SourceLine(page, 0, 0, 50, 30, 250, 42, 'JEE Main 2024 (27 Jan Shift 1)', 0, chars('JEE Main 2024 (27 Jan Shift 1)', 50, 30)))
        lines.append(SourceLine(page, 0, 1, 50, 100, 250, 112, f'Q{page}. Question body', 1, chars(f'Q{page}. Question body', 50, 100)))
    filtered = _filter_document_chrome(lines, {1: 800.0, 2: 800.0, 3: 800.0, 4: 800.0})
    assert [x.text for x in filtered] == [f'Q{i}. Question body' for i in range(1, 5)]
