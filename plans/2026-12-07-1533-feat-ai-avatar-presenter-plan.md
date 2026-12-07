---
title: AI Avatar Presenter - Plan
type: feat
date: 2026-12-07
topic: ai-avatar-presenter
artifact_contract: ce-unified-plan/v1
product_contract_source: ce-brainstorm
execution: code
---

# AI Avatar Presenter - Plan

## Goal Capsule

- **Objective:** Candidates receive interview questions from a visible, speaking 3D avatar instead of a static bot icon and browser speech synthesis, making the AI interviewer feel present.
- **Means:** Kokoro ONNX TTS on the Module 3 backend returns audio; a Three.js ReadyPlayerMe GLB avatar in the browser lip-syncs to amplitude. (KTD1–KTD4)
- **Product authority:** Module 3 backend (`module3/backend/`) and platform React frontend (`platform/frontend/`).
- **Open blockers:** None.

---

## Product Contract

> Product Contract unchanged — enriched with Planning Contract and Implementation Units; no scope change.

### Summary

Replace `window.speechSynthesis` and the `Bot` icon in `InterviewPage.jsx` with a Kokoro-powered `POST /tts` endpoint on Module 3 and a Three.js ReadyPlayerMe 3D avatar whose mouth morph target animates from audio amplitude.

### Problem Frame

The current AI interviewer announces questions through browser speech synthesis tied to a static icon. The voice quality is device-dependent and varies by OS; there is no visual presenter. Replacing both with a local Kokoro TTS backend and a 3D avatar gives candidates a consistent, credible interviewer voice and presence on every machine, without relying on CDN or cloud TTS services.

### Key Decisions

- **TTS engine: Kokoro via `kokoro-onnx`** (session-settled: user-directed — chosen over Web Speech API and remote hosted TTS: runs fully local/offline, no cloud dependency, ONNX Runtime already present in module3 venv). Governs R2, R3.
- **Avatar source: ReadyPlayerMe GLB stored in `platform/frontend/public/models/`** (session-settled: user-directed — chosen over a custom rigged model: zero-cost, production-quality ARKit blend shapes, no licensing friction). Governs R5, R6.
- **Rendering location: hybrid — Kokoro TTS on Module 3 backend, 3D avatar in browser** (session-settled: user-directed — chosen over full-browser or full-server: LLM and TTS stay collocated on the backend, the browser handles only playback and viseme animation). Governs R2, R4, R5.

### Requirements

**Backend — Module 3 TTS endpoint**

- R1. Module 3 (`module3/backend`) exposes a `POST /tts` endpoint that accepts a JSON body `{ "text": "<string>" }` and returns audio as `audio/wav`.
- R2. The endpoint synthesises speech using `kokoro-onnx`; the Kokoro ONNX model file is downloaded on first use and cached locally so subsequent calls are fast.
- R3. `kokoro-onnx` is added to `module3/backend/requirements.txt`; no other module's dependencies change.

**Frontend — avatar playback**

- R4. `platform/frontend/src/api.js` exposes a `synthesiseSpeech(text)` function that calls `POST /tts` on Module 3 and returns the audio `Blob`.
- R5. `InterviewPage.jsx` renders a Three.js canvas containing the ReadyPlayerMe GLB avatar in place of the current `Bot` icon chat bubble; the GLB file is served from `platform/frontend/public/models/avatar.glb`.
- R5a. While the GLB file is being fetched and parsed by Three.js, the avatar slot shows a loading indicator (spinner or static placeholder); once the first frame is rendered, the loading indicator is replaced by the live canvas.
- R6. When the avatar speaks, an `AudioContext` `AnalyserNode` measures amplitude from the decoded audio and drives the avatar's mouth morph target (`viseme_O` or equivalent ARKit blend shape).
- R7. The existing `speak()` call in `InterviewPage.jsx` is replaced by: fetch audio from `synthesiseSpeech`, decode via `AudioContext`, play it, and animate the mouth morph target while audio plays; `window.speechSynthesis` is removed from the interview flow.
- R7a. While `synthesiseSpeech` is in-flight (between the API call and audio playback start), the avatar displays a subtle visual indicator — a gentle idle animation or a "preparing" state — so candidates see that audio is incoming rather than a frozen avatar.

**Compatibility**

- R8. All other interview behaviours — answer submission, scoring, timer, emotion feed from Module 3, results page — are unaffected by this change.

