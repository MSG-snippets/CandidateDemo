import asyncio
import base64
import struct
import tempfile
import threading
from functools import lru_cache
from io import BytesIO
from pathlib import Path

import numpy as np
import soundfile
from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel

from app.services.rhubarb import run_rhubarb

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


def _wav_duration(wav_bytes: bytes) -> float | None:
    """Return duration in seconds from a WAV header, or None on parse failure."""
    try:
        # WAV header: bytes 24-27 = sample rate (uint32 LE), 28-31 = byte rate (uint32 LE)
        # Data chunk size is at offset 40 (uint32 LE) for simple PCM WAVs.
        if len(wav_bytes) < 44:
            return None
        sample_rate = struct.unpack_from("<I", wav_bytes, 24)[0]
        # Find 'data' chunk to get number of data bytes
        pos = 12
        while pos + 8 <= len(wav_bytes):
            chunk_id = wav_bytes[pos:pos + 4]
            chunk_size = struct.unpack_from("<I", wav_bytes, pos + 4)[0]
            if chunk_id == b"data":
                channels = struct.unpack_from("<H", wav_bytes, 22)[0]
                bits = struct.unpack_from("<H", wav_bytes, 34)[0]
                bytes_per_sample = bits // 8
                n_samples = chunk_size // (channels * bytes_per_sample)
                return n_samples / sample_rate
            pos += 8 + chunk_size
        return None
    except Exception:
        return None


class TTSWithCuesRequest(BaseModel):
    text: str
    voice: str = "af_heart"


@router.post("/tts-with-cues")
async def synthesise_speech_with_cues(req: TTSWithCuesRequest):
    """Return TTS audio (base64 WAV) alongside Rhubarb mouth-cue timeline.

    Response JSON:
      { "audio_b64": str, "cues": list | null, "duration_s": float | null }

    ``cues`` is null when the Rhubarb binary is not available; audio_b64 is
    always present so the client can fall back to amplitude-based animation.
    """
    text = req.text
    loop = asyncio.get_running_loop()
    result = await loop.run_in_executor(
        None,
        lambda: list(_get_kokoro_pipeline().create(text, voice=req.voice, speed=1.0, lang="en-us")),
    )
    try:
        arrays = [item for item in result if isinstance(item, np.ndarray)]
        if not arrays:
            arrays = [item[-1] for item in result if hasattr(item, "__getitem__")]
        samplerate = next((item for item in result if isinstance(item, int)), 24000)
        samples = np.concatenate(arrays)
    except (ValueError, TypeError, IndexError) as exc:
        raise HTTPException(status_code=500, detail=f"kokoro-onnx output shape unexpected: {exc}") from exc

    buf = BytesIO()
    soundfile.write(buf, samples, samplerate=samplerate, format="WAV")
    wav_bytes = buf.getvalue()

    # Run Rhubarb in a temp file (needs a real path on disk)
    cues: list | None = None
    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp.write(wav_bytes)
            tmp_path = Path(tmp.name)
        cues = await loop.run_in_executor(None, lambda: run_rhubarb(tmp_path))
    finally:
        if tmp_path and tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass

    duration_s = _wav_duration(wav_bytes)
    audio_b64 = base64.b64encode(wav_bytes).decode()

    return {"audio_b64": audio_b64, "cues": cues, "duration_s": duration_s}
