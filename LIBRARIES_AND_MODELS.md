# CandEvalAI Libraries and Models

This catalog covers direct dependencies declared in the repository's `package.json` and `requirements.txt` files, plus AI models and external services referenced by the source. It does not expand every transitive npm or Python dependency. Version ranges below are copied from the manifests; `==` means an exact Python pin and `^` is the package's declared compatible range.

The repository contains both the integrated application (`platform/frontend` with Modules 1–5) and standalone module frontends. Items are marked where they belong only to a standalone prototype, are present but unused, or are referenced by source without being declared in that module's manifest.

## AI Models and Services

| Model or service | Purpose | Current use/status |
|---|---|---|
| spaCy `en_core_web_sm` 3.8.0 | Resume entity recognition and sentence processing | Used by Module 1's resume parser alongside deterministic rules. This is a compact NLP model, not an LLM. |
| `sentence-transformers/all-MiniLM-L6-v2` | Embeddings for semantic similarity when grading written short answers | Module 2 loads it for cosine-similarity grading. If loading fails, grading falls back to word overlap. |
| OpenAI `gpt-4o-mini` | Assessment content generation | Used by Module 2 for written questions, Module 3 for interview questions, and Module 4 for coding problems when `OPENAI_API_KEY` is configured. Local fallbacks exist; Module 2 uses its bank when no key is configured, while Modules 3–4 also catch generation/source errors. |
| OpenAI `whisper-1` | Audio transcription | Optional Module 3 `/transcribe` API. It calls OpenAI's hosted transcription API and requires an OpenAI API key; it is not the text interview answer grader. |
| Stack Exchange API v2.3 | Source retrieval for generated content | Modules 3 and 4 retrieve accepted Stack Overflow questions/answers matched to skills; if retrieval is insufficient, those modules use their local banks. |
| face-api TinyFaceDetector and FaceExpressionNet | Browser-side face and expression detection | Used by the integrated platform's `BehaviorCamera`; model files are loaded from `/models`. This is computer vision, not an LLM. |
| DeepFace emotion model | Server-side face emotion analysis | Present in Module 3's separate frame-analysis implementation, but `deepface`, NumPy, and Pillow are not declared in Module 3's requirements file. It is not the integrated platform camera path. |

### LLMs and other components not active in the runtime path

- Module 2 includes Hugging Face `transformers` and `sentencepiece` dependencies plus legacy FLAN-T5 helpers, but its current `load_model()` disables local FLAN-T5 generation. Question generation uses OpenAI when configured and otherwise the curated question bank.
- Module 4's execution service runs local subprocesses; it does not call hosted or self-hosted Judge0. The output follows a Judge0-compatible shape.
- Module 3 source includes both LiveKit and older Daily.co integration code. The source-level session routes use LiveKit but are not mounted by the current app entrypoint; the older Daily hook/service is not part of the integrated platform flow.
- Module 3's current `main.py` registers the interview router only. Its source-level LiveKit session, emotion, and session-report routers are not mounted by this application entrypoint.

For the full endpoint catalog, external API behavior, and explanation of the current versus proposed agentic features, see [API_AND_LLM_REFERENCE.md](API_AND_LLM_REFERENCE.md).

## Python Dependencies

### Module 1 Backend

Manifest: `module1/backend/requirements.txt`

| Package | Declared version | Role |
|---|---:|---|
| `fastapi` | 0.116.1 | Resume parser API |
| `uvicorn[standard]` | 0.35.0 | ASGI server |
| `python-multipart` | 0.0.20 | Multipart resume uploads |
| `pdfminer.six` | 20250506 | PDF text extraction |
| `docx2txt` | 0.9 | DOCX text extraction |
| `spacy` | 3.8.13 | NLP and entity extraction |
| `en-core-web-sm` | 3.8.0 wheel URL | English spaCy model |
| `pytest` | 8.4.2 | Parser smoke tests |

### Module 2 Backend

Manifest: `module2/backend/requirements.txt`

