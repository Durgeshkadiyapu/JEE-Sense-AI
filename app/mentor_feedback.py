"""Owner-scoped feedback on stored grades. No generation or attempt creation."""

from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel

from app.api.v1.endpoints import mock, revision, student, study
from app.db import student_data


class Check(BaseModel):
    source: str
    rid: str
    day: Literal[0, 1, 7]
    due: int
    chapter: str
    subject: str
    repeat: bool = False
    state: Literal["start", "resume", "upcoming", "exhausted", "unavailable"]
    child: str | None = None


def next_check(db, owner, tasks):
    """Prefer an in-progress check, then the earliest actionable due task."""
    pending = [t for t in tasks if t["score"] is None]
    inventory = {}
    context = None
    fallback = None
    for t in sorted(pending, key=lambda t: (not bool(t["child"]), t["due"], t["day"])):
        check = Check(
            state="unavailable",
            **{
                key: t[key]
                for key in ("source", "rid", "day", "due", "chapter", "subject", "child")
            },
        )
        if not t["available"]:
            fallback = fallback or check
            continue
        if t["child"]:
            check.repeat = t.get("scope") == "repeat"
            check.state = "resume"
            return check
        if not t["ready"]:
            check.state = "upcoming"
            return fallback or check
        if context is None:
            context = revision.context()
        cid = context[2].get(t["rid"])
        if cid is None:
            fallback = fallback or check
            continue
        level = context[0][t["rid"]].get("study_level")
        key = cid, level
        if key not in inventory:
            inventory[key] = bool(revision.unused_questions(db, owner, cid, context, level=level)[0])
        if inventory[key] or mock.sealed():
            check.repeat = not inventory[key]
            check.state = "start"
            return check
        check.state = "exhausted"
        fallback = fallback or check
    return fallback


class Outcomes(BaseModel):
    correct: int = 0
    wrong: int = 0
    skipped: int = 0

    def add(self, marks):
        if marks > 0:
            self.correct += 1
        elif marks < 0:
            self.wrong += 1
        else:
            self.skipped += 1


class Mistake(BaseModel):
    rid: str
    chapterId: str | None = None
    chapter: str | None = None
    reason: str | None = None
    tip: str | None = None
    current: bool


class Feedback(BaseModel):
    attempt_id: str
    mode: Literal["practice", "planned", "revision", "exam"]
    minutes: int | None = None
    chapterId: str | None = None
    score: int
    maximum: int
    total: Outcomes
    retries: Outcomes | None = None
    new_questions: Outcomes | None = None
    repeat_practice: Outcomes | None = None
    check_day: int | None = None
    check_scope: Literal["chapter", "skill", "repeat"] | None = None
    mistakes: list[Mistake]
    skipped_ids: list[str]
    due_checks: int
    upcoming_checks: int
    next_review: Check | None = None
    action: Literal["start_revision", "resume_revision", "review", "retry_skipped", "plan"]
    message: str


def feedback(token, owner):
    with student.transaction(owner) as db:
        study.guard(db, owner)
        rows, result, _, _ = mock.attempt(db, token, owner)
        if result is None:
            raise HTTPException(409, "Submit the session before requesting feedback.")
        saved, _ = student_data.read(db, owner, "dashboard-session", token)
        child = db.execute(
            "SELECT source,rid,day,scope FROM review_tasks WHERE child=?", (token,)
        ).fetchone()
        mode = (
            "revision"
            if child
            else "planned"
            if saved
            else "exam"
            if result.get("exam")
            else "practice"
        )
        reasons = dict(
            db.execute("SELECT rid,reason FROM mistakes WHERE source=?", (token,)).fetchall()
        )
        pool, chapters, labels = mock.study_context()
        total, retries, new, repeated = Outcomes(), Outcomes(), Outcomes(), Outcomes()
        misses = []
        skipped = []
        linked = set()
        if child:
            linked.add((child[0], child[1]))
        if len(rows) != len(result["questions"]):
            raise HTTPException(409, "Stored question count changed.")
        for row, graded in zip(rows, result["questions"], strict=True):
            rid = row["record_id"]
            if rid != graded["record_id"]:
                raise HTTPException(409, "Stored question order changed.")
            marks = graded["marks"]
            total.add(marks)
            if "retry_of" in row:
                retries.add(marks)
                linked.add((row["retry_of"][0], rid))
            elif row.get("repeat_practice"):
                repeated.add(marks)
            else:
                new.add(marks)
            if marks == 0:
                skipped.append(rid)
            if marks < 0:
                reason = reasons.get(rid)
                valid = bool(revision.matches(row, pool))
                cid = labels.get(rid) if valid else None
                misses.append(
                    Mistake(
                        rid=rid,
                        current=valid,
                        chapterId=str(cid) if cid and mock.sealed() else None,
                        chapter=chapters[cid]["name"] if cid else None,
                        reason=reason,
                        tip=revision.REASONS.get(reason, (None, None))[1],
                    )
                )
        tasks = [
            t
            for t in revision.queue(db, owner)
            if t["score"] is None and (t["source"] == token or (t["source"], t["rid"]) in linked)
        ]
        check = next_check(db, owner, tasks)
        message = (
            f"You got {total.correct} right, missed {total.wrong} and skipped {total.skipped}."
        )
        if saved and any("retry_of" in r for r in rows):
            message += f" You corrected {retries.correct} earlier misses. Scheduled checks prefer fresh questions."
        if check and check.state in ("start", "resume"):
            action = "resume_revision" if check.child else "start_revision"
            verb = "Resume" if check.child else "Try"
            kind = "repeat review" if check.repeat else "check"
            message += f" {verb} the day {check.day} {kind} for {check.chapter}."
        elif misses:
            action = "review"
            message += " Review the missed questions and record what went wrong."
        elif skipped:
            action = "retry_skipped"
            message += " Revisit the skipped questions before starting a new topic."
        else:
            action = "plan"
            message += " You can preview your next practice session."
        if check and check.state == "upcoming":
            message += f" Your next scheduled check is day {check.day}."
        if check and check.state in ("exhausted", "unavailable"):
            message += " No fresh check is available for this task."
        return Feedback(
            attempt_id=token,
            mode=mode,
            minutes=saved.get("minutes"),
            chapterId=saved.get("chapterId"),
            score=result["score"],
            maximum=result["maximum"],
            total=total,
            retries=retries if saved else None,
            new_questions=new if saved else None,
            repeat_practice=repeated if saved else None,
            check_day=child[2] if child else None,
            check_scope=child[3] if child else None,
            mistakes=misses,
            skipped_ids=skipped,
            due_checks=sum(t["ready"] for t in tasks),
            upcoming_checks=sum(not t["ready"] for t in tasks),
            next_review=check,
            action=action,
            message=message,
        )
