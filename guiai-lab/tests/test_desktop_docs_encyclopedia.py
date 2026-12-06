"""Unit, HTTP route, security, and CI-fallback tests for the Zoe Desktop Documentation Encyclopedia.

Covers:
  1. `desktop/desktop_home.html` Unified Documentation Encyclopedia card & JS hygiene (`node --check`)
  2. `GET /api/docs-encyclopedia/status` & `GET/HEAD /docs-encyclopedia` in canonical hub mode
  3. Isolated `tmp_path` CI fallback mode (`ZOE_DOCS_HUB_DIR`) when `/home/cowboy/docs/index.html` is absent
  4. Strict query validation (`include_manuals` boolean, unknown params -> 400 with safety_invariants)
  5. Loopback `Host` & `Origin` 403 protections and restricted-path (`poetry-archive`, `zoe_docs`) isolation
  6. Core registry & route count preservation (`len(COMPONENTS) == 17`, `len(_REPORT_GET_ROUTES) == 26`)
"""

from __future__ import annotations

import json
from pathlib import Path
import sys
from typing import Any
import urllib.error
import urllib.request

import pytest

_THIS_FILE = Path(__file__).resolve()
_GUIAI_LAB = _THIS_FILE.parents[1]
_REPO_ROOT = _THIS_FILE.parents[2]
_DESKTOP_DIR = _REPO_ROOT / "desktop"
_TESTS_DIR = _THIS_FILE.parent

for _p in (_GUIAI_LAB, _DESKTOP_DIR, _TESTS_DIR):
    _sp = str(_p)
    if _p.exists() and _sp not in sys.path:
        sys.path.insert(0, _sp)

from guiai.gem._eliza_routes import _REPORT_GET_ROUTES  # noqa: E402
from guiai.gem.unified import COMPONENTS  # noqa: E402
import test_zoe_grand_unification as grand  # noqa: E402
import zoe_desktop  # noqa: E402


def _http_get_or_head(
    url: str,
    *,
    method: str = "GET",
    headers: dict[str, str] | None = None,
) -> tuple[int, bytes, str]:
    req = urllib.request.Request(url, headers=dict(headers or {}), method=method)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return int(resp.status), resp.read(), str(resp.headers.get("Content-Type", ""))
    except urllib.error.HTTPError as err:
        return int(err.code), err.read(), str(err.headers.get("Content-Type", ""))


def _write_synthetic_docs_hub(hub_dir: Path) -> None:
    hub_dir.mkdir(parents=True, exist_ok=True)
    markers = " | ".join(grand.CONSTITUTIONAL_MARKERS_7)
    (hub_dir / "ZOE_MASTER_COMMAND_ATLAS.md").write_text(
        f"# Master Command Atlas\n\n{markers}\n",
        encoding="utf-8",
    )
    (hub_dir / "ZOE_ENCYCLOPEDIA.md").write_text(
        f"# Zoe Encyclopedia\n\n{markers}\n",
        encoding="utf-8",
    )
    (hub_dir / "build_encyclopedia.py").write_text(
        "#!/usr/bin/env python3\n",
        encoding="utf-8",
    )
    embedded_json = json.dumps(
        {
            "corpus_sha256": "a" * 64,
            "volumes_count": 7,
            "chapters_count": 95,
            "commands_count": 951,
            "volumes": [{"volume_id": "v1", "roman": "I", "title": "Volume I", "chapters": []}],
            "commands": [],
        },
        separators=(",", ":"),
    )
    html = (
        "<!DOCTYPE html>\n"
        '<html lang="en">\n'
        '<head><meta charset="utf-8"><title>Zoe Documentation Encyclopedia</title></head>\n'
        "<body>\n"
        "  <main><h1>Zoe Documentation Encyclopedia</h1>"
        f"<p>{markers}</p></main>\n"
        f'  <script id="zoe-encyclopedia-data" type="application/json">{embedded_json}</script>\n'
        "  <script>\n"
        "    (function () {\n"
        "      var dataEl = document.getElementById('zoe-encyclopedia-data');\n"
        '      var payload = JSON.parse(dataEl.textContent || "{}");\n'
        "      void payload;\n"
        "    })();\n"
        "  </script>\n"
        "</body>\n"
        "</html>\n"
    )
    (hub_dir / "index.html").write_text(html, encoding="utf-8")


def test_desktop_home_encyclopedia_card_and_registry_locks() -> None:
    assert len(COMPONENTS) == 17
    assert len(_REPORT_GET_ROUTES) == 26

    desk_dir, _obs_dir = zoe_desktop.resolve_roots()
    home_html = (desk_dir / "desktop_home.html").read_text(encoding="utf-8")
    grand._assert_html_clean_and_valid_js(home_html, "desktop_home.html")

    for expected in (
        "Unified Documentation Encyclopedia",
        "docs-encyclopedia-lab",
        "/docs-encyclopedia",
        "/api/docs-encyclopedia/status",
        "renderDocsEncyclopediaStatus",
        "initDocsEncyclopediaLab",
        "Mindful FaceTime",
        "Workspace Bridge",
        "9-Sister Model Constellation",
    ):
        assert expected in home_html, f"Missing {expected!r} in desktop_home.html"


