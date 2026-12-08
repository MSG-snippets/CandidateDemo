import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from app.services.natural_avatar import AvatarClips


class NaturalAvatarTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.photo = root / 'portrait.jpg'
        self.photo.write_bytes(b'portrait-one')
        self.settings = SimpleNamespace(
            natural_avatar_enabled=True, natural_avatar_photo=self.photo,
            natural_avatar_cache=root / 'cache', natural_avatar_python=Path(__file__),
            natural_avatar_source=root, natural_avatar_ffmpeg=Path(__file__),
        )
        for name in AvatarClips.MODEL_FILES:
            file = root / name
            file.parent.mkdir(parents=True, exist_ok=True)
            file.touch()
        self.clips = AvatarClips(self.settings)
        self.addCleanup(self.clips.close)

    def wait(self, job_id):
        for _ in range(100):
            job = self.clips.status(job_id)
            if job['status'] in ('ready', 'failed'):
                return job
            time.sleep(.01)
        self.fail('background job did not complete')

    def test_duplicate_requests_share_one_job_and_cache_survives_restart(self):
        started, release = threading.Event(), threading.Event()
        def render(text, target):
            started.set()
            release.wait(2)
            target.write_bytes(b'completed-video')
        with patch.object(self.clips, '_render', side_effect=render) as renderer:
            first = self.clips.submit('Explain a tuple.')
            self.assertTrue(started.wait(1))
            second = self.clips.submit('Explain a tuple.')
            self.assertEqual(first['id'], second['id'])
            with self.assertRaises(FileNotFoundError):
                self.clips.video(first['id'])
            release.set()
            self.assertEqual('ready', self.wait(first['id'])['status'])
            self.assertEqual(b'completed-video', self.clips.video(first['id']).read_bytes())
            renderer.assert_called_once()
        restarted = AvatarClips(self.settings)
        self.addCleanup(restarted.close)
        self.assertEqual('ready', restarted.submit('Explain a tuple.')['status'])

    def test_new_portrait_invalidates_cache(self):
        with patch.object(self.clips, '_render', side_effect=lambda text, path: path.write_bytes(b'video')):
            first = self.clips.submit('Hello.')
            self.wait(first['id'])
            self.photo.write_bytes(b'portrait-two')
            second = self.clips.submit('Hello.')
            self.assertNotEqual(first['id'], second['id'])
            self.wait(second['id'])

    def test_failed_render_does_not_publish_partial_video(self):
        def broken(text, target):
            target.write_bytes(b'partial')
            raise RuntimeError('render failed')
        with patch.object(self.clips, '_render', side_effect=broken):
            job = self.clips.submit('Hello.')
            self.assertEqual('failed', self.wait(job['id'])['status'])
            with self.assertRaises(FileNotFoundError):
                self.clips.video(job['id'])

    def test_disabled_or_missing_runtime_and_invalid_ids(self):
        self.settings.natural_avatar_enabled = False
        self.assertFalse(self.clips.capabilities()['available'])
        with self.assertRaises(RuntimeError):
            self.clips.submit('Hello.')
        with self.assertRaises(KeyError):
            self.clips.status('../portrait.jpg')
        with self.assertRaises(FileNotFoundError):
            self.clips.video('../portrait.jpg')

    def test_http_contract_validates_requests_and_serves_only_completed_clips(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from app.routers.natural_avatar import get_avatar_clips, router
        app = FastAPI()
        app.include_router(router)
        # Router uses the cached process service directly, so substitute that service boundary.
        with patch('app.routers.natural_avatar.get_avatar_clips', return_value=self.clips):
            with TestClient(app) as client:
                self.assertEqual(422, client.post('/presenter/clips', json={'text': ' '}).status_code)
                self.assertEqual(404, client.get('/presenter/clips/' + 'a' * 64).status_code)
                self.assertEqual(404, client.get('/presenter/clips/' + 'a' * 64 + '/video').status_code)
                with patch.object(self.clips, '_render', side_effect=lambda text, path: path.write_bytes(b'video')):
                    job = client.post('/presenter/clips', json={'text': 'Hello.'}).json()
                    self.wait(job['id'])
                ready = client.get(f"/presenter/clips/{job['id']}").json()
                response = client.get(ready['video_url'])
                self.assertEqual(200, response.status_code)
                self.assertEqual('video/mp4', response.headers['content-type'])
                self.assertEqual(b'video', response.content)
                self.settings.natural_avatar_enabled = False
                self.assertEqual(503, client.post('/presenter/clips', json={'text': 'Hello.'}).status_code)


if __name__ == '__main__':
    unittest.main()
