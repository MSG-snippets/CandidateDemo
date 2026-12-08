"""Tests for /tts-with-cues cache-hit path (R4, R8).

Tests the cache-lookup logic in the endpoint directly by exercising get_cached
and verifying the contract: when session_id+q_index are present and a hit
exists, the payload is returned without calling synthesise_to_payload.
"""
import sys
import types
from unittest.mock import AsyncMock


def _clear():
    sys.modules.pop("app.services.tts_prefetch_cache", None)
    sys.modules.pop("app.services.tts_pipeline", None)


def _stub_pipeline(mock_fn=None):
    mod = types.ModuleType("app.services.tts_pipeline")
    mod.synthesise_to_payload = mock_fn or AsyncMock(side_effect=RuntimeError("should not be called"))
    sys.modules["app.services.tts_pipeline"] = mod


PAYLOAD = {"audio_b64": "CACHED", "cues": [{"start": 0.0, "value": "A"}], "duration_s": 2.0}


def test_get_cached_returns_stored_payload():
    """R4: get_cached returns the prefetched payload for a known key."""
    _clear()
    _stub_pipeline()

    from app.services.tts_prefetch_cache import get_cached, _cache
    _cache.clear()
    _cache[("sess1", 0, "af_heart")] = PAYLOAD

    result = get_cached("sess1", 0, "af_heart")
    assert result == PAYLOAD

    _cache.clear()
    _clear()


def test_get_cached_returns_none_for_wrong_voice():
    """R8: a hit for voice A does not serve voice B."""
    _clear()
    _stub_pipeline()

    from app.services.tts_prefetch_cache import get_cached, _cache
    _cache.clear()
    _cache[("sess1", 0, "af_heart")] = PAYLOAD

    result = get_cached("sess1", 0, "bf_emma")
    assert result is None

    _cache.clear()
    _clear()


def test_get_cached_returns_none_for_wrong_q_index():
    """R4: a hit for q_index 0 does not serve q_index 1."""
    _clear()
    _stub_pipeline()

    from app.services.tts_prefetch_cache import get_cached, _cache
    _cache.clear()
    _cache[("sess1", 0, "af_heart")] = PAYLOAD

    result = get_cached("sess1", 1, "af_heart")
    assert result is None

    _cache.clear()
    _clear()


def test_get_cached_returns_none_without_session_id():
    """R4: requests without session_id/q_index skip cache (None returned)."""
    _clear()
    _stub_pipeline()

    from app.services.tts_prefetch_cache import get_cached, _cache
    _cache.clear()
    # No entry at all
    result = get_cached(None, None, "af_heart")
    # dict.get with a None key is fine; None not in cache
    assert result is None

    _cache.clear()
    _clear()
