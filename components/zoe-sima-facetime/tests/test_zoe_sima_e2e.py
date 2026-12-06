"""Loopback uvicorn HTTP, WebSocket, and headless Chrome Playwright E2E tests."""

from __future__ import annotations

import asyncio
import base64
import io
import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Iterator

import httpx
import pytest
import websockets
from PIL import Image
from playwright.sync_api import sync_playwright

COMPONENT_DIR = Path(__file__).resolve().parents[1]
if str(COMPONENT_DIR) not in sys.path:
    sys.path.insert(0, str(COMPONENT_DIR))

CHROME_BIN = "/usr/bin/google-chrome"


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _make_jpeg_b64(width: int = 320, height: int = 180) -> str:
    img = Image.new("RGB", (width, height), (14, 72, 82))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=80)
    return base64.b64encode(buf.getvalue()).decode("ascii")


@pytest.fixture(scope="module")
def studio_server_url() -> Iterator[str]:
    port = _find_free_port()
    env = os.environ.copy()
    env["GEMINI_API_KEY"] = ""
    env["ZOE_STUDIO_MOCK"] = "1"
    env["ZOE_GENIE_MOCK_FPS"] = "8.0"
    env["ZOE_SIMA_TICK_HZ"] = "6.0"
    env["ZOE_GENIE_SOFT_HANDOFF_SEC"] = "60.0"
    env["ZOE_GENIE_IDLE_SLEEP_SEC"] = "60.0"

    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "zoe_sima_orchestrator:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--log-level",
            "warning",
        ],
        cwd=str(COMPONENT_DIR),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    base_url = f"http://127.0.0.1:{port}"
    deadline = time.monotonic() + 15.0
    ready = False
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            out, err = proc.communicate()
            raise RuntimeError(f"uvicorn exited early: {out.decode()} {err.decode()}")
        try:
            r = httpx.get(f"{base_url}/api/health", timeout=0.5)
            if r.status_code == 200:
                ready = True
                break
        except Exception:
            time.sleep(0.1)

    if not ready:
        proc.terminate()
        proc.wait(timeout=5)
        raise RuntimeError("Timed out waiting for loopback uvicorn server")

    try:
        yield base_url
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=3)


# ---------------------------------------------------------------------------
# 1. Loopback HTTP Serving, Config Hygiene & Path-Traversal Rejection
# ---------------------------------------------------------------------------

def test_http_routes_and_security_boundaries(studio_server_url: str) -> None:
    with httpx.Client(base_url=studio_server_url, timeout=5.0) as client:
        r_idx = client.get("/")
        assert r_idx.status_code == 200
        assert "text/html" in r_idx.headers["content-type"]
        html = r_idx.text
        assert "Content-Security-Policy" in html
        assert "/studio_app.js" in html
        assert "cdn." not in html.lower()
        assert "generativelanguage.googleapis.com" not in html.lower()
        assert "\u2014" not in html

        r_css = client.get("/styles.css")
        assert r_css.status_code == 200
        assert "text/css" in r_css.headers["content-type"]

        r_ts_js = client.get("/zoe_facetime_client.js")
        assert r_ts_js.status_code == 200
        assert "javascript" in r_ts_js.headers["content-type"]
        assert "ZoeFaceTimeStudioClient" in r_ts_js.text

        r_app_js = client.get("/studio_app.js")
        assert r_app_js.status_code == 200
        assert "javascript" in r_app_js.headers["content-type"]

        for asset in ("/assets/atelier_world.jpg", "/assets/studio_rest.jpg"):
            r_img = client.get(asset)
            assert r_img.status_code == 200
            assert "image/jpeg" in r_img.headers["content-type"]
            assert r_img.content[:3] == b"\xff\xd8\xff"

        # Path traversal and non-allowlisted extensions must be rejected
        for bad_path in (
            "/assets/../zoe_sima_orchestrator.py",
            "/assets/%2e%2e/zoe_sima_orchestrator.py",
            "/assets/not_allowed.txt",
        ):
            r_bad = client.get(bad_path)
            assert r_bad.status_code in (403, 404)

        r_health = client.get("/api/health")
        assert r_health.status_code == 200
        health = r_health.json()
        assert health["status"] == "ok"
        assert health["mode"] == "mock"
        assert health["cloud_cost_usd"] == 0.0
        assert health["constitutional"]["advisory_only"] is True
        assert health["constitutional"]["clinical_action_authorized"] is False

        r_cfg = client.get("/api/config")
        assert r_cfg.status_code == 200
        cfg = r_cfg.json()
        assert cfg["mode"] == "mock"
        assert cfg["live_model"] == "gemini-4-live"
        assert cfg["sima_motor_model"] == "gemini-3.5-flash-lite"
        assert cfg["genie_model"] == "genie-4"
        assert cfg["omni_model"] == "gemini-omni-1.2-flash"
        assert "GEMINI_API_KEY" not in r_cfg.text
        assert len(cfg["landmarks"]) >= 3


