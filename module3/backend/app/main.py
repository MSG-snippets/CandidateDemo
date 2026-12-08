import asyncio
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from app.database import init_db
from app.routers.interview import router as interview_router
from app.routers.tts import router as tts_router
from app.services.tts_pipeline import _get_kokoro_pipeline
from app.routers.talking_head import router as talking_head_router
from app.routers.natural_avatar import router as natural_avatar_router, get_avatar_clips

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)-8s | %(name)s — %(message)s")
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Module 3 — creating tables…")
    await init_db()
    # Warm the Kokoro TTS model in the background so the first /tts request
    # doesn't block for 30 s on a cold ONNX load.
    loop = asyncio.get_running_loop()
    loop.run_in_executor(None, _get_kokoro_pipeline)
    logger.info("Module 3 ready (TTS warm-up started in background).")
    yield
    await asyncio.to_thread(get_avatar_clips().close)


app = FastAPI(title="HCL Module 3 — AI Interview", version="2.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(interview_router)
app.include_router(tts_router)
app.include_router(talking_head_router)
app.include_router(natural_avatar_router)


@app.get("/", include_in_schema=False)
async def root():
    return RedirectResponse(url="/docs")


@app.get("/health")
async def health():
    return {"status": "ok", "module": "module3"}
