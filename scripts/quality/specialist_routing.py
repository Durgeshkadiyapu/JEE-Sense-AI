from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from sense_ai.extraction.specialist_router import route


def norm(s):
    s = re.sub(r"[^a-z0-9]+", "", str(s).lower())
    return s


def load_rev(folder):
    out = {}
    for p in folder.glob("*/questions.json"):
        x = json.loads(p.read_text(encoding="utf-8"))
        name = p.parent.name
        # source filename is in manifest when available; otherwise directory name
        fn = (
            x.get("source", {}).get("sha256")
            or x.get("document", {}).get("source_filename")
            or name
        )
        for q in x.get("questions", []):
            out[(norm(fn), int(q.get("question_number", q.get("q", 0))))] = q
    return out


def load_v18(folder):
    out = {}
    for p in folder.glob("*/questions_v18.json"):
        x = json.loads(p.read_text(encoding="utf-8"))
        fn = x.get("document", {}).get("sha256") or x.get("document", {}).get("source_filename", "")
        for q in x.get("questions", []):
            out[(norm(fn), int(q.get("question_number", q.get("q", 0))))] = q
    return out


def load_final(folder):
    out = {}
    for p in folder.glob("*/questions.json"):
        x = json.loads(p.read_text(encoding="utf-8"))
        fn = x.get("document", {}).get("sha256") or x.get("document", {}).get("source_filename", "")
        for q in x.get("questions", []):
            out[(norm(fn), int(q.get("question_number", q.get("q", 0))))] = q
    return out


def main():
    parser = argparse.ArgumentParser(description="Compare extraction strategies on aligned papers")
    for arg in ("revision", "baseline", "final", "out"):
        parser.add_argument("--" + arg, required=True, type=Path)
    args = parser.parse_args()
    rev, v18, fin = load_rev(args.revision), load_v18(args.baseline), load_final(args.final)
    if not rev or not v18 or not fin:
        parser.error("Supply populated revision, baseline and final extraction folders")
    OUT = args.out
    rows = []
    for key, r in sorted(rev.items()):
        v = v18.get(key)
        f = fin.get(key)
        d = route(r, v, f)
        rows.append(
            {
                "file_key": key[0],
                "q": key[1],
                "specialist": d.specialist,
                "confidence": d.confidence,
                "reasons": list(d.reasons),
                "canonical_mutation_allowed": False,
                "rev26_question": r.get("question", ""),
                "v18_question": (v or {}).get("question", ""),
                "final_question": (f or {}).get("question", ""),
            }
        )
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "specialist_routes.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    from collections import Counter

    c = Counter(x["specialist"] for x in rows)
    rc = Counter()
    for x in rows:
        for r in x["reasons"]:
            rc[r] += 1
    summary = {
        "questions": len(rows),
        "specialist_counts": dict(c),
        "reason_counts": dict(rc),
        "canonical_changes": 0,
        "canonical_mutation_allowed_count": 0,
        "missing_v18": sum(not v18.get((x["file_key"], x["q"])) for x in rows),
    }
    (OUT / "specialist_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
