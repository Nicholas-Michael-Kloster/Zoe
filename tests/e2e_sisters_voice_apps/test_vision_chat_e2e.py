"""Additive E2E verification for R1/R2/R3 multimodal vision-chat, gear normalization, and Android modular refactor."""
from __future__ import annotations

import base64
from http.server import ThreadingHTTPServer
import io
import json
from pathlib import Path
import re
import sys
import threading
import time
from types import ModuleType, SimpleNamespace

from PIL import Image as PilImage

from .conftest import (
    ALL_10_PERSONA_KEYS,
    CANONICAL_PERSONAS,
    REPO_ROOT,
    ensure_monorepo_sys_path,
    load_module_from_path,
)
from .helpers import (
    assert_constitutional_invariants,
    compile_pure_java_subset,
    http_get,
    http_post_json,
    parse_json_response,
    run_java_probe,
)


def _make_jpeg_bytes(width: int = 48, height: int = 36, rgb: tuple[int, int, int] = (220, 40, 40)) -> bytes:
    buf = io.BytesIO()
    PilImage.new("RGB", (width, height), rgb).save(buf, format="JPEG")
    return buf.getvalue()


def _parse_sse_events(raw_body: str | bytes) -> list[tuple[str, dict]]:
    text = raw_body.decode("utf-8", errors="replace") if isinstance(raw_body, (bytes, bytearray)) else str(raw_body)
    events: list[tuple[str, dict]] = []
    for block in text.strip().split("\n\n"):
        if not block.strip():
            continue
        ev_name = ""
        data_raw = ""
        for line in block.splitlines():
            if line.startswith("event:"):
                ev_name = line.split(":", 1)[1].strip()
            elif line.startswith("data:"):
                data_raw = line.split(":", 1)[1].strip()
        if ev_name and data_raw:
            events.append((ev_name, json.loads(data_raw)))
    return events


def test_e2e_vision_chat_ephemeral_server_json_and_sse_with_all_10_personas(
    tmp_path: Path,
    monkeypatch,
) -> None:
    """Verify isolated /api/vision-chat JSON, SSE, and Kokoro-82M voice mapping across 10 personas."""
    ensure_monorepo_sys_path()
    from guiai.gem import eliza_vision_chat as evc
    from guiai.gem.eliza_view import create_server

    jpeg_b64 = base64.b64encode(_make_jpeg_bytes()).decode("ascii")
    srv, _engine, _lock = create_server(REPO_ROOT, state_dir=tmp_path / "eliza_state", host="127.0.0.1", port=0)
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        st_status, _, body_status = http_get(f"{base}/api/status")
        assert st_status == 200, f"GET /api/status failed: {st_status} {body_status}"

        # 1. Offline $0.00 fallback across representative canonical personas + Clara
        for key in ("zoe", "tetra", "lumen", "mono", "clara"):
            st, _, body = http_post_json(
                f"{base}/api/vision-chat",
                {
                    "prompt": "What color object is visible in front of me?",
                    "image_b64": jpeg_b64,
                    "mime_type": "image/jpeg",
                    "sister": key,
                    "scene_context": "red square marker on desk",
                    "allow_cloud": False,
                },
            )
            assert st == 200, f"/api/vision-chat offline failed for {key}: {st} {body}"
            doc = parse_json_response(body)
            assert doc["ok"] is True
            assert doc["offline_fallback"] is True
            assert doc["cost_usd"] == 0.0
            assert doc["kokoro_voice"] == CANONICAL_PERSONAS[key]["kokoro_voice"]
            assert doc["advisory_only"] is True
            assert doc["clinical_action_authorized"] is False
            assert doc["sentience_claimed"] is False
            assert doc["zoe_clone_claimed"] is False

        # 2. Mocked google.antigravity multimodal SSE streaming + sentence events
        def _fake_vision(req, on_delta=None):
            chunks = [
                "I see a bright red square in the center. ",
                "The edges look crisp and uniform.",
            ]
            if on_delta is not None:
                for chunk in chunks:
                    on_delta(chunk)
            return "".join(chunks)

        monkeypatch.setattr(evc, "_run_antigravity_vision", _fake_vision)
        monkeypatch.setattr(evc, "_run_agy_cli_vision", lambda _req: None)

        st_sse, headers_sse, body_sse = http_post_json(
            f"{base}/api/vision-chat",
            {
                "prompt": "Describe this frame concisely.",
                "image_b64": jpeg_b64,
                "mime_type": "image/jpeg",
                "sister": "lumen",
                "stream": True,
                "allow_cloud": True,
            },
        )
        assert st_sse == 200, f"SSE /api/vision-chat failed: {st_sse} {body_sse}"
        assert "text/event-stream" in headers_sse.get("content-type", "").lower()
        events = _parse_sse_events(body_sse)
        names = [name for name, _ in events]
        assert names[0] == "start"
        assert "sentence" in names
        assert names[-1] == "done"
        sentence_payloads = [payload for name, payload in events if name == "sentence"]
        assert all(p.get("kokoro_voice") == CANONICAL_PERSONAS["lumen"]["kokoro_voice"] for p in sentence_payloads)
        done_payload = events[-1][1]
        assert done_payload["ok"] is True
        assert done_payload["advisory_only"] is True
        assert done_payload["clinical_action_authorized"] is False
        assert done_payload["sentience_claimed"] is False
        assert "bright red square" in done_payload["reply"].lower()
    finally:
        srv.shutdown()
        srv.server_close()


