from functools import lru_cache

from pydantic_settings import BaseSettings


from pathlib import Path

DEFAULT_DATABASE_PATH = Path(__file__).resolve().parents[1] / "hcl_module3.db"


class Settings(BaseSettings):
    # Database
    database_url: str = f"sqlite+aiosqlite:///{DEFAULT_DATABASE_PATH.as_posix()}"
    # PostgreSQL reference: set DATABASE_URL to this URL to use PostgreSQL instead.
    # database_url: str = "postgresql+asyncpg://postgres:password@localhost:5432/hcl_module3"

    # LiveKit
    livekit_api_url: str = "http://localhost:7880"
    livekit_api_key: str = "devkey"
    livekit_api_secret: str = "secret"
    livekit_public_ws_url: str = "ws://localhost:7880"

    # LLM
    llm_provider: str = "ollama"  # "ollama" | "openai"
    llm_base_url: str = "http://localhost:11434"
    llm_model: str = "qwen3.5:4b"

    # OpenAI (kept for optional compatibility when llm_provider=openai)
    openai_api_key: str = ""

    # Speech-to-text
    stt_provider: str = "faster_whisper"  # "faster_whisper" | "openai"
    stt_model: str = "small"

    # HeyGen Streaming Avatar
    heygen_api_key: str = ""

    # App
    app_name: str = "HCL Module 3 - Technical Interview"
    debug: bool = False
    cors_origins: list[str] = ["http://localhost:5173", "http://localhost:3000"]

    # Frame analysis
    frame_analysis_interval_seconds: int = 3
    max_frame_size_bytes: int = 5 * 1024 * 1024  # 5 MB

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


@lru_cache()
def get_settings() -> Settings:
    return Settings()
