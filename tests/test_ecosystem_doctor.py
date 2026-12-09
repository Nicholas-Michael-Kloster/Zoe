"""Unit and CLI tests for scripts/zoe_ecosystem_doctor.py (0-token read-only auditor)."""

from __future__ import annotations

import hashlib
import http.server
import json
from pathlib import Path
import struct
import subprocess
import sys
import threading

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import zoe_ecosystem_doctor as doc  # noqa: E402


def _make_elf_header(*, machine: int, bits: int = 64, little_endian: bool = True, etype: int = 3) -> bytes:
    ei_class = 2 if bits == 64 else 1
    ei_data = 1 if little_endian else 2
    ident = b"\x7fELF" + bytes([ei_class, ei_data, 1]) + b"\x00" * 9
    fmt = "<HH" if little_endian else ">HH"
    return ident + struct.pack(fmt, etype, machine) + b"\x00" * 16


def test_parse_elf_bytes_x86_64_aarch64_and_invalid() -> None:
    x64 = doc.parse_elf_bytes(_make_elf_header(machine=62, bits=64))
    assert x64["valid_elf"] is True
    assert x64["arch"] == "x86_64"
    assert x64["bits"] == 64
    assert x64["elf_type"] == "ET_DYN"

    arm64 = doc.parse_elf_bytes(_make_elf_header(machine=183, bits=64))
    assert arm64["valid_elf"] is True
    assert arm64["arch"] == "aarch64"

    bad = doc.parse_elf_bytes(b"NOT_AN_ELF_FILE_12345678")
    assert bad["valid_elf"] is False
    assert bad["arch"] is None


def test_safeconvert_zero_internet_manifest_ignores_xml_comments(tmp_path: Path) -> None:
    manifest = tmp_path / "android" / "app" / "src" / "main" / "AndroidManifest.xml"
    manifest.parent.mkdir(parents=True)
    manifest.write_text(
        """<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <!-- Intentionally zero android.permission.INTERNET permission -->
    <uses-permission android:name="android.permission.RECORD_AUDIO" />
</manifest>
""",
        encoding="utf-8",
    )
    clean = doc.audit_safeconvert_manifest(safeconvert_root=tmp_path)
    assert clean["manifest_exists"] is True
    assert clean["zero_internet_verified"] is True
    assert clean["internet_permission_found"] is False

    # Adding a real INTERNET uses-permission must fail zero_internet_verified
    manifest.write_text(
        """<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-permission android:name="android.permission.INTERNET" />
</manifest>
""",
        encoding="utf-8",
    )
    dirty = doc.audit_safeconvert_manifest(safeconvert_root=tmp_path)
    assert dirty["zero_internet_verified"] is False
    assert dirty["internet_permission_found"] is True


def test_verify_sha256_manifest_ok_mismatch_and_missing(tmp_path: Path) -> None:
    good_file = tmp_path / "alpha.txt"
    good_file.write_text("nuclide-research\n", encoding="utf-8")
    digest = hashlib.sha256(good_file.read_bytes()).hexdigest()
    manifest = tmp_path / "SHA256SUMS.test"
    manifest.write_text(f"{digest}  alpha.txt\n", encoding="utf-8")

    ok_res = doc.verify_sha256_manifest(manifest, tmp_path)
    assert ok_res["ok"] is True
    assert ok_res["verified_ok"] == 1
    assert ok_res["total"] == 1

    good_file.write_text("tampered\n", encoding="utf-8")
    bad_res = doc.verify_sha256_manifest(manifest, tmp_path)
    assert bad_res["ok"] is False
    assert bad_res["mismatched"] == ["alpha.txt"]

    manifest.write_text(f"{digest}  missing.txt\n", encoding="utf-8")
    miss_res = doc.verify_sha256_manifest(manifest, tmp_path)
    assert miss_res["ok"] is False
    assert miss_res["missing"] == ["missing.txt"]


def test_loopback_port_8767_collision_detection_with_mock_voice(monkeypatch: pytest.MonkeyPatch) -> None:
    # Simulate zoe-voice holding :8767 while other ports are offline
    monkeypatch.setattr(doc, "_tcp_port_open", lambda port, timeout: port == 8767)
    monkeypatch.setattr(
        doc,
        "_probe_loopback_http",
        lambda port, path, timeout, accept_auth_401=False: {
            "url": f"http://127.0.0.1:{port}{path}",
            "reachable": path == "/api/status",
            "status_code": 200 if path == "/api/status" else 404,
            "latency_ms": 1.2,
            "body_snippet": '{"service":"whisper-talk-bridge"}' if path == "/api/status" else "",
            "error": None if path == "/api/status" else "HTTP 404",
        },
    )
    pmap = {
        8767: {
            "pid": 12345,
            "process": "python",
            "cmdline": "/home/cowboy/zoe-voice/.venv/bin/python /home/cowboy/zoe-voice/zoe_talk_bridge.py",
        }
    }
    res = doc.audit_loopback_services(timeout=0.1, process_map=pmap)
    assert res["collision_detected"] is True
    assert len(res["port_collisions"]) == 1
    col = res["port_collisions"][0]
    assert col["port"] == 8767
    assert col["recommended_port"] == 18767
    assert "zoe-voice" in col["holder"]
    assert "--port 18767" in col["message"]


