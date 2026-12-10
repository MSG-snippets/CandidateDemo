import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select, func

from database import create_all_tables, AsyncSessionLocal
from models import Job
from routers.reports import router as reports_router
from routers.jobs import router as jobs_router

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

_DEFAULT_JOBS = [
    {
        "title": "Full Stack Developer Intern",
        "required_skills": ["Python", "JavaScript", "SQL", "Data Structures", "Algorithms"],
        "difficulty": "medium",
        "num_questions": 10,
    },
    {
        "title": "Machine Learning Intern",
        "required_skills": ["Python", "Machine Learning", "Data Structures", "Algorithms"],
        "difficulty": "medium",
        "num_questions": 10,
    },
]


async def seed_default_jobs():
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(func.count()).select_from(Job).where(Job.is_active == True))
        count = result.scalar_one()
        if count > 0:
            return
        for spec in _DEFAULT_JOBS:
            session.add(Job(
                title=spec["title"],
                company="HCL Technologies",
                description="",
                required_skills=spec["required_skills"],
                difficulty=spec["difficulty"],
                num_questions=str(spec["num_questions"]),
            ))
        await session.commit()
        logger.info("Seeded %d default jobs.", len(_DEFAULT_JOBS))


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Creating database tables...")
    await create_all_tables()
    await seed_default_jobs()
    logger.info("Module 5 ready.")
    yield
    logger.info("Module 5 shutting down.")


app = FastAPI(
    title="HCL Module 5 — Final Evaluation Report",
    version="1.0.0",
    description="Aggregates results from CV scanning, written test, and coding test to produce comprehensive candidate reports.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(reports_router)
app.include_router(jobs_router)


@app.get("/health")
async def health():
    return {"status": "ok", "module": "module5"}
