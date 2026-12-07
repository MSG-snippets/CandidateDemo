import asyncio
import threading
from functools import lru_cache
from io import BytesIO

import numpy as np
import soundfile
from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel

router = APIRouter(tags=["tts"])

_pipeline_lock = threading.Lock()


class TTSRequest(BaseModel):
    text: str


@lru_cache(maxsize=1)
def _load_pipeline():
    from kokoro_onnx import Kokoro
    return Kokoro("kokoro-v1_0.onnx", "voices-v1_0.bin")


def _get_kokoro_pipeline():
    with _pipeline_lock:
        return _load_pipeline()


@router.post("/tts")
async def synthesise_speech(req: TTSRequest):
    text = req.text  # capture string before crossing executor boundary (F8)
    loop = asyncio.get_running_loop()
    result = await loop.run_in_executor(
        None,
        lambda: list(_get_kokoro_pipeline().create(text, voice="af_heart", speed=1.0, lang="en-us")),
    )
    try:
        samples = np.concatenate([item[-1] for item in result])
    except (ValueError, TypeError, IndexError) as exc:
        raise HTTPException(status_code=500, detail=f"kokoro-onnx output shape unexpected: {exc}") from exc
    buf = BytesIO()
    soundfile.write(buf, samples, samplerate=24000, format="WAV")
    return Response(content=buf.getvalue(), media_type="audio/wav")
