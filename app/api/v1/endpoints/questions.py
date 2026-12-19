from __future__ import annotations
import json
import re
from pathlib import Path
from fastapi.responses import FileResponse
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func, desc
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.database import get_db
from app.db.models import Question, Chapter, Subject

router = APIRouter()


@router.get("/")
async def list_questions(
    subject_id: Optional[int] = Query(None, description="Filter by Subject (1: Math, 2: Physics, 3: Chemistry)"),
    chapter_id: Optional[int] = Query(None, description="Filter by Chapter ID (1 to 54)"),
    year: Optional[int] = Query(None, description="Filter by Exam Year (2002 to 2025)"),
    shift: Optional[str] = Query(None, description="Filter by Shift (e.g. 'Shift 1', 'Shift 2')"),
    tier: Optional[str] = Query(None, description="Filter by Quality Tier ('T1', 'T2', 'T0')"),
    skip: int = Query(0, ge=0),
    limit: int = Query(25, ge=1, le=100),
    db: AsyncSession = Depends(get_db)
):
    """Lists questions with optional filters and pagination."""
    stmt = select(Question)
    if subject_id:
        stmt = stmt.where(Question.subject_id == subject_id)
    if chapter_id:
        stmt = stmt.where(Question.chapter_id == chapter_id)
    if year:
        stmt = stmt.where(Question.year == year)
    if shift:
        stmt = stmt.where(Question.shift == shift)
    if tier:
        stmt = stmt.where(Question.tier == tier)

    # Count total matching
    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = await db.scalar(count_stmt) or 0

    stmt = stmt.order_by(desc(Question.year), Question.id).offset(skip).limit(limit)
    res = await db.execute(stmt)
    questions = res.scalars().all()

    items = []
    for q in questions:
        opts = []
        if q.options:
            try:
                opts = json.loads(q.options)
            except Exception:
                opts = []
        items.append({
            "id": q.id,
            "record_id": q.record_id,
            "subject_id": q.subject_id,
            "chapter_id": q.chapter_id,
            "year": q.year,
            "shift": q.shift,
            "question_number": q.question_number,
            "question_type": q.question_type,
            "tier": q.tier,
            "needs_review": q.needs_review,
            "stem": q.question_text,
            "options": opts,
            "correct_answer": q.correct_answer,
            "source_paper": q.source_paper,
            "source_page": q.source_page
        })

    return {
        "total": total,
        "skip": skip,
        "limit": limit,
        "items": items
    }


@router.get("/{question_id}")
async def get_question(question_id: int, db: AsyncSession = Depends(get_db)):
    """Fetches full question detail by ID."""
    stmt = select(Question).where(Question.id == question_id)
    q = await db.scalar(stmt)
    if not q:
        raise HTTPException(status_code=404, detail="Question not found")

    opts = []
    if q.options:
        try:
            opts = json.loads(q.options)
        except Exception:
            opts = []

    return {
        "id": q.id,
        "record_id": q.record_id,
        "subject_id": q.subject_id,
        "chapter_id": q.chapter_id,
        "year": q.year,
        "shift": q.shift,
        "question_number": q.question_number,
        "question_type": q.question_type,
        "tier": q.tier,
        "needs_review": q.needs_review,
        "question_text": q.question_text,
        "options": opts,
        "correct_answer": q.correct_answer,
        "solution_text": q.solution_text,
        "source_paper": q.source_paper,
        "source_page": q.source_page,
        "raw_payload": q.raw_payload
    }

@router.get("/source-image/{record_id}")
def question_source_image(record_id: str):
    """Return the local PDF evidence crop, including printed figures and math."""
    match = re.fullmatch(r"([0-9a-f]{16})-(Q[0-9]{3,4})", record_id)
    if not match:
        raise HTTPException(status_code=404, detail="Unknown question")
    root = Path(__file__).resolve().parents[4] / "output" / "pdf_fidelity" / "crops"
    path = root / match[1] / f"{match[2]}.png"
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Source crop unavailable")
    return FileResponse(path, media_type="image/png")
