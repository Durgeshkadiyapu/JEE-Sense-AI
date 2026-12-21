"""Signed-in preview. Never open a textbook, contact a provider or trust a client owner."""

from contextlib import closing
from hashlib import sha256

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, StrictBool

from app import concept_tutor, mentor, mentor_feedback, mentor_next
from app.api.v1.endpoints import accounts, mock, study

router = APIRouter(prefix="/assistant")


class Turn(mentor.Ask):
    save_chat: StrictBool = False
    version: int = Field(default=0, ge=0)
    chat_id: str | None = None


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


class Reply(mentor_next.Decision):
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


@router.get("/capabilities")
def capabilities():
    return {
        "bank": "original-preview",
        "signed_in_required": True,
        "saved_chats": False,
        "textbook_search": False,
        "external_generation": False,
        "next_action": True,
        "feedback": True,
        "topics": [c["topic"] for c in concept_tutor.LESSONS],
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
    if body.save_chat or body.chat_id is not None or body.version:
        raise HTTPException(422, "Saved chats are unavailable in this preview.")
    if mentor_next.requested(body.question):
        return mentor_next.decide(body, owner, body.question).model_dump()
    card = concept_tutor.match(body.question)
    if not card:
        result = mentor.advise(body, owner)
        if result.intent == "concept":
            return mentor.clarify("Choose a supported topic from the original study cards.")
        return result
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
    return Reply(
        intent="concept",
        action="references",
        subject=card["subject"],
        chapterId=card["chapterId"],
        message=text,
        topic=lesson.topic,
        lesson=lesson,
        references=References(evidence=[source]),
    )


@router.post("/mentor", response_model=Reply, response_model_exclude_none=True)
def turn(body: Turn, owner: str = Depends(signed_in)):
    result = guide(body, owner)
    check_exam(owner)
    return result.model_dump() if isinstance(result, BaseModel) else result
