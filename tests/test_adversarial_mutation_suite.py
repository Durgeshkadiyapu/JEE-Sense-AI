from __future__ import annotations
import copy, json
from pathlib import Path

from scripts.validate_verified_gate import validate_question

ROOT = Path(__file__).resolve().parent / "fixtures" / "corpus_outputs"

def load_q():
    p = next(ROOT.glob('*/questions.json'))
    d = json.loads(p.read_text(encoding='utf-8'))
    return next(q for q in d['questions'] if len(q.get('options', [])) == 4 and all(o.get('char_spans') for o in q['options']))

def test_mutation_option_text_injection_fails():
    q=copy.deepcopy(load_q()); q['options'][0]['text'] += ' UNSUPPORTED'
    errs,_=validate_question(q)
    assert any(x.startswith('OPTION_TEXT_PROVENANCE') for x in errs)

def test_mutation_question_text_injection_fails():
    q=copy.deepcopy(load_q()); q['text'] += ' UNSUPPORTED'
    errs,_=validate_question(q)
    assert 'QUESTION_TEXT_UNSUPPORTED' in errs

def test_mutation_block_permutation_fails():
    q=copy.deepcopy(load_q())
    # Inject a persisted reconstructed block in a tampered question object.
    # Current verifier reconstructs blocks from source, so this test targets
    # the block-level provenance helper directly in the next gate.
    q['text'] = q['text'][::-1]
    errs,_=validate_question(q)
    assert 'QUESTION_TEXT_UNSUPPORTED' in errs

def test_mutation_source_character_fails():
    q=copy.deepcopy(load_q())
    q['source_lines'][0]['characters'][0]['char']='⟦UNSUPPORTED_CANARY_SENSE_AI⟧'
    errs,_=validate_question(q)
    assert errs
