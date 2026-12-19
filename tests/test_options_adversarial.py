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

ROOT = Path(__file__).resolve().parents[1]
CORPUS = Path(__file__).resolve().parent / "fixtures" / "corpus_outputs"

def _load(paper, n):
    target = _resolve_paper(CORPUS, paper)
    d = json.loads((target / "questions.json").read_text(encoding="utf-8"))
    return next(q for q in d["questions"] if q["question_number"] == n)

def test_parenthetical_numbers_in_stem_are_not_option_markers():
    q=_load('JEE Main 2025 (22 Jan Shift 2) Previous Year Paper with Answer Keys - MathonGo',41)
    assert [o['text'] for o in q['options']]==['4 m/s','2 m/s','6 m/s','8 m/s']
    assert 'A tube of length' not in q['options'][0]['text']

def test_same_row_options_are_separated():
    q=_load('JEE Main 2025 (23 Jan Shift 1) Previous Year Paper with Answer Keys - MathonGo',65)
    assert q['options'][0]['text']=='PH3 shows lower proton affinity than NH3 .'
    assert q['options'][1]['text'].startswith('SO2')
    assert 'SO2' not in q['options'][0]['text']
    assert 'NO2' not in q['options'][2]['text']

def test_fraction_like_options_do_not_merge():
    q=_load('JEE Main 2024 (30 Jan Shift 2) Previous Year Paper with Answer Keys - MathonGo',8)
    assert len(q['options'])==4
    assert all('process' in o['text'] for o in q['options'])
    assert q['options'][0]['text'] != q['options'][1]['text']
    assert q['options'][2]['text'] != q['options'][3]['text']

def test_diagram_labels_are_not_promoted_to_prose():
    q=_load('JEE Main 2025 (22 Jan Shift 1) Previous Year Paper with Answer Keys - MathonGo(2)',31)
    assert 'diagram' not in q['text'].lower() or q['visual']['images']
    # Labels belonging to the embedded figure are retained in source_lines,
    # but must not be duplicated as ordinary prose tokens.
    assert q['visual']['images']
    assert '\n[O]\n' in q['text']
    assert '\n[l]\n' in q['text']
    assert '\n[v0]\n' in q['text']