def test_desktop_docs_encyclopedia_canonical_and_live_hub(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    synth_hub = tmp_path / "docs_hub"
    _write_synthetic_docs_hub(synth_hub)
    monkeypatch.setenv("ZOE_DOCS_HUB_DIR", str(synth_hub))

    desk_dir, obs_dir = zoe_desktop.resolve_roots()
    server, base = zoe_desktop.start_local_server(desk_dir, obs_dir, port=0)
    try:
        st_code, st_bytes, st_ctype = _http_get_or_head(f"{base}/api/docs-encyclopedia/status?include_manuals=true")
        assert st_code == 200
        assert "application/json" in st_ctype
        st_doc: dict[str, Any] = json.loads(st_bytes.decode("utf-8"))
        assert st_doc["contract"] == "zoe-docs-encyclopedia/v1"
        assert st_doc["available"] is True
        assert st_doc["mode"] == "canonical_hub"
        assert st_doc["volumes_count"] == 7
        assert st_doc["chapters_count"] == 95
        assert st_doc["commands_indexed"] == 951
        assert st_doc["hub_readiness_pct"] == 100.0
        assert st_doc["manuals_count"] == 2
        assert len(st_doc["manuals"]) == 2
        assert "safety_invariants" in st_doc
        grand._assert_constitutional_flags(st_doc)
        grand._assert_constitutional_flags(st_doc["safety_invariants"], require_offline_gates=False)

        html_code, html_bytes, html_ctype = _http_get_or_head(f"{base}/docs-encyclopedia")
        assert html_code == 200
        assert "text/html" in html_ctype
        html_text = html_bytes.decode("utf-8")
        grand._assert_html_clean_and_valid_js(html_text, "GET /docs-encyclopedia (canonical)")
        for marker in grand.CONSTITUTIONAL_MARKERS_7:
            assert marker in html_text

        head_code, head_bytes, head_ctype = _http_get_or_head(f"{base}/docs-encyclopedia", method="HEAD")
        assert head_code == 200
        assert "text/html" in head_ctype
        assert head_bytes == b""
    finally:
        server.shutdown()
        server.server_close()

    # If the workstation /home/cowboy/docs/index.html hub exists, verify it directly as well.
    monkeypatch.delenv("ZOE_DOCS_HUB_DIR", raising=False)
    live_docs = Path.home() / "docs"
    if (live_docs / "index.html").is_file():
        st_status, live_doc = zoe_desktop.handle_docs_encyclopedia_status()
        assert st_status == 200
        assert live_doc["available"] is True
        assert live_doc["volumes_count"] >= 7
        assert live_doc["commands_indexed"] >= 900
        live_html = zoe_desktop.handle_docs_encyclopedia_html().decode("utf-8")
        grand._assert_html_clean_and_valid_js(live_html, "live /home/cowboy/docs/index.html via zoe_desktop")


def test_desktop_docs_encyclopedia_ci_fallback_and_security_guards(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    empty_hub = tmp_path / "empty_ci_docs"
    empty_hub.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("ZOE_DOCS_HUB_DIR", str(empty_hub))

    desk_dir, obs_dir = zoe_desktop.resolve_roots()
    server, base = zoe_desktop.start_local_server(desk_dir, obs_dir, port=0)
    try:
        st_code, st_bytes, _ = _http_get_or_head(f"{base}/api/docs-encyclopedia/status")
        assert st_code == 200
        st_doc = json.loads(st_bytes.decode("utf-8"))
        assert st_doc["available"] is False
        assert st_doc["mode"] == "ci_fallback"
        assert st_doc["volumes_count"] == 0
        assert st_doc["hub_readiness_pct"] == 0.0
        grand._assert_constitutional_flags(st_doc)

        fb_code, fb_bytes, fb_ctype = _http_get_or_head(f"{base}/docs-encyclopedia")
        assert fb_code == 200
        assert "text/html" in fb_ctype
        fb_html = fb_bytes.decode("utf-8")
        grand._assert_html_clean_and_valid_js(fb_html, "GET /docs-encyclopedia (CI fallback)")
        for marker in grand.CONSTITUTIONAL_MARKERS_7:
            assert marker in fb_html

        # Invalid boolean & unknown query param -> 400 JSON with constitutional invariants
        for bad_qs in ("include_manuals=maybe", "unknown_param=1"):
            b_code, b_bytes, _ = _http_get_or_head(f"{base}/api/docs-encyclopedia/status?{bad_qs}")
            assert b_code == 400
            b_doc = json.loads(b_bytes.decode("utf-8"))
            assert "error" in b_doc
            grand._assert_constitutional_flags(b_doc)
            assert b_doc["safety_invariants"]["advisory_only"] is True

        # Non-loopback Host & Origin -> 403 across GET/HEAD Encyclopedia routes
        for route, method in (
            ("/api/docs-encyclopedia/status", "GET"),
            ("/docs-encyclopedia", "GET"),
            ("/docs-encyclopedia", "HEAD"),
        ):
            for bad_hdr in ({"Host": "evil.example:8774"}, {"Origin": "https://evil.example"}):
                h_code, h_bytes, _ = _http_get_or_head(f"{base}{route}", method=method, headers=bad_hdr)
                assert h_code == 403, f"Expected 403 on {method} {route} with {bad_hdr}, got {h_code}"
                if method != "HEAD":
                    h_doc = json.loads(h_bytes.decode("utf-8"))
                    assert h_doc["safety_invariants"]["advisory_only"] is True

        # Restricted isolation paths & traversal in ZOE_DOCS_HUB_DIR -> 400 without opening restricted files
        for forbidden_dir in (
            "/home/cowboy/poetry-archive",
            "/home/cowboy/.gemini/antigravity-cli/brain/db7253a0-be67-4b37-9657-d0490f0a4425/scratch/zoe_docs",
            "../outside_docs",
        ):
            monkeypatch.setenv("ZOE_DOCS_HUB_DIR", forbidden_dir)
            f_code, f_bytes, _ = _http_get_or_head(f"{base}/api/docs-encyclopedia/status")
            assert f_code == 400
            f_doc = json.loads(f_bytes.decode("utf-8"))
            grand._assert_constitutional_flags(f_doc)
    finally:
        server.shutdown()
        server.server_close()
