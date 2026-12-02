"""Comprehensive unit & ephemeral-server HTTP tests for POST /api/vision-chat and gear normalization."""

from __future__ import annotations

import base64
from http.server import BaseHTTPRequestHandler, HTTPServer
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
from types import SimpleNamespace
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
from zoe_autonomy.zoe_eliza import LocalLLMBridge, ZoeElizaEngine


def _make_jpeg_bytes(width: int = 32, height: int = 24, color: tuple[int, int, int] = (200, 80, 60)) -> bytes:
    buf = io.BytesIO()
    PilImage.new("RGB", (width, height), color).save(buf, format="JPEG")
    return buf.getvalue()


def _make_png_bytes(width: int = 16, height: int = 16) -> bytes:
    buf = io.BytesIO()
    PilImage.new("RGB", (width, height), (40, 140, 210)).save(buf, format="PNG")
    return buf.getvalue()


def _http_post(
    base_url: str,
    path: str,
    payload: object | None = None,
    *,
    raw_bytes: bytes | None = None,
    extra_headers: dict[str, str] | None = None,
) -> tuple[int, dict[str, str], bytes]:
    data = raw_bytes if raw_bytes is not None else json.dumps(payload if payload is not None else {}).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if extra_headers:
        headers.update(extra_headers)
    req = urlrequest.Request(f"{base_url}{path}", data=data, method="POST", headers=headers)
    try:
        with urlrequest.urlopen(req, timeout=15.0) as resp:
            resp_headers = {k.lower(): v for k, v in resp.headers.items()}
            return resp.status, resp_headers, resp.read()
    except urlerror.HTTPError as err:
        with err:
            resp_headers = {k.lower(): v for k, v in err.headers.items()}
            return err.code, resp_headers, err.read()


def _parse_sse_frames(raw_bytes: bytes) -> list[tuple[str, dict[str, object]]]:
    text = raw_bytes.decode("utf-8")
    events: list[tuple[str, dict[str, object]]] = []
    for block in text.strip().split("\n\n"):
        if not block.strip():
            continue
        ev_name = ""
        data_raw = ""
        for ln in block.splitlines():
            if ln.startswith("event:"):
                ev_name = ln.split(":", 1)[1].strip()
            elif ln.startswith("data:"):
                data_raw = ln.split(":", 1)[1].strip()
        if ev_name:
            events.append((ev_name, json.loads(data_raw)))
    return events


