"""Original, one-line options for reproducible source ownership checks."""


def shared_line_question():
    stem = "Q1. What is two plus two?"
    row = "(1)3   (2)4   (3)5   (4)6"

    def source_line(text, y):
        return {
            "page": 1,
            "text": text,
            "x0": 0,
            "x1": len(text) * 6,
            "y0": y,
            "y1": y + 10,
            "characters": [
                {"char": char, "x0": 6 * i, "y0": y, "x1": 6 * i + 5, "y1": y + 10}
                for i, char in enumerate(text)
            ],
        }

    options = []
    for label in "1234":
        start = row.index(f"({label})") + 3
        options.append({"label": label, "text": row[start], "char_spans": [[1, start, start + 1]]})
    return {
        "question_number": 1,
        "start_page": 1,
        "end_page": 1,
        "text": stem,
        "source_lines": [source_line(stem, 0), source_line(row, 14)],
        "options": options,
    }
