"""Unit tests for M2/M3 Singularity Web Cockpit, Launcher, Audit, and CLI."""

from __future__ import annotations

import io
import json
import sys
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.dont_write_bytecode = True

from zoe_singularity.audit import run_doctor, run_verify
from zoe_singularity.cli import main as cli_main
from zoe_singularity.constitution import scan_text_for_prohibited_claims
from zoe_singularity.discovery import build_snapshot, normalize_snapshot_for_wire
from zoe_singularity.launcher import (
    LaunchValidationError,
    UnknownLaunchTargetError,
    execute_launch,
    list_launch_targets,
)
from zoe_singularity.server import create_app, validate_bind_address
from zoe_singularity.ui import render_cockpit_html


def test_validate_bind_address_enforces_loopback() -> None:
    assert validate_bind_address("127.0.0.1", 8790) == ("127.0.0.1", 8790)
    assert validate_bind_address("localhost", 8000) == ("localhost", 8000)
    assert validate_bind_address("::1", 8791) == ("::1", 8791)

    for bad_host in ("0.0.0.0", "8.8.8.8", "192.168.1.10", "example.com"):
        with pytest.raises(ValueError):
            validate_bind_address(bad_host, 8790)

    for bad_port in (-1, 0, 65536, 99999):
        with pytest.raises(ValueError):
            validate_bind_address("127.0.0.1", bad_port)


def test_launcher_catalog_and_injection_guards() -> None:
    catalog = list_launch_targets()
    assert catalog["count"] == 27
    res = execute_launch("master-hq", dry_run=True)
    assert res["ok"] is True
    assert res["dry_run"] is True
    assert res["constitutional_metadata"]["external_actions"] == 0

    neuro = execute_launch("neuro-suite", dry_run=True)
    assert "-B" in neuro["command"]
    assert neuro["env"]["PYTHONDONTWRITEBYTECODE"] == "1"

    with pytest.raises(LaunchValidationError):
        execute_launch("master-hq; id", dry_run=True)

    with pytest.raises(UnknownLaunchTargetError):
        execute_launch("does-not-exist", dry_run=True)


def test_doctor_and_verify_self_audits() -> None:
    doc = run_doctor()
    assert doc["passed"] is True
    assert doc["constitutional_metadata"]["sentience_claimed"] is False

    ver = run_verify()
    assert ver["passed"] is True
    assert ver["violations"] == []


def test_ui_html_renderer_zero_cdn_and_grounded() -> None:
    wire = normalize_snapshot_for_wire(build_snapshot(probe_live=False))
    html = render_cockpit_html(wire)
    assert "<!DOCTYPE html>" in html
    assert "<svg" in html
    assert "Nicholas Michael Kloster, March 6, 2026" in html
    assert scan_text_for_prohibited_claims(html) == []


def test_fastapi_in_process_endpoints() -> None:
    app = create_app(snapshot_provider=lambda: build_snapshot(probe_live=False))
    client = TestClient(app)

    r_root = client.get("/")
    assert r_root.status_code == 200
    assert "text/html" in r_root.headers["content-type"]

    for ep in (
        "/api/health",
        "/api/constitution",
        "/api/snapshot",
        "/api/rooms",
        "/api/workstreams",
        "/api/pages",
        "/api/decks",
        "/api/units",
    ):
        resp = client.get(ep)
        assert resp.status_code == 200
        body = resp.json()
        assert body["constitutional_metadata"]["sentience_claimed"] is False

    r_launch = client.post("/api/launch", json={"target_id": "master-hq", "dry_run": True})
    assert r_launch.status_code == 200
    assert r_launch.json()["ok"] is True

    r_trav = client.get("/view/local", params={"path": "../../etc/passwd"})
    assert r_trav.status_code == 403


def test_cli_json_and_error_handling() -> None:
    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = cli_main(["status", "--no-probe", "--json"])
    assert rc == 0
    parsed = json.loads(buf.getvalue())
    assert len(parsed["rooms"]) == 6

    err_buf = io.StringIO()
    with redirect_stderr(err_buf):
        rc_bad = cli_main(["unknown-subcommand"])
    assert rc_bad != 0
