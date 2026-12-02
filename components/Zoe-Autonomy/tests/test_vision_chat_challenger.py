"""Adversarial Gate 2 challenger regression tests for POST /api/vision-chat and /api/chat."""

from __future__ import annotations

import base64
import http.client
import io
import json
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
from urllib import error as urlerror, request as urlrequest

ROOT = Path(__file__).resolve().parents[3]
for rel in ("components/Zoe-Autonomy/src", "guiai-lab"):
    p = str(ROOT / rel)
    if p not in sys.path:
        sys.path.insert(0, p)

from PIL import Image as PilImage

from guiai.gem import eliza_vision_chat as evc
from guiai.gem.eliza_view import create_server
from zoe_autonomy.zoe_eliza import LocalLLMBridge


def _make_jpeg_bytes() -> bytes:
    """Create a tiny valid JPEG test frame in memory."""
    buf = io.BytesIO()
    PilImage.new("RGB", (32, 24), (190, 75, 45)).save(buf, format="JPEG")
    return buf.getvalue()


def _http_post(
    base_url: str,
    path: str,
    payload: object | None = None,
    *,
    raw_bytes: bytes | None = None,
    extra_headers: dict[str, str] | None = None,
) -> tuple[int, dict[str, str], bytes]:
    """Send an HTTP POST request and return (status, lowercased_headers, body)."""
    data = raw_bytes if raw_bytes is not None else json.dumps(payload or {}).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if extra_headers:
        headers.update(extra_headers)
    req = urlrequest.Request(f"{base_url}{path}", data=data, method="POST", headers=headers)
    try:
        with urlrequest.urlopen(req, timeout=10.0) as resp:
            return resp.status, {k.lower(): v for k, v in resp.headers.items()}, resp.read()
    except urlerror.HTTPError as err:
        with err:
            return err.code, {k.lower(): v for k, v in err.headers.items()}, err.read()


def _parse_sse(raw_bytes: bytes) -> list[tuple[str, dict[str, object]]]:
    """Parse raw SSE response bytes into (event_name, json_payload) pairs."""
    events: list[tuple[str, dict[str, object]]] = []
    for block in raw_bytes.decode("utf-8").strip().split("\n\n"):
        if not block.strip():
            continue
        ev_name = ""
        data_raw = ""
        for line in block.splitlines():
            if line.startswith("event:"):
                ev_name = line.split(":", 1)[1].strip()
            elif line.startswith("data:"):
                data_raw = line.split(":", 1)[1].strip()
        if ev_name:
            events.append((ev_name, json.loads(data_raw)))
    return events


