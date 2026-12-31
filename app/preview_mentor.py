"""Signed-in preview. Opt-in generation from original cards only."""

import os
import secrets
import json
from contextlib import closing
from hashlib import sha256
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, StrictBool

from app import concept_tutor, groq_tutor, mentor, mentor_feedback, mentor_next
from app.api.v1.endpoints import accounts, mock, study, student
from app.db import student_data
from app.card_search import suggestions

router = APIRouter(prefix="/assistant")


class Turn(mentor.Ask):
    generate_from_card: StrictBool = False
    save_chat: StrictBool = False
    version: int = Field(default=0, ge=0)
    chat_id: str | None = Field(default=None, pattern=r"^[0-9a-f]{32}$")


class Source(BaseModel):
    id: str
    source: str
    text: str
    subject: str
    kind: str = "note"


class References(BaseModel):
    status: str = "retrieved"
    mode: str = "original_cards"
    evidence: list[Source]


class Reference(BaseModel):
    id: str
    source: str
    page: int | None = None


class CitedStep(Reference):
    explanation: str
    quote: str


class Generated(BaseModel):
    status: Literal["generated"]
    arithmetic_checks: int | None = None
    verified: Literal[False]
    model: str
    steps: list[CitedStep] = Field(min_length=1, max_length=4)
    final_answer: str | None = None
    printed_key_match: Literal[True] | None = None


class Withheld(BaseModel):
    status: Literal[
        "insufficient_evidence",
        "key_disagreement",
        "arithmetic_disagreement",
        "evidence_disagreement",
        "invalid_citation",
        "invalid_response",
        "incomplete",
        "rate_limited",
        "busy",
        "provider_unavailable",
        "unconfigured",
        "authentication_failed",
    ]
    retry_seconds: int | None = None


class Reply(mentor_next.Decision):
    chat_id: str | None = None
    version: int | None = None
    tutor: Generated | Withheld | None = None
    suggestions: list[str] | None = None
    topic: str | None = None
    lesson: concept_tutor.Lesson | None = None
    references: References | None = None


def signed_in(request: Request):
    if request.url.scheme != "https" and request.url.hostname not in {
        "localhost",
        "127.0.0.1",
        "::1",
    }:
        raise HTTPException(403, "Use HTTPS.")
    user = accounts.identity(request)
    if not user:
        raise HTTPException(401, "Sign in to use the mentor.")
    owner = user[0]
    accounts.throttle(request, owner, "preview-mentor")
    check_exam(owner)
    return owner


def check_exam(owner):
    with closing(mock.attempts(owner)) as db:
        study.guard(db, owner)


def _catalog():
    seed = json.loads((Path(__file__).resolve().parents[1] / "scripts/syllabus_seed.json").read_bytes())
    subjects = {s["id"]: s["name"] for s in seed["subjects"]}
    chapters = {str(c["id"]): {"id": str(c["id"]), "name": c["name"],
                               "subject": subjects[c["subject_id"]]} for c in seed["chapters"]}
    catalog = []
    titles = set()
    for card in concept_tutor.LESSONS:
        chapter = chapters[card["chapterId"]]
        topic = card["topic"]
        if (topic in titles or chapter["subject"] != card["subject"]
                or concept_tutor.match("Explain " + topic) is not card):
            raise ValueError("Inconsistent study card or chapter")
        titles.add(topic)
        catalog.append(dict(topic=topic, chapterId=chapter["id"], subject=chapter["subject"],
                            chapter=chapter["name"], aliases=card["aliases"]))
    return list(chapters.values()), catalog


CHAPTERS, CATALOG = _catalog()


@router.get("/capabilities")
def capabilities():
    return {
        "bank": "original-preview",
        "signed_in_required": True,
        "saved_chats": mock.sealed(),
        "textbook_search": False,
        "external_generation": bool(os.getenv("GROQ_API_KEY", "").strip()),
        "generation_opt_in": "generate_from_card",
        "generation_input": "original_card_only",
        "provider": "Groq",
        "next_action": True,
        "feedback": True,
        "topics": [c["topic"] for c in CATALOG],
        "catalog": CATALOG,
    }


@router.post("/mentor/next", response_model=mentor_next.Decision, response_model_exclude_none=True)
def next_action(body: mentor_next.Request, owner: str = Depends(signed_in)):
    result = mentor_next.decide(body, owner)
    check_exam(owner)
    return result


@router.get(
    "/mentor/feedback/{token}",
    response_model=mentor_feedback.Feedback,
    response_model_exclude_none=True,
)
def feedback(token: str, owner: str = Depends(signed_in)):
    result = mentor_feedback.feedback(token, owner)
    check_exam(owner)
    return result


