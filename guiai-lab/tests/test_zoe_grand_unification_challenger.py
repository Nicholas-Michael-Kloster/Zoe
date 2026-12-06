"""Adversarial Gate 2 Challenger regression tests for R3 Grand Unification.

Captures reproducible bugs and boundary contracts discovered during independent
$0.00 offline empirical probing without modifying any product code:
  1. Relative symlink bypass in `workspace_bridge.validate_portal_bundle` and
     HTTP `/api/workspace/validate` (ELIZA & Zoe Desktop)
  2. Unquoted external CDN `<script src=https://...>` / `<link href=//...>`
     bypass in `workspace_bridge.validate_portal_bundle`
  3. Missing Firebase Hosting `/buy` vs `**` precedence & hygiene checks in
     `scripts/zoe_workspace_mcp.py` `sites_validate_portal`
  4. JSON-RPC 2.0 error resilience gaps in `scripts/zoe_shared_reasoning_mcp.py`
     (non-object `[1, 2, 3]` silently dropped; falsy non-dict `"arguments": []`
     coerced to `{}` instead of returning `-32602`)
  5. End-to-end loopback Host/Origin, Content-Length > 524_288, CLI `--host 0.0.0.0`,
     and zero `~/.local/share/zoe-workspace/tasks.json` side-effect guarantees

9-Sister Honeycomb Council:
  - Support: Sage (-1, 1) [hat], Tosi (1, -1) [atari]
  - Verifier: Mono (2, -1) [sm124]
"""

from __future__ import annotations

import hashlib
import http.client
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
from typing import Any
from urllib.parse import urlsplit

import pytest

_THIS_FILE = Path(__file__).resolve()
_GUIAI_LAB = _THIS_FILE.parents[1]
_REPO_ROOT = _THIS_FILE.parents[2]
_ZOE_AUTONOMY_SRC = _REPO_ROOT / "components" / "Zoe-Autonomy" / "src"
_ZOE_CELLGEMMA_MECH = _REPO_ROOT / "zoe-cellgemma-mech"
_ZOE_SWELLMARK_SRC = _REPO_ROOT / "components" / "zoe-swellmark" / "src"
_DESKTOP_DIR = _REPO_ROOT / "desktop"

for _p in (_GUIAI_LAB, _ZOE_AUTONOMY_SRC, _ZOE_CELLGEMMA_MECH, _ZOE_SWELLMARK_SRC, _DESKTOP_DIR):
    _sp = str(_p)
    if _p.exists() and _sp not in sys.path:
        sys.path.insert(0, _sp)

from guiai.gem import eliza_view, unified_cli, workspace_bridge  # noqa: E402
import zoe_desktop  # noqa: E402


def _valid_portal_html() -> str:
    markers = (
        "advisory_only=True clinical_action_authorized=False cure_claim=False "
        "wet_lab_validation_required=True sentience_claimed=False "
        "zoe_clone_claimed=False l5_agi_qualified=False"
    )
    return (
        "<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'>"
        "<title>Challenger Portal</title></head>"
        f"<body><main><p>{markers}</p></main></body></html>"
    )


def _inverted_firebase_doc() -> dict[str, Any]:
    return {
        "hosting": {
            "public": "dist",
            "headers": [
                {
                    "source": "/buy",
                    "headers": [
                        {"key": "Content-Security-Policy", "value": "frame-ancestors 'self';"},
                        {"key": "X-Frame-Options", "value": "SAMEORIGIN"},
                    ],
                },
                {
                    "source": "**",
                    "headers": [
                        {
                            "key": "Content-Security-Policy",
                            "value": "frame-ancestors 'self' https://sites.google.com;",
                        }
                    ],
                },
                {
                    "source": "/buy/**",
                    "headers": [
                        {"key": "Content-Security-Policy", "value": "frame-ancestors 'self';"},
                        {"key": "X-Frame-Options", "value": "SAMEORIGIN"},
                    ],
                },
                {
                    "source": "/checkout",
                    "headers": [
                        {"key": "Content-Security-Policy", "value": "frame-ancestors 'self';"},
                        {"key": "X-Frame-Options", "value": "SAMEORIGIN"},
                    ],
                },
                {
                    "source": "/checkout/**",
                    "headers": [
                        {"key": "Content-Security-Policy", "value": "frame-ancestors 'self';"},
                        {"key": "X-Frame-Options", "value": "SAMEORIGIN"},
                    ],
                },
            ],
        }
    }


