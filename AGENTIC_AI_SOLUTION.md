# CandEvalAI Agentic AI Solution Design

## 1. Purpose and Scope

CandEvalAI supports a candidate assessment workflow from job application through resume parsing, written assessment, interview, coding assessment, and HR review. This document describes the current implementation and a practical, human-governed agentic extension.

**Implementation status:** The repository currently implements a modular workflow across five FastAPI services. It is not yet a multi-agent application: workflow progression is driven by the frontend and service APIs, and most scoring and report generation use deterministic rules. The agent roles and orchestration layer below are a proposed design, not existing runtime components.

**Decision boundary:** AI may organize evidence, recommend follow-up actions, and draft explanations. It must not make or communicate a final hiring decision. HR remains accountable for approval or rejection.

## 2. Solution Overview

The proposed solution adds a bounded workflow orchestrator over the existing services. Each agent has a narrow responsibility, invokes only approved service tools, returns schema-validated data with evidence references, and records its actions. A graph or state machine controls which step runs next; agents cannot independently advance a candidate or change an HR decision.

The orchestrator should run the established assessment sequence, recover from transient service failures, identify missing evidence, and assemble an explainable review packet. The existing APIs remain the sources of assessment data; the orchestrator must not query service databases directly.

## 3. Current Platform

```mermaid
flowchart LR
    Candidate --> UI[React platform]
    HR[HR reviewer] --> UI
    UI --> M1[Module 1: resume parsing]
    UI --> M2[Module 2: written test]
    UI --> M3[Module 3: interview]
    UI --> M4[Module 4: coding test]
    UI --> M5[Module 5: jobs and reports]
    M5 --> M2
    M5 --> M3
    M5 --> M4
```

| Component           | Current responsibility                                                         | Default port |
| ------------------- | ------------------------------------------------------------------------------ | -----------: |
| `platform/frontend` | Candidate and HR workflows; React, Vite, React Router                          |         5175 |
| Module 1            | PDF/DOCX extraction and resume parsing with deterministic rules and spaCy      |         8000 |
| Module 2            | Written-test generation from a curated question bank and answer grading        |         8002 |
| Module 3            | Skill-matched interview questions, answer scoring, optional transcription      |         8003 |
| Module 4            | Coding sessions, local execution, test-case evaluation, and submission records |         8004 |
| Module 5            | Jobs, applications, score aggregation, reports, and HR decisions               |         8005 |

The services use SQLAlchemy and default to service-local SQLite databases. PostgreSQL can be selected through database configuration where the deployment is set up for it. The integrated frontend calls service APIs directly.

## 4. Proposed Agent Roles

| Agent                     | Responsibility                                                                                                               | Approved tools and output                                           | Guardrails                                                                                                                                     |
| ------------------------- | ---------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------- |
| Workflow Orchestrator     | Maintain candidate workflow state, invoke the next permitted step, retry transient failures, and flag incomplete assessments | Existing Module 1-5 APIs; typed workflow state and action log       | Explicit state transitions; bounded retries; no direct database access; no hiring decisions                                                    |
| Resume Evidence Agent     | Normalize parser output into skills, experience, and source-backed evidence                                                  | Module 1 parse endpoint; structured candidate evidence              | Preserve source text or document references; distinguish extracted facts from inference; allow candidate correction                            |
| Assessment Planning Agent | Compare job requirements with resume evidence and prepare skill coverage for assessments                                     | Module 5 job/application APIs; Module 2 and 3 session APIs          | Use job-related criteria only; do not infer protected or sensitive traits; request human review for ambiguous requirements                     |
| Written Assessment Agent  | Select an appropriate test from approved question content and summarize rubric-based results                                 | Module 2 generation, session, and result APIs                       | Use approved question bank and versioned scoring rules; no unsourced model-generated answer keys                                               |
| Interview Agent           | Prepare skill-aligned questions and summarize answers against a transparent rubric                                           | Module 3 interview APIs; optional approved LLM and source retrieval | Label model-generated content; retain source and rubric; use a deterministic fallback; do not infer personality or suitability from appearance |
| Coding Assessment Agent   | Start coding assessments and explain test outcomes using structured evidence                                                 | Module 4 session, run, submit, and result APIs                      | Execute candidate code only in an isolated runtime; no unrestricted agent shell access; evaluate against published policies and test results   |
| Report Synthesis Agent    | Gather completed results and produce a factual, traceable review packet                                                      | Module 5 report APIs and Module 2-4 result APIs                     | Scores are computed by versioned rules; cite each finding to its input; mark missing data; no automatic hire/reject action                     |
| HR Review Assistant       | Help HR inspect evidence, compare it with job criteria, and draft follow-up questions                                        | Read-only application/report APIs; optional draft generation        | HR must approve every decision and outbound communication; record reviewer and decision rationale                                              |

