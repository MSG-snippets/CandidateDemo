# Change Log: Dynamic, Skill-Based Question Generation and Related Features

This document lists the changes made to CandEvalAI. Existing code was not deleted. Replaced code is commented out or kept as a legacy function, unless noted.

## 1. Documentation
| File | Change |
|---|---|
| `API_AND_LLM_REFERENCE.md` | New. Details every API, library and LLM used, and explains the "agentic" feature. |
| `README.md`, `LIBRARIES_AND_MODELS.md`, `AGENTIC_AI_SOLUTION.md` | Updated. |
| `CHANGES.md` | This file. |

The two reference docs do not yet cover the dynamic-language, remote-execution and 503 behaviour described below.

## 2. HR portal: downloadable reports
- `platform/frontend/src/utils/candidateWorkbook.js` (new, uses the `write-excel-file` package):
  - Builds a per-candidate `.xlsx` with status, results and requirements.
  - `downloadAllCandidatesWorkbook` builds one workbook with a Candidates sheet and a Job Requirements sheet.
- `platform/frontend/src/pages/HRDashboard.jsx`: added an "Excel" button per candidate and a "Download All (Excel)" button in the header.
- Not tested in a browser (Playwright Chromium is missing); the frontend build passes.

## 3. Dynamic question generation (no question bank)
All three modules now generate questions through the OpenAI API and no longer fall back to the bank. If generation fails, the service returns an error. The bank code is kept but unreachable.

### Module 4: coding
- `services/question_generator.py`:
  - **Sources:** Stack Exchange questions are fetched by skill, first with the `algorithm` tag and then without it. Skills with no usable result get a "skill-only" source, so the model writes the problem from the skill alone.
  - **Language choice:** the model picks languages from a live catalog of about 70, keeping only the newest version of each. Excluded types are plain text, executable, multi-file, assembly, sqlite and bash. Each problem can offer a different language set.
  - **Code structure:** the starter code and driver code are per-language, and the starter must be an unsolved stub. They are combined into one source file.
  - **Go fix-up:** `_normalize_go_imports` moves and prunes Go imports so the combined file compiles.
  - **Errors:** failures raise `QuestionGenerationError`.
  - **Legacy code:** the old generator is kept as `_generate_coding_problems_legacy`.
- `services/judge0.py`:
  - **Language catalog:** `get_language_catalog` reads the language list from `EXECUTION_API_URL` (default `https://ce.judge0.com`).
  - **Execution:** a local runtime is used if the binary exists. Otherwise code runs through the remote API (`_execute_remote`, up to 3 at a time).
- `routers/problems.py`:
  - A language is allowed only if the problem has starter code and a driver for it.
  - `GET /problems/{id}` now returns `languages`.
- `routers/session.py`: `/session/start` returns HTTP 503 on generation failure.

### Module 3: interview
- `app/services/interviewer.py`:
  - Added `QuestionGenerationError`. There is no bank fallback.
  - Missing Stack Exchange sources are padded with generated skill-only sources.
  - Empty behavioural keywords now get defaults. This was why Module 3 silently used the bank before.
- `app/routers/interview.py`: `/interview/start` returns HTTP 503 on failure.

### Module 2: written test
- `services/generator.py`: raises an error when there is no API key instead of using the bank.

### Frontend: coding editor
- `LanguageSelector.jsx` takes a `languages` prop.
- `CodeEditor.jsx` maps language names to Monaco editor languages.
- `CodingEditorPage.jsx` uses each problem's language list and loads the saved or starter code for the first language.

## 4. Resume skill detection (for example AEM)
**Cause:** skills were matched only against a fixed dictionary (`SKILLS_DB` and `SKILL_ALIASES` in `module1/backend/app/parser.py`), and Module 5 dropped any skill outside its list of 11.

**Fixes:**
- `module1/backend/app/llm_skills.py` (new): asks the LLM for all technical skills, using only the standard library. It reads the key from the environment, the module 1 `.env`, or the Module 2–4 `.env` files. Any failure returns an empty list.
- `module1/backend/app/main.py`: `/parse-resume` merges the LLM skills with the dictionary skills.
- `module5/backend/routers/jobs.py`: the apply flow now keeps CV skills outside the fixed list. The old merge line is commented out.
- `platform/frontend/src/components/SkillEditor.jsx` (new), used in `CVPage.jsx` and `ApplyPage.jsx`: skills show as chips that can be removed, with a box to add missed skills. The old read-only chips are commented out in `CVPage.jsx`.

## 5. Environment and operations
- Modules 3–5 run on new `.venv`s built with `py -3.14`, because Python 3.15 cannot build the pinned wheels. `asyncpg` was dropped, some version pins were relaxed, and `greenlet` was added for Module 3.
- Ports: frontend 5175; Module 1 on 8000; Modules 2–5 on 8002–8005.
- All five backends and the frontend were restarted after the changes.

## 6. Caveats
- **Public execution API:** `ce.judge0.com` is rate-limited and sends candidate code to a third party. Set `EXECUTION_API_URL` to a self-hosted Judge0 for production.
- **Generated drivers:** the model writes them, so a driver for a less common language can still be wrong occasionally.
- **Unreachable bank code:** the question-bank code in Modules 2, 3 and 4 is still present but can no longer run.
- **Module 2 `/resume/parse`:** this route still uses a fixed keyword list. The UI does not call it, so it was left alone.
- **Not browser-tested:** the Excel export, the language selector and the skill editor.
