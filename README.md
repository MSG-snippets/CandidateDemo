# CandEvalAI — AI-Powered Candidate Evaluation Platform

An end-to-end automated hiring pipeline: CV upload → written test → AI interview → coding assessment → final HR report.

**[HR & Candidate User Guide →](GUIDE.md)**

**Demo documentation:** [Step-by-step walkthrough](DEMO_WALKTHROUGH.md) · [Technical flow](TECHNICAL_FLOW.md)

**[API, libraries, LLMs, and agentic AI reference →](API_AND_LLM_REFERENCE.md)** · **[Full dependency catalog →](LIBRARIES_AND_MODELS.md)**

```bash
git clone https://github.com/Anishg198/candidate-evaluator.git
cd candidate-evaluator
```

---

## Architecture

```
platform/frontend   React + Vite UI               http://localhost:5175
module1/backend     CV parsing API (FastAPI)       http://localhost:8000
module2/backend     Written test API (FastAPI)     http://localhost:8002
module3/backend     Interview API (FastAPI)        http://localhost:8003
module4/backend     Coding test API (FastAPI)      http://localhost:8004
module5/backend     Final report API (FastAPI)     http://localhost:8005
SQLite              Local database per backend     module*/backend/*.db
```

---

## Prerequisites

Install these before anything else:

