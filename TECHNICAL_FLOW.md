# CandEvalAI Technical Flow

This document describes the integrated demo application: React/Vite in `platform/frontend`, five FastAPI services, and PostgreSQL. The frontend calls service URLs directly; default URLs are defined in `platform/frontend/src/api.js` and can be overridden with the `VITE_MODULE*_URL` variables documented in the root [README](README.md).

## System Flow

```mermaid
sequenceDiagram
    actor Candidate
    actor HR
    participant UI as Platform UI (5175)
    participant M1 as Module 1 CV API (8000)
    participant M2 as Module 2 Written API (8002)
    participant M3 as Module 3 Interview API (8003)
    participant M4 as Module 4 Coding API (8004)
    participant M5 as Module 5 Jobs and Reports API (8005)
    participant DB as PostgreSQL

    Candidate->>UI: Browse jobs and apply
    UI->>M5: GET /jobs
    M5->>DB: Read active jobs
    Candidate->>UI: Upload resume (optional)
    UI->>M1: POST /parse-resume (multipart file)
    M1-->>UI: Parsed CV fields and skills
    UI->>M5: POST /jobs/{job_id}/apply
    M5->>DB: Save application and merged skills
    M5-->>UI: Candidate ID and test settings
    UI->>M2: POST /tests/generate
    M2->>DB: Save test session and questions
    Candidate->>UI: Answer and submit written test
    UI->>M2: POST /tests/{session_id}/submit
    M2->>DB: Grade and save answers/result
    UI->>M3: POST /interview/start
    M3->>DB: Save interview session/questions
    Candidate->>UI: Submit interview answers
    UI->>M3: POST /interview/{session_id}/answer
    M3->>DB: Score and save answers/result
    UI->>M4: POST /session/start
    M4->>DB: Assign problems to candidate
    Candidate->>UI: Run and submit code
    UI->>M4: POST /problems/{problem_id}/run or /submit
    M4->>DB: Save graded submissions
    UI->>M5: POST /module5/report
    M5->>M2: GET /module2/result/{candidate_id}
    M5->>M3: GET /module3/result/{candidate_id}
    M5->>M4: GET /module4/result/{candidate_id}
    M5->>DB: Aggregate and save final report
    HR->>UI: Review application and report
    UI->>M5: GET /module5/admin/applications and /module5/admin/reports
    HR->>UI: Save hiring decision
    UI->>M5: PATCH /applications/{candidate_id}/decision
    M5->>DB: Save HR decision
```

## Component Responsibilities

| Component         | Responsibility in the integrated demo                                                                                                                         | Main interfaces                                                                                                                 |
| ----------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------- |
| Platform frontend | Candidate and HR workflows, route navigation, camera behavior widget, and temporary active-session state in browser `localStorage`                            | `platform/frontend/src/App.jsx`, `platform/frontend/src/api.js`; port 5175                                                      |
| Module 1          | Accept PDF/DOCX uploads, extract text, and return structured resume data using parser rules and NLP helpers                                                   | `POST /parse-resume`, `GET /health`; port 8000                                                                                  |
| Module 2          | Generate skill-based written questions, persist attempts, and grade multiple-choice and short answers                                                         | `POST /tests/generate`, `POST /tests/{id}/submit`, `GET /module2/result/{candidate_id}`; port 8002                              |
| Module 3          | Select interview questions for candidate skills, store answers, and score responses; optional audio transcription requires an OpenAI API key                  | `POST /interview/start`, `POST /interview/{id}/answer`, `GET /module3/result/{candidate_id}`; port 8003                         |
| Module 4          | Assign coding problems, execute sample/custom runs, evaluate submissions against visible and hidden tests, and store code quality results                     | `POST /session/start`, `POST /problems/{id}/run`, `POST /problems/{id}/submit`, `GET /module4/result/{candidate_id}`; port 8004 |
| Module 5          | Own job and application records, merge role and resume skills for the assessment, gather module results, calculate the final report, and persist HR decisions | `/jobs`, `/applications`, `/module5/report`, `/module5/admin/*`; port 8005                                                      |
| PostgreSQL        | Persist jobs, applications, test sessions, answers, coding submissions, interview sessions, and final reports                                                 | Port 5432; connection configuration is in the root README                                                                       |

## Detailed Data Lifecycle

1. **Job setup:** HR creates a job through Module 5. The job includes a title, supported required skills, difficulty, and written-test question count.
2. **Resume parsing:** The platform sends the uploaded file to Module 1 as multipart form data. Module 1 validates PDF/DOCX, extracts plain text, parses candidate fields, and returns JSON. The browser keeps the CV data for the current workflow and submits it with the application.
3. **Application creation:** Module 5 stores the application and creates a Candidate ID. It maps recognized CV skill aliases to the written-test skill set and combines these with the job's required skills. The response provides the candidate ID and assessment settings.
4. **Written assessment:** The UI sends the candidate ID, skills, difficulty, and question count to Module 2. Module 2 creates a session and questions. On submission, it grades MCQs by answer key and short answers by semantic similarity, then persists the result.
5. **Interview:** Module 3 chooses questions based on the submitted skill list, stores an interview session, and scores each answer using configured keywords. The platform's `BehaviorCamera` separately produces a browser-side behavior score for report submission. The integrated demo uses `/interview/*`; the Daily.co video-room documentation in Module 3 describes a separate standalone implementation path.
6. **Coding assessment:** Module 4 assigns three problems to a candidate. Runs against visible test cases are for feedback; submissions are evaluated against visible and hidden test cases using local subprocess execution and stored. Python, Node.js, Java/Javac, and g++ are the supported runtimes. The candidate is asked to attempt at least two problems.
7. **Final report:** The final page sends candidate details, CV data, and an optional behavior score to Module 5. Module 5 fetches the latest written, interview, and coding results from the corresponding services, computes the CV and final scores, builds strengths/concerns and a summary, then saves the report. If a service has no completed result, that input may be absent and the final-score weights adapt to available data.
8. **HR review:** The dashboard reads application and report lists from Module 5. HR can inspect the report and update the application decision; Module 5 persists the decision and optional note.

## Persistence Boundaries

- PostgreSQL is the source of truth for application, assessment, and final-report records.
- Browser `localStorage` stores the active Candidate ID, identity and job details, CV payload, session IDs, progress markers, and behavior scores used by the UI. It is not the authoritative report store.
- Module 5 joins the workflow by Candidate ID and retrieves scores from Modules 2–4 when generating the final report.

## Demo Scope Notes

- The integrated platform's interview path is text-based and uses Module 3's `/interview/*` routes. Module 3's Daily.co/DeepFace README describes a distinct standalone video-interview prototype and is not the path called by the integrated platform API client.
- The older `module1/flow.md` and `module1/README.md` describe a standalone React app on port 5173 with localStorage-backed job matching. That is separate from the integrated platform on port 5175.
- The code-execution implementation uses local subprocesses, not a Judge0 service. Ensure each language runtime used in the demo is installed on the Module 4 backend host.
