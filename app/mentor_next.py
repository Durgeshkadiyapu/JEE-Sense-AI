"""Read-only study decisions. Never let a model start an attempt or select an owner."""

import json
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app import concept_tutor, mentor
from app.api.v1.endpoints import mock, performance, revision, student, study
from app.mentor_feedback import next_check


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    subject: mentor.Subject | None = None
    chapterId: str | None = Field(default=None, pattern=r"^[1-9][0-9]{0,5}$")
    minutes: int | None = Field(default=None, ge=10, le=60, multiple_of=5)


class Refresher(BaseModel):
    topic: str
    question: str
    subject: mentor.Subject
    chapterId: str


class Decision(mentor.Guidance):
    basis: (
        Literal[
            "unfinished_check",
            "unfinished_practice",
            "due_check",
            "retry",
            "recommendation",
            "first_attempts",
            "diagnostic",
            "continue",
            "no_inventory",
        ]
        | None
    ) = None
    tip: str | None = None
    refreshers: list[Refresher] | None = None


def requested(question):
    return bool(
        re.fullmatch(
            r"(?:what(?: s| is)? next|what should i do next|plan my next session|next step|what do i do next)"
            r"(?: (?:in|for) (?:physics|chemistry|chem|maths?|mathematics))?"
            r"(?: (?:in|for) \d+ (?:minutes?|mins?))?",
            mentor.clean(question),
        )
    )


def unfinished(db, owner, pool, labels, allowed):
    rows = db.execute(
        """SELECT a.id,a.rows FROM practice_state s JOIN attempts a ON s.id=a.id
        LEFT JOIN timed_exam e ON e.id=a.id LEFT JOIN review_tasks t ON t.child=a.id
        WHERE s.owner=? AND a.result IS NULL AND e.id IS NULL AND t.child IS NULL
        ORDER BY s.updated DESC,s.rowid DESC""",
        (owner,),
    )
    for token, raw in rows:
        questions = json.loads(raw)
        ids = {str(labels.get(q["record_id"])) for q in questions}
        if ids and ids <= allowed and all(revision.matches(q, pool) for q in questions):
            return token, next(iter(ids)) if len(ids) == 1 else None
    return None, None


