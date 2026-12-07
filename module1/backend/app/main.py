from __future__ import annotations

import asyncio

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from .llm_skills import extract_skills_llm, merge_skills
from .parser import extract_text_from_upload, parse_resume

# This API is intentionally thin: file validation and HTTP concerns stay here, parsing stays in parser.py.
app = FastAPI(title="Resume Parser API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def healthcheck() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/parse-resume")
async def parse_resume_endpoint(file: UploadFile = File(...)) -> dict:
    file_name = (file.filename or "").lower()
    if not file_name.endswith((".pdf", ".docx")):
        raise HTTPException(status_code=400, detail="Only PDF and DOCX files are supported.")

    try:
        content = await file.read()
        # First convert the uploaded binary file into plain text.
        raw_text = extract_text_from_upload(file_name, content)
        # Then run the heuristic resume parser over that extracted text.
        parsed = parse_resume(raw_text)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except Exception as error:
        raise HTTPException(status_code=500, detail="Failed to parse the uploaded resume.") from error

    payload = parsed.to_dict()
    # Dictionary matching misses skills like AEM; let the LLM add what it finds, keeping the dictionary result as base.
    llm_skills = await asyncio.to_thread(extract_skills_llm, raw_text)
    payload["skills"] = merge_skills(payload.get("skills", []), llm_skills)
    payload["rawText"] = raw_text
    payload["cvFileName"] = file.filename or "resume"
    return payload