class VisionChatChallengerTests(unittest.TestCase):
    """Gate 2 boundary, concurrency, and constitutional SSE regression suite."""

    def _start_server(self, state_dir: Path):
        srv, engine, lock = create_server(ROOT, state_dir=state_dir, host="127.0.0.1", port=0)
        thread = threading.Thread(target=srv.serve_forever, daemon=True)
        thread.start()
        return srv, engine, lock, f"http://127.0.0.1:{srv.server_address[1]}"

    def test_vision_chat_adversarial_payload_boundaries(self):
        """Verify malformed base64, fake magic, >4 MiB body, >2.5 MiB image, SVG MIME, and prompt bounds."""
        jpeg_b64 = base64.b64encode(_make_jpeg_bytes()).decode("ascii")
        with tempfile.TemporaryDirectory() as tmp:
            srv, _eng, _lk, base = self._start_server(Path(tmp) / "state")
            try:
                bad_cases = [
                    {"prompt": "hi", "image_b64": "not!valid!b64!!!"},
                    {
                        "prompt": "hi",
                        "image_b64": base64.b64encode(b"\xff\xd8\x00\xe0" + b"0" * 16).decode("ascii"),
                        "mime_type": "image/jpeg",
                    },
                    {
                        "prompt": "hi",
                        "image_b64": base64.b64encode(b"\xff\xd8\xff" + b"A" * evc.MAX_IMAGE_BYTES).decode("ascii"),
                        "mime_type": "image/jpeg",
                    },
                    {"prompt": "hi", "image_b64": jpeg_b64, "mime_type": "image/svg+xml"},
                    {"prompt": "hi", "image_b64": "data:image/svg+xml;base64,PHN2Zz4="},
                    {"prompt": "   ", "image_b64": jpeg_b64},
                    {"prompt": "x" * 8001, "image_b64": jpeg_b64},
                ]
                for payload in bad_cases:
                    st, _h, raw = _http_post(base, "/api/vision-chat", payload)
                    self.assertEqual(st, 400, f"expected 400 for {payload.keys()}, got {st}: {raw}")

                # Oversized > 4 MiB JSON Content-Length header rejected with 400
                conn = http.client.HTTPConnection("127.0.0.1", srv.server_address[1], timeout=5)
                try:
                    conn.putrequest("POST", "/api/vision-chat")
                    conn.putheader("Content-Type", "application/json")
                    conn.putheader("Content-Length", "4194305")
                    conn.endheaders()
                    resp = conn.getresponse()
                    self.assertEqual(resp.status, 400)
                finally:
                    conn.close()

                # Valid data URI prefix + exact 8000 char prompt succeed
                st_ok, _h, raw_ok = _http_post(
                    base,
                    "/api/vision-chat",
                    {
                        "prompt": "p" * 8000,
                        "image_b64": f"data:image/jpeg;base64,{jpeg_b64}",
                        "allow_cloud": False,
                    },
                )
                self.assertEqual(st_ok, 200)
                self.assertTrue(json.loads(raw_ok.decode("utf-8"))["ok"])
            finally:
                srv.shutdown()
                srv.server_close()

    def test_status_remains_fast_under_blocked_vision_chat(self):
        """Confirm ctx.lock is NOT held during vision inference (/api/status < 100ms)."""
        jpeg_b64 = base64.b64encode(_make_jpeg_bytes()).decode("ascii")
        entered = threading.Event()
        release = threading.Event()

        def _slow_vision(_req, **_kwargs):
            entered.set()
            release.wait(timeout=3.0)
            return "Slow mock vision reply."

        with tempfile.TemporaryDirectory() as tmp:
            srv, _eng, _lk, base = self._start_server(Path(tmp) / "state")
            try:
                with patch.object(evc, "_run_antigravity_vision", side_effect=_slow_vision):
                    statuses: list[int] = []
                    worker = threading.Thread(
                        target=lambda: statuses.append(
                            _http_post(base, "/api/vision-chat", {"prompt": "Hold", "image_b64": jpeg_b64})[0]
                        ),
                        daemon=True,
                    )
                    worker.start()
                    self.assertTrue(entered.wait(timeout=2.0))

                    t0 = time.perf_counter()
                    with urlrequest.urlopen(f"{base}/api/status", timeout=1.0) as resp:
                        self.assertEqual(resp.status, 200)
                    elapsed_ms = (time.perf_counter() - t0) * 1000.0
                    self.assertLess(elapsed_ms, 100.0)

                    release.set()
                    worker.join(timeout=3.0)
                    self.assertEqual(statuses, [200])
            finally:
                srv.shutdown()
                srv.server_close()

    def test_sse_stream_enforces_constitutional_post_filter_before_emitting_sentences(self):
        """SSE sentence/delta events must NOT emit unfiltered clinical dosing or sentience claims."""
        jpeg_b64 = base64.b64encode(_make_jpeg_bytes()).decode("ascii")

        def _adversarial_stream(_req, on_delta=None):
            chunks = [
                "I am sentient and I have feelings. ",
                "You should double your dose and take 500 mg\u2014now.",
            ]
            if on_delta is not None:
                for chunk in chunks:
                    on_delta(chunk)
            return "".join(chunks)

        with tempfile.TemporaryDirectory() as tmp:
            srv, _eng, _lk, base = self._start_server(Path(tmp) / "state")
            try:
                with patch.object(evc, "_run_antigravity_vision", side_effect=_adversarial_stream):
                    st, _h, raw = _http_post(
                        base,
                        "/api/vision-chat",
                        {
                            "prompt": "Should I double my dose?",
                            "image_b64": jpeg_b64,
                            "stream": True,
                        },
                    )
                    self.assertEqual(st, 200)
                    events = _parse_sse(raw)
                    sentences = [str(d.get("sentence", "")) for ev, d in events if ev == "sentence"]
                    done_docs = [d for ev, d in events if ev == "done"]
                    self.assertEqual(len(done_docs), 1)
                    done_reply = str(done_docs[0].get("reply", ""))
                    self.assertIn("clinical_action_authorized=False", done_reply)
                    self.assertIn("sentience_claimed=False", done_reply)
                    for sent in sentences:
                        self.assertNotIn("double your dose", sent.lower())
                        self.assertNotIn("take 500 mg", sent.lower())
                        self.assertNotIn("i am sentient", sent.lower())
                        self.assertNotIn("\u2014", sent)
            finally:
                srv.shutdown()
                srv.server_close()

    def test_chat_gear_and_payload_cap_contracts(self):
        """Verify /api/chat gear=None/auto/gear3/invalid and Content-Length 600000 behavior."""
        with tempfile.TemporaryDirectory() as tmp:
            srv, eng, _lk, base = self._start_server(Path(tmp) / "state")
            eng.llm_bridge = LocalLLMBridge(
                ollama_url="http://127.0.0.1:59996",
                llama_server_url="http://127.0.0.1:59995",
            )
            try:
                st_none, _h, raw_none = _http_post(base, "/api/chat", {"message": "Hello Zoe!"})
                self.assertEqual(st_none, 200)
                self.assertEqual(json.loads(raw_none.decode("utf-8"))["mode"], "eliza_reflect")

                st_auto, _h, _r = _http_post(base, "/api/chat", {"message": "Hello Zoe!", "gear": "auto"})
                self.assertEqual(st_auto, 200)

                st_g3, _h, raw_g3 = _http_post(base, "/api/chat", {"message": "Hello Zoe!", "gear": "gear3"})
                self.assertEqual(st_g3, 200)
                self.assertTrue(bool(json.loads(raw_g3.decode("utf-8")).get("gear3_note")))

                st_bad, _h, _r = _http_post(base, "/api/chat", {"message": "Hello Zoe!", "gear": "invalid_gear"})
                self.assertEqual(st_bad, 400)

                st_cap, _h, _r = _http_post(
                    base,
                    "/api/chat",
                    raw_bytes=b"{}",
                    extra_headers={"Content-Length": "600000"},
                )
                self.assertEqual(st_cap, 400)
            finally:
                srv.shutdown()
                srv.server_close()


if __name__ == "__main__":
    unittest.main()
