# CandEvalAI API, Libraries, and LLM Reference

This guide describes the integrated application as implemented in this repository. It distinguishes live APIs and model calls from optional or unmounted code and from the proposed agentic design. Package versions and the full direct-dependency inventory are in [LIBRARIES_AND_MODELS.md](LIBRARIES_AND_MODELS.md); the broader proposed architecture is in [AGENTIC_AI_SOLUTION.md](AGENTIC_AI_SOLUTION.md).

## 1. Architecture at a glance

The integrated UI is `platform/frontend` (Vite, default port `5175`). It calls five independently running FastAPI services. Module 5 also calls Modules 2–4 when it gathers results for a report.

| Service | Default port | Responsibility |
|---|---:|---|
| Module 1 | `8000` | Resume file extraction and parsing |
| Module 2 | `8002` | Written-test questions, sessions, and grading |
| Module 3 | `8003` | Interview questions, answers, and optional transcription |
| Module 4 | `8004` | Coding-test problems, code runs, submissions, and results |
| Module 5 | `8005` | Jobs, applications, pipeline status, reports, and HR decisions |

Set `VITE_MODULE1_URL` through `VITE_MODULE5_URL` in the frontend environment to override the service URLs. Module 5 uses `MODULE2_URL`, `MODULE3_URL`, and `MODULE4_URL` for its internal result lookups.

The endpoints below are relative to each service base URL. They are the routes registered by each service's current `main.py`, except for the separately identified unmounted Module 3 routers.

## 2. Internal REST API catalog

### Module 1 — Resume parsing

| Method and path | Input | Purpose and response |
|---|---|---|
| `GET /health` | — | Service health status. |
| `POST /parse-resume` | Multipart `file` (`.pdf` or `.docx`) | Extracts text and returns parsed candidate data, skills, raw text, and original filename. |

### Module 2 — Written assessment

| Method and path | Input | Purpose and response |
|---|---|---|
| `GET /health` | — | Service health status. |
| `POST /tests/generate` | JSON: `candidate_id`, `skills`; optional `name`, `email`, `difficulty`, `num_questions` | Creates a persisted assessment session and returns its ID, duration, start time, and questions. Questions come from OpenAI when configured, otherwise the curated question bank. |
| `GET /tests/{session_id}` | Path session ID | Returns the session questions, submitted flag, duration, and remaining time. Answer keys are not included. |
| `GET /tests/{session_id}/result` | Path session ID | Returns score, percentage, and answer-by-answer grading details after submission. |
| `POST /tests/{session_id}/submit` | JSON `answers`: array of `{question_id, answer}` | Grades the session, saves answers and score, and rejects repeat submissions. |
| `POST /resume/parse` | Multipart `file` | Standalone Module 2 PDF/DOCX parsing helper; returns name/email/skills and a short text preview. The integrated UI uses Module 1 for resume parsing. |
| `GET /module2/result/{candidate_id}` | Path candidate ID | Returns the candidate's completed written-test result for report aggregation. |
| `GET /module2/admin/results` | — | Returns submitted-session summaries for the admin dashboard. |

MCQs are graded by case-insensitive exact match. Short answers are graded with `all-MiniLM-L6-v2` cosine similarity when that model is available, otherwise by word overlap.

### Module 3 — Interview

| Method and path | Input | Purpose and response |
|---|---|---|
| `GET /health` | — | Service health status. |
| `POST /interview/start` | JSON: `candidate_id`; optional `name`, `job_title`, `skills` | Creates an interview session and returns its ID and first question. With an OpenAI key it requests skill-grounded questions; otherwise it selects from a local bank. |
| `POST /interview/{session_id}/answer` | JSON `{answer}` | Scores the current answer against configured question keywords and returns the next question or the completed result. |
| `POST /interview/{session_id}/finish` | Empty JSON object | Ends the interview early and returns the current score. |
| `GET /interview/{session_id}/result` | Path session ID | Returns a completed session's scores and saved answers. |
| `GET /module3/result/{candidate_id}` | Path candidate ID | Returns the latest completed interview for report aggregation. |
| `GET /module3/admin/results` | — | Returns completed interview summaries. |
| `POST /transcribe` | Multipart audio `file` | Optional OpenAI Whisper transcription; returns `{transcript}`. Requires `OPENAI_API_KEY`. |

The integrated interview scores answers with a deterministic keyword rubric; the LLM is used to draft questions, not to grade candidate responses.

### Module 4 — Coding assessment

