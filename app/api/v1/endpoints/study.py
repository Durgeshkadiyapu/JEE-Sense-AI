"""Local study assistant. Responses are projections of checked evidence."""
import re
from contextlib import closing

from fastapi import HTTPException
from pydantic import BaseModel, Field

from . import library_search, performance, revision


class Request(BaseModel):
    question: str = Field(min_length=1, max_length=240)


def guard(db, owner):
    from . import simulator
    if simulator.active(db, owner):
        raise HTTPException(409, "Study help is paused during your timed exam.")


def plan(db, owner):
    pending = [t for t in revision.queue(db, owner) if t["available"] and t["score"] is None]
    steps = []
    for ready, limit in ((True, 3), (False, 3)):
        group = [t for t in pending if t["ready"] == ready]
        for t in group[:limit]:
            steps.append({k: t[k] for k in ("source", "rid", "chapter", "day", "ready",
                                             "due", "child", "reason")})
    return dict(kind="plan", steps=steps, pending=len(pending))


def weakness(db, owner):
    from . import mock
    report = performance.summarize(db, owner, 0, mock.SUBJECTS)
    rows = [dict(chapter=c["name"], subject=c["subject"], id=c["id"], correct=c["first_correct"],
                 total=c["first_correct"] + c["first_wrong"], status=c["status"])
            for c in report["chapters"] if c["first_correct"] + c["first_wrong"]]
    return dict(kind="weak", chapters=rows[:5], minimum=report["minimum"], threshold=report["threshold"])


FILLER = set("please me give show get suggest recommend want need some top best practice practise "
             "past paper pyq previous year jee main example my can you help problem related topic "
             "chapter list more important most revision revise".split())


def retrieve(question):
    from . import mock
    exact = re.fullmatch(r"([a-f0-9]{16})-q(\d{3})", question)
    exact = exact or re.fullmatch(r"sense-original-v[12]-[pmc]\d{2,3}", question)
    years = set(re.findall(r"\b20[0-9]{2}\b", question))
    subjects = [s for s in mock.SUBJECTS if re.search(r"\b"+s.lower()+r"\b", question)]
    if len(years) > 1 or len(subjects) > 1:
        return dict(kind="clarify")
    year = next(iter(years), "")
    subject = next(iter(subjects), "")
    count = re.search(r"\b(?:top\s+)?(\d{1,2})\s+(?:questions?|pyqs?|problems?)\b", question)
    limit = min(10, max(1, int(count[1]))) if count else 3
    topic = question.replace(year, "").replace(subject.lower(), "")
    topic = re.sub(r"\b(?:top\s+)?\d{1,2}\s+(?:questions?|pyqs?|problems?)\b", "", topic)
    tokens = set(library_search.tokens(topic)) - FILLER
    if not exact and not tokens and not subject:
        return dict(kind="clarify")
    search = question if exact else " ".join(w for w in topic.split()
                if tokens.intersection(library_search.tokens(w)))
    result = mock.library(q=search, subject=subject, year=year, offset=0, limit=30, mode="hybrid", supplemental=True)
    chapter = next((c for c in result["chapters"] if tokens and
                    set(library_search.tokens(c["name"])) == tokens), None)
    if chapter:
        result = mock.library(q=search, subject=subject, year=year, chapter=chapter["id"],
                              offset=0, limit=30, mode="hybrid")
    pool = mock.catalog()
    path = mock.BANK.parent / "records.jsonl"
    index = mock.keyword_index(path, path.stat().st_mtime_ns) if tokens and not exact else {}
    items = []
    for hit in result["items"]:
        rid = hit["record_id"]
        row = pool.get(rid)
        fields = ("paper", "question_number", "subject", "type")
        if not row or any(row[k] != hit[k] for k in fields):
            continue
        if exact and rid.casefold() != question:
            continue
        if tokens and not exact and not chapter:
            words = set(library_search.tokens(index.get(rid, row.get("stem_text", ""))))
            if mock.sealed():
                from app.bank525 import search_table
                words.update(library_search.tokens(" ".join(search_table()[2][rid])))
            if not tokens.issubset(words):
                continue
        try:
            mock.checked_image(row)
        except (OSError, HTTPException):
            continue
        items.append(dict(record_id=rid, **{k: row[k] for k in fields}))
        if len(items) == limit:
            break
    return dict(kind="sources", items=items, mode=result["search_mode"])


def answer(question, owner):
    from . import mock
    q = " ".join(question.casefold().split()).rstrip("?.!")
    with closing(mock.attempts(owner)) as db:
        guard(db, owner)
        if re.search(r"\b(weak\w*(?!\w|\s+(acid|base|electrolyte|force))|performance|struggling|accuracy|mistakes?)\b", q):
            response = weakness(db, owner)
        elif re.search(r"\b(plan|due|schedule|revision|revise (next|today|tomorrow)|study (next|today|tomorrow)|should i (study|revise))\b", q):
            response = plan(db, owner)
        elif re.search(r"\b(questions?|pyqs?|problems?) (on|about|from)\b", q) or q == "solutions":
            response = retrieve(q)
        elif re.search(r"\b(answers?|solutions?|solve|explain|prove|predict)\b", q):
            response = dict(kind="clarify")
        else:
            response = retrieve(q)
    # Recheck with a new snapshot after potentially slow inference.
    with closing(mock.attempts(owner)) as db:
        guard(db, owner)
    return response

