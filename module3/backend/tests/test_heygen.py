import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi import HTTPException


class TestHeyGenServiceCreateSession(unittest.IsolatedAsyncioTestCase):
    async def test_create_session_happy_path(self):
        from app.services.heygen_service import HeyGenService, _sessions

        mock_response = MagicMock()
        mock_response.is_success = True
        mock_response.json.return_value = {
            "data": {
                "session_id": "hg-sess-123",
                "sdp": "v=0\r\n...",
                "ice_servers": [{"urls": "stun:stun.l.google.com:19302"}],
            }
        }

        with patch("app.services.heygen_service.httpx.AsyncClient") as MockClient:
            MockClient.return_value.__aenter__ = AsyncMock(return_value=MockClient.return_value)
            MockClient.return_value.__aexit__ = AsyncMock(return_value=False)
            MockClient.return_value.post = AsyncMock(return_value=mock_response)

            svc = HeyGenService("test-api-key")
            _sessions.clear()
            result = await svc.create_session("interview-abc")

        self.assertEqual(result["session_id"], "hg-sess-123")
        self.assertEqual(result["sdp_offer"], "v=0\r\n...")
        self.assertEqual(len(result["ice_servers"]), 1)
        self.assertEqual(_sessions.get("interview-abc"), "hg-sess-123")

    async def test_create_session_no_api_key_raises_503(self):
        from app.services.heygen_service import HeyGenService

        svc = HeyGenService("")
        with self.assertRaises(HTTPException) as ctx:
            await svc.create_session("interview-abc")
        self.assertEqual(ctx.exception.status_code, 503)

    async def test_create_session_heygen_error_raises_502(self):
        from app.services.heygen_service import HeyGenService

        mock_response = MagicMock()
        mock_response.is_success = False
        mock_response.status_code = 500

        with patch("app.services.heygen_service.httpx.AsyncClient") as MockClient:
            MockClient.return_value.__aenter__ = AsyncMock(return_value=MockClient.return_value)
            MockClient.return_value.__aexit__ = AsyncMock(return_value=False)
            MockClient.return_value.post = AsyncMock(return_value=mock_response)

            svc = HeyGenService("test-api-key")
            with self.assertRaises(HTTPException) as ctx:
                await svc.create_session("interview-abc")
        self.assertEqual(ctx.exception.status_code, 502)


class TestHeyGenServiceSpeak(unittest.IsolatedAsyncioTestCase):
    async def test_speak_forwards_text_to_heygen(self):
        from app.services.heygen_service import HeyGenService, _sessions

        _sessions.clear()
        _sessions["interview-abc"] = "hg-sess-123"

        mock_response = MagicMock()
        mock_response.is_success = True

        with patch("app.services.heygen_service.httpx.AsyncClient") as MockClient:
            MockClient.return_value.__aenter__ = AsyncMock(return_value=MockClient.return_value)
            MockClient.return_value.__aexit__ = AsyncMock(return_value=False)
            MockClient.return_value.post = AsyncMock(return_value=mock_response)

            svc = HeyGenService("test-api-key")
            await svc.speak("interview-abc", "Tell me about yourself.")

        call_kwargs = MockClient.return_value.post.call_args
        sent_body = call_kwargs.kwargs.get("json") or call_kwargs.args[1] if len(call_kwargs.args) > 1 else call_kwargs.kwargs["json"]
        self.assertEqual(sent_body["text"], "Tell me about yourself.")
        self.assertEqual(sent_body["session_id"], "hg-sess-123")

    async def test_speak_no_active_session_raises_404(self):
        from app.services.heygen_service import HeyGenService, _sessions

        _sessions.clear()
        svc = HeyGenService("test-api-key")
        with self.assertRaises(HTTPException) as ctx:
            await svc.speak("interview-missing", "Hello")
        self.assertEqual(ctx.exception.status_code, 404)


class TestHeyGenServiceStopSession(unittest.IsolatedAsyncioTestCase):
    async def test_stop_session_clears_mapping(self):
        from app.services.heygen_service import HeyGenService, _sessions

        _sessions.clear()
        _sessions["interview-abc"] = "hg-sess-123"

        mock_response = MagicMock()
        mock_response.is_success = True

        with patch("app.services.heygen_service.httpx.AsyncClient") as MockClient:
            MockClient.return_value.__aenter__ = AsyncMock(return_value=MockClient.return_value)
            MockClient.return_value.__aexit__ = AsyncMock(return_value=False)
            MockClient.return_value.delete = AsyncMock(return_value=mock_response)

            svc = HeyGenService("test-api-key")
            await svc.stop_session("interview-abc")

        self.assertNotIn("interview-abc", _sessions)

    async def test_stop_session_404_from_heygen_is_ok(self):
        from app.services.heygen_service import HeyGenService, _sessions

        _sessions.clear()
        _sessions["interview-abc"] = "hg-sess-123"

        mock_response = MagicMock()
        mock_response.is_success = False
        mock_response.status_code = 404

        with patch("app.services.heygen_service.httpx.AsyncClient") as MockClient:
            MockClient.return_value.__aenter__ = AsyncMock(return_value=MockClient.return_value)
            MockClient.return_value.__aexit__ = AsyncMock(return_value=False)
            MockClient.return_value.delete = AsyncMock(return_value=mock_response)

            svc = HeyGenService("test-api-key")
            # Should not raise
            await svc.stop_session("interview-abc")

    async def test_stop_session_no_active_session_is_noop(self):
        from app.services.heygen_service import HeyGenService, _sessions

        _sessions.clear()
        svc = HeyGenService("test-api-key")
        # Should not raise or make any HTTP call
        with patch("app.services.heygen_service.httpx.AsyncClient") as MockClient:
            await svc.stop_session("interview-missing")
            MockClient.assert_not_called()


if __name__ == "__main__":
    unittest.main()
