"""Guest performance from immutable graded responses. No answer keys in responses."""
from collections import Counter, defaultdict, deque
from datetime import datetime, timedelta, timezone
import json

from . import revision

IST = timezone(timedelta(hours=5, minutes=30))
MIN_ANSWERS = 5
FOCUS_BELOW = 60


def counts():
    return dict(correct=0, wrong=0, skipped=0, repeats=0, guided=0,
                first_correct=0, first_wrong=0)


def count(bucket, marks, repeat, guided):
    if marks == 0:
        bucket["skipped"] += 1
        return
    outcome = "correct" if marks == 4 else "wrong"
    bucket[outcome] += 1
    if repeat:
        bucket["repeats"] += 1
    elif guided:
        bucket["guided"] += 1
    else:
        bucket["first_" + outcome] += 1


def summarize(db, owner, days, subjects, today=None, *, study_context=None):
    today = today or datetime.now(IST).date()
    since = today - timedelta(days=days-1) if days else None
    # Read earlier completions too. A date filter must never turn a repeat into a first try.
    sessions = db.execute("""
        SELECT a.id,s.updated,a.rows,a.result,t.day,t.scope
        FROM practice_state s JOIN attempts a ON a.id=s.id
        LEFT JOIN review_tasks t ON t.child=a.id
        WHERE s.owner=? AND a.result IS NOT NULL
        ORDER BY s.updated,s.rowid
    """, (owner,))
    seen = set()
    overall = counts()
    by_subject = {name:counts() for name in subjects}
    by_chapter = defaultdict(counts)
    by_day = defaultdict(counts)
    latest = deque(maxlen=5)
    exams = deque(maxlen=10)
    checks = counts()
    reasons = Counter()
    unmapped = completed = lifetime = 0
    context = None
    for token, stamp, raw, result, day, scope in sessions:
        lifetime += 1
        date = datetime.fromisoformat(str(stamp)).replace(tzinfo=timezone.utc).astimezone(IST).date()
        rows = json.loads(raw)
        if since and date < since:
            seen.update(r["record_id"] for r in rows)
            continue
        if context is None:
            context = study_context or revision.history_context()
        pool, chapters, labels = context
        completed += 1
        scores = json.loads(result)
        daily = by_day[date.isoformat()]
        mode = ("Timed exam" if scores.get("exam") else
                "Guided practice" if day == 0 else
                f"Day {day} check" if day else
                "Single question" if len(rows)==1 else "Untimed mock")
        entry = dict(id=token, date=date.isoformat(), mode=mode,
                     score=scores["score"], maximum=scores["maximum"])
        latest.append(entry)
        if scores.get("exam"):
            exams.append(entry)
        for row, scored in zip(rows, scores["questions"], strict=True):
            rid = row["record_id"]
            if scored["record_id"] != rid:
                raise ValueError("Attempt order and score order differ")
            repeat = rid in seen
            seen.add(rid)
            marks = scored["marks"]
            buckets = [overall, by_subject[row["subject"]], daily]
            cid = labels.get(rid)
            if cid and revision.matches(row, pool):
                buckets.append(by_chapter[cid])
            else:
                unmapped += 1
            if day in (1,7) and scope == "skill":
                buckets.append(checks)
            for bucket in buckets:
                count(bucket,marks,repeat,day==0)

    if context:
        for reason, n in db.execute("""
            SELECT m.reason,count(*) FROM mistakes m JOIN practice_state s ON m.source=s.id
            WHERE s.owner=? AND m.reason IS NOT NULL AND (CAST(? AS TEXT) IS NULL OR s.updated>=?)
            GROUP BY m.reason
        """,(owner, since and since.isoformat(), since and
             datetime.combine(since, datetime.min.time(), IST).astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"))):
            reasons[revision.REASONS[reason][0]] += n

    chapter_rows = []
    for cid,bucket in by_chapter.items():
        n = bucket["first_correct"] + bucket["first_wrong"]
        status = ("collecting" if n < MIN_ANSWERS else
                  "focus" if 100*bucket["first_correct"] < FOCUS_BELOW*n else "measured")
        chapter = context[1][cid]
        chapter_rows.append(dict(id=cid,name=chapter["name"],subject=chapter["subject"],
                                 status=status,**bucket))
    chapter_rows.sort(key=lambda c: (["focus","measured","collecting"].index(c["status"]),
                                      -c["first_wrong"], c["name"]))
    return dict(days=days, completed=completed, lifetime=lifetime, overall=overall,
                subjects=by_subject, chapters=chapter_rows, unmapped=unmapped,
                daily=[dict(date=d,**b) for d,b in by_day.items()],
                recent=list(reversed(latest)), exams=list(exams), checks=checks,
                reasons=dict(reasons.most_common()), minimum=MIN_ANSWERS, threshold=FOCUS_BELOW)