# ---------------------------------------------------------------------------
# 2. Real Loopback WebSocket /ws/zoe-studio Full Flow
# ---------------------------------------------------------------------------

def test_websocket_end_to_end_flows(studio_server_url: str) -> None:
    ws_url = studio_server_url.replace("http://", "ws://") + "/ws/zoe-studio"
    valid_keys = {
        "key_w", "key_a", "key_s", "key_d",
        "arrow_up", "arrow_down", "arrow_left", "arrow_right",
    }

    async def _recv_until(ws: Any, predicate: Any, timeout: float = 8.0) -> list[dict[str, Any]]:
        collected: list[dict[str, Any]] = []
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            remaining = max(0.05, deadline - time.monotonic())
            raw = await asyncio.wait_for(ws.recv(), timeout=remaining)
            msg = json.loads(raw)
            collected.append(msg)
            if predicate(collected, msg):
                return collected
        raise AssertionError(f"Timed out waiting for WS predicate; got={[m.get('type') for m in collected]}")

    async def _run() -> None:
        async with websockets.connect(ws_url) as ws:
            ready = json.loads(await asyncio.wait_for(ws.recv(), timeout=5.0))
            assert ready["type"] == "ready"
            assert ready["gear"] == "rest_omni"
            assert ready["mode"] == "mock"
            assert ready["cloud_cost_usd"] == 0.0

            # Seed anchor + Guided Vision LOW -> HIGH
            await ws.send(json.dumps({"type": "seed_anchor", "jpeg_b64": _make_jpeg_b64()}))
            await ws.send(json.dumps({
                "type": "guided_frame",
                "jpeg_b64": _make_jpeg_b64(),
                "is_locked": False,
            }))
            pkts_low = await _recv_until(
                ws, lambda _all, m: m.get("type") == "telemetry" and m.get("resolution") == "LOW_64"
            )
            assert pkts_low[-1]["cloud_cost_usd"] == 0.0

            await ws.send(json.dumps({
                "type": "guided_frame",
                "jpeg_b64": _make_jpeg_b64(),
                "is_locked": True,
            }))
            await _recv_until(
                ws, lambda _all, m: m.get("type") == "telemetry" and m.get("resolution") == "HIGH_256"
            )

            # CRI ASK scenario ("offcenter") and ANSWER scenario ("center_spine")
            await ws.send(json.dumps({"type": "trigger_scenario", "scenario": "offcenter"}))
            pkts_ask = await _recv_until(
                ws,
                lambda all_m, _m: any(
                    x.get("type") == "telemetry" and x.get("cri_gate") == "ASK" for x in all_m
                ) and any(x.get("type") == "zoe_dialogue" for x in all_m),
            )
            assert any(x.get("type") == "zoe_dialogue" for x in pkts_ask)

            await ws.send(json.dumps({"type": "trigger_scenario", "scenario": "center_spine"}))
            await _recv_until(
                ws,
                lambda _all, m: m.get("type") == "telemetry"
                and m.get("resolution") == "HIGH_256"
                and m.get("cri_gate") == "ANSWER",
            )

            # Sketch path -> Genie burst + Foley + SIMA telemetry + arrival
            await ws.send(json.dumps({
                "type": "sketch_path",
                "points": [[0.35, 0.68], [0.58, 0.54], [0.84, 0.42]],
                "goal": "Walk along the sketch toward the rain-speckled studio window.",
            }))
            pkts_genie = await _recv_until(
                ws,
                lambda all_m, _m: (
                    any(x.get("type") == "gear_transition" and x.get("gear") == "genie_burst" for x in all_m)
                    and any(x.get("type") == "genie_frame" for x in all_m)
                    and any(x.get("type") == "genie_foley_pcm" for x in all_m)
                    and any(x.get("type") == "sima_motor_telemetry" for x in all_m)
                    and any(x.get("type") == "sima_arrived" for x in all_m)
                ),
                timeout=10.0,
            )
            motor_evts = [x for x in pkts_genie if x.get("type") == "sima_motor_telemetry"]
            assert all(e["input"] in valid_keys for e in motor_evts)

            # Manual key + user_text + complete_genie
            await ws.send(json.dumps({"type": "manual_key", "input": "key_w", "is_down": True}))
            await ws.send(json.dumps({"type": "manual_key", "input": "key_w", "is_down": False}))
            await ws.send(json.dumps({"type": "user_text", "text": "What do you notice by the window?"}))
            await _recv_until(ws, lambda _all, m: m.get("type") == "zoe_dialogue")

            await ws.send(json.dumps({"type": "complete_genie"}))
            await _recv_until(
                ws,
                lambda _all, m: m.get("type") == "gear_transition" and m.get("gear") == "rest_omni",
            )

            # 75s soft handoff scenario
            await ws.send(json.dumps({"type": "trigger_scenario", "scenario": "handoff_75s"}))
            await _recv_until(
                ws,
                lambda all_m, _m: (
                    any(x.get("type") == "soft_handoff" for x in all_m)
                    and any(x.get("type") == "gear_transition" and x.get("gear") == "rest_omni" for x in all_m)
                ),
            )

    asyncio.run(_run())


