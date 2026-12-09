"""Regression tests for Wave 1-4 ecosystem tool-gap CLIs and auditors (G-01..G-14)."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys


REPO_ROOT = Path(__file__).resolve().parents[3]


def test_g12_audit_components_ci_strict_priority() -> None:
    proc = subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts" / "audit_components_ci.py"), "--strict-priority", "--json"],
        shell=False,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    data = json.loads(proc.stdout)
    assert data["ok"] is True
    assert data["priority_ready"] == data["priority_total"] == 10
    assert data["constitutional"]["advisory_only"] is True
    assert data["constitutional"]["clinical_action_authorized"] is False


def test_g14_sync_aza_metacog_bundle_verify_json() -> None:
    aza_root = Path("/home/cowboy/zoe-aza/aza-terminal")
    if not (aza_root / "aza_core").is_dir():
        return
    proc = subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts" / "sync_aza_metacog_bundle.py"), "--verify", "--json"],
        shell=False,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    data = json.loads(proc.stdout)
    assert data["ok"] is True
    elfs = data["verify"]["checks"]["elf_libraries"]
    assert elfs.get("libzoe_edge.x86_64.so") == "x86_64"
    assert elfs.get("libzoe_edge.aarch64.so") == "aarch64"


def test_g02_g03_g11_local_bin_doctors_and_avf_cli() -> None:
    doctor = Path("/home/cowboy/bin/zoe-doctor")
    if doctor.is_file():
        proc = subprocess.run(
            [str(doctor), "native", "--json"],
            shell=False,
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 0, proc.stderr
        payload = json.loads(proc.stdout)
        assert payload["results"]["native"]["ready"] is True
        assert "aarch64-unknown-linux-gnu" in payload["results"]["native"]["rust_targets"]

    mcp_doc = Path("/home/cowboy/bin/zoe-mcp-doctor")
    if mcp_doc.is_file():
        proc = subprocess.run(
            [str(mcp_doc), "--json"],
            shell=False,
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 0, proc.stdout + proc.stderr
        payload = json.loads(proc.stdout)
        assert payload["ok"] is True
        assert payload["zoe_metacognition_tools_on_disk"] == 10

    avf_cli = Path("/home/cowboy/bin/zoe-pixel-avf")
    if avf_cli.is_file():
        proc = subprocess.run(
            [str(avf_cli), "probe", "--local-direct", "--json"],
            shell=False,
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 0, proc.stdout + proc.stderr
        payload = json.loads(proc.stdout)
        assert payload["ok"] is True
        assert payload["probe"]["nextos"]["vm_rss_mb"] <= 45.0
        assert payload["constitutional"]["clinical_action_authorized"] is False
