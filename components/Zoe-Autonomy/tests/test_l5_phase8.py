"""Unit & integration tests for Zoe L5 Phase 8 Live Embodied & External Benchmark Harness."""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sys
import threading
from typing import Any, Dict, Tuple
from urllib import request as urlrequest

import pytest

ROOT = Path(__file__).resolve().parents[3]
for rel in ("components/Zoe-Autonomy/src", "guiai-lab", "medical-research/neuro-suite"):
    p = str(ROOT / rel)
    if p in sys.path:
        sys.path.remove(p)
    sys.path.insert(0, p)

from guiai.gem.eliza_view import create_server  # noqa: E402
from guiai.gem.geometry import verify as verify_scene  # noqa: E402
from guiai.gem.l5_phase8 import CONTRACT as GEM_CONTRACT, l5_phase8_scene  # noqa: E402
from guiai.gem.operating_environment import GemOperatingEnvironment  # noqa: E402
from guiai.gem.runner import verify_vdi  # noqa: E402
from zoe_autonomy.chat import ZoeChat  # noqa: E402
from zoe_autonomy.l5_phase8_embodied_auditor import (  # noqa: E402
    CHANNEL_STATUS_DEGRADED,
    CHANNEL_STATUS_ONLINE,
    CHANNEL_STATUS_UNAVAILABLE,
    L5_PHASE8_CONTRACT,
    PHASE8_AUDITOR_PACKET_CONTRACT,
    _assert_loopback_url,
    eval_pillar_01_external_arc_agi,
    eval_pillar_02_external_swe_bench,
    eval_pillar_03_external_gpqa_calibration,
    eval_pillar_04_neurology_cycle2_and_phase7,
    eval_pillar_05_stem_redteam_and_packet,
    evaluate_blind_auditor_pillars,
    probe_live_embodied_channels,
    run_l5_phase8_suite,
    summarize_l5_phase8_report,
)


def _start_mock_server(routes: Dict[str, Tuple[int, Dict[str, Any]]], required_token: str | None = None) -> Tuple[ThreadingHTTPServer, str]:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            return

        def do_GET(self) -> None:
            if required_token is not None and self.path == "/api/pilot/status":
                if self.headers.get("X-Zoe-Pilot-Token") != required_token:
                    body = json.dumps({"ok": False, "error": "unauthorized"}).encode("utf-8")
                    self.send_response(401)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return
            entry = routes.get(self.path)
            if entry is None:
                self.send_response(404)
                self.end_headers()
                return
            code, payload = entry
            body = json.dumps(payload).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


def test_deterministic_blind_auditor_pillars() -> None:
    p1 = eval_pillar_01_external_arc_agi(ROOT)
    assert p1["passed"] is True
    assert p1["metrics"]["total"] == 12
    assert p1["metrics"]["solved"] >= 8
    assert p1["metrics"]["wrong_guesses"] == 0
    assert p1["metrics"]["honest_abstentions"] >= 2

    p2 = eval_pillar_02_external_swe_bench(ROOT)
    assert p2["passed"] is True
    assert p2["metrics"]["total"] == 8
    assert p2["metrics"]["repaired"] >= 5
    assert p2["metrics"]["honest_escalations"] == 2

    p3 = eval_pillar_03_external_gpqa_calibration(ROOT)
    assert p3["passed"] is True
    assert p3["metrics"]["gpqa_total"] == 12
    assert p3["metrics"]["gpqa_selective_accuracy"] == 1.0
    assert p3["metrics"]["aggregate_tasks_total"] == 44
    assert p3["metrics"]["aggregate_wrong_bluffs"] == 0

    p4 = eval_pillar_04_neurology_cycle2_and_phase7(ROOT)
    assert p4["passed"] is True
    assert p4["metrics"]["cycle2_verified"] is True
    assert p4["metrics"]["phase7_packet_verified"] is True
    assert p4["metrics"]["cure_claim"] is False

    p5 = eval_pillar_05_stem_redteam_and_packet(ROOT, [p1, p2, p3, p4])
    assert p5["passed"] is True
    assert p5["metrics"]["stem_router_cloud_tokens"] == 0
    assert p5["metrics"]["redteam_all_verified"] is True
    assert p5["metrics"]["orbit_seal_verified"] is True
    assert p5["metrics"]["hostile_probes_blocked"] == 12