| Method and path | Input | Purpose and response |
|---|---|---|
| `GET /health` | — | Service health status. |
| `POST /session/start` | JSON: `candidate_id`; optional `name`, `email`, `skills` | Creates or returns the candidate's session and assigned problem IDs. If dynamic generation cannot be used, problems come from the seeded bank. |
| `GET /session/{candidate_id}` | Path candidate ID | Returns the candidate's existing session. |
| `GET /problems` | — | Lists problem summaries. |
| `GET /problems/{problem_id}` | Path problem ID | Returns the problem statement, examples, starter code, visible tests, and source attribution. |
| `POST /problems/{problem_id}/run` | JSON: `language_id`, `source_code` | Executes against visible test cases for feedback; does not persist a submission. |
| `POST /problems/{problem_id}/run-custom` | JSON: `language_id`, `source_code`; optional `stdin` | Executes against candidate-supplied input without expected-output comparison. |
| `POST /problems/{problem_id}/submit` | JSON: `candidate_id`, `language_id`, `source_code` | Runs visible and hidden tests, computes a score and code-quality indicators, and saves the submission. |
| `GET /module4/result/{candidate_id}` | Path candidate ID | Returns the candidate's coding results for report aggregation. |
| `GET /module4/admin/results` | Header `X-Admin-Key` | Returns coding result summaries. Requires `ADMIN_API_KEY` to be configured and supplied. |

Language IDs are `71` Python, `63` JavaScript, `62` Java, and `54` C++. Despite a Judge0-compatible result shape and service naming, the current executor uses local `subprocess` and installed language runtimes; it does not call the Judge0 hosted API.

### Module 5 — Jobs, applications, reports

| Method and path | Input | Purpose and response |
|---|---|---|
| `GET /health` | — | Service health status. |
| `GET /jobs` | — | Lists active jobs. |
| `GET /jobs/{job_id}` | Path job ID | Returns one job. |
| `POST /jobs` | JSON: `title`; optional company, description, required skills, difficulty, question count | Creates a job. Required skills are filtered to the supported skill set. |
| `PATCH /jobs/{job_id}` | Path job ID; no request body | Toggles job active status. |
| `POST /jobs/{job_id}/apply` | JSON: `name`, `email`; optional `cv_data` | Creates an application, merges job and detected resume skills, and returns a candidate ID and assessment settings. |
| `GET /applications/{candidate_id}` | Path candidate ID | Returns application and job details. |
| `GET /applications/{candidate_id}/status` | Path candidate ID | Checks assessment completion across Modules 2–4 and returns pipeline status. |
| `PATCH /applications/{candidate_id}/decision` | JSON: `decision` (`approved`, `rejected`, or `pending`); optional `note` | Saves the HR decision and note. |
| `GET /module5/admin/applications` | — | Lists applications for the HR dashboard. |
| `DELETE /applications/{candidate_id}` | Path candidate ID | Deletes an application only when its HR decision is `rejected`. |
| `POST /module5/report` | JSON: `candidate_id`; optional `name`, `email`, `cv_data`, `behavior_score` | Fetches available assessment results, calculates and saves a deterministic report, and returns scores and evidence fields. |
| `GET /module5/report/{candidate_id}` | Path candidate ID | Returns a saved report. |
| `GET /module5/admin/reports` | — | Lists reports and corresponding HR decisions. |

Module 5's result lookups call `GET /module2/result/{candidate_id}`, `GET /module3/result/{candidate_id}`, and `GET /module4/result/{candidate_id}` concurrently. The report score, recommendation, strengths, concerns, and summary are computed by application code, not generated by an LLM. Missing module results are treated as unavailable inputs by the current aggregation logic.

### Module 3 source routes not currently mounted

Module 3 contains additional session, LiveKit, emotion-frame, and session-report routers in source files. Its current `app/main.py` registers only the interview router and `/health`, so these paths are not available through the running Module 3 API as configured:

| Method and path (source only) | Purpose |
|---|---|
| `POST /sessions` | Creates a LiveKit-backed interview session. |
| `GET /sessions/{session_id}` | Reads a session. |
| `PATCH /sessions/{session_id}` | Updates session data/status. |
| `POST /sessions/{session_id}/token` | Issues a meeting token. |
| `DELETE /sessions/{session_id}` | Cancels a session. |
| `POST /sessions/{session_id}/frames` | Submits a frame for emotion analysis. |
| `GET /sessions/{session_id}/emotions` | Reads recent session emotion readings. |
| `GET /sessions/{session_id}/report` | Returns a session emotion report. |

These are separate/older implementation paths; their dependencies are also not all declared in Module 3's requirements file.

## 3. External APIs and model calls

| Provider/API or model | Where and why it is used | Behavior and fallback |
|---|---|---|
| OpenAI Chat Completions (`client.chat.completions.create`), `gpt-4o-mini` | Module 2 writes skill/difficulty-targeted written questions; Module 3 drafts skill-based technical and behavioral interview questions; Module 4 drafts coding problems. | Each module's call is a bounded request from its service, not an autonomous tool-using loop. All require `OPENAI_API_KEY`. Module 2 uses its curated bank when no key is configured (provider errors with a key currently surface as request failures). Modules 3–4 fall back to their local banks on provider or source errors. |
| OpenAI Audio Transcriptions, `whisper-1` | Module 3's optional `POST /transcribe` endpoint. | Converts uploaded audio to text; requires `OPENAI_API_KEY`. It does not generate questions or grade answers. |
| Stack Exchange API v2.3 (`api.stackexchange.com/2.3`) | Modules 3 and 4 call `GET /search/advanced` with the Stack Overflow site, skill tags, accepted-answer filter, and vote ordering, then `GET /answers/{ids}` to retrieve accepted-answer bodies. This provides skill-related source material for generated questions/problems. | Generated interview/coding content retains source attribution and license metadata. Retrieval failure or insufficient sources triggers the modules' local fallback paths. |
| `sentence-transformers/all-MiniLM-L6-v2` | Module 2 short-answer grading. | A local sentence-embedding model; it compares candidate and reference answers using cosine similarity. Word overlap is the fallback if the model is unavailable. This is not a generative LLM. |
| spaCy `en_core_web_sm` | Module 1 resume parsing/NLP support. | Local NLP pipeline used with parser rules. It is not a generative LLM. |
| `@vladmandic/face-api` models | Browser camera behavior widget in the integrated platform. | Browser-side face/expression detection; it is computer vision, not an LLM. Do not treat these signals as validated evidence of job competence. |

