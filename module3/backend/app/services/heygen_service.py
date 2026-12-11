import httpx
import truststore
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update

from app.models import InterviewSession
from app.config import get_settings

# Inject Windows system CA chain so httpx trusts corporate TLS inspection certs
truststore.inject_into_ssl()

_TIMEOUT = httpx.Timeout(connect=15.0, read=30.0, write=15.0, pool=5.0)

def _http_client() -> httpx.AsyncClient:
    """httpx client using system CA chain (corporate proxy TLS interception)."""
    return httpx.AsyncClient(timeout=_TIMEOUT)

def _heygen_base() -> str:
    return get_settings().heygen_base_url


class HeyGenService:
    def __init__(self, api_key: str):
        self._api_key = api_key

    def _headers(self) -> dict[str, str]:
        return {"X-Api-Key": self._api_key, "Content-Type": "application/json"}

    async def create_session(self, interview_id: str, db: AsyncSession) -> dict:
        if not self._api_key:
            raise HTTPException(503, "HeyGen API key not configured")
        cfg = get_settings()
        body: dict = {}
        if cfg.heygen_avatar_id:
            body["avatar_id"] = cfg.heygen_avatar_id
            body["avatar_style"] = cfg.heygen_avatar_style
        async with _http_client() as client:
            r = await client.post(
                f"{_heygen_base()}/v1/streaming.new",
                headers=self._headers(),
                json=body,
            )
        if not r.is_success:
            raise HTTPException(502, f"HeyGen session create failed: {r.status_code}")
        data = r.json().get("data", {})
        session_id: str = data.get("session_id", "")
        sdp_offer: str = data.get("sdp", "")
        ice_servers: list = data.get("ice_servers", [])
        await db.execute(
            update(InterviewSession)
            .where(InterviewSession.id == interview_id)
            .values(heygen_session_id=session_id)
        )
        return {"session_id": session_id, "sdp_offer": sdp_offer, "ice_servers": ice_servers}

    async def _require_session(self, interview_id: str, db: AsyncSession) -> str:
        row = (await db.execute(
            select(InterviewSession.heygen_session_id).where(InterviewSession.id == interview_id)
        )).scalar_one_or_none()
        if not row:
            raise HTTPException(404, "No active HeyGen session for this interview")
        return row

    async def start_session(self, interview_id: str, sdp_answer: str, db: AsyncSession) -> None:
        session_id = await self._require_session(interview_id, db)
        async with _http_client() as client:
            r = await client.post(
                f"{_heygen_base()}/v1/streaming.start",
                headers=self._headers(),
                json={"session_id": session_id, "sdp": sdp_answer},
            )
        if not r.is_success:
            raise HTTPException(502, f"HeyGen session start failed: {r.status_code}")

    async def speak(self, interview_id: str, text: str, db: AsyncSession) -> None:
        session_id = await self._require_session(interview_id, db)
        async with _http_client() as client:
            r = await client.post(
                f"{_heygen_base()}/v1/streaming.task",
                headers=self._headers(),
                json={"session_id": session_id, "text": text, "task_type": "talk"},
            )
        if not r.is_success:
            raise HTTPException(502, f"HeyGen speak failed: {r.status_code}")

    async def stop_session(self, interview_id: str, db: AsyncSession) -> None:
        row = (await db.execute(
            select(InterviewSession.heygen_session_id).where(InterviewSession.id == interview_id)
        )).scalar_one_or_none()
        if not row:
            return
        await db.execute(
            update(InterviewSession)
            .where(InterviewSession.id == interview_id)
            .values(heygen_session_id=None)
        )
        async with _http_client() as client:
            r = await client.delete(
                f"{_heygen_base()}/v1/streaming.stop",
                headers=self._headers(),
                json={"session_id": row},
            )
        # 404 from HeyGen means session already stopped — treat as success
        if not r.is_success and r.status_code != 404:
            raise HTTPException(502, f"HeyGen stop failed: {r.status_code}")