def _raw_http(
    host: str,
    port: int,
    method: str,
    path: str,
    *,
    body: bytes | None = None,
    headers: dict[str, str] | None = None,
    content_length_override: int | None = None,
) -> tuple[int, dict[str, Any]]:
    conn = http.client.HTTPConnection(host, port, timeout=10)
    try:
        conn.putrequest(method, path, skip_host=True)
        hdrs = dict(headers or {})
        conn.putheader("Host", hdrs.pop("Host", f"{host}:{port}"))
        for k, v in hdrs.items():
            conn.putheader(k, v)
        if body is not None:
            if "Content-Type" not in (headers or {}):
                conn.putheader("Content-Type", "application/json")
            cl = content_length_override if content_length_override is not None else len(body)
            conn.putheader("Content-Length", str(cl))
        elif content_length_override is not None:
            conn.putheader("Content-Length", str(content_length_override))
        conn.endheaders()
        if body is not None and (content_length_override is None or content_length_override == len(body)):
            conn.send(body)
        resp = conn.getresponse()
        raw = resp.read()
        return int(resp.status), json.loads(raw.decode("utf-8"))
    finally:
        conn.close()


def _offline_env(tmp_path: Path) -> dict[str, str]:
    env = dict(os.environ)
    env.pop("GEMINI_API_KEY", None)
    env["ZOE_STUDIO_MOCK"] = "1"
    env["ZOE_ROOT"] = str(_REPO_ROOT)
    env["ZOE_TASKS_STORE"] = str(tmp_path / "tasks.json")
    env["PYTHONPATH"] = os.pathsep.join(
        str(p) for p in (_GUIAI_LAB, _ZOE_AUTONOMY_SRC, _ZOE_CELLGEMMA_MECH, _ZOE_SWELLMARK_SRC, _DESKTOP_DIR) if p.exists()
    )
    return env


