"""Offline export of within-subject chapter statistics for the Original 525 edition."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE_SHA = "be1654c6ccdf3686b155dce112eb6b3b71cbc5811674fcf647fe1c417e49771b"
YEARS = list(range(2020, 2027))
LATEST_WEIGHT = 0.25


def summarize(counts, chapters):
    """One vote per year before the recency blend. IDs index the fixed source columns."""
    ids = set(range(1, len(chapters) + 1))
    if (set(chapters) != ids or not counts or
            any(len(row) != len(ids) or any(type(n) is not int or n < 0 for n in row)
                for row in counts)):
        raise ValueError("Expected a non-negative count per year and chapter")
    groups = defaultdict(list)
    for cid, (subject, _) in chapters.items():
        groups[subject].append(cid)
    items = []
    for subject, group in sorted(groups.items()):
        totals = [sum(row[c - 1] for c in group) for row in counts]
        if min(totals) == 0:
            raise ValueError("A year is missing an entire subject")
        scores = {}
        for cid in group:
            shares = [row[cid - 1] / total for row, total in zip(counts, totals)]
            scores[cid] = ((1 - LATEST_WEIGHT) * (sum(shares) / len(shares))
                           + LATEST_WEIGHT * shares[-1])
        for cid in sorted(group, key=lambda c: (-scores[c], c)):
            items.append(dict(chapter_id=cid, subject=subject, name=chapters[cid][1],
                              records=sum(row[cid - 1] for row in counts), score=scores[cid],
                              rank=1 + sum(score > scores[cid] for score in scores.values())))
    return items


def export(source):
    raw = source.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SOURCE_SHA:
        raise ValueError("Unrecognized aggregate input")
    data = json.loads(raw)
    seed = json.loads((ROOT / "scripts/syllabus_seed.json").read_bytes())
    subjects = {s["id"]: s["name"] for s in seed["subjects"]}
    chapters = {c["id"]: (subjects[c["subject_id"]], c["name"]) for c in seed["chapters"]}
    if (data["years"] != YEARS or data["method"] != "recent-1-0.25" or
            len(data["counts"]) != len(YEARS) or len(chapters) != 54):
        raise ValueError("Unexpected chapter model or syllabus")
    items = summarize(data["counts"], chapters)
    summary = dict(method="Yearly subject shares with a 25% latest-year blend",
                   period="2020–2026", records=sum(r["records"] for r in items),
                   scope="Historical sample. Compare ranks within a subject only. Exam coverage varies.",
                   items=items)
    return (json.dumps(summary, ensure_ascii=False, indent=2) + "\n").encode("utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Local frozen source_counts.json")
    parser.add_argument("--output", type=Path, default=ROOT / "app/original525/importance.json")
    args = parser.parse_args()
    payload = export(args.source)
    args.output.write_bytes(payload)
    print("Chapter summary SHA-256", hashlib.sha256(payload).hexdigest())