### Actors

- A1. **Candidate** — interacts with the interview page; sees and hears the avatar presenter.
- A2. **Module 3 backend** — runs Kokoro TTS inference and returns audio bytes.
- A3. **Browser (Three.js + WebAudio)** — loads the GLB, plays audio, animates morph targets.

### Key Flows

- F1. Question delivery
  - **Trigger:** Module 3 returns the next interview question text to `InterviewPage.jsx`.
  - **Actors:** A1, A2, A3.
  - **Steps:**
    1. Frontend calls `synthesiseSpeech(questionText)` → `POST /tts` on Module 3; avatar enters "preparing" visual state (R7a).
    2. Module 3 runs Kokoro inference, returns audio blob.
    3. Browser decodes audio via `AudioContext`, starts playback; "preparing" state ends.
    4. `AnalyserNode` reads amplitude frame-by-frame; morph target weight on `viseme_O` is set proportionally.
    5. Mouth animates while audio plays; resets to 0 on `ended`.
  - **Covers:** R4, R5, R6, R7, R7a.

- F2. Cold start (first TTS call per server restart)
  - **Trigger:** `POST /tts` received when Kokoro model not yet loaded.
  - **Steps:** Server downloads and caches ONNX model files (~300 MB first time), loads pipeline, synthesises audio. Subsequent calls skip download.
  - **Covers:** R2.

### Acceptance Examples

- AE1. **Happy path — question spoken**
  - **Covers:** R1, R4, R5, R6, R7.
  - **Given:** Module 3 running with `kokoro-onnx` installed; avatar GLB present at `platform/frontend/public/models/avatar.glb`.
  - **When:** Candidate reaches the first interview question.
  - **Then:** 3D avatar visible; audio plays the question text; avatar mouth animates during playback; `window.speechSynthesis` not invoked.

- AE2. **TTS backend unavailable**
  - **Covers:** R7, R8.
  - **Given:** Module 3 TTS endpoint returns non-200.
  - **When:** `synthesiseSpeech` rejects.
  - **Then:** Question text still displays; interview flow continues without audio; no unhandled error thrown.

- AE3. **Morph target absent**
  - **Covers:** R6.
  - **Given:** Loaded GLB has no `viseme_O` blend shape.
  - **When:** Audio plays.
  - **Then:** Audio plays normally; no Three.js error thrown; avatar is static.

- AE4. **GLB loading state**
  - **Covers:** R5a.
  - **Given:** Interview page has loaded; browser has not yet received the GLB file.
  - **When:** The interview page renders.
  - **Then:** A loading indicator occupies the avatar slot; once Three.js renders the first frame of the GLB, the indicator is replaced by the live canvas.

### Success Criteria

- `POST /tts` returns a valid audio blob for a 10-word string in under 10 s on the first warm synthesis call (after the ONNX model is cached and the pipeline is loaded); under 3 s on subsequent warm calls. Cold-start model download on first server launch is expected to take 30–120 s and is not subject to these thresholds — see Risks & Dependencies.
- Mouth morph target visibly animates during playback when inspected in the browser.
- Zero regressions in answer submission, emotion feed, and results page flows.

### Scope Boundaries

**Deferred for later**
- Phoneme-accurate viseme mapping (requires Kokoro phoneme output or forced-alignment; not available in `kokoro-onnx` today).
- Avatar idle animation (blinking, head sway) while awaiting answer.
- Candidate-facing avatar customisation.

**Outside this plan**
- Facial expression sensing — already built in `module3/backend/app/routers/emotion.py`; no changes needed.
- Voice cloning or custom voice selection beyond Kokoro defaults.
- WebRTC or server-sent audio streaming.

### Dependencies / Assumptions

- `onnxruntime` (or `onnxruntime-cpu`) is already present in the module3 venv; `kokoro-onnx` can install alongside it.
- A ReadyPlayerMe GLB exported with ARKit 52 blend shapes (or at minimum a `viseme_O` morph target) is placed at `platform/frontend/public/models/avatar.glb` before U3 is tested.
- `three` is not yet in `platform/frontend/package.json` — it must be added (U2).
- Module 3 CORS config (`allow_origins=["*"]`) already allows the frontend origin; no CORS change needed for `/tts`.

### Outstanding Questions

