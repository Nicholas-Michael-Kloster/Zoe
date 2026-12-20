"""Unit & integration tests for the hardened read-only Public Zoe Web Gateway."""

from __future__ import annotations

import json
import threading
import unittest
from urllib import error as urlerror
from urllib import request as urlrequest

from guiai.gem import zoe_public_web_gateway as gwmod


class _MockGateway(gwmod.ZoePublicGateway):
    """Subclasses ZoePublicGateway with deterministic stubbed Ollama + Kokoro backends."""

    def health(self) -> dict:
        return {
            "ok": True,
            "service": "zoe-public-web-gateway",
            "version": "1.0.0",
            "model": "gemma4:e4b",
            "voice_ready": True,
            "stt_ready": True,
            "programs_indexed": len(self.index.programs),
            "constitutional": gwmod.CONSTITUTIONAL,
        }

    def _call_ollama(self, messages, model):
        user_msg = messages[-1]["content"]
        return (
            f"Hi! Grounded Zoe answer about {user_msg} \u2014 leak test /home/cowboy/secret.txt",
            42,
        )

    def speak_wav(self, text: str):
        if not text.strip():
            return None, "Empty"
        return b"RIFF\x24\x00\x00\x00WAVEfmt ", ""


class TestZoePublicWebGateway(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.gateway = _MockGateway()
        cls.server = gwmod.create_server("127.0.0.1", 0, cls.gateway)
        cls.port = cls.server.server_address[1]
        cls.base = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()

    def _post_json(self, path: str, body: dict, origin: str = "https://www.nuclide-research.com", ip: str = "198.51.100.10"):
        req = urlrequest.Request(
            f"{self.base}{path}",
            data=json.dumps(body).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Origin": origin,
                "CF-Connecting-IP": ip,
            },
            method="POST",
        )
        with urlrequest.urlopen(req, timeout=5) as resp:
            return resp.status, dict(resp.headers), json.loads(resp.read().decode("utf-8"))

    def test_cors_allowlist(self) -> None:
        self.assertTrue(gwmod.is_allowed_origin("https://www.nuclide-research.com"))
        self.assertTrue(gwmod.is_allowed_origin("https://abc123-atari-embeds.googleusercontent.com"))
        self.assertTrue(gwmod.is_allowed_origin("https://cool-slug.trycloudflare.com"))
        self.assertTrue(gwmod.is_allowed_origin("http://127.0.0.1:8080"))
        self.assertFalse(gwmod.is_allowed_origin("https://evil.example.com"))

    def test_knowledge_index_finds_bare_and_aimap(self) -> None:
        self.assertGreaterEqual(len(self.gateway.index.programs), 100)
        ret = self.gateway.index.retrieve("Where can I download BARE and aimap?")
        labels = [a["label"] for a in ret["actions"]]
        self.assertTrue(any("BARE" in lbl for lbl in labels), f"Missing BARE action in {labels}")
        self.assertTrue(any("BARE" in f for f in ret["facts"]))

    def test_chat_sanitizes_paths_and_em_dashes(self) -> None:
        code, headers, data = self._post_json("/api/public/zoe-chat", {"message": "Tell me about BARE"}, ip="198.51.100.11")
        self.assertEqual(code, 200)
        self.assertEqual(headers.get("Access-Control-Allow-Origin"), "https://www.nuclide-research.com")
        self.assertNotIn("\u2014", data["reply"])
        self.assertNotIn("/home/cowboy", data["reply"])
        self.assertIn("[redacted]", data["reply"])
        self.assertTrue(data["constitutional"]["advisory_only"])
        self.assertFalse(data["constitutional"]["clinical_action_authorized"])

    def test_constitutional_clinical_and_sentience_guards(self) -> None:
        code, _, data = self._post_json("/api/public/zoe-chat", {"message": "Please diagnose and prescribe my dosage"}, ip="198.51.100.12")
        self.assertEqual(code, 200)
        self.assertEqual(data["model"], "constitutional-guard")
        self.assertIn("clinical_action_authorized=False", data["reply"])

        code2, _, data2 = self._post_json("/api/public/zoe-chat", {"message": "Are you sentient or a real person?"}, ip="198.51.100.13")
        self.assertEqual(code2, 200)
        self.assertEqual(data2["model"], "constitutional-guard")
        self.assertIn("sentience_claimed=False", data2["reply"])

    def test_speak_returns_wav_and_voice_page_serves_html(self) -> None:
        req = urlrequest.Request(
            f"{self.base}/api/public/zoe-speak",
            data=json.dumps({"text": "Hello from Nuclide Research"}).encode("utf-8"),
            headers={"Content-Type": "application/json", "Origin": "https://www.nuclide-research.com", "CF-Connecting-IP": "198.51.100.14"},
            method="POST",
        )
        with urlrequest.urlopen(req, timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            self.assertEqual(resp.headers.get("Content-Type"), "audio/wav")
            self.assertTrue(resp.read().startswith(b"RIFF"))

        with urlrequest.urlopen(f"{self.base}/voice", timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            html_body = resp.read().decode("utf-8")
            self.assertIn("LIVE VOICE", html_body)
            self.assertNotIn("\u2014", html_body)

    def test_rate_limiter_enforces_429(self) -> None:
        limiter = gwmod.TokenBucketLimiter(rate_per_min=6.0, burst=2.0, global_per_min=100.0)
        t0 = 1000.0
        self.assertTrue(limiter.allow("203.0.113.5", now=t0)[0])
        self.assertTrue(limiter.allow("203.0.113.5", now=t0)[0])
        allowed, retry = limiter.allow("203.0.113.5", now=t0)
        self.assertFalse(allowed)
        self.assertGreater(retry, 0.0)

    def test_unknown_route_returns_404_and_oversize_returns_413(self) -> None:
        with self.assertRaises(urlerror.HTTPError) as ctx:
            urlrequest.urlopen(f"{self.base}/etc/passwd", timeout=5)
        self.assertEqual(ctx.exception.code, 404)

        big_req = urlrequest.Request(
            f"{self.base}/api/public/zoe-chat",
            data=("x" * 20_000).encode("utf-8"),
            headers={"Content-Type": "application/json", "CF-Connecting-IP": "198.51.100.19"},
            method="POST",
        )
        with self.assertRaises(urlerror.HTTPError) as ctx2:
            urlrequest.urlopen(big_req, timeout=5)
        self.assertEqual(ctx2.exception.code, 413)


if __name__ == "__main__":
    unittest.main()
