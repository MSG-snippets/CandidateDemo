import asyncio
from functools import lru_cache
from io import BytesIO

import numpy as np
import soundfile
from fastapi import APIRouter
from fastapi.responses import Response
from pydantic import BaseModel

router = APIRouter(tags=["tts"])


class TTSRequest(BaseModel):
    text: str


@lru_cache(maxsize=1)
def _get_kokoro_pipeline():
    from kokoro_onnx import Kokoro
    return Kokoro("kokoro-v1_0.onnx", "voices-v1_0.bin")


@router.post("/tts")
async def synthesise_speech(req: TTSRequest):
    loop = asyncio.get_running_loop()
    result = await loop.run_in_executor(
        None,
        lambda: list(_get_kokoro_pipeline().create(req.text, voice="af_heart", speed=1.0, lang="en-us")),
    )
    samples = np.concatenate([audio for _, _, audio in result])
    buf = BytesIO()
    soundfile.write(buf, samples, samplerate=24000, format="WAV")
    return Response(content=buf.getvalue(), media_type="audio/wav")
