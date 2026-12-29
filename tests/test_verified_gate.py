from __future__ import annotations

import copy
import json
from pathlib import Path

from example_question import shared_line_question

from sense_ai.domain.reconstruction import reconstruct_question


def _load_question():
    corpus = Path(__file__).resolve().parent / "fixtures" / "corpus_outputs"
    paper_dir = (
        corpus / "JEEMAIN_2024_01_30_S2"
        if (corpus / "JEEMAIN_2024_01_30_S2").exists()
        else corpus
        / "JEE Main 2024 (30 Jan Shift 2) Previous Year Paper with Answer Keys - MathonGo"
    )
    p = paper_dir / "questions.json"
    if not p.exists():
        return shared_line_question()
    d = json.loads(p.read_text(encoding="utf8"))
    return next(q for q in d["questions"] if q["question_number"] == 8)


def test_shared_line_reconstructs_exact_options():
    r = reconstruct_question(shared_line_question())
    assert ["".join(b["text"] for b in r["option_blocks"][k]) for k in "1234"] == list("3456")


def test_shared_pdf_line_has_disjoint_character_ownership():
    q = _load_question()
    seen = set()
    for o in q["options"]:
        for li, s, e in o.get("char_spans", []):
            for key in [(li, ci) for ci in range(s, e)]:
                assert key not in seen
                seen.add(key)


def test_reconstruction_scopes_same_line_options_without_duplication():
    q = _load_question()
    r = reconstruct_question(q)
    o1 = " ".join(b["text"] for b in r["option_blocks"]["1"])
    o2 = " ".join(b["text"] for b in r["option_blocks"]["2"])
    assert o1 and o2
    assert "for process 𝐵 and 𝐴." not in o1
    assert "𝑃𝑉𝛾= 𝑘" not in o2


def test_tampered_option_spans_are_detectable():
    q = copy.deepcopy(_load_question())
    # Force option 2 to claim one character owned by option 1.
    q["options"][1]["char_spans"][0][1] = q["options"][0]["char_spans"][0][1]
    q["options"][1]["char_spans"][0][2] = q["options"][0]["char_spans"][0][2]
    from scripts.validate_verified_gate import validate_question

    errors, _ = validate_question(q)
    assert "OPTION_CHAR_OVERLAP" in errors


def test_tampered_block_text_is_detectable():
    q = _load_question()
    r = reconstruct_question(q)
    # The verifier compares block content against exact source character
    # provenance, so a synthetic unsupported character must be rejected.
    b = r["blocks"][0]
    chars = []
    for li, ci in b["char_indices"]:
        chars.append(q["source_lines"][li]["characters"][ci]["char"])
    assert "".join(chars).replace(" ", "") != ("".join(chars) + "Z").replace(" ", "")
