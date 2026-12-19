from __future__ import annotations

import re
from typing import Any

import fitz


_ENTRY = re.compile(r"(?<!\d)(\d{1,3})\.\s*\(([^)]+)\)")


def extract_answer_key(doc: fitz.Document, first_page_after_questions: int, expected_count: int) -> dict[str, Any]:
    """Extract the printed answer key as a separate, non-authoritative artifact."""
    text_parts = []
    pages: list[int] = []
    for page_no in range(first_page_after_questions, len(doc) + 1):
        text = doc[page_no - 1].get_text("text")
        if "ANSWER KEYS" in text.upper():
            text_parts.append(text)
            pages.append(page_no)
    text = "\n".join(text_parts)
    entries = []
    for m in _ENTRY.finditer(text):
        q = int(m.group(1))
        if 1 <= q <= expected_count:
            entries.append({"question_number": q, "answer": m.group(2).strip()})
    # Keep the first occurrence of each question and require a contiguous key.
    by_q = {}
    for e in entries:
        by_q.setdefault(e["question_number"], e)
    ordered = [by_q[q] for q in range(1, expected_count + 1) if q in by_q]
    return {"pages": pages, "count": len(ordered), "entries": ordered, "complete": len(ordered) == expected_count}
