"""Check fraction assignment independently of optional local source papers."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from sense_ai.extraction.pipeline import _build_option_math_structures


def fraction_fixture():
    options = []
    relations, atoms = [], []
    for i, label in enumerate("1234"):
        text = label + str(i + 2)
        options.append(SimpleNamespace(label=label, char_spans=[(i, 0, 2)], text=text))
        relations.append({"type": "fraction", "numerator": [[i, 0]], "denominator": [[i, 1]]})
        atoms.extend(
            {"line_index": i, "char_index": j, "char": char} for j, char in enumerate(text)
        )
    return options, [{"atoms": atoms, "relations": relations}]


def test_option_math_exposes_all_four_stacked_fractions():
    options, evidence = fraction_fixture()
    result = _build_option_math_structures(options, evidence)
    for opt in options:
        assert [row["normalized"] for row in result[opt.label]] == [
            f"({opt.text[0]})/({opt.text[1]})"
        ]
    assert [opt.text for opt in options] == ["12", "23", "34", "45"]


def test_conflicting_owners_exclude_only_ambiguous_fractions():
    options, evidence = fraction_fixture()
    options[1].char_spans.append((0, 0, 1))
    evidence[0]["relations"][2]["denominator"] = [[3, 1]]
    result = _build_option_math_structures(options, evidence)
    assert result["1"] == result["3"] == []
    assert result["2"][0]["normalized"] == "(2)/(3)"
    assert result["4"][0]["normalized"] == "(4)/(5)"


corpus = Path(__file__).resolve().parent / "fixtures" / "corpus_outputs"
paper = next(
    (
        corpus / folder / "questions.json"
        for folder in (
            "JEEMAIN_2025_01_22_S1",
            "JEE Main 2025 (22 Jan Shift 1) Previous Year Paper with Answer Keys - MathonGo(2)",
        )
        if (corpus / folder / "questions.json").is_file()
    ),
    None,
)


@pytest.mark.skipif(paper is None, reason="optional private source regression")
def test_local_canonical_option_text():
    data = json.loads(paper.read_text(encoding="utf-8"))
    q = next(q for q in data["questions"] if q["question_number"] == 28)
    assert q["options"][0]["text"] == "32 MR2"
    assert all("text" in o for o in q["options"])
