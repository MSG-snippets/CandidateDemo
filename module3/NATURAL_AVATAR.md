# Natural interview presenter

Module 3 can turn the configured presenter portrait and each question into a CPU-rendered video. It uses SadTalker V0.0.2 (256) for facial motion and Kokoro ONNX v1.0, stock male `am_michael`, at 0.95 speed for speech. The voice is synthetic and does not imitate the photographed person's voice. Neural frames are generated at 12.5 FPS and interpolated to 25 FPS, displayed at 512×512. No GPU or external inference service is used.

## Interview behavior

1. Start the interview. The welcome is read aloud immediately.
2. Each question appears in the chat while the presenter video prepares. New clips can take minutes: the measured five-second preview took about five minutes on this machine.
3. When ready, a single video plays both the face and synchronized audio. The portrait remains visible while waiting.
4. Select **Hear question now** to read the question aloud immediately using the existing photo/3D animation. Video preparation can finish in the background for future reuse; it will not interrupt that question later.
5. Answering, finishing early, or leaving the page stops the old playback and polling. Video preparation does not block answers or extend the existing interview timer.
6. Identical text, portrait bytes, and render settings reuse the completed MP4 across backend restarts. For a smooth demo, prepare the exact question text using the API before the interview. Personalized welcomes and closing messages use audio directly.

If the neural runtime is disabled, absent, busy, or fails, the existing audio presentation remains available. There is no real-time neural generation claim.

## Local setup

The machine used for the preview already has the runtime and model files. The settings below default to those existing locations; restarting Module 3 loads the integration. Run the API from `module3/backend` as before. Keep one Uvicorn worker: the render queue and deduplication are process-local. Only completed MP4s are durable.

| Environment variable | Default relative to repository root |
|---|---|
| `NATURAL_AVATAR_ENABLED` | `true` |
| `NATURAL_AVATAR_PHOTO` | `module3/backend/presenter.jpg` |
| `NATURAL_AVATAR_CACHE` | `output/avatar-cache` |
| `NATURAL_AVATAR_PYTHON` | `tmp/liteavatar-cpu/.venv/Scripts/python.exe` |
| `NATURAL_AVATAR_SOURCE` | `tmp/sadtalker-cpu/upstream` |
| `NATURAL_AVATAR_FFMPEG` | `tmp/sadtalker-cpu/bin/ffmpeg.exe` |

Use absolute paths when overriding these settings. Main-process Kokoro assets remain `kokoro-v1_0.onnx` and `voices-v1_0.bin` in the backend directory. Existing presenter files and model binaries are not part of this change's commit.

For another machine, create a Python 3.11 environment dedicated to rendering. Install CPU `torch==2.1.1`, `torchvision==0.16.1`, and `torchaudio==2.1.1` from the PyTorch CPU wheel index, then install `backend/avatar_runtime/requirements.txt`. Clone [SadTalker](https://github.com/OpenTalker/SadTalker) at `cd4c0465ae0b54a6f85af57f5c65fec9fe23e7f8` and run `python backend/avatar_runtime/prepare_source.py <checkout>` from `module3`. This makes the unused enhancer import optional and adapts alignment scalars to NumPy 1.26. It does not change facial animation. Provide FFmpeg and these official release files:

| Destination within checkout | Official release |
|---|---|
| `checkpoints/SadTalker_V0.0.2_256.safetensors` | [SadTalker v0.0.2-rc](https://github.com/OpenTalker/SadTalker/releases/tag/v0.0.2-rc) |
| `checkpoints/mapping_00229-model.pth.tar` | Same SadTalker release |
| `gfpgan/weights/alignment_WFLW_4HG.pth` | [facexlib v0.1.0](https://github.com/xinntao/facexlib/releases/tag/v0.1.0) |
| `gfpgan/weights/detection_Resnet50_Final.pth` | Same facexlib release |

Set the runtime paths above to your installation. Models are loaded in an isolated subprocess per clip, four CPU threads, one render at a time, with up to four active/queued requests. A render exceeding one hour is marked failed. Enhancers are disabled. The source photo limits detail and learned expressions can contain artifacts.

## API and demo preparation

- `GET /presenter/capabilities`: availability and exact models.
- `POST /presenter/clips` with `{"text":"Your exact interview question"}`: returns an ID and `queued`, `rendering`, or `ready`.
- `GET /presenter/clips/{id}`: poll; `failed` means use audio. A backend restart drops queued/running jobs; submit the text again.
- `GET /presenter/clips/{id}/video`: complete MP4 only; returns 404 until ready.

For example in PowerShell:

```powershell
$clip = Invoke-RestMethod http://localhost:8003/presenter/clips -Method Post -ContentType 'application/json' -Body '{"text":"Explain the difference between a Python list and a tuple."}'
Invoke-RestMethod "http://localhost:8003/presenter/clips/$($clip.id)"
```

Prepare each exact demo question this way, wait until all are ready, and start the interview. The API does not select or modify interview questions or candidate records. Cache files contain the question audio and portrait, so retain them according to your local data policy; the service does not automatically prune them. Stop the backend before manually removing old cache directories.

## Verification

From `module3/backend`: `.venv/Scripts/python.exe -m unittest discover -s tests`.
From `platform/frontend`: `npm run build`.

Focused tests cover duplicate requests, restart cache reuse, portrait changes, partial-render failure, disabled runtime, and invalid IDs. Real CPU rendering and browser playback are checked separately because mocked model output cannot prove animation quality or synchronization.

### Implementation verification, 8 December 2026

- All seven Module 3 tests passed, including the existing question-selection tests and the new presenter HTTP/caching tests. The new suite first failed because the service did not yet exist, before implementation began.
- The frontend production build passed. This project has no configured lint script; `git diff --check` passed. Existing build warnings concern browser support data and large bundles.
- Chrome checks passed for preparation, immediate voice fallback, cancelling stale playback on finish, and cached video playback. Desktop and 390-pixel mobile layouts were inspected; the mobile document width matches the viewport.
- A new `Hello. Welcome to your interview.` clip was generated through the API, using the supplied photo, Kokoro speech, and the real CPU worker. The 2.90-second MP4 contains 512×512 H.264 video at 25 FPS and AAC audio, and decodes successfully. Neural frame rendering took about four minutes under concurrent local load.
- Restarting the backend preserved this clip. The actual interview page played it from `http://localhost:8007` with advancing playback time and no video error. The browser test supplied interview metadata without creating candidate records; the presenter requests and media used the live backend.
- The existing unrelated working files and model binaries were excluded from this implementation commit. No candidate question selection or interview records were edited by the test flow.
