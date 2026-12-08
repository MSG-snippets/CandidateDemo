"""Serialized CPU renders with content-addressed, persistent MP4 caching."""
from __future__ import annotations

import hashlib
import logging
import os
import re
import subprocess
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

logger = logging.getLogger(__name__)


class AvatarClips:
    MODEL_FILES = (
        'checkpoints/SadTalker_V0.0.2_256.safetensors',
        'checkpoints/mapping_00229-model.pth.tar',
        'gfpgan/weights/alignment_WFLW_4HG.pth',
        'gfpgan/weights/detection_Resnet50_Final.pth',
    )
    RECIPE = b'sadtalker-v002-256-kokoro-am_michael-speed095-pose035-exp09-fps125-v1'

    def __init__(self, settings):
        self.settings = settings
        self.cache = Path(settings.natural_avatar_cache)
        self._jobs = {}
        self._lock = threading.Lock()
        self._pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix='neural-avatar')

    def capabilities(self):
        s = self.settings
        paths = [s.natural_avatar_photo, s.natural_avatar_python, s.natural_avatar_ffmpeg]
        paths += [Path(s.natural_avatar_source) / name for name in self.MODEL_FILES]
        available = s.natural_avatar_enabled and all(Path(p).is_file() for p in paths)
        return {'available': available, 'model': 'SadTalker V0.0.2 256',
                'voice_model': 'Kokoro ONNX v1.0', 'voice': 'am_michael',
                'device': 'cpu', 'realtime': False,
                'message': 'New videos can take several minutes. Repeated questions use saved clips.'
                if available else 'Natural video is unavailable. Questions can still be read aloud.'}

    @staticmethod
    def _valid(job_id):
        return bool(re.fullmatch(r'[a-f0-9]{64}', job_id))

    def _state(self, job_id, status):
        return {'id': job_id, 'status': status,
                'video_url': f'/presenter/clips/{job_id}/video' if status == 'ready' else None}

    def submit(self, text):
        if not self.capabilities()['available']:
            raise RuntimeError('Natural presenter runtime is unavailable')
        photo = Path(self.settings.natural_avatar_photo).read_bytes()
        job_id = hashlib.sha256(self.RECIPE + photo + text.encode('utf-8')).hexdigest()
        with self._lock:
            if (self.cache / f'{job_id}.mp4').is_file():
                return self._state(job_id, 'ready')
            if self._jobs.get(job_id) in ('queued', 'rendering'):
                return self._state(job_id, self._jobs[job_id])
            # The measured CPU renderer uses substantial RAM; serialize and bound its queue.
            if sum(s in ('queued', 'rendering') for s in self._jobs.values()) >= 4:
                raise OverflowError('The presenter is busy. You can hear the question now.')
            self.cache.mkdir(parents=True, exist_ok=True)
            self._jobs[job_id] = 'queued'
            self._pool.submit(self._run, job_id, text, photo)
            return self._state(job_id, 'queued')

    def status(self, job_id):
        if not self._valid(job_id):
            raise KeyError(job_id)
        with self._lock:
            if (self.cache / f'{job_id}.mp4').is_file():
                return self._state(job_id, 'ready')
            if job_id not in self._jobs:
                raise KeyError(job_id)
            return self._state(job_id, self._jobs[job_id])

    def video(self, job_id):
        path = self.cache / f'{job_id}.mp4'
        if not self._valid(job_id) or not path.is_file():
            raise FileNotFoundError(job_id)
        return path

    def _run(self, job_id, text, photo):
        work = self.cache / job_id
        target = work / 'clip.mp4'
        try:
            work.mkdir(exist_ok=True)
            # Freeze the portrait associated with this key, even if the configured image changes.
            (work / 'portrait.jpg').write_bytes(photo)
            with self._lock:
                self._jobs[job_id] = 'rendering'
            self._render(text, target)
            if not target.is_file() or target.stat().st_size == 0:
                raise RuntimeError('Renderer did not produce a video')
            os.replace(target, self.cache / f'{job_id}.mp4')
            with self._lock:
                self._jobs[job_id] = 'ready'
        except Exception:
            logger.exception('Natural presenter render failed: %s', job_id)
            target.unlink(missing_ok=True)
            with self._lock:
                self._jobs[job_id] = 'failed'

    def _render(self, text, target):
        import numpy as np
        import soundfile as sf
        from app.routers.tts import _get_kokoro_pipeline

        samples, sample_rate = _get_kokoro_pipeline().create(
            text, voice='am_michael', speed=.95, lang='en-us')
        samples = np.concatenate([np.zeros(round(.16 * sample_rate)), samples,
                                  np.zeros(round(.16 * sample_rate))])
        audio = target.parent / 'question.wav'
        sf.write(audio, samples, sample_rate)
        script = Path(__file__).resolve().parents[2] / 'avatar_runtime/render.py'
        command = [str(self.settings.natural_avatar_python), str(script),
                   '--source', str(self.settings.natural_avatar_source),
                   '--ffmpeg', str(self.settings.natural_avatar_ffmpeg),
                   '--photo', str(target.parent / 'portrait.jpg'),
                   '--audio', str(audio), '--output', str(target)]
        with (target.parent / 'render.log').open('w', encoding='utf-8') as log:
            subprocess.run(command, stdout=log, stderr=subprocess.STDOUT,
                           timeout=3600, check=True, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))

    def close(self):
        self._pool.shutdown(wait=True, cancel_futures=True)
