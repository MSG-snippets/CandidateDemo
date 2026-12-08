import asyncio
import os
import tempfile
import uuid
from datetime import datetime
from functools import lru_cache
from pathlib import Path

from faster_whisper import WhisperModel
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel

from app.database import get_db
from app.models import InterviewSession
from app.services.interviewer import select_questions, score_answer, QuestionGenerationError
from app.services.tts_prefetch_cache import prefetch_tts_cues, evict_session
from app.config import get_settings

_DEFAULT_VOICE = "af_heart"

router = APIRouter(tags=["interview"])
MAX_SCORE_PER_Q = 10.0


@lru_cache(maxsize=1)
def _get_whisper_model(model_name: str) -> WhisperModel:
    # CPU + int8 is a safe default for most dev machines.
    return WhisperModel(model_name, device="cpu", compute_type="int8")


@router.post("/transcribe")
async def transcribe_audio(file: UploadFile = File(...)):
    settings = get_settings()
    if (settings.stt_provider or "").lower() != "faster_whisper":
        raise HTTPException(503, "STT provider not configured")

    audio_bytes = await file.read()
    fname = file.filename or "audio.webm"
    suffix = Path(fname).suffix or ".webm"

    tmp_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(audio_bytes)
            tmp_path = tmp.name

        model_name = (settings.stt_model or "small").strip() or "small"
        model = _get_whisper_model(model_name)
        segments, _info = model.transcribe(tmp_path)
        transcript = "".join(seg.text for seg in segments).strip()
        return {"transcript": transcript}
    finally:
        if tmp_path:
            try:
                os.remove(tmp_path)
            except OSError:
                pass


class StartRequest(BaseModel):
    candidate_id: str
    name: str = "Candidate"
    job_title: str = ""
    skills: list[str] = []


class AnswerRequest(BaseModel):
    answer: str


def _q_payload(session: InterviewSession) -> dict:
    idx = session.current_q
    q = session.questions[idx]
    return {
        "number": idx + 1,
        "total": len(session.questions),
        "text": q["q"],
        "skill": q.get("skill", ""),
        "category": q.get("category", "technical"),
        "source_title": q.get("source_title", ""),
        "source_url": q.get("source_url", ""),
        "source_author": q.get("source_author", ""),
        "source_license": q.get("source_license", ""),
    }


@router.post("/interview/start")
async def start_interview(req: StartRequest, db: AsyncSession = Depends(get_db)):
    # Previously: questions = await select_questions(req.skills or ["Python"])
    try:
        questions = await select_questions(req.skills or ["Python"], num_behavioral=0)
    except QuestionGenerationError as error:
        raise HTTPException(503, f"Interview questions could not be generated: {error}")
    session = InterviewSession(
        id=str(uuid.uuid4()),
        candidate_id=req.candidate_id,
        name=req.name,
        job_title=req.job_title,
        skills=req.skills,
        questions=questions,
        answers=[],
        current_q=0,
        started_at=datetime.utcnow(),
    )
    db.add(session)
    await db.commit()
    await db.refresh(session)

    q0 = session.questions[0]
    asyncio.create_task(prefetch_tts_cues(session.id, 0, q0["q"], _DEFAULT_VOICE))

    return {
        "session_id": session.id,
        "total_questions": len(questions),
        "question": _q_payload(session),
    }