# ---------------------------------------------------------------------------
# 3. Headless Chrome Playwright Browser E2E Verification
# ---------------------------------------------------------------------------

def test_playwright_headless_chrome_studio_e2e(studio_server_url: str) -> None:
    if not Path(CHROME_BIN).exists():
        pytest.skip(f"Chrome binary not found at {CHROME_BIN}")

    console_errors: list[str] = []
    page_errors: list[str] = []
    external_requests: list[str] = []

    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=CHROME_BIN,
            headless=True,
            args=["--no-sandbox", "--disable-gpu"],
        )
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()

        def _on_console(msg: Any) -> None:
            if msg.type == "error":
                console_errors.append(msg.text)

        def _on_request(req: Any) -> None:
            url = req.url
            if not (
                url.startswith(studio_server_url)
                or url.startswith(studio_server_url.replace("http://", "ws://"))
                or url.startswith("data:")
                or url.startswith("blob:")
            ):
                external_requests.append(url)

        page.on("console", _on_console)
        page.on("pageerror", lambda exc: page_errors.append(str(exc)))
        page.on("request", _on_request)

        page.goto(studio_server_url, wait_until="networkidle")

        # Verify zero external CDN script/link tags and strict DOM structure
        cdn_tags = page.evaluate(
            """() => {
                const bad = [];
                for (const el of document.querySelectorAll('script[src], link[href]')) {
                    const u = el.getAttribute('src') || el.getAttribute('href') || '';
                    if (/^https?:\\/\\//i.test(u) && !u.startsWith(window.location.origin)) {
                        bad.push(u);
                    }
                }
                return bad;
            }"""
        )
        assert cdn_tags == []

        for selector in ("#genieWorldCanvas", "#sketchOverlayCanvas", "#tokenChart", "#chatStream"):
            assert page.locator(selector).count() == 1

        # Wait for WS ready status
        page.wait_for_function(
            """() => {
                const el = document.querySelector('#apiStatusLabel');
                return el && /mock|\\$0\\.00/i.test(el.textContent || '');
            }""",
            timeout=5000,
        )

        # Gear buttons: Guided Vision -> Genie Burst -> Rest Omni
        page.click("#modeGuidedBtn")
        page.wait_for_function(
            """() => /guided/i.test(document.querySelector('#activeGearText')?.textContent || '')""",
            timeout=5000,
        )
        page.click("#modeGenieBtn")
        page.wait_for_function(
            """() => {
                const c = document.querySelector('#genieWorldCanvas');
                return c && getComputedStyle(c).opacity === '1';
            }""",
            timeout=5000,
        )
        page.click("#modeRestBtn")
        page.wait_for_function(
            """() => {
                const c = document.querySelector('#genieWorldCanvas');
                return c && getComputedStyle(c).opacity === '0';
            }""",
            timeout=5000,
        )

        # All 4 scenario buttons
        page.click('[data-scenario="offcenter"]')
        page.wait_for_function(
            """() => /ASK/i.test(document.querySelector('#hudCriChip')?.textContent || '')""",
            timeout=5000,
        )

        page.click('[data-scenario="center_spine"]')
        page.wait_for_function(
            """() => /256|HIGH/i.test(document.querySelector('#hudResolutionChip')?.textContent || '')""",
            timeout=5000,
        )

        page.click('[data-scenario="sima_window"]')
        page.wait_for_function(
            """() => {
                const c = document.querySelector('#genieWorldCanvas');
                return c && getComputedStyle(c).opacity === '1';
            }""",
            timeout=6000,
        )

        page.click('[data-scenario="handoff_75s"]')
        page.wait_for_function(
            """() => {
                const c = document.querySelector('#genieWorldCanvas');
                return c && getComputedStyle(c).opacity === '0';
            }""",
            timeout=6000,
        )

        # Toggle SIMA sketch mode and draw stroke on #sketchOverlayCanvas
        page.click("#sketchToggleBtn")
        box = page.locator("#sketchOverlayCanvas").bounding_box()
        assert box is not None and box["width"] > 100 and box["height"] > 100
        page.mouse.move(box["x"] + box["width"] * 0.25, box["y"] + box["height"] * 0.65)
        page.mouse.down()
        page.mouse.move(box["x"] + box["width"] * 0.55, box["y"] + box["height"] * 0.50, steps=6)
        page.mouse.move(box["x"] + box["width"] * 0.78, box["y"] + box["height"] * 0.42, steps=6)
        page.mouse.up()

        page.wait_for_function(
            """() => {
                const c = document.querySelector('#genieWorldCanvas');
                return c && getComputedStyle(c).opacity === '1';
            }""",
            timeout=6000,
        )

        # WASD keyboard + steer button
        page.keyboard.press("KeyW")
        page.click('[data-move="right"]')

        # Chat turn submission
        before_msgs = page.locator("#chatStream > div").count()
        page.fill("#chatInput", "Can we inspect the titanium spine together?")
        page.click('#chatForm button[type="submit"]')
        page.wait_for_function(
            """(prev) => document.querySelectorAll('#chatStream > div').length > prev""",
            arg=before_msgs,
            timeout=5000,
        )

        # Complete Genie button crossfade back to rest_omni
        page.click("#completeGenieBtn")
        page.wait_for_function(
            """() => {
                const c = document.querySelector('#genieWorldCanvas');
                return c && getComputedStyle(c).opacity === '0';
            }""",
            timeout=5000,
        )

        browser.close()

    assert external_requests == [], f"Unexpected external requests: {external_requests}"
    assert console_errors == [], f"Browser console errors: {console_errors}"
    assert page_errors == [], f"Uncaught page errors: {page_errors}"
