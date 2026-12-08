"""Unit tests for tts_prefetch_cache (R1, R5, R6, R7, R8).

The test environment does not have numpy/soundfile/kokoro installed, so we mock
sys.modules['app.services.tts_pipeline'] before each test to prevent the heavy
import chain from firing.
"""
import asyncio
import sys
import types
from unittest.mock import AsyncMock


def _run(coro):
    return asyncio.get_event_loop().run_until_complete(coro)


def _make_pipeline_stub(mock_fn):
    """Return a fake app.services.tts_pipeline module with synthesise_to_payload=mock_fn."""
    mod = types.ModuleType("app.services.tts_pipeline")
    mod.synthesise_to_payload = mock_fn
    return mod


def _clear():
    # Remove cached module so each test gets a clean import
    sys.modules.pop("app.services.tts_prefetch_cache", None)
    # Remove any leftover pipeline stub
    sys.modules.pop("app.services.tts_pipeline", None)


PAYLOAD = {"audio_b64": "AAAA", "cues": [{"start": 0.0, "value": "X"}], "duration_s": 1.5}


def test_prefetch_stores_payload():
    """R1: prefetched payload is stored and retrievable."""
    _clear()
    mock = AsyncMock(return_value=PAYLOAD)
    sys.modules["app.services.tts_pipeline"] = _make_pipeline_stub(mock)

    async def _test():
        from app.services.tts_prefetch_cache import prefetch_tts_cues, get_cached, _cache
        _cache.clear()
        await prefetch_tts_cues("sess1", 0, "Hello?", "af_heart")
        assert get_cached("sess1", 0, "af_heart") == PAYLOAD

    _run(_test())
    _clear()


def test_prefetch_skips_duplicate():
    """R5: second prefetch for the same key does not call synthesise again."""
    _clear()
    mock = AsyncMock(return_value=PAYLOAD)
    sys.modules["app.services.tts_pipeline"] = _make_pipeline_stub(mock)

    async def _test():
        from app.services.tts_prefetch_cache import prefetch_tts_cues, _cache
        _cache.clear()
        await prefetch_tts_cues("sess1", 0, "Hello?", "af_heart")
        await prefetch_tts_cues("sess1", 0, "Hello?", "af_heart")
        assert mock.await_count == 1

    _run(_test())
    _clear()


def test_prefetch_failure_is_silent():
    """R6/R7: synthesis failure leaves cache empty; no exception propagates."""
    _clear()
    mock = AsyncMock(side_effect=RuntimeError("boom"))
    sys.modules["app.services.tts_pipeline"] = _make_pipeline_stub(mock)

    async def _test():
        from app.services.tts_prefetch_cache import prefetch_tts_cues, get_cached, _cache
        _cache.clear()
        await prefetch_tts_cues("sess1", 0, "Hello?", "af_heart")
        assert get_cached("sess1", 0, "af_heart") is None

    _run(_test())
    _clear()


def test_evict_session_removes_all_keys():
    """R1 (eviction path): evict_session removes all keys for a session."""
    _clear()
    sys.modules["app.services.tts_pipeline"] = _make_pipeline_stub(AsyncMock())

    from app.services.tts_prefetch_cache import evict_session, get_cached, _cache
    _cache.clear()
    _cache[("sess1", 0, "af_heart")] = PAYLOAD
    _cache[("sess1", 1, "af_heart")] = PAYLOAD
    _cache[("sess2", 0, "af_heart")] = PAYLOAD

    evict_session("sess1")

    assert ("sess1", 0, "af_heart") not in _cache
    assert ("sess1", 1, "af_heart") not in _cache
    assert ("sess2", 0, "af_heart") in _cache
    _clear()


def test_get_cached_miss_returns_none():
    """R1: get_cached returns None for unknown keys."""
    _clear()
    sys.modules["app.services.tts_pipeline"] = _make_pipeline_stub(AsyncMock())

    from app.services.tts_prefetch_cache import get_cached, _cache
    _cache.clear()
    assert get_cached("unknown", 99, "af_heart") is None
    _clear()


def test_voice_collision_stores_separate_entries():
    """R8: same session/q_index but different voice are stored independently."""
    _clear()
    payload_a = {**PAYLOAD, "audio_b64": "AAAA"}
    payload_b = {**PAYLOAD, "audio_b64": "BBBB"}
    call_count = 0

    async def fake_synth(text, voice):
        nonlocal call_count
        call_count += 1
        return payload_a if voice == "af_heart" else payload_b

    sys.modules["app.services.tts_pipeline"] = _make_pipeline_stub(fake_synth)

    async def _test():
        from app.services.tts_prefetch_cache import prefetch_tts_cues, get_cached, _cache
        _cache.clear()
        await prefetch_tts_cues("sess1", 0, "Hello?", "af_heart")
        await prefetch_tts_cues("sess1", 0, "Hello?", "bf_emma")
        assert get_cached("sess1", 0, "af_heart") == payload_a
        assert get_cached("sess1", 0, "bf_emma") == payload_b
        assert call_count == 2

    _run(_test())
    _clear()