These are logical roles, not necessarily separate deployed services. Start with one orchestrator and narrowly scoped agent steps; split services only if deployment, scaling, or security boundaries require it.

## 5. Target Workflow

1. **Application intake:** Module 5 creates the application and candidate identifier. The orchestrator creates a workflow record and records consent, job, and configured assessment requirements.
2. **Resume evidence:** Module 1 extracts resume text and structured fields. The Resume Evidence Agent normalizes skills and experience, retaining provenance and marking uncertain extraction for review.
3. **Assessment plan:** The Assessment Planning Agent maps job requirements to available written, interview, and coding assessments. It records planned coverage and avoids using resume-inferred traits as eligibility criteria.
4. **Assessment execution:** Existing modules deliver the candidate-facing tests. The orchestrator tracks status and deadlines but does not answer questions or solve coding tasks on the candidate's behalf.
5. **Evidence review:** The written, interview, and coding agents transform module results into structured evidence summaries. Every score remains tied to its scoring method and source result.
6. **Report preparation:** The Report Synthesis Agent requests a Module 5 report and adds evidence references, missing-data notes, and model provenance. A report is marked as a recommendation for review, not a decision.
7. **Human decision:** HR reviews the report, supporting evidence, and limitations; HR records the final decision and rationale through Module 5.
8. **Audit and retention:** Store workflow transitions, tool calls, model/version identifiers, rubric versions, overrides, and final HR actions under the organization's retention policy.

## 6. AI and Model Stack

### Currently Used or Referenced

| AI component                                  | Current use                                                                                                            | Fallback or limitation                                                                                                                               |
| --------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------- |
| spaCy `en_core_web_sm` 3.8.0                  | Resume entity recognition and sentence processing in Module 1                                                          | Combined with deterministic parsing rules; it is NLP, not a generative LLM                                                                           |
| `sentence-transformers/all-MiniLM-L6-v2`      | Optional semantic similarity for Module 2 short-answer grading                                                         | If unavailable, Module 2 uses word overlap. The model is not required for API startup                                                                |
| OpenAI `gpt-4o-mini`                          | Optional written-test, interview, and coding-problem generation in Modules 2–4                                          | Requires `OPENAI_API_KEY`; Module 2 uses its bank if no key is configured, while Modules 3–4 also fall back on provider or source errors              |
| Curated question/problem banks                | Module 2 written tests, Module 3 interviews, and Module 4 coding sessions                                               | Active fallbacks; Module 2's legacy FLAN-T5 loading is disabled                                                                                      |
| OpenAI `whisper-1`                            | Optional audio transcription endpoint in Module 3                                                                      | Requires an OpenAI API key; not needed by the integrated text interview flow                                                                         |
| Keyword rubric                                | Module 3 interview answer scoring                                                                                      | Deterministic score from configured keywords; it is not an LLM evaluation                                                                            |
| face-api TinyFaceDetector / FaceExpressionNet | Browser-side camera and expression signals in the integrated platform                                                  | Computer vision, not an LLM. Treat these signals as experimental and do not use them in hiring decisions without appropriate validation and approval |
| Rule-based scoring and report synthesis       | Module 4 code outcomes and Module 5 aggregate score, recommendation, strengths, and concerns                           | Deterministic rules; outputs still require HR interpretation                                                                                         |

No dedicated agent framework is currently used. Older research notes may mention other models or execution engines; they are not part of the integrated runtime described here.

### Recommended Agentic Extension

- **Orchestration:** Add a Python graph/state-machine orchestrator (LangGraph is a suitable candidate) with explicit nodes, transitions, timeouts, retry limits, and human-approval gates. Keep workflow state separate from model conversation history.
- **LLM provider:** Use an approved hosted model such as the existing OpenAI integration only for bounded language tasks: question drafting, evidence summarization, and HR-facing explanations. Keep deterministic scoring as the baseline until a separately validated rubric justifies a change.
- **Structured outputs:** Define request/response contracts with Pydantic. Validate model output, reject malformed or unsupported claims, and require evidence identifiers for report statements.
- **Retrieval:** Restrict question-generation sources to approved, licensed materials. Store source URL, title, retrieval time, and content/license metadata with each generated question.
- **Fallbacks:** Every LLM step must have a defined non-LLM fallback or a clear state that requests human review. Never silently replace a failed model call with a fabricated result.