- OQ2. **Deferred to Planning (resolved below):** Whether `/tts` route lives in a new router file or an existing one → new file `tts.py` (keeps concerns separated; follows repo pattern).
- OQ3. **Deferred to Planning (resolved below):** Three.js canvas sizing → fixed-dimension canvas overlay in the avatar slot, sized via Tailwind utility classes.

---

## Planning Contract

### Key Technical Decisions

- KTD1. **Lazy Kokoro pipeline init via `lru_cache(maxsize=1)`** — same pattern as `_get_whisper_model` in `module3/backend/app/routers/interview.py:23-26`. Pipeline loads once on first request and is reused for every subsequent call, keeping cold-start cost to a single download/load cycle. Governs U1.
- KTD2. **Sync Kokoro inference wrapped in `run_in_executor`** — `kokoro-onnx` ONNX inference is CPU-bound synchronous Python. Calling it inside `asyncio.get_event_loop().run_in_executor(None, ...)` keeps the FastAPI event loop unblocked during warm inference calls. Cold-start pipeline initialisation (the first call after a server restart) still runs synchronously on the event loop — the pipeline lazy-loader executes before the executor is invoked — blocking it for the full download-and-load duration (30–120 s on a slow connection). Use the lifespan warm-up option described in Risks if blocking on cold start is unacceptable in production. Governs U1.
- KTD3. **Raw `three` npm package (not `@react-three/fiber`)** (session-settled: user-approved — chosen over react-three/fiber: fewer new abstractions, no additional render-loop that conflicts with the page's existing useEffect/cleanup pattern already used by `BehaviorCamera`). Governs U3.
- KTD4. **`AudioContext` created on demand inside `speak()`** — browser autoplay policy requires `AudioContext` to be created or resumed in a user-gesture callback. `speak()` is called only after the user initiates the interview via the start button, so creating `AudioContext` there satisfies the policy without a separate gate. Governs U4.

### High-Level Technical Design

Question delivery across components:

```mermaid
sequenceDiagram
    participant UI as InterviewPage (React)
    participant API as api.js
    participant M3 as Module 3 /tts
    participant K as Kokoro ONNX
    participant AC as AudioContext + AnalyserNode
    participant AV as Three.js Avatar

    UI->>API: synthesiseSpeech(questionText)
    API->>M3: POST /tts { text }
    M3->>K: pipeline(text)
    K-->>M3: audio_bytes (WAV)
    M3-->>API: 200 audio/wav Blob
    API-->>UI: Blob
    UI->>AC: decodeAudioData(blob)
    UI->>AC: source.connect(analyser → destination)
    UI->>AC: source.start()
    loop per animation frame while playing
        UI->>AC: getByteFrequencyData(dataArray)
        UI->>AV: morphTargetInfluences[mouthIdx] = amplitude/255
    end
    AC-->>UI: source.onended
    UI->>AV: morphTargetInfluences[mouthIdx] = 0
```

### Assumptions

These are unconfirmed planner bets (auto mode — not user-validated):

- **Voice ID: `af_heart`** — OQ1 from the brainstorm was not answered before planning; `af_heart` is used as the default. This is a one-line change in U1 if the user later chooses a different voice.
- **GLB includes `viseme_O`** — the ReadyPlayerMe export will include at least one ARKit mouth blend shape. AE3 covers the case where it does not.
- **`onnxruntime` or `onnxruntime-cpu` is in the module3 venv** — a fresh install would require adding it too; the plan assumes it is present per the brainstorm's dependency note.

### Risks & Dependencies

- **Cold-start TTS latency** — the first `POST /tts` call after a server restart triggers `kokoro-onnx` to download ~300 MB of ONNX model files and load them into memory. This can take 30–120 s on a slow connection. Mitigation: document this in a startup note; the Success Criteria threshold (under 10 s) applies only to warm calls; consider a lifespan warm-up call if the first-question UX is unacceptable after testing.
- **`onnxruntime` venv dependency** — `kokoro-onnx` requires `onnxruntime` or `onnxruntime-cpu` already installed in the Module 3 venv. If the venv was created without it, `pip install kokoro-onnx` will install it, but a CPU-only machine should explicitly pin `onnxruntime-cpu` to avoid pulling the GPU variant. Implementer should verify the venv before running `pip install`.
- **Three.js new to this codebase** — the frontend has no existing Three.js usage. A malformed or non-ARKit GLB will cause silent failures (`morphTargetDictionary` absent, `morphMeshRef` stays null). AE3 covers this; U3's test scenarios include the missing-GLB and missing-morph-target paths to surface the failure early.

---

## Implementation Units

### U1. Module 3 TTS Endpoint

**Goal:** Add a `POST /tts` endpoint to Module 3 that lazily loads the Kokoro pipeline and returns synthesised speech as a WAV blob.

**Requirements:** R1, R2, R3; Key Decision: Kokoro (session-settled, Governs R2, R3).

**Dependencies:** None.

**Files:**
- `module3/backend/requirements.txt` — add `kokoro-onnx` and `soundfile`
- `module3/backend/app/routers/tts.py` — new router
- `module3/backend/app/main.py` — register `tts_router`

**Approach:**
1. Append `kokoro-onnx` and `soundfile` to `requirements.txt` after the existing ONNX-related entries.
2. Create `tts.py` with `APIRouter(tags=["tts"])` and a Pydantic `TTSRequest(text: str)` model.
3. Add a module-level `_get_kokoro_pipeline` function decorated with `@lru_cache(maxsize=1)` that imports and initialises the `kokoro-onnx` `Kokoro` object with model paths only (no voice argument — voice is a per-call argument passed at inference time, not at construction). (KTD1)
4. In the `POST /tts` handler, run inference via `await asyncio.get_running_loop().run_in_executor(None, lambda: _get_kokoro_pipeline().create(text, voice="af_heart", speed=1.0, lang="en-us"))` to keep the event loop unblocked during warm inference. (KTD2) The lambda closes over `text` and passes voice and speed arguments that belong at call time.
4b. Collect audio samples from the pipeline output and encode to WAV bytes: concatenate sample arrays from the generator, then write to a `BytesIO` buffer using `soundfile.write(buf, samples, samplerate=24000, format="WAV")`; pass `buf.getvalue()` as `audio_bytes`.
5. Return `Response(content=audio_bytes, media_type="audio/wav")`.
6. In `main.py`, import and register `tts_router` following the existing `interview_router` pattern.

**Patterns to follow:** `_get_whisper_model` lazy-load in `module3/backend/app/routers/interview.py:23-26`; `app.include_router` in `module3/backend/app/main.py:30`.

**Test scenarios:**
- `POST /tts {"text": "Tell me about yourself"}` → 200, `Content-Type: audio/wav`, non-empty body.
- Two sequential `POST /tts` calls → second call returns in under 3 s (pipeline already warm; model files not re-downloaded).
- `POST /tts {"text": ""}` → document the returned status (200 with silence, or 422); either is acceptable; implementer picks the most natural `kokoro-onnx` behaviour.
- Server starts with the new router registered → `/health` still returns `{"status": "ok"}` and existing `/interview/start` endpoints remain reachable.

**Verification:** `uvicorn app.main:app` starts cleanly; `curl -X POST http://localhost:8003/tts -H "Content-Type: application/json" -d '{"text":"Hello"}' -o /tmp/out.wav` produces a playable WAV file.

---

### U2. Frontend `synthesiseSpeech` API + Three.js Dependency

**Goal:** Expose `synthesiseSpeech(text)` in `api.js` and add `three` to the frontend package so U3 can import it.

**Requirements:** R4; KTD3.

**Dependencies:** U1 (endpoint must exist for integration testing).

**Files:**
- `platform/frontend/package.json` — add `"three": "^0.169.0"` (or current stable) to `dependencies`
- `platform/frontend/src/api.js` — add `synthesiseSpeech` after the existing Module 3 exports

**Approach:**
1. Add `three` to `package.json` dependencies; run `npm install`.
2. Add `synthesiseSpeech(text)` to `api.js`:
   - `POST ${M3}/tts` with `Content-Type: application/json` and body `{ text }`.
   - If `r.ok`, return `r.blob()`.
   - If not ok, throw using the existing `readError` helper so callers receive a consistent error string.
   - No `withTimeout` wrapper — TTS latency is handled by the caller's own flow; a failed network call throws immediately.

**Patterns to follow:** Existing `M3` constant and `post`/`get` helpers in `platform/frontend/src/api.js:108-127`.

**Test scenarios:**
- `synthesiseSpeech("hello")` with a running Module 3 TTS endpoint → resolves to a `Blob` with `type === "audio/wav"`.
- `synthesiseSpeech("hello")` when Module 3 `/tts` returns 500 → rejects with a string error message (not an unhandled rejection).
- `import { synthesiseSpeech } from './api'` → no Vite/ESM import error; `three` resolves from `node_modules`.

**Verification:** `npm run dev` starts cleanly; browser console shows no "Cannot find module 'three'" errors.

---

### U3. Three.js Avatar Canvas

**Goal:** Render the ReadyPlayerMe GLB avatar in `InterviewPage.jsx` using raw Three.js, replacing the `Bot` icon area.

**Requirements:** R5; KTD3.

**Dependencies:** U2 (`three` must be installed).

**Files:**
- `platform/frontend/public/models/avatar.glb` — GLB asset (placed before testing; not generated by this unit)
- `platform/frontend/src/pages/InterviewPage.jsx` — add canvas mount, GLB load, and scene setup

**Approach:**
1. Add a `canvasRef`, `rendererRef`, `morphMeshRef`, `mouthIndexRef` (initialised to -1), and `analyserRef` as React refs.
2. In a `useEffect` with an empty dependency array:
   a. Create `WebGLRenderer` by passing `{canvas: canvasRef.current, antialias: true}` to the constructor — this binds the renderer directly to the existing React canvas element so `renderer.domElement` and `canvasRef.current` are the same node. Do not append `renderer.domElement` to anything. Create `Scene`, `PerspectiveCamera`, `AmbientLight`, `DirectionalLight`.
   b. Load `GLTFLoader` from `three/examples/jsm/loaders/GLTFLoader`; fetch `/models/avatar.glb`.
   c. On load, traverse the scene: find the first `SkinnedMesh` whose `morphTargetDictionary` contains `viseme_O`; store it in `morphMeshRef`. Resolve `mouthIndexRef.current = mesh.morphTargetDictionary?.viseme_O ?? -1`.
   d. Start a `requestAnimationFrame` render loop.
3. On cleanup, cancel the animation frame and call `renderer.dispose()`.
4. Replace the `Bot` icon JSX with `<canvas ref={canvasRef} />` styled to match the existing chat-bubble slot width/height using Tailwind utility classes.

**Patterns to follow:** `BehaviorCamera` component in `InterviewPage.jsx` for `useEffect` / `requestAnimationFrame` / cleanup shape.

**Test scenarios:**
- GLB present at `public/models/avatar.glb` → Three.js canvas renders a visible 3D figure in the interview page on first question load.
- GLB absent (404) → no unhandled Three.js error; `morphMeshRef.current` stays `null`; interview page remains usable.
- Component unmounts (user navigates away from interview) → renderer disposed without "WebGL context lost" or React `setState on unmounted component` errors in console.
- `morphMeshRef.current` is non-null and its `morphTargetDictionary` contains `viseme_O` → `mouthIndexRef.current` is a non-negative integer resolved and stored for U4.

**Verification:** Navigate to the interview page in the running dev server; a 3D figure is visible in the avatar slot; browser console is free of Three.js or GLTFLoader errors.

---

### U4. Audio Playback, Lip-Sync, and `speak()` Replacement

**Goal:** Replace `window.speechSynthesis` with Kokoro audio + morph-target lip-sync; add graceful degradation for TTS failure and missing morph targets.

**Requirements:** R6, R7, R8; AE1, AE2, AE3; KTD4.

**Dependencies:** U2 (`synthesiseSpeech` available), U3 (`morphMeshRef`, `mouthIndexRef`, and `analyserRef` set up).

**Files:**
- `platform/frontend/src/pages/InterviewPage.jsx` — replace `speak()`, remove all `window.speechSynthesis` call sites

**Approach:**
1. Replace the existing `speak(text)` function with an async version:
   a. Calls `synthesiseSpeech(text)` from `api.js`.
   b. On success: creates (or resumes) an `AudioContext` stored in `audioCtxRef` (KTD4 — created here, inside the user-gesture-initiated interview flow). Decodes the Blob to `ArrayBuffer` → `AudioContext.decodeAudioData`. Connects: `source → AnalyserNode → AudioContext.destination`. Sets `analyserRef.current = analyser`. Store the source node in `audioSourceRef.current`. Calls `source.start()`.
   c. On each animation frame while playing: calls `analyser.getByteFrequencyData(dataArray)`, computes `mean = sum/dataArray.length`, sets `morphMesh.morphTargetInfluences[mouthIndexRef.current] = mean / 255`. Cancel this loop in `source.onended`, reset morph target to 0.
   d. On `synthesiseSpeech` rejection (AE2): logs the error; leaves the question text displayed; does not invoke `window.speechSynthesis`.
2. If `morphMeshRef.current` is `null` or `mouthIndexRef.current` is `-1` (AE3): skip morph-target writes; audio still plays.
3. Remove every `window.speechSynthesis` call site from `InterviewPage.jsx`.
3a. Add cleanup for in-flight audio: in the U3 `useEffect` cleanup function, add `audioSourceRef.current?.stop()` and `audioCtxRef.current?.close()`. In `handleFinishEarly`, add `audioSourceRef.current?.stop()` at the same location where `window.speechSynthesis?.cancel()` previously appeared, to stop in-flight audio on early interview finish. Add `audioSourceRef` to the refs list in step 1.

**Patterns to follow:** Existing `requestAnimationFrame` cancel pattern in `BehaviorCamera`; `useRef` patterns already used for `audioRef`, `timerRef` in `InterviewPage.jsx`.

**Test scenarios:**
- Covers AE1: TTS available + GLB loaded with `viseme_O` → question audio plays; morph target weight rises above 0 during playback; `window.speechSynthesis.speak` is never called; morph target resets to 0 on `ended`.
- Covers AE2: `synthesiseSpeech` rejects (Module 3 down) → question text displayed; interview flow continues to allow answer submission; no unhandled rejection.
- Covers AE3: GLB lacks `viseme_O` (`morphMeshRef.current` is null) → audio plays; no TypeError; avatar stays static.
- `source.onended` fires → `requestAnimationFrame` callback is cancelled; morph target is 0.
- `AudioContext` is not created until `speak()` is first called (no autoplay-policy console warning on page load).
- Grep `window.speechSynthesis` across `platform/frontend/src/` → zero matches after this unit lands.
- User clicks Finish Early while audio is playing → audio stops immediately via `audioSourceRef.current?.stop()`; no "setState on unmounted component" warning in console.
- Component unmounts while audio is playing → `audioSourceRef.current?.stop()` and `audioCtxRef.current?.close()` called in cleanup; no audio bleeds into the next page.

**Verification:** Complete interview flow — start interview, receive first question (audio plays, avatar mouth moves), submit an answer, receive next question — works without regression. Emotion feed, scoring, and results page remain functional. `window.speechSynthesis` does not appear in `InterviewPage.jsx`.

---

## Verification Contract

| What | How |
|---|---|
| Module 3 TTS endpoint | `curl -X POST http://localhost:8003/tts -H "Content-Type: application/json" -d '{"text":"Hello world"}' --output /tmp/out.wav && file /tmp/out.wav` → confirms RIFF/WAV |
| Module 3 health unaffected | `curl http://localhost:8003/health` → `{"status":"ok","module":"module3"}` |
| Frontend builds | `npm run build` in `platform/frontend/` with no TypeScript/Vite errors |
| `window.speechSynthesis` removed | `grep -r "speechSynthesis" platform/frontend/src/` → zero matches |
| Avatar visible in browser | Navigate to interview page; 3D figure renders in avatar slot; no console errors |
| Lip-sync observable | Trigger a question; avatar mouth animates during audio playback |
| Full interview regression | Complete a mock interview start-to-results; all existing module behaviours unchanged |

---

## Definition of Done

**Global:**
- `POST /tts` returns a playable WAV for any non-empty text input.
- Three.js avatar renders in `InterviewPage.jsx` with no console errors.
- `window.speechSynthesis` is absent from the codebase.
- All existing interview module behaviours (answer submission, emotion feed, scoring, timer, results) are verified unchanged.
- No dead-end or experimental code left in the diff; all abandoned approaches removed.

**Per unit:**
- U1: `tts.py` registered in `main.py`; warm-pipeline call returns in under 3 s; server starts cleanly.
- U2: `synthesiseSpeech` exported from `api.js`; `three` resolves in `node_modules`.
- U3: Avatar GLB loads and renders; renderer disposes on unmount without errors; `morphMeshRef` non-null when GLB contains `viseme_O`.
- U4: Morph target animates during audio playback; graceful degradation verified for TTS failure (AE2) and missing morph target (AE3); `speak()` never calls `window.speechSynthesis`.
