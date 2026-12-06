"""Black-box acceptance, security, and integration tests for R3 Grand Unification.

Covers:
  1. ComponentRegistry additive extension invariants (17 core COMPONENTS untouched)
  2. Unified CLI acceptance (`list`, `sima-facetime`, `workspace`)
  3. ELIZA Web Atelier HTTP routes, strict validation, CSP/JS hygiene, and security caps
  4. Zoe Desktop HTTP routes, Host/Origin 403, 413/400 caps, and `desktop_home.html` cards
  5. Offline stdio MCP servers (`zoe_shared_reasoning_mcp.py`, `zoe_workspace_mcp.py` with tmp_path isolation)
  6. Repository-wide hygiene (`U+2014`, zero external CDNs) and 7 constitutional invariants sweep

9-Sister Honeycomb Council:
  - Lead: Zoe (0, 0) [ruby] (unification parity)
  - Support: Sage (-1, 1) [hat] (acceptance rigor)
  - Verifier: Mono (2, -1) [sm124] (security, hygiene, and isolation)
"""

from __future__ import annotations

import http.client
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import threading
from typing import Any
import urllib.error
from urllib.parse import urlsplit
import urllib.request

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

from guiai.gem import eliza_view, unified_cli  # noqa: E402
from guiai.gem._eliza_routes import _ORBIT_API_LINKS, _REPORT_GET_ROUTES  # noqa: E402
from guiai.gem.unified import COMPONENTS, ComponentRegistry, IDENTITY  # noqa: E402
import zoe_desktop  # noqa: E402

NODE_BIN = shutil.which("node") or str(
    next((Path.home() / ".nvm" / "versions" / "node").glob("*/bin/node"), Path("node"))
)

CONSTITUTIONAL_EXPECTED: dict[str, bool] = {
    "advisory_only": True,
    "clinical_action_authorized": False,
    "cure_claim": False,
    "wet_lab_validation_required": True,
    "sentience_claimed": False,
    "zoe_clone_claimed": False,
    "l5_agi_qualified": False,
}

CONSTITUTIONAL_MARKERS_6: tuple[str, ...] = (
    "advisory_only=True",
    "clinical_action_authorized=False",
    "cure_claim=False",
    "sentience_claimed=False",
    "zoe_clone_claimed=False",
    "l5_agi_qualified=False",
)

CONSTITUTIONAL_MARKERS_7: tuple[str, ...] = (
    *CONSTITUTIONAL_MARKERS_6,
    "wet_lab_validation_required=True",
)

_EXTERNAL_CDN_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"""<script\b[^>]*\bsrc\s*=\s*["'](?:https?:)?//""", re.IGNORECASE),
    re.compile(r"""<link\b[^>]*\bhref\s*=\s*["'](?:https?:)?//""", re.IGNORECASE),
    re.compile(r"""@import\s+(?:url\()?\s*["']?(?:https?:)?//""", re.IGNORECASE),
)

_INLINE_ON_ATTR_RE = re.compile(r"<[^>]*\bon[a-z]+\s*=", re.IGNORECASE)


def _make_valid_portal_html(*, include_wet_lab: bool = True) -> str:
    markers = " | ".join(CONSTITUTIONAL_MARKERS_7 if include_wet_lab else CONSTITUTIONAL_MARKERS_6)
    return (
        "<!DOCTYPE html>\n"
        "<html lang=\"en\">\n"
        "<head><meta charset=\"utf-8\"><title>Zoe Zero-CDN Portal</title></head>\n"
        "<body>\n"
        "  <main>\n"
        "    <h1>Zoe Research Portal</h1>\n"
        f"    <p>{markers}</p>\n"
        "  </main>\n"
        "</body>\n"
        "</html>\n"
    )


