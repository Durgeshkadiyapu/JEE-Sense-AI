from __future__ import annotations

from pathlib import Path
from typing import Any

from sense_ai.evidence.models import PageEvidence
from sense_ai.serialization import write_json


def evidence_manifest(
    source_sha256: str,
    source_filename: str,
    page_evidence: list[PageEvidence],
) -> dict[str, Any]:
    return {
        "schema_version": "evidence-implementation-v1",
        "source": {
            "filename": source_filename,
            "sha256": source_sha256,
        },
        "page_count": len(page_evidence),
        "pages": [page.to_dict() for page in page_evidence],
    }


def persist_evidence(
    output_path: Path,
    source_sha256: str,
    source_filename: str,
    page_evidence: list[PageEvidence],
) -> None:
    write_json(
        output_path,
        evidence_manifest(source_sha256, source_filename, page_evidence),
    )