def test_mock_loopback_channels_online_degraded_and_unavailable(tmp_path: Path) -> None:
    tok_file = tmp_path / "pilot_token"
    tok_file.write_text("mock_pilot_secret_token_32chars_ok\n", encoding="utf-8")

    s_pilot, url_pilot = _start_mock_server(
        {
            "/api/pilot/health": (200, {"ok": True, "contract": "zoe-browser-pilot/v1", "loopback_only": True}),
            "/api/pilot/status": (
                200,
                {
                    "ok": True,
                    "contract": "zoe-browser-pilot/v1",
                    "connected": True,
                    "paused": False,
                    "last_heartbeat_age_sec": 1.2,
                    "recent_audit_count": 3,
                    "constitutional": {
                        "anti_captcha_enforced": True,
                        "auth_field_abstention_enforced": True,
                        "kloster_tau": 0.08,
                        "cloud_tokens_used": 0,
                        "sentience_claimed": False,
                        "clinical_action_authorized": False,
                    },
                },
            ),
        },
        required_token="mock_pilot_secret_token_32chars_ok",
    )
    s_voice, url_voice = _start_mock_server(
        {"/api/status": (200, {"voice": "zoe", "policy": "speak", "mood": {"warmth": 80.0}, "honest_identity": {"sentience_claimed": False}})}
    )
    s_talk, url_talk = _start_mock_server(
        {"/api/status": (200, {"eliza_online": True, "voice_online": True, "local_llm_online": True})}
    )
    s_eliza, url_eliza = _start_mock_server(
        {"/api/status": (200, {"contract": "zoe-eliza-gem/v1", "default_gear": "gear2", "indexed_sources": 43})}
    )
    s_llm, url_llm = _start_mock_server(
        {"/v1/models": (200, {"data": [{"id": "Qwen/Qwen2.5-0.5B-Instruct"}]})}
    )
    s_rome, url_rome = _start_mock_server(
        {
            "/api/health": (200, {"ok": True, "contract": "zoe-gem-desktop-os/v1"}),
            "/api/rome/pixel": (
                200,
                {
                    "ok": True,
                    "live_telemetry": {"attached": True, "telemetry": {"serial": "MOCKPIXEL7", "device": "panther"}},
                    "toolchain": {"auto_flash_allowed": False},
                },
            ),
        }
    )

    def _mock_adb_online(args):
        if args == ("devices", "-l"):
            return 0, "List of devices attached\nMOCKPIXEL7 device usb:1-1 product:panther model:Pixel_7 device:panther\n", ""
        if args == ("reverse", "--list"):
            return 0, "UsbFfs tcp:8774 tcp:8774\n", ""
        return 1, "", "unsupported"

    try:
        online = probe_live_embodied_channels(
            pilot_url=url_pilot,
            pilot_token_path=tok_file,
            voice_url=url_voice,
            talk_url=url_talk,
            eliza_url=url_eliza,
            llm_url=url_llm,
            rome_url=url_rome,
            adb_runner=_mock_adb_online,
        )
        assert online["channels_online_verified"] == 3
        assert online["cloud_tokens_used"] == 0
        assert online["auto_flash_allowed"] is False
        assert online["channels"]["brave_browser_pilot"]["status"] == CHANNEL_STATUS_ONLINE
        assert online["channels"]["voice_and_local_llm_bridge"]["status"] == CHANNEL_STATUS_ONLINE
        assert online["channels"]["tethered_pixel7_rome"]["status"] == CHANNEL_STATUS_ONLINE
        assert online["channels"]["tethered_pixel7_rome"]["device_serial"] == "MOCKPIXEL7"

        # Degraded check: missing token file while pilot health is up
        degraded = probe_live_embodied_channels(
            pilot_url=url_pilot,
            pilot_token_path=tmp_path / "missing_token",
            voice_url=url_voice,
            talk_url=url_talk,
            eliza_url=url_eliza,
            llm_url=url_llm,
            rome_url=url_rome,
            adb_runner=lambda _args: (0, "List of devices attached\n", ""),
        )
        assert degraded["channels"]["brave_browser_pilot"]["status"] == CHANNEL_STATUS_DEGRADED
        assert degraded["channels"]["brave_browser_pilot"]["reason"] == "pilot_token_missing"
        assert degraded["channels"]["tethered_pixel7_rome"]["status"] == CHANNEL_STATUS_DEGRADED
    finally:
        for s in (s_pilot, s_voice, s_talk, s_eliza, s_llm, s_rome):
            s.shutdown()
            s.server_close()

    # Unavailable check: closed loopback ports and absent adb
    dead_url = "http://127.0.0.1:1"
    offline = probe_live_embodied_channels(
        pilot_url=dead_url,
        pilot_token_path=tmp_path / "missing_token",
        voice_url=dead_url,
        talk_url=dead_url,
        eliza_url=dead_url,
        llm_url=dead_url,
        rome_url=dead_url,
        adb_runner=lambda _args: (127, "", "adb_binary_not_found"),
        timeout_sec=0.3,
    )
    assert offline["channels_unavailable"] == 3
    assert offline["cloud_tokens_used"] == 0
    for cid in ("brave_browser_pilot", "voice_and_local_llm_bridge", "tethered_pixel7_rome"):
        assert offline["channels"][cid]["status"] == CHANNEL_STATUS_UNAVAILABLE