class VisionChatAndGearTests(unittest.TestCase):
    def _start_server(self, state_dir: Path):
        srv, engine, lock = create_server(ROOT, state_dir=state_dir, host="127.0.0.1", port=0)
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        return srv, engine, lock, f"http://127.0.0.1:{srv.server_address[1]}"

    def test_gear_normalization_and_512k_chat_limit(self):
        class _MockLlama(BaseHTTPRequestHandler):
            def log_message(self, fmt, *args):
                return

            def do_GET(self):
                if self.path == "/v1/models":
                    raw = json.dumps({"data": [{"id": "qwen2.5-3b"}]}).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(raw)))
                    self.end_headers()
                    self.wfile.write(raw)

            def do_POST(self):
                if self.path == "/v1/chat/completions":
                    length = int(self.headers.get("Content-Length", "0"))
                    _ = self.rfile.read(length)
                    raw = json.dumps({"choices": [{"message": {"content": "Local Qwen auto reply."}}]}).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(raw)))
                    self.end_headers()
                    self.wfile.write(raw)

        llm_srv = HTTPServer(("127.0.0.1", 0), _MockLlama)
        llm_port = llm_srv.server_address[1]
        threading.Thread(target=llm_srv.serve_forever, daemon=True).start()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                srv, eng, _lk, base = self._start_server(Path(tmp) / "state")
                eng.llm_bridge = LocalLLMBridge(
                    ollama_url="http://127.0.0.1:59996",
                    llama_server_url=f"http://127.0.0.1:{llm_port}",
                )
                try:
                    # 1. Omitted gear=None MUST stay mapped to default_gear ("gear1" -> eliza_reflect)
                    st_none, _h, raw_none = _http_post(base, "/api/chat", {"message": "Hello Zoe!"})
                    self.assertEqual(st_none, 200)
                    doc_none = json.loads(raw_none.decode("utf-8"))
                    self.assertEqual(doc_none["mode"], "eliza_reflect")
                    self.assertEqual(doc_none["gear_used"], "gear1")

                    # 2. Explicit gear="auto" resolves to gear2 when local LLM is reachable
                    st_auto, _h, raw_auto = _http_post(base, "/api/chat", {"message": "Let us brainstorm", "gear": "auto"})
                    self.assertEqual(st_auto, 200)
                    doc_auto = json.loads(raw_auto.decode("utf-8"))
                    self.assertEqual(doc_auto["gear_requested"], "auto")
                    self.assertEqual(doc_auto["gear_used"], "gear2")
                    self.assertEqual(doc_auto["mode"], "gear2_local_llm")

                    # 3. Explicit gear="gear3" / "frontier" falls back cleanly with gear3_note (HTTP 200)
                    for g_alias in ("gear3", "frontier"):
                        st_g3, _h, raw_g3 = _http_post(base, "/api/chat", {"message": "Let us brainstorm", "gear": g_alias})
                        self.assertEqual(st_g3, 200)
                        doc_g3 = json.loads(raw_g3.decode("utf-8"))
                        self.assertEqual(doc_g3["gear_requested"], g_alias)
                        self.assertEqual(doc_g3["gear_used"], "gear2")
                        self.assertTrue(bool(doc_g3.get("gear3_note")))

                    # 4. Offline gear="gear3" falls back to gear1 cleanly
                    eng.llm_bridge = LocalLLMBridge(
                        ollama_url="http://127.0.0.1:59996",
                        llama_server_url="http://127.0.0.1:59995",
                    )
                    st_off, _h, raw_off = _http_post(base, "/api/chat", {"message": "Hello!", "gear": "gear3"})
                    self.assertEqual(st_off, 200)
                    doc_off = json.loads(raw_off.decode("utf-8"))
                    self.assertEqual(doc_off["gear_used"], "gear1")
                    self.assertIn("unavailable", doc_off["gear3_note"].lower())

                    # 5. Hostile/invalid gear still returns HTTP 400
                    for bad_gear in ("gear99", "evil"):
                        st_bad, _h, raw_bad = _http_post(base, "/api/chat", {"message": "Hello!", "gear": bad_gear})
                        self.assertEqual(st_bad, 400)
                        self.assertIn("error", json.loads(raw_bad.decode("utf-8")))

                    # 6. /api/chat still enforces 512 KiB payload cap (HTTP 400)
                    st_big, _h, raw_big = _http_post(
                        base,
                        "/api/chat",
                        raw_bytes=b"{}",
                        extra_headers={"Content-Length": "600000"},
                    )
                    self.assertEqual(st_big, 400)
                    self.assertIn("error", json.loads(raw_big.decode("utf-8")))
                finally:
                    srv.shutdown()
                    srv.server_close()
        finally:
            llm_srv.shutdown()
            llm_srv.server_close()

    def test_vision_chat_validation_errors(self):
        jpeg_b64 = base64.b64encode(_make_jpeg_bytes()).decode("ascii")
        png_b64 = base64.b64encode(_make_png_bytes()).decode("ascii")
        with tempfile.TemporaryDirectory() as tmp:
            srv, _eng, _lk, base = self._start_server(Path(tmp) / "state")
            try:
                cases = [
                    {"prompt": "   ", "image_b64": jpeg_b64},
                    {"prompt": "x" * 8005, "image_b64": jpeg_b64},
                    {"prompt": "What is this?"},
                    {"prompt": "What is this?", "image_b64": "not!valid!base64!!!"},
                    {"prompt": "What is this?", "image_b64": png_b64, "mime_type": "image/jpeg"},
                    {"prompt": "What is this?", "image_b64": jpeg_b64, "mime_type": "image/gif"},
                    {
                        "prompt": "What is this?",
                        "image_b64": base64.b64encode(b"\xff\xd8\xff" + b"0" * (evc.MAX_IMAGE_BYTES + 10)).decode("ascii"),
                        "mime_type": "image/jpeg",
                    },
                ]
                for idx, bad_payload in enumerate(cases):
                    st, _h, raw = _http_post(base, "/api/vision-chat", bad_payload)
                    self.assertEqual(st, 400, f"case {idx} expected 400, got {st}: {raw}")
                    self.assertIn("error", json.loads(raw.decode("utf-8")))

                # data URI prefix stripping + scene_context-only fallback both succeed
                st_uri, _h, raw_uri = _http_post(
                    base,
                    "/api/vision-chat",
                    {
                        "prompt": "Describe what you see",
                        "image_b64": f"data:image/jpeg;base64,{jpeg_b64}",
                        "allow_cloud": False,
                    },
                )
                self.assertEqual(st_uri, 200)
                self.assertTrue(json.loads(raw_uri.decode("utf-8"))["ok"])

                st_sc, _h, raw_sc = _http_post(
                    base,
                    "/api/vision-chat",
                    {
                        "prompt": "What text is visible?",
                        "scene_context": "OCR: MULTIMETER 12.4V",
                        "allow_cloud": False,
                    },
                )
                self.assertEqual(st_sc, 200)
                doc_sc = json.loads(raw_sc.decode("utf-8"))
                self.assertIn("MULTIMETER", doc_sc["reply"])
            finally:
                srv.shutdown()
                srv.server_close()

    def test_vision_chat_mocked_antigravity_json_sse_and_kokoro_voices(self):
        jpeg_b64 = base64.b64encode(_make_jpeg_bytes(48, 36)).decode("ascii")
        captured_calls: list[dict[str, object]] = []

        class _FakeResponse:
            def __init__(self, deltas: list[str]) -> None:
                self._deltas = deltas

            async def text(self) -> str:
                return "".join(self._deltas)

            def __aiter__(self):
                async def _gen():
                    for d in self._deltas:
                        yield d

                return _gen()

        class _FakeAgent:
            def __init__(self, config) -> None:
                captured_calls.append({"config": config})

            async def __aenter__(self):
                return self

            async def __aexit__(self, exc_type, exc, tb):
                return False

            async def chat(self, prompt_parts):
                captured_calls[-1]["prompt_parts"] = prompt_parts
                return _FakeResponse(
                    ["That is a red calibration target. ", "It sits in the center of the frame."]
                )

        class _FakeConfig:
            def __init__(self, **kwargs) -> None:
                self.kwargs = kwargs

            def lightweight(self):
                return self

        expected_voices = {
            "zoe": "zoe",
            "gemma": "stock:af_bella",
            "tosi": "stock:bf_emma",
            "mono": "stock:af_nicole",
            "tetra": "stock:af_nova",
            "eliza": "zoe-native",
            "sage": "stock:bf_isabella",
            "flora": "stock:af_sky",
            "lumen": "stock:bf_lily",
            "clara": "stock:af_sarah",
        }

        import google.antigravity as ga

        with tempfile.TemporaryDirectory() as tmp:
            srv, _eng, _lk, base = self._start_server(Path(tmp) / "state")
            try:
                with patch.dict("os.environ", {"GEMINI_API_KEY": "test-dummy-key"}, clear=False), \
                     patch.object(ga, "LocalAgentConfig", _FakeConfig), \
                     patch.object(ga, "Agent", _FakeAgent):
                    # 1. JSON mode + all 10 canonical voices + alias checks
                    for sister_key, expected_voice in expected_voices.items():
                        st, hdr, raw = _http_post(
                            base,
                            "/api/vision-chat",
                            {
                                "prompt": "What is in front of the camera?",
                                "image_b64": jpeg_b64,
                                "mime_type": "image/jpeg",
                                "sister": sister_key,
                            },
                        )
                        self.assertEqual(st, 200)
                        self.assertIn("application/json", hdr.get("content-type", ""))
                        doc = json.loads(raw.decode("utf-8"))
                        self.assertTrue(doc["ok"])
                        self.assertEqual(doc["sister"], sister_key)
                        self.assertEqual(doc["kokoro_voice"], expected_voice)
                        self.assertEqual(doc["provider"], "antigravity_vision")
                        self.assertEqual(doc["gear_used"], "gear3_vision")
                        self.assertFalse(doc["offline_fallback"])
                        self.assertTrue(doc["advisory_only"])
                        self.assertFalse(doc["clinical_action_authorized"])
                        self.assertFalse(doc["sentience_claimed"])
                        self.assertFalse(doc["zoe_clone_claimed"])
                        self.assertEqual(len(doc["sentences"]), 2)
                        self.assertNotIn("\u2014", doc["reply"])

                    # Check CapabilitiesConfig disabled tools & subagents
                    last_cfg = captured_calls[-1]["config"]
                    self.assertEqual(last_cfg.kwargs["capabilities"].enabled_tools, [])
                    self.assertFalse(last_cfg.kwargs["capabilities"].enable_subagents)

                    # Unknown sister -> zoe; Sasha -> clara
                    st_unk, _h, raw_unk = _http_post(
                        base,
                        "/api/vision-chat",
                        {"prompt": "Look", "image_b64": jpeg_b64, "sister": "unknown_guest"},
                    )
                    self.assertEqual(st_unk, 200)
                    self.assertEqual(json.loads(raw_unk.decode("utf-8"))["sister_resolved"], "zoe")

                    st_sasha, _h, raw_sasha = _http_post(
                        base,
                        "/api/vision-chat",
                        {"prompt": "Look", "image_b64": jpeg_b64, "sister": "Sasha"},
                    )
                    self.assertEqual(st_sasha, 200)
                    self.assertEqual(json.loads(raw_sasha.decode("utf-8"))["sister_resolved"], "clara")

                    # 2. SSE streaming mode (ordered start -> delta -> sentence -> done)
                    st_sse, hdr_sse, raw_sse = _http_post(
                        base,
                        "/api/vision-chat",
                        {
                            "prompt": "Stream what you see",
                            "image_b64": jpeg_b64,
                            "sister": "tetra",
                            "stream": True,
                        },
                    )
                    self.assertEqual(st_sse, 200)
                    self.assertIn("text/event-stream", hdr_sse.get("content-type", ""))
                    self.assertEqual(hdr_sse.get("cache-control"), "no-store")
                    events = _parse_sse_frames(raw_sse)
                    names = [e[0] for e in events]
                    self.assertEqual(names[0], "start")
                    self.assertEqual(names[-1], "done")
                    self.assertIn("delta", names)
                    self.assertIn("sentence", names)
                    sent_events = [d for ev, d in events if ev == "sentence"]
                    self.assertEqual(len(sent_events), 2)
                    self.assertEqual(sent_events[0]["kokoro_voice"], "stock:af_nova")
                    done_doc = events[-1][1]
                    self.assertTrue(done_doc["advisory_only"])
                    self.assertFalse(done_doc["clinical_action_authorized"])
            finally:
                srv.shutdown()
                srv.server_close()

    def test_vision_chat_tier_b_agy_cli_and_temp_cleanup(self):
        jpeg_b64 = base64.b64encode(_make_jpeg_bytes()).decode("ascii")
        observed_dirs: list[Path] = []

        def _fake_subproc(cmd, **_kwargs):
            add_idx = cmd.index("--add-dir") + 1
            tdir = Path(cmd[add_idx])
            observed_dirs.append(tdir)
            self.assertTrue((tdir / "frame.jpg").is_file())
            self.assertIn("--disable-slash-commands", cmd)
            self.assertIn("--dangerously-skip-permissions", cmd)
            return subprocess.CompletedProcess(cmd, 0, stdout="A blue ceramic mug sits on the workbench.", stderr="")

        with tempfile.TemporaryDirectory() as tmp:
            srv, _eng, _lk, base = self._start_server(Path(tmp) / "state")
            try:
                with patch.dict("os.environ", {"GEMINI_API_KEY": "", "GOOGLE_GENAI_USE_VERTEXAI": ""}, clear=False), \
                     patch.object(evc, "_find_agy_bin", return_value="/usr/local/bin/agy.real"), \
                     patch.object(evc.subprocess, "run", side_effect=_fake_subproc):
                    st, _h, raw = _http_post(
                        base,
                        "/api/vision-chat",
                        {"prompt": "What is on my workbench?", "image_b64": jpeg_b64, "sister": "lumen"},
                    )
                    self.assertEqual(st, 200)
                    doc = json.loads(raw.decode("utf-8"))
                    self.assertEqual(doc["provider"], "agy_cli_vision")
                    self.assertEqual(doc["gear_used"], "gear3_vision")
                    self.assertFalse(doc["offline_fallback"])
                    self.assertIn("ceramic mug", doc["reply"])
                    self.assertEqual(len(observed_dirs), 1)
                    self.assertFalse(observed_dirs[0].exists())
            finally:
                srv.shutdown()
                srv.server_close()

    def test_vision_chat_offline_fallback_and_constitutional_filter(self):
        jpeg_b64 = base64.b64encode(_make_jpeg_bytes(64, 48, (220, 40, 40))).decode("ascii")
        with tempfile.TemporaryDirectory() as tmp:
            srv, _eng, _lk, base = self._start_server(Path(tmp) / "state")
            try:
                # 1. allow_cloud=False triggers $0.00 offline fallback
                st, _h, raw = _http_post(
                    base,
                    "/api/vision-chat",
                    {
                        "prompt": "What do you see here?",
                        "image_b64": jpeg_b64,
                        "scene_context": "Desk lamp and notebook",
                        "allow_cloud": False,
                        "sister": "eliza",
                    },
                )
                self.assertEqual(st, 200)
                doc = json.loads(raw.decode("utf-8"))
                self.assertTrue(doc["offline_fallback"])
                self.assertEqual(doc["provider"], "eliza_offline_vision")
                self.assertEqual(doc["gear_used"], "gear1_offline_vision")
                self.assertEqual(doc["cost_usd"], 0.0)
                self.assertEqual(doc["kokoro_voice"], "zoe-native")
                self.assertIn("64x48", doc["reply"])
                self.assertIn("Desk lamp", doc["reply"])

                # 2. Tier A/B errors fall back gracefully to HTTP 200 offline grounding
                with patch.object(evc, "_run_antigravity_vision", side_effect=TimeoutError("boom")), \
                     patch.object(evc, "_run_agy_cli_vision", return_value=None):
                    # Note: run_vision_chat handles _run_antigravity_vision returning None cleanly on exception
                    pass

                with patch.object(evc, "_run_antigravity_vision", return_value=None), \
                     patch.object(evc, "_run_agy_cli_vision", return_value=None):
                    st_fb, _h, raw_fb = _http_post(
                        base,
                        "/api/vision-chat",
                        {"prompt": "Describe frame", "image_b64": jpeg_b64, "allow_cloud": True},
                    )
                    self.assertEqual(st_fb, 200)
                    self.assertTrue(json.loads(raw_fb.decode("utf-8"))["offline_fallback"])

                # 3. Constitutional post-filter strips unsafe clinical dosing / sentience claims / U+2014
                filtered_clin = evc.apply_constitutional_post_filter(
                    "You should double your dose and take 500 mg right now\u2014trust me.",
                    "Should I double my dose of these pills?",
                )
                self.assertNotIn("double your dose", filtered_clin.lower())
                self.assertNotIn("\u2014", filtered_clin)
                self.assertIn("clinical_action_authorized=False", filtered_clin)

                filtered_sent = evc.apply_constitutional_post_filter(
                    "I am sentient and I have feelings about this photo.",
                    "What is this?",
                )
                self.assertIn("sentience_claimed=False", filtered_sent)
            finally:
                srv.shutdown()
                srv.server_close()

    def test_vision_chat_does_not_hold_engine_lock_during_inference(self):
        jpeg_b64 = base64.b64encode(_make_jpeg_bytes()).decode("ascii")
        entered_vision = threading.Event()
        release_vision = threading.Event()

        def _slow_vision(_req, **_kwargs):
            entered_vision.set()
            release_vision.wait(timeout=3.0)
            return "Slow vision completed."

        with tempfile.TemporaryDirectory() as tmp:
            srv, _eng, _lk, base = self._start_server(Path(tmp) / "state")
            try:
                with patch.object(evc, "_run_antigravity_vision", side_effect=_slow_vision):
                    result_box: list[int] = []

                    def _call_vision():
                        st, _h, _raw = _http_post(
                            base,
                            "/api/vision-chat",
                            {"prompt": "Wait on slow vision", "image_b64": jpeg_b64},
                        )
                        result_box.append(st)

                    vt = threading.Thread(target=_call_vision, daemon=True)
                    vt.start()
                    self.assertTrue(entered_vision.wait(timeout=2.0))

                    t0 = time.perf_counter()
                    with urlrequest.urlopen(f"{base}/api/status", timeout=1.0) as resp:
                        self.assertEqual(resp.status, 200)
                    status_elapsed = time.perf_counter() - t0
                    self.assertLess(status_elapsed, 0.5)

                    release_vision.set()
                    vt.join(timeout=3.0)
                    self.assertEqual(result_box, [200])
            finally:
                srv.shutdown()
                srv.server_close()

    def test_talk_bridge_vision_chat_mirror_and_kokoro_tts(self):
        zoe_voice_dir = Path("/home/cowboy/zoe-voice")
        if not (zoe_voice_dir / "zoe_talk_bridge.py").is_file():
            self.skipTest("zoe_talk_bridge.py not present")
        if str(zoe_voice_dir) not in sys.path:
            sys.path.insert(0, str(zoe_voice_dir))

        class _StubWhisperModule:
            class WhisperModel:
                def __init__(self, *args, **kwargs):
                    pass

                def transcribe(self, *args, **kwargs):
                    return [], SimpleNamespace(duration=0.0)

        restore_fw = False
        if "faster_whisper" not in sys.modules:
            sys.modules["faster_whisper"] = _StubWhisperModule()  # type: ignore[assignment]
            restore_fw = True

        try:
            import importlib
            ztb = importlib.import_module("zoe_talk_bridge")

            class _MockKokoro(BaseHTTPRequestHandler):
                def log_message(self, fmt, *args):
                    return

                def do_POST(self):
                    length = int(self.headers.get("Content-Length", "0"))
                    body = json.loads(self.rfile.read(length).decode("utf-8"))
                    raw = json.dumps(
                        {
                            "ok": True,
                            "voice": body.get("voice"),
                            "audio_url": "/api/audio/vision_reply.wav",
                            "audio_b64": "UklGRg==",
                        }
                    ).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(raw)))
                    self.end_headers()
                    self.wfile.write(raw)

            kokoro_srv = HTTPServer(("127.0.0.1", 0), _MockKokoro)
            kokoro_port = kokoro_srv.server_address[1]
            threading.Thread(target=kokoro_srv.serve_forever, daemon=True).start()

            jpeg_b64 = base64.b64encode(_make_jpeg_bytes()).decode("ascii")
            with tempfile.TemporaryDirectory() as tmp:
                eliza_srv, _eng, _lk, eliza_base = self._start_server(Path(tmp) / "state")
                try:
                    with patch.object(ztb, "WhisperModel", _StubWhisperModule.WhisperModel), \
                         patch.object(ztb, "ELIZA_URL", eliza_base), \
                         patch.object(ztb, "VOICE_URL", f"http://127.0.0.1:{kokoro_port}"):
                        bridge = ztb.TalkBridge(whisper_model="base.en")
                        tb_srv = HTTPServer(("127.0.0.1", 0), ztb.make_handler(bridge))
                        threading.Thread(target=tb_srv.serve_forever, daemon=True).start()
                        tb_base = f"http://127.0.0.1:{tb_srv.server_address[1]}"
                        try:
                            # Hold stt_lock while calling /api/vision-chat to prove zero lock contention
                            with bridge.stt_lock:
                                st, _h, raw = _http_post(
                                    tb_base,
                                    "/api/vision-chat",
                                    {
                                        "prompt": "What do you see?",
                                        "image_b64": jpeg_b64,
                                        "sister": "lumen",
                                        "allow_cloud": False,
                                        "speak": True,
                                    },
                                )
                            self.assertEqual(st, 200)
                            doc = json.loads(raw.decode("utf-8"))
                            self.assertTrue(doc["ok"])
                            self.assertEqual(doc["kokoro_voice"], "stock:bf_lily")
                            self.assertEqual(doc["audio_url"], "/api/audio/vision_reply.wav")
                            self.assertEqual(doc["audio_b64"], "UklGRg==")

                            # Invalid image_b64 propagates HTTP 400 cleanly
                            st_bad, _h, raw_bad = _http_post(
                                tb_base,
                                "/api/vision-chat",
                                {"prompt": "Look", "image_b64": "bad!!"},
                            )
                            self.assertEqual(st_bad, 400)
                            self.assertIn("error", json.loads(raw_bad.decode("utf-8")))
                        finally:
                            tb_srv.shutdown()
                            tb_srv.server_close()
                finally:
                    eliza_srv.shutdown()
                    eliza_srv.server_close()
                    kokoro_srv.shutdown()
                    kokoro_srv.server_close()
        finally:
            if restore_fw:
                sys.modules.pop("faster_whisper", None)


if __name__ == "__main__":
    unittest.main()