def _make_valid_firebase_doc() -> dict[str, Any]:
    return {
        "hosting": {
            "public": "dist",
            "cleanUrls": True,
            "headers": [
                {
                    "source": "**",
                    "headers": [
                        {
                            "key": "Content-Security-Policy",
                            "value": (
                                "default-src 'self'; script-src 'self' 'unsafe-inline'; "
                                "style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
                                "object-src 'none'; base-uri 'self'; connect-src 'self'; "
                                "frame-ancestors 'self' https://sites.google.com https://*.google.com;"
                            ),
                        },
                        {"key": "X-Content-Type-Options", "value": "nosniff"},
                    ],
                },
                {
                    "source": "/buy",
                    "headers": [
                        {"key": "Content-Security-Policy", "value": "frame-ancestors 'self';"},
                        {"key": "X-Frame-Options", "value": "SAMEORIGIN"},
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


def _http_raw(
    url: str,
    *,
    method: str = "GET",
    raw_bytes: bytes | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[int, bytes, str]:
    req_headers = dict(headers or {})
    if raw_bytes is not None and "Content-Type" not in req_headers:
        req_headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=raw_bytes, headers=req_headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return int(resp.status), resp.read(), str(resp.headers.get("Content-Type", ""))
    except urllib.error.HTTPError as err:
        return int(err.code), err.read(), str(err.headers.get("Content-Type", ""))


def _http_json(
    url: str,
    *,
    method: str = "GET",
    body: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[int, dict[str, Any]]:
    raw = json.dumps(body).encode("utf-8") if body is not None else None
    status, data, _ctype = _http_raw(url, method=method, raw_bytes=raw, headers=headers)
    return status, json.loads(data.decode("utf-8"))


def _http_oversized_post(base_url: str, path: str, declared_length: int) -> tuple[int, dict[str, Any]]:
    parsed = urlsplit(base_url)
    conn = http.client.HTTPConnection(parsed.hostname or "127.0.0.1", parsed.port, timeout=10)
    try:
        conn.putrequest("POST", path)
        conn.putheader("Content-Type", "application/json")
        conn.putheader("Content-Length", str(declared_length))
        conn.endheaders()
        resp = conn.getresponse()
        data = resp.read()
        return int(resp.status), json.loads(data.decode("utf-8"))
    finally:
        conn.close()


def _assert_constitutional_flags(doc: dict[str, Any], *, require_offline_gates: bool = True) -> None:
    src = doc
    if not all(k in doc for k in CONSTITUTIONAL_EXPECTED):
        for nested_key in ("constitutional", "safety_invariants", "constitutional_invariants"):
            nested = doc.get(nested_key)
            if isinstance(nested, dict) and all(k in nested for k in CONSTITUTIONAL_EXPECTED):
                src = nested
                break
    for key, expected in CONSTITUTIONAL_EXPECTED.items():
        assert src[key] is expected, f"Expected {key}={expected!r}, got {src.get(key)!r}"
    if require_offline_gates:
        if "executed" in doc:
            assert doc["executed"] is False
        if "external_actions" in doc:
            assert doc["external_actions"] == 0
        if "network_calls_made" in doc:
            assert doc["network_calls_made"] == 0
        if "cloud_cost_usd" in doc:
            assert float(doc["cloud_cost_usd"]) == 0.0


def _assert_html_clean_and_valid_js(html_text: str, label: str) -> None:
    assert "\u2014" not in html_text, f"U+2014 em dash found in {label}"
    assert (chr(38) + "mdash;") not in html_text.lower(), f"mdash entity found in {label}"
    assert (chr(38) + "#8212;") not in html_text, f"#8212 entity found in {label}"

    for pat in _EXTERNAL_CDN_PATTERNS:
        assert not pat.search(html_text), f"External CDN reference found in {label}: {pat.pattern}"

    no_scripts = re.sub(r"<script\b[^>]*>.*?</script>", "", html_text, flags=re.DOTALL | re.IGNORECASE)
    inline_handlers = _INLINE_ON_ATTR_RE.findall(no_scripts)
    assert not inline_handlers, f"Inline HTML on* handlers found in {label}: {inline_handlers}"

    if Path(NODE_BIN).is_file():
        scripts = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", html_text, flags=re.DOTALL | re.IGNORECASE)
        for js in scripts:
            if not js.strip():
                continue
            proc = subprocess.run([NODE_BIN, "--check", "-"], input=js.encode("utf-8"), capture_output=True, check=False)
            assert proc.returncode == 0, f"JS syntax error in {label}: {proc.stderr.decode('utf-8', 'replace')}"


def _offline_env(tmp_path: Path, *, strip_rclone: bool = False) -> dict[str, str]:
    env = dict(os.environ)
    env.pop("GEMINI_API_KEY", None)
    env["ZOE_STUDIO_MOCK"] = "1"
    env["ZOE_ROOT"] = str(_REPO_ROOT)
    env["ZOE_TASKS_STORE"] = str(tmp_path / "tasks.json")
    env["PYTHONPATH"] = os.pathsep.join(
        str(p) for p in (_GUIAI_LAB, _ZOE_AUTONOMY_SRC, _ZOE_CELLGEMMA_MECH, _ZOE_SWELLMARK_SRC, _DESKTOP_DIR) if p.exists()
    )
    if strip_rclone:
        empty_bin = tmp_path / "empty_bin"
        empty_bin.mkdir(parents=True, exist_ok=True)
        env["PATH"] = str(empty_bin)
    return env


def _run_mcp_stdio(script_path: Path, requests: list[dict[str, Any]], *, env: dict[str, str]) -> list[dict[str, Any]]:
    stdin_payload = "".join(json.dumps(req) + "\n" for req in requests)
    proc = subprocess.run(
        [sys.executable, str(script_path)],
        input=stdin_payload,
        cwd=str(_REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert proc.returncode == 0, f"MCP server {script_path.name} failed ({proc.returncode}): {proc.stderr}"
    lines = [ln.strip() for ln in proc.stdout.splitlines() if ln.strip()]
    assert len(lines) == len(requests), f"Expected {len(requests)} JSON-RPC responses, got {len(lines)}: {proc.stdout}"
    return [json.loads(ln) for ln in lines]


# ---------------------------------------------------------------------------
# 1. ComponentRegistry Extension Invariants
# ---------------------------------------------------------------------------


def test_component_registry_extensions_preserve_17_core_components() -> None:
    reg = ComponentRegistry(_REPO_ROOT)

    assert len(COMPONENTS) == 17
    manifest = reg.manifest()
    assert manifest["entrypoint_count"] == 17
    assert manifest["source_project_count"] == 13
    assert manifest["imported_repository_count"] == 13

    exts = reg.extensions()
    ext_ids = {c.identifier for c in exts}
    assert {"sima-facetime", "workspace"}.issubset(ext_ids)

    ft_comp = reg.extension("sima-facetime")
    ws_comp = reg.extension("workspace")
    assert ft_comp.identifier == "sima-facetime"
    assert ws_comp.identifier == "workspace"

    with pytest.raises(ValueError):
        reg.extension("nonexistent-extension")

    ws_src = reg.extension_source("workspace")
    assert ws_src["available"] is True
    assert ws_src["mode"] == "zoe"
    assert Path(ws_src["path"]).resolve() == (_REPO_ROOT / "guiai-lab").resolve()

    ft_src = reg.extension_source("sima-facetime")
    assert ft_src["available"] is True
    assert ft_src["mode"] == "bundled"
    assert Path(ft_src["path"]).resolve() == (_REPO_ROOT / "components" / "zoe-sima-facetime").resolve()

    ext_manifest = reg.extension_manifest()
    assert ext_manifest["schema_version"] == 1
    assert ext_manifest["identity"] == IDENTITY
    assert ext_manifest["core_entrypoint_count"] == 17
    assert ext_manifest["extension_count"] == len(exts)
    manifest_ids = {row["identifier"] for row in ext_manifest["extensions"]}
    assert {"sima-facetime", "workspace"}.issubset(manifest_ids)

    for ident in ("sima-facetime", "workspace"):
        cmd, cwd = reg.extension_command(ident)
        assert isinstance(cmd, list) and len(cmd) >= 3
        assert "-m" in cmd
        assert Path(cwd).is_dir()
        env_map = reg.extension_environment(ident)
        assert "PYTHONPATH" in env_map
        assert env_map["ZOE_ROOT"] == str(reg.root)


# ---------------------------------------------------------------------------
# 2. Unified CLI Acceptance (`list`, `sima-facetime`, `workspace`)
# ---------------------------------------------------------------------------


def test_unified_cli_sima_facetime_and_workspace_offline(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("ZOE_STUDIO_MOCK", "1")

    # 1. `zoe list` preserves 17 core components
    assert unified_cli.main(["list"]) == 0
    list_out = capsys.readouterr().out.strip().splitlines()
    assert len(list_out) == 17

    # 2. `zoe sima-facetime status --json`
    assert unified_cli.main(["sima-facetime", "status", "--json"]) == 0
    ft_status = json.loads(capsys.readouterr().out)
    assert ft_status["available"] is True
    assert ft_status["mode"] in ("mock", "live_configured")
    _assert_constitutional_flags(ft_status)

    # 3. `zoe sima-facetime check --json`
    assert unified_cli.main(["sima-facetime", "check", "--json"]) == 0
    ft_check = json.loads(capsys.readouterr().out)
    assert ft_check.get("ok") is True or ft_check.get("passed") is True
    _assert_constitutional_flags(ft_check)

    # 4. `zoe sima-facetime serve --host 0.0.0.0` rejected as non-loopback
    try:
        serve_rc = unified_cli.main(["sima-facetime", "serve", "--host", "0.0.0.0", "--port", "0"])
    except ValueError as exc:
        assert "loopback" in str(exc).lower()
    else:
        capsys.readouterr()
        assert serve_rc != 0

    # 5. `zoe workspace status --json` (no implicit rclone/network, no raw secrets)
    assert unified_cli.main(["workspace", "status", "--json"]) == 0
    ws_status_raw = capsys.readouterr().out
    ws_status = json.loads(ws_status_raw)
    assert ws_status["contract"] == "zoe-workspace-bridge/v1"
    assert ws_status.get("rclone_probed") is False
    _assert_constitutional_flags(ws_status)
    for forbidden_tok in ("GOCSPX-", "ya29.", "AIza", "-----BEGIN"):
        assert forbidden_tok not in ws_status_raw

    # 6. `zoe workspace readiness --json`
    assert unified_cli.main(["workspace", "readiness", "--json"]) == 0
    ws_ready = json.loads(capsys.readouterr().out)
    _assert_constitutional_flags(ws_ready)

    # 7. `zoe workspace validate-portal` (valid + rejected CDN / U+2014 / secret)
    good_html = tmp_path / "good_portal.html"
    good_html.write_text(_make_valid_portal_html(), encoding="utf-8")
    good_fb = tmp_path / "firebase.json"
    good_fb.write_text(json.dumps(_make_valid_firebase_doc()), encoding="utf-8")

    assert unified_cli.main(
        ["workspace", "validate-portal", "--html", str(good_html), "--firebase", str(good_fb), "--json"]
    ) == 0
    good_doc = json.loads(capsys.readouterr().out)
    assert good_doc["ok"] is True
    _assert_constitutional_flags(good_doc)

    bad_cases = {
        "cdn": _make_valid_portal_html().replace(
            "</head>", '<script src="https://cdn.example.com/bad.js"></script></head>'
        ),
        "emdash": _make_valid_portal_html().replace("Research Portal", "Research \u2014 Portal"),
        "secret": _make_valid_portal_html().replace(
            "</main>", f"<p>{'AIza' + 'SyDummyKey1234567890123456789012345'}</p></main>"
        ),
    }
    for name, content in bad_cases.items():
        bad_file = tmp_path / f"bad_{name}.html"
        bad_file.write_text(content, encoding="utf-8")
        rc_bad = unified_cli.main(["workspace", "validate-portal", "--html", str(bad_file), "--json"])
        out_bad = capsys.readouterr().out.strip()
        if out_bad:
            bad_doc = json.loads(out_bad)
            assert bad_doc["ok"] is False, f"Expected ok=False for {name}"
        else:
            assert rc_bad != 0, f"Expected non-zero exit for {name}"


# ---------------------------------------------------------------------------
# 3. ELIZA Web Atelier HTTP Surface & Security Boundaries
# ---------------------------------------------------------------------------


def test_eliza_http_sima_facetime_and_workspace_surfaces(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("ZOE_STUDIO_MOCK", "1")

    assert len(_REPORT_GET_ROUTES) == 26
    assert any(href == "/sima-facetime" for href, _, _ in _ORBIT_API_LINKS)
    assert any(href == "/workspace" for href, _, _ in _ORBIT_API_LINKS)

    server, _engine, _lock = eliza_view.create_server(
        _REPO_ROOT,
        state_dir=tmp_path / "eliza_state",
        host="127.0.0.1",
        port=0,
    )
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        base = f"http://127.0.0.1:{server.server_address[1]}"

        # HTML pages: GET /sima-facetime & GET /workspace
        for route in ("/sima-facetime", "/workspace"):
            st, raw_body, ctype = _http_raw(f"{base}{route}")
            assert st == 200, route
            assert "text/html" in ctype
            html_text = raw_body.decode("utf-8")
            _assert_html_clean_and_valid_js(html_text, f"ELIZA {route}")
            for marker in CONSTITUTIONAL_MARKERS_7:
                assert marker in html_text, f"Missing {marker} in ELIZA {route}"

        # GET /api/sima-facetime/status & POST /api/sima-facetime/check
        ft_st_code, ft_st = _http_json(f"{base}/api/sima-facetime/status")
        assert ft_st_code == 200
        assert ft_st["available"] is True
        _assert_constitutional_flags(ft_st)

        ft_chk_code, ft_chk = _http_json(f"{base}/api/sima-facetime/check", method="POST", body={})
        assert ft_chk_code == 200
        assert ft_chk.get("ok") is True or ft_chk.get("passed") is True
        _assert_constitutional_flags(ft_chk)

        # GET /api/workspace/status & strict boolean validation
        ws_st_code, ws_st = _http_json(f"{base}/api/workspace/status")
        assert ws_st_code == 200
        assert ws_st["contract"] == "zoe-workspace-bridge/v1"
        assert ws_st.get("rclone_probed") is False
        _assert_constitutional_flags(ws_st)

        ws_false_code, ws_false = _http_json(f"{base}/api/workspace/status?probe_rclone=false")
        assert ws_false_code == 200
        assert ws_false.get("rclone_probed") is False

        bad_qs_code, bad_qs_doc = _http_json(f"{base}/api/workspace/status?probe_rclone=maybe")
        assert bad_qs_code == 400
        assert "error" in bad_qs_doc

        # POST /api/workspace/validate valid inline portal -> 200
        ok_code, ok_doc = _http_json(
            f"{base}/api/workspace/validate",
            method="POST",
            body={"html_content": _make_valid_portal_html()},
        )
        assert ok_code == 200
        assert ok_doc["ok"] is True
        _assert_constitutional_flags(ok_doc)

        # External CDN, U+2014, and secret -> ok: false
        dummy_secret = "GOCSPX" + "-TestDummySecret0123456789"
        for label, bad_html in (
            ("cdn", _make_valid_portal_html().replace("</head>", '<link rel="stylesheet" href="https://cdn.example.com/a.css"></head>')),
            ("emdash", _make_valid_portal_html().replace("Zoe Research Portal", "Zoe \u2014 Research Portal")),
            ("secret", _make_valid_portal_html().replace("</main>", f"<p>{dummy_secret}</p></main>")),
        ):
            code, doc = _http_json(
                f"{base}/api/workspace/validate",
                method="POST",
                body={"html_content": bad_html},
            )
            assert code in (200, 400), f"Unexpected status {code} for {label}"
            assert doc["ok"] is False, f"Expected ok=False for {label}: {doc}"
            assert dummy_secret not in json.dumps(doc), "Secret value must never be echoed"

        # Disallowed disk path (mcp_config.json / traversal) -> 403/400
        mcp_cfg = Path.home() / ".gemini" / "config" / "mcp_config.json"
        for bad_path in (str(mcp_cfg), "../mcp_config.json", "/etc/passwd"):
            p_code, p_doc = _http_json(
                f"{base}/api/workspace/validate",
                method="POST",
                body={"html_path": bad_path},
            )
            assert p_code in (400, 403), f"Disallowed path {bad_path!r} returned {p_code}: {p_doc}"

        # Oversized body (> 524_288 bytes) -> 400/413
        big_code, big_doc = _http_oversized_post(base, "/api/workspace/validate", 524_289)
        assert big_code in (400, 413)
        assert "error" in big_doc

        # Non-loopback Host / Origin -> 403
        for bad_hdr in ({"Origin": "https://evil.example"}, {"Host": "evil.example:8765"}):
            h_code, h_doc = _http_json(
                f"{base}/api/workspace/validate",
                method="POST",
                body={"html_content": _make_valid_portal_html()},
                headers=bad_hdr,
            )
            assert h_code == 403, f"Expected 403 for {bad_hdr}, got {h_code}: {h_doc}"
    finally:
        server.shutdown()
        server.server_close()


# ---------------------------------------------------------------------------
# 4. Zoe Desktop HTTP & HTML Surface
# ---------------------------------------------------------------------------


def test_desktop_sima_facetime_and_workspace_surfaces(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("ZOE_STUDIO_MOCK", "1")

    desk_dir, obs_dir = zoe_desktop.resolve_roots()
    home_html = (desk_dir / "desktop_home.html").read_text(encoding="utf-8")

    _assert_html_clean_and_valid_js(home_html, "desktop_home.html")
    assert "Mindful FaceTime" in home_html
    assert "Workspace Bridge" in home_html
    assert "Unified Documentation Encyclopedia" in home_html
    assert "/api/sima-facetime/status" in home_html
    assert "/api/sima-facetime/check" in home_html
    assert "/api/workspace/status" in home_html
    assert "/api/workspace/validate" in home_html
    assert "/api/docs-encyclopedia/status" in home_html
    assert "/docs-encyclopedia" in home_html

    server, base = zoe_desktop.start_local_server(desk_dir, obs_dir, port=0)
    try:
        # GET /api/sima-facetime/status & POST /api/sima-facetime/check
        ft_st_code, ft_st = _http_json(f"{base}/api/sima-facetime/status")
        assert ft_st_code == 200
        assert ft_st["available"] is True
        _assert_constitutional_flags(ft_st)

        ft_chk_code, ft_chk = _http_json(f"{base}/api/sima-facetime/check", method="POST", body={})
        assert ft_chk_code == 200
        assert ft_chk.get("ok") is True or ft_chk.get("passed") is True
        _assert_constitutional_flags(ft_chk)

        # GET /api/workspace/status & strict ?probe_rclone=maybe -> 400
        ws_st_code, ws_st = _http_json(f"{base}/api/workspace/status")
        assert ws_st_code == 200
        assert ws_st["contract"] == "zoe-workspace-bridge/v1"
        assert ws_st.get("rclone_probed") is False
        _assert_constitutional_flags(ws_st)

        bad_qs_code, bad_qs_doc = _http_json(f"{base}/api/workspace/status?probe_rclone=maybe")
        assert bad_qs_code == 400
        assert bad_qs_doc["safety_invariants"]["advisory_only"] is True

        # POST /api/workspace/validate valid -> 200
        ok_code, ok_doc = _http_json(
            f"{base}/api/workspace/validate",
            method="POST",
            body={"html_content": _make_valid_portal_html()},
        )
        assert ok_code == 200
        assert ok_doc["ok"] is True
        _assert_constitutional_flags(ok_doc)

        # External CDN, U+2014, and secret -> ok: false
        dummy_tok = "ya29" + ".TestDummyAccessToken000000000000000"
        for label, bad_html in (
            ("cdn", _make_valid_portal_html().replace("</head>", '<script src="https://cdn.example.com/x.js"></script></head>')),
            ("emdash", _make_valid_portal_html().replace("Zoe Research Portal", "Zoe \u2014 Research Portal")),
            ("secret", _make_valid_portal_html().replace("</main>", f"<p>{dummy_tok}</p></main>")),
        ):
            code, doc = _http_json(
                f"{base}/api/workspace/validate",
                method="POST",
                body={"html_content": bad_html},
            )
            assert code in (200, 400), label
            assert doc["ok"] is False, f"Expected ok=False for {label}: {doc}"
            assert dummy_tok not in json.dumps(doc)

        # Disallowed disk path -> 403/400
        mcp_cfg = Path.home() / ".gemini" / "config" / "mcp_config.json"
        for bad_path in (str(mcp_cfg), "../mcp_config.json"):
            p_code, p_doc = _http_json(
                f"{base}/api/workspace/validate",
                method="POST",
                body={"html_path": bad_path},
            )
            assert p_code in (400, 403), f"Disallowed path {bad_path!r} returned {p_code}: {p_doc}"

        # Oversized body (> 524_288 bytes) -> 413/400
        big_code, big_doc = _http_oversized_post(base, "/api/workspace/validate", 524_289)
        assert big_code in (400, 413)
        assert "error" in big_doc

        # Non-loopback Host / Origin -> 403 across new POST endpoints
        for endpoint, body in (
            ("/api/workspace/validate", {"html_content": _make_valid_portal_html()}),
            ("/api/sima-facetime/check", {}),
        ):
            for bad_hdr in ({"Origin": "https://evil.example"}, {"Host": "evil.example:8774"}):
                h_code, h_doc = _http_json(
                    f"{base}{endpoint}",
                    method="POST",
                    body=body,
                    headers=bad_hdr,
                )
                assert h_code == 403, f"Expected 403 on {endpoint} for {bad_hdr}, got {h_code}"
                assert h_doc["safety_invariants"]["advisory_only"] is True
    finally:
        server.shutdown()
        server.server_close()


# ---------------------------------------------------------------------------
# 5. Offline Stdio MCP Servers (`ZOE_TASKS_STORE` tmp_path Isolated)
# ---------------------------------------------------------------------------


def test_shared_reasoning_mcp_inspect_constellation_includes_extensions(tmp_path: Path) -> None:
    mcp_script = _REPO_ROOT / "scripts" / "zoe_shared_reasoning_mcp.py"
    env = _offline_env(tmp_path, strip_rclone=True)

    responses = _run_mcp_stdio(
        mcp_script,
        [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {"name": "inspect_zoe_constellation", "arguments": {"probe_loopback": False}},
            },
        ],
        env=env,
    )

    assert responses[0]["result"]["serverInfo"]["name"] == "zoe-shared-reasoning"
    tool_names = {t["name"] for t in responses[1]["result"]["tools"]}
    assert "inspect_zoe_constellation" in tool_names

    call_res = responses[2]["result"]
    assert call_res["isError"] is False
    sc = call_res["structuredContent"]
    assert sc["external_actions"] == 0
    assert sc["cloud_tokens_used"] == 0
    assert sc["network_calls_made"] == 0
    assert "extensions" in sc
    exts = sc["extensions"]
    assert "sima_facetime" in exts
    assert "workspace_bridge" in exts
    _assert_constitutional_flags(sc)


def test_workspace_mcp_stdio_offline_lifecycle_isolated(tmp_path: Path) -> None:
    mcp_script = _REPO_ROOT / "scripts" / "zoe_workspace_mcp.py"
    tasks_store = tmp_path / "tasks.json"
    env = _offline_env(tmp_path, strip_rclone=True)
    env["ZOE_TASKS_STORE"] = str(tasks_store)

    portal_ok = tmp_path / "portal_ok.html"
    portal_ok.write_text(_make_valid_portal_html(), encoding="utf-8")
    portal_bad = tmp_path / "portal_bad.html"
    portal_bad.write_text(
        _make_valid_portal_html().replace("</head>", '<script src="https://cdn.example.com/bad.js"></script></head>'),
        encoding="utf-8",
    )

    responses = _run_mcp_stdio(
        mcp_script,
        [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "drive_status", "arguments": {}}},
            {
                "jsonrpc": "2.0",
                "id": 4,
                "method": "tools/call",
                "params": {
                    "name": "tasks_create",
                    "arguments": {
                        "title": "Verify Grand Unification offline task lifecycle",
                        "list_name": "NuClide Research",
                        "notes": "Isolated in tmp_path",
                    },
                },
            },
            {
                "jsonrpc": "2.0",
                "id": 5,
                "method": "tools/call",
                "params": {"name": "tasks_list", "arguments": {"list_name": "NuClide Research", "status": "open"}},
            },
            {
                "jsonrpc": "2.0",
                "id": 6,
                "method": "tools/call",
                "params": {
                    "name": "tasks_complete",
                    "arguments": {
                        "title": "Verify Grand Unification offline task lifecycle",
                        "list_name": "NuClide Research",
                        "verification_note": "Offline pytest verified",
                    },
                },
            },
            {
                "jsonrpc": "2.0",
                "id": 7,
                "method": "tools/call",
                "params": {"name": "sites_validate_portal", "arguments": {"html_path": str(portal_ok)}},
            },
            {
                "jsonrpc": "2.0",
                "id": 8,
                "method": "tools/call",
                "params": {"name": "sites_validate_portal", "arguments": {"html_path": str(portal_bad)}},
            },
        ],
        env=env,
    )

    assert responses[0]["result"]["serverInfo"]["name"] == "zoe-workspace-bridge"
    tool_names = {t["name"] for t in responses[1]["result"]["tools"]}
    assert {
        "drive_status",
        "tasks_create",
        "tasks_list",
        "tasks_complete",
        "sites_validate_portal",
    }.issubset(tool_names)

    # drive_status: strictly offline (rclone removed from PATH), well-formed JSON-RPC with constitutional flags
    drive_sc = responses[2]["result"]["structuredContent"]
    _assert_constitutional_flags(drive_sc, require_offline_gates=False)

    # tasks_create -> tasks_list -> tasks_complete isolated in tmp_path
    assert tasks_store.is_file()
    create_res = responses[3]["result"]
    assert create_res["isError"] is False
    created_id = create_res["structuredContent"]["task"]["id"]
    _assert_constitutional_flags(create_res["structuredContent"], require_offline_gates=False)

    list_res = responses[4]["result"]
    assert list_res["isError"] is False
    listed_ids = {t["id"] for t in list_res["structuredContent"]["tasks"]}
    assert created_id in listed_ids

    complete_res = responses[5]["result"]
    assert complete_res["isError"] is False
    assert complete_res["structuredContent"]["completed"] is True
    assert complete_res["structuredContent"]["task"]["status"] == "completed"
    _assert_constitutional_flags(complete_res["structuredContent"], require_offline_gates=False)

    # sites_validate_portal valid & invalid
    val_ok_res = responses[6]["result"]
    assert val_ok_res["isError"] is False
    assert val_ok_res["structuredContent"]["ok"] is True
    assert val_ok_res["structuredContent"]["html"]["valid"] is True

    val_bad_res = responses[7]["result"]
    assert val_bad_res["isError"] is False
    assert val_bad_res["structuredContent"]["ok"] is False
    assert val_bad_res["structuredContent"]["html"]["valid"] is False


# ---------------------------------------------------------------------------
# 6. Hygiene & Constitutional Sweep Across M1 / M2 / M3 Files
# ---------------------------------------------------------------------------


def test_hygiene_and_constitutional_invariants_across_m1_m2_m3_files() -> None:
    artifact_paths = (
        # M1
        _GUIAI_LAB / "guiai" / "gem" / "unified.py",
        _GUIAI_LAB / "guiai" / "gem" / "workspace_bridge.py",
        _GUIAI_LAB / "guiai" / "gem" / "sima_facetime_view.py",
        _GUIAI_LAB / "guiai" / "gem" / "workspace_view.py",
        _GUIAI_LAB / "guiai" / "gem" / "unified_cli.py",
        _GUIAI_LAB / "guiai" / "gem" / "zoe_gem_os" / "os_unification.py",
        _REPO_ROOT / "config" / "zoe-os-unification.json",
        _REPO_ROOT / "scripts" / "zoe_workspace_mcp.py",
        _REPO_ROOT / "scripts" / "zoe_shared_reasoning_mcp.py",
        _REPO_ROOT / "components" / "zoe-sima-facetime" / "zoe_sima_orchestrator.py",
        _REPO_ROOT / "components" / "zoe-sima-facetime" / "zoe_sima_mock.py",
        _REPO_ROOT / "components" / "zoe-sima-facetime" / "static" / "index.html",
        _REPO_ROOT / "components" / "zoe-sima-facetime" / "static" / "styles.css",
        _REPO_ROOT / "components" / "zoe-sima-facetime" / "static" / "studio_app.js",
        _REPO_ROOT / "components" / "zoe-sima-facetime" / "static" / "zoe_facetime_client.js",
        _REPO_ROOT / "components" / "zoe-sima-facetime" / "README.md",
        # M2
        _GUIAI_LAB / "guiai" / "gem" / "sima_facetime_ui.py",
        _GUIAI_LAB / "guiai" / "gem" / "workspace_ui.py",
        _GUIAI_LAB / "guiai" / "gem" / "_eliza_routes.py",
        _GUIAI_LAB / "guiai" / "gem" / "constellation_ui.py",
        _GUIAI_LAB / "guiai" / "gem" / "medgemma_ergo_ui.py",
        _GUIAI_LAB / "guiai" / "gem" / "eliza_view.py",
        _DESKTOP_DIR / "zoe_desktop.py",
        _DESKTOP_DIR / "desktop_home.html",
        # M3
        _REPO_ROOT / "docs" / "WORKSPACE-BRIDGE.md",
        _REPO_ROOT / "docs" / "SIMA-FACETIME.md",
        _REPO_ROOT / "README.md",
        _REPO_ROOT / "docs" / "INDEX.md",
        _REPO_ROOT / "docs" / "CAPABILITY-ATLAS.md",
        _GUIAI_LAB / "docs" / "UNIFIED.md",
        _THIS_FILE,
    )

    for path in artifact_paths:
        assert path.is_file(), f"Missing expected M1/M2/M3 artifact: {path}"
        text = path.read_text(encoding="utf-8")
        assert "\u2014" not in text, f"Found U+2014 em dash in {path}"
        assert (chr(38) + "mdash;") not in text.lower(), f"Found mdash entity in {path}"
        assert (chr(38) + "#8212;") not in text, f"Found #8212 entity in {path}"

    web_surface_paths = (
        _GUIAI_LAB / "guiai" / "gem" / "sima_facetime_ui.py",
        _GUIAI_LAB / "guiai" / "gem" / "workspace_ui.py",
        _GUIAI_LAB / "guiai" / "gem" / "constellation_ui.py",
        _GUIAI_LAB / "guiai" / "gem" / "medgemma_ergo_ui.py",
        _DESKTOP_DIR / "desktop_home.html",
        _REPO_ROOT / "components" / "zoe-sima-facetime" / "static" / "index.html",
        _REPO_ROOT / "components" / "zoe-sima-facetime" / "static" / "styles.css",
        _REPO_ROOT / "components" / "zoe-sima-facetime" / "static" / "studio_app.js",
        _REPO_ROOT / "components" / "zoe-sima-facetime" / "static" / "zoe_facetime_client.js",
    )
    for web_path in web_surface_paths:
        web_text = web_path.read_text(encoding="utf-8")
        for pat in _EXTERNAL_CDN_PATTERNS:
            assert not pat.search(web_text), f"External CDN reference in {web_path}: {pat.pattern}"

    for doc_path in (
        _REPO_ROOT / "docs" / "WORKSPACE-BRIDGE.md",
        _REPO_ROOT / "docs" / "SIMA-FACETIME.md",
    ):
        doc_text = doc_path.read_text(encoding="utf-8")
        for key in CONSTITUTIONAL_EXPECTED:
            assert key in doc_text, f"Missing constitutional invariant {key} in {doc_path}"
