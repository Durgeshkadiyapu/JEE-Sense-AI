"""Local practice and balanced mocks from individually reviewed PDF crops."""
import hashlib
import io
import json
import random
import secrets
import sqlite3
from copy import deepcopy
from threading import Lock
from collections import Counter
from contextlib import closing
from decimal import Decimal, InvalidOperation
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query, Request, Depends
from fastapi.responses import FileResponse, Response
from PIL import Image

from . import revision as learning, simulator, performance, recommendations

from . import accounts, library_search, study
from app.db import student_store

router = APIRouter()
router.include_router(accounts.router, prefix="/account")
BANK = Path(__file__).resolve().parents[4] / "output/source_question_bank"
SUBJECTS = ("Mathematics", "Physics", "Chemistry")


PREVIEW_ROWS = None
ARCHIVE_ROWS = {}


def sealed():
    return bool(PREVIEW_ROWS and "session_set" in (next(iter(PREVIEW_ROWS.values())) or {}))


def can_practise(row, level=None):
    return (row.get("session_set", "practice") == "practice"
            and (level not in ("11", "12") or row.get("study_level", level) == level))



def _sources():
    yield BANK / "validated.jsonl"
    april = BANK / "april2026/extracted.jsonl"
    if april.exists():
        yield april


def source_rows():
    for path in _sources():
        with path.open(encoding="utf8") as stream:
            for line in stream:
                yield json.loads(line)


_catalog_lock = Lock()
_catalog_snapshot = None


def _catalog_inputs():
    # Read the exact bytes we hash. Even same-size changes with a restored
    # timestamp must invalidate an approval. Review order determines precedence.
    reviews = sorted((BANK / "reviews").glob("question-review-batch-*.json"))
    return [(path, path.read_bytes()) for path in [*reviews, *_sources()]]


def catalog():
    global _catalog_snapshot
    if PREVIEW_ROWS is not None:
        return deepcopy(PREVIEW_ROWS)
    with _catalog_lock:
        inputs = _catalog_inputs()
        signature = tuple((p, hashlib.sha256(raw).digest()) for p, raw in inputs)
        if _catalog_snapshot is None or _catalog_snapshot[0] != signature:
            approved = _approved_rows(inputs)
            containers = {k for row in approved.values() for k, value in row.items()
                          if isinstance(value, (list, dict))}
            _catalog_snapshot = signature, approved, containers
        _, rows, containers = _catalog_snapshot
    # Request handlers can annotate rows. Never share mutable containers.
    copies = {rid: row.copy() for rid, row in rows.items()}
    for row in copies.values():
        for key in containers:
            if key in row:
                row[key] = deepcopy(row[key])
    return copies


def _approved_rows(inputs):
    reviews = {}
    for path, raw in inputs:
        if path.suffix == ".json":
            reviews.update(json.loads(raw))
    eligible = {}
    for row in (json.loads(line.decode("utf8")) for path, raw in inputs
                if path.suffix == ".jsonl" for line in io.BytesIO(raw)):
        if row.get("flags"):
            continue
        if row["record_id"] in reviews:
            review = reviews.get(row["record_id"])
            if not review or review["status"] != "approved":
                continue
            if (review["sha256"], review["answer"], review["paper_sha256"], review["question_type"]) != (
                row["pixel_sha256"], row["printed_answer"], row["paper_sha256"], row["type"]
            ):
                continue
            eligible[row["record_id"]] = {**row, "subject": review["subject"]}
    return eligible


def checked_image(row):
    try:
        raw = (BANK / row["image"]).read_bytes()
        with Image.open(io.BytesIO(raw)) as im:
            if hashlib.sha256(im.convert("RGB").tobytes()).hexdigest() != row["pixel_sha256"]:
                raise HTTPException(409, "Question image changed after review.")
    except OSError:
        raise HTTPException(409, "Question image unavailable. Review required.") from None
    return raw


def guest_database():
    return BANK / "local_attempts.sqlite3"