@router.post("/interview/{session_id}/answer")
async def submit_answer(session_id: str, req: AnswerRequest, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(InterviewSession).where(InterviewSession.id == session_id))
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(404, "Session not found")
    if session.completed:
        raise HTTPException(400, "Interview already completed")

    idx = session.current_q
    q = session.questions[idx]
    pts = score_answer(req.answer, q.get("keywords", []))

    answers = list(session.answers or [])
    answers.append({
        "question": q["q"],
        "skill": q.get("skill", ""),
        "category": q.get("category", "technical"),
        "answer": req.answer,
        "score": pts,
        "max_score": MAX_SCORE_PER_Q,
    })
    session.answers = answers
    session.current_q = idx + 1

    # Check if done
    if session.current_q >= len(session.questions):
        session.completed = True
        session.completed_at = datetime.utcnow()
        session.raw_score = sum(a["score"] for a in answers)
        session.max_score = len(answers) * MAX_SCORE_PER_Q
        await db.commit()
        evict_session(session_id)
        pct = round(session.raw_score / session.max_score * 100, 1) if session.max_score else 0
        return {
            "completed": True,
            "result": {
                "session_id": session_id,
                "score": round(session.raw_score, 2),
                "total": session.max_score,
                "percentage": pct,
            },
        }

    await db.commit()
    await db.refresh(session)

    nq = session.questions[session.current_q]
    asyncio.create_task(prefetch_tts_cues(session_id, session.current_q, nq["q"], _DEFAULT_VOICE))

    return {
        "completed": False,
        "question": _q_payload(session),
    }


@router.post("/interview/{session_id}/finish")
async def finish_early(session_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(InterviewSession).where(InterviewSession.id == session_id))
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(404, "Session not found")
    if session.completed:
        pct = round(session.raw_score / session.max_score * 100, 1) if session.max_score else 0
        return {"session_id": session_id, "score": round(session.raw_score or 0, 2), "total": session.max_score or 0, "percentage": pct}

    answers = list(session.answers or [])
    raw = sum(a["score"] for a in answers)
    mx = len(session.questions) * MAX_SCORE_PER_Q
    session.completed = True
    session.completed_at = datetime.utcnow()
    session.raw_score = raw
    session.max_score = mx
    await db.commit()
    evict_session(session_id)
    pct = round(raw / mx * 100, 1) if mx else 0
    return {"session_id": session_id, "score": round(raw, 2), "total": mx, "percentage": pct}


@router.get("/interview/{session_id}/result")
async def get_result(session_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(InterviewSession).where(InterviewSession.id == session_id))
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(404, "Session not found")
    if not session.completed:
        raise HTTPException(400, "Interview not yet completed")

    pct = round(session.raw_score / session.max_score * 100, 1) if session.max_score else 0
    return {
        "session_id": session_id,
        "candidate_id": session.candidate_id,
        "score": round(session.raw_score or 0, 2),
        "total": session.max_score or 0,
        "percentage": pct,
        "answers": session.answers,
    }


@router.get("/module3/result/{candidate_id}")
async def get_result_by_candidate(candidate_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(InterviewSession)
        .where(InterviewSession.candidate_id == candidate_id, InterviewSession.completed == True)
        .order_by(InterviewSession.completed_at.desc())
    )
    session = result.scalars().first()
    if not session:
        raise HTTPException(404, "No completed interview for this candidate")
    pct = round(session.raw_score / session.max_score * 100, 1) if session.max_score else 0
    time_taken = None
    if session.completed_at and session.started_at:
        time_taken = int((session.completed_at - session.started_at).total_seconds())
    return {
        "session_id": session.id,
        "candidate_id": session.candidate_id,
        "score": round(session.raw_score or 0, 2),
        "total": session.max_score or 0,
        "percentage": pct,
        "time_taken_seconds": time_taken,
        "answers": session.answers,
    }


@router.get("/module3/admin/results")
async def admin_results(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(InterviewSession).where(InterviewSession.completed == True).order_by(InterviewSession.completed_at.desc())
    )
    sessions = result.scalars().all()
    return [
        {
            "session_id": s.id,
            "candidate_id": s.candidate_id,
            "name": s.name,
            "job_title": s.job_title,
            "skills": s.skills,
            "score": round(s.raw_score or 0, 2),
            "total": s.max_score or 0,
            "percentage": round((s.raw_score or 0) / (s.max_score or 1) * 100, 1),
            "completed_at": s.completed_at.isoformat() if s.completed_at else None,
        }
        for s in sessions
    ]
