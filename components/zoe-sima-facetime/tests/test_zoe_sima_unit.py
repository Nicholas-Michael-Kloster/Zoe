"""Unit, contract, watchdog, live-adapter, defensive, and hygiene tests."""

from __future__ import annotations

import asyncio
import base64
import io
import json
import os
import re
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from pydantic import ValidationError

COMPONENT_DIR = Path(__file__).resolve().parents[1]
if str(COMPONENT_DIR) not in sys.path:
    sys.path.insert(0, str(COMPONENT_DIR))

import zoe_sima_orchestrator as orch  # noqa: E402


def _make_synthetic_image_bytes(
    width: int = 1920,
    height: int = 1080,
    mode: str = "RGB",
    fmt: str = "PNG",
    textured: bool = True,
) -> bytes:
    img = Image.new(mode, (width, height))
    px = img.load()
    for y in range(0, height, 4):
        for x in range(0, width, 4):
            r = (x * 7 + y * 3) % 256 if textured else 24
            g = (x * 5 + y * 11) % 256 if textured else 140
            b = (x * 13 + y * 2) % 256 if textured else 160
            val = (r, g, b, 255) if mode == "RGBA" else (r, g, b)
            for dy in range(min(4, height - y)):
                for dx in range(min(4, width - x)):
                    px[x + dx, y + dy] = val
    buf = io.BytesIO()
    img.save(buf, format=fmt)
    return buf.getvalue()


def _make_small_jpeg_b64(width: int = 320, height: int = 180) -> str:
    raw = _make_synthetic_image_bytes(width=width, height=height, mode="RGB", fmt="JPEG", textured=False)
    return base64.b64encode(raw).decode("ascii")


# ---------------------------------------------------------------------------
# 1. Seed Compression (< 48 KB 16:9 JPEG)
# ---------------------------------------------------------------------------

def test_compress_seed_image_under_48kb_multiple_inputs() -> None:
    samples = [
        _make_synthetic_image_bytes(1920, 1080, "RGB", "PNG", textured=True),
        _make_synthetic_image_bytes(1280, 720, "RGBA", "PNG", textured=True),
        _make_synthetic_image_bytes(640, 480, "RGB", "JPEG", textured=False),
    ]
    for raw in samples:
        b64_out = orch.compress_seed_image_under_48kb(raw, max_bytes=49152)
        assert isinstance(b64_out, str) and len(b64_out) > 0
        decoded = base64.b64decode(b64_out, validate=True)
        assert len(decoded) <= 49152
        with Image.open(io.BytesIO(decoded)) as out_img:
            assert out_img.format == "JPEG"
            w, h = out_img.size
            assert w > 0 and h > 0
            assert abs((w / h) - (16 / 9)) < 0.02


# ---------------------------------------------------------------------------
# 2. Mode Resolution, Dynamic StudioConfig, and $0.00 Mock Cost Invariant
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    ("api_key", "force_mock", "expected"),
    [
        (None, None, "mock"),
        ("", None, "mock"),
        ("   ", None, "mock"),
        ("mock_secret_123", None, "mock"),
        ("MOCK-key", None, "mock"),
        ("test_key_abc", None, "mock"),
        ("demo-key-xyz", None, "mock"),
        ("dummy_api_key", None, "mock"),
        ("placeholder_key", None, "mock"),
        ("AIzaSyRealKey987654321", "1", "mock"),
        ("AIzaSyRealKey987654321", "true", "mock"),
        ("AIzaSyRealKey987654321", "yes", "mock"),
        ("AIzaSyRealKey987654321", True, "mock"),
        ("AIzaSyRealKey987654321", None, "live"),
        ("AIzaSyRealKey987654321", "0", "live"),
        ("AIzaSyRealKey987654321", "false", "live"),
        ("AIzaSyRealKey987654321", False, "live"),
    ],
)
def test_resolve_studio_mode_matrix(api_key: str | None, force_mock: str | bool | None, expected: str) -> None:
    assert orch.resolve_studio_mode(api_key, force_mock) == expected