The proposed agentic stack is an addition; LangGraph and any new model provider are not dependencies in the current repository.

## 7. Technical Stack

| Layer           | Current technology                                                                                           | Agentic extension                                                                                                    |
| --------------- | ------------------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------- |
| Candidate/HR UI | React 18, Vite 5, React Router 6, Tailwind CSS, Lucide icons, Monaco Editor                                  | Keep current UI; add workflow status, evidence provenance, and explicit HR approval controls                         |
| API services    | Python, FastAPI, Uvicorn, Pydantic request/response models                                                   | Add orchestrator API and typed agent/tool contracts                                                                  |
| Persistence     | SQLAlchemy async; SQLite defaults; PostgreSQL support when configured                                        | Persist workflow state, action audit, model/rubric versions, and approvals                                           |
| AI/NLP          | spaCy; optional Sentence Transformers; optional OpenAI interview question creation and Whisper transcription | Controlled graph orchestrator, approved LLM calls, validated JSON outputs, constrained retrieval                     |
| Code assessment | Local subprocess execution plus Python, Node.js, Java/Javac, or g++ runtimes                                 | Isolated sandbox with resource limits and network restrictions before production use                                 |
| Integration     | Frontend calls Module 1-5 REST APIs directly; Module 5 gathers assessment results                            | Orchestrator invokes existing APIs using service credentials and least privilege; no direct model-to-database access |
| Configuration   | Environment variables and per-service settings                                                               | Central secret manager, rotation, environment separation, and auditable model configuration                          |

Project documentation targets Python 3.11 for dependency compatibility and Node.js 18 or later. Confirm runtime compatibility against the pinned manifests before deployment.

## 8. Safety, Fairness, and Security Controls

- **Human accountability:** Keep hiring decisions, candidate rejection, and external communications behind an explicit HR approval step.
- **Job-related evidence:** Restrict inputs to documented job criteria and assessment results. Do not infer protected characteristics or use them in ranking.
- **Behavioral signals:** The current report can incorporate a browser behavior score into its weighted score. For hiring use, exclude camera/expression or emotion-derived signals unless they have passed documented validity, fairness, privacy, and legal review; do not treat them as evidence of competence.
- **Explainability:** Show the source assessment, rubric version, score calculation, model-generated text, uncertainty, and missing evidence for each report claim.
- **Privacy:** Minimize resume/audio retention, obtain consent for optional audio or camera processing, encrypt data in transit and at rest, and enforce role-based access and retention/deletion controls.
- **Prompt and tool security:** Treat resumes, candidate answers, and retrieved pages as untrusted input. Use allowlisted tools, strict schemas, prompt-injection-resistant boundaries, rate limits, and audit logs. Never expose credentials in prompts or browser code.
- **Code execution:** Candidate code is untrusted. Do not grant an LLM shell access or run submitted code on an unrestricted host. Use a sandbox with CPU, memory, process, filesystem, and network limits.
- **Model governance:** Version prompts, model identifiers, source material, and evaluation rubrics. Evaluate output quality and disparate outcomes before changing any scoring behavior.

## 9. Rollout Plan

1. **Baseline and contracts:** Freeze current scoring behavior; define typed evidence, workflow, and audit schemas; add service timeout and failure-state handling.
2. **Orchestrator in shadow mode:** Have the graph track the existing flow without changing candidate outcomes. Compare its transitions and report inputs with the current workflow.
3. **Evidence summaries:** Add bounded, source-linked summaries for HR review. Keep all scores and recommendations deterministic and unchanged.
4. **Human-in-the-loop pilot:** Enable HR approval and override tracking for a limited cohort. Test accessibility, privacy, fairness, failure recovery, and audit completeness.
5. **Production gate:** Proceed only after security review, model/provider approval, sandboxing of code execution, retention policy implementation, and documented acceptance criteria.

## 10. Success Measures

- Assessment completion and service reliability by stage.
- Percentage of report claims with traceable source evidence.
- Model output validation, fallback, and human-override rates.
- HR review time and reviewer agreement, measured without treating agreement as proof of fairness.
- Accessibility, privacy, security, and outcome audits across relevant candidate groups.
- No automated hiring decisions or unreviewed candidate communications.

## References

- [Technical flow](TECHNICAL_FLOW.md)
- [Libraries and models](LIBRARIES_AND_MODELS.md)
- [Platform setup and user flow](README.md)