def attempts(owner=None):
    if owner and owner.startswith("user:"):
        return student_store.StudentDB(owner)
    db = sqlite3.connect(guest_database(), timeout=10)
    db.execute("CREATE TABLE IF NOT EXISTS attempts (id TEXT PRIMARY KEY, rows TEXT, result TEXT)")
    db.execute("""CREATE TABLE IF NOT EXISTS practice_state (
        id TEXT PRIMARY KEY REFERENCES attempts(id), owner TEXT NOT NULL,
        revision INTEGER NOT NULL DEFAULT 0, answers TEXT NOT NULL DEFAULT '{}',
        updated TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
    db.execute("CREATE INDEX IF NOT EXISTS practice_owner ON practice_state(owner,updated DESC)")
    learning.setup(db)
    simulator.setup(db)
    db.execute(student_store.student_data.TABLE)
    return db


@router.get("/student")
def student(request: Request):
    response = FileResponse(Path(__file__).with_name("mock_student.html"), media_type="text/html")
    ensure_guest(request,response)
    return response


@lru_cache(maxsize=1)
def keyword_index(path, modified):
    with path.open(encoding="utf8") as stream:
        records = (json.loads(line) for line in stream)
        return {r["record_id"]: (r["content"]["stem_text"] or "").casefold() for r in records}


@lru_cache(maxsize=1)
def _chapter_decisions(raw):
    return tuple(json.loads(line) for line in io.BytesIO(raw))


def reviewed_chapters(pool, *, supplemental=False):
    syllabus = json.loads((Path(__file__).resolve().parents[4] / "scripts/syllabus_seed.json").read_text(encoding="utf8"))
    subjects = {s["id"]: s["name"] for s in syllabus["subjects"]}
    chapters = {c["id"]: {"id": c["id"], "name": c["name"], "subject": subjects[c["subject_id"]], "count": 0}
                for c in syllabus["chapters"]}
    assignments = {}
    path = BANK / "chapter_index.jsonl"
    if path.exists():
        for decision in _chapter_decisions(path.read_bytes()):
            rid = decision["record_id"]
            row = pool.get(rid)
            chapter = chapters.get(decision["chapter_id"])
            if supplemental and decision["status"] == "outside_syllabus" and row:
                from . import coaching
                archived = coaching.supplemental(pool, [deepcopy(decision)])
                if rid in archived:
                    cid, title = archived[rid]
                    chapters.setdefault(cid, dict(id=cid, name=title, subject=row["subject"],
                                                  count=0, supplemental=True))
                    assignments[rid] = cid
                continue
            if decision["status"] != "verified" or not row or not chapter or decision["chapter_id"] >= 101:
                continue
            if (decision["pixel_sha256"], decision["paper_sha256"], decision["printed_answer"],
                decision["subject"], chapter["subject"]) != (row["pixel_sha256"], row["paper_sha256"],
                row["printed_answer"], row["subject"], row["subject"]):
                continue
            assignments[rid] = chapter["id"]
    for chapter_id in assignments.values():
        chapters[chapter_id]["count"] += 1
    return chapters, assignments


def study_context(pool=None):
    """Extended catalogue for browsing and tutoring. Exams keep reviewed_chapters."""
    if pool is None:
        pool=catalog()
    if (BANK/"chapter_index.jsonl").exists():
        chapters,labels=reviewed_chapters(pool,supplemental=True)
    else:
        chapters,labels=reviewed_chapters(pool)
    return pool,chapters,labels


@router.get("/library")
def library(q: str = "", subject: str = "", year: str = "", kind: str = "",
            offset: int = Query(0, ge=0), limit: int = Query(6, ge=1, le=30), chapter: int | None = None,
            mode: str = "exact", worked: bool = False, supplemental: bool = False,
            sort: str = "relevance", figures: bool = False, years_in: str = "",
            saved_only: bool = False, request: Request = None, response: Response = None, level: str = ""):
    if sort not in {"relevance", "newest", "oldest"} or len(years_in)>200:
        raise HTTPException(422, "Invalid library filters.")
    subset = None
    chosen_years = set(years_in.split(",")) if years_in else None
    from . import coaching
    if mode not in {"exact", "bm25", "semantic", "hybrid"} or len(q)>240:
        raise HTTPException(422, "Invalid search mode or query longer than 240 characters.")
    if level not in ("", "11", "12"):
        raise HTTPException(422, "Unknown study level.")
    # Students may type their class and subject instead of choosing the facets.
    # Narrow existing filters only. A conflicting filter must yield an empty list.
    conflict = False
    if sealed() and mode in ("hybrid", "semantic"):
        from app.bank525 import query_scope
        q, subject, level, conflict = query_scope(q, subject, level)
    pool = {k:r for k,r in catalog().items() if can_practise(r, level)}
    _, topics, assignments = study_context(pool)
    if saved_only:
        owner = guest(request, response)
        with closing(attempts(owner)) as db:
            study.guard(db, owner)
            subset = set()
            for rid, raw in db.execute(
                "SELECT item,payload FROM student_data WHERE owner=? AND bucket='paper'", (owner,)
            ):
                paper = json.loads(raw)
                if (rid in pool and paper.get("bookmarked")
                        and pool[rid]["pixel_sha256"] == paper.get("pixel_sha256")):
                    subset.add(rid)
    include_legacy = supplemental or (chapter is not None and chapter >= 101)
    chapters = {cid: topic for cid,topic in topics.items() if cid < 101 or include_legacy}
    counts = Counter(row["subject"] for row in pool.values())
    years = [] if sealed() else sorted({row["paper"][8:12] for row in pool.values()}, reverse=True)
    terms = q.casefold().split()
    index_file = BANK.parent / "records.jsonl"
    index = keyword_index(index_file, index_file.stat().st_mtime_ns) if terms else {}
    query = q.strip()
    lookup = any(term.startswith(("jeemain_", "sense-original-v1-", "sense-original-v2-")) or "-q" in term or
                 (len(term)>=8 and all(c in "0123456789abcdef" for c in term)) for term in terms)
    ranked = bool(terms) and mode != "exact" and not lookup
    from . import hybrid
    reviewed = hybrid.reviewed_ids(pool) if worked else set()
    matches = []
    for rid, row in pool.items():
        if conflict or (subset is not None and rid not in subset):
            continue
        if chosen_years and row["paper"][8:12] not in chosen_years:
            continue
        if figures and not row.get("diagram") and not (coaching.CUES.get(rid, {}).get("kind") == "figure" and coaching.cue_for(row)):
            continue
        if subject and row["subject"] != subject or year and row["paper"][8:12] != year:
            continue
        if chapter is not None and assignments.get(rid) != chapter:
            continue
        if worked and rid not in reviewed and not learning.worked_solution(row):
            continue
        if kind and row["type"] != kind:
            continue
        if ranked or not terms:
            matches.append(row)
            continue
        if sealed() and lookup:
            if query.casefold() == rid.casefold():
                matches.append(row)
            continue
        searchable = " ".join((index.get(rid, row.get("stem_text", "").casefold()), rid.lower(), row["paper"].lower()))
        if all(term in searchable for term in terms):
            matches.append(row)
    used = "exact"
    if ranked:
        ids = tuple(sorted(pool))
        docs = tuple(library_search.stem(index.get(k, pool[k].get("stem_text", ""))) for k in ids)
        folder = BANK / "search"
        stamp = tuple(p.stat().st_mtime_ns if p.is_file() else None for p in
                      (folder/"search.npz",folder/"tokenizer.json",folder/"model_optimized.onnx"))
        engine = library_search.cached_index(ids, docs, folder, stamp)
        allowed = {r["record_id"] for r in matches}
        if sealed():
            from app.bank525 import rank_practice
            order, used = rank_practice(engine,query,allowed,mode)
        else:
            order, used = engine.rank(query,allowed,mode)
        matches = [pool[k] for k in order]
    else:
        matches.sort(key=lambda row: (row["paper"], -row["question_number"]), reverse=True)
    if sort != "relevance":
        matches.sort(key=lambda row: row["question_number"])
        matches.sort(key=lambda row: row["paper"], reverse=sort == "newest")
    fields = ("record_id", "subject", "type", "paper", "question_number")
    def item(row):
        cid=assignments.get(row["record_id"])
        return {**{k:row[k] for k in fields}, "chapter_id":cid if cid in chapters else None,
                "study_topic_id":cid, "study_topic":topics.get(cid,{}).get("name"),
                "supplemental":bool(cid and cid>=101), **({"level":row["study_level"],
                  "practice_topic":student_pages.LAYOUTS[row["record_id"]]["topic"]} if "study_level" in row else {})}
    return {"search_mode": used, "total": len(matches), "bank_total": len(pool), "subjects": counts, "years": years,
            "chapters": list(chapters.values()), "chapter_verified": sum(cid<101 for cid in assignments.values()),
            "items": [item(row) for row in matches[offset:offset+limit]]}


def review_catalog():
    return {**catalog(), **ARCHIVE_ROWS} if ARCHIVE_ROWS else catalog()


def owned_reviews(db, owner, requested, pool):
    """Grant access only to matching, completed attempts or a saved legacy paper."""
    needed = set(requested)
    eligible = set()
    if not sealed() or not needed:
        return eligible
    for (raw,) in db.execute("""SELECT a.rows FROM attempts a
            JOIN practice_state s ON a.id=s.id WHERE s.owner=? AND a.result IS NOT NULL""", (owner,)):
        for item in json.loads(raw):
            rid = item["record_id"]
            if rid in needed and learning.matches(item, pool):
                eligible.add(rid)
        if needed == eligible:
            break
    for rid in (needed - eligible) & ARCHIVE_ROWS.keys():
        paper, _ = student_store.student_data.read(db, owner, "paper", rid)
        if paper.get("pixel_sha256") == ARCHIVE_ROWS[rid]["pixel_sha256"]:
            eligible.add(rid)
    return eligible


def approved_question(rid, owner=None):
    pool = review_catalog()
    row = pool.get(rid)
    if row and can_practise(row):
        return row
    if row and owner and sealed():
        with closing(attempts(owner)) as db:
            study.guard(db, owner)
            if rid in owned_reviews(db, owner, [rid], pool):
                return row
    raise HTTPException(404, "Question unavailable.")


# New attempts have an owner. Legacy attempts are deliberately left unclaimed.
GUEST_COOKIE = "jee_practice_guest"


def guest(request: Request, response: Response):
    response.headers["Cache-Control"] = "private, no-store"
    user = accounts.identity(request)
    return user[0] if user else ensure_guest(request, response)


def ensure_guest(request: Request, response: Response):
    response.headers["Cache-Control"] = "private, no-store"
    value = request.cookies.get(GUEST_COOKIE)
    if not value or len(value) != 43 or not value.isascii():
        value = secrets.token_urlsafe(32)
        response.set_cookie(GUEST_COOKIE, value, max_age=30*86400, httponly=True,
                            secure=request.url.scheme == "https", samesite="strict")
    return hashlib.sha256(value.encode()).hexdigest()


@router.get("/library/{rid}/image")
def library_image(rid: str, owner: str = Depends(guest)):
    return Response(checked_image(approved_question(rid, owner)), media_type="image/png",
                    headers={"Cache-Control":"private, no-store"})


def create_attempt(rows, owner):
    for row in rows:
        checked_image(row)
    with closing(attempts(owner)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        study.guard(db, owner)
        token = insert_attempt(db, rows, owner)
    return public_attempt(token, rows)


def insert_attempt(db, rows, owner):
    token = secrets.token_urlsafe(32)
    db.execute("INSERT INTO attempts(id,rows) VALUES (?,?)", (token,json.dumps(rows)))
    db.execute("INSERT INTO practice_state(id,owner) VALUES (?,?)", (token,owner))
    return token


def attempt_item(row):
    item = {k:row[k] for k in ("record_id","subject","type")}
    if sealed() and row.get("session_set"):
        prompt = student_pages.verified_layout(row).get("prompt")
        if prompt:
            item["prompt"] = prompt
        if row.get("repeat_practice"):
            item["repeat"] = True
    return item


def public_attempt(token, rows):
    return {"attempt_id": token, "total_questions": len(rows), "breakdown": Counter(r["subject"] for r in rows),
            "questions": [attempt_item(r) for r in rows]}


def attempt(db, token, owner):
    found = db.execute("""SELECT a.rows,a.result,s.answers,s.revision
                          FROM attempts a JOIN practice_state s ON s.id=a.id
                          WHERE a.id=? AND s.owner=?""", (token,owner)).fetchone()
    if found is None:
        raise HTTPException(404, "Unknown attempt.")
    rows, result, answers, revision = found
    return json.loads(rows), json.loads(result) if result else None, json.loads(answers), revision


@router.get("/attempts")
def history(owner: str = Depends(guest), offset: int = Query(0,ge=0)):
    with closing(attempts(owner)) as db:
        stats = ("json_array_length(a.rows::json),(a.result::json->>'score')::int"
                 if getattr(db, "postgres", False)
                 else "json_array_length(a.rows),json_extract(a.result,'$.score')")
        rows = db.execute(f"""SELECT a.id,s.updated,{stats},s.revision,t.deadline
                            FROM practice_state s JOIN attempts a ON a.id=s.id
                            LEFT JOIN timed_exam t ON t.id=a.id WHERE s.owner=? ORDER BY s.updated DESC,s.rowid DESC
                            LIMIT 11 OFFSET ?""",(owner,offset)).fetchall()
    return {"more":len(rows)>10,"items":[dict(attempt_id=t,updated=str(u)[:19],total=n,score=s,revision=v,deadline=d)
                                       for t,u,n,s,v,d in rows[:10]]}


@router.get("/attempt/{token}")
def resume(token: str, owner: str = Depends(guest)):
    with closing(attempts(owner)) as db:
        rows, result, answers, revision = attempt(db, token, owner)
        info = simulator.state(db, token)
        if info and not result and info["server_time"] >= info["deadline"]:
            submit(token,None,0,owner)
            rows, result, answers, revision = attempt(db, token, owner)
        if result is not None or not info:
            study.guard(db, owner)
        guidance = learning.guidance(db, token, rows)
        navigation = student_store.student_data.read(db, owner, "navigation", token)[0] if not info else {}
    return dict(public_attempt(token,rows), exam=info, navigation=navigation, guidance=guidance, answers=answers, revision=revision, result=result)


@router.get("/attempt/{token}/image/{rid}")
def image(token: str, rid: str, owner: str = Depends(guest)):
    with closing(attempts(owner)) as db:
        rows, _, _, _ = attempt(db, token, owner)
    for row in rows:
        if row["record_id"] == rid:
            return Response(checked_image(row), media_type="image/png",
                            headers={"Cache-Control":"private, no-store"})
    raise HTTPException(404, "Unknown question.")


def validate_answers(rows, answers):
    kinds = {r["record_id"]:r["type"] for r in rows}
    clean = {}
    for rid, raw in answers.items():
        if rid not in kinds:
            raise HTTPException(422, "Unexpected question.")
        value = raw.strip()
        if not value:
            continue
        if len(value)>80:
            raise HTTPException(422, "Answer too long.")
        if kinds[rid]=="NUMERICAL":
            if sealed() and not value.lstrip("+-").isascii():
                raise HTTPException(422, "Enter a whole number.")
            if sealed() and not (value[1:] if value[:1] in ("+", "-") else value).isdigit():
                raise HTTPException(422, "Enter a whole number.")
            try:
                if not Decimal(value).is_finite() or "_" in value:
                    raise InvalidOperation
            except InvalidOperation:
                raise HTTPException(422, "Enter a finite number.")
        elif value not in {"1","2","3","4"}:
            raise HTTPException(422, "Select an option from 1 to 4.")
        clean[rid] = value
    return clean


def grade(rows, answers):
    details = []
    for row in rows:
        rid = row["record_id"]
        value, key = answers.get(rid,""), row["printed_answer"]
        correct = value == key
        if value and row["type"]=="NUMERICAL":
            correct = Decimal(value)==Decimal(key)
        details.append(dict(record_id=rid,response=value,printed_answer=key,
                            marks=(4 if correct else -1) if value else 0))
    return dict(score=sum(q["marks"] for q in details), maximum=4*len(rows),questions=details)


def check_revision(expected, actual):
    if expected != actual:
        raise HTTPException(409, "This attempt changed in another tab. Reload the saved version.")


@router.put("/attempt/{token}/practice-draft")
def practice_draft(token: str, draft: simulator.Draft, owner: str = Depends(guest)):
    """Save practice navigation and answers under the same optimistic lock."""
    with closing(attempts(owner)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        rows, result, previous, actual = attempt(db, token, owner)
        if simulator.state(db, token) or result is not None:
            raise HTTPException(409, "Only open practice attempts accept this draft.")
        check_revision(draft.revision, actual)
        study.guard(db, owner)
        flags, visited = draft.navigation(len(rows))
        clean = validate_answers(rows, draft.answers)
        if any(i not in visited and row["record_id"] in clean for i, row in enumerate(rows)):
            raise HTTPException(422, "Visit the question before answering.")
        state = dict(position=draft.position, flagged=sorted(flags), visited=sorted(visited))
        docs = student_store.student_data
        old, version = docs.read(db, owner, "navigation", token)
        if old != state or clean != previous:
            docs.write(db, owner, "navigation", token, version, state)
            db.execute("""UPDATE practice_state SET answers=?,revision=revision+1,
                          updated=CURRENT_TIMESTAMP WHERE id=?""", (json.dumps(clean), token))
            actual += 1
        return {"revision": actual}


@router.put("/attempt/{token}/answers")
def save(token: str, answers: dict[str,str], revision: int = Query(ge=0), owner: str = Depends(guest)):
    """Replace the entire draft. A blank or omitted answer clears that item."""
    with closing(attempts(owner)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        rows, result, previous, actual = attempt(db, token, owner)
        if simulator.state(db,token):
            raise HTTPException(409, "Use the timed exam draft endpoint.")
        if result is not None:
            raise HTTPException(409, "Already submitted. Reload to see the score.")
        study.guard(db, owner)
        check_revision(revision,actual)
        clean = validate_answers(rows, answers)
        if clean != previous:
            db.execute("""UPDATE practice_state SET answers=?,revision=revision+1,
                          updated=CURRENT_TIMESTAMP WHERE id=?""", (json.dumps(clean),token))
            actual += 1
        return {"revision":actual}


@router.post("/attempt/{token}/submit")
def submit(token: str, answers: dict[str,str] | None = None, revision: int = Query(0,ge=0),
           owner: str = Depends(guest)):
    return _finalize(token, answers, revision, owner)


def _finalize(token, answers, revision, owner, *, sweep=False):
    with closing(attempts(owner)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        rows, result, saved, actual = attempt(db, token, owner)
        info = simulator.state(db,token)
        if sweep:
            if result is not None or not info or info["server_time"] < info["deadline"]:
                return
        elif result is not None or not info or info["server_time"] >= info["deadline"]:
            study.guard(db, owner)
        if result is not None:
            return result
        expired = bool(info and info["server_time"] >= info["deadline"])
        if not expired:
            check_revision(revision,actual)
            if info and answers is not None:
                raise HTTPException(422, "Save exam responses before submitting.")
        clean = saved if answers is None or expired else validate_answers(rows,answers)
        result = grade(rows,clean)
        if info:
            simulator.add_report(db,token,info,rows,result,expired)
        if not info:
            nav, _ = student_store.student_data.read(db, owner, "navigation", token)
            if nav:
                for i, item in enumerate(result["questions"]):
                    item["flagged"] = i in nav["flagged"]
        learning.schedule(db, token, result, {r["record_id"] for r in rows if "retry_of" in r})
        db.execute("UPDATE attempts SET result=? WHERE id=?", (json.dumps(result),token))
        db.execute("""UPDATE practice_state SET answers=?,revision=revision+1,
                      updated=CURRENT_TIMESTAMP WHERE id=?""",(json.dumps(clean),token))
        # Legacy databases may contain overlapping exams. Persist the finish,
        # but withhold the answer key until the remaining exam ends.
        blocked = info and not sweep and simulator.active(db, owner)
    if blocked:
        raise HTTPException(409, "Submitted. Finish the other active exam to view answers.")
    return result


@router.post("/library/{rid}/practice")
def practice_question(rid: str, owner: str = Depends(guest)):
    return create_attempt([approved_question(rid, owner)],owner)


@router.get("/generate", deprecated=True)
@router.post("/attempts")
def generate_mock_test(num_questions: int = Query(30, ge=1, le=300), prefer_recent: bool = False, owner: str = Depends(guest)):
    pools = {name: [] for name in SUBJECTS}
    for row in catalog().values():
        if can_practise(row) and (not prefer_recent or sealed() or int(row["paper"][8:12]) >= 2020):
            pools[row["subject"]].append(row)
    base, extra = divmod(num_questions, 3)
    spare = [s for s in pools if len(pools[s]) > base]
    if min(map(len, pools.values())) < base or len(spare) < extra:
        raise HTTPException(409, {"message": "Too few approved questions for this format.",
                                  "available_by_subject": {s: len(v) for s,v in pools.items()}})
    extras = random.sample(spare, extra)
    rows = [r for s,pool in pools.items() for r in random.sample(pool, base + int(s in extras))]
    return create_attempt(rows,owner)


@router.get("/revision/topics")
def revision_topics():
    return learning.topics()


@router.get("/revision")
def revision_queue(owner: str = Depends(guest)):
    with closing(attempts(owner)) as db:
        return learning.queue(db, owner)


@router.get("/attempt/{token}/review")
def review_attempt(token: str, owner: str = Depends(guest)):
    with closing(attempts(owner)) as db:
        rows, result, _, _ = attempt(db, token, owner)
        study.guard(db, owner)
        return learning.review(db, token, owner, rows, result)


@router.put("/attempt/{token}/review/{rid}")
def reflect(token: str, rid: str, reason: str, owner: str = Depends(guest)):
    with closing(attempts(owner)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        attempt(db, token, owner)
        return learning.record_reason(db, token, rid, reason)


@router.post("/attempt/{token}/revision/{rid}/{day}")
def start_revision(token: str, rid: str, day: int, owner: str = Depends(guest)):
    ctx = learning.history_context()
    with closing(attempts(owner)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        rows, _, _, _ = attempt(db, token, owner)
        study.guard(db, owner)
        return learning.launch(db, owner, token, rid, day, rows, ctx)



@router.get("/simulator")
def exam_page(request: Request):
    response = FileResponse(Path(__file__).with_name("simulator.html"), media_type="text/html")
    ensure_guest(request,response)
    return response


@router.post("/exams")
def start_exam(owner: str = Depends(guest)):
    return simulator.create(owner)


@router.put("/exams/{token}")
def save_exam(token: str, draft: simulator.Draft, owner: str = Depends(guest)):
    with closing(attempts(owner)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        rows, result, _, actual = attempt(db, token, owner)
        if result:
            raise HTTPException(409, "Exam already submitted.")
        return simulator.save(db,token,rows,draft,actual,simulator.state(db,token))


@router.get("/performance")
def student_performance(days: int = 30, owner: str = Depends(guest)):
    if days not in (0, 7, 30):
        raise HTTPException(422, "Choose 7, 30, or 0 for all time.")
    with closing(attempts(owner)) as db:
        db.execute("BEGIN")
        return performance.summarize(db, owner, days, SUBJECTS)


@router.get("/recommendations")
def suggestions(owner: str = Depends(guest)):
    with closing(attempts(owner)) as db, db:
        db.execute("BEGIN")
        return recommendations.report(db, owner)


@router.post("/recommendations/{rid}")
def start_suggestion(rid: str, owner: str = Depends(guest)):
    with closing(attempts(owner)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        ctx = learning.context()
        result = recommendations.report(db, owner, ctx)
        if not any(item["rid"] == rid for item in result["items"]):
            raise HTTPException(409, "This suggestion has changed. Refresh Revision to try again.")
        row = dict(ctx[0][rid], recommendation_v1={"started": learning.now()})
        checked_image(row)
        token = insert_attempt(db, [row], owner)
    return public_attempt(token, [row])



@router.post("/assistant")
def study_assistant(body: study.Request, owner: str = Depends(guest)):
    return study.answer(body.question, owner)


@router.get("/assistant/{rid}/image")
def cited_image(rid: str, owner: str = Depends(guest)):
    with closing(attempts(owner)) as db:
        study.guard(db, owner)
    return Response(checked_image(approved_question(rid)), media_type="image/png",
                    headers={"Cache-Control": "private, no-store"})


from . import student as student_pages  # noqa: E402  (routes depend on guest)
router.include_router(student_pages.router)
