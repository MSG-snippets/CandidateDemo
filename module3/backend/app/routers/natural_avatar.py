from functools import lru_cache

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.config import get_settings
from app.services.natural_avatar import AvatarClips

router = APIRouter(prefix='/presenter', tags=['natural-presenter'])


@lru_cache(maxsize=1)
def get_avatar_clips():
    return AvatarClips(get_settings())


class ClipRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


@router.get('/capabilities')
def capabilities():
    return get_avatar_clips().capabilities()


@router.post('/clips')
def create_clip(body: ClipRequest):
    text = body.text.strip()
    if not text:
        raise HTTPException(422, 'Question text is required')
    try:
        return get_avatar_clips().submit(text)
    except OverflowError as exc:
        raise HTTPException(429, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from exc


@router.get('/clips/{job_id}')
def clip_status(job_id: str):
    try:
        return get_avatar_clips().status(job_id)
    except KeyError as exc:
        raise HTTPException(404, 'Clip not found') from exc


@router.get('/clips/{job_id}/video')
def clip_video(job_id: str):
    try:
        return FileResponse(get_avatar_clips().video(job_id), media_type='video/mp4')
    except FileNotFoundError as exc:
        raise HTTPException(404, 'Clip is not ready') from exc