def decide(body, owner, question=""):
    with student.transaction(owner) as db:
        study.guard(db, owner)
        state = student._dashboard_state(db, owner)
        snap, pool, labels, retries, seen, picks, _, prefs = state
        scope = mentor.scope(mentor.clean(question), body, snap["chapters"])
        if isinstance(scope, mentor.Guidance):
            return Decision(**scope.model_dump())
        subject, cid = scope
        subjects = [subject] if subject else prefs["subjects"]
        choices = {
            c["id"]: c
            for c in snap["chapters"]
            if c["subject"] in subjects and (not cid or c["id"] == cid)
        }
        if not choices:
            return Decision(
                intent="plan", action="choose_chapter", message="Choose an available chapter."
            )
        tasks = [
            t
            for t in revision.queue(db, owner)
            if t["available"] and t["score"] is None and str(labels.get(t["rid"])) in choices
        ]
        check = next_check(db, owner, tasks)
        ctx = (pool, {int(c["id"]): c for c in snap["chapters"]}, labels)
        report = performance.summarize(db, owner, 0, mock.SUBJECTS, study_context=ctx)
        stats = {str(c["id"]): c for c in report["chapters"]}

        def explain(chosen, **fields):
            c = choices[chosen]
            reasons = mentor.tags(db, owner, labels, {chosen})
            specific = [reason for reason in reasons if reason not in {"unsure", "other"}]
            tip = None
            if specific:
                top = max(specific, key=lambda key: (reasons[key], key))
                label, advice = revision.REASONS[top]
                tip = f"You tagged {reasons[top]} attempt(s) as {label.lower()}. {advice}"
            refreshers = [
                Refresher(
                    topic=card["topic"],
                    question="Explain " + card["topic"],
                    subject=c["subject"],
                    chapterId=chosen,
                )
                for card in concept_tutor.LESSONS
                if card["chapterId"] == chosen
                and card["subject"] == c["subject"]
            ]
            return Decision(
                intent="plan",
                subject=c["subject"],
                chapterId=chosen,
                chapter=c["name"],
                first=mentor.count(stats.get(chosen, performance.counts())),
                recent=c["recent"],
                due=c["due"],
                reasons=dict(reasons),
                tip=tip,
                refreshers=refreshers,
                **fields,
            )

        if check and check.state == "resume":
            rows, _, _, _ = mock.attempt(db, check.child, owner)
            if rows and all(revision.matches(row, pool) for row in rows):
                return explain(
                    str(labels[check.rid]),
                    action="resume_revision",
                    basis="unfinished_check",
                    next_review=check,
                    message=f"Finish your day {check.day} check for {check.chapter}.",
                )
        token, chapter = unfinished(db, owner, pool, labels, set(choices))
        if token:
            fields = {
                "action": "resume",
                "basis": "unfinished_practice",
                "resume_id": token,
                "message": "Pick up your unfinished practice before starting another session.",
            }
            if chapter:
                return explain(chapter, **fields)
            return Decision(intent="plan", **fields)
        if check and check.state == "start":
            return explain(
                str(labels[check.rid]),
                action="start_revision",
                basis="due_check",
                next_review=check,
                message=(f"Revisit your original mistake for day {check.day} in {check.chapter}."
                         if check.repeat else f"Try a fresh question for your day {check.day} check in {check.chapter}."),
            )

        minutes = mentor.duration(question, body, prefs["minutes"])
        if minutes is None:
            return Decision(
                intent="plan",
                action="choose_time",
                message="Choose 10 to 60 minutes in five-minute steps.",
            )
        focus = sorted(
            (k for k in choices if stats.get(k, {}).get("status") == "focus"),
            key=lambda k: -stats[k]["first_wrong"],
        )
        priority = {}
        for k in choices:
            if choices[k]["due"]:
                priority[k] = "retry"
        for k in picks:
            if str(k) in choices:
                priority.setdefault(str(k), "recommendation")
        for k in focus:
            priority.setdefault(k, "first_attempts")
        for k in choices:
            if choices[k]["recent"]:
                priority.setdefault(k, "continue")
        if not priority and len(subjects) > 1:
            return Decision(
                intent="plan",
                action="choose_subject",
                message="Choose a subject for a short diagnostic.",
            )
        for k in choices:
            priority.setdefault(k, "diagnostic")
        available = {
            str(chapter_id)
            for rid, chapter_id in labels.items()
            if rid in retries or (mock.can_practise(pool[rid], None if cid else prefs.get("level"))
                                  and pool[rid]["pixel_sha256"] not in seen)
        }
        for k, basis in priority.items():
            if k not in available:
                continue
            preview, rows = student._dashboard_plan(
                db, owner, student.DashboardSelection(chapterId=k, minutes=minutes), state=state
            )
            if not rows:
                continue
            if basis == "retry" and not preview["reviews"]:
                basis = "continue"
            if basis == "recommendation" and not any(
                row["record_id"] == picks[int(k)] for row in rows
            ):
                basis = "continue"
            text = preview["reason"]
            if basis == "first_attempts":
                record = mentor.count(stats[k])
                text = (
                    f"You got {record.correct} of {record.answered} first attempts right. " + text
                )
            if basis == "diagnostic":
                text = "Start with a short diagnostic. " + text
            return explain(
                k,
                action="preview",
                basis=basis,
                preview=preview,
                message=f"Try {preview['count']} questions in {choices[k]['name']} with a {minutes}-minute budget. "
                + text,
            )
        return Decision(
            intent="plan",
            action="choose_chapter",
            basis="no_inventory",
            message="There are no eligible questions in this selection. Choose another chapter.",
        )
