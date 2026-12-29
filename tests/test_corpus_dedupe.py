from pathlib import Path
import os
import pytest
from scripts.extract_corpus import content_fingerprint


def test_duplicate_mathongo_papers_have_same_content_fingerprint():
    root = Path(os.environ.get('SENSE_TEST_CORPUS', Path(__file__).parent / 'fixtures' / 'corpus_outputs'))
    a = root / 'JEE Main 2025 (22 Jan Shift 1) Previous Year Paper with Answer Keys - MathonGo(2).pdf'
    b = root / 'JEE Main 2025 (22 Jan Shift 1) Previous Year Paper with Answer Keys - MathonGo(4).pdf'
    if not (a.exists() and b.exists()):
        pytest.skip("duplicate PDF fixture not present; set SENSE_TEST_CORPUS to the corpus fixture root")
    assert content_fingerprint(a) == content_fingerprint(b)
