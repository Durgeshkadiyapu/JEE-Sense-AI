"""Locate literal instructions in the source stem, never infer answers from OCR."""

import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import pymupdf

from app.api.v1.endpoints import mock, student

RULES = [
    ("negative", r"incorrect|false|except|not|wrong|untrue"),
    ("rounding", r"nearest|decimal|rounded|rounding|significant"),
    ("matching", r"match|matching"),
    ("claims", r"assertion|statements?|reason"),
    ("extreme", r"smallest|largest|greatest|least|maximum|minimum|highest|lowest"),
    ("ratio", r"ratio|fraction|percentage|percent"),
    ("count", r"number|many|count"),
    ("change", r"decrease[ds]?|increase[ds]?|doubled|halved|difference|changes?"),
    ("ordering", r"order|sequence|arrange|increasing|decreasing"),
    ("figure", r"graph|figure|diagram|circuit|plot|curve|shown"),
    ("constraint", r"only|constant|equal|fixed|positive|negative|integer|distinct|respectively"),
]


def locate(row, words):
    x, y, x1, y1 = row["question_pixels"]
    target = student.verified_layout(row).get("options", [])
    bottom = min([y + box[1] for box in target] or [y1])
    tokens = []
    for left, top, right, end, raw, *_ in words:
        if not (x <= 2 * left < 2 * right <= x1 and y <= 2 * top < 2 * end <= bottom + 1):
            continue
        word = raw.strip(".,:?!()[]")
        if not re.fullmatch("[a-zA-Z]{2,18}", word):
            continue
        a, b = round(2 * left) - x, round(2 * top) - y
        box = [a, b, round(2 * right) - x - a, min(y1, round(2 * end)) - y - b]
        if min(box[2:]) >= 6:
            tokens.append((word, box))
    for category, pattern in RULES:
        for word, rect in tokens:
            if re.fullmatch(pattern, word, re.IGNORECASE):
                return {"kind": category, "text": word, "region": rect}
    return None


def main():
    by_paper = defaultdict(list)
    for r in mock.catalog().values():
        by_paper[r["paper"]].append(r)
    cues = {}
    for name, group in by_paper.items():
        path = Path("data/papers") / name
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        pages = {}
        with pymupdf.open(path) as doc:
            for r in group:
                if digest != r["paper_sha256"]:
                    raise ValueError(name)
                page = r["page"] - 1
                if page not in pages:
                    pages[page] = doc[page].get_text("words")
                cue = locate(r, pages[page])
                if cue:
                    cues[r["record_id"]] = dict(**cue, image=r["pixel_sha256"], paper=digest)
    print(len(cues), Counter(v["kind"] for v in cues.values()))
    dest = Path(mock.__file__).with_name("tutor_cues.json")
    dest.write_text(json.dumps(cues, separators=(",", ":")), "utf8")


if __name__ == "__main__":
    main()
