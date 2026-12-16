# CandEvalAI Demo Walkthrough

This guide is for presenting the integrated application in `platform/frontend`. It follows the live candidate and HR screens, not the separate Module 1 prototype flow.

## Before the Demo

1. Install the prerequisites and start PostgreSQL as described in the root [README](README.md).
2. Start the Module 1–5 backends and the platform frontend using the README commands. The demo UI is at `http://localhost:5175`.
3. Confirm each backend is reachable at its `/health` endpoint:
   - Module 1: `http://localhost:8000/health`
   - Module 2: `http://localhost:8002/health`
   - Module 3: `http://localhost:8003/health`
   - Module 4: `http://localhost:8004/health`
   - Module 5: `http://localhost:8005/health`
4. Open `http://localhost:5175/hr` and create an active job if none exists. Use supported skills such as Python, SQL, Java, JavaScript, C++, Data Structures, or Algorithms. A five-question, medium-difficulty role keeps the live demonstration brisk.
5. Confirm the Module 4 language runtimes you plan to demonstrate are installed on the backend host: Python, Node.js, and optionally Java/Javac or g++. Allow camera access in the browser when the behavior-monitoring panel is shown.

## Candidate Demo

1. Open `http://localhost:5175` and select an active job.
2. On the application screen, upload a PDF or DOCX resume. The parser fills detected name, email, and skills when available. Resume upload is optional; the job's required skills can still be used.
3. Review the name and email, then submit the application. On the confirmation page, copy the generated Candidate ID; it is the key used to resume and join the assessment results.
4. Select **Start Written Assessment**. Wait for the tailored questions to load, answer them, and submit before the 30-minute timer expires. The demo job's question count controls how many questions are generated.
5. Continue to the AI interview. Allow camera access, answer the displayed technical and behavioral questions, and complete or finish the interview early. The integrated platform interview is text-based with optional browser speech playback; it is not the standalone Daily.co video-room workflow.
6. Continue to the coding assessment. Open a problem, choose a supported language, run sample tests, and submit code. Attempt at least two of the three assigned problems for the intended coding score, then select **Finish & Submit All** when ready. The assessment has a 45-minute limit.
7. Wait on the finalisation screen while the report is assembled. The confirmation view displays the Candidate ID again for status tracking.

## HR Demo

<!-- Demo password (sensitive, do not publish): `REDACTED_DEMO_PASSWORD` -->
1. Open `http://localhost:5175/hr` and enter the demo password (ask the project owner).
2. Show the **Jobs** tab and the role used for the candidate application.
3. In **Applications**, find the candidate by name, email, or Candidate ID and open the detailed report.
4. Review the CV, written, interview, behavior, coding, and final scores, along with the recommendation, strengths, concerns, and assessment details. Scores can be absent or lower when a stage was skipped or not submitted.
5. Use the report decision control to mark the application approved, rejected, or pending, and optionally save a note.

## Resume a Demo Application

Return to the landing page, enter the saved Candidate ID in **Track Your Application**, and select **Continue Assessment**. Browser-local session details are also used during an active assessment, so keep using the same browser profile for the smoothest demonstration.

## Presenter Notes

- Timers are real: the written assessment is 30 minutes, the interview is 30 minutes, and coding is 45 minutes. Submit stages early to fit a live demo.
- First startup may take longer while Module 2 loads its language models. Start the services before presenting.
- The progress tracker relies on module result endpoints. Currently, Module 4 can return a result after a coding session is created, even before a submission, so the tracker may show coding as complete early.
- Resume parsing and assessment scores are automated estimates for demonstration and review; the final recommendation is decision support, not an automatic hiring decision.
- The standalone guides in individual modules may describe other prototypes or ports. Follow the root README and this guide for the integrated platform.