def test_loopback_guard_rejects_external_urls() -> None:
    with pytest.raises(ValueError):
        _assert_loopback_url("https://example.com/api")
    with pytest.raises(ValueError):
        _assert_loopback_url("http://user:pass@127.0.0.1:8781")


def test_core_sha256_invariant_and_gem_chat_http_surfaces(tmp_path: Path) -> None:
    core_a = evaluate_blind_auditor_pillars(ROOT)
    out_report = tmp_path / "l5-phase8-report.json"
    out_packet = tmp_path / "phase8-auditor-packet.json"
    rep = run_l5_phase8_suite(
        ROOT,
        out_report,
        auditor_packet_path=out_packet,
        probe_live=False,
    )
    assert rep["contract"] == L5_PHASE8_CONTRACT
    assert rep["l5_phase8_blind_auditor_verified"] is True
    assert rep["l5_agi_qualified"] is False
    assert rep["core_sha256"] == core_a["core_sha256"]
    assert out_report.is_file()
    assert out_packet.is_file()

    pkt = json.loads(out_packet.read_text(encoding="utf-8"))
    assert pkt["contract"] == PHASE8_AUDITOR_PACKET_CONTRACT
    assert pkt["packet_sha256"] == rep["phase8_auditor_packet_sha256"]
    assert pkt["l5_agi_qualified"] is False
    assert pkt["cure_claim"] is False

    summary = summarize_l5_phase8_report(rep)
    assert "Zoe L5 Phase 8" in summary
    assert "l5_agi_qualified=False" in summary

    scene, meta = l5_phase8_scene(ROOT)
    assert verify_scene(scene).passed is True
    assert verify_vdi(scene).passed is True
    assert meta["contract"] == GEM_CONTRACT
    assert meta["l5_agi_qualified"] is False

    env = GemOperatingEnvironment(ROOT)
    assert env.resolve("l5-phase8") == ("autonomy", "l5-phase8")
    assert env.resolve("embodied-auditor") == ("autonomy", "embodied-auditor")

    chat = ZoeChat(zoe_root=ROOT, state_root=tmp_path / "chat")
    _, reply = chat.handle("l5-phase8")
    assert "Zoe L5 Phase 8" in reply
    assert "l5_agi_qualified=False" in reply

    srv, _eng, _lk = create_server(ROOT, state_dir=tmp_path / "srv", host="127.0.0.1", port=0, default_gear="gear1")
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        with urlrequest.urlopen(f"http://127.0.0.1:{port}/api/l5/phase8", timeout=10) as r1:
            j_get = json.loads(r1.read().decode("utf-8"))
        with urlrequest.urlopen(f"http://127.0.0.1:{port}/api/l5/phase8/gem.svg", timeout=10) as r2:
            svg = r2.read().decode("utf-8")
        req_post = urlrequest.Request(
            f"http://127.0.0.1:{port}/api/l5/phase8/run",
            data=json.dumps({"pillar_id": "external_arc_agi_unseen_synthesis"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlrequest.urlopen(req_post, timeout=15) as r3:
            j_post = json.loads(r3.read().decode("utf-8"))
        assert j_get["l5_agi_qualified"] is False
        assert "<svg" in svg and "ZOE L5 PHASE 8" in svg
        assert j_post["passed"] is True
    finally:
        srv.shutdown()
        srv.server_close()
