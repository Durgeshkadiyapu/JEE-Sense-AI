"""Student page APIs. Keep answer-bearing responses separate from public catalog data."""

import hashlib
import json
import random
from collections import Counter, defaultdict
from contextlib import closing, contextmanager
from datetime import datetime
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from app.db import student_data as docs

from . import coaching, hybrid, performance, revision, simulator, study

router = APIRouter()


def student_owner(request: Request, response: Response):
    return mock.guest(request, response)


Owner = Depends(student_owner)
Subject = Literal["Physics", "Chemistry", "Mathematics"]
GUIDES = json.loads(Path(__file__).with_name("question_guides.json").read_text("utf8"))
IMPORTANCE = json.loads(Path(__file__).with_name("importance_snapshot.json").read_text("utf8"))
rng = random.SystemRandom()
LAYOUT_FILE = Path(__file__).with_name("student_layouts.json")
LAYOUTS = json.loads(LAYOUT_FILE.read_text("utf8")) if LAYOUT_FILE.is_file() else {}


def verified_layout(row):
    layout = LAYOUTS.get(row["record_id"], {})
    if layout and (layout["paper"], layout["image"]) == (
        row.get("paper_sha256"),
        row.get("pixel_sha256"),
    ):
        return layout
    return {}


def geometry(row):
    layout = verified_layout(row)
    x, y, right, bottom = row.get("question_pixels", [0] * 4)
    return {
        "size": [right - x, bottom - y],
        "options": layout.get("options", []),
        "key_image_available": bool(layout.get("key")),
    }


@router.get("/library/{rid}/layout")
def layout(rid: str):
    row = mock.approved_question(rid)
    mock.checked_image(row)
    return geometry(row)


@router.get("/attempt/{token}/key/{rid}")
def printed_key(token: str, rid: str, owner: str = Owner):
    with transaction(owner) as db:
        row, result, _ = attempt_question(db, owner, token, rid)
        if not result:
            raise HTTPException(409, "Submit your attempt first.")
        expected = verified_layout(row).get("key")
        if not expected:
            raise HTTPException(404, "No matching key image.")
        try:
            raw = (mock.BANK / row["key_image"]).read_bytes()
        except OSError:
            raise HTTPException(404, "Key image unavailable.") from None
        if hashlib.sha256(raw).hexdigest() != expected:
            raise HTTPException(409, "Key image changed. Review required.")
        return Response(raw, media_type="image/png", headers={"Cache-Control": "private, no-store"})


@contextmanager
def transaction(owner, write=False):
    with closing(mock.attempts(owner)) as db, db:
        db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        yield db


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, strict=True)


class Profile(Strict):
    display_name: str = Field(default="", max_length=64)
    preferred_name: str = Field(default="", max_length=32)
    target_year: int | None = Field(default=None, ge=2024, le=2100)
    target_score: int | None = Field(default=None, ge=1, le=300)
    level: Literal["11", "12", "dropper", "other"] | None = None
    subjects: list[Subject] = Field(
        default_factory=lambda: list(mock.SUBJECTS), min_length=1, max_length=3
    )
    minutes: int = Field(default=15, ge=5, le=240)
    theme: Literal["light", "mint", "dark", "system"] = "mint"
    reduced_motion: bool = False
    text_scale: int = Field(default=100, ge=80, le=200)
    onboarded: bool = False


class ProfileEdit(Profile):
    version: int = Field(ge=0)


def profile(db, owner):
    values, version = docs.read(db, owner, "profile", "me")
    return dict(version=version, **Profile(**values).model_dump())


