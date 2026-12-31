"""Mistake review and day 0/1/7 practice for local guest attempts."""
import json
import secrets
import time
from pathlib import Path

from fastapi import HTTPException

PACK = json.loads(Path(__file__).with_name("revision_items.json").read_text(encoding="utf8"))
SKILLS = {
    13: ("Variance", "Write down the count, sum and sum of squares. Variance is the mean square minus the square of the mean."),
    25: ("Capacitance", "Mark points at the same potential. Check whether charge or voltage is fixed before using an energy formula."),
    42: ("First-order kinetics", "Convert completion to the fraction remaining. Equal time intervals multiply that fraction by a fixed factor."),
}
REASONS = {
    "concept": ("Concept gap", "State the rule in your own words before calculating."),
    "reading": ("Misread the question", "Mark the requested quantity and check each diagram label."),
    "calculation": ("Calculation or units", "Estimate the sign and scale, then check units at each step."),
    "time": ("Ran out of time", "Try the next problem untimed and note the step that took longest."),
    "unsure": ("Unsure", "Try again on paper and mark the first step you cannot justify."),
    "other": ("Something else", "Write one thing you would change on the next attempt."),
}
DAYS = (0, 1, 7)


def now():
    return int(time.time())


def setup(db):
    db.execute("""CREATE TABLE IF NOT EXISTS mistakes (
        source TEXT NOT NULL, rid TEXT NOT NULL, reason TEXT,
        PRIMARY KEY(source,rid), FOREIGN KEY(source) REFERENCES attempts(id))""")
    db.execute("""CREATE TABLE IF NOT EXISTS review_tasks (
        source TEXT NOT NULL, rid TEXT NOT NULL, day INTEGER NOT NULL,
        due INTEGER NOT NULL, child TEXT UNIQUE, scope TEXT,
        PRIMARY KEY(source,rid,day), FOREIGN KEY(source,rid) REFERENCES mistakes(source,rid))""")


def schedule(db, token, result, retries=()):
    # Keep one finite sequence per original miss. Drill errors can still be annotated.
    followup = db.execute("SELECT 1 FROM review_tasks WHERE child=?", (token,)).fetchone()
    stamp = now()
    for q in result["questions"]:
        if q["marks"] >= 0:
            continue
        pair = (token, q["record_id"])
        db.execute("INSERT INTO mistakes(source,rid) VALUES (?,?) ON CONFLICT DO NOTHING", pair)
        if not followup and q["record_id"] not in retries:
            db.executemany("INSERT INTO review_tasks(source,rid,day,due) VALUES (?,?,?,?) ON CONFLICT DO NOTHING",
                           [(*pair, day, stamp + day * 86400) for day in DAYS])


def pack_item(row):
    item = PACK.get(row["record_id"])
    if item and (item["pixel_sha256"], item["paper_sha256"], item["answer"]) == (
            row.get("pixel_sha256"), row.get("paper_sha256"), row.get("printed_answer")):
        return item


def matches(row, pool):
    current = pool.get(row["record_id"])
    return current and all(current.get(k) == row.get(k) for k in (
        "paper_sha256", "pixel_sha256", "printed_answer", "type", "subject"))


def history_context():
    from . import mock
    if not mock.ARCHIVE_ROWS:
        return context()
    pool = mock.review_catalog()
    chapters, labels = mock.reviewed_chapters(pool)
    return pool, chapters, labels


def context():
    from . import mock
    pool = mock.catalog()
    chapters, labels = mock.reviewed_chapters(pool) if (mock.BANK/"chapter_index.jsonl").exists() else ({}, {})
    return pool, chapters, labels


def topics():
    pool, _, labels = context()
    items = {}
    for rid in PACK:
        row = pool.get(rid)
        item = pack_item(row) if row else None
        if item and labels.get(rid) == item["chapter"]:
            items.setdefault(item["chapter"], dict(title=SKILLS[item["chapter"]][0], rid=rid))
    return list(items.values())


ORIGINAL_SOLUTIONS = {}
SOLUTION_CHECKS = json.loads(Path(__file__).with_name("solution_checks.json").read_text("utf8"))


def worked_solution(row):
    """Keep supplemental solutions independent of skill-drill eligibility."""
    rid = row["record_id"]
    original = ORIGINAL_SOLUTIONS.get(rid)
    if original and original[:3] == (row.get("pixel_sha256"), row.get("paper_sha256"), row.get("printed_answer")):
        return original[3]
    check = SOLUTION_CHECKS.get(rid)
    if check is None:
        item = pack_item(row)
        return item["solution"] if item else None
    if (check["status"] == "ai_checked" and check["record_id"] == rid
            and check["answer"] == check["computed"] == row["printed_answer"]
            and check["number"] == row.get("question_number")
            and check["paper"] == row.get("paper")
            and all(check[k] == row.get(k) for k in ("type", "pixel_sha256", "paper_sha256"))):
        return check["solution"]
    return None


def review(db, token, owner, rows, result):
    # Only expose worked solutions after finalization.
    if result is None:
        raise HTTPException(409, "Submit this attempt first.")
    notes = dict(db.execute("SELECT rid,reason FROM mistakes WHERE source=?", (token,)))
    pool, chapters, labels = history_context()
    details = {}
    from . import hybrid,student
    available=hybrid.reviewed_ids({r["record_id"]:r for r in rows if matches(r,pool)})
    for row in rows:
        rid = row["record_id"]
        if not matches(row, pool):
            continue
        cid = labels.get(rid)
        explanation=worked_solution(row)
        if not explanation and rid in available:
            explanation=student.hybrid_solution(row,False).get("explanation")
        details[rid] = dict(chapter=chapters[cid]["name"] if cid else None,
                            explanation=explanation,
                            reason=notes.get(rid), can_reflect=rid in notes)
    return dict(items=details, reasons=REASONS)


