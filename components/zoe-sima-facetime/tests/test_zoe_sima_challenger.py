"""Adversarial Gate 2 challenger probes and regression tests for zoe-sima-facetime."""

from __future__ import annotations

import asyncio
import base64
import io
import json
import os
import random
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from PIL import Image

COMPONENT_DIR = Path(__file__).resolve().parents[1]
if str(COMPONENT_DIR) not in sys.path:
    sys.path.insert(0, str(COMPONENT_DIR))

import zoe_sima_mock as mock_mod  # noqa: E402
import zoe_sima_orchestrator as orch  # noqa: E402

TSC_FALLBACK = Path(
    "/home/cowboy/.nvm/versions/node/v24.16.0/lib/node_modules/n8n/node_modules/typescript/bin/tsc"
)


def _make_jpeg_bytes(width: int = 128, height: int = 72) -> bytes:
    img = Image.new("RGB", (width, height), (14, 72, 82))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=80)
    return buf.getvalue()


def _make_high_entropy_png_bytes(width: int = 1920, height: int = 1080) -> bytes:
    rng = random.Random(42)
    img = Image.new("RGB", (width, height))
    px = img.load()
    for y in range(0, height, 4):
        for x in range(0, width, 4):
            val = (rng.randrange(256), rng.randrange(256), rng.randrange(256))
            for dy in range(min(4, height - y)):
                for dx in range(min(4, width - x)):
                    px[x + dx, y + dy] = val
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


# ---------------------------------------------------------------------------
# 1. Concurrency & Race Probes
# ---------------------------------------------------------------------------


