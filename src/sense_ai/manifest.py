"""Source manifest: SHA-256 -> exam identity. The PDF bytes (SHA-256) are the identity; the
filename is only a hint. Identity is parsed from the page-1 header, with a filename fallback."""
from __future__ import annotations

import hashlib
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

import fitz

MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
_HDR = re.compile(r"(?P<year>(?:19|20)\d\d)\s*\(?\s*(?P<day>\d{1,2})\s+(?P<mon>[A-Za-z]{3})[a-z]*\s+Shift\s*(?P<shift>\d)\s*\)?")
_YEAR = re.compile(r"(?<!\d)((?:19|20)\d\d)(?!\d)")


@dataclass
class ExamIdentity:
    year: int | None = None
    month: int | None = None
    day: int | None = None
    shift: int | None = None
    exam_id: str | None = None
    identity_status: str = "UNKNOWN"  # FULL | YEAR_ONLY | UNKNOWN
    identity_source: str = "none"  # page1_header | filename | none


@dataclass
class SourceRecord:
    sha256: str
    filenames: list[str]
    bytes: int
    pages: int
    identity: ExamIdentity
    content_fingerprint: str = ""
    duplicate_of: str | None = None
    notes: list[str] = field(default_factory=list)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _from_match(m: re.Match, source: str) -> ExamIdentity:
    year, day, shift = int(m["year"]), int(m["day"]), int(m["shift"])
    mon = MONTHS.get(m["mon"].lower()[:3])
    if not mon:
        return ExamIdentity(year=year, exam_id=f"JEEMAIN-{year}", identity_status="YEAR_ONLY", identity_source=source)
    return ExamIdentity(year, mon, day, shift, f"JEEMAIN-{year}-{mon:02d}-{day:02d}-S{shift}", "FULL", source)


def parse_identity(page1_text: str, filename: str) -> ExamIdentity:
    # header first (it is part of the source bytes), filename second
    head = " ".join((page1_text or "").split())
    m = _HDR.search(head)
    if m:
        return _from_match(m, "page1_header")
    m = _HDR.search(filename.replace("_", " "))
    if m:
        return _from_match(m, "filename")
    y = _YEAR.search(head) or _YEAR.search(filename)
    if y:
        return ExamIdentity(year=int(y.group(1)), exam_id=f"JEEMAIN-{y.group(1)}", identity_status="YEAR_ONLY",
                            identity_source="page1_header" if _YEAR.search(head) else "filename")
    return ExamIdentity()


def page_header_text(page, top_pt: float = 90.0) -> str:
    """Text in the top band of the page, by position (PyMuPDF may emit headers last in reading order)."""
    blocks = [b for b in page.get_text("blocks") if b[6] == 0 and b[1] < top_pt]
    blocks.sort(key=lambda b: (round(b[1]), b[0]))
    return " ".join(b[4].strip() for b in blocks)


def content_fingerprint(path: Path) -> str:
    """Rendered-content fingerprint (low-res page render). Detects re-saved copies with different bytes."""
    h = hashlib.sha256()
    with fitz.open(path) as doc:
        h.update(str(len(doc)).encode())
        for page in doc:
            h.update(f"{page.rect.width:.3f},{page.rect.height:.3f}".encode())
            h.update(page.get_pixmap(matrix=fitz.Matrix(0.5, 0.5), alpha=False).samples)
    return h.hexdigest()


def build_manifest(pdf_dir: Path, with_fingerprint: bool = True) -> list[SourceRecord]:
    by_sha: dict[str, SourceRecord] = {}
    by_fp: dict[str, str] = {}
    for pdf in sorted(Path(pdf_dir).rglob("*.pdf")):
        sha = sha256_file(pdf)
        if sha in by_sha:
            by_sha[sha].filenames.append(pdf.name)
            by_sha[sha].notes.append("duplicate bytes (same SHA-256)")
            continue
        with fitz.open(pdf) as doc:
            n, p1 = len(doc), (page_header_text(doc[0]) if len(doc) else "")
        rec = SourceRecord(sha, [pdf.name], pdf.stat().st_size, n, parse_identity(p1, pdf.name))
        if with_fingerprint:
            rec.content_fingerprint = content_fingerprint(pdf)
            if rec.content_fingerprint in by_fp:
                rec.duplicate_of = by_fp[rec.content_fingerprint]
                rec.notes.append("same rendered content as another PDF (different bytes)")
            else:
                by_fp[rec.content_fingerprint] = sha
        if rec.identity.identity_status != "FULL":
            rec.notes.append(f"exam identity {rec.identity.identity_status}: needs manual confirmation")
        by_sha[sha] = rec
    return list(by_sha.values())


def manifest_to_dicts(records: list[SourceRecord]) -> list[dict]:
    return [asdict(r) for r in records]