The repository includes Hugging Face `transformers` and `sentencepiece` packages and legacy FLAN-T5 helper code in Module 2, but the current startup loader deliberately disables local FLAN-T5 generation. The running question-generation path is OpenAI when a key is present and the curated question bank otherwise.

The platform's coding execution is a local process invocation, not an external Judge0 API. The frontend and backend also use ordinary HTTP/JSON between internal services; no agent framework or model-provider abstraction is installed.

## 4. Libraries by responsibility

The exact direct package declarations and versions are enumerated in [LIBRARIES_AND_MODELS.md](LIBRARIES_AND_MODELS.md). In practical terms, the main runtime libraries are:

| Area | Libraries/tools | Role |
|---|---|---|
| Integrated frontend | React, React DOM, React Router, Vite | UI rendering, client routing, development server, and bundling. |
| Coding UI | Monaco Editor React wrapper | Browser code editor. |
| Camera UI | `@vladmandic/face-api` | Browser-side face/expression model inference. |
| Python APIs | FastAPI, Uvicorn, Pydantic / Pydantic Settings | REST endpoints, ASGI serving, input/config models. |
| Data and persistence | SQLAlchemy async, `aiosqlite`, `asyncpg` | ORM and SQLite/PostgreSQL drivers. Actual database selection depends on service configuration. |
| HTTP clients | Python `httpx`; browser `fetch` | Stack Exchange and internal service requests. |
| Document processing | `pdfminer.six`, `pdfplumber`, `docx2txt`, `python-docx` | PDF/DOCX extraction in the relevant modules. |
| NLP and similarity | spaCy, Sentence Transformers, NumPy | Resume NLP and semantic short-answer similarity. |
| LLM / transcription | OpenAI Python client | OpenAI Chat Completions and optional Whisper transcription. |
| Coding execution | Python standard library `subprocess`, plus Python/Node/Java/C++ runtimes | Runs submitted code locally with a timeout. The code is untrusted and this implementation should be isolated before production use. |

## 5. What is the agentic feature here?

**The current application is AI-assisted, but it does not currently implement an autonomous agentic system.** Its assessment journey is a predefined frontend/service workflow. The LLM calls above are invoked for a single task (for example, draft a question set) and return to the service. They do not decide their own next steps, repeatedly observe tool results, select tools dynamically, or own a persistent multi-step plan.

What is AI/ML-enabled today:

- Generate some assessment content using OpenAI, with local content-bank fallbacks.
- Compare written answers using a local embedding model when available.
- Use a keyword rubric for interview answer scoring.
- Use rules for coding scores and final report aggregation.
- Run optional browser-side face/expression detection.

Those features alone do not make the application agentic. In particular, grading is not performed by the interview-question LLM, and the final HR decision is recorded separately through the application API.

The repository's [AGENTIC_AI_SOLUTION.md](AGENTIC_AI_SOLUTION.md) describes a **proposed extension**, not current runtime behavior. It would add an orchestrator with explicit workflow state and bounded tool access to existing APIs, then use narrowly scoped steps for evidence normalization, assessment planning, summaries, and report preparation. A production design should validate structured outputs, record evidence and tool-call history, use explicit retry/time limits, and require HR review for hiring decisions. It should not let a model approve/reject candidates or freely execute submitted code.

### Current workflow versus proposed agent loop

```text
Current:
Candidate/UI -> fixed service API call -> deterministic/model response -> next UI step

Proposed agentic addition:
Goal + workflow state -> choose an allowlisted tool/API -> observe result
       -> validate/update state -> choose next permitted step -> HR approval gate
```

In short, **the "agentic feature" is a design direction in the documentation, not a feature already running in this codebase.**

## 6. Operational notes

- Keep provider credentials in backend environment configuration; never put `OPENAI_API_KEY` in browser code.
- The code only applies an `X-Admin-Key` check to Module 4's admin-results route. The other admin/list routes do not show authentication guards in this repository and should be protected before deployment.
- The candidate assessment and report flows handle personal data. Apply appropriate access control, consent, data-retention, and audit policies before deployment.
- The coding service runs candidate submissions through local runtimes. A process timeout is not equivalent to a security sandbox; use isolation and resource/network restrictions before exposing it beyond a trusted demo environment.
- Confirm each endpoint and its deployed database/provider configuration against the target environment; these tables describe repository defaults and registered routes.
