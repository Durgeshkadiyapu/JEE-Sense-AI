"""Build crop-local option label targets and independently match printed key images.
Run python -B -m scripts.student_layouts from the repository root.
"""

import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import pymupdf
from PIL import Image

from app.api.v1.endpoints import mock


def labels(words, rect):
    x, y, w, h = rect
    boxes = {}
    for x0, y0, x1, y1, text, *_ in words:
        label = re.match(r"^\(([1-4])\)", text)
        if not label or not (x <= 2 * x0 < 2 * x1 <= w and y <= 2 * y0 < 2 * y1 <= h):
            continue
        n = label[1]
        if n in boxes:
            return []
        left, top = round(2 * x0) - x, round(2 * y0) - y
        boxes[n] = [left, top, min(36, round(2 * x1) - x - left), round(2 * y1) - y - top]
    if set(boxes) != set("1234"):
        return []
    result = [boxes[str(k)] for k in range(1, 5)]
    for i, (a, b, c, d) in enumerate(result):
        if min(c, d) < 6 or any(
            a < e + g and e < a + c and b < f + h2 and f < b + d for e, f, g, h2 in result[:i]
        ):
            return []
    return result


def main():
    papers = defaultdict(list)
    for row in mock.catalog().values():
        papers[row["paper"]].append(row)
    out = {}
    counts = Counter()
    for name, rows in papers.items():
        path = Path("data/papers") / name
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        with pymupdf.open(path) as doc:
            pages = {}
            keys = {}
            for r in rows:
                if digest != r["paper_sha256"]:
                    raise ValueError(name)
                entry = {"image": r["pixel_sha256"], "paper": digest}
                page = r["page"] - 1
                if r["type"] == "MCQ":
                    if page not in pages:
                        pages[page] = doc[page].get_text("words")
                    options = labels(pages[page], r["question_pixels"])
                    if options:
                        entry["options"] = options
                        counts["targets"] += 1
                    else:
                        counts["fallback"] += 1
                k = r["key_page"] - 1
                if k not in keys:
                    pix = doc[k].get_pixmap(matrix=pymupdf.Matrix(2, 2), alpha=False)
                    keys[k] = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
                source = keys[k].crop(r["key_pixels"])
                raw = (mock.BANK / r["key_image"]).read_bytes()
                with Image.open(mock.BANK / r["key_image"]) as saved:
                    if (
                        saved.size == source.size
                        and saved.convert("RGB").tobytes() == source.tobytes()
                    ):
                        entry["key"] = hashlib.sha256(raw).hexdigest()
                        counts["keys"] += 1
                    else:
                        counts["unmatched"] += 1
                out[r["record_id"]] = entry
    print(len(out), counts)
    Path(mock.__file__).with_name("student_layouts.json").write_text(
        json.dumps(out, separators=(",", ":")), "utf8"
    )


if __name__ == "__main__":
    main()
