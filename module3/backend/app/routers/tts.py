import asyncio
from io import BytesIO

import numpy as np
import soundfile
from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel

from app.services.tts_pipeline import _get_kokoro_pipeline, synthesise_to_payload

router = APIRouter(tags=["tts"])


class TTSRequest(BaseModel):
    text: str


@router.post("/tts")
async def synthesise_speech(req: TTSRequest):
    text = req.text  # capture string before crossing executor boundary (F8)
    loop = asyncio.get_running_loop()
    result = await loop.run_in_executor(
        None,
        lambda: list(_get_kokoro_pipeline().create(text, voice="af_heart", speed=1.0, lang="en-us")),
    )
    try:
        # kokoro-onnx >=0.6 yields (ndarray, …) then a trailing int sample-rate;
        # older versions yielded tuples where the last element is the audio array.
        arrays = [item for item in result if isinstance(item, np.ndarray)]
        if not arrays:
            arrays = [item[-1] for item in result if hasattr(item, '__getitem__')]
        samplerate = next((item for item in result if isinstance(item, int)), 24000)
        samples = np.concatenate(arrays)
    except (ValueError, TypeError, IndexError) as exc:
        raise HTTPException(status_code=500, detail=f"kokoro-onnx output shape unexpected: {exc}") from exc
    buf = BytesIO()
    soundfile.write(buf, samples, samplerate=samplerate, format="WAV")
    return Response(content=buf.getvalue(), media_type="audio/wav")


class TTSWithCuesRequest(BaseModel):
    text: str
    voice: str = "af_heart"
    session_id: str | None = None
    q_index: int | None = None


@router.post("/tts-with-cues")
async def synthesise_speech_with_cues(req: TTSWithCuesRequest):
    """Return TTS audio (base64 WAV) alongside Rhubarb mouth-cue timeline.

    Response JSON:
      { "audio_b64": str, "cues": list | null, "duration_s": float | null }

    When session_id and q_index are supplied, checks the prefetch cache first.
    ``cues`` is null when the Rhubarb binary is not available; audio_b64 is
    always present so the client can fall back to amplitude-based animation.
    """
    from app.services.tts_prefetch_cache import get_cached
    if req.session_id is not None and req.q_index is not None:
        hit = get_cached(req.session_id, req.q_index, req.voice)
        if hit:
            return hit

    return await synthesise_to_payload(req.text, req.voice)