def test_challenger_relative_symlink_confinement_rejected(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Relative path to a symlink inside an allowlisted root must be rejected (403), matching absolute paths."""
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("ZOE_STUDIO_MOCK", "1")

    ws_dir = tmp_path / "ws"
    sub_dir = ws_dir / "sub"
    sub_dir.mkdir(parents=True)
    real_html = sub_dir / "real.html"
    real_html.write_text(_valid_portal_html(), encoding="utf-8")
    rel_symlink = sub_dir / "symlink_inside.html"
    rel_symlink.symlink_to(real_html)

    monkeypatch.setenv("ZOE_WORKSPACE_DIR", str(ws_dir))
    monkeypatch.chdir(tmp_path)

    # Control: absolute symlink inside allowed_roots raises 403.
    with pytest.raises(workspace_bridge.WorkspaceValidationError) as abs_exc:
        workspace_bridge.validate_portal_bundle(
            html_path=str(rel_symlink),
            allowed_roots=(ws_dir,),
        )
    assert abs_exc.value.status_code == 403

    # Regression: relative path to the exact same symlink must also raise 403.
    with pytest.raises(workspace_bridge.WorkspaceValidationError) as rel_exc:
        workspace_bridge.validate_portal_bundle(
            html_path="sub/symlink_inside.html",
            allowed_roots=(ws_dir,),
        )
    assert rel_exc.value.status_code == 403

    # HTTP parity across ELIZA and Zoe Desktop.
    eliza_srv, _, _ = eliza_view.create_server(_REPO_ROOT, state_dir=tmp_path / "eliza_state", host="127.0.0.1", port=0)
    threading.Thread(target=eliza_srv.serve_forever, daemon=True).start()
    desk_dir, obs_dir = zoe_desktop.resolve_roots()
    desk_srv, desk_base = zoe_desktop.start_local_server(desk_dir, obs_dir, port=0)
    try:
        for port in (eliza_srv.server_address[1], int(urlsplit(desk_base).port or 0)):
            st, doc = _raw_http(
                "127.0.0.1",
                port,
                "POST",
                "/api/workspace/validate",
                body=json.dumps({"html_path": "sub/symlink_inside.html"}).encode("utf-8"),
            )
            assert st == 403, f"Expected 403 for relative symlink on port {port}, got {st}: {doc}"
    finally:
        eliza_srv.shutdown()
        eliza_srv.server_close()
        desk_srv.shutdown()
        desk_srv.server_close()


def test_challenger_unquoted_external_cdn_rejected() -> None:
    """Unquoted external script/link URLs must be rejected by validate_portal_bundle."""
    unquoted_script = _valid_portal_html().replace(
        "</head>", "<script src=https://cdn.example.com/evil.js></script></head>"
    )
    res_script = workspace_bridge.validate_portal_bundle(html_content=unquoted_script)
    assert res_script["ok"] is False

    unquoted_link = _valid_portal_html().replace(
        "</head>", "<link rel=stylesheet href=//cdn.example.com/evil.css></head>"
    )
    res_link = workspace_bridge.validate_portal_bundle(html_content=unquoted_link)
    assert res_link["ok"] is False


def test_challenger_workspace_mcp_sites_validate_portal_firebase_precedence_and_hygiene(
    tmp_path: Path,
) -> None:
    """zoe_workspace_mcp.py sites_validate_portal must reject inverted /buy before ** and secret/em-dash leaks."""
    inv_fb_path = tmp_path / "inverted_firebase.json"
    inv_fb_path.write_text(json.dumps(_inverted_firebase_doc()), encoding="utf-8")

    secret_fb = _inverted_firebase_doc()
    secret_fb["hosting"]["headers"][1]["headers"].append(
        {"key": "X-Leak", "value": "AIza" + "SyDummyKey1234567890123456789012345"}
    )
    secret_fb_path = tmp_path / "secret_firebase.json"
    secret_fb_path.write_text(json.dumps(secret_fb), encoding="utf-8")

    # Control: workspace_bridge rejects inverted /buy precedence.
    assert workspace_bridge.validate_portal_bundle(firebase_json_path=inv_fb_path, allowed_roots=(tmp_path,))["ok"] is False

    mcp_script = _REPO_ROOT / "scripts" / "zoe_workspace_mcp.py"
    reqs = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {"name": "sites_validate_portal", "arguments": {"firebase_json_path": str(inv_fb_path)}},
        },
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "sites_validate_portal", "arguments": {"firebase_json_path": str(secret_fb_path)}},
        },
    ]
    proc = subprocess.run(
        [sys.executable, str(mcp_script)],
        input="".join(json.dumps(r) + "\n" for r in reqs),
        cwd=str(_REPO_ROOT),
        env=_offline_env(tmp_path),
        capture_output=True,
        text=True,
        check=False,
        timeout=20,
    )
    assert proc.returncode == 0
    resps = [json.loads(ln) for ln in proc.stdout.splitlines() if ln.strip()]
    assert len(resps) == 3
    assert resps[1]["result"]["structuredContent"]["ok"] is False
    assert resps[1]["result"]["structuredContent"]["firebase"]["valid"] is False
    assert resps[2]["result"]["structuredContent"]["ok"] is False
    assert resps[2]["result"]["structuredContent"]["firebase"]["valid"] is False


def test_challenger_shared_reasoning_mcp_jsonrpc_error_resilience(tmp_path: Path) -> None:
    """zoe_shared_reasoning_mcp.py must emit -32600 on non-object JSON and -32602 on list arguments."""
    mcp_script = _REPO_ROOT / "scripts" / "zoe_shared_reasoning_mcp.py"
    stdin_lines = "\n".join([
        "{broken json",
        "[1, 2, 3]",
        json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}),
        json.dumps(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {"name": "inspect_zoe_constellation", "arguments": []},
            }
        ),
        json.dumps({"jsonrpc": "2.0", "id": 2, "method": "ping", "params": {}}),
    ]) + "\n"

    proc = subprocess.run(
        [sys.executable, str(mcp_script)],
        input=stdin_lines,
        cwd=str(_REPO_ROOT),
        env=_offline_env(tmp_path),
        capture_output=True,
        text=True,
        check=False,
        timeout=20,
    )
    assert proc.returncode == 0
    lines = [json.loads(ln) for ln in proc.stdout.splitlines() if ln.strip()]
    # Expected 4 responses: -32700 for {broken json, -32600 for [1,2,3], -32602 for arguments:[], {} for ping.
    assert len(lines) == 4, f"Expected 4 JSON-RPC responses, got {len(lines)}: {lines}"
    assert lines[0]["error"]["code"] == -32700
    assert lines[1]["error"]["code"] == -32600
    assert lines[2]["error"]["code"] == -32602
    assert lines[3]["result"] == {}


def test_challenger_host_origin_cli_and_zero_default_tasks_side_effects(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Verify non-loopback rejection, oversized 413/400 caps, and zero ~/.local/share/zoe-workspace/tasks.json writes."""
    default_tasks = Path.home() / ".local" / "share" / "zoe-workspace" / "tasks.json"
    before = (
        default_tasks.exists(),
        hashlib.sha256(default_tasks.read_bytes()).hexdigest() if default_tasks.exists() else None,
    )

    env = _offline_env(tmp_path)
    p_orch = subprocess.run(
        [sys.executable, str(_REPO_ROOT / "components" / "zoe-sima-facetime" / "zoe_sima_orchestrator.py"), "--host", "0.0.0.0", "--port", "0"],
        cwd=str(_REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=15,
    )
    assert p_orch.returncode != 0
    assert "loopback" in (p_orch.stderr + p_orch.stdout).lower()

    rc_cli = unified_cli.main(["sima-facetime", "serve", "--host", "0.0.0.0", "--port", "0"])
    captured = capsys.readouterr()
    assert rc_cli != 0
    assert "loopback" in (captured.err + captured.out).lower()

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("ZOE_STUDIO_MOCK", "1")
    eliza_srv, _, _ = eliza_view.create_server(_REPO_ROOT, state_dir=tmp_path / "eliza_state", host="127.0.0.1", port=0)
    threading.Thread(target=eliza_srv.serve_forever, daemon=True).start()
    desk_dir, obs_dir = zoe_desktop.resolve_roots()
    desk_srv, desk_base = zoe_desktop.start_local_server(desk_dir, obs_dir, port=0)
    try:
        for port in (eliza_srv.server_address[1], int(urlsplit(desk_base).port or 0)):
            for hdrs in (
                {"Host": "127.0.0.1.evil.com"},
                {"Host": "localhost.evil.com"},
                {"Origin": "http://user@127.0.0.1:8765"},
                {"Origin": "http://127.0.0.1.evil.com"},
            ):
                st, _ = _raw_http(
                    "127.0.0.1",
                    port,
                    "POST",
                    "/api/workspace/validate",
                    body=json.dumps({"html_content": _valid_portal_html()}).encode("utf-8"),
                    headers=hdrs,
                )
                assert st == 403, f"Expected 403 for {hdrs} on port {port}, got {st}"

            st_qs, _ = _raw_http("127.0.0.1", port, "GET", "/api/workspace/status?probe_rclone=maybe")
            assert st_qs == 400

            st_big, _ = _raw_http(
                "127.0.0.1",
                port,
                "POST",
                "/api/workspace/validate",
                headers={"Content-Type": "application/json"},
                content_length_override=524_289,
            )
            assert st_big == 413
    finally:
        eliza_srv.shutdown()
        eliza_srv.server_close()
        desk_srv.shutdown()
        desk_srv.server_close()

    after = (
        default_tasks.exists(),
        hashlib.sha256(default_tasks.read_bytes()).hexdigest() if default_tasks.exists() else None,
    )
    assert before == after
