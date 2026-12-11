import httpx
from fastapi import HTTPException

HEYGEN_BASE = "https://api.heygen.com"

# in-memory map: interview_id -> heygen_session_id (KTD5)
_sessions: dict[str, str] = {}


class HeyGenService:
    def __init__(self, api_key: str):
        self._api_key = api_key

    def _headers(self) -> dict[str, str]:
        return {"X-Api-Key": self._api_key, "Content-Type": "application/json"}

    async def create_session(self, interview_id: str) -> dict:
        if not self._api_key:
            raise HTTPException(503, "HeyGen API key not configured")
        async with httpx.AsyncClient() as client:
            r = await client.post(
                f"{HEYGEN_BASE}/v1/streaming.new",
                headers=self._headers(),
                json={},
            )
        if not r.is_success:
            raise HTTPException(502, f"HeyGen session create failed: {r.status_code}")
        data = r.json().get("data", {})
        session_id: str = data.get("session_id", "")
        sdp_offer: str = data.get("sdp", "")
        ice_servers: list = data.get("ice_servers", [])
        _sessions[interview_id] = session_id
        return {"session_id": session_id, "sdp_offer": sdp_offer, "ice_servers": ice_servers}

    def _require_session(self, interview_id: str) -> str:
        session_id = _sessions.get(interview_id)
        if not session_id:
            raise HTTPException(404, "No active HeyGen session for this interview")
        return session_id

    async def start_session(self, interview_id: str, sdp_answer: str) -> None:
        session_id = self._require_session(interview_id)
        async with httpx.AsyncClient() as client:
            r = await client.post(
                f"{HEYGEN_BASE}/v1/streaming.start",
                headers=self._headers(),
                json={"session_id": session_id, "sdp": sdp_answer},
            )
        if not r.is_success:
            raise HTTPException(502, f"HeyGen session start failed: {r.status_code}")

    async def speak(self, interview_id: str, text: str) -> None:
        session_id = self._require_session(interview_id)
        async with httpx.AsyncClient() as client:
            r = await client.post(
                f"{HEYGEN_BASE}/v1/streaming.task",
                headers=self._headers(),
                json={"session_id": session_id, "text": text, "task_type": "talk"},
            )
        if not r.is_success:
            raise HTTPException(502, f"HeyGen speak failed: {r.status_code}")

    async def stop_session(self, interview_id: str) -> None:
        session_id = _sessions.pop(interview_id, None)
        if not session_id:
            return
        async with httpx.AsyncClient() as client:
            r = await client.delete(
                f"{HEYGEN_BASE}/v1/streaming.stop",
                headers=self._headers(),
                json={"session_id": session_id},
            )
        # 404 from HeyGen means session already stopped — treat as success
        if not r.is_success and r.status_code != 404:
            raise HTTPException(502, f"HeyGen stop failed: {r.status_code}")
