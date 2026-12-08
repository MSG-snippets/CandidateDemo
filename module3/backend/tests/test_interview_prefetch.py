"""Integration tests: interview router fires prefetch and evicts correctly (R2, R3, R4).

All heavy app dependencies (fastapi, sqlalchemy, pydantic_settings, faster_whisper, etc.)
are unavailable in the lightweight test env, so we test the cache-wiring logic directly
by calling the helper functions that interview.py would call, and asserting on the cache.
"""
import asyncio
import sys
import types
from unittest.mock import AsyncMock


def _run(coro):
    return asyncio.get_event_loop().run_until_complete(coro)


def _clear_cache():
    sys.modules.pop("app.services.tts_prefetch_cache", None)
    sys.modules.pop("app.services.tts_pipeline", None)


def _stub_pipeline(mock_fn):
    mod = types.ModuleType("app.services.tts_pipeline")
    mod.synthesise_to_payload = mock_fn
    sys.modules["app.services.tts_pipeline"] = mod


PAYLOAD = {"audio_b64": "AAAA", "cues": [], "duration_s": 1.0}


def test_prefetch_then_evict_lifecycle():
    """R2/R3: prefetch populates the cache; evict_session clears it."""
    _clear_cache()
    _stub_pipeline(AsyncMock(return_value=PAYLOAD))

    async def _test():
        from app.services.tts_prefetch_cache import prefetch_tts_cues, get_cached, evict_session, _cache
        _cache.clear()
        # Simulate start_interview: prefetch q0
        task = asyncio.create_task(prefetch_tts_cues("sess1", 0, "Tell me about yourself.", "af_heart"))
        await task
        assert get_cached("sess1", 0, "af_heart") == PAYLOAD

        # Simulate submit_answer (q0 done): prefetch q1
        task2 = asyncio.create_task(prefetch_tts_cues("sess1", 1, "What is a decorator?", "af_heart"))
        await task2
        assert get_cached("sess1", 1, "af_heart") == PAYLOAD

        # Simulate session completion: evict
        evict_session("sess1")
        assert get_cached("sess1", 0, "af_heart") is None
        assert get_cached("sess1", 1, "af_heart") is None

    _run(_test())
    _clear_cache()


def test_evict_does_not_affect_other_sessions():
    """R3: evict_session only removes keys for the named session."""
    _clear_cache()
    _stub_pipeline(AsyncMock(return_value=PAYLOAD))

    async def _test():
        from app.services.tts_prefetch_cache import prefetch_tts_cues, get_cached, evict_session, _cache
        _cache.clear()
        await prefetch_tts_cues("sess1", 0, "Q1", "af_heart")
        await prefetch_tts_cues("sess2", 0, "Q1", "af_heart")

        evict_session("sess1")
        assert get_cached("sess1", 0, "af_heart") is None
        assert get_cached("sess2", 0, "af_heart") == PAYLOAD

    _run(_test())
    _clear_cache()


def test_create_task_does_not_block_caller():
    """R2: prefetch is fire-and-forget; create_task returns before synthesis finishes."""
    _clear_cache()
    started = []
    finished = []

    async def slow_synth(text, voice):
        started.append(True)
        await asyncio.sleep(0)  # yield once
        finished.append(True)
        return PAYLOAD

    _stub_pipeline(slow_synth)

    async def _test():
        from app.services.tts_prefetch_cache import prefetch_tts_cues, _cache
        _cache.clear()
        task = asyncio.create_task(prefetch_tts_cues("sess1", 0, "Q", "af_heart"))
        # Task is scheduled but hasn't run yet — started is still empty
        assert len(finished) == 0
        await task
        assert len(finished) == 1

    _run(_test())
    _clear_cache()
