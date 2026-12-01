                                                                                      

                                                                      
                                           
   

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import create_app
from app.modules import zai_tools

OFFLINE_GATEWAY = "http://127.0.0.1:59999"                                    


class FakeResponse:
    def __init__(self, status_code: int, payload: dict):
        self.status_code = status_code
        self._payload = payload
        self.text = str(payload)

    def json(self) -> dict:
        return self._payload

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


class AiToolsTestBase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        os.environ["PIANO_DB_PATH"] = str(Path(self._tmp.name) / "ai_tools.db")
        os.environ["ZAI_GATEWAY_URL"] = OFFLINE_GATEWAY
        os.environ["ZAI_GATEWAY_TOKEN"] = ""
        self.app = create_app()
        client_cm = TestClient(self.app, raise_server_exceptions=False)
        self.client = client_cm.__enter__()
        learner = self.client.post("/api/v1/learners", json={"display_name": "AI Tools Pianist"}).json()
        self.learner_id = learner["id"]

    def tearDown(self) -> None:
        self.client.__exit__(None, None, None)
        for key in ("PIANO_DB_PATH", "ZAI_GATEWAY_URL", "ZAI_GATEWAY_TOKEN"):
            os.environ.pop(key, None)
        self._tmp.cleanup()


class TestToolCatalog(AiToolsTestBase):
    def test_catalog_lists_full_zai_skill_surface(self) -> None:
        body = self.client.get("/api/v1/ai/tools").json()
        ids = {t["id"] for t in body["tools"]}
        self.assertEqual(
            ids,
            {
                "chat", "vision", "image_generate", "image_edit", "image_search",
                "tts", "asr", "video_generate", "video_query",
                "web_search", "page_reader", "agent",
            },
        )
        self.assertFalse(body["gateway_configured"])                 

    def test_gateway_configured_flag_follows_health(self) -> None:
        with patch.object(zai_tools.httpx, "get", return_value=FakeResponse(200, {"sdk_configured": True})):
            body = self.client.get("/api/v1/ai/tools").json()
        self.assertTrue(body["gateway_configured"])


class TestGatewayUnavailable(AiToolsTestBase):
    def test_chat_returns_503_with_token_qa_hint(self) -> None:
        resp = self.client.post("/api/v1/ai/chat", json={"messages": [{"role": "user", "content": "hello"}]})
        self.assertEqual(resp.status_code, 503)
        detail = resp.json()["detail"]
        self.assertEqual(detail["error"], "zai_gateway_unavailable")
        self.assertIn("docs/zai-token-qa.md", detail["hint"])

    def test_agent_returns_503_when_gateway_missing(self) -> None:
        resp = self.client.post("/api/v1/ai/agent", json={"goal": "plan my week of practice"})
        self.assertEqual(resp.status_code, 503)


class TestMockedGateway(AiToolsTestBase):
    def _mock_post(self, path: str, data: dict) -> object:
        def fake_post(url, **kwargs):
            assert path in url, f"unexpected gateway URL: {url}"
            return FakeResponse(200, {"ok": True, "tool": "x", "data": data})
        return fake_post

    def test_chat_roundtrip_and_audit_row(self) -> None:
        mocked = self._mock_post("/v1/chat", {"text": "Slow the metronome to 60 BPM."})
        with patch.object(zai_tools.httpx, "post", side_effect=mocked):
            resp = self.client.post(
                "/api/v1/ai/chat",
                json={"messages": [{"role": "user", "content": "How fast should I practice?"}], "learner_id": self.learner_id},
            )
        body = resp.json()
        self.assertTrue(body["ok"])
        self.assertEqual(body["tool"], "chat")
        self.assertEqual(body["data"]["text"], "Slow the metronome to 60 BPM.")
        with zai_tools.db_session() as conn:
            row = conn.execute("SELECT model_route, role FROM agent_runs WHERE id = ?", (body["run_id"],)).fetchone()
        self.assertEqual(row["model_route"], "zai:chat")
        self.assertEqual(row["role"], "ai_tool")

    def test_tts_returns_base64_audio(self) -> None:
        audio_b64 = "UklGRiQAAABXQVZFZm10"                                   
        mocked = self._mock_post("/v1/audio/tts", {"audio_base64": audio_b64, "format": "wav", "bytes": 28})
        with patch.object(zai_tools.httpx, "post", side_effect=mocked):
            resp = self.client.post("/api/v1/ai/tts", json={"text": "Play C slowly.", "voice": "tongtong", "speed": 1.0})
        body = resp.json()
        self.assertTrue(body["ok"])
        self.assertEqual(body["data"]["audio_base64"], audio_b64)
        self.assertEqual(body["data"]["content_type"], "audio/wav")

    def test_search_and_reader_pass_through(self) -> None:
        with patch.object(
            zai_tools.httpx,
            "post",
            side_effect=lambda url, **kw: FakeResponse(
                200, {"ok": True, "data": {"results": [{"url": "https://x", "name": "Scale Guide", "snippet": "1-2-3..."}]}}
            ),
        ):
            resp = self.client.post("/api/v1/ai/search", json={"query": "C major fingering", "num": 3})
        body = resp.json()
        self.assertTrue(body["ok"])
        self.assertEqual(body["data"]["results"][0]["name"], "Scale Guide")

    def test_agent_run_produces_final_and_audit(self) -> None:
        agent_data = {
            "goal": "plan a 3-day practice routine",
            "final": "Day 1: scales. Day 2: chords. Day 3: sight-reading.",
            "steps": [{"step": 1, "tool": "web_search", "ok": True}],
        }
        mocked = self._mock_post("/v1/agent", agent_data)
        with patch.object(zai_tools.httpx, "post", side_effect=mocked):
            resp = self.client.post("/api/v1/ai/agent", json={"goal": "plan a 3-day practice routine", "learner_id": self.learner_id})
        body = resp.json()
        self.assertTrue(body["ok"])
        self.assertIn("Day 2", body["data"]["final"])
        with zai_tools.db_session() as conn:
            row = conn.execute("SELECT tool_calls_json FROM agent_runs WHERE id = ?", (body["run_id"],)).fetchone()
        self.assertIn("agent", row["tool_calls_json"])


class TestTutorModelRouter(AiToolsTestBase):
    def test_tutor_prefers_zai_gateway_route(self) -> None:
        with (
            patch("app.modules.agent_runtime.gateway_configured", return_value=True),
            patch("app.modules.agent_runtime.zai_chat", return_value="Z.ai says: relax your wrist."),
        ):
            resp = self.client.post(
                "/api/v1/agents/tutor",
                json={"learner_id": self.learner_id, "question": "How do I keep my wrist relaxed?"},
            )
        body = resp.json()
        self.assertEqual(body["model_route"], "zai_gateway:chat")
        self.assertEqual(body["reply"], "Z.ai says: relax your wrist.")

    def test_tutor_falls_back_offline_when_gateway_down(self) -> None:
        resp = self.client.post(
            "/api/v1/agents/tutor",
            json={"learner_id": self.learner_id, "question": "Explain the C major triad."},
        )
        body = resp.json()
        self.assertEqual(body["model_route"], "local_rules")
        self.assertIn("triad", body["reply"].lower())


if __name__ == "__main__":
    unittest.main()