| Package | Declared version | Role |
|---|---:|---|
| `fastapi` | 0.111.0 | Written-test API |
| `uvicorn[standard]` | 0.29.0 | ASGI server |
| `sqlalchemy[asyncio]` | >=2.0.45,<2.1 | Async ORM and persistence |
| `aiosqlite` | 0.20.0 | Async SQLite driver |
| `asyncpg` | 0.29.0 | PostgreSQL driver |
| `pydantic-settings` | 2.2.1 | Environment-backed settings |
| `openai` | 1.30.1 | Optional hosted question-generation client |
| `transformers` | 4.41.0 | Transformer model support; current FLAN generation is disabled |
| `sentencepiece` | 0.2.0 | Tokenizer support for T5-family models |
| `sentence-transformers` | 3.0.0 | Loads MiniLM embeddings for short-answer grading |
| `python-dotenv` | 1.0.1 | `.env` loading |
| `truststore` | 0.10.5 | Uses system certificate stores for TLS |
| `pdfplumber` | >=0.11.0 | PDF text extraction helper |
| `python-multipart` | >=0.0.9 | Multipart requests |
| `python-docx` | >=1.1.0 | DOCX processing |

Module 2 also imports NumPy in the embedding grader; it is normally installed transitively by `sentence-transformers`, rather than pinned directly here. Its dormant FLAN generation helper imports PyTorch (`torch`), which is not declared in this requirements file and is not needed for the current generation path.

### Module 3 Backend

Manifest: `module3/backend/requirements.txt`

| Package | Declared version | Role |
|---|---:|---|
| `fastapi` | 0.111.0 | Interview API |
| `uvicorn[standard]` | 0.29.0 | ASGI server |
| `sqlalchemy` | >=2.0.45,<2.1 | ORM and persistence |
| `aiosqlite` | 0.20.0 | Async SQLite driver |
| `asyncpg` | 0.29.0 | PostgreSQL driver |
| `pydantic` | 2.7.1 | Request and response models |
| `pydantic-settings` | 2.2.1 | Environment-backed settings |
| `openai` | 1.30.1 | Hosted question-generation and optional Whisper transcription client |
| `httpx` | 0.27.0 | Stack Exchange API client |
| `truststore` | 0.10.5 | Uses system certificate stores for TLS |
| `python-multipart` | 0.0.9 | Audio/file uploads |

Module 3 has additional LiveKit session and DeepFace emotion source paths, but its current `main.py` mounts only the interview router. LiveKit, NumPy, Pillow, and DeepFace are not declared in this requirements file, so those separate source paths are not ready to run from the declared dependencies.

### Module 4 Backend

Manifest: `module4/backend/requirements.txt`

| Package | Declared version | Role |
|---|---:|---|
| `fastapi` | 0.111.0 | Coding-test API |
| `uvicorn[standard]` | 0.29.0 | ASGI server |
| `sqlalchemy[asyncio]` | >=2.0.45,<2.1 | Async ORM and persistence |
| `aiosqlite` | 0.20.0 | Async SQLite driver |
| `asyncpg` | 0.29.0 | PostgreSQL driver |
| `httpx` | 0.27.0 | Stack Exchange API client for skill-matched source retrieval |
| `openai` | 1.30.1 | Optional hosted coding-problem generation client |
| `truststore` | 0.10.5 | Uses system certificate stores for TLS |
| `pydantic-settings` | 2.2.1 | Environment-backed settings |
| `python-dotenv` | 1.0.1 | `.env` loading |

Code execution uses Python's standard-library `subprocess` plus installed Python, Node.js, Java/Javac, or g++ runtimes. Those language runtimes are system prerequisites, not Python libraries.

### Module 5 Backend

Manifest: `module5/backend/requirements.txt`

| Package | Declared version | Role |
|---|---:|---|
| `fastapi` | 0.111.0 | Jobs, applications, and report API |
| `uvicorn[standard]` | 0.29.0 | ASGI server |
| `sqlalchemy[asyncio]` | >=2.0.45,<2.1 | Async ORM and persistence |
| `aiosqlite` | 0.20.0 | Async SQLite driver |
| `asyncpg` | 0.29.0 | PostgreSQL driver |
| `pydantic-settings` | 2.2.1 | Environment-backed settings |
| `httpx` | 0.27.0 | Calls to Modules 2–4 when aggregating reports |
| `python-dotenv` | 1.0.1 | `.env` loading |

## JavaScript and Frontend Dependencies

### Integrated Platform Frontend

Manifest: `platform/frontend/package.json`

