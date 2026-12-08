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

from app.services.rhubarb import run_rhubarb

_pipeline_lock = threading.Lock()


@lru_cache(maxsize=1)
def _load_pipeline():
    from kokoro_onnx import Kokoro
    return Kokoro("kokoro-v1_0.onnx", "voices-v1_0.bin")


def _get_kokoro_pipeline():
    with _pipeline_lock:
        return _load_pipeline()


def _wav_duration(wav_bytes: bytes) -> float | None:
    try:
        if len(wav_bytes) < 44:
            return None
        sample_rate = struct.unpack_from("<I", wav_bytes, 24)[0]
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


async def synthesise_to_payload(text: str, voice: str) -> dict:
    """Synthesise TTS + Rhubarb cues and return a serialisable payload dict.

    Returns {"audio_b64": str, "cues": list | None, "duration_s": float | None}.
    Raises on synthesis failure; callers that want a silent miss must catch.
    """
    loop = asyncio.get_running_loop()
    result = await loop.run_in_executor(
        None,
        lambda: list(_get_kokoro_pipeline().create(text, voice=voice, speed=1.0, lang="en-us")),
    )
    arrays = [item for item in result if isinstance(item, np.ndarray)]
    if not arrays:
        arrays = [item[-1] for item in result if hasattr(item, "__getitem__")]
    samplerate = next((item for item in result if isinstance(item, int)), 24000)
    samples = np.concatenate(arrays)

    buf = BytesIO()
    soundfile.write(buf, samples, samplerate=samplerate, format="WAV")
    wav_bytes = buf.getvalue()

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

    return {
        "audio_b64": base64.b64encode(wav_bytes).decode(),
        "cues": cues,
        "duration_s": _wav_duration(wav_bytes),
    }