def test_adb_graceful_handling_when_missing_or_mocked(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(doc.shutil, "which", lambda _cmd: None)
    absent = doc.audit_adb_pixel(
        repo_root=tmp_path,
        aza_root=tmp_path,
        safeconvert_root=tmp_path,
        skip_adb=False,
    )
    assert absent["status"] == "adb_missing"
    assert absent["adb_available"] is False

    # Mocked connected Pixel 7 with version drift + staged pack
    (tmp_path / "mobile" / "android" / "app").mkdir(parents=True)
    (tmp_path / "mobile" / "android" / "app" / "build.gradle").write_text(
        "versionCode 21\nversionName '1.1.0'\n", encoding="utf-8"
    )
    (tmp_path / "android-app").mkdir(parents=True)
    (tmp_path / "android-app" / "AndroidManifest.xml").write_text(
        '<manifest xmlns:android="http://schemas.android.com/apk/res/android" android:versionCode="3" android:versionName="2.2.0"/>',
        encoding="utf-8",
    )
    monkeypatch.setattr(doc.shutil, "which", lambda cmd: "/usr/local/bin/adb" if cmd == "adb" else None)

    def _fake_run(argv, **kwargs):
        class _Proc:
            returncode = 0
            stderr = ""

            def __init__(self, out: str) -> None:
                self.stdout = out

        if "devices" in argv:
            return _Proc("List of devices attached\n2A111FDH200CZY device product:panther model:Pixel_7\n")
        return _Proc(
            "__PKG_ZOE__\n    versionCode=21 minSdk=26\n    versionName=1.1.0\n"
            "__PKG_AZA__\n    versionCode=6 minSdk=26\n    versionName=2.5.0\n"
            "__PKG_SAFE__\nUnable to find package: research.zoetic.safeconvert\n"
            "__PACK_STAT__\n-rw-rw---- 1 u0_a272 media_rw 105594 2026-12-09 13:15 /sdcard/Download/zoe-unified-metacog-pack.tar.gz\n"
            "__PACK_TAR__\nzoe-unified-metacog-pack/PACK_MANIFEST.sha256\nzoe-unified-metacog-pack/aza_core/native_src/zoe_edge_core.c\n"
        )

    monkeypatch.setattr(doc.subprocess, "run", _fake_run)
    connected = doc.audit_adb_pixel(
        repo_root=tmp_path,
        aza_root=tmp_path,
        safeconvert_root=tmp_path,
        skip_adb=False,
    )
    assert connected["status"] == "connected"
    assert connected["packages"]["research.zoetic.zoe"]["sync_status"] == "in_sync"
    assert connected["packages"]["com.zoe.aza.terminal"]["sync_status"] == "version_drift"
    assert connected["packages"]["research.zoetic.safeconvert"]["sync_status"] == "not_installed_on_device"
    assert connected["staged_pack"]["present"] is True
    assert connected["staged_pack"]["bytes"] == 105594
    assert connected["staged_pack"]["has_manifest_sha256"] is True


def test_cli_json_and_human_output_zero_em_dash() -> None:
    proc_json = subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / "zoe_ecosystem_doctor.py"), "--json", "--skip-adb"],
        capture_output=True,
        text=True,
        timeout=10,
        check=True,
    )
    assert "\u2014" not in proc_json.stdout
    payload = json.loads(proc_json.stdout)
    assert payload["contract"] == "zoe-ecosystem-doctor/v1"
    assert payload["organization"] == "Nuclide Research"
    assert payload["epistemic_firewall"] == "measurement != evidence != belief update != action"
    assert payload["constitutional"]["advisory_only"] is True
    assert payload["constitutional"]["clinical_action_authorized"] is False
    assert payload["constitutional"]["sentience_claimed"] is False
    assert payload["constitutional"]["tokens_used"] == 0
    assert payload["loopback"]["total_ports"] == 9
    assert payload["safeconvert_manifest"]["zero_internet_verified"] is True
    assert payload["sealed_checksums"]["all_ok"] is True

    proc_human = subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / "zoe_ecosystem_doctor.py"), "--skip-adb"],
        capture_output=True,
        text=True,
        timeout=10,
        check=True,
    )
    assert "\u2014" not in proc_human.stdout
    assert "Nuclide Research" in proc_human.stdout
    assert "measurement != evidence != belief update != action" in proc_human.stdout
