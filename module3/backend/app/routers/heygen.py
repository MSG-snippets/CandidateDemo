from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database import get_db
from app.models import InterviewSession
from app.config import get_settings
from app.services.heygen_service import HeyGenService

router = APIRouter(prefix="/heygen", tags=["heygen"])


def _get_heygen_service() -> HeyGenService:
    return HeyGenService(get_settings().heygen_api_key)


async def _verify_interview(interview_id: str, db: AsyncSession = Depends(get_db)) -> str:
    """Verify interview_id refers to a known InterviewSession (R10, R11)."""
    row = (await db.execute(
        select(InterviewSession.id).where(InterviewSession.id == interview_id)
    )).scalar_one_or_none()
    if row is None:
        raise HTTPException(401, "Invalid interview session")
    return interview_id


class CreateSessionBody(BaseModel):
    interview_id: str


class StartSessionBody(BaseModel):
    sdp_answer: str


class SpeakBody(BaseModel):
    text: str


@router.post("/session")
async def create_session(
    body: CreateSessionBody,
    db: AsyncSession = Depends(get_db),
    svc: HeyGenService = Depends(_get_heygen_service),
):
    await _verify_interview(body.interview_id, db)
    return await svc.create_session(body.interview_id)


@router.post("/session/{interview_id}/start", status_code=200)
async def start_session(
    body: StartSessionBody,
    interview_id: str = Depends(_verify_interview),
    svc: HeyGenService = Depends(_get_heygen_service),
):
    await svc.start_session(interview_id, body.sdp_answer)
    return {"status": "ok"}


@router.post("/session/{interview_id}/speak", status_code=200)
async def speak(
    body: SpeakBody,
    interview_id: str = Depends(_verify_interview),
    svc: HeyGenService = Depends(_get_heygen_service),
):
    await svc.speak(interview_id, body.text)
    return {"status": "ok"}


@router.delete("/session/{interview_id}", status_code=204)
async def stop_session(
    interview_id: str = Depends(_verify_interview),
    svc: HeyGenService = Depends(_get_heygen_service),
):
    await svc.stop_session(interview_id)