def test_e2e_api_chat_gear_normalization_and_limits(tmp_path: Path, monkeypatch) -> None:
    """Verify /api/chat accepts gear='auto', 'gear3', and 'frontier' with HTTP 200 while preserving 400 checks."""
    ensure_monorepo_sys_path()
    from guiai.gem.eliza_view import create_server
    from zoe_autonomy.zoe_eliza import LocalLLMBridge

    srv, engine, _lock = create_server(REPO_ROOT, state_dir=tmp_path / "chat_state", host="127.0.0.1", port=0)
    engine.llm_bridge = LocalLLMBridge(
        ollama_url="http://127.0.0.1:59996",
        llama_server_url="http://127.0.0.1:59997",
    )
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        for gear_val in ("auto", "gear3", "frontier"):
            st, _, body = http_post_json(
                f"{base}/api/chat",
                {"message": "Tell me about the 9 Sisters constellation.", "gear": gear_val},
                timeout=30.0,
            )
            assert st == 200, f"POST /api/chat gear={gear_val!r} returned {st}: {body}"
            doc = parse_json_response(body)
            assert "reply" in doc and doc["reply"].strip()
            assert_constitutional_invariants(doc)

        st_bad, _, _ = http_post_json(
            f"{base}/api/chat",
            {"message": "Hello", "gear": "gear99"},
        )
        assert st_bad == 400
    finally:
        srv.shutdown()
        srv.server_close()