def plan(p):
    n = p["minutes"] * 2 // 5
    subjects = p["subjects"]
    return {s: n // len(subjects) + int(i < n % len(subjects)) for i, s in enumerate(subjects)}


@router.get("/profile")
def get_profile(response: Response, owner: str = Owner):
    response.headers["X-JEE-Themes"] = "light mint dark system"
    with transaction(owner) as db:
        return profile(db, owner)


@router.put("/profile")
def save_profile(body: ProfileEdit, owner: str = Owner):
    if len(set(body.subjects)) != len(body.subjects):
        raise HTTPException(422, "Choose each subject once.")
    with transaction(owner, True) as db:
        return docs.write(
            db, owner, "profile", "me", body.version, body.model_dump(exclude={"version"})
        )


def guide(row):
    item = GUIDES.get(row["record_id"])
    if item and all(
        row.get(k) == item[k] for k in ("paper_sha256", "pixel_sha256", "printed_answer")
    ):
        return item


def meta(row, labels):
    return {
        "record_id": row["record_id"],
        "paper": row["paper"],
        "question_number": row["question_number"],
        "subject": row["subject"],
        "type": row["type"],
        "chapter_id": labels.get(row["record_id"]),
        "worked": bool(revision.worked_solution(row)),
        "guided": bool(guide(row)),
    }


@router.get("/overview")
def overview():
    pool, chapters, labels = revision.context()
    counts = defaultdict(Counter)
    distinct = set()
    years = Counter()
    subjects = Counter()
    solutions = guided = 0
    for rid, r in pool.items():
        year = r["paper"][8:12]
        years[year] += 1
        subjects[r["subject"]] += 1
        if rid in labels:
            counts[labels[rid]][year] += 1
        distinct.add(r["pixel_sha256"])
        solutions += bool(revision.worked_solution(r))
        guided += bool(guide(r))
    reviewed = hybrid.reviewed_ids(pool)
    _, all_topics, all_labels = mock.study_context(pool)
    return {
        "records": len(pool),
        "distinct_images": len(distinct),
        "option_targets": sum(bool(verified_layout(r).get("options")) for r in pool.values()),
        "key_images": sum(bool(verified_layout(r).get("key")) for r in pool.values()),
        "verified_chapters": len(labels),
        "topic_labeled": len(all_labels),
        "supplemental_records": len(all_labels) - len(labels),
        "supplemental_topics": [topic for cid, topic in all_topics.items() if cid >= 101],
        "reading_cues": sum(bool(coaching.cue_for(row)) for row in pool.values()),
        "years": years,
        "subjects": subjects,
        "worked": solutions + len(reviewed),
        "local_reviewed": len(reviewed),
        "guided": guided,
        "chapters": [dict(**c, years=counts[cid]) for cid, c in chapters.items()],
        "historical_importance": IMPORTANCE,
    }


@router.get("/dashboard")
def dashboard(owner: str = Owner):
    with transaction(owner) as db:
        p = profile(db, owner)
        report = performance.summarize(db, owner, 30, mock.SUBJECTS)
        pending = [t for t in revision.queue(db, owner) if t["score"] is None and t["available"]]
        bookmarks = sum(
            json.loads(raw).get("bookmarked", False)
            for (raw,) in db.execute(
                "SELECT payload FROM student_data WHERE owner=? AND bucket='paper'", (owner,)
            )
        )
        last = db.execute(
            """SELECT s.id,t.deadline FROM practice_state s JOIN attempts a ON a.id=s.id
            LEFT JOIN timed_exam t ON t.id=s.id WHERE s.owner=? AND a.result IS NULL
            ORDER BY s.updated DESC,s.rowid DESC LIMIT 1""",
            (owner,),
        ).fetchone()
        return {
            "profile": p,
            "plan": plan(p),
            "performance": report,
            "bookmarks": bookmarks,
            "resume": {"attempt_id": last[0], "deadline": last[1]} if last else None,
            "due": sum(t["ready"] for t in pending),
            "upcoming": pending[:5],
        }


class Paper(Strict):
    bookmarked: bool = False
    note: str = Field(default="", max_length=4000)
    # Stroke points are fractions of the original image, independent of CSS zoom.
    strokes: list[list[list[float]]] = Field(default_factory=list, max_length=200)


class PaperEdit(Paper):
    version: int = Field(ge=0)


def paper_data(db, owner, row):
    saved, version = docs.read(db, owner, "paper", row["record_id"])
    if saved and saved.pop("pixel_sha256") != row["pixel_sha256"]:
        raise HTTPException(409, "This question image has changed.")
    return dict(version=version, **Paper(**saved).model_dump())


@router.get("/papers/{rid}")
def get_paper(rid: str, owner: str = Owner):
    row = mock.approved_question(rid)
    with transaction(owner) as db:
        study.guard(db, owner)
        return paper_data(db, owner, row)


@router.put("/papers/{rid}")
def save_paper(rid: str, body: PaperEdit, owner: str = Owner):
    row = mock.approved_question(rid)
    if sum(map(len, body.strokes)) > 5000 or any(
        not stroke or any(len(pt) != 2 or not all(0 <= v <= 1 for v in pt) for pt in stroke)
        for stroke in body.strokes
    ):
        raise HTTPException(422, "Use up to 5000 normalized x,y points.")
    with transaction(owner, True) as db:
        study.guard(db, owner)
        paper_data(db, owner, row)
        saved = docs.write(
            db,
            owner,
            "paper",
            rid,
            body.version,
            dict(pixel_sha256=row["pixel_sha256"], **body.model_dump(exclude={"version"})),
        )
        saved.pop("pixel_sha256")
        return saved


@router.get("/papers")
def papers(
    bookmarked: bool = True,
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    owner: str = Owner,
):
    pool, _, labels = revision.context()
    items = []
    with transaction(owner) as db:
        study.guard(db, owner)
        for rid, raw, version in db.execute(
            """SELECT item,payload,version FROM student_data
            WHERE owner=? AND bucket='paper' ORDER BY updated DESC,item""",
            (owner,),
        ):
            p = json.loads(raw)
            if rid not in pool or pool[rid]["pixel_sha256"] != p["pixel_sha256"]:
                continue
            if p["bookmarked"] or (not bookmarked and (p["note"] or p["strokes"])):
                items.append(
                    dict(
                        **meta(pool[rid], labels),
                        version=version,
                        bookmarked=p["bookmarked"],
                        note=p["note"],
                        annotated=bool(p["strokes"]),
                    )
                )
    return {"total": len(items), "items": items[offset : offset + limit]}


class Practice(Strict):
    ids: list[str] = Field(default_factory=list, max_length=100)
    subject: Subject | None = None
    chapter: int | None = None
    year: int | None = None
    kind: Literal["MCQ", "NUMERICAL"] | None = None
    count: int = Field(default=10, ge=1, le=100)
    use_plan: bool = False
    unseen: bool = False
    worked: bool = False
    guided: bool = False


@router.post("/practice")
def practice(body: Practice, owner: str = Owner):
    pool, _, labels = mock.study_context() if (body.chapter or 0) >= 101 else revision.context()
    with transaction(owner, True) as db:
        study.guard(db, owner)
        seen = set()
        if body.unseen:
            for (raw,) in db.execute(
                """SELECT a.rows FROM attempts a JOIN practice_state s ON a.id=s.id
                WHERE s.owner=?""",
                (owner,),
            ):
                seen.update(r["pixel_sha256"] for r in json.loads(raw))
        if body.ids and (body.use_plan or len(set(body.ids)) != len(body.ids)):
            raise HTTPException(422, "Choose unique IDs or use your plan.")
        reviewed = hybrid.reviewed_ids(pool) if body.worked else set()
        candidates = []
        ids = body.ids or list(pool)
        if not body.ids:
            rng.shuffle(ids)
        quota = plan(profile(db, owner)) if body.use_plan else None
        if quota and body.subject:
            raise HTTPException(422, "Your plan already specifies subjects.")
        for rid in ids:
            r = pool.get(rid)
            if (
                not r
                or r["pixel_sha256"] in seen
                or (body.subject and body.subject != r["subject"])
                or (body.kind and body.kind != r["type"])
                or (body.year and str(body.year) != r["paper"][8:12])
                or (body.chapter is not None and labels.get(rid) != body.chapter)
                or (body.worked and rid not in reviewed and not revision.worked_solution(r))
                or (body.guided and not guide(r))
                or (quota and not quota.get(r["subject"]))
            ):
                continue
            seen.add(r["pixel_sha256"])
            candidates.append(r)
            if quota:
                quota[r["subject"]] -= 1
            if not body.ids and (
                not any(quota.values()) if quota else len(candidates) == body.count
            ):
                break
        short = any(quota.values()) if quota else len(candidates) != (len(body.ids) or body.count)
        if short:
            raise HTTPException(
                409,
                {
                    "message": "Insufficient distinct eligible questions.",
                    "matched": len(candidates),
                },
            )
        for r in candidates:
            mock.checked_image(r)
        token = mock.insert_attempt(db, candidates, owner)
        return mock.public_attempt(token, candidates)


@router.get("/exams/config")
def exam_config():
    total = len(mock.SUBJECTS) * sum(simulator.QUOTAS.values())
    return {
        "blueprint": simulator.VERSION,
        "seconds": simulator.SECONDS,
        "subjects": mock.SUBJECTS,
        "per_subject": simulator.QUOTAS,
        "questions": total,
        "maximum": 4 * total,
        "marks": {"correct": 4, "incorrect": -1, "skipped": 0},
        "integer_only": True,
    }


def attempt_question(db, owner, token, rid):
    study.guard(db, owner)
    rows, result, _, _ = mock.attempt(db, token, owner)
    row = next((r for r in rows if r["record_id"] == rid), None)
    pool = mock.catalog()
    if (
        not row
        or not revision.matches(row, pool)
        or any(
            row.get(k) != pool[rid].get(k)
            for k in ("paper", "question_number", "question_pixels", "image", "key_image")
        )
    ):
        raise HTTPException(404, "Question unavailable in this attempt.")
    mock.checked_image(row)
    return row, result, pool


def hybrid_solution(row, generate):
    """New inference requires a POST. Reuse never starts the model."""
    original = revision.worked_solution(row)
    if original:
        return {"state": "existing", "explanation": original}
    if not hybrid.eligible(row):
        return {"state": "protected"}
    expected = verified_layout(row).get("key")
    if not expected:
        return {"state": "protected"}
    try:
        raw = (mock.BANK / row["key_image"]).read_bytes()
    except OSError:
        return {"state": "held"}
    if hashlib.sha256(raw).hexdigest() != expected:
        return {"state": "held"}
    return hybrid.start(row) if generate else hybrid.read(row)


@router.post("/attempt/{token}/tutor/{rid}/generate")
def generate_solution(token: str, rid: str, owner: str = Owner):
    with transaction(owner) as db:
        row, result, _ = attempt_question(db, owner, token, rid)
        if not result:
            raise HTTPException(409, "Submit your attempt first.")
        return hybrid_solution(row, True)


@router.get("/attempt/{token}/tutor/{rid}")
def tutor(
    token: str, rid: str, stage: Literal["hint", "steps", "solution"] = "hint", owner: str = Owner
):
    with transaction(owner) as db:
        row, result, pool = attempt_question(db, owner, token, rid)
        if stage == "solution" and not result:
            raise HTTPException(409, "Submit your attempt first.")
        g = guide(row)
        item = hybrid_solution(row, False)
        explanation = item.get("explanation")
        response = {
            "record_id": rid,
            "paper": row["paper"],
            "question_number": row["question_number"],
            "pixel_sha256": row["pixel_sha256"],
            "stage": stage,
            "guided": bool(g),
            "worked": bool(explanation),
        }
        response.update(geometry(row))
        if stage == "solution":
            state = item["state"]
            response.update(
                worked=bool(explanation),
                printed_answer=row["printed_answer"],
                explanation=explanation,
                generation_state=state,
                sources=revision.SOLUTION_CHECKS.get(rid, {}).get("sources", [])
                if explanation
                else [],
                evidence={"existing": "ai_checked", "approved": "reviewed_local_vision"}.get(
                    state, "printed_key_only"
                ),
                explanation_status="available"
                if explanation
                else (
                    "held"
                    if state == "held"
                    or revision.SOLUTION_CHECKS.get(rid, {}).get("status") == "hold"
                    else "unavailable"
                ),
            )
            if state == "approved":
                response["model_digest"] = item["model_digest"]
                response["model"] = item["model"]
            return response
        ctx = mock.study_context(pool)
        material, _ = coaching.material(row, ctx, g, stage)
        response.update(material)
        response["checkpoint_available"] = "checkpoint" in material
        return response


@router.get("/attempt/{token}/tutor/{rid}/related")
def related(token: str, rid: str, owner: str = Owner):
    with transaction(owner) as db:
        row, _, pool = attempt_question(db, owner, token, rid)
        rows, _, _, _ = mock.attempt(db, token, owner)
        excluded = {r["record_id"] for r in rows}
        return {
            "kind": "same_topic_practice",
            "items": coaching.related(row, mock.study_context(pool), excluded),
        }


class Checkpoint(Strict):
    choice: int = Field(ge=0)


@router.post("/attempt/{token}/tutor/{rid}/checkpoint")
def checkpoint(token: str, rid: str, body: Checkpoint, owner: str = Owner):
    with transaction(owner) as db:
        row, _, pool = attempt_question(db, owner, token, rid)
        _, g = coaching.material(row, mock.study_context(pool), guide(row), "hint")
        if not g:
            raise HTTPException(404, "No guided checkpoint.")
        if body.choice >= len(g["choices"]):
            raise HTTPException(422, "Unknown choice.")
        return {"correct": body.choice == g["index"], "reason": g["reason"]}


def summarize_marks(marks):
    counts = Counter(marks)
    answered = counts[4] + counts[-1]
    return {
        "correct": counts[4],
        "wrong": counts[-1],
        "skipped": counts[0],
        "score": sum(marks),
        "maximum": len(marks) * 4,
        "accuracy": round(100 * counts[4] / answered, 2) if answered else None,
    }


@router.get("/attempt/{token}/results")
def results(token: str, owner: str = Owner):
    with transaction(owner) as db:
        study.guard(db, owner)
        rows, result, _, _ = mock.attempt(db, token, owner)
        if not result:
            raise HTTPException(409, "Submit your attempt first.")
        pool, chapters, labels = revision.context()
        subjects = defaultdict(list)
        groups = defaultdict(list)
        items = []
        for row, detail in zip(rows, result["questions"], strict=True):
            rid = row["record_id"]
            valid = bool(revision.matches(row, pool))
            cid = labels.get(rid) if valid else None
            subjects[row["subject"]].append(detail["marks"])
            groups[cid].append(detail["marks"])
            items.append(
                {**detail, "subject": row["subject"], "chapter_id": cid, "available": valid}
            )
        return {
            "attempt_id": token,
            "overall": summarize_marks([r["marks"] for r in items]),
            "subjects": {k: summarize_marks(v) for k, v in subjects.items()},
            "chapters": [
                dict(id=k, name=chapters[k]["name"] if k else None, **summarize_marks(v))
                for k, v in groups.items()
            ],
            "questions": items,
            "exam": result.get("exam"),
        }


class Reflection(Strict):
    version: int = Field(ge=0)
    reason: Literal["concept", "reading", "calculation", "time", "unsure", "other"] | None = None
    note: str = Field(default="", max_length=4000)
    resolved: bool = False


@router.put("/mistakes/{token}/{rid}")
def annotate(token: str, rid: str, body: Reflection, owner: str = Owner):
    with transaction(owner, True) as db:
        study.guard(db, owner)
        mock.attempt(db, token, owner)
        revision.record_reason(db, token, rid, body.reason)
        saved = docs.write(
            db,
            owner,
            "reflection",
            token + "/" + rid,
            body.version,
            {"note": body.note, "resolved": body.resolved},
        )
        return dict(**saved, reason=body.reason)


@router.get("/mistakes")
def notebook(
    subject: Subject | None = None,
    chapter: int | None = None,
    reason: str | None = None,
    resolved: bool | None = None,
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    owner: str = Owner,
):
    with transaction(owner) as db:
        study.guard(db, owner)
        query = """SELECT m.source,m.rid,m.reason,s.updated,d.payload,d.version
        FROM mistakes m JOIN practice_state s ON s.id=m.source
        LEFT JOIN student_data d ON d.owner=s.owner AND d.bucket='reflection' AND d.item=m.source||'/'||m.rid
        WHERE s.owner=? ORDER BY s.updated DESC,s.rowid DESC,m.rid"""
        pool, _, labels = revision.context()
        items = []
        reasons = Counter()
        repeated = Counter()
        for token, rid, why, updated, payload, version in db.execute(query, (owner,)):
            data = json.loads(payload) if payload else {"note": "", "resolved": False}
            row = pool.get(rid)
            if (
                (subject and (not row or row["subject"] != subject))
                or (chapter is not None and labels.get(rid) != chapter)
                or (reason and reason != why)
                or (resolved is not None and data["resolved"] != resolved)
            ):
                continue
            repeated[rid] += 1
            reasons[why or "unclassified"] += 1
            items.append(
                dict(
                    attempt_id=token,
                    record_id=rid,
                    reason=why,
                    submitted=str(updated),
                    question=meta(row, labels) if row else None,
                    version=version or 0,
                    **data,
                )
            )
        page = items[offset : offset + limit]
        for item in page:
            item["occurrences"] = repeated[item["record_id"]]
        return {
            "items": page,
            "total": len(items),
            "reasons": reasons,
            "distinct_records": len(repeated),
            "reason_options": revision.REASONS,
        }


@router.get("/planner")
def planner(owner: str = Owner):
    with transaction(owner) as db:
        tasks = revision.queue(db, owner)
        now = revision.now()
        calendar = defaultdict(Counter)
        for task in tasks:
            date = datetime.fromtimestamp(task["due"], performance.IST).date().isoformat()
            state = (
                "completed"
                if task["score"] is not None
                else "unavailable"
                if not task["available"]
                else "ready"
                if task["ready"]
                else "upcoming"
            )
            calendar[date][state] += 1
            task.update(date=date, status=state)
        return {"now": now, "timezone": "Asia/Kolkata", "calendar": calendar, "tasks": tasks}


@router.get("/history")
def history(
    mode: Literal["exam", "practice", "revision"] | None = None,
    status: Literal["completed", "pending", "expired"] | None = None,
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    owner: str = Owner,
):
    with transaction(owner) as db:
        now = simulator.now()
        stats = (
            "json_array_length(a.rows::json),(a.result::json->>'score')::int"
            if getattr(db, "postgres", False)
            else "json_array_length(a.rows),json_extract(a.result,'$.score')"
        )
        query = f"""SELECT s.id,s.updated,t.deadline,r.day,{stats} FROM practice_state s
            JOIN attempts a ON a.id=s.id LEFT JOIN timed_exam t ON t.id=s.id
            LEFT JOIN review_tasks r ON r.child=s.id
            WHERE s.owner=? ORDER BY s.updated DESC,s.rowid DESC"""
        items = []
        for token, updated, deadline, day, total, score in db.execute(query, (owner,)):
            kind = "exam" if deadline else "revision" if day is not None else "practice"
            state = (
                "completed"
                if score is not None
                else "expired"
                if deadline and deadline <= now
                else "pending"
            )
            if (mode and kind != mode) or (status and state != status):
                continue
            items.append(
                {
                    "attempt_id": token,
                    "mode": kind,
                    "status": state,
                    "score": score,
                    "maximum": total * 4,
                    "total": total,
                    "updated": str(updated),
                    "deadline": deadline,
                    "day": day,
                }
            )
        return {"total": len(items), "items": items[offset : offset + limit]}


class TutorPrompt(Strict):
    question: str = Field(min_length=1, max_length=240)


@router.post("/attempt/{token}/tutor/{rid}/ask")
def ask_tutor(token: str, rid: str, body: TutorPrompt, owner: str = Owner):
    """Dispatch supported help requests. Do not generate unsupported claims."""
    import re

    text = body.question.casefold()

    def asks(pattern):
        return re.search(r"\b(?:" + pattern + r")\b", text)

    focus = re.search(r"\bstep\s*#?([1-9][0-9]?)\b", text)
    if focus:
        result = tutor(token, rid, "solution", owner)
        lines = (result["explanation"] or "").splitlines()
        n = int(focus[1])
        return {
            "kind": "review_step",
            "record_id": rid,
            "number": n,
            "total": len(lines),
            "step": lines[n - 1] if n <= len(lines) else None,
            "evidence": result["evidence"],
            "generation_state": result["generation_state"],
        }
    if asks("similar|related|another|more practice"):
        return related(token, rid, owner)
    if asks("solution|answer|key|solve|derivation|worked|explain my mistake|why.*wrong"):
        generation = generate_solution(token, rid, owner)
        message = tutor(token, rid, "solution", owner)
        if generation["state"] == "busy" and message["generation_state"] == "missing":
            message["generation_state"] = "busy"
        with transaction(owner) as db:
            study.guard(db, owner)
            _, result, _, _ = mock.attempt(db, token, owner)
            detail = next(item for item in result["questions"] if item["record_id"] == rid)
            memo = db.execute(
                "SELECT reason FROM mistakes WHERE source=? AND rid=?", (token, rid)
            ).fetchone()
            message["response"] = detail["response"]
            message["marks"] = detail["marks"]
            message["reflection"] = revision.REASONS.get(memo[0] if memo else None)
        return {"kind": "review", **message}
    if asks("steps?|method|approach|how|walkthrough|strategy|explain"):
        return {"kind": "approach", **tutor(token, rid, "steps", owner)}
    if asks("hint|start|clue|help|stuck|concept|chapter|topic|quiz|checkpoint|focus|highlight"):
        return {"kind": "hint", **tutor(token, rid, "hint", owner)}
    with transaction(owner) as db:
        attempt_question(db, owner, token, rid)
    return {
        "kind": "clarify",
        "supported": ["Hint", "Steps", "Quiz", "Related practice", "Solution after submission"],
    }


from . import mock


# Dashboard V2.1. Keep the original /dashboard contract for older clients.
def _pending_reviews(db, owner):
    return [t for t in revision.queue(db, owner, pending_only=True) if t["available"]]


@router.get("/dashboard/due")
def dashboard_due(owner: str = Owner):
    # Sidebar navigation needs neither answer history nor vector recommendations.
    with transaction(owner) as db:
        return {"dueCount": len({t["rid"] for t in _pending_reviews(db, owner)})}


def _dashboard_state(db, owner):
    from . import recommendations

    pool, chapters, labels = mock.study_context()
    prefs = profile(db, owner)
    recent = defaultdict(list)
    seen = set()
    resume = exam = None
    reserved_retries = set()
    returning = False
    now = simulator.now()
    # Read each snapshot once. Recommendations use creation order, while
    # recent accuracy and resume use last activity with a stable tie-breaker.
    sessions = []
    for token, raw, result, deadline, day, updated, seq in db.execute(
        """SELECT s.id,a.rows,a.result,t.deadline,r.day,s.updated,s.rowid
        FROM practice_state s JOIN attempts a ON a.id=s.id
        LEFT JOIN timed_exam t ON t.id=s.id
        LEFT JOIN review_tasks r ON r.child=s.id
        WHERE s.owner=? ORDER BY s.rowid""", (owner,)
    ):
        sessions.append((json.loads(raw), json.loads(result) if result else None,
                         day, updated, seq, token, deadline))
    for rows, result, _, _, _, token, deadline in sorted(
        sessions, key=lambda s: (s[3], s[4]), reverse=True
    ):
        returning = True
        if deadline:
            status = "Completed" if result else "Expired" if deadline <= now else "In progress"
            if exam is None or status == "In progress":
                exam = dict(id=token, status=status, deadline=deadline)
        if not result and (not deadline or deadline > now) and (not resume or deadline):
            resume = dict(id=token, title="timed mock" if deadline else "practice")
        seen.update(row["pixel_sha256"] for row in rows)
        reserved_retries.update((r["record_id"], *r["retry_of"]) for r in rows if "retry_of" in r)
        if not result:
            continue
        by_id = {r["record_id"]: r for r in rows}
        for answer in reversed(result["questions"]):
            rid = answer["record_id"]
            cid = labels.get(rid)
            if (cid and answer["marks"] and len(recent[cid]) < 5
                    and rid in by_id and revision.matches(by_id[rid], pool)):
                recent[cid].append(answer["marks"] > 0)

    # Retrying an original question is separate from a scheduled check on a new one.
    pending = [t for t in _pending_reviews(db, owner) if t["rid"] in labels]
    due = {}
    for task in pending:
        rid = task["rid"]
        identity = (task["source"], task["day"])
        if not task["child"] and (rid, *identity) not in reserved_retries:
            due.setdefault(rid, identity)
    due_ids = set(t["rid"] for t in pending)
    counts = Counter(labels[k] for k in sorted(due_ids))
    engine = recommendations.report(db, owner, (pool, chapters, labels),
                                    (s[:5] for s in sessions))
    picks = {labels[item["rid"]]: item["rid"] for item in engine["items"]
             if item["rid"] in labels}
    available = set(labels.values())
    order = list(dict.fromkeys([*picks, *counts, *recent]))
    for subject in ("Physics", "Chemistry", "Mathematics"):
        if not any(chapters[c]["subject"] == subject for c in order):
            candidates = [c for c in available if chapters[c]["subject"] == subject]
            if candidates:
                order.append(max(candidates, key=lambda c: (chapters[c]["count"], -c)))
    ordered = list(dict.fromkeys([*order, *sorted(available)]))
    # Do not auto-select an exhausted chapter or a subject the student disabled.
    # The full subject list remains available for explicit topic changes.
    eligible = {labels[k] for k in labels if k in due or pool[k]["pixel_sha256"] not in seen}
    candidates = [*counts, *picks]
    if engine.get("status") == "unavailable":
        # Without vectors, use recent chapter accuracy only, never claim similarity.
        candidates.extend(sorted(
            (c for c, scores in recent.items() if False in scores[:2]),
            key=lambda c: (sum(recent[c]) + 1) / (len(recent[c]) + 2),
        ))
    recommended = next((c for c in candidates if c in eligible
                        and chapters[c]["subject"] in prefs["subjects"]), None)
    if recommended is not None:
        ordered = [recommended, *(c for c in ordered if c != recommended)]
    config = exam_config()
    snapshot = dict(
        name=prefs["display_name"], preferredName=prefs["preferred_name"], minutes=prefs["minutes"],
        dateLabel=datetime.fromtimestamp(now, performance.IST).strftime("%A %d %B").replace(" 0", " "),
        returning=returning, dueCount=len(due_ids), dueChapters=len(counts),
        chapters=[dict(id=str(cid), name=chapters[cid]["name"], subject=chapters[cid]["subject"],
                       recent=recent.get(cid, []), due=counts[cid]) for cid in ordered],
        recommendedId=str(recommended) if recommended else None,
        featuredIds=list(map(str, ordered[:3])), resume=resume,
        mock=dict(title="Full mock exam", description=f"{config['questions']} questions · {config['seconds']/3600:g} hours",
                  status=exam["status"] if exam else "Not started",
                  remaining=exam["deadline"]-now if exam and exam["status"]=="In progress" else None,
                  id=exam["id"] if exam and exam["status"] in ("In progress", "Expired") else None),
    )
    return snapshot, pool, labels, due, seen, picks, recent, prefs


@router.get("/dashboard/home")
def dashboard_home(owner: str = Owner):
    with transaction(owner) as db:
        return _dashboard_state(db, owner)[0]


class DashboardSelection(Strict):
    chapterId: str | None = Field(default=None, pattern=r"^[1-9][0-9]{0,5}$")
    minutes: int = Field(ge=10, le=60, multiple_of=5)


class DashboardStart(DashboardSelection):
    token: str = Field(pattern=r"^[0-9a-f]{64}$")
    requestId: str = Field(pattern=r"^[a-zA-Z0-9-]{16,64}$")


def _dashboard_plan(db, owner, selection, *, state=None):
    snap, pool, labels, due, seen, picks, recent, prefs = state or _dashboard_state(db, owner)
    cid = int(selection.chapterId) if selection.chapterId else None
    if cid and cid not in labels.values():
        raise HTTPException(409, "Chapter unavailable. Refresh the dashboard.")
    subjects = prefs["subjects"] if not cid else [next(c["subject"] for c in snap["chapters"]
                                                        if c["id"] == str(cid))]
    quota = plan(dict(minutes=selection.minutes, subjects=subjects))
    rows, used = [], set()

    def take(k, review=False):
        row = pool[k]
        pixel = row["pixel_sha256"]
        if (not quota.get(row["subject"]) or (cid and labels.get(k) != cid)
                or pixel in used or (not review and pixel in seen)):
            return
        rows.append(dict(row, retry_of=list(due[k])) if review else row)
        used.add(pixel)
        quota[row["subject"]] -= 1

    for k in due:
        take(k, True)
    reviews = len(rows)
    for k in picks.values():
        take(k)
    for k in sorted(pool, key=lambda rid: (pool[rid]["paper"], rid), reverse=True):
        if not any(quota.values()):
            break
        take(k)
    history = recent.get(cid, [])
    if history:
        reason = f"You got {sum(history)} of your last {len(history)} right."
    elif cid:
        reason = "Build your first result in this chapter."
    else:
        reason = "Practise across your chosen subjects."
    if reviews:
        noun = "retry" if reviews == 1 else "retries"
        reason += f" Start with {reviews} {noun}. Scheduled checks use fresh questions."
    elif cid in picks:
        reason += " Try a fresh question related to a recent mistake."
    elif rows:
        reason += " Start with unseen questions."
    fingerprint = [owner, selection.chapterId, selection.minutes, reviews,
                   [(r["record_id"], r["pixel_sha256"], r["printed_answer"], r.get("retry_of")) for r in rows]]
    token = hashlib.sha256(json.dumps(fingerprint).encode()).hexdigest()
    return dict(chapterId=selection.chapterId, minutes=selection.minutes, count=len(rows),
                reviews=reviews, reason=reason, token=token), rows


@router.post("/dashboard/preview")
def dashboard_preview(body: DashboardSelection, owner: str = Owner):
    with transaction(owner) as db:
        study.guard(db, owner)
        return _dashboard_plan(db, owner, body)[0]


@router.post("/dashboard/start")
def dashboard_start(body: DashboardStart, owner: str = Owner):
    with transaction(owner, True) as db:
        study.guard(db, owner)
        saved, version = docs.read(db, owner, "dashboard-start", body.requestId)
        if saved:
            if saved["token"] != body.token:
                raise HTTPException(409, "This request belongs to another plan.")
            return {"attempt_id": saved["attempt_id"]}
        preview, rows = _dashboard_plan(db, owner, body)
        if not rows or preview["token"] != body.token:
            raise HTTPException(409, "The plan changed. Preview it again.")
        for row in rows:
            mock.checked_image(row)
        token = mock.insert_attempt(db, rows, owner)
        docs.write(db, owner, "dashboard-session", token, 0,
                   {"chapterId": body.chapterId, "minutes": body.minutes})
        docs.write(db, owner, "dashboard-start", body.requestId, version,
                   dict(token=body.token, attempt_id=token))
        return {"attempt_id": token}