def test_challenger_rapid_ws_gear_and_control_race(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("ZOE_STUDIO_MOCK", "1")
    monkeypatch.setenv("ZOE_GENIE_MOCK_FPS", "24.0")
    monkeypatch.setenv("ZOE_SIMA_TICK_HZ", "20.0")
    monkeypatch.setenv("ZOE_GENIE_SOFT_HANDOFF_SEC", "60.0")
    monkeypatch.setenv("ZOE_GENIE_IDLE_SLEEP_SEC", "60.0")

    created_conns: list[mock_mod.MockGenieConnection] = []
    orig_connect = mock_mod.MockInteractionsAPI.connect

    def spy_connect(self: mock_mod.MockInteractionsAPI, interaction_id: str) -> Any:
        cm = orig_connect(self, interaction_id)
        created_conns.append(self.connections[-1])
        return cm

    monkeypatch.setattr(mock_mod.MockInteractionsAPI, "connect", spy_connect)

    app = orch.create_app(orch.StudioConfig())
    with TestClient(app) as client:
        with client.websocket_connect("/ws/zoe-studio") as ws:
            assert ws.receive_json()["type"] == "ready"
            for i in range(6):
                ws.send_json({"type": "set_gear", "target_gear": "genie_burst", "goal": f"goal_{i}"})
                ws.send_json({
                    "type": "sketch_path",
                    "points": [[0.25, 0.25], [0.75, 0.75]],
                    "goal": f"sketch_{i}",
                })
                ws.send_json({"type": "set_gear", "target_gear": "guided_vision", "goal": f"gv_{i}"})
                ws.send_json({"type": "complete_genie"})
                ws.send_json({"type": "reset_session"})

            ws.send_json({"type": "user_text", "text": "status check after rapid race"})
            errors: list[dict[str, Any]] = []
            got_reply = False
            for _ in range(350):
                msg = ws.receive_json()
                if msg.get("type") == "error":
                    errors.append(msg)
                if msg.get("type") == "zoe_dialogue" and "Kore" in msg.get("text", ""):
                    got_reply = True
                    break
            assert got_reply
            assert errors == []

    assert len(created_conns) >= 6
    for conn in created_conns:
        assert conn.completed is True
        assert conn.complete_calls == 1


def test_challenger_concurrent_switch_gear_and_watchdog_race(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ZOE_GENIE_SOFT_HANDOFF_SEC", "0.10")
    monkeypatch.setenv("ZOE_GENIE_IDLE_SLEEP_SEC", "0.07")
    monkeypatch.setenv("ZOE_GENIE_MOCK_FPS", "24.0")

    async def _run() -> None:
        cfg = orch.StudioConfig()
        client = mock_mod.MockGenAIClient(genie_fps=24.0)

        class _DummyWS:
            def __init__(self) -> None:
                self.events: list[dict[str, Any]] = []

            async def send_text(self, text: str) -> None:
                self.events.append(json.loads(text))

        ws = _DummyWS()
        bridge = orch.ZoeMindfulBridgeSession(ws=ws, client=client, cfg=cfg, mode="mock")  # type: ignore[arg-type]
        bridge._sima = orch.ZoeSimaMotorController(client, cfg)
        bridge._genie = orch.GenieWorldSession(
            client=client,
            cfg=cfg,
            on_video_frame=bridge._handle_genie_frame,
            on_foley_pcm=bridge._handle_genie_foley,
            on_soft_handoff=bridge._handle_genie_soft_handoff,
        )

        await asyncio.gather(
            bridge._switch_gear(orch.StudioGear.GENIE_BURST, "goal A"),
            bridge._switch_gear(orch.StudioGear.GUIDED_VISION, "goal B"),
            bridge._switch_gear(orch.StudioGear.GENIE_BURST, "goal C"),
            bridge._switch_gear(orch.StudioGear.GENIE_BURST, "goal D"),
        )
        await asyncio.sleep(0.28)
        await bridge._stop_sima_and_genie("test_cleanup")

        conns = client.aio.interactions.connections
        assert len(conns) >= 1
        for conn in conns:
            assert conn.completed is True
            assert conn.complete_calls == 1

    asyncio.run(_run())


# ---------------------------------------------------------------------------
# 2. Genie 4 Billing Teardown Invariants & Stuck-Key Regression
# ---------------------------------------------------------------------------


def test_challenger_genie_billing_teardown_all_paths(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("ZOE_STUDIO_MOCK", "1")
    monkeypatch.setenv("ZOE_GENIE_MOCK_FPS", "12.0")

    created_conns: list[mock_mod.MockGenieConnection] = []
    orig_connect = mock_mod.MockInteractionsAPI.connect

    def spy_connect(self: mock_mod.MockInteractionsAPI, interaction_id: str) -> Any:
        cm = orig_connect(self, interaction_id)
        created_conns.append(self.connections[-1])
        return cm

    monkeypatch.setattr(mock_mod.MockInteractionsAPI, "connect", spy_connect)

    # Path A: 75s coherence watchdog
    monkeypatch.setenv("ZOE_GENIE_SOFT_HANDOFF_SEC", "0.14")
    monkeypatch.setenv("ZOE_GENIE_IDLE_SLEEP_SEC", "5.0")
    app_a = orch.create_app(orch.StudioConfig())
    with TestClient(app_a) as client:
        with client.websocket_connect("/ws/zoe-studio") as ws:
            assert ws.receive_json()["type"] == "ready"
            ws.send_json({"type": "set_gear", "target_gear": "genie_burst", "goal": "75s probe"})
            got_handoff = False
            for _ in range(40):
                msg = ws.receive_json()
                if msg.get("type") == "soft_handoff" and "75s" in msg.get("reason", ""):
                    got_handoff = True
                    break
            assert got_handoff
    assert len(created_conns) == 1
    assert created_conns[-1].completed is True and created_conns[-1].complete_calls == 1

    # Path B: idle auto-sleep watchdog
    monkeypatch.setenv("ZOE_GENIE_SOFT_HANDOFF_SEC", "5.0")
    monkeypatch.setenv("ZOE_GENIE_IDLE_SLEEP_SEC", "0.14")
    app_b = orch.create_app(orch.StudioConfig())
    with TestClient(app_b) as client:
        with client.websocket_connect("/ws/zoe-studio") as ws:
            assert ws.receive_json()["type"] == "ready"
            ws.send_json({"type": "set_gear", "target_gear": "genie_burst", "goal": "idle probe"})
            got_idle = False
            for _ in range(40):
                msg = ws.receive_json()
                if msg.get("type") == "soft_handoff" and "idle" in msg.get("reason", ""):
                    got_idle = True
                    break
            assert got_idle
    assert len(created_conns) == 2
    assert created_conns[-1].completed is True and created_conns[-1].complete_calls == 1

    # Paths C, D, E: complete_genie, reset_session, and abrupt disconnect
    monkeypatch.setenv("ZOE_GENIE_SOFT_HANDOFF_SEC", "60.0")
    monkeypatch.setenv("ZOE_GENIE_IDLE_SLEEP_SEC", "60.0")
    app_cde = orch.create_app(orch.StudioConfig())
    with TestClient(app_cde) as client:
        with client.websocket_connect("/ws/zoe-studio") as ws:
            assert ws.receive_json()["type"] == "ready"

            # C: complete_genie
            ws.send_json({"type": "set_gear", "target_gear": "genie_burst", "goal": "complete probe"})
            for _ in range(10):
                m = ws.receive_json()
                if m.get("type") == "gear_transition" and m.get("gear") == "genie_burst":
                    break
            ws.send_json({"type": "complete_genie"})
            for _ in range(20):
                m = ws.receive_json()
                if m.get("type") == "gear_transition" and m.get("gear") == "rest_omni":
                    break

            # D: reset_session while in genie_burst
            ws.send_json({"type": "set_gear", "target_gear": "genie_burst", "goal": "reset probe"})
            for _ in range(10):
                m = ws.receive_json()
                if m.get("type") == "gear_transition" and m.get("gear") == "genie_burst":
                    break
            ws.send_json({"type": "reset_session"})
            got_reset_rest = False
            for _ in range(25):
                m = ws.receive_json()
                if m.get("type") == "gear_transition" and m.get("gear") == "rest_omni":
                    got_reset_rest = True
                    break
            assert got_reset_rest

        # E: abrupt disconnect while in genie_burst
        with client.websocket_connect("/ws/zoe-studio") as ws:
            assert ws.receive_json()["type"] == "ready"
            ws.send_json({"type": "set_gear", "target_gear": "genie_burst", "goal": "disconnect probe"})
            for _ in range(10):
                m = ws.receive_json()
                if m.get("type") == "gear_transition" and m.get("gear") == "genie_burst":
                    break

        assert client.get("/api/health").json()["active_sessions"] == 0

    assert len(created_conns) == 5
    for conn in created_conns:
        assert conn.completed is True
        assert conn.complete_calls == 1


def test_challenger_manual_key_released_on_complete_genie(monkeypatch: pytest.MonkeyPatch) -> None:
    """Regression: held manual_key must not leak across complete_genie into the next burst."""
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("ZOE_STUDIO_MOCK", "1")
    monkeypatch.setenv("ZOE_GENIE_MOCK_FPS", "20.0")
    monkeypatch.setenv("ZOE_GENIE_SOFT_HANDOFF_SEC", "60.0")
    monkeypatch.setenv("ZOE_GENIE_IDLE_SLEEP_SEC", "60.0")

    app = orch.create_app(orch.StudioConfig())
    with TestClient(app) as client:
        with client.websocket_connect("/ws/zoe-studio") as ws:
            assert ws.receive_json()["type"] == "ready"

            ws.send_json({"type": "set_gear", "target_gear": "genie_burst", "goal": "key press"})
            for _ in range(10):
                m = ws.receive_json()
                if m.get("type") == "gear_transition" and m.get("gear") == "genie_burst":
                    break

            ws.send_json({"type": "manual_key", "input": "key_w", "is_down": True})
            ws.send_json({"type": "complete_genie"})
            for _ in range(25):
                m = ws.receive_json()
                if m.get("type") == "gear_transition" and m.get("gear") == "rest_omni":
                    break

            ws.send_json({"type": "set_gear", "target_gear": "genie_burst", "goal": ""})
            cam_ys: list[float] = []
            for _ in range(40):
                m = ws.receive_json()
                if m.get("type") == "genie_frame" and isinstance(m.get("cam_y"), (int, float)):
                    cam_ys.append(float(m["cam_y"]))
                    if len(cam_ys) >= 4:
                        break
            ws.send_json({"type": "complete_genie"})

    assert len(cam_ys) >= 4
    assert len(set(cam_ys)) == 1, f"Stuck manual_key leaked across complete_genie: cam_y={cam_ys}"


# ---------------------------------------------------------------------------
# 3. Boundary, Corrupted Input, Traversal & Rebuild Parity Probes
# ---------------------------------------------------------------------------


def test_challenger_seed_anchor_high_entropy_and_corrupted_images(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # 1) High-entropy 1920x1080 image must compress below 48 KB
    noisy_png = _make_high_entropy_png_bytes(1920, 1080)
    b64_seed = orch.compress_seed_image_under_48kb(noisy_png, max_bytes=49152)
    decoded = base64.b64decode(b64_seed, validate=True)
    assert len(decoded) <= 49152

    # 2) Corrupted bytes, truncated JPEG, and DecompressionBomb over WS must emit error & stay alive
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("ZOE_STUDIO_MOCK", "1")
    app = orch.create_app(orch.StudioConfig())

    old_max = Image.MAX_IMAGE_PIXELS
    Image.MAX_IMAGE_PIXELS = None
    try:
        bomb = Image.new("RGB", (14000, 14000), (12, 34, 56))
        bomb_buf = io.BytesIO()
        bomb.save(bomb_buf, format="PNG")
        bomb_bytes = bomb_buf.getvalue()
    finally:
        Image.MAX_IMAGE_PIXELS = old_max

    valid_jpg = _make_jpeg_bytes(128, 72)

    with TestClient(app) as client:
        with client.websocket_connect("/ws/zoe-studio") as ws:
            assert ws.receive_json()["type"] == "ready"

            for payload in (
                {"type": "seed_anchor", "jpeg_b64": base64.b64encode(b"not_an_image").decode("ascii")},
                {"type": "seed_anchor", "jpeg_b64": base64.b64encode(valid_jpg[:20]).decode("ascii")},
                {"type": "seed_anchor", "jpeg_b64": base64.b64encode(bomb_bytes).decode("ascii")},
                {"type": "seed_anchor"},
                {"type": "guided_frame"},
            ):
                ws.send_json(payload)
                err = None
                for _ in range(6):
                    m = ws.receive_json()
                    if m.get("type") == "error":
                        err = m
                        break
                assert err is not None and bool(err.get("code"))

            ws.send_json({"type": "user_text", "text": "healthy after image probes"})
            got_reply = False
            for _ in range(8):
                m = ws.receive_json()
                if m.get("type") == "zoe_dialogue":
                    got_reply = True
                    break
            assert got_reply


def test_challenger_sketch_path_and_manual_key_boundaries(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("ZOE_STUDIO_MOCK", "1")
    monkeypatch.setenv("ZOE_GENIE_SOFT_HANDOFF_SEC", "60.0")
    monkeypatch.setenv("ZOE_GENIE_IDLE_SLEEP_SEC", "60.0")

    app = orch.create_app(orch.StudioConfig())
    with TestClient(app) as client:
        with client.websocket_connect("/ws/zoe-studio") as ws:
            assert ws.receive_json()["type"] == "ready"

            invalid_sketches = [
                json.dumps({"type": "sketch_path", "points": []}),
                json.dumps({"type": "sketch_path", "points": [[0.5, 0.5]]}),
                json.dumps({"type": "sketch_path", "points": [[0.5], [0.5, 0.5]]}),
                json.dumps({"type": "sketch_path", "points": [[None, 0.5], [0.5, 0.5]]}),
                '{"type": "sketch_path", "points": [[NaN, NaN], [0.5, 0.5]]}',
            ]
            for raw in invalid_sketches:
                ws.send_text(raw)
                err = None
                for _ in range(6):
                    m = ws.receive_json()
                    if m.get("type") == "error":
                        err = m
                        break
                assert err is not None, f"Expected error for invalid sketch_path: {raw}"
                assert err.get("code") == "invalid_payload", f"Expected invalid_payload, got {err} for {raw}"

            for bad_key in ("", "space", "Escape", None, 123):
                ws.send_json({"type": "manual_key", "input": bad_key, "is_down": True})
                err = None
                for _ in range(6):
                    m = ws.receive_json()
                    if m.get("type") == "error":
                        err = m
                        break
                assert err is not None and err.get("code") == "invalid_payload"

            # Out-of-bounds sketch_path must keep camera clamped and session alive
            ws.send_json({
                "type": "sketch_path",
                "points": [[-50.0, 99.0], [100.0, -40.0]],
                "goal": "out of bounds test",
            })
            frame_msg = None
            for _ in range(15):
                m = ws.receive_json()
                if m.get("type") == "genie_frame":
                    frame_msg = m
                    break
            assert frame_msg is not None
            assert 0.15 <= float(frame_msg["cam_x"]) <= 0.85
            assert 0.20 <= float(frame_msg["cam_y"]) <= 0.80
            ws.send_json({"type": "complete_genie"})


def test_challenger_assets_path_traversal_variants(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("ZOE_STUDIO_MOCK", "1")
    app = orch.create_app(orch.StudioConfig())
    with TestClient(app) as client:
        for bad in (
            "/assets/../zoe_sima_orchestrator.py",
            "/assets/%2e%2e/zoe_sima_orchestrator.py",
            "/assets/%2e%2e%2fzoe_sima_orchestrator.py",
            "/assets/..%2fzoe_sima_orchestrator.py",
            "/assets/..%5czoe_sima_orchestrator.py",
            "/assets/.hidden.jpg",
            "/assets/subdir/atelier_world.jpg",
            "/assets/atelier_world.jpg%00.txt",
            "/assets/%2e%2e",
            "/assets/",
            "/assets/nonexistent.jpg",
        ):
            r = client.get(bad)
            assert r.status_code in (403, 404), f"Unexpected {r.status_code} for {bad}"


def test_challenger_ts_to_js_deterministic_rebuild_parity_and_tsc() -> None:
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node not found on PATH")

    ts_path = COMPONENT_DIR / "frontend" / "zoe_facetime_client.ts"
    js_path = COMPONENT_DIR / "static" / "zoe_facetime_client.js"
    app_js_path = COMPONENT_DIR / "static" / "studio_app.js"

    if TSC_FALLBACK.exists():
        tsc_res = subprocess.run(
            [
                str(TSC_FALLBACK),
                "--noEmit",
                "--strict",
                "--target",
                "ES2022",
                "--lib",
                "ES2022,DOM",
                str(ts_path),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        assert tsc_res.returncode == 0, f"tsc failed: {tsc_res.stdout}\n{tsc_res.stderr}"

    parity_script = (
        "const fs = require('node:fs');"
        "const m = require('node:module');"
        f"const ts = fs.readFileSync({json.dumps(str(ts_path))}, 'utf8');"
        f"const js = fs.readFileSync({json.dumps(str(js_path))}, 'utf8');"
        "const header = '// AUTO-GENERATED by frontend/build_client.mjs from frontend/zoe_facetime_client.ts\\n// Do not edit this file directly.\\n';"
        "const expected = header + m.stripTypeScriptTypes(ts, { mode: 'transform' });"
        "if (js !== expected) { process.exit(2); }"
    )
    res = subprocess.run([node_bin, "-e", parity_script], capture_output=True, text=True, check=False)
    assert res.returncode == 0, "static/zoe_facetime_client.js drifted from frontend/zoe_facetime_client.ts"

    for js_file in (js_path, app_js_path):
        chk = subprocess.run([node_bin, "--check", str(js_file)], capture_output=True, text=True, check=False)
        assert chk.returncode == 0, f"node --check failed for {js_file}: {chk.stderr}"


def test_challenger_favicon_no_404(monkeypatch: pytest.MonkeyPatch) -> None:
    """Regression: page load must not trigger a 404 console error on /favicon.ico."""
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("ZOE_STUDIO_MOCK", "1")
    html = (COMPONENT_DIR / "static" / "index.html").read_text(encoding="utf-8")
    has_data_icon = 'rel="icon"' in html or "rel='icon'" in html
    if not has_data_icon:
        app = orch.create_app(orch.StudioConfig())
        with TestClient(app) as client:
            resp = client.get("/favicon.ico")
            assert resp.status_code != 404, (
                "static/index.html lacks <link rel='icon'> and GET /favicon.ico returns 404"
            )
