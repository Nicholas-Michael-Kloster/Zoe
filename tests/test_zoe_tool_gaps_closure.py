#!/usr/bin/env python3
"""Comprehensive automated verification for closing Zoe Desktop Tool Gaps 1 through 5.

Covers:
  - Gap 1: Model Readiness Wizard (GET /api/models/wizard, CLI --model-wizard, zero secrets)
  - Gap 2: Pixel 7 ADB allowlisted forwarder (`setup_pixel_forward`), package/tunnel inspection,
           NextOS / Ablation loopback health, and fail-closed KevlarToolGate (403 / 0 subprocesses)
  - Gap 3: Opt-in lazy `pyscard` PC/SC hardware APDU transport for Tiny Zoe Q0.15
           (honest no-reader fallback AND mocked live PC/SC SELECT AID + INS 0x02 round-trip)
  - Gap 4: Rust `libzoe_edge_core.so` FFI parity (< 1e-12), SHA-256-verified
           `StaticMetacogCalibrator` default loading + tamper rejection, and portable package bundling
  - Gap 5: Guided Vision `64 -> 256` loupe (`POST /api/zoe/vision/step` with Theorem 14 sharpness,
           EMA hazard FPS, and 75s `genie-4` idle auto-teardown), `POST /api/models/embed`
           (Matryoshka vectors + INT8 Soroban recall), and `POST /api/models/tdc-predict`
           (TxGemma-2B advisory screening with honest `weights_missing` and zero fabricated predictions).
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import urllib.error
import urllib.request
import zipfile

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
DESKTOP_DIR = REPO_ROOT / "desktop"
if str(DESKTOP_DIR) not in sys.path:
    sys.path.insert(0, str(DESKTOP_DIR))

import build_desktop_packages as bdp  # noqa: E402
import zoe_desktop as zd  # noqa: E402
import zoe_gap_bridges as zgb  # noqa: E402
import zoe_unified_brain as zub  # noqa: E402


# ---------------------------------------------------------------------------
# Gap 1: Model Readiness Wizard
# ---------------------------------------------------------------------------


def test_gap1_model_wizard_endpoint_and_cli_no_secrets(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ZOE_STACK_NO_SPAWN", "1")
    fake_tok = "-".join(("mock", "oai", "do_not_leak", "1234567890"))
    monkeypatch.setenv("OPENAI_API_KEY", fake_tok)
    status, plan = zd.handle_models_wizard({"probe": ["0"]})
    assert status == 200
    assert plan["contract"] == "zoe-model-wizard/v1"
    assert plan["offline_default_cost_usd"] == 0.0
    assert plan["cloud_cost_usd"] == 0.0
    assert plan["network_calls_made"] == 0
    assert plan["total_models"] == 31
    assert plan["ready_count"] >= 4
    rendered = zgb.format_model_wizard_text(plan)
    assert fake_tok not in rendered
    assert fake_tok not in json.dumps(plan)
    rec_ids = [item["id"] for item in plan["recommended_first_pulls"]]
    assert "medgemma-2-e4b" in rec_ids or plan["missing_count"] == 0
    # Verify CLI --model-wizard --json exits 0 cleanly
    proc = subprocess.run(
        [sys.executable, str(DESKTOP_DIR / "zoe_desktop.py"), "--model-wizard", "--json"],
        shell=False,
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    assert proc.returncode == 0
    cli_doc = json.loads(proc.stdout)
    assert cli_doc["contract"] == "zoe-model-wizard/v1"


# ---------------------------------------------------------------------------
# Gap 2: Pixel 7 ADB Forwarder + Package/Tunnel Inspection + KevlarToolGate
# ---------------------------------------------------------------------------


def test_gap2_setup_pixel_forward_dry_run_and_kevlar_fail_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[list[str]] = []

    def _forbid_run(*args, **kwargs):  # type: ignore[no-untyped-def]
        calls.append(list(args))
        raise AssertionError("Subprocess must not execute when KevlarToolGate blocks or dry_run=True")

    monkeypatch.setattr(zgb.subprocess, "run", _forbid_run)

    # 1. Fail-closed KevlarToolGate block (b_tau == 0) => 403 ABSTAIN and zero subprocess calls
    st_blk, body_blk = zd.handle_devices_action(
        {"action": "setup_pixel_forward", "dry_run": False, "b_tau": 0},
        repo_root=REPO_ROOT,
    )
    assert st_blk == 403
    assert body_blk["blocked"] is True
    assert body_blk["scanner_state"] == "ABSTAIN"
    assert len(calls) == 0

    # 2. Dry-run returns exact allowlisted commands without running adb
    st_dry, body_dry = zd.handle_devices_action(
        {"action": "setup_pixel_forward", "dry_run": True},
        repo_root=REPO_ROOT,
    )
    assert st_dry == 200
    assert body_dry["ok"] is True
    fr = body_dry["forward_result"]
    assert fr["executed"] is False
    assert any("forward tcp:8779 tcp:8765" in c for c in fr["planned_commands"])
    assert any("reverse tcp:8778 tcp:8778" in c for c in fr["planned_commands"])
    assert len(calls) == 0


def test_gap2_inspect_pixel_packages_and_tunnels_mocked(monkeypatch: pytest.MonkeyPatch) -> None:
    def _fake_adb(adb_bin: str, args: list[str], timeout_s: float = 1.5) -> tuple[bool, str, str]:
        if "packages" in args:
            return True, "package:research.zoetic.zoe\npackage:com.zoe.aza.terminal\npackage:com.android.shell\n", ""
        if "forward" in args:
            return True, "2A111FDH200CZY tcp:8779 tcp:8765\n", ""
        if "reverse" in args:
            return True, "UsbFfs tcp:8778 tcp:8778\n", ""
        return False, "", "unexpected"

    monkeypatch.setattr(zgb, "_run_adb_bounded", _fake_adb)
    monkeypatch.setattr(
        zgb,
        "probe_nextos_and_ablation_health",
        lambda timeout_s=0.35: {
            "nextos_local_port": 8779,
            "nextos_health": {"reachable": True, "status_code": 200},
            "ws_ablate_url": "ws://127.0.0.1:8779/ws/ablate",
            "ablation_bridge_health": {"reachable": False, "status_code": None},
        },
    )
    info = zgb.inspect_pixel_packages_and_tunnels("/usr/local/bin/adb", "2A111FDH200CZY")
    assert info["zoe_beta_installed"] is True
    assert info["aza_terminal_installed"] is True
    assert "research.zoetic.zoe" in info["installed_zoe_packages"]
    assert "com.zoe.aza.terminal" in info["installed_zoe_packages"]
    assert info["adb_forwards"] == ["2A111FDH200CZY tcp:8779 tcp:8765"]
    assert info["nextos_health"]["reachable"] is True


# ---------------------------------------------------------------------------
# Gap 3: Opt-In Lazy pyscard Hardware APDU Transport for Tiny Zoe
# ---------------------------------------------------------------------------


def test_gap3_tiny_zoe_hardware_apdu_fallback_and_mocked_card_roundtrip() -> None:
    # 1. No physical reader attached => honest fallback preserving Q0.15 witness parity
    res_no_reader = zub.run_tiny_zoe_witness(
        [0.70, 0.20, 0.08, 0.02],
        tau=0.05,
        source="laptop",
        repo_root=REPO_ROOT,
        hardware_apdu=True,
        readers_fn=lambda: [],
    )
    assert res_no_reader["hardware_apdu_requested"] is True
    assert res_no_reader["hardware_apdu_used"] is False
    assert res_no_reader["transport_mode"] == "simulated_fallback_no_reader"
    assert res_no_reader["accessible"] == 3
    assert res_no_reader["float64_accessible"] == 3
    assert "carrier" in res_no_reader["honest_boundary"].lower()

    # 2. Mocked PC/SC smart card returning SELECT AID 9000 + Q0.15 INS 0x02 response
    class _FakeConn:
        def __init__(self) -> None:
            self.transmitted: list[bytes] = []
            self.disconnected = False

        def connect(self) -> None:
            return None

        def disconnect(self) -> None:
            self.disconnected = True

        def transmit(self, apdu: list[int]) -> tuple[list[int], int, int]:
            raw = bytes(apdu)
            self.transmitted.append(raw)
            if raw == zgb.TINY_ZOE_SELECT_APDU:
                return [], 0x90, 0x00
            # Return accessible=3, comp=1, vocab=4, q_tau=1638 (0x0666)
            payload = (
                (3).to_bytes(2, "big")
                + (1).to_bytes(2, "big")
                + (4).to_bytes(2, "big")
                + (1638).to_bytes(2, "big")
            )
            return list(payload), 0x90, 0x00

    fake_conn = _FakeConn()

    class _FakeReader:
        def __str__(self) -> str:
            return "Mock ACS ACR122U PICC Reader 00 00"

        def createConnection(self) -> _FakeConn:
            return fake_conn

    res_hw = zub.run_tiny_zoe_witness(
        [0.70, 0.20, 0.08, 0.02],
        tau=0.05,
        source="laptop",
        repo_root=REPO_ROOT,
        hardware_apdu=True,
        readers_fn=lambda: [_FakeReader()],
    )
    assert res_hw["hardware_apdu_used"] is True
    assert res_hw["transport_mode"] == "pcsc_hardware_apdu"
    assert res_hw["reader_name"] == "Mock ACS ACR122U PICC Reader 00 00"
    assert res_hw["accessible"] == 3
    assert res_hw["float64_accessible"] == 3
    assert res_hw["status_word"] == "9000"
    assert fake_conn.disconnected is True
    assert len(fake_conn.transmitted) == 2
    assert fake_conn.transmitted[0] == zgb.TINY_ZOE_SELECT_APDU


# ---------------------------------------------------------------------------
# Gap 4: Rust Edge Core Parity, SHA-256 Calibration Artifact, & Portable Bundling
# ---------------------------------------------------------------------------


def test_gap4_rust_ffi_parity_calibration_tamper_rejection_and_bundle(tmp_path: Path) -> None:
    # 1. Rust vs Python token resonance parity (< 1e-12)
    eb_live = zub.EdgeKernelBridge()
    eb_py = zub.EdgeKernelBridge(lib_path=tmp_path / "missing.so")
    val_live = eb_live.token_resonance(6.8, 0.25, 0.9, 0.5)
    val_py = eb_py.token_resonance(6.8, 0.25, 0.9, 0.5)
    assert abs(val_live - val_py) < 1e-12

    # 2. Default SHA-256-verified calibration artifact loads cleanly
    cal = zub.StaticMetacogCalibrator()
    assert cal.calibration_verified is True
    assert cal.calibration_source == "verified_v1_json"
    assert isinstance(cal.calibration_sha256, str) and len(cal.calibration_sha256) == 64
    assert cal.predict_calibrated(fok=0.92, jol=0.94, aux=0.88) > cal.predict_calibrated(fok=0.10, jol=0.12, aux=0.15)

    # 3. Tampered calibration artifact is rejected fail-closed
    src_cal = REPO_ROOT / "components" / "Zoe-Autonomy" / "src" / "zoe_autonomy" / "shims" / "metacog_calibration.v1.json"
    tampered_doc = json.loads(src_cal.read_text(encoding="utf-8"))
    tampered_doc["decision_threshold"] = 0.9999
    tampered_path = tmp_path / "tampered_cal.json"
    tampered_path.write_text(json.dumps(tampered_doc), encoding="utf-8")
    with pytest.raises(ValueError, match="SHA-256"):
        zub.StaticMetacogCalibrator(artifact_path=tampered_path)

    # 4. Portable Linux/Windows/macOS archives bundle zoe_gap_bridges.py & metacog_calibration.v1.json
    stage = tmp_path / "stage"
    out = tmp_path / "dist"
    stage.mkdir()
    out.mkdir()
    linux_tgz = bdp.build_linux_package(REPO_ROOT, stage, out)
    win_zip = bdp.build_windows_package(REPO_ROOT, stage, out)
    mac_zip = bdp.build_macos_package(REPO_ROOT, stage, out)

    with tarfile.open(linux_tgz, "r:gz") as tf:
        names = set(tf.getnames())
        assert "ZoeDesktop/zoe_gap_bridges.py" in names
        assert "ZoeDesktop/metacog_calibration.v1.json" in names
    with zipfile.ZipFile(win_zip, "r") as zf:
        names = set(zf.namelist())
        assert "ZoeDesktop/zoe_gap_bridges.py" in names
        assert "ZoeDesktop/metacog_calibration.v1.json" in names
    with zipfile.ZipFile(mac_zip, "r") as zf:
        names = set(zf.namelist())
        assert "ZoeDesktop-macOS/Zoe.app/Contents/Resources/desktop/zoe_gap_bridges.py" in names
        assert "ZoeDesktop-macOS/Zoe.app/Contents/Resources/desktop/metacog_calibration.v1.json" in names


# ---------------------------------------------------------------------------
# Gap 5: Guided Vision 64->256, Embed + Soroban Recall, & TxGemma-2B TDC
# ---------------------------------------------------------------------------


def test_gap5_guided_vision_embed_tdc_and_loopback_http_routes() -> None:
    # 1. Guided Vision: blurred/off-center stays LOW_64; centered sharp checkerboard opens HIGH_256; 75s idle tears down
    flat_blur = [[128, 128, 128, 128] for _ in range(4)]
    sharp_checker = [[255 if (r + c) % 2 == 0 else 0 for c in range(8)] for r in range(8)]

    st1, d1 = zd.handle_vision_step({"center": [0.5, 0.5], "frame_luma": flat_blur, "hazard_score": 0.0, "reset": True})
    assert st1 == 200 and d1["mode"] == "LOW_64" and d1["token_budget"] == 64

    st2, d2 = zd.handle_vision_step({"center": [0.1, 0.1], "frame_luma": sharp_checker, "hazard_score": 0.5})
    assert st2 == 200 and d2["centered"] is False and d2["mode"] == "LOW_64"

    st3, d3 = zd.handle_vision_step({"center": [0.5, 0.5], "frame_luma": sharp_checker, "hazard_score": 0.9})
    assert st3 == 200 and d3["centered"] is True and d3["mode"] == "HIGH_256" and d3["token_budget"] == 256
    assert d3["fps_hz"] > d1["fps_hz"]

    st4, d4 = zd.handle_vision_step({"center": [0.5, 0.5], "sharpness_m2": 0.8, "idle_elapsed_sec": 75.0})
    assert st4 == 200 and d4["world_session_active"] is False and d4["teardown_reason"] == "idle_timeout_75s"
    assert d4["mode"] == "LOW_64"

    # 2. Loopback HTTP live check on all 4 new endpoints
    obs_dir = REPO_ROOT / "mobile" / "android" / "app" / "src" / "main" / "assets" / "dorothy_brain_observatory"
    server, base = zd.start_local_server(DESKTOP_DIR, obs_dir, port=0)
    try:
        # GET /api/models/wizard
        with urllib.request.urlopen(base + "/api/models/wizard?probe=0", timeout=5) as resp:
            wiz = json.loads(resp.read().decode("utf-8"))
            assert resp.status == 200 and wiz["contract"] == "zoe-model-wizard/v1"

        # POST /api/models/embed
        req_emb = urllib.request.Request(
            base + "/api/models/embed",
            data=json.dumps(
                {
                    "texts": ["glioblastoma microvascular proliferation", "quantum dot spectral optics"],
                    "dim": 64,
                    "store_soroban": True,
                    "query_text": "glioblastoma proliferation",
                }
            ).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req_emb, timeout=5) as resp:
            emb = json.loads(resp.read().decode("utf-8"))
            assert resp.status == 200 and emb["contract"] == "zoe-models-embed/v1"
            assert emb["count"] == 2 and emb["soroban_stored"] == 2
            assert emb["soroban_matches"][0]["key"].startswith("glioblastoma")

        # POST /api/models/tdc-predict
        req_tdc = urllib.request.Request(
            base + "/api/models/tdc-predict",
            data=json.dumps({"smiles": "CC(=O)Oc1ccccc1C(=O)O", "task": "bbb_martins"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req_tdc, timeout=5) as resp:
            tdc = json.loads(resp.read().decode("utf-8"))
            assert resp.status == 200 and tdc["contract"] == "zoe-models-tdc-predict/v1"
            assert tdc["executed"] is False and tdc["prediction"] is None
            assert tdc["descriptors"]["heavy_atom_count"] == 13
            assert tdc["safety_invariants"]["advisory_only"] is True
            assert tdc["safety_invariants"]["clinical_action_authorized"] is False

        # POST /api/zoe/vision/step
        req_vis = urllib.request.Request(
            base + "/api/zoe/vision/step",
            data=json.dumps({"center": [0.5, 0.5], "sharpness_m2": 0.82, "hazard_score": 0.6, "reset": True}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req_vis, timeout=5) as resp:
            vis = json.loads(resp.read().decode("utf-8"))
            assert resp.status == 200 and vis["mode"] == "HIGH_256" and vis["token_budget"] == 256

        # Invalid SMILES returns 400 cleanly
        req_bad = urllib.request.Request(
            base + "/api/models/tdc-predict",
            data=json.dumps({"smiles": "bad smiles; rm -rf /", "task": "bbb_martins"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with pytest.raises(urllib.error.HTTPError) as exc_info:
            urllib.request.urlopen(req_bad, timeout=5)
        assert exc_info.value.code == 400
    finally:
        server.shutdown()
        server.server_close()
