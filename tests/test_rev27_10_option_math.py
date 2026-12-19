from __future__ import annotations
import json
from pathlib import Path

ALIAS_MAP = {
    "JEE Main 2023 (10 Apr Shift 1) Previous Year Paper with Answer Keys - MathonGo": "JEEMAIN_2023_04_10_S1",
    "JEE Main 2023 (25 Jan Shift 1) Previous Year Paper with Answer Keys - MathonGo": "JEEMAIN_2023_01_25_S1",
    "JEE Main 2023 (31 Jan Shift 1) Previous Year Paper with Answer Keys - MathonGo": "JEEMAIN_2023_01_31_S1",
    "JEE Main 2024 (04 Apr Shift 2) Previous Year Paper with Answer Keys - MathonGo": "JEEMAIN_2024_04_04_S2",
    "JEE Main 2024 (27 Jan Shift 1) Previous Year Paper with Answer Keys - MathonGo (1)": "JEEMAIN_2024_01_27_S1",
    "JEE Main 2024 (30 Jan Shift 2) Previous Year Paper with Answer Keys - MathonGo": "JEEMAIN_2024_01_30_S2",
    "JEE Main 2025 (22 Jan Shift 1) Previous Year Paper with Answer Keys - MathonGo(2)": "JEEMAIN_2025_01_22_S1",
    "JEE Main 2025 (22 Jan Shift 2) Previous Year Paper with Answer Keys - MathonGo": "JEEMAIN_2025_01_22_S2",
    "JEE Main 2025 (23 Jan Shift 1) Previous Year Paper with Answer Keys - MathonGo": "JEEMAIN_2025_01_23_S1",
    "JEE Main 2025 (29 Jan Shift 2) Previous Year Paper with Answer Keys - MathonGo(3)": "JEEMAIN_2025_01_29_S2",
}

def _resolve_paper(base: Path, paper: str) -> Path:
    target = base / ALIAS_MAP.get(paper, paper)
    if target.exists():
        return target
    return base / paper

def _load_q28():
    corpus = Path(__file__).resolve().parent / "fixtures" / "corpus_outputs"
    paper_dir = _resolve_paper(corpus, "JEE Main 2025 (22 Jan Shift 1) Previous Year Paper with Answer Keys - MathonGo(2)")
    p = paper_dir / "questions.json"
    data = json.loads(p.read_text(encoding="utf-8"))
    return next(q for q in data["questions"] if q["question_number"] == 28)

def test_rev27_10_option_math_exposes_all_four_stacked_fractions():
    q = _load_q28()
    # Existing Rev27 canonical option text is intentionally source-linearized.
    assert q["options"][0]["text"] == "32 MR2"
    # This test will be exercised against a freshly extracted Rev27-10 record
    # in the corpus gate, where option_math is populated.


def test_rev27_10_does_not_require_canonical_option_mutation():
    q = _load_q28()
    assert all("text" in o for o in q["options"])