| Package | Declared version | Role |
|---|---:|---|
| `react` / `react-dom` | ^18.3.1 | UI framework and DOM renderer |
| `react-router-dom` | ^6.23.0 | Client-side routing |
| `lucide-react` | ^0.390.0 | Icons |
| `@monaco-editor/react` | ^4.6.0 | Coding editor |
| `@vladmandic/face-api` | ^1.7.15 | Face/expression detection used by `BehaviorCamera` |
| `face-api.js` | ^0.22.2 | Declared legacy/alternate face API package; no import found in the integrated platform source |
| `@vitejs/plugin-react` | ^4.3.0 (dev) | Vite React integration |
| `autoprefixer` | ^10.4.19 (dev) | CSS vendor prefixes |
| `postcss` | ^8.4.38 (dev) | CSS processing |
| `tailwindcss` | ^3.4.4 (dev) | Utility CSS framework |
| `vite` | ^5.2.12 (dev) | Frontend dev server and bundler |

### Module 1 Frontend

Manifest: `module1/package.json`

| Group | Packages and declared versions |
|---|---|
| Runtime | `@radix-ui/react-alert-dialog` ^1.1.15; `@radix-ui/react-label` ^2.1.7; `@radix-ui/react-progress` ^1.2.7; `@radix-ui/react-separator` ^1.1.7; `@radix-ui/react-slot` ^1.2.3; `@radix-ui/react-toast` ^1.2.15; `class-variance-authority` ^0.7.1; `clsx` ^2.1.1; `lucide-react` ^0.542.0; `react`/`react-dom` ^18.2.0; `react-router-dom` ^6.0.0; `tailwind-merge` ^3.3.1; `zustand` ^4.4.0 |
| Development | `@vitejs/plugin-react` ^4.0.0; `autoprefixer` ^10.4.0; `postcss` ^8.4.0; `tailwindcss` ^3.3.0; `vite` ^4.4.0 |

### Module 2 Frontend

Manifest: `module2/frontend/package.json`

| Group | Packages and declared versions |
|---|---|
| Runtime | `lucide-react` ^0.390.0; `react`/`react-dom` ^18.3.1; `react-router-dom` ^6.23.1 |
| Development | `@vitejs/plugin-react` ^4.3.0; `autoprefixer` ^10.4.19; `postcss` ^8.4.38; `tailwindcss` ^3.4.4; `vite` ^5.2.12 |

### Module 3 Frontend

Manifest: `module3/frontend/package.json`

| Group | Packages and declared versions |
|---|---|
| Runtime | `livekit-client` ^2.0.0; `axios` ^1.6.8; `recharts` ^2.12.4; `react`/`react-dom` ^18.3.1; `react-router-dom` ^6.23.0 |
| Development | `@types/react` ^18.3.1; `@types/react-dom` ^18.3.0; `@vitejs/plugin-react` ^4.3.0; `eslint` ^8.57.0; `eslint-plugin-react` ^7.34.1; `eslint-plugin-react-hooks` ^4.6.2; `vite` ^5.2.11 |

The source also contains an older `useDaily.js` hook importing `@daily-co/daily-js`, but that package is not declared in this manifest and the current interview pages use the LiveKit hook.

### Module 4 Frontend

Manifest: `module4/frontend/package.json`

| Group | Packages and declared versions |
|---|---|
| Runtime | `@monaco-editor/react` ^4.6.0; `lucide-react` ^0.390.0; `react`/`react-dom` ^18.3.1; `react-router-dom` ^6.23.1 |
| Development | `@vitejs/plugin-react` ^4.3.0; `autoprefixer` ^10.4.19; `postcss` ^8.4.38; `tailwindcss` ^3.4.4; `vite` ^5.2.12 |

## Shared Infrastructure

- **SQLite** is the local default for the services; PostgreSQL can be selected through database configuration. Python services use SQLAlchemy with `aiosqlite` or `asyncpg`.
- **FastAPI + Uvicorn** provide the Python APIs.
- **React + Vite + React Router + Tailwind CSS** power the separate frontend applications.
- **Monaco Editor** powers coding editors in the platform and Module 4 frontends.
- **Browser APIs** provide camera access, speech synthesis, and media capture; speech playback does not require an external LLM.

## Dependency Caveats

- Module 4 executes code using local subprocesses, not a Judge0 service. Its `gpt-4o-mini` integration can generate skill-based coding problems when configured.
- Module 2 uses OpenAI for question generation when `OPENAI_API_KEY` is configured and the curated question bank when it is not; its legacy FLAN-T5 model loading is disabled.
- Module 3 has multiple standalone implementations and its declared requirements do not include every package imported by the LiveKit and emotion-analysis source. Treat those optional paths separately from the integrated platform demo.
- To reproduce exact resolved JavaScript versions, use each frontend's lockfile when present. This catalog lists direct manifest declarations, not the full transitive dependency graph.