_cache: dict[tuple, dict] = {}


async def prefetch_tts_cues(session_id: str, q_index: int, text: str, voice: str) -> None:
    key = (session_id, q_index, voice)
    if key in _cache:
        return
    try:
        from app.services.tts_pipeline import synthesise_to_payload
        _cache[key] = await synthesise_to_payload(text, voice)
    except Exception:
        pass  # R6: miss on failure; R7: does not propagate to caller


def get_cached(session_id: str, q_index: int, voice: str) -> dict | None:
    return _cache.get((session_id, q_index, voice))


def evict_session(session_id: str) -> None:
    for key in [k for k in _cache if k[0] == session_id]:
        _cache.pop(key, None)