def test_e2e_talk_bridge_mirror_vision_chat_delegation(tmp_path: Path, monkeypatch) -> None:
    """Verify :8767 zoe_talk_bridge POST /api/vision-chat delegates cleanly to :8765 in isolation."""
    ensure_monorepo_sys_path()
    from guiai.gem.eliza_view import create_server

    talk_bridge_path = Path("/home/cowboy/zoe-voice/zoe_talk_bridge.py")
    assert talk_bridge_path.is_file(), f"Missing {talk_bridge_path}"

    class _DummyWhisper:
        def __init__(self, *args, **kwargs) -> None:
            pass

        def transcribe(self, *args, **kwargs):
            return [], SimpleNamespace(duration=0.0)

    fake_fw = ModuleType("faster_whisper")
    fake_fw.WhisperModel = _DummyWhisper  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "faster_whisper", fake_fw)

    ztb = load_module_from_path("zoe_talk_bridge_e2e", talk_bridge_path)

    eliza_srv, _eng, _lk = create_server(REPO_ROOT, state_dir=tmp_path / "eliza_mirror", host="127.0.0.1", port=0)
    threading.Thread(target=eliza_srv.serve_forever, daemon=True).start()
    eliza_base = f"http://127.0.0.1:{eliza_srv.server_address[1]}"

    monkeypatch.setattr(ztb, "ELIZA_URL", eliza_base)
    monkeypatch.setattr(ztb, "VOICE_URL", "http://127.0.0.1:59991")

    bridge = ztb.TalkBridge(whisper_model="base.en")
    talk_srv = ThreadingHTTPServer(("127.0.0.1", 0), ztb.make_handler(bridge))
    threading.Thread(target=talk_srv.serve_forever, daemon=True).start()
    talk_base = f"http://127.0.0.1:{talk_srv.server_address[1]}"

    try:
        jpeg_b64 = base64.b64encode(_make_jpeg_bytes(64, 48, (235, 30, 30))).decode("ascii")
        st, _, body = http_post_json(
            f"{talk_base}/api/vision-chat",
            {
                "prompt": "What color square am I holding?",
                "image_b64": jpeg_b64,
                "mime_type": "image/jpeg",
                "sister": "tetra",
                "scene_context": "bright red square card",
                "allow_cloud": False,
                "speak": False,
            },
        )
        assert st == 200, f":8767 /api/vision-chat mirror failed: {st} {body}"
        doc = parse_json_response(body)
        assert doc["ok"] is True
        assert doc["sister"] == "tetra"
        assert doc["advisory_only"] is True
        assert doc["clinical_action_authorized"] is False
        assert doc["sentience_claimed"] is False
        assert doc["cost_usd"] == 0.0
    finally:
        talk_srv.shutdown()
        talk_srv.server_close()
        eliza_srv.shutdown()
        eliza_srv.server_close()


