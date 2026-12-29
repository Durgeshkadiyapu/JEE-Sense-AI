from __future__ import annotations

import copy
import json
from pathlib import Path

from example_question import shared_line_question

from scripts.validate_verified_gate import validate_question

ROOT = Path(__file__).resolve().parent / "fixtures" / "corpus_outputs"


def load_q():
    p = next(ROOT.glob("*/questions.json"), None)
    if p is None:
        return shared_line_question()
    d = json.loads(p.read_text(encoding="utf-8"))
    return next(
        q
        for q in d["questions"]
        if len(q.get("options", [])) == 4 and all(o.get("char_spans") for o in q["options"])
    )


def test_example_is_valid_before_mutation():
    errors, _ = validate_question(shared_line_question())
    assert not errors


def test_mutation_option_text_injection_fails():
    q = copy.deepcopy(load_q())
    q["options"][0]["text"] += " UNSUPPORTED"
    errs, _ = validate_question(q)
    assert any(x.startswith("OPTION_TEXT_PROVENANCE") for x in errs)


def test_mutation_question_text_injection_fails():
    q = copy.deepcopy(load_q())
    q["text"] += " UNSUPPORTED"
    errs, _ = validate_question(q)
    assert "QUESTION_TEXT_UNSUPPORTED" in errs


def test_mutation_reversed_stem_fails():
    q = copy.deepcopy(load_q())
    q["text"] = q["text"][::-1]
    errs, _ = validate_question(q)
    assert "QUESTION_TEXT_UNSUPPORTED" in errs


def test_mutation_source_character_fails():
    q = copy.deepcopy(load_q())
    q["source_lines"][0]["characters"][0]["char"] = "⟦UNSUPPORTED_CANARY_SENSE_AI⟧"
    errs, _ = validate_question(q)
    assert errs