def guide(body, owner):
    if (body.save_chat or body.chat_id is not None or body.version) and not mock.sealed():
        raise HTTPException(422, "Saved chats are unavailable in this edition.")
    if mentor_next.requested(body.question):
        return mentor_next.decide(body, owner, body.question).model_dump()
    card = concept_tutor.match(body.question)
    if not card:
        q = mentor.clean(body.question)
        if mentor.route(q) not in ("concept", "clarify"):
            return mentor.advise(body, owner)
        # Resolve both explicit filters and subjects typed in the prompt. A
        # short topic fragment can offer choices but can never call a provider.
        target = mentor.scope(q, body, CHAPTERS)
        if isinstance(target, mentor.Guidance):
            return target
        subject, chapter = target
        options = suggestions(body.model_copy(update={"subject": subject, "chapterId": chapter}))
        if not options and mentor.route(q) == "clarify":
            return mentor.clarify("Ask for a study plan, your progress or a specific concept.")
        return Reply(
            intent="clarify", action="clarify", subject=subject, chapterId=chapter,
            message=("These lessons may help. Choose one to see its explanation and example."
                     if options else "I couldn’t match that to a lesson. Try a chapter name or browse the topics."),
            suggestions=options,
        )
    if (body.subject and body.subject != card["subject"]) or (
        body.chapterId and body.chapterId != card["chapterId"]
    ):
        return mentor.clarify(
            "The topic and selected scope differ. Choose a chapter.", "choose_chapter"
        )
    text = card["explanation"]
    key = sha256(text.encode()).hexdigest()
    lesson = concept_tutor.Lesson(
        evidence_id=key,
        **{k: card[k] for k in ("topic", "explanation", "example", "check", "answer")},
    )
    source = Source(
        id=key, source="JEE Sense original study card", text=text, subject=card["subject"]
    )
    tutor = None
    sources = [source]
    if body.generate_from_card:
        example = card["example"]
        sources.append(
            Source(
                id=sha256(example.encode()).hexdigest(),
                source="JEE Sense original example",
                text=example,
                subject=card["subject"],
            )
        )
        tutor = groq_tutor.explain(
            "Explain " + card["topic"] + " and illustrate it using the supplied example.",
            [row.model_dump() for row in sources],
            indexed=True,
            owner=owner,
            cacheable=True,
        )
    return Reply(
        tutor=tutor,
        intent="concept",
        action="references",
        subject=card["subject"],
        chapterId=card["chapterId"],
        chapter=next(c["name"] for c in CHAPTERS if c["id"] == card["chapterId"]),
        message=text,
        topic=lesson.topic,
        lesson=lesson,
        references=References(evidence=sources),
    )


# Only explicit opt-in concept chats persist. Never reuse a saved plan, send
# history to a provider, or treat account data as untrusted prompt context.
CHAT_BUCKET = "original_mentor_v1"
CHAT_LIMIT = 20


def _saved(db, owner, chat_id):
    record, version = student_data.read(db, owner, CHAT_BUCKET, chat_id)
    if not version:
        raise HTTPException(404, "Conversation unavailable.")
    return record, version


@router.get("/chats")
def chats(owner: str = Depends(signed_in)):
    with student.transaction(owner) as db:
        study.guard(db, owner)
        rows = db.execute("""SELECT item,payload,version FROM student_data
            WHERE owner=? AND bucket=? ORDER BY updated DESC,item LIMIT 20""",
            (owner, CHAT_BUCKET))
        items = []
        for key,raw,version in rows:
            turns = json.loads(raw)["turns"]
            items.append(dict(chat_id=key,version=version,topic=turns[-1]["reply"]["lesson"]["topic"],
                              count=len(turns)))
        return dict(items=items)


@router.get("/chats/{chat_id}")
def conversation(chat_id: str, owner: str = Depends(signed_in)):
    with student.transaction(owner) as db:
        study.guard(db, owner)
        record, version = _saved(db, owner, chat_id)
        return dict(chat_id=chat_id,version=version,turns=record["turns"])


@router.delete("/chats/{chat_id}")
def delete_chat(chat_id: str, version: int, owner: str = Depends(signed_in)):
    with student.transaction(owner, True) as db:
        study.guard(db, owner)
        _, current = _saved(db, owner, chat_id)
        if current != version:
            raise HTTPException(409, "Conversation changed. Open it again before deleting.")
        db.execute("DELETE FROM student_data WHERE owner=? AND bucket=? AND item=?",
                   (owner, CHAT_BUCKET, chat_id))
    return {"deleted": True}


@router.post("/mentor", response_model=Reply, response_model_exclude_none=True)
def turn(body: Turn, owner: str = Depends(signed_in)):
    if (body.chat_id or body.version) and not body.save_chat:
        raise HTTPException(422, "Select save to add to a conversation.")
    if body.save_chat:
        if not body.chat_id and body.version:
            raise HTTPException(422, "A new conversation starts at version zero.")
        if body.chat_id:
            with student.transaction(owner) as db:
                _, current = _saved(db, owner, body.chat_id)
                if current != body.version:
                    raise HTTPException(409, "Conversation changed. Open it again.")
    result = guide(body, owner)
    reply = result.model_dump(exclude_none=True) if isinstance(result, BaseModel) else result
    if not body.save_chat or not reply.get("lesson"):
        check_exam(owner)
        return reply
    chat_id = body.chat_id or secrets.token_hex(16)
    with student.transaction(owner, True) as db:
        study.guard(db, owner)
        if body.chat_id:
            record, _ = _saved(db, owner, chat_id)
        else:
            count, = db.execute("SELECT count(*) FROM student_data WHERE owner=? AND bucket=?",
                                (owner, CHAT_BUCKET)).fetchone()
            if count >= CHAT_LIMIT:
                raise HTTPException(409, "You have 20 saved chats. Delete one or turn saving off.")
            record = {"turns":[]}
        record["turns"] = (record["turns"] + [{"question":body.question, "reply":reply}])[-12:]
        saved = student_data.write(db, owner, CHAT_BUCKET, chat_id, body.version, record)
    return dict(reply,chat_id=chat_id,version=saved["version"])