def test_studio_config_dynamic_env_factory(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ZOE_VOICE_ID", "Aoede")
    monkeypatch.setenv("ZOE_GENIE_SOFT_HANDOFF_SEC", "12.5")
    monkeypatch.setenv("ZOE_GENIE_IDLE_SLEEP_SEC", "4.5")
    monkeypatch.setenv("ZOE_SIMA_TICK_HZ", "5.0")
    monkeypatch.setenv("ZOE_GENIE_MOCK_FPS", "15.0")
    monkeypatch.setenv("ZOE_STUDIO_MOCK", "1")

    cfg = orch.StudioConfig()
    assert cfg.zoe_voice == "Aoede"
    assert cfg.genie_soft_handoff_sec == pytest.approx(12.5)
    assert cfg.genie_idle_sleep_sec == pytest.approx(4.5)
    assert cfg.sima_tick_hz == pytest.approx(5.0)
    assert cfg.genie_mock_fps == pytest.approx(15.0)
    assert cfg.force_mock is True


def test_mock_mode_cloud_cost_always_zero(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("ZOE_STUDIO_MOCK", "1")
    app = orch.create_app(orch.StudioConfig())
    with TestClient(app) as client:
        health = client.get("/api/health")
        assert health.status_code == 200
        hdata = health.json()
        assert hdata["mode"] == "mock"
        assert hdata["cloud_cost_usd"] == 0.0

        with client.websocket_connect("/ws/zoe-studio") as ws:
            ready = ws.receive_json()
            assert ready["type"] == "ready"
            assert ready["mode"] == "mock"
            assert ready["cloud_cost_usd"] == 0.0
            ws.send_json({"type": "user_text", "text": "Hello Zoe"})
            seen_cost = []
            for _ in range(5):
                pkt = ws.receive_json()
                if "cloud_cost_usd" in pkt:
                    seen_cost.append(pkt["cloud_cost_usd"])
                if pkt.get("type") == "zoe_dialogue":
                    break
            assert all(c == 0.0 for c in seen_cost)


# ---------------------------------------------------------------------------
# 3. Voices API SpeechConfig Builder
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    ("voice_id", "expect_prebuilt"),
    [
        ("Kore", True),
        ("voice_zoe_tier3_replicated_01", False),
        ("voicekey_stateless_ephemeral_77", False),
    ],
)
def test_zoe_voice_manager_build_live_speech_config(voice_id: str, expect_prebuilt: bool) -> None:
    cfg = orch.StudioConfig(zoe_voice=voice_id, language_code="en-US")
    mgr = orch.ZoeVoiceManager(client=SimpleNamespace(), cfg=cfg)
    speech_cfg = mgr.build_live_speech_config()
    assert speech_cfg.language_code == "en-US"
    assert speech_cfg.voice_config is not None
    if expect_prebuilt:
        assert speech_cfg.voice_config.prebuilt_voice_config is not None
        assert speech_cfg.voice_config.prebuilt_voice_config.voice_name == voice_id
    else:
        assert speech_cfg.voice_config.voice == voice_id


# ---------------------------------------------------------------------------
# 4. SIMA CRI Gate & NATIVE_GENIE_KEYS Validation + ABSTAIN Fallback
# ---------------------------------------------------------------------------

def test_sima_policy_decision_and_native_genie_keys() -> None:
    assert orch.NATIVE_GENIE_KEYS == frozenset({
        "key_w", "key_a", "key_s", "key_d",
        "arrow_up", "arrow_down", "arrow_left", "arrow_right",
    })

    d_answer = orch.SimaPolicyDecision(
        cri_gate=orch.CriGate.ANSWER,
        actions=[orch.MotorAction(input="key_w", hold_ms=320)],
        goal_reached=False,
    )
    assert d_answer.cri_gate == orch.CriGate.ANSWER
    assert d_answer.actions[0].input == "key_w"

    d_ask = orch.SimaPolicyDecision(
        cri_gate=orch.CriGate.ASK,
        reframe_cue="Let us pan gently right to center the titanium spine.",
    )
    assert d_ask.cri_gate == orch.CriGate.ASK
    assert d_ask.actions == []

    d_abstain = orch.SimaPolicyDecision(cri_gate=orch.CriGate.ABSTAIN)
    assert d_abstain.cri_gate == orch.CriGate.ABSTAIN

    with pytest.raises(ValidationError):
        orch.MotorAction(input="space", hold_ms=300)  # type: ignore[arg-type]

    with pytest.raises(ValidationError):
        orch.MotorAction(input="key_w", hold_ms=10)

    with pytest.raises(ValidationError):
        orch.MotorAction(input="key_w", hold_ms=5000)


@pytest.mark.parametrize(
    "bad_response",
    [
        SimpleNamespace(text=None),
        SimpleNamespace(text=""),
        SimpleNamespace(text="{not valid json"),
        SimpleNamespace(text='{"cri_gate": "UNKNOWN_GATE"}'),
        RuntimeError("transient model error"),
    ],
)
def test_sima_motor_controller_abstain_fallback_on_invalid_json(bad_response: Any) -> None:
    async def _run() -> None:
        async def fake_generate_content(**_kwargs: Any) -> Any:
            if isinstance(bad_response, Exception):
                raise bad_response
            return bad_response

        fake_client = SimpleNamespace(
            aio=SimpleNamespace(
                models=SimpleNamespace(generate_content=fake_generate_content)
            )
        )
        ctrl = orch.ZoeSimaMotorController(client=fake_client, cfg=orch.StudioConfig())
        decision = await ctrl.plan_next_step(
            frame_jpeg_b64=_make_small_jpeg_b64(),
            goal_description="Walk toward the window",
        )
        assert decision.cri_gate == orch.CriGate.ABSTAIN
        assert decision.actions == []

    asyncio.run(_run())


# ---------------------------------------------------------------------------
# 5. Fast-Timeout Deterministic Genie 4 complete() Teardowns
# ---------------------------------------------------------------------------

class _FakeGenieConn:
    def __init__(self) -> None:
        self.sent: list[dict[str, Any]] = []
        self.complete_calls = 0
        self.completed = False
        self._closed = False

    async def send(self, payload: dict[str, Any]) -> None:
        self.sent.append(payload)

    async def complete(self) -> None:
        self.complete_calls += 1
        self.completed = True
        self._closed = True

    def __aiter__(self) -> _FakeGenieConn:
        return self

    async def __anext__(self) -> dict[str, Any]:
        while not self._closed:
            await asyncio.sleep(0.05)
        raise StopAsyncIteration


class _FakeGenieConnCM:
    def __init__(self, conn: _FakeGenieConn) -> None:
        self._conn = conn

    async def __aenter__(self) -> _FakeGenieConn:
        return self._conn

    async def __aexit__(self, *_args: Any) -> None:
        return None


def _make_fake_genie_client() -> tuple[Any, list[_FakeGenieConn]]:
    conns: list[_FakeGenieConn] = []

    async def fake_create(**_kwargs: Any) -> Any:
        return SimpleNamespace(id=f"genie_test_{len(conns) + 1}")

    def fake_connect(_interaction_id: str) -> _FakeGenieConnCM:
        conn = _FakeGenieConn()
        conns.append(conn)
        return _FakeGenieConnCM(conn)

    client = SimpleNamespace(
        aio=SimpleNamespace(
            interactions=SimpleNamespace(create=fake_create, connect=fake_connect)
        )
    )
    return client, conns


def test_genie_watchdog_75s_soft_handoff_complete_no_self_cancel(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ZOE_GENIE_SOFT_HANDOFF_SEC", "0.25")
    monkeypatch.setenv("ZOE_GENIE_IDLE_SLEEP_SEC", "5.0")

    async def _run() -> None:
        client, conns = _make_fake_genie_client()
        cfg = orch.StudioConfig()
        handoffs: list[str] = []

        session: orch.GenieWorldSession

        async def on_handoff(reason: str) -> None:
            handoffs.append(reason)
            await session.stop(reason)

        async def noop(_x: str) -> None:
            return None

        session = orch.GenieWorldSession(
            client=client,
            cfg=cfg,
            on_video_frame=noop,
            on_foley_pcm=noop,
            on_soft_handoff=on_handoff,
        )
        await session.start("Atelier test", seed_jpeg_b64=None)
        await asyncio.sleep(0.45)

        assert len(handoffs) == 1
        assert "75s" in handoffs[0] or "coherence" in handoffs[0]
        assert session.active is False
        assert session.complete_calls == 1
        assert len(conns) == 1
        assert conns[0].completed is True
        assert conns[0].complete_calls == 1

    asyncio.run(_run())


def test_genie_watchdog_idle_sleep_and_auto_sleep_suppression(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ZOE_GENIE_SOFT_HANDOFF_SEC", "5.0")
    monkeypatch.setenv("ZOE_GENIE_IDLE_SLEEP_SEC", "0.20")

    async def _run() -> None:
        client, conns = _make_fake_genie_client()
        cfg = orch.StudioConfig()
        handoffs: list[str] = []

        async def noop(_x: str) -> None:
            return None

        session_auto: orch.GenieWorldSession

        async def on_handoff_auto(reason: str) -> None:
            handoffs.append(reason)
            await session_auto.stop(reason)

        session_auto = orch.GenieWorldSession(
            client=client,
            cfg=cfg,
            on_video_frame=noop,
            on_foley_pcm=noop,
            on_soft_handoff=on_handoff_auto,
        )
        await session_auto.start("Idle sleep test")
        await asyncio.sleep(0.40)

        assert len(handoffs) == 1
        assert "idle" in handoffs[0]
        assert session_auto.complete_calls == 1
        assert conns[0].completed is True

        # Now verify auto_sleep=False suppresses idle sleep
        handoffs_suppressed: list[str] = []

        async def on_handoff_suppressed(reason: str) -> None:
            handoffs_suppressed.append(reason)
            await session_manual.stop(reason)

        session_manual = orch.GenieWorldSession(
            client=client,
            cfg=cfg,
            on_video_frame=noop,
            on_foley_pcm=noop,
            on_soft_handoff=on_handoff_suppressed,
        )
        session_manual.auto_sleep = False
        await session_manual.start("Auto-sleep disabled test")
        await asyncio.sleep(0.35)

        assert handoffs_suppressed == []
        assert session_manual.active is True
        assert session_manual.complete_calls == 0
        assert conns[1].completed is False

        await session_manual.stop("test_cleanup")
        assert session_manual.complete_calls == 1
        assert conns[1].completed is True

    asyncio.run(_run())


def test_complete_genie_and_ws_disconnect_trigger_complete(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("ZOE_STUDIO_MOCK", "1")
    monkeypatch.setenv("ZOE_GENIE_SOFT_HANDOFF_SEC", "60.0")
    monkeypatch.setenv("ZOE_GENIE_IDLE_SLEEP_SEC", "60.0")
    monkeypatch.setenv("ZOE_GENIE_MOCK_FPS", "4.0")

    recorded_complete_calls: list[int] = []
    orig_stop = orch.GenieWorldSession.stop

    async def spy_stop(self: orch.GenieWorldSession, reason: str = "manual_complete") -> None:
        was_active = self.active
        await orig_stop(self, reason=reason)
        if was_active:
            recorded_complete_calls.append(self.complete_calls)

    monkeypatch.setattr(orch.GenieWorldSession, "stop", spy_stop)

    app = orch.create_app(orch.StudioConfig())
    with TestClient(app) as client:
        # 1. Explicit complete_genie
        with client.websocket_connect("/ws/zoe-studio") as ws:
            assert ws.receive_json()["type"] == "ready"
            ws.send_json({"type": "set_gear", "target_gear": "genie_burst", "goal": "Inspect desk"})
            seen_genie = False
            for _ in range(15):
                msg = ws.receive_json()
                if msg["type"] == "gear_transition" and msg["gear"] == "genie_burst":
                    seen_genie = True
                    break
            assert seen_genie
            ws.send_json({"type": "complete_genie"})
            seen_rest = False
            for _ in range(15):
                msg = ws.receive_json()
                if msg["type"] == "gear_transition" and msg["gear"] == "rest_omni":
                    seen_rest = True
                    break
            assert seen_rest
        assert len(recorded_complete_calls) >= 1 and recorded_complete_calls[-1] >= 1

        # 2. Client WebSocket disconnect while in genie_burst
        prev_count = len(recorded_complete_calls)
        with client.websocket_connect("/ws/zoe-studio") as ws:
            assert ws.receive_json()["type"] == "ready"
            ws.send_json({"type": "set_gear", "target_gear": "genie_burst", "goal": "Disconnect check"})
            for _ in range(15):
                msg = ws.receive_json()
                if msg["type"] == "gear_transition" and msg["gear"] == "genie_burst":
                    break
        assert len(recorded_complete_calls) > prev_count


# ---------------------------------------------------------------------------
# 6. Live-Mode Adapter Test with Injected Mock genai.Client
# ---------------------------------------------------------------------------

def test_live_mode_adapter_invokes_sdk_surfaces(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "AIzaFakeLiveAdapterTestKey123456")
    monkeypatch.setenv("ZOE_STUDIO_MOCK", "0")
    monkeypatch.setenv("ZOE_SIMA_TICK_HZ", "20.0")

    calls: dict[str, Any] = {
        "realtime_inputs": [],
        "context_updates": [],
        "tool_responses": [],
        "client_contents": [],
        "genie_completes": 0,
    }

    class FakeLiveSession:
        def __init__(self) -> None:
            self._queue: asyncio.Queue[Any] = asyncio.Queue()
            self._closed = False

        async def send_realtime_input(self, **kwargs: Any) -> None:
            calls["realtime_inputs"].append(kwargs)

        async def send_context_update(self, **kwargs: Any) -> None:
            calls["context_updates"].append(kwargs)

        async def send_tool_response(self, **kwargs: Any) -> None:
            calls["tool_responses"].append(kwargs)

        async def send_client_content(self, **kwargs: Any) -> None:
            calls["client_contents"].append(kwargs)
            # Respond with a NON_BLOCKING set_spatial_intent tool call + audio/transcript
            await self._queue.put(
                SimpleNamespace(
                    server_content=SimpleNamespace(
                        model_turn=SimpleNamespace(
                            parts=[
                                SimpleNamespace(inline_data=SimpleNamespace(data=b"\x01\x00\x02\x00"), text=None),
                                SimpleNamespace(inline_data=None, text="Stepping into the studio."),
                            ]
                        ),
                        output_transcription=SimpleNamespace(text="Stepping into the studio."),
                    ),
                    tool_call=SimpleNamespace(
                        function_calls=[
                            SimpleNamespace(
                                id="fc_1",
                                name="set_spatial_intent",
                                args={"target_gear": "genie_burst", "spatial_goal": "Check calipers"},
                            )
                        ]
                    ),
                )
            )

        def receive(self) -> Any:
            async def _gen() -> Any:
                while not self._closed:
                    try:
                        item = await asyncio.wait_for(self._queue.get(), timeout=0.05)
                        yield item
                    except asyncio.TimeoutError:
                        continue

            return _gen()

    class FakeLiveCM:
        def __init__(self, sess: FakeLiveSession) -> None:
            self._sess = sess

        async def __aenter__(self) -> FakeLiveSession:
            return self._sess

        async def __aexit__(self, *_args: Any) -> None:
            self._sess._closed = True

    class FakeGenieLiveConn(_FakeGenieConn):
        def __init__(self) -> None:
            super().__init__()
            self._yielded = False

        async def complete(self) -> None:
            calls["genie_completes"] += 1
            await super().complete()

        async def __anext__(self) -> dict[str, Any]:
            if self._closed:
                raise StopAsyncIteration
            if not self._yielded:
                self._yielded = True
                return {"video": base64.b64decode(_make_small_jpeg_b64()), "audio": b"\x00\x00\x00\x00"}
            await asyncio.sleep(0.05)
            return {"video": base64.b64decode(_make_small_jpeg_b64())}

    class FakeGenieLiveCM:
        async def __aenter__(self) -> FakeGenieLiveConn:
            return FakeGenieLiveConn()

        async def __aexit__(self, *_args: Any) -> None:
            return None

    async def fake_sima_generate_content(**_kwargs: Any) -> Any:
        return SimpleNamespace(
            text=json.dumps({
                "cri_gate": "ASK",
                "actions": [],
                "reframe_cue": "Pan gently right toward the calipers.",
                "goal_reached": False,
            })
        )

    async def fake_interactions_create(**_kwargs: Any) -> Any:
        return SimpleNamespace(id="live_genie_1")

    live_sess = FakeLiveSession()
    fake_client = SimpleNamespace(
        aio=SimpleNamespace(
            live=SimpleNamespace(connect=lambda **_kw: FakeLiveCM(live_sess)),
            models=SimpleNamespace(generate_content=fake_sima_generate_content),
            interactions=SimpleNamespace(
                create=fake_interactions_create,
                connect=lambda _id: FakeGenieLiveCM(),
            ),
        )
    )

    monkeypatch.setattr(orch.genai, "Client", lambda **_kw: fake_client)

    app = orch.create_app(orch.StudioConfig())
    with TestClient(app) as client:
        with client.websocket_connect("/ws/zoe-studio") as ws:
            ready = ws.receive_json()
            assert ready["type"] == "ready"
            assert ready["mode"] == "live"

            pcm_b64 = base64.b64encode(b"\x00\x00" * 160).decode("ascii")
            ws.send_json({"type": "mic_pcm", "pcm_b64": pcm_b64})
            ws.send_json({"type": "guided_frame", "jpeg_b64": _make_small_jpeg_b64(), "is_locked": False})
            ws.send_json({"type": "user_text", "text": "Let us step into the 3D studio"})

            got_sima_ask_telemetry = False
            got_sima_ask_dialogue = False
            got_tool_transition = False
            for _ in range(40):
                evt = ws.receive_json()
                if evt.get("type") == "gear_transition" and evt.get("gear") == "genie_burst":
                    got_tool_transition = True
                if (
                    evt.get("type") == "telemetry"
                    and evt.get("gear") == "genie_burst"
                    and evt.get("cri_gate") == "ASK"
                ):
                    got_sima_ask_telemetry = True
                if (
                    evt.get("type") == "zoe_dialogue"
                    and evt.get("cri_gate") == "ASK"
                    and "CRI: ASK" in evt.get("badge", "")
                ):
                    got_sima_ask_dialogue = True
                if (
                    got_tool_transition
                    and got_sima_ask_telemetry
                    and got_sima_ask_dialogue
                    and calls["context_updates"]
                ):
                    break

            assert got_tool_transition
            assert got_sima_ask_telemetry
            assert got_sima_ask_dialogue

            ws.send_json({"type": "complete_genie"})
            for _ in range(15):
                evt = ws.receive_json()
                if evt.get("type") == "gear_transition" and evt.get("gear") == "rest_omni":
                    break

    assert len(calls["realtime_inputs"]) >= 2
    assert len(calls["client_contents"]) >= 1
    assert len(calls["tool_responses"]) >= 1
    assert len(calls["context_updates"]) >= 1
    assert calls["genie_completes"] >= 1


# ---------------------------------------------------------------------------
# 7. Defensive WebSocket Error Boundaries
# ---------------------------------------------------------------------------

def test_defensive_ws_error_boundaries(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("ZOE_STUDIO_MOCK", "1")
    app = orch.create_app(orch.StudioConfig())

    def _expect_error(ws: Any) -> dict[str, Any]:
        for _ in range(6):
            msg = ws.receive_json()
            if msg["type"] == "error":
                return msg
        raise AssertionError("Expected error event on WS")

    with TestClient(app) as client:
        with client.websocket_connect("/ws/zoe-studio") as ws:
            assert ws.receive_json()["type"] == "ready"

            ws.send_text("{broken json payload")
            err1 = _expect_error(ws)
            assert err1["code"]

            ws.send_json({"type": "seed_anchor", "jpeg_b64": "!!!not_base64!!!"})
            err2 = _expect_error(ws)
            assert err2["code"]

            ws.send_json({"type": "mic_pcm", "pcm_b64": "###invalid###"})
            err3 = _expect_error(ws)
            assert err3["code"]

            ws.send_json({"type": "set_gear", "target_gear": "nonexistent_gear"})
            err4 = _expect_error(ws)
            assert err4["code"]

            ws.send_json({"type": "trigger_scenario", "scenario": "bogus_scenario"})
            err5 = _expect_error(ws)
            assert err5["code"]

            # Session must still be healthy and respond to valid user_text
            ws.send_json({"type": "user_text", "text": "Still connected?"})
            got_reply = False
            for _ in range(8):
                msg = ws.receive_json()
                if msg["type"] == "zoe_dialogue":
                    got_reply = True
                    break
            assert got_reply


# ---------------------------------------------------------------------------
# 8. Hygiene, Secret Isolation & Constitutional Compliance
# ---------------------------------------------------------------------------

def test_hygiene_zero_em_dash_zero_cdn_and_constitutional_invariants(monkeypatch: pytest.MonkeyPatch) -> None:
    text_exts = {".py", ".ts", ".mjs", ".js", ".html", ".css", ".md", ".json"}
    cdn_patterns = [
        re.compile(r"https?://(?:cdn\.|unpkg\.com|cdn\.jsdelivr\.net|cdnjs\.|fonts\.googleapis\.com)", re.I),
        re.compile(r"<(?:script|link)\b[^>]+(?:src|href)\s*=\s*['\"]https?://", re.I),
        re.compile(r"generativelanguage\.googleapis\.com", re.I),
    ]
    ai_brand_pattern = re.compile(r"\b(?:zoe\s+ai|ai\s+assistant|ai\s+companion|ai-powered)\b", re.I)

    checked_files = 0
    for path in COMPONENT_DIR.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in text_exts:
            continue
        if "__pycache__" in path.parts:
            continue
        checked_files += 1
        content = path.read_text(encoding="utf-8")
        assert "\u2014" not in content, f"U+2014 em dash found in {path}"
        assert "AIza" not in content or path.name == "test_zoe_sima_unit.py", f"Potential API key literal in {path}"
        if path.suffix.lower() in {".html", ".css", ".js", ".ts"}:
            for pat in cdn_patterns:
                assert not pat.search(content), f"Forbidden external/CDN/Google API URL in {path}: {pat.pattern}"
        if path.name != "test_zoe_sima_unit.py":
            assert not ai_brand_pattern.search(content), f"Disallowed AI branding phrase in {path}"

    assert checked_files >= 5

    # Strict CSP check in static/index.html
    index_html = (COMPONENT_DIR / "static" / "index.html").read_text(encoding="utf-8")
    assert "Content-Security-Policy" in index_html
    assert "default-src 'self'" in index_html

    # Constitutional invariants check
    expected_invariants = {
        "advisory_only": True,
        "clinical_action_authorized": False,
        "cure_claim": False,
        "wet_lab_validation_required": True,
        "sentience_claimed": False,
        "zoe_clone_claimed": False,
        "l5_agi_qualified": False,
        "brand_identity": "Creative Intelligence",
        "ai_branding_on_zoe": False,
    }
    for k, v in expected_invariants.items():
        assert orch.CONSTITUTIONAL_INVARIANTS[k] == v

    # Secret isolation even when GEMINI_API_KEY is set in server environment
    monkeypatch.setenv("GEMINI_API_KEY", "AIzaSuperSecretServerOnlyKey99999")
    monkeypatch.setenv("ZOE_STUDIO_MOCK", "1")
    app = orch.create_app(orch.StudioConfig())
    with TestClient(app) as client:
        for ep in ("/api/config", "/api/health"):
            resp = client.get(ep)
            assert resp.status_code == 200
            raw = resp.text
            assert "AIzaSuperSecretServerOnlyKey99999" not in raw
            assert "GEMINI_API_KEY" not in raw
            assert "api_key" not in resp.json()
            assert resp.json()["constitutional"]["advisory_only"] is True
            assert resp.json()["constitutional"]["clinical_action_authorized"] is False
