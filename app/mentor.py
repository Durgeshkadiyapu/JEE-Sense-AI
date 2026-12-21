"""Read-only study guidance. Never send student records to a model."""

import re
from collections import Counter
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.api.v1.endpoints import mock, performance, revision, student, study
from app.mentor_feedback import Check, next_check

Subject = Literal["Physics", "Chemistry", "Mathematics"]
Intent = Literal[
    "plan", "revision", "performance", "mistakes", "practice", "resume", "clarify", "concept"
]


class Ask(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)
    question: str = Field(min_length=1, max_length=600)
    subject: Subject | None = None
    chapterId: str | None = Field(default=None, pattern=r"^[1-9][0-9]{0,5}$")
    minutes: int | None = Field(default=None, ge=10, le=60, multiple_of=5)


class Counts(BaseModel):
    correct: int
    answered: int
    skipped: int
    status: Literal["collecting", "focus", "measured"]


class Preview(BaseModel):
    chapterId: str | None
    minutes: int
    count: int
    reviews: int
    reason: str
    token: str


class Guidance(BaseModel):
    intent: Intent
    message: str
    subject: Subject | None = None
    chapterId: str | None = None
    chapter: str | None = None
    days: int = 0
    first: Counts | None = None
    previous: Counts | None = None
    focus_chapter_id: str | None = None
    recent: list[bool] | None = None
    due: int | None = None
    reasons: dict[str, int] | None = None
    preview: Preview | None = None
    resume_id: str | None = None
    next_review: Check | None = None
    action: Literal[
        "choose_subject",
        "choose_chapter",
        "choose_time",
        "review",
        "start_revision",
        "resume_revision",
        "preview",
        "resume",
        "tag_mistake",
        "clarify",
        "open_performance",
        "references",
    ] = "clarify"


def clean(text):
    return " ".join(re.findall(r"\w+", text.casefold()))


def route(q: str) -> Intent:
    if re.search(
        r"\b(?:study plan|revision plan|plan my|plan for|make a plan|what should i revise next)\b",
        q,
    ):
        return "plan"
    if re.search(
        r"\b(?:how much have i|have i improved|am i improving|my improvement|compare my)\b", q
    ):
        return "performance"
    if re.search(r"\b(resume|unfinished|continue my|pick up where)\b", q):
        return "resume"
    if re.search(
        r"\b(my (?:\w+ ){0,2}(?:mistakes?|errors?)|mistakes? (?:am i|did i|i|do i)|keep (?:getting|making|missing)|why (?:am i|did i|do i).*(?:wrong|poor\w*|miss\w*|fail\w*|struggl\w*)|mistake notebook)\b",
        q,
    ):
        return "mistakes"
    if re.search(
        r"\b(weak(?:ness(?:es)?|est)? (?:areas?|topics?|chapters?|subjects?|in)|my weaknesses|weaknesses|i am weak|i m weak|my (?:\w+ ){0,3}(?:accuracy|progress|score|performance|results?)|how (?:am i|did i|have i)|struggling (?:in|with)|where am i weak|what am i weak|performance|progress report)\b",
        q,
    ):
        return "performance"
    if re.search(r"\b(revision queue|due(?! to)|overdue|revise|revision|review today)\b", q):
        return "revision"
    if re.search(
        r"\b(plan|schedule|what (?:should|can|do|shall) i (?:study|do|practi[cs]e|work on|focus on)|study next|study today|next step|recommend|(?:i have |^)\d+ ?(?:mins?|minutes?|m|hours?|hrs?))\b",
        q,
    ):
        return "plan"
    if re.search(
        r"\b(practi[cs]e|pyqs?|quiz me|give me (?:some |[0-9]+ )?(?:questions|problems)|questions on)\b",
        q,
    ):
        return "practice"
    if re.search(r"\b(my|mine|me yesterday|myself|i scored|i got)\b", q):
        return "clarify"
    if re.search(
        r"\b(explain|why|what|when|how|which|name|differentiate|derive|difference|define|can|does|teach|solve|prove|is|find)\b",
        q,
    ):
        return "concept"
    return "clarify"


def clarify(message, action="clarify"):
    return Guidance(intent="clarify", message=message, action=action)


def scope(q, body, chapters):
    aliases = {
        "math": "Mathematics",
        "maths": "Mathematics",
        "mathematics": "Mathematics",
        "chem": "Chemistry",
        "chemistry": "Chemistry",
        "physics": "Physics",
    }
    subjects = {aliases[t] for t in q.split() if t in aliases}
    if body.subject:
        subjects.add(body.subject)
    topics = {
        "probability": 13,
        "permutations": 4,
        "combinations": 4,
        "quadratic equations": 2,
        "capacitors": 25,
        "capacitance": 25,
        "projectile motion": 16,
        "vectors": 12,
        "matrices": 3,
        "determinants": 3,
        "limits": 7,
        "integration": 8,
    }
    terms = {clean(c["name"]): c["id"] for c in chapters if c["name"] != c["subject"]}
    available = {c["id"]: c for c in chapters}
    for name, cid in topics.items():
        if str(cid) in available:
            terms.setdefault(name, str(cid))
    ids = set()
    longer = [term for term in terms if f" {term} " in f" {q} "]
    if longer:
        ids = {
            terms[t]
            for t in longer
            if not any(t != other and f" {t} " in f" {other} " for other in longer)
        }
    if body.chapterId:
        ids.add(body.chapterId)
    if len(ids) > 1 or not ids.issubset(available):
        return clarify("Choose one available chapter for this session.", "choose_chapter")
    cid = next(iter(ids), None)
    if cid:
        subjects.add(available[cid]["subject"])
    if len(subjects) > 1:
        return clarify("Choose one subject or chapter at a time.", "choose_subject")
    return next(iter(subjects), None), cid


