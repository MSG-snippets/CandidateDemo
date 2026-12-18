---
title: Interview answer box disappears when an earlier attempt's start time is stale
date: 2026-12-18
category: ui-bugs
module: interview
problem_type: ui_bug
component: frontend
severity: high
symptoms:
  - Candidate opens the AI interview and sees the question but no answer textarea
  - Timer shows no time left, or the interview ends immediately on load
root_cause: logic_error
resolution_type: code_fix
retire_when: The interview timer stops reading a per-candidate start time from localStorage, or the completed state no longer hides the answer box
tags: [interview, localStorage, timer, textarea, stale-state]
---

# Interview answer box disappears when an earlier attempt's start time is stale

## Problem
The AI interview page (`platform/frontend/src/pages/InterviewPage.jsx`) hides the answer textarea once the interview is marked completed. A returning candidate with an old start time saw the question with no way to answer, so the interview could not be taken.

## Symptoms
- The question text renders, but no textarea is present.
- The countdown is at zero or expires right away.

## What Didn't Work
- None recorded in the session. The cause was found by reproducing the bug: a start timestamp 31 minutes in the past was planted in localStorage, and the answer box count came back as 0.

## Solution
The interview start time is stored per candidate in localStorage under `plt_interview_start_<candidateId>`. Two changes fix the bug:

1. When the interview finishes, whether by completing all questions or by the timer expiring, the stored start time is removed:

   ```js
   localStorage.removeItem(`plt_interview_start_${candidateId}`)
   setCompleted(true)
   ```

2. When a stored start time has run out, `getInterviewTimeRemaining` starts a fresh 30 minutes instead of returning zero. A start time that still has time left is kept, so a page refresh does not reset the clock:

   ```js
   function getInterviewTimeRemaining(candidateId) {
     const key = `plt_interview_start_${candidateId}`
     const stored = localStorage.getItem(key)
     if (stored) {
       const remaining = INTERVIEW_DURATION - Math.floor((Date.now() - parseInt(stored)) / 1000)
       if (remaining > 0) return remaining
     }
     localStorage.setItem(key, String(Date.now()))
     return INTERVIEW_DURATION
   }
   ```

The fix is on branch `feat/avatar-kit` in the commit "release interview timer when the interview finishes" (release the timer on completion) and the commit "start a fresh interview timer when the earlier attempt ran out" (fresh 30 minutes). Both are local, not yet on `origin/main`, so search the log by those messages if the SHAs change on merge.

## Why This Works
The answer box is rendered only when `completed` is false. Before the fix, the start time was never cleared, so a candidate who returned later had a start time more than 30 minutes old. The `Timer` computed zero remaining time and called `handleFinishEarly`, which set `completed` to true. The textarea was then hidden for good. Clearing the key on completion and restarting the clock for returning candidates means an expired start time can no longer end the interview on load.

## Prevention
- Any per-candidate state kept in localStorage must be cleared when its owning flow ends. An entry left behind can change behaviour on a later visit.
- A test in `InterviewPage.test.jsx` plants a start time 31 minutes old and expects the textarea to be enabled with a new timestamp. Keep it when changing the timer.
- When a timer expiry changes page state, check what the user can still do after it fires.

## Related Issues
- Test: "starts a fresh 30 minutes when the earlier attempt ran out" in `platform/frontend/src/pages/InterviewPage.test.jsx`
- The two fix commits on branch `feat/avatar-kit` (search the log for "release interview timer" and "fresh interview timer")
