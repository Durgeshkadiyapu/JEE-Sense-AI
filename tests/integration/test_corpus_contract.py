from __future__ import annotations

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
CORPUS = ROOT / "tests" / "fixtures" / "corpus_manifest.json"


@pytest.mark.skipif(not CORPUS.exists(), reason="corpus fixture not included in source package")
def test_manifest_is_well_formed() -> None:
    rows = json.loads(CORPUS.read_text(encoding="utf-8"))
    assert len(rows) == 10
    assert sum(x["pages"] for x in rows) == 144
    assert sum(x["questions"] for x in rows) == 840