def duration(text, body, default):
    found = re.findall(r"(\d+(?:\.\d+)?)\s*(minutes?|mins?|m|hours?|hrs?|h)\b", text.casefold())
    values = {float(n) * (60 if unit.startswith("h") else 1) for n, unit in found}
    if body.minutes is not None:
        values.add(body.minutes)
    if len(values) > 1:
        return None
    value = next(iter(values), default)
    return int(value) if value in range(10, 61, 5) else None


def count(bucket):
    correct = bucket["first_correct"]
    n = correct + bucket["first_wrong"]
    return Counts(
        correct=correct,
        answered=n,
        skipped=bucket["skipped"],
        status="collecting"
        if n < performance.MIN_ANSWERS
        else "focus"
        if 100 * correct < performance.FOCUS_BELOW * n
        else "measured",
    )


def tags(db, owner, labels, chapter_ids):
    reasons = Counter()
    for rid, reason in db.execute(
        """SELECT m.rid,m.reason FROM mistakes m
        JOIN practice_state s ON s.id=m.source WHERE s.owner=? AND m.reason IS NOT NULL""",
        (owner,),
    ):
        if str(labels.get(rid)) in chapter_ids and reason in revision.REASONS:
            reasons[reason] += 1
    return reasons


def advise(body, owner):
    q = clean(body.question)
    intent = route(q)
    if intent == "clarify":
        from app.concept_tutor import match

        if match(body.question):
            intent = "concept"
    with student.transaction(owner) as db:
        study.guard(db, owner)
        if intent == "clarify":
            return clarify(
                "Ask for a study plan, your performance, due revision, practice or a concept explanation."
            )
        if intent == "concept":
            _, chapters, labels = mock.study_context()
            target = scope(
                q,
                body,
                [
                    {"id": str(k), "name": chapters[k]["name"], "subject": chapters[k]["subject"]}
                    for k in set(labels.values())
                ],
            )
            if isinstance(target, Guidance):
                return target
            return Guidance(
                intent="concept",
                subject=target[0],
                chapterId=target[1],
                message="Look up the concept in the local references.",
            )
        state = student._dashboard_state(db, owner)
        snap, _, labels, _, _, picks, _, prefs = state
        if intent == "resume":
            if snap["resume"]:
                return Guidance(
                    intent=intent,
                    message="Continue your unfinished practice.",
                    action="resume",
                    resume_id=snap["resume"]["id"],
                )
            return Guidance(
                intent=intent,
                message="There is no unfinished session. Choose a topic to practise.",
                action="choose_chapter",
            )
        target = scope(q, body, snap["chapters"])
        if isinstance(target, Guidance):
            return target
        subject, cid = target
        if (
            intent == "practice"
            and not cid
            and (not subject or re.search(r"\b(on|about|from)\b", q))
        ):
            return clarify("Choose the chapter you want to practise.", "choose_chapter")
        choices = [
            c
            for c in snap["chapters"]
            if (not subject or c["subject"] == subject) and (not cid or c["id"] == cid)
        ]
        if not choices:
            return clarify("Choose an available chapter.", "choose_chapter")
        due = sum(c["due"] for c in choices)
        if intent == "revision":
            allowed = {c["id"] for c in choices}
            tasks = [t for t in revision.queue(db, owner) if str(labels.get(t["rid"])) in allowed]
            check = next_check(db, owner, tasks)
            action = "review" if due else "choose_chapter"
            message = (
                f"{due} distinct questions are due for review."
                if due != 1
                else "One question is due for review."
            )
            if check:
                if check.state == "start":
                    action = "start_revision"
                    message += f" Try a fresh day {check.day} check for {check.chapter}."
                elif check.state == "resume":
                    action = "resume_revision"
                    message += f" Resume your day {check.day} check for {check.chapter}."
                elif check.state == "upcoming":
                    action = "review"
                    message += f" Your next scheduled check is day {check.day}."
                else:
                    message += " No fresh check is available for this task."
            return Guidance(
                intent=intent,
                message=message,
                subject=subject,
                chapterId=cid,
                due=due,
                action=action,
                next_review=check,
            )
        if intent == "mistakes":
            reasons = tags(db, owner, labels, {c["id"] for c in choices})
            known = {k: n for k, n in reasons.items() if k not in {"unsure", "other"}}
            if known:
                top = max(known, key=known.get)
                label, tip = revision.REASONS[top]
                message = f"You used the tag “{label}” on {known[top]} attempt(s). {tip}"
            else:
                message = "I don’t have a specific reason recorded. Was the difficulty the concept, reading the question, calculation or time?"
            return Guidance(
                intent=intent,
                message=message,
                reasons=dict(reasons),
                subject=subject,
                chapterId=cid,
                action="tag_mistake" if not known else "review",
            )
        compare = bool(re.search(r"\b(improv\w*|compare|progress|better|worse)\b", q))
        days = (
            7 if compare or re.search(r"\b(this week|last week|last 7 days|past week)\b", q) else 0
        )
        if intent == "performance" and re.search(r"\b(today|yesterday|month|last week)\b", q):
            return clarify(
                "I can show your last seven days or your full history. Which would you like?"
            )
        context = (state[1], {int(c["id"]): c for c in snap["chapters"]}, labels)
        summary = performance.summarize(
            db,
            owner,
            days,
            mock.SUBJECTS,
            study_context=context,
        )
        stats = {str(c["id"]): c for c in summary["chapters"]}
        focus = [c for c in choices if stats.get(c["id"], {}).get("status") == "focus"]
        focus.sort(key=lambda c: -stats[c["id"]]["first_wrong"])
        if intent == "performance":
            chapter = choices[0] if cid else None

            def scoped_counts(report):
                if cid:
                    return next(
                        (c for c in report["chapters"] if str(c["id"]) == cid), performance.counts()
                    )
                return report["subjects"][subject] if subject else report["overall"]

            bucket = scoped_counts(summary)
            first = count(bucket)
            previous = None
            if compare:
                fortnight = scoped_counts(
                    performance.summarize(db, owner, 14, mock.SUBJECTS, study_context=context)
                )
                previous = count(
                    {
                        k: fortnight[k] - bucket[k]
                        for k in ("first_correct", "first_wrong", "skipped")
                    }
                )
            period = "Over the last 7 days" if days else "Across all sessions"
            message = (
                f"{period}, you got {first.correct} of {first.answered} first attempts right."
                if first.answered
                else f"{period}, you have no scored first attempts in this selection."
            )
            if not compare and (
                first.status == "collecting"
                or (
                    not focus
                    and not cid
                    and not any(stats.get(c["id"], {}).get("status") == "measured" for c in choices)
                )
            ):
                message += (
                    f" I need at least {performance.MIN_ANSWERS} first answers to assess a chapter."
                )
            if previous:
                if previous.status == "collecting" or first.status == "collecting":
                    message += " I need at least five first answers in each seven-day window to compare them."
                else:
                    change = 100 * (
                        first.correct / first.answered - previous.correct / previous.answered
                    )
                    message += f" The preceding seven days were {previous.correct} of {previous.answered}, a change of {change:+.1f} percentage points."
            if focus:
                chapter = focus[0]
                b = count(stats[chapter["id"]])
                message += f" Review {chapter['name']} ({b.correct} of {b.answered} first answers correct)."
            return Guidance(
                intent=intent,
                message=message,
                subject=subject,
                days=days,
                first=first,
                previous=previous,
                focus_chapter_id=focus[0]["id"] if focus else None,
                chapterId=cid,
                chapter=chapter["name"] if chapter else None,
                action="open_performance",
            )
        minutes = duration(body.question, body, prefs["minutes"])
        if minutes is None:
            return clarify("Choose 10 to 60 minutes in five-minute steps.", "choose_time")
        if not subject:
            choices = [c for c in choices if c["subject"] in prefs["subjects"]]
        chosen = (
            next((c for c in choices if c["due"]), None)
            or next((c for c in choices if int(c["id"]) in picks), None)
            or next((c for c in focus if c in choices), None)
        )
        if not chosen and not subject:
            return Guidance(
                intent=intent,
                message="Choose a subject for a short practice session. I’ll use your results to suggest what to study next.",
                action="choose_subject",
            )
        if not chosen and len(choices) > 1:
            return Guidance(
                intent=intent,
                subject=subject,
                message="Choose a chapter for your next session. There is no clear priority yet.",
                action="choose_chapter",
            )
        chosen = chosen or choices[0]
        cid = chosen["id"]
        preview, _ = student._dashboard_plan(
            db, owner, student.DashboardSelection(chapterId=cid, minutes=minutes), state=state
        )
        if not preview["count"]:
            return Guidance(
                intent=intent,
                chapterId=cid,
                chapter=chosen["name"],
                message="No more practice questions are available here. Check revision or choose another chapter.",
                action="choose_chapter",
            )
        message = (
            f"Try {chosen['name']} for {minutes} minutes with {preview['count']} questions. "
            + preview["reason"]
        )
        return Guidance(
            intent=intent,
            message=message,
            subject=chosen["subject"],
            chapterId=cid,
            chapter=chosen["name"],
            preview=preview,
            recent=chosen["recent"],
            due=chosen["due"],
            first=count(stats.get(cid, performance.counts())),
            action="preview",
        )