- **Python 3.11** — [python.org/downloads](https://www.python.org/downloads/) — **use 3.11 specifically** (Module 2 dependencies fail on 3.13; 3.11 has prebuilt wheels for all packages)
  - Mac: `brew install python@3.11`
  - Windows: download the 3.11.x installer from python.org
- **Node.js 18+** — [nodejs.org](https://nodejs.org/)
- **Git** — [git-scm.com](https://git-scm.com/) _(Windows: includes Git Bash — use Git Bash for all commands)_

For coding test language support (optional):

| Language   | Requirement                    |
| ---------- | ------------------------------ |
| Python 3   | included with Python           |
| JavaScript | Node.js (already required)     |
| Java       | JDK — `java` + `javac` in PATH |
| C++        | `g++` in PATH                  |

---

## Database

Each backend creates its own SQLite database automatically on first startup. No database server or setup script is required.

---

## Step 3 — Run the Backends

Open a **separate terminal** for each module. Run each block from the **repo root**.

> **Windows:** use Git Bash for all commands below. Replace `source .venv/bin/activate` with `source .venv/Scripts/activate`.

---

### Module 1 — CV Parsing

**Mac**

```bash
cd module1/backend
python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

**Windows (Git Bash)**

```bash
cd module1/backend
python -m venv .venv && source .venv/Scripts/activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

---

### Module 2 — Written Test

**Mac**

```bash
cd module2/backend
python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
MODEL_CACHE_DIR=/tmp/model_cache \
uvicorn main:app --host 0.0.0.0 --port 8002 --reload --timeout-keep-alive 300
```

**Windows (Git Bash)**

```bash
cd module2/backend
python -m venv .venv && source .venv/Scripts/activate
pip install -r requirements.txt
MODEL_CACHE_DIR=$TEMP/model_cache \
uvicorn main:app --host 0.0.0.0 --port 8002 --reload --timeout-keep-alive 300
```

**First startup only:** downloads `all-MiniLM-L6-v2` (~90 MB). Subsequent starts are instant.

For fresh questions from the OpenAI API, set `OPENAI_API_KEY` in `module2/backend/.env` (see `.env.example`). Without a key, or if the API is unavailable, the endpoint uses the local question bank.

---

### Module 3 — AI Interview

**Mac**

```bash
cd module3/backend
python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8003 --reload
```

**Windows (Git Bash)**

```bash
cd module3/backend
python -m venv .venv && source .venv/Scripts/activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8003 --reload
```

---

### Module 4 — Coding Test

**Mac**

```bash
cd module4/backend
python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8004 --reload
```

**Windows (Git Bash)**

```bash
cd module4/backend
python -m venv .venv && source .venv/Scripts/activate
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8004 --reload
```

Seed the coding problem bank (first time only):

**Mac**

```bash
python3.11 seed.py
```

**Windows (Git Bash)**

```bash
python seed.py
```

---

### Module 5 — Final Report

**Mac**

```bash
cd module5/backend
python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
MODULE2_URL=http://localhost:8002 \
MODULE3_URL=http://localhost:8003 \
MODULE4_URL=http://localhost:8004 \
uvicorn main:app --host 0.0.0.0 --port 8005 --reload
```

**Windows (Git Bash)**

```bash
cd module5/backend
python -m venv .venv && source .venv/Scripts/activate
pip install -r requirements.txt
MODULE2_URL=http://localhost:8002 \
MODULE3_URL=http://localhost:8003 \
MODULE4_URL=http://localhost:8004 \
uvicorn main:app --host 0.0.0.0 --port 8005 --reload
```

---

## Step 4 — Run the Frontend

Same on both platforms:

```bash
cd platform/frontend
npm install
npm run dev
```

Open `http://localhost:5175`

---

## HR Portal

URL: `http://localhost:5175/hr`
<!-- Demo password (sensitive, do not publish): `REDACTED_DEMO_PASSWORD` -->
<!-- Password: ask the project owner for the HR demo password. -->

**What you can do:**

- Create and manage job postings (skills, difficulty, question count)
- View all applications and each candidate's pipeline progress
- Read AI-generated evaluation reports with scores per module
- See time taken for each test (written, interview, coding)
- Set HR decisions — Approve or Reject candidates

---

## Candidate Flow

1. **Apply** — find an open job on the home page, submit name, email, and CV (PDF)
2. **Pre-test instructions** — camera check + environment guidelines before each test
3. **Written Test** — MCQ + short-answer questions tailored to CV skills, 30 min timer, auto-submits on expire
4. **AI Interview** — 5 text-based questions (technical + behavioural), AI-scored, 30 min timer, auto-submits on expire
5. **Coding Test** — algorithmic problems with live code execution, 45 min timer, auto-submits on expire; code auto-saved per problem so candidates can switch problems and return; custom input panel for testing against own inputs
6. **Done** — final report compiled and available to HR

Candidates receive a **Candidate ID** on applying. Use it on the home page to resume the pipeline after a break.

---

## Default Ports

| Service                 | Port |
| ----------------------- | ---- |
| Platform Frontend       | 5175 |
| Module 1 — CV Parsing   | 8000 |
| Module 2 — Written Test | 8002 |
| Module 3 — Interview    | 8003 |
| Module 4 — Coding       | 8004 |
| Module 5 — Report       | 8005 |

To override backend URLs in the frontend, create `platform/frontend/.env.local`:

```env
VITE_MODULE1_URL=http://localhost:8000
VITE_MODULE2_URL=http://localhost:8002
VITE_MODULE3_URL=http://localhost:8003
VITE_MODULE4_URL=http://localhost:8004
VITE_MODULE5_URL=http://localhost:8005
```

---

## Tech Stack

**Frontend:** React 18, Vite, Tailwind CSS, React Router, Monaco Editor

**Backends:** FastAPI, SQLAlchemy (async), SQLite, Uvicorn

**AI / ML:** OpenAI API question generation with an offline question-bank fallback, keyword-based scoring (interview grading), face-api (behavioural proctoring)

**Code Execution:** Local subprocess (Python, Node.js, Java, g++) — no Docker

---

## Troubleshooting

**`python: command not found` (Mac)** — Use `python3` on Mac. The README commands already use `python3` for Mac.

**Coding test fails with "Language not supported"** — Make sure `python3`, `node`, `javac`, `g++` are installed and in PATH.

**Camera not working** — browser requires `localhost`. Always access via `http://localhost:5175`, not a LAN IP.

**Written test shows no questions** — HR must create a job posting first.

**Port already in use:**

- Mac: `lsof -i :PORT` then `kill -9 PID`
- Windows: `netstat -ano | findstr :PORT` then `taskkill /PID <pid> /F`