def record_reason(db, token, rid, reason):
    if reason and reason not in REASONS:
        raise HTTPException(422, "Choose a listed reason.")
    changed = db.execute("UPDATE mistakes SET reason=? WHERE source=? AND rid=?",
                         (reason or None, token, rid))
    if not changed.rowcount:
        raise HTTPException(404, "No submitted mistake for this question.")
    return {"reason":reason or None}


def queue(db, owner, *, pending_only=False):
    stamp = now()
    condition = " AND t.due<=? AND a.result IS NULL" if pending_only else ""
    params = (owner, stamp) if pending_only else (owner,)
    if getattr(db, "postgres", False):
        score = "(a.result::json->>'score')::int,j.value::text"
        records = "LATERAL json_array_elements(src.rows::json) j(value) ON (j.value->>'record_id')=t.rid"
    else:
        score = "json_extract(a.result,'$.score'),j.value"
        records = "json_each(src.rows) j ON json_extract(j.value,'$.record_id')=t.rid"
    tasks = db.execute(f"""SELECT t.source,t.rid,t.day,t.due,t.child,t.scope,m.reason,
        {score}
        FROM practice_state s JOIN review_tasks t ON s.id=t.source
        JOIN mistakes m ON m.source=t.source AND m.rid=t.rid
        JOIN attempts src ON src.id=t.source
        JOIN {records}
        LEFT JOIN attempts a ON a.id=t.child
        WHERE s.owner=?{condition} ORDER BY t.due,t.source,t.rid""", params).fetchall()
    if not tasks:
        return []
    pool, chapters, labels = history_context()
    items = []
    for source,rid,day,due,child,scope,reason,score,raw in tasks:
        row = json.loads(raw)
        cid = labels.get(rid) if matches(row,pool) else None
        pack = pack_item(row)
        title = chapters[cid]["name"] if cid else "Chapter unavailable"
        if pack and pack["chapter"] == cid:
            title = SKILLS[cid][0]
        items.append(dict(source=source, rid=rid, day=day, due=due, ready=due<=stamp,
                          chapter=title, available=bool(cid), subject=row["subject"],
                          reason=REASONS[reason][0] if reason else None, child=child,
                          score=score, scope=scope))
    return items


def unused_questions(db, owner, cid, ctx, *, level=None):
    """Use the same inventory for mentor readiness and actual revision starts."""
    pool, _, labels = ctx
    seen, pixels, families = set(), set(), set()
    for (raw,) in db.execute("""SELECT a.rows FROM attempts a JOIN practice_state s ON s.id=a.id
                               WHERE s.owner=?""", (owner,)):
        for prior in json.loads(raw):
            seen.add(prior["record_id"])
            pixels.add(prior["pixel_sha256"])
            item = pack_item(prior)
            if item and item["chapter"] == cid:
                families.add(item["family"])
    candidates, variants = [], []
    for key, chapter in labels.items():
        if (chapter != cid or key in seen or pool[key]["pixel_sha256"] in pixels
                or pool[key].get("session_set", "practice") != "practice"
                or (level and pool[key].get("study_level") != level)):
            continue
        item = pack_item(pool[key])
        if item and item["chapter"] == cid:
            if item["family"] in families:
                continue
            variants.append(pool[key])
        candidates.append(pool[key])
    return candidates, variants


def launch(db, owner, source, rid, day, rows, ctx):
    from . import mock
    task = db.execute("SELECT due,child FROM review_tasks WHERE source=? AND rid=? AND day=?",
                      (source,rid,day)).fetchone()
    if not task:
        raise HTTPException(404, "Unknown revision task.")
    due, child = task
    if child:
        return {"attempt_id":child}
    if now() < due:
        raise HTTPException(409, "This check is scheduled for later.")
    pool, _, labels = ctx
    row = next(r for r in rows if r["record_id"] == rid)
    cid = labels.get(rid)
    if not cid or not matches(row, pool):
        raise HTTPException(409, "No current verified chapter for this question.")
    candidates, variants = unused_questions(db, owner, cid, ctx, level=row.get("study_level"))
    origin = pack_item(row)
    if not origin or origin["chapter"] != cid:
        variants = []
    if candidates:
        selected = secrets.choice(variants or candidates)
        scope = "skill" if variants else "chapter"
    elif mock.sealed():
        # The source is an owned, graded mistake. Never draw a future mock as a substitute.
        selected = pool[rid]
        scope = "repeat"
    else:
        raise HTTPException(409, "No unused match remains. Repeat from the library for practice only.")
    mock.checked_image(selected)
    child = mock.insert_attempt(db, [selected], owner)
    db.execute("UPDATE review_tasks SET child=?,scope=? WHERE source=? AND rid=? AND day=?",
               (child,scope,source,rid,day))
    return {"attempt_id":child}


def guidance(db, token, rows):
    task = db.execute("""SELECT t.day,t.scope,m.reason FROM review_tasks t
                         JOIN mistakes m ON t.source=m.source AND t.rid=m.rid WHERE child=?""",
                      (token,)).fetchone()
    if not task:
        return None
    day, scope, reason = task
    hint = None
    if day == 0:
        hint = REASONS[reason or "unsure"][1]
        item = pack_item(rows[0])
        if item and scope == "skill":
            hint += " " + SKILLS[item["chapter"]][1]
    if scope == "repeat":
        hint = ("Repeat review · You’ve seen all practice questions for this chapter and class. "
                "Try your original mistake again. " + (hint or "")).strip()
    return dict(day=day,scope=scope,hint=hint)