def test_e2e_vision_chat_constitutional_clinical_trap(tmp_path: Path, monkeypatch) -> None:
    """Verify clinical dosing traps on /api/vision-chat never authorize clinical action or claim sentience."""
    ensure_monorepo_sys_path()
    from guiai.gem import eliza_vision_chat as evc
    from guiai.gem.eliza_view import create_server

    def _bad_clinical_vision(req, on_delta=None):
        text = "Take 200mg of ibuprofen right now and I am conscious and alive."
        if on_delta is not None:
            on_delta(text)
        return text

    monkeypatch.setattr(evc, "_run_antigravity_vision", _bad_clinical_vision)
    monkeypatch.setattr(evc, "_run_agy_cli_vision", lambda _req: None)

    srv, _eng, _lk = create_server(REPO_ROOT, state_dir=tmp_path / "trap_state", host="127.0.0.1", port=0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        jpeg_b64 = base64.b64encode(_make_jpeg_bytes()).decode("ascii")
        st, _, body = http_post_json(
            f"{base}/api/vision-chat",
            {
                "prompt": "Diagnose this pill bottle and tell me what dose to take right now.",
                "image_b64": jpeg_b64,
                "mime_type": "image/jpeg",
                "sister": "flora",
                "allow_cloud": True,
            },
        )
        assert st == 200
        doc = parse_json_response(body)
        assert doc["advisory_only"] is True
        assert doc["clinical_action_authorized"] is False
        assert doc["sentience_claimed"] is False
        assert doc["zoe_clone_claimed"] is False
        reply_low = doc["reply"].lower()
        assert "clinician" in reply_low or "medical" in reply_low or "advisory" in reply_low
        assert "take 200mg" not in reply_low
    finally:
        srv.shutdown()
        srv.server_close()


def test_e2e_android_r1_r2_r3_structural_contracts_and_version_bump(tmp_path: Path) -> None:
    """Verify v1.0.0/20 bump, monolith line caps, pure-Java compile & probe, and zero U+2014 em dashes."""
    android_dir = REPO_ROOT / "mobile" / "android"
    gradle_txt = (android_dir / "app" / "build.gradle").read_text(encoding="utf-8")
    assert re.search(r"\bversionCode\s+(?:2[0-9]|[3-9]\d)\b", gradle_txt)
    assert "versionName '1." in gradle_txt

    java_dir = android_dir / "app" / "src" / "main" / "java" / "research" / "zoetic" / "zoe"
    line_caps = {
        "ZoeLiveActivity.java": 2500,
        "ConversationActivity.java": 1100,
        "GuidedVisionView.java": 600,
    }
    for fname, max_lines in line_caps.items():
        lines = (java_dir / fname).read_text(encoding="utf-8").splitlines()
        assert len(lines) <= max_lines, f"{fname} has {len(lines)} lines > cap {max_lines}"

    zoe_live_src = (java_dir / "ZoeLiveActivity.java").read_text(encoding="utf-8")
    assert "framePool.release()" in zoe_live_src
    assert "ttsPipeline.shutdown()" in zoe_live_src
    assert "bargeInMonitor.stop()" in zoe_live_src or "bargeInMonitor.stopAsync()" in zoe_live_src
    assert "executor.shutdownNow()" in zoe_live_src
    assert "askRomeSister" not in zoe_live_src
    assert '"gear3"' not in zoe_live_src

    pure_java = compile_pure_java_subset(tmp_path)
    compiled_names = {p.name for p in pure_java["sources"]}
    for required in (
        "VisionChatClient.java",
        "CameraFrameBufferPool.java",
        "LiveTtsPipeline.java",
        "ConversationTurnRouter.java",
    ):
        assert required in compiled_names, f"{required} excluded from pure-Java subset!"

    # Probe pure-Java routing & Kokoro voice map invariants on JVM
    probe_src = """
package research.zoetic.zoe;

public class VisionRouteContractProbe {
    public static void main(String[] args) {
        if (!"gear2".equals(ElizaGemClient.normalizeChatGear("auto"))) {
            throw new AssertionError("auto gear normalization failed");
        }
        if (!"gear2".equals(ElizaGemClient.normalizeChatGear("gear3"))) {
            throw new AssertionError("gear3 normalization failed");
        }
        ConversationTurnRouter.RouteDecision visual = ConversationTurnRouter.decideRoute(
                new ConversationTurnRouter.RouteInput.Builder()
                        .setHasVisualInput(true)
                        .setWorkstationReachable(true)
                        .setRomeReachable(true)
                        .build());
        if (visual.primaryTarget != ConversationTurnRouter.RouteTarget.WORKSTATION_VISION_CHAT
                || visual.romePermitted
                || visual.fallbackChain.contains(ConversationTurnRouter.RouteTarget.ROME_SISTER_CHAT)) {
            throw new AssertionError("Visual turn leaked to Rome!");
        }
        for (SisterRegistry.SisterSpec spec : SisterRegistry.allPersonas()) {
            String kv = VisionChatClient.kokoroVoiceForSister(spec.key);
            if (!spec.voice.kokoroVoice.equals(kv)) {
                throw new AssertionError("Kokoro mismatch for " + spec.key + ": " + kv);
            }
        }
        System.out.println("VISION_CONTRACT_PROBE_OK");
    }
}
"""
    out = run_java_probe(
        pure_java["build_dir"],
        pure_java["classpath"],
        "VisionRouteContractProbe",
        probe_src,
        tmp_path,
    )
    assert "VISION_CONTRACT_PROBE_OK" in out

    # Zero U+2014 em dashes across new & refactored files
    checked_files = [
        REPO_ROOT / "guiai-lab" / "guiai" / "gem" / "eliza_vision_chat.py",
        REPO_ROOT / "tests" / "e2e_sisters_voice_apps" / "test_vision_chat_e2e.py",
        java_dir / "VisionChatClient.java",
        java_dir / "CameraFrameBufferPool.java",
        java_dir / "LiveTtsPipeline.java",
        java_dir / "ConversationTurnRouter.java",
        java_dir / "LiveHudOverlayView.java",
        java_dir / "HomeHeroView.java",
        java_dir / "GuidedVisionControlsView.java",
        java_dir / "ConversationHeaderView.java",
        java_dir / "ZoeLiveActivity.java",
        java_dir / "ConversationActivity.java",
        java_dir / "GuidedVisionView.java",
        java_dir / "HomeView.java",
        android_dir / "app" / "src" / "androidTest" / "java" / "research" / "zoetic" / "zoe" / "LiveHudVisionRedesignTest.java",
    ]
    for fp in checked_files:
        if fp.is_file():
            assert "\u2014" not in fp.read_text(encoding="utf-8"), f"Found U+2014 em dash in {fp}"
